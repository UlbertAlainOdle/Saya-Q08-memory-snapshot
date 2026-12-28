"""Candidate-only same-day explicit plans. Existing owner context SQLite + content-free rollback marker.
No long-term V4 or classifier writes. DB-only rollback/interrupted writes fail closed.
"""
from contextlib import contextmanager
from dataclasses import asdict, replace
from datetime import timedelta
import hashlib
import fcntl
import threading
import time
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import tempfile
from uuid import uuid4

from fastapi import HTTPException
from .chat_time_context import parse_time
from .owner_memory_today_plan import Snapshot, Checkpoint, STATES, evolve_task, task_aliases, literal_progress, asserted_source


def _json(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'))

def _digest(value):
    return hashlib.sha256(_json(value).encode()).hexdigest()

def _deny(status=409):
    raise HTTPException(status,'持久任务已变化或不可恢复，请刷新；必要时明确清除今日持久任务。')


def session_proof(path, anchor=None):
    """Hash logical message prefix, not mutable reply metadata. No raw history persisted."""
    try:
        path=Path(path)
        if path.is_symlink() or not path.is_file():return None
        with path.open('rb') as f:
            before=os.fstat(f.fileno())
            if before.st_size>8*1024*1024:return None
            rows=f.readlines(8*1024*1024+1)
            after=os.fstat(f.fileno())
        live=path.stat()
        stamp=lambda st:(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
        if stamp(before)!=stamp(after) or stamp(after)!=stamp(live):return None
        count=len(rows) if anchor is None else anchor.get('count')
        if type(count) is not int or not 1<=count<=len(rows):return None
        h=hashlib.sha256()
        for raw in rows[:count]:
            if not raw.endswith(b'\n'):return None
            row=json.loads(raw)
            if not isinstance(row,dict) or not isinstance(row.get('content'),str) or not isinstance(row.get('role'),str):return None
            runtime=row.get('chat_runtime') or {}
            if not isinstance(runtime,dict):return None
            h.update(_json([row.get('role'),row.get('time'),row['content'],runtime.get('session_id'),runtime.get('request_id')]).encode())
            h.update(b'\n')
        proof={'device':before.st_dev,'inode':before.st_ino,'count':count,'digest':h.hexdigest()}
        return proof if anchor is None or proof==anchor else None
    except (OSError,ValueError,TypeError,AttributeError):return None


_META='today_plan_durable_meta'
_LANES='today_plan_durable_lanes'
_HEX=re.compile(r'^[a-f0-9]{32}$')
_GATE_LOCAL=threading.local()
_TX_LOCAL=threading.local()


class DurableTasks:
    def __init__(self,service,subject,proof):
        self.service=service
        self.subject=str(subject)
        self.proof=proof
        self.marker=Path(service.directory)/'today-plan-durable-fence.json'

    def _directory(self):
        d=self.marker.parent
        s=d.stat()
        if d.is_symlink() or not stat.S_ISDIR(s.st_mode) or stat.S_IMODE(s.st_mode)&0o077 or s.st_uid!=os.getuid():_deny(503)

    @contextmanager
    def _gate(self):
        """Serializes durable transactions and privacy mutations across processes.

        No calls below take the KB lock: callers that need it acquire it first.
        Thread-local reentry supports nested OwnerMemory/MemoryUse hooks.
        """
        self._directory()
        path=self.marker.parent/'today-plan-privacy.lock'
        key=str(path)
        held=getattr(_GATE_LOCAL,'held',None)
        if held is None:
            held={};_GATE_LOCAL.held=held
        if key in held:
            yield
            return
        fd=None
        try:
            fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
            st=os.fstat(fd)
            if (not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid()
                    or stat.S_IMODE(st.st_mode)&0o077):_deny(503)
            deadline=time.monotonic()+3
            while True:
                try:
                    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic()>=deadline:_deny(503)
                    time.sleep(.01)
            live=path.lstat()
            if (st.st_dev,st.st_ino)!=(live.st_dev,live.st_ino):_deny(503)
            held[key]=fd
            yield
        except OSError:_deny(503)
        finally:
            if fd is not None:
                held.pop(key,None)
                os.close(fd)

    def has_prior_state(self):
        """Metadata only, never inspect explicit task text during startup."""
        if os.path.lexists(self.marker):return True
        with self.service.db() as db:
            return db.execute('SELECT 1 FROM sqlite_master WHERE type="table" AND name IN (?,?)',(_META,_LANES)).fetchone() is not None

    @contextmanager
    def privacy_change(self):
        """Revoke explicit task state BEFORE a real privacy mutation.

        Hold the same gate across external journal/settings/file write to prevent
        another process creating a new authorization in the mutation interval.
        We intentionally do not clear from an ordinary epoch refresh. Failure
        cannot confer a task read capability; marker/DB mismatch stays closed.
        Existing KB action must verify its own authorization independently.
        """
        with self._gate():
            if self.has_prior_state():
                with self._db(write=True) as db:
                    _,meta,_,exists=self._meta(db)
                    # No task body read. Rotating the generation fences reuse
                    # even if an old settings or use journal is later restored.
                    db.execute(f'DELETE FROM {_LANES}')
                    self._advance(db,meta,reset=True)
            yield

    def install_privacy_hooks(self):
        """Bind only the existing authenticated owner runtime, not model writes."""
        kb=self.service.kb
        kb._explicit_task_privacy_guard=self.privacy_change
        kb.memory_use._explicit_task_privacy_guard=self.privacy_change

    def ensure_initial_use_journal(self):
        """Initialize legal zero only on a new durable service, never on loss."""
        use=self.service.kb.memory_use
        if not hasattr(use,'path') or not callable(getattr(use,'ensure_explicit_task_journal',None)):
            return
        with self.service.kb._memory_write_lock:
            with self._gate():
                if not self.has_prior_state():
                    use.ensure_explicit_task_journal()

    def _tx_witness(self,db):
        writes=getattr(_TX_LOCAL,'writes',{})
        return writes.get((id(self),id(db)))

    def _remember_verified_marker(self,db,meta,marker,fingerprint):
        """Capture the old value only after this SQL write checked all rows."""
        witness=self._tx_witness(db)
        if witness is None or witness.get('before') is not None:return
        if meta is None and marker is None and fingerprint=='absent':
            witness['before']={'marker':None,'meta':None,'fingerprint':'absent'}
        elif (meta and marker and fingerprint==hashlib.sha256(_json(marker).encode()).hexdigest()
                and {k:marker[k] for k in ('generation','sequence')}==meta):
            witness['before']={'marker':marker,'meta':meta,'fingerprint':fingerprint}

    def _restore_known_rollback(self,db,witness):
        """Live rollback only: no startup recovery, no acceptance of old DB.

        The caller holds the shared durable gate and has not attempted commit.
        Never call an unverified marker repair from a clear/privacy operation.
        """
        before=witness.get('before') if witness else None
        written=witness.get('written') if witness else None
        if not before or not written or db.in_transaction:return False
        old=before['marker']
        try:
            marker,fingerprint=self._marker_read()
            if not marker or fingerprint!=written:return False
            # Confirm the rollback independently with a fresh SQL read snapshot.
            db.execute('BEGIN')
            try:
                tables={r[0] for r in db.execute(
                    'SELECT name FROM sqlite_master WHERE type="table" AND name IN (?,?)',(_META,_LANES))}
                meta_rows=db.execute(f'SELECT generation,sequence FROM {_META}').fetchall() if _META in tables else []
                count=db.execute(f'SELECT COUNT(*) FROM {_LANES}').fetchone()[0] if _LANES in tables else 0
                if old is None:
                    if before['meta'] is not None or before['fingerprint']!='absent' or meta_rows or count:return False
                else:
                    if (tables!={_META,_LANES} or len(meta_rows)!=1 or dict(meta_rows[0])!=before['meta']
                            or count!=len(old['ledger'])
                            or self._ledger(db,before['meta']['generation'])!=old['ledger']):return False
            finally:
                db.rollback()
            if db.in_transaction:return False
            # The marker must still be exactly the one replaced by this
            # failed operation. No re-trust of a missing/unknown/older marker.
            latest,latest_fingerprint=self._marker_read()
            if not latest or latest_fingerprint!=written:return False
            if old is None:
                self.marker.unlink()
                fd=os.open(self.marker.parent,os.O_RDONLY|os.O_DIRECTORY)
                try:os.fsync(fd)
                finally:os.close(fd)
            else:
                self._marker_write(old)
            restored,actual=self._marker_read()
            return actual==before['fingerprint'] and restored==old
        except Exception:
            # Preserve fail-closed behavior, and the original rejected command.
            return False

    @contextmanager
    def _db(self,write=False):
        with self._gate():
            try:
                with self.service.db() as db:
                    db.row_factory=sqlite3.Row
                    db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
                    writes=getattr(_TX_LOCAL,'writes',None)
                    if writes is None:writes={};_TX_LOCAL.writes=writes
                    key=(id(self),id(db))
                    witness={'before':None,'written':None} if write else None
                    if witness is not None:writes[key]=witness
                    commit_attempted=False
                    try:
                        if write:
                            db.execute(f'CREATE TABLE IF NOT EXISTS {_META} (singleton INTEGER PRIMARY KEY CHECK(singleton=1), generation TEXT NOT NULL, sequence INTEGER NOT NULL)')
                            db.execute(f"""CREATE TABLE IF NOT EXISTS {_LANES} (
                              subject TEXT NOT NULL, channel TEXT NOT NULL, session TEXT NOT NULL,
                              revision INTEGER NOT NULL, era TEXT NOT NULL, expires REAL NOT NULL,
                              anchor TEXT NOT NULL, tasks TEXT NOT NULL, last_op TEXT, last_digest TEXT,
                              last_task TEXT, PRIMARY KEY(subject,channel,session))""")
                        yield db
                        commit_attempted=True
                        db.commit()
                    except BaseException:
                        db.rollback()
                        if write and not commit_attempted:
                            self._restore_known_rollback(db,witness)
                        raise
                    finally:
                        if witness is not None:writes.pop(key,None)
            except (OSError,sqlite3.Error):_deny(503)

    def _marker_read(self):
        fingerprint=None
        try:
            fd=os.open(self.marker,os.O_RDONLY|os.O_NOFOLLOW)
            with os.fdopen(fd,'rb') as f:
                raw=f.read(16385)
                st=os.fstat(f.fileno())
            fingerprint=hashlib.sha256(raw).hexdigest()
            if len(raw)>16384 or st.st_uid!=os.getuid() or stat.S_IMODE(st.st_mode)&0o077:return None,fingerprint
            value=json.loads(raw)
            if (type(value) is dict and set(value)=={'generation','sequence','ledger'}
                    and _HEX.fullmatch(value.get('generation','')) and type(value.get('sequence')) is int and value['sequence']>=0
                    and isinstance(value['ledger'],dict) and len(value['ledger'])<=64
                    and all(re.fullmatch(r'[a-f0-9]{64}',k) and isinstance(v,str) and re.fullmatch(r'[a-f0-9]{64}',v) for k,v in value['ledger'].items())):
                return value,fingerprint
            return None,fingerprint
        except FileNotFoundError:return None,'absent'
        except (OSError,ValueError,TypeError):
            if fingerprint is not None:return None,fingerprint
            # Do not follow an invalid symlink or read arbitrary files.
            try:
                st=self.marker.lstat()
                return None,_digest(['invalid',st.st_dev,st.st_ino,st.st_size,st.st_mode,st.st_mtime_ns,st.st_ctime_ns])
            except OSError:return None,'invalid'

    def _marker_write(self,value):
        raw=_json(value).encode()
        fd,name=tempfile.mkstemp(prefix='.today-plan-fence-',dir=self.marker.parent)
        try:
            with os.fdopen(fd,'wb') as out:
                os.fchmod(out.fileno(),0o600);out.write(raw);out.flush();os.fsync(out.fileno())
            os.replace(name,self.marker)
            dirfd=os.open(self.marker.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(dirfd)
            finally:os.close(dirfd)
        finally:
            if os.path.exists(name):os.unlink(name)

    def _meta(self,db,check_all=False):
        tables={r[0] for r in db.execute('SELECT name FROM sqlite_master WHERE type="table" AND name IN (?,?)',(_META,_LANES))}
        row=db.execute(f'SELECT generation,sequence FROM {_META} WHERE singleton=1').fetchone() if _META in tables else None
        meta=dict(row) if row else None
        marker,fingerprint=self._marker_read()
        count=db.execute(f'SELECT COUNT(*) FROM {_LANES}').fetchone()[0] if _LANES in tables else 0
        fresh=meta is None and marker is None and fingerprint=='absent' and count==0
        ready=fresh or bool(tables=={_META,_LANES} and meta and marker
                            and {k:marker[k] for k in ('generation','sequence')}==meta
                            and len(marker['ledger'])==count)
        if ready and marker and check_all:
            ready=self._ledger(db,meta['generation'])==marker['ledger']
        if ready and check_all:
            self._remember_verified_marker(db,meta,marker,fingerprint)
        return ready,meta,fingerprint,_LANES in tables

    @staticmethod
    def _key(generation,subject,channel,session):
        return _digest([generation,subject,channel,session])
    @staticmethod
    def _row_hash(generation,row):
        return _digest([generation,dict(row)])
    def _ledger(self,db,generation):
        return {self._key(generation,row['subject'],row['channel'],row['session']):self._row_hash(generation,row)
                for row in db.execute(f'SELECT * FROM {_LANES}')}
    def _verified_row(self,row,session,meta,fingerprint):
        marker,actual=self._marker_read()
        if actual!=fingerprint:return False
        if meta is None:return row is None and actual=='absent'
        if not marker:return False
        key=self._key(meta['generation'],self.subject,'web',session)
        expected=marker['ledger'].get(key)
        return expected==(self._row_hash(meta['generation'],row) if row is not None else None)

    def _settings_stamp(self):
        # Actual KB save_settings rotates a non-body generation only when
        # permission booleans change. Startup and harmless saves preserve it.
        kb=self.service.kb
        settings=kb.settings
        version=settings.get('_explicit_task_permission_version','0')
        path=getattr(kb,'settings_path',None)
        keys=('memory_v4_read_enabled','memory_v4_write_enabled','auto_save_memories')
        if path:
            try:
                path=Path(path)
                if path.is_symlink() or path.stat().st_size>1024*1024:_deny(503)
                disk=json.loads(path.read_text(encoding='utf-8'))
                if not isinstance(disk,dict):_deny(503)
                if tuple(bool(disk.get(k,k=='auto_save_memories')) for k in keys)!=tuple(bool(settings.get(k,k=='auto_save_memories')) for k in keys):_deny(403)
                if disk.get('_explicit_task_permission_version','0')!=version:_deny(403)
                raw_mode=str(disk.get('owner_observe_mode','')).strip().lower()
                disk_mode=raw_mode if raw_mode in ('off','candidate','auto') else getattr(self.service,'default_observe_mode',self.service.observe_mode())
                if disk_mode!=self.service.observe_mode():_deny(403)
            except (OSError,ValueError,TypeError):_deny(503)
        if not isinstance(version,str) or not re.fullmatch(r'(?:0|[a-f0-9]{32})',version):_deny(503)
        return version

    def _use_state(self):
        use=self.service.kb.memory_use
        path=getattr(use,'path',None)
        if not path or not Path(path).is_file() or Path(path).is_symlink():_deny(503)
        result=use.read_state()
        if not isinstance(result.get('epoch'),str):_deny(503)
        return result

    def _owner_privacy_epoch(self,state):
        from .owner_memory import _owner_state_record
        record=_owner_state_record(self.service.state_path)
        # Existing (pre-feature) state starts with the actual owner epoch.
        # Unrecognized or externally replaced epoch files remain conservative.
        if record.get('epoch')!=state.get('epoch'):_deny(409)
        token=record.get('task_privacy_epoch',record.get('epoch'))
        if not isinstance(token,str) or not token:_deny(503)
        return token

    @staticmethod
    def _persistent_era(era):
        return {k:v for k,v in era.items() if k!='request_epoch'}

    def _era(self,session,authorize):
        from .explicit_task_context import _scope
        state,day,key,floor=_scope(self.service,self.subject,session,authorize)
        try:
            use=self._use_state()
            use_epoch=use['epoch'];use_floor=use.get('history_floor')
        except (AttributeError,KeyError,OSError,ValueError,RuntimeError):_deny(503)
        now=self.service.clock()
        if not floor<now:_deny(403)
        return {'request_epoch':state['epoch'],'owner_privacy_epoch':self._owner_privacy_epoch(state),
          'floor':state['floor'],'context_floor':state['context_floor'],
          'source_floor':floor,'use_epoch':use_epoch,'use_floor':use_floor,'mode':self.service.observe_mode(),'day':day,
          'settings_stamp':self._settings_stamp()}

    def _row(self,db,session,exists):
        if not exists:return None
        return db.execute(f'SELECT * FROM {_LANES} WHERE subject=? AND channel=? AND session=?',(self.subject,'web',session)).fetchone()

    def _scope_token(self,meta,fingerprint,era,session,rev):
        return _digest([self.subject,'web',session,meta,fingerprint,era,rev])

    def _decode(self,row,era,session):
        if row is None:return []
        try:
            if type(row['expires']) not in (int,float):return None
            saved=json.loads(row['era'])
            expected=self._persistent_era(era)
            if not isinstance(saved,dict) or set(saved)!=set(expected):return None
            if not row['expires']>self.service.clock() or saved!=expected:return []
            anchor=json.loads(row['anchor'])
            if self.proof(session,anchor)!=anchor:return None
            raw=row['tasks']
            if len(raw.encode())>65536:return None
            items=json.loads(raw)
            if not isinstance(items,list) or not 1<=len(items)<=5:return None
            snaps=[]
            from .owner_memory import value_source_allowed
            for item in items:
                if not isinstance(item,dict) or set(item)!={'task_id','task_version','goal','status','evidence','paused','checkpoints'}:return None
                if (not _HEX.fullmatch(item['task_id']) or type(item['task_version']) is not int or item['task_version']<1
                    or type(item['paused']) is not bool or item['status'] not in STATES
                    or not isinstance(item['goal'],str) or not 2<=len(item['goal'])<=96 or not value_source_allowed(item['goal'])
                    or not isinstance(item['evidence'],str) or len(item['evidence'])>160 or not value_source_allowed(item['evidence'])):return None
                events=item['checkpoints']
                if not isinstance(events,list) or len(events)>12:return None
                ck=[]
                for c in events:
                    event=Checkpoint(**c)
                    if (type(event.version) is not int or not 1<=event.version<=item['task_version'] or event.status not in STATES
                            or event.kind not in {'owner_create','owner_checkpoint','owner_pause','owner_resume'}
                            or not isinstance(event.evidence,str) or len(event.evidence)>160 or not value_source_allowed(event.evidence)
                            or type(event.at) not in (int,float) or not era['source_floor']<event.at<=self.service.clock()
                            or parse_time(event.at).date().isoformat()!=era['day']):return None
                    ck.append(event)
                if (not ck or ck[-1].version!=item['task_version']
                        or (ck[-1].status,ck[-1].evidence)!=(item['status'],item['evidence'])
                        or any(a.version+1!=b.version or a.at>b.at for a,b in zip(ck,ck[1:]))):return None
                for event in ck:
                    if event.status==STATES[0]:
                        if event.evidence:return None
                    else:
                        progress=literal_progress(event.evidence,value_source_allowed)
                        if progress!=(event.status,event.evidence) or not asserted_source(event.evidence,event.evidence):return None
                if any(b.kind in ('owner_pause','owner_resume') and (a.status,a.evidence)!=(b.status,b.evidence)
                       for a,b in zip(ck,ck[1:])):return None
                snaps.append(Snapshot(era['day'],era['context_floor'],'',0,item['status'],item['evidence'],item['goal'],
                    epoch=era['request_epoch'],task_id=item['task_id'],task_version=item['task_version'],paused=item['paused'],
                    checkpoints=tuple(ck),source_floor=era['source_floor']))
            return snaps if len({s.task_id for s in snaps})==len(snaps) else None
        except (ValueError,TypeError,AttributeError,KeyError):return None

    @staticmethod
    def _encode(snaps):
        data=[{k:getattr(s,k) for k in ('task_id','task_version','goal','status','evidence','paused')} |
              {'checkpoints':[asdict(c) for c in s.checkpoints]} for s in snaps]
        raw=_json(data)
        if len(raw.encode())>65536:_deny(400)
        return raw

    @staticmethod
    def _view(snap,active,rev,scope):
        from .explicit_task_context import _view
        return _view(snap,active)|{'persistent':True,'lane_revision':rev,'durable_scope':scope}

    def list(self,session,authorize):
        era=self._era(session,authorize)
        with self._db() as db:
            ready,meta,mark,exists=self._meta(db)
            row=self._row(db,session,exists)
            ready=ready and self._verified_row(row,session,meta,mark)
            rev=row['revision'] if row and type(row['revision']) is int and row['revision']>=0 else 0
            scope=self._scope_token(meta,mark,era,session,rev)
            snaps=self._decode(row,era,session) if ready else []
            if snaps is None:ready=False;snaps=[]
            if self._era(session,authorize)!=era:_deny()
            return {'durable_ready':ready,'durable_lane_revision':rev,'durable_scope':scope,
                    'tasks':[self._view(s,i==0,rev,scope) for i,s in enumerate(snaps)]}

    def _advance(self,db,meta,*,reset=False):
        val={'generation':uuid4().hex,'sequence':1} if reset or meta is None else {'generation':meta['generation'],'sequence':meta['sequence']+1}
        db.execute(f'INSERT INTO {_META} VALUES(1,?,?) ON CONFLICT(singleton) DO UPDATE SET generation=excluded.generation,sequence=excluded.sequence',(val['generation'],val['sequence']))
        marker={**val,'ledger':self._ledger(db,val['generation'])}
        if len(marker['ledger'])>64:_deny(409)
        mark=hashlib.sha256(_json(marker).encode()).hexdigest()
        witness=self._tx_witness(db)
        if witness is not None and witness.get('before') is not None:
            # Register before write, so replacement followed by fsync error
            # may be resolved only when the actual written fingerprint matches.
            witness['written']=mark
        self._marker_write(marker)
        return val,mark

    def command(self,body,authorize,*,operation_outcome=None):
        from .explicit_task_context import _safe_text
        from .owner_memory import value_source_allowed
        from .owner_memory_today_plan import explicit_task_switch,nonactual_progress,_RESUMED
        session=body.session_id
        era=self._era(session,authorize)
        with self._db(write=True) as db:
            ready,meta,mark,exists=self._meta(db,check_all=True)
            row=self._row(db,session,exists)
            rev=row['revision'] if row and type(row['revision']) is int and row['revision']>=0 else 0
            scope=self._scope_token(meta,mark,era,session,rev)
            if not ready:_deny(503)
            snaps=self._decode(row,era,session)
            if snaps is None:_deny(409)
            digest=_digest(body.model_dump(exclude={'durable_scope','lane_revision','operation_id'}))
            if row and body.operation_id and row['last_op']==body.operation_id:
                if row['last_digest']!=digest:_deny()
                matches=[(i,s) for i,s in enumerate(snaps) if s.task_id==row['last_task']]
                if len(matches)!=1:_deny()
                i,s=matches[0]
                if self._era(session,authorize)!=era:_deny()
                return self._view(s,i==0,rev,scope)
            if body.lane_revision!=rev or body.durable_scope!=scope:_deny()
            now=self.service.clock()
            if body.operation=='create':
                old_anchor=json.loads(row['anchor']) if row and snaps else None
                if not body.persist_same_day or body.task_id is not None or body.task_version is not None or body.text is not None or not body.goal or not _safe_text(self.service,body.goal):_deny(400)
                goal=body.goal.strip()
                if len(goal)<2 or re.search(r'https?://',goal,re.I):_deny(400)
                anchor=self.proof(session,None)
                if not anchor:_deny(400)
                # Do not replace or re-date old provenance; existing snapshots
                # are carried only if their prior complete logical prefix holds.
                snap=Snapshot(era['day'],era['context_floor'],'',0,STATES[0],'',goal,epoch=era['request_epoch'])
                snap=evolve_task(None,snap,now=now,source_floor=era['source_floor'],kind='owner_create')
                snaps=[snap,*snaps][:5]
                if not row and db.execute(f'SELECT COUNT(*) FROM {_LANES}').fetchone()[0]>=64:_deny(409)
                expires=min(now+86400,(parse_time(now).replace(hour=0,minute=0,second=0,microsecond=0)+timedelta(days=1)).timestamp())
                if old_anchor is not None:
                    if self.proof(session,old_anchor)!=old_anchor:_deny(409)
                    expires=min(expires,row['expires'])
            else:
                if body.goal is not None or not body.task_id or body.task_version is None:_deny(400)
                matches=[(i,s) for i,s in enumerate(snaps) if s.task_id==body.task_id and s.task_version==body.task_version]
                if len(matches)!=1:_deny()
                index,snap=matches[0]
                if body.operation=='view':
                    if body.text is not None:_deny(400)
                    if self._era(session,authorize)!=era:_deny()
                    return self._view(snap,index==0,rev,scope)
                if index!=0:_deny()
                if body.operation in ('pause','resume'):
                    if body.text is not None:_deny(400)
                    new=replace(snap,paused=body.operation=='pause')
                elif body.operation=='checkpoint':
                    text=body.text
                    if snap.paused or not text or not _safe_text(self.service,text) or explicit_task_switch(text) or nonactual_progress(text):_deny(400)
                    progress=literal_progress(text,value_source_allowed)
                    if not progress or not asserted_source(text,progress[1]) or progress[1]!=text.strip(' 。！!'):_deny(400)
                    status,evidence=progress
                    # Durable checkpoints use explicitly selected task and a
                    # limited first-person status declaration, not arbitrary
                    # free-text task association. Named subjects must be the
                    # selected task; generic reports must have no other object.
                    generic=re.fullmatch(r'我(?:今天|现在|目前|刚刚)?(?:已经|终于|全部|都|还|仍|尚)?(?:没(?:有)?|未|不能|无法|没法)?(?:完成|做完|处理完|结束|继续|坚持|推进)(?:了|啦|不了|不下去)?',evidence)
                    if not generic:_deny(400)
                    if any(any(alias in evidence for alias in task_aliases(old)) for old in snaps[1:]):_deny(400)
                    if snap.status==STATES[3] and status==STATES[1] and not _RESUMED.search(text):_deny(400)
                    new=replace(snap,status=status,evidence=evidence)
                else:_deny(400)
                snap=evolve_task(snap,new,now=now,source_floor=era['source_floor'],kind='owner_'+body.operation)
                snaps[0]=snap
                anchor=json.loads(row['anchor']);expires=row['expires']
            if not expires>now or self.proof(session,anchor)!=anchor or self._era(session,authorize)!=era:_deny()
            new_rev=rev+1
            values=(new_rev,_json(self._persistent_era(era)),expires,_json(anchor),self._encode(snaps),body.operation_id,digest,snap.task_id)
            if row is None:
                db.execute(f'INSERT INTO {_LANES} VALUES(?,?,?,?,?,?,?,?,?,?,?)',(self.subject,'web',session,*values))
            else:
                changed=db.execute(f'UPDATE {_LANES} SET revision=?,era=?,expires=?,anchor=?,tasks=?,last_op=?,last_digest=?,last_task=? WHERE subject=? AND channel=? AND session=? AND revision=?',(*values,self.subject,'web',session,rev)).rowcount
                if changed!=1:_deny()
            if self._era(session,authorize)!=era or self.proof(session,anchor)!=anchor:_deny()
            meta,mark=self._advance(db,meta)
            if self._era(session,authorize)!=era or self.proof(session,anchor)!=anchor:_deny()
            if operation_outcome is not None:
                # Private caller-side witness. A successful return means the
                # surrounding transaction committed; idempotent replay and
                # view branches never set this flag.
                operation_outcome['applied']=True
            return self._view(snap,True,new_rev,self._scope_token(meta,mark,era,session,new_rev))

    def selection(self,session,selection,authorize):
        visible=self.list(session,authorize)
        if not visible['durable_ready'] or selection.lane_revision!=visible['durable_lane_revision'] or selection.durable_scope!=visible['durable_scope']:_deny()
        matches=[s for s in visible['tasks'] if (s['task_id'],s['task_version'])==(selection.task_id,selection.task_version)]
        if len(matches)!=1:_deny()
        return matches[0]

    def revoke_session(self,session):
        """Called before destructive session history operations. No text returned."""
        with self._db(write=True) as db:
            ready,meta,mark,exists=self._meta(db,check_all=True)
            if not ready:_deny(503)
            if db.execute(f'DELETE FROM {_LANES} WHERE subject=? AND channel=? AND session=?',(self.subject,'web',session)).rowcount:
                self._advance(db,meta)

    def clear_preview(self,authorize):
        # Deletion authorization must not depend on having permission to read
        # the very content the owner is trying to remove. No lane payload read.
        if not authorize():_deny(403)
        with self._db() as db:
            _,meta,mark,_=self._meta(db)
            token=_digest(['clear-all-today-plan-v1',self.subject,meta,mark])
            if not authorize():_deny(403)
            return {'clear_token':token}

    def clear_confirm(self,token,authorize):
        if not authorize():_deny(403)
        with self._db(write=True) as db:
            _,meta,mark,_=self._meta(db)
            expected=_digest(['clear-all-today-plan-v1',self.subject,meta,mark])
            if token!=expected:_deny()
            if not authorize():_deny(403)
            db.execute(f'DELETE FROM {_LANES}')
            # No ledger content read before deletion; a new generation
            # invalidates stale scope tokens even on an empty table.
            if not authorize():_deny(403)
            self._advance(db,meta,reset=True)
            if not authorize():_deny(403)
            return {'cleared':True}

    def _cleanup_context(self):
        # Unlike visibility, cleanup may run while read/write are disabled,
        # but only when this worker agrees with the authoritative disk
        # settings and all other live privacy journals.
        stamp=self._settings_stamp()
        state=self.service.empty()
        if not state.get('epoch') or self.service.restore_pending():_deny(403)
        use=self._use_state()
        now=self.service.clock()
        for k in ('floor','context_floor'):
            if type(state.get(k)) not in (int,float):_deny(503)
        return {'request_epoch':state['epoch'],'owner_privacy_epoch':self._owner_privacy_epoch(state),'floor':state['floor'],'context_floor':state['context_floor'],
                'use_epoch':use['epoch'],'use_floor':use.get('history_floor'),
                'mode':self.service.observe_mode(),'day':parse_time(now).date().isoformat(),
                'settings_stamp':stamp,'read_enabled':state['read_enabled'],'write_enabled':state['write_enabled']}

    def prune(self):
        """Expired rows are removed only by a current-authority worker."""
        with self._db(write=True) as db:
            try:current=self._cleanup_context()
            except (HTTPException,AttributeError,KeyError,ValueError,TypeError,RuntimeError,OSError):return
            ready,meta,mark,exists=self._meta(db,check_all=True)
            if not ready:return
            rows=db.execute(f'SELECT subject,channel,session,era,expires FROM {_LANES}').fetchall()
            doomed=[]
            now=self.service.clock()
            fields=('owner_privacy_epoch','floor','context_floor','use_epoch','use_floor','mode','day','settings_stamp')
            for row in rows:
                try:
                    era=json.loads(row['era'])
                    if not isinstance(era,dict) or any(k not in era for k in fields):return
                    # Only proven invalidity/expiry, not parser or authority
                    # error, authorizes deleting a row.
                    stale=(row['expires']<=now or not current['read_enabled'] or not current['write_enabled']
                           or any(era[k]!=current[k] for k in fields))
                except (KeyError,ValueError,TypeError,AttributeError):return
                if stale:doomed.append((row['subject'],row['channel'],row['session']))
            if not doomed:return
            # If another process changed permissions, this old worker must
            # not remove anything from the newly authorized state.
            try:
                if self._cleanup_context()!=current:return
            except (HTTPException,AttributeError,KeyError,ValueError,TypeError,RuntimeError,OSError):return
            for key in doomed:
                db.execute(f'DELETE FROM {_LANES} WHERE subject=? AND channel=? AND session=?',key)
            if self._cleanup_context()!=current:_deny()
            self._advance(db,meta)
            if self._cleanup_context()!=current:_deny()
