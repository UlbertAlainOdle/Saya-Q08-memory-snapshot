"""Prospective native-only recent permit. Hard disabled, no production mount.
The actual native adapter must verify every guarded physical artifact before issue/commit.
"""
from dataclasses import dataclass,asdict
import hashlib,json,secrets,math,os
from pathlib import Path
if __package__:
 from .recent_event_wire_contract_v2_DISABLED import STAGES,RECENT_STAGES,branch,validate,resolve_day,dig,parse,need
else:
 from recent_event_wire_contract_v2_DISABLED import STAGES,RECENT_STAGES,branch,validate,resolve_day,dig,parse,need
RUNTIME_ENABLED=False
TTL=7*86400
STATUS='recent_committed_exact_native_readback'
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def hx(v):return type(v) is str and len(v)==64 and all(x in '0123456789abcdef' for x in v)
def importance_receipt(parsed,raw_sha):
 # Mirrors exact original auto shape predicate. No raw/model truth or authority
 # from this alone; pinned NS/NP independently validate full I on host and root.
 need(type(parsed) is dict and set(parsed)=={'id','c1','c2'} and type(parsed['c1']) is dict and type(parsed['c2']) is dict and set(parsed['c1'])==set(parsed['c2'])=={'v','e','why'} and parsed['c1']['v']=='USEFUL' and parsed['c2']['v'] in ('USEFUL','UNCERTAIN') and hx(raw_sha),'recent original importance auto qualification')
 return {'c1':'USEFUL','c2':parsed['c2']['v'],'raw_sha256':raw_sha,'original_auto_candidate':True}
def require_importance_projection(projection):
 q=projection.get('importance_qualification');r=projection.get('artifacts')
 need(type(q) is dict and set(q)=={'c1','c2','raw_sha256','original_auto_candidate'} and q['c1']=='USEFUL' and q['c2'] in ('USEFUL','UNCERTAIN') and q['original_auto_candidate'] is True and hx(q['raw_sha256']) and type(r) is list and len(r)==len(STAGES) and r[0]['stage']=='I' and r[0]['raw_sha256']==q['raw_sha256'],'recent permit importance linkage')
 return True
def build_projection(*,source,binding,candidate,rows,records,verify_artifact,now):
 # Already independently parsed durable shared prefix; reparse actual raw and verify real artifact identity via pinned native adapter.
 need(type(binding) is dict and binding.get('channel')=='web' and binding.get('subject')=='900000000000000000' and binding.get('digest')==sha(source) and type(binding.get('received')) in (int,float) and max(binding['floor'],binding['history_floor'])<binding['received']<=now<min(binding['review_deadline'],binding['retention_deadline']),'live source binding')
 need(type(records) is list and len(records)==9,'all actual receipts required');prior={};links=[];nonce=set();bsha=dig(binding)
 for stage,r in zip(STAGES,records):
  le=r['lease'];prepared=r['prepared'];raw=r['raw'];need(le['stage']==prepared['stage']==stage and type(le['nonce']) is str and le['nonce'] not in nonce and prepared['source_sha256']==binding['digest'] and prepared['stable_binding_sha256']==bsha and prepared['candidate_sha256']==dig(candidate) and le['candidate_sha']==dig(candidate) and le['wire_sha']==prepared['wire_sha256'] and r['raw_sha']==sha(raw) and hx(r['artifact_sha']) and dig(r['artifact_manifest'])==r['artifact_sha'] and r['settled_at']>=le['issued']>=binding['received'] and (not links or r['settled_at']>=links[-1]['settled_at']) and r['settled_at']<le['expires']<=min(binding['review_deadline'],binding['retention_deadline']) and r['settled_at']<=now,'exact native artifact binding')
  need(verify_artifact(stage,r,prior) is True,'actual guard receipt not verified')
  v=parse(raw);need(v.get('id')==candidate['id'],'candidate id')
  if stage in RECENT_STAGES:
   checked=validate(stage,raw,source,rows,candidate,prior,binding['received']);need(checked['positive_for_next_recent_stage'] is True,'recent semantic refusal')
  prior[stage]=v;nonce.add(le['nonce']);links.append({'stage':stage,'nonce':le['nonce'],'raw_sha256':r['raw_sha'],'artifact_sha256':r['artifact_sha'],'plan_sha256':r['plan_sha'],'settled_at':r['settled_at']})
 need(branch(prior,candidate['id']),'actual owner event branch')
 qualification=importance_receipt(prior['I'],links[0]['raw_sha256'])
 q=prior['QUALIFY'];event_day=resolve_day(q['time_quote'],binding['received']);start,end=rows[0]['start'],rows[1]['end'];excerpt=source[start:end];need(8<=len(excerpt)<=320,'bounded original excerpt')
 sid=sha(json.dumps(['web',binding['subject'],binding['session'],binding['message']]))
 return {'schema':'r206-native-recent-projection-v1','source_id':sid,'source_sha256':binding['digest'],'binding_sha256':bsha,'session':binding['session'],'request':binding['message'],'source_at':binding['received'],'event_day':event_day.isoformat(),'time_quote':q['time_quote'],'excerpt_start':start,'excerpt_end':end,'excerpt_sha256':sha(excerpt),'expires_at':binding['received']+TTL,'artifacts':links,'importance_qualification':qualification,'native_authority':False,'write_authorized':False}
@dataclass(frozen=True)
class RecentReview:
 projection_json:str

@dataclass(frozen=True)
class _RecentPermit:
 ledger:object;ref:object;source_id:str;proof_sha256:str;nonce:str
class PermitLedger:
 """In-process one-use identity ledger only: never native authority by itself."""
 def __init__(self):self.pending=None;self.used=set();self.failed=False
 def issue(self,ref,projection,*,live,guarded):
  need(require_importance_projection(projection),'recent issue importance gate')
  need(not self.failed and self.pending is None and projection['source_id'] not in self.used and projection['native_authority'] is False and projection['write_authorized'] is False and live() is True and guarded() is True and live() is True,'recent issue refused')
  self.used.add(projection['source_id']);p=_RecentPermit(self,ref,projection['source_id'],dig(projection),secrets.token_hex(16));self.pending=p;return p
 def consume(self,permit,ref,projection,*,live,guarded):
  need(require_importance_projection(projection),'recent consume importance gate')
  need(not self.failed and type(permit) is _RecentPermit and permit is self.pending and permit.ledger is self and permit.ref is ref and permit.source_id==projection['source_id'] and permit.proof_sha256==dig(projection),'recent permit mismatch')
  self.pending=None # Consumed before any DB action; never reissue even if failure.
  try:need(live() is True and guarded() is True and live() is True,'recent commit authority revoked')
  except BaseException:self.failed=True;raise
  return True
 def revoke(self):self.pending=None;self.failed=True
class NativeRecentCommit:
 """Future private host mount using exact active policy and existing native locks.
 Disabled until independent review of actual adapter and exact fixture/activation.
 """
 def __init__(self,owner,policy,window,foreground,fixture_root,load_live,verify_projection):
  need(RUNTIME_ENABLED is True,'recent native integration hard disabled')
  root=Path(fixture_root).resolve(strict=True);need(root.name=='fixture' and str(root)==os.environ.get('HOME')==os.environ.get('SAYA_TYPED_REVIEW_LAB') and Path(owner.path).resolve().is_relative_to(root),'isolated native fixture')
  self.owner=owner;self.policy=policy;self.window=window;self.foreground=foreground;self.root=root;self.load_live=load_live;self.verify_projection=verify_projection;self.ledger=PermitLedger()
 def live(self,ref,projection):
  need(self.policy.enabled and self.policy.active is ref and self.policy.permit is None and not self.foreground.foregrounds,'active recent-only source')
  current,binding,now=self.load_live(ref);need(projection['source_id']==ref.source_id and projection['binding_sha256']==dig(asdict(binding)) and projection['source_sha256']==sha(current.text) and projection['source_at']==binding.received and now<projection['expires_at'],'current recent source changed')
  return True
 async def commit(self,ref,projection):
  # No independent task, called under original policy worker for its sole active source.
  # Existing owner.lock -> kb lock -> window lock -> memory_use bind order.
  async with self.owner.lock:
   with self.owner.kb._memory_write_lock,self.window._lock,self.owner.kb.memory_use.bind():
    live=lambda:self.live(ref,projection);guarded=lambda:self.verify_projection(ref,projection) is True
    p=self.ledger.issue(ref,projection,live=live,guarded=guarded);self.ledger.consume(p,ref,projection,live=live,guarded=guarded)
    current,binding,now=self.load_live(ref);excerpt=current.text[projection['excerpt_start']:projection['excerpt_end']];need(sha(excerpt)==projection['excerpt_sha256'],'exact original excerpt')
    # Native helper imported only from reviewed pinned candidate at runtime.
    from .owner_memory_deferred import record_deferred_recent
    try:
     with self.owner.db() as db,db:
      db.execute('BEGIN IMMEDIATE');key=projection['source_id'];need(live() is True,'recent transaction authority')
      for t in ('past','past_web_sources','owner_retention_decisions'):need(db.execute(f'SELECT count(*) FROM {t} WHERE id=?',(key,)).fetchone()==(0,),'existing recent source conflict')
      need(record_deferred_recent(db,key,'web',binding.received,excerpt) is True,'native recent conflict')
      db.execute('INSERT INTO past_web_sources VALUES (?,?,?)',(key,binding.session,binding.message))
      need(live() is True and guarded() is True and live() is True,'recent authority before commit')
      need(db.execute('SELECT channel,at,excerpt FROM past WHERE id=?',(key,)).fetchone()==('web',binding.received,excerpt) and db.execute('SELECT session_id,request_id FROM past_web_sources WHERE id=?',(key,)).fetchone()==(binding.session,binding.message) and db.execute('SELECT at,tier FROM owner_retention_decisions WHERE id=?',(key,)).fetchone()==(binding.received,'recent'),'exact recent transaction rows')
    except BaseException:self.ledger.revoke();raise
    return {'status':STATUS,'projection':projection,'permit_nonce':p.nonce,'permit_consumed':True,'recent_commit_count':1,'durable_write_authorized':False,'no_retry':True}
