"""Default-OFF synthetic actual-model-only scalar split development nine host, r181.
Never accepts manual/raw fixture callbacks or reference labels. This candidate
accepts only exact reviewed conductor pin and isolated native authority.
"""
import asyncio,inspect,os,re,secrets,sys,time
from dataclasses import asdict
from pathlib import Path
from fastapi import HTTPException
from legacy_owner_memory import OWNER,previous_verified_web_user
from saya_app.services import owner_memory as O,owner_memory_groups as G,owner_memory_automatic_evidence as E
from saya_app.services import owner_memory_background_review as B,owner_memory_automatic_policy as P
from saya_app.services import owner_memory_source_scope_scalar_auto_provider_v3 as SP
from saya_app.services import owner_memory_scalar_reference_free_review_v3 as CRR, owner_memory_importance_compact as C
from saya_app.services.owner_memory_control import control_intent
from deferred_quality import DeferredQuality

from saya_app.services import owner_memory_native_host_strict_v1 as NS
MODE=NS.MODE
STAGES=NS.STAGES
CONDUCTOR_SHA='0000000000000000000000000000000000000000000000000000000000000000'
REAL_ENABLED=False
PORT_RUNTIME_ENABLED=False
_NATIVE_PORT=None
CONDUCTOR_PATH='/nonexistent/local-user/Dear/.saya-tools/q08-owner-review-2026-12-22/independent-96/r206-precold-scheduling-offline-v1/disabled-corpus-v4/02-nine-OFFLINE-REDACTED/native-conductor-disabled-v1.py'
COMPACT_SHA='0000000000000000000000000000000000000000000000000000000000000000'
PROVIDER_SHA='0000000000000000000000000000000000000000000000000000000000000000'
REVIEW_SHA='0000000000000000000000000000000000000000000000000000000000000000'
def need(v,why):E.need(v,why)
def file_sha(path):return E.hashlib.sha256(Path(path).read_bytes()).hexdigest()

def verified_executor(executor):
    need(E.hx(CONDUCTOR_SHA),'auto_real_conductor_unfrozen')
    cls=type(executor);module=sys.modules.get(cls.__module__)
    need(module is not None and getattr(module,'NativeGuardExecutor',None) is cls and cls.__name__=='NativeGuardExecutor' and Path(inspect.getfile(cls)).resolve()==Path(CONDUCTOR_PATH).resolve() and Path(module.__file__).resolve()==Path(CONDUCTOR_PATH).resolve() and file_sha(CONDUCTOR_PATH)==CONDUCTOR_SHA,'auto_real_conductor_pin')
    need(inspect.iscoroutinefunction(executor.execute) and inspect.iscoroutinefunction(executor.readiness) and callable(executor.assert_artifact) and callable(executor.assert_pending_settlement) and callable(executor.verified_records) and callable(executor.current_activation_horizon),'auto_real_executor_contract')
    return executor

class NativeEvidencePort:
    """Private verified host context; only the pinned actual mount creates it.
    No callback registration exposed to HTTP or model. Never enabled in this draft."""
    def __init__(self,root,version,guard,executor,owner,policy_get,load,foreground):
        self.root=root;self.version=version;self.guard=guard;self.executor=executor;self.owner=owner
        self.policy_get=policy_get;self.load=load;self.foreground=foreground;self.final=None;self.readback_epoch=None
    def check_mount(self,fixture_root,policy_version,guard_callback):
        need(PORT_RUNTIME_ENABLED is True and REAL_ENABLED is True and fixture_root==self.root and policy_version==self.version and guard_callback is self.guard,'native port disabled or mismatched')
        verified_executor(self.executor)
        mod=sys.modules[type(self.executor).__module__];need(mod.runtime_authorized() is True,'native port root authorization')
        j=mod.job_context();need(self.root==Path(j['home']) and str(self.root)==os.environ.get('HOME')==os.environ.get('SAYA_TYPED_REVIEW_LAB'),'native port fixture')
    def bind_final(self,ref,proof,current,binding,deadline):
        native=__import__('saya_app.services.owner_memory_native_evidence_v1',fromlist=['LiveRun'])
        need(self.final is None and self.owner.lock.locked() and asyncio.current_task() is self.policy_get().worker and self.policy_get().active is ref and self.policy_get().permit is None and not self.foreground.foregrounds,'native final active source')
        rows,state=self.executor.verified_records(current,binding,require_full=True)
        ident=self.executor._identity
        need(ident is not None and ident.deadline==deadline and E.canon(rows)==proof.settlements_json and E.canon(state['trace'])==proof.trace_json and proof.authority_json==E.canon(asdict(ref.authority)) and proof.binding_json==ref.binding_json,'native final exact evidence')
        self.final=(ref,proof,ident.job_sha256,deadline,state['last_settlement_sha256'])
    def active(self):
        from saya_app.services.owner_memory_native_evidence_v1 import LiveRun
        self.check_mount(self.root,self.version,self.guard)
        p=self.policy_get()
        need(self.final is not None and self.owner.lock.locked() and asyncio.current_task() is p.worker and not self.foreground.foregrounds,'native port active task/lock')
        ref,proof,job_sha,deadline,head=self.final
        need(p.active is ref and p.enabled is True and (self.readback_epoch is None or (p.permit is not None and p.native_attempt(p.permit).receipt_seen is True)) and self.executor._identity.job_sha256==job_sha,'native port active ref/receipt')
        current,binding,now=self.load(ref,epoch_override=self.readback_epoch,first=False)
        need(now<deadline and E.canon(asdict(binding))==proof.binding_json and E.canon(asdict(ref.authority))==proof.authority_json,'native port fresh binding')
        records=self.executor._records
        need(len(records)==len(NS.STAGES) and E.dig(records[-1]['settlement'])==head,'native port settled head changed')
        return LiveRun(job_sha,deadline,current,proof.authority_json,proof.binding_json,E.dig(asdict(proof)),head)
    def verified_record_json(self,stage):
        run=self.active();need(stage in NS.STAGES,'native stage')
        rec=self.executor._records[NS.STAGES.index(stage)];entry=self.executor._entries[rec['lease']['nonce']]
        manifest=self.executor.assert_artifact(entry['prepared_obj'],rec['lease'],rec['raw'],rec['plan_sha'],rec['artifact_sha'],rec['raw_sha'],require_settled=True)
        need(E.dig(manifest)==rec['artifact_sha'] and self.active()==run,'native record or authorization changed')
        return E.canon(rec)
    def active_proof(self):
        self.active();return self.final[1]
    def clock(self):
        self.active();return self.owner.clock()
    async def issue_locked(self,policy,ref,proof,live):
        need(policy is self.policy_get() and self.readback_epoch is None,'native issue identity')
        async with self.owner.lock:
            self.active()
            return policy.issue(ref,proof,live=live)
    def mark_readback_epoch(self,ref,epoch):
        p=self.policy_get()
        need(self.final is not None and self.final[0] is ref and self.readback_epoch is None and self.owner.lock.locked() and p.active is ref and p.native_attempt(p.permit).receipt_seen is True and p.native_attempt(p.permit).created_attempted is True,'native readback epoch')
        self.load(ref,epoch_override=epoch,first=False)
        self.readback_epoch=epoch

def get_native_port():
    need(PORT_RUNTIME_ENABLED is True and REAL_ENABLED is True and type(_NATIVE_PORT) is NativeEvidencePort,'native trusted host port disabled')
    return _NATIVE_PORT

def mount(original,fixture_root,executor,*,trusted_origin,explicit_auto_opt_in=False,policy_version=None,review_seconds=900,stage_timeout=60):
    if explicit_auto_opt_in is not True:return None
    need(REAL_ENABLED is True,'r189 candidate mount hard disabled')
    home=Path(fixture_root).resolve();source=Path(original.__file__).resolve().parent
    need(home.name=='fixture' and source.is_relative_to(home) and '02-nine-OFFLINE-REDACTED' in home.parts and str(home)==os.environ.get('HOME')==os.environ.get('SAYA_TYPED_REVIEW_LAB'),'auto_isolated_fixture_only')
    verified_executor(executor)
    need(E.hx(policy_version) and E.finite(review_seconds) and 120<review_seconds<=900 and E.finite(stage_timeout) and 0<stage_timeout<=60,'auto_fixture_mode_only')
    need(file_sha(SP.__file__)==PROVIDER_SHA and file_sha(CRR.__file__)==REVIEW_SHA and file_sha(C.__file__)==COMPACT_SHA,'auto_provider_pin')
    need(re.fullmatch(r'http://127\.0\.0\.1:[1-9][0-9]{0,4}',trusted_origin) is not None,'auto_origin_pin')
    app=original.app;owner=app.state.owner_memory;kb=original.kb_system;window=app.state.web_window
    need(not any(getattr(app.state,k,None) is not None for k in ('typed_background_delivery','typed_auto_offer','typed_auto_handoff')),'auto_exclusive_mount')
    store=kb._open_memory_v4_store_for_read()
    need(store is not None,'auto_native_store')
    def pathcheck(path):
        p=Path(path);need(p.resolve().is_relative_to(home) and not p.is_symlink(),'auto_isolated_state')
    for path in (owner.state_path,owner.path,kb.memory_use.path,kb.settings_path,store.path):pathcheck(path)
    def checkdb(conn):
        rows=[r[2] for r in conn.execute('PRAGMA database_list') if r[2]]
        need(bool(rows),'auto_native_db_identity')
        for p in rows:pathcheck(p)
    with owner.db() as db:checkdb(db)
    with store._connection() as db:checkdb(db)
    from saya_app.services import native_recent_authority_v3_DISABLED as NR
    guarded_runs={};permit_attempts=[];commit_attempts=[];terminal_records=[]
    recent_ready={};recent_records=[];recent_attempts=[];recent_service=[None]
    def eligibility_receipt(current,binding,scope,history,packet,candidate,settlements,*,base_only=False):
        verified_executor(executor)
        actual,state=executor.verified_records(current,binding,require_full=True)
        need(actual==settlements and state['trace']==history and state['eligible_shape_only'] is True and len(actual)==len(STAGES),'actual entire native settled chain mismatch')
        legacy=SP.SourceScopeScalarAutoProvider(NS.denied)
        expanded=legacy.build_typed_proposal(current,binding,candidate,E.canon(state['prior']['QUALIFY']))
        need(packet==(SP.CR.base_packet(expanded) if base_only else expanded),'actual typed packet changed')
        conditional=SP.CR.render_verified(current.text,E.L.source_evidence(current),*(state['prior'][k] for k in ('RELATION','SUPPORT','QUALIFY','QUALIFY_SUPPORT')))
        need(conditional['contract']['typed_extension']==expanded['conditional_extension'],'actual conditional extension changed')
        return E.canon({'schema':'r197-real-native-eligibility-v1','source_sha256':binding.digest,'scope_proof_sha256':E.dig(scope),'candidate_sha256':E.dig(candidate),'trace_sha256':E.dig(history),'artifacts':[{'stage':z['lease']['stage'],'artifact_sha256':z['artifact_sha'],'raw_sha256':z['raw_sha'],'settlement_sha256':E.dig(z['settlement'])} for z in actual],'auto_candidate_evidence_complete':True,'semantic_truth_proven':False,'write_authorized':False,'authorization':False})
    def proof_eligibility(proof,ref):
        c,b,at=load(ref,first=True)
        return eligibility_receipt(c,b,E.parse(proof.scope_json),E.parse(proof.trace_json),E.parse(proof.review_json)['packet'],E.parse(proof.candidate_json),E.parse(proof.settlements_json),base_only=True)
    def guarded_permit(ref,proof):
        permit_attempts.append(ref.source_id)
        verified_executor(executor)
        exact=guarded_runs.get(ref.source_id)
        need(exact is not None and exact[0]==E.dig(asdict(proof)) and len(exact[1])==len(STAGES),'auto_real_guard_permit_missing')
        for prepared,lease,raw,psha,asha,rsha,manifest_json in exact[1]:
            need(E.canon(executor.assert_artifact(prepared,lease,raw,psha,asha,rsha,require_settled=True))==manifest_json,'auto_real_guard_permit_artifact_changed')
        need(len(exact)==3 and proof_eligibility(proof,ref)==exact[2],'auto_integrated_permit_eligibility_changed')
        return True
    foreground=DeferredQuality(owner,lambda _:None,lambda _:None)
    trace=[];failures=[];records=[];current_lease={}
    def auth(request):
        need(request.headers.get('Origin')==trusted_origin and str(request.base_url).rstrip('/')==trusted_origin and request.headers.get('Host')==trusted_origin.removeprefix('http://'),'auto_request_origin')
        token=request.headers.get('X-Saya-Web-Window','');window.require(token);return E.sha(token)
    def window_live(expected):
        with window._lock:return bool(type(window._owner) is str and E.sha(window._owner)==expected)
    def activation_horizon():
        deadline=executor.current_activation_horizon();need(E.finite(deadline) and owner.clock()<deadline,'auto_root_activation_expired');return deadline
    def state():
        activation_horizon()
        epoch,floor,hfloor=O.read_owner_state(owner.state_path);st=owner.empty()
        need(bool(epoch) and st['epoch']==epoch and st['read_enabled'] is True and st['write_enabled'] is True and owner.observe_mode()=='auto' and not owner.restore_pending(),'auto_owner_authority')
        need(Path(kb.memory_use.path).is_file() and not Path(kb.memory_use.path).is_symlink(),'auto_memory_use_journal')
        disk=E.parse(Path(kb.settings_path).read_text());perm=kb.settings.get('_explicit_task_permission_version')
        need(type(perm) is str and re.fullmatch(r'(?:0|[a-f0-9]{32})',perm) is not None and disk.get('_explicit_task_permission_version')==perm and all(E.finite(z) for z in (floor,hfloor,owner.clock())),'auto_permission_revision')
        return epoch,floor,hfloor,kb.memory_use.snapshot(),perm
    def receipt_key(sid):return 'owner_group:'+G.digest(['owner_group_v1',sid])
    def source_rows(session):
        p=original.memory_manager._safe_session_path(session)
        need(bool(p) and Path(p).is_file() and not Path(p).is_symlink() and Path(p).resolve().is_relative_to(home) and original.memory_manager._is_web_session_file(session),'auto_source_path')
        before=Path(p).read_bytes();rows=original.memory_manager.load_session_full(session,make_current=False)
        need(before==Path(p).read_bytes(),'auto_source_race')
        return rows
    def exact_pair(rows,session,message):
        hits=[i for i,row in enumerate(rows) if (row.get('chat_runtime') or {}).get('request_id')==message]
        need(len(hits)==2 and hits[1]==hits[0]+1,'auto_source_pair_missing_duplicate')
        i=hits[0];part=rows[i:i+2]
        mid,text,received=previous_verified_web_user(part,session,kb.memory_use)
        need(mid==message and type(text) is str and O.eligible_text(text) and O.value_source_allowed(text) and type(part[1].get('content')) is str and bool(part[1]['content'].strip()),'auto_source_pair_not_verified')
        return text,received,E.dig(part),E.dig(rows[:i+2])
    def load(ref,*,epoch_override=None,first=False):
        need(policy.enabled and policy.active is ref and ref.source_id in policy.used,'auto_active_ref')
        a=ref.authority;b=B.BackgroundBinding(**E.parse(ref.binding_json));now=owner.clock()
        # After the sole successful commit epoch refresh, a known new epoch
        # is usable only for exact readback, never a new create/repair.
        expected=(a.epoch if epoch_override is None else epoch_override,a.floor,a.history_floor,a.memory_use_epoch,a.permission_version)
        need(state()==expected and window_live(a.window) and a.policy_nonce==policy.nonce and a.policy_version==policy.version and E.finite(now) and max(a.floor,a.history_floor)<min(a.admitted_at,b.received)<=now<min(a.absolute_deadline,b.review_deadline,b.retention_deadline,activation_horizon()),'auto_live_permission')
        text,received,pair,prefix=exact_pair(source_rows(b.session),b.session,b.message)
        need(E.sha(text)==a.source_sha256==b.digest and received==b.received and pair==b.delivery_sha and prefix==b.source_version and ref.source_id==G.source_id('web',OWNER,b.session,b.message),'auto_live_source_changed')
        if first:need(store.get_meta(receipt_key(ref.source_id)) is None,'auto_existing_source_writer')
        return G.VerifiedSource(b.message,text,received,received+O.TTL,received+O.REFERENCE_TTL),b,now
    def live(ref,*,epoch_override=None,first=False):
        try:load(ref,epoch_override=epoch_override,first=first);return True
        except (ValueError,HTTPException,OSError,RuntimeError,TypeError,KeyError):return False
    def ready_live(ref):
        # Queue selection occurs before policy.active assignment; no source
        # disclosure at this step. The first native read checks active ref.
        a=ref.authority
        try:
            return bool(state()==(a.epoch,a.floor,a.history_floor,a.memory_use_epoch,a.permission_version) and window_live(a.window) and owner.clock()<a.absolute_deadline and store.get_meta(receipt_key(ref.source_id)) is None)
        except (ValueError,HTTPException,OSError,RuntimeError,TypeError,KeyError):return False
    async def offer(req,request,session,allowed):
        identity=getattr(request.state,'typed_background_nonce',None)
        if identity is None:return False
        async with owner.lock:
            try:
                if control_intent(req.user_input) is not None:
                    policy.revoke();return False
                text=req.user_input;digest=E.sha(text)
                # Source whitelist is synthetic fixture isolation only, not
                # production importance/semantic classification.
                need(digest in SP.INPUT_SOURCE_IDS and req.memory_write_enabled is True and req.recall_mode!='off' and not req.attachments and not req.temporary_chat and not req.agent_ids and not req.agent_mode and not any(req.context.get(k) for k in ('project_id','role_mode','persona_id','saya_task_selection','saya_memory_reference','saya_research_reference')) and (not req.display_input or req.display_input.strip()==text.strip()) and not re.search('https?://',text,re.I) and O.eligible_text(text) and O.value_source_allowed(text),'auto_ingress_scope')
                ws=auth(request);st=state();mid=req.request_id;need(type(session) is str and re.fullmatch('[a-f0-9]{32}',mid) is not None,'auto_ingress_request')
                sid=G.source_id('web',OWNER,session,mid)
                need(store.get_meta(receipt_key(sid)) is None,'auto_existing_source_writer')
                at=owner.clock()
                policy.admit(identity,source_id=sid,channel='web',subject=OWNER,session=session,message=mid,source_sha=digest,window=ws,epoch=st[0],floor=st[1],history_floor=st[2],memory_use_epoch=st[3],permission_version=st[4],now=at,write_deadline=min(at+review_seconds,activation_horizon()),authorized=lambda:allowed() is True and auth(request)==ws and state()==st)
                trace.append({'event':'auto_original_ingress','source_id':sid,'execution_mode':MODE});return True
            except (ValueError,HTTPException,OSError,RuntimeError,TypeError,KeyError):
                policy.discard(identity);return False
    async def handoff(req,request,result):
        identity=getattr(request.state,'typed_background_nonce',None)
        async with owner.lock:
            try:
                row=policy.pending.get(identity)
                if row is None:return False
                sid,a,_=row
                ok=policy.handoff(identity,result,authorized=lambda:auth(request)==a.window and state()==(a.epoch,a.floor,a.history_floor,a.memory_use_epoch,a.permission_version) and store.get_meta(receipt_key(sid)) is None)
                # Diagnostic only: preserve exact native gate result and relevant
                # booleans; no raw source or operation text. Never converts a
                # false native transfer to true.
                native=result.get('deferred_retention') if type(result) is dict else None
                flags={k:bool(result.get(k)) for k in ('receipt','saved_automatically','saved_id','saved_ids','group_commit_receipt','automatic_group_receipt','write_opt_out','stop_read','restricted_context','memory_operation','today_plan','field_readback','joint_decision')} if type(result) is dict else {}
                trace.append({'event':'native_defer_handoff','source_id':sid,'claimed':ok,'execution_mode':MODE,'native_deferred':native if type(native) is dict else None,'native_stop_write':result.get('stop_write') if type(result) is dict else None,'native_retention_checked':result.get('retention_checked') if type(result) is dict else None,'native_retention_unconfirmed':result.get('retention_unconfirmed') if type(result) is dict else None,'native_public_lookup':result.get('public_lookup') if type(result) is dict else None,'native_blockers':flags});return ok
            except (ValueError,HTTPException,OSError,RuntimeError,TypeError,KeyError):policy.discard(identity);return False
    old=app.state.owner_memory_web_turn
    async def capture(req,request):
        identity=getattr(request.state,'typed_background_nonce',None)
        if identity is None:return await old(req,request)
        foreground.start(identity)
        try:return await old(req,request)
        finally:foreground.finish(identity,None,False)
    async def discard(identity):
        async with owner.lock:policy.discard(identity)
    async def delivered(req,request,identity):
        async with owner.lock:
            try:
                row=policy.pending.get(identity)
                if row is None:return
                sid,a,claimed=row
                need(claimed is True and getattr(request.state,'typed_background_nonce',None) is identity and (req.session_id,req.request_id)==(a.session,a.message),'auto_delivery_instance')
                ws=auth(request);st=state();text,received,pair,prefix=exact_pair(source_rows(a.session),a.session,a.message);now=owner.clock()
                need(E.sha(text)==a.source_sha256 and ws==a.window and st==(a.epoch,a.floor,a.history_floor,a.memory_use_epoch,a.permission_version) and store.get_meta(receipt_key(sid)) is None,'auto_delivery_authority')
                b=B.BackgroundBinding('web',OWNER,a.session,a.message,a.source_sha256,a.epoch,a.floor,a.history_floor,received,a.memory_use_epoch,prefix,a.permission_version,pair,ws,min(a.absolute_deadline,received+review_seconds,received+O.TTL,received+O.REFERENCE_TTL),received+min(O.TTL,O.REFERENCE_TTL),policy.nonce)
                ref=policy.delivered(identity,b,server_complete=True,pair_verified=lambda:exact_pair(source_rows(a.session),a.session,a.message)==(text,received,pair,prefix),authorized=lambda:auth(request)==ws and state()==st and store.get_meta(receipt_key(sid)) is None,now=now)
                trace.append({'event':'auto_server_delivered_enqueued','source_id':ref.source_id,'execution_mode':MODE})
                policy.schedule(foreground_idle=foreground.idle,review=review_diagnostic,commit=commit,recent_commit=commit_recent,live=lambda r:live(r) if policy.active is r else ready_live(r))
            except (ValueError,HTTPException,OSError,RuntimeError,TypeError,KeyError) as ex:
                policy.discard(identity);failures.append({'event':'delivery_pending','type':type(ex).__name__,'reason':str(ex)[:100]})
    async def review_diagnostic(ref):
        try:return await review(ref)
        except (ValueError,RuntimeError,OSError,asyncio.TimeoutError) as ex:
            # Only stable redacted code or exception type, never user text.
            message=str(ex);reason=message if re.fullmatch(r'[a-z0-9_:]{1,80}',message) else type(ex).__name__
            failures.append({'event':'native_review_aborted','source_id':ref.source_id,'execution_mode':MODE,'type':type(ex).__name__,'reason':reason})
            raise
    async def review(ref):
        provider=SP.SourceScopeScalarAutoProvider(NS.denied)
        guard_rows=[];guarded_runs.clear()
        stage_rows=[];history=[];raw_prior={};reviewers={};typed=None;env=None;auto_candidate=False
        async with owner.lock:
            current,binding,now=load(ref,first=True)
            candidate,scope=E.native_scope(current,binding);case=provider.build_scope_case(current,binding)
            need(case['scope_proof']==scope and case['candidate']==candidate,'auto_scope_provider_disagreement')
            if candidate is None:
                terminal_records.append({'schema':'r205-native-scope-unsupported-terminal-v1','source_id':ref.source_id,'scope':E.parse(E.canon(scope)),'binding':E.parse(E.canon(asdict(binding))),'at':now,'authorization':False});trace.append({'event':'native_scope_unsupported_pending','source_id':ref.source_id,'execution_mode':MODE});return None
            csha=E.dig(candidate);bsha=E.dig(asdict(binding));sh=E.dig({'grant':ref.binding_json,'source_sha256':binding.digest})
            history.append({'schema':'native-source-scope-proof-v1','scope_proof_sha256':E.dig(scope)})
        def fresh():
            c,b,at=load(ref,first=True);cand,sc=E.native_scope(c,b)
            need(c==current and b==binding and cand==candidate and sc==scope,'auto_scope_changed')
            return at
        for stage in STAGES:
            async with owner.lock:
                now=fresh(); remaining=min(ref.authority.absolute_deadline,binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until,activation_horizon())-now
                need(remaining>0,'auto_before_readiness_expired')
            await asyncio.wait_for(foreground.idle.wait(),timeout=min(90,remaining))
            async with owner.lock:
                now=fresh(); remaining=min(ref.authority.absolute_deadline,binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until,activation_horizon())-now
                need(remaining>0 and not foreground.foregrounds,'auto_before_readiness_authority')
            # No original source disclosed; cooling consumes no issued lease.
            try:
                ready=await asyncio.wait_for(executor.readiness(remaining_seconds=remaining),timeout=min(102,remaining))
                if ready is not True:failures.append({'event':'actual_prelease_readiness_false','source_id':ref.source_id,'stage':stage,'execution_mode':MODE})
                need(ready is True,'auto_real_prelease_not_ready')
            except (ValueError,RuntimeError,OSError,asyncio.TimeoutError) as ex:
                failures.append({'event':'actual_prelease_readiness_abort','source_id':ref.source_id,'stage':stage,'type':type(ex).__name__,'execution_mode':MODE})
                raise
            async with owner.lock:
                now=fresh();need(not foreground.foregrounds and not current_lease,'auto_lease_busy')
                # Read only the already-verified source-free owned child receipt;
                # actual conductor consumes this proof once and binds to lease/plan.
                ready_proof=executor.last_readiness_proof
                E.shape(ready_proof,('child_path','child_sha256','parent_path','parent_sha256','ready_at','ready_monotonic','source_free','model_request','authorization'))
                child_path=Path(ready_proof['child_path']);parent_path=Path(ready_proof['parent_path'])
                need(child_path.is_absolute() and parent_path.is_absolute() and child_path.parent==parent_path.parent==home.parent and not child_path.is_symlink() and not parent_path.is_symlink() and re.fullmatch(r'readiness-child-[0-9]{3}\.json',child_path.name) is not None and parent_path.name==child_path.name.replace('child','parent') and file_sha(child_path)==ready_proof['child_sha256'] and file_sha(parent_path)==ready_proof['parent_sha256'],'auto_readiness_proof_path_pin')
                child_proof=E.parse(child_path.read_text());parent_proof=E.parse(parent_path.read_text())
                need(ready_proof['source_free'] is True and ready_proof['model_request'] is False and ready_proof['authorization'] is False and child_proof['success'] is True and child_proof['source_free'] is True and child_proof['model_request'] is False and child_proof['authorization'] is False and child_proof['counters_before']==child_proof['counters_after'] and parent_proof['success'] is True and parent_proof['child_group_empty'] is True and parent_proof['child_proof_sha256']==ready_proof['child_sha256'],'auto_readiness_proof_not_verified')
                now=fresh();need(E.finite(ready_proof['ready_at']) and E.finite(ready_proof['ready_monotonic']) and ready_proof['ready_at']<=now and 0<=time.monotonic()-ready_proof['ready_monotonic']<=15,'auto_readiness_proof_stale')
                trace.append({'event':'actual_prelease_readiness_verified','source_id':ref.source_id,'stage':stage,'execution_mode':MODE,'readiness':E.parse(E.canon(ready_proof))})
                prepared=NS.prepare(stage,current,binding,raw_prior,history)
                need(prepared==NS.prepare(stage,current,binding,raw_prior,history) and prepared.stage==stage and prepared.source_sha256==binding.digest and prepared.stable_binding_sha256==bsha and prepared.candidate_sha256==csha and prepared.trace_sha256==E.dig(history) and prepared.wire_sha256==E.sha(prepared.wire_json) and E.canon(E.parse(prepared.wire_json))==prepared.wire_json,'auto_prepared_pin')
                now=fresh();expires=min(now+stage_timeout,ref.authority.absolute_deadline,binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until,activation_horizon())
                need(now<expires and not foreground.foregrounds and ready_proof['ready_at']<=now and 0<=time.monotonic()-ready_proof['ready_monotonic']<=15 and file_sha(child_path)==ready_proof['child_sha256'] and file_sha(parent_path)==ready_proof['parent_sha256'],'auto_stage_expired_or_readiness_changed')
                lease={'protocol':MODE,'host_schema_sha':prepared.schema_sha256,'old_template_sha':prepared.old_template_sha256,'prior_sha':prepared.prior_sha256,'packet_sha':prepared.packet_sha256,'nonce':secrets.token_hex(16),'stage':stage,'binding_sha':bsha,'candidate_sha':csha,'trace_sha':E.dig(history),'wire_sha':prepared.wire_sha256,'template_sha':prepared.template_sha256,'issued':now,'expires':expires}
                lease_json=E.canon(lease)
                current_lease.update(row=lease_json,phase='issued');trace.append({'event':'issued','execution_mode':MODE,**lease})
            async def mark(supplied,plan_sha):
                async with owner.lock:
                    at=fresh();need(E.canon(supplied)==lease_json and current_lease=={'row':lease_json,'phase':'issued'} and E.hx(plan_sha) and now<=at<expires and not foreground.foregrounds,'auto_stage_start')
                    current_lease.update(phase='running',plan_sha=plan_sha);trace.append({'event':'running','execution_mode':MODE,'nonce':lease['nonce'],'stage':stage,'plan_sha':plan_sha,'at':at});return True
            async def observation_live():
                async with owner.lock:
                    at=fresh()
                    need(current_lease.get('row')==lease_json and current_lease.get('phase')=='running' and now<=at<expires and not foreground.foregrounds and policy.active is ref and policy.permit is None,'observation_live_revoked_or_expired')
                    return True
            async def reserve_send(publish,wait_ack,cancel):
                # Only body-send window, not model response. Cancel marker
                # is written before releasing owner lock on failed grant/ACK.
                async with owner.lock:
                    try:
                        at=fresh()
                        need(current_lease.get('row')==lease_json and current_lease.get('phase')=='running' and now<=at<expires and not foreground.foregrounds and policy.active is ref and policy.permit is None,'prepost_native_revoked')
                        publish()
                        need(await asyncio.wait_for(wait_ack(),timeout=min(.25,max(.001,expires-owner.clock()))) is True,'prepost_body_ack_timeout')
                        at=fresh()
                        need(current_lease.get('row')==lease_json and current_lease.get('phase')=='running' and now<=at<expires and not foreground.foregrounds and policy.active is ref and policy.permit is None,'postsend_native_revoked')
                        return True
                    except BaseException:
                        cancel();raise
            async def settle(supplied,plan_sha,artifact_sha,raw_sha):
                async with owner.lock:
                    at=fresh();need(E.canon(supplied)==lease_json and current_lease.get('row')==lease_json and current_lease.get('phase')=='running' and current_lease.get('plan_sha')==plan_sha and E.hx(artifact_sha) and E.hx(raw_sha) and now<=at<expires and not foreground.foregrounds and policy.active is ref and policy.permit is None,'auto_stage_settle')
                    manifest=executor.assert_pending_settlement(prepared,lease,plan_sha,artifact_sha,raw_sha)
                    need(type(manifest) is dict and E.dig(manifest)==artifact_sha,'auto_real_unverified_settlement')
                    at=fresh();need(now<=at<expires and not foreground.foregrounds and policy.active is ref and policy.permit is None,'auto_native_settlement_after_artifact')
                    current_lease.update(phase='settled',artifact_sha=artifact_sha,raw_sha=raw_sha,settled_at=at)
                    trace.append({'event':'settled','execution_mode':MODE,'nonce':lease['nonce'],'stage':stage,'artifact_sha':artifact_sha,'raw_sha':raw_sha,'at':at})
                    return {'nonce':lease['nonce'],'lease_sha256':E.dig(lease),'plan_sha256':plan_sha,'artifact_sha256':artifact_sha,'raw_sha256':raw_sha,'native_settlement':True,'write_authorized':False,'settled_at':at}
            try:
                source_deadline=min(ref.authority.absolute_deadline,binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until)
                raw=await asyncio.wait_for(executor.execute(prepared,E.parse(lease_json),mark,settle,coverage_proof=E.parse(E.canon(scope)),current=current,binding=binding,trace=E.parse(E.canon(history)),source_deadline=source_deadline,activation_deadline=activation_horizon(),live_check=observation_live,reserve_send=reserve_send),timeout=max(.001,expires-owner.clock()))
                async with owner.lock:
                    at=fresh();need(type(raw) is str and current_lease.get('row')==lease_json and current_lease.get('phase')=='settled' and current_lease.get('raw_sha')==E.sha(raw) and now<=at<expires and not foreground.foregrounds,'auto_raw_not_settled')
                    manifest=executor.assert_artifact(prepared,lease,raw,current_lease['plan_sha'],current_lease['artifact_sha'],E.sha(raw),require_settled=True)
                    need(type(manifest) is dict and E.dig(manifest)==current_lease['artifact_sha'],'auto_real_artifact_manifest')
                    guard_rows.append((prepared,E.parse(lease_json),raw,current_lease['plan_sha'],current_lease['artifact_sha'],E.sha(raw),E.canon(manifest)))
                    # Preserve terminal invalid vs infrastructure unknown; no auto permit on refusal.
                    try:checked=NS.validate_stage(prepared,raw,current,binding,raw_prior,history)
                    except CRR.SemanticOutputInvalid as ex:
                        need(type(ex) is CRR.SemanticOutputInvalid and ex.code in CRR.SEMANTIC_INVALID_CODES and ex.code.startswith({'RELATION':'relation_','L':'utility_','SUPPORT':'support_'}.get(stage,'NOT_PERMITTED')),'auto_unrecognized_semantic_terminal')
                        fresh();need(not permit_attempts and not commit_attempts and not records and not guarded_runs and policy.permit is None,'semantic invalid terminal no authority')
                        terminal_records.append({'schema':'r197-native-semantic-invalid-terminal-v1','source_id':ref.source_id,'stage':stage,'reason':ex.code,'artifact_sha':current_lease['artifact_sha'],'raw_sha':E.sha(raw),'authorization':False})
                        trace.append({'event':'known_semantic_invalid_terminal','stage':stage,'source_id':ref.source_id,'reason':ex.code,'execution_mode':MODE});return None
                    need(checked['native_settlement'] is False and checked['write_authorized'] is False and checked['raw_sha256']==E.sha(raw),'semantic validator no authority')
                    actual,state=executor.verified_records(current,binding)
                    need(len(actual)==len(history) and actual[-1]['prepared']==asdict(prepared) and actual[-1]['lease']==lease and actual[-1]['raw']==raw and actual[-1]['artifact_manifest']==manifest and actual[-1]['settled_at']==current_lease['settled_at'],'native settled record exact')
                    stage_rows=actual
                    if state['pending'] is not None:
                        need(state['pending']==stage and checked['positive_for_next_mock_stage'] is not True,'semantic pending disagreement')
                        terminal_records.append({'schema':'r197-native-semantic-pending-v1','source_id':ref.source_id,'stage':stage,'trace':state['trace'],'settled_prefix':actual,'authorization':False})
                        trace.append({'event':'semantic_pending','stage':stage,'source_id':ref.source_id,'execution_mode':MODE});return None
                    need(checked['positive_for_next_mock_stage'] is True and state['prior'].get(stage)==checked['parsed'],'actual semantic gate disagreement')
                    value=checked['parsed']
                    if stage=='I':
                        auto_candidate=checked['auto_importance_candidate'] is True
                        trace.append({'event':'importance_route_review','source_id':ref.source_id,'stage':stage,'execution_mode':MODE,'auto_importance_candidate':auto_candidate})
                    recent_route=NS.is_recent(state['prior'],candidate)
                    if not recent_route and stage in CRR.STAGES:
                        packet=typed if stage=='QUALIFY_SUPPORT' else None
                        evaluated=provider.validate_audit(stage,raw,current,binding,candidate,raw_prior,packet)
                        need(evaluated['accepted_review_evidence'] is True and evaluated['write_authorized'] is False and evaluated['semantic_truth_proven'] is False,'auto_review_contract')
                        audit={'schema':'same-model-reference-free-split-contract-review-v1','stage':stage,'source_sha256':binding.digest,'candidate_sha256':csha,'input_sha256':lease['wire_sha'],'output_sha256':E.sha(raw),'review':evaluated}
                        reviewers[stage]={'stage':stage,'verifier_sha256':REVIEW_SHA,'mode':'same_model_reference_free_recheck','input_sha256':lease['wire_sha'],'output_sha256':E.sha(raw),'verdict':'SUPPORTED','audit_sha256':E.dig(audit),'audit_json':E.canon(audit)}
                    if not recent_route and stage=='QUALIFY':
                        typed=provider.build_typed_proposal(current,binding,candidate,raw)
                        reviewed=B.compile_background(current=current,binding=binding,guard=lambda:load(ref,first=True),typed_proposal=SP.CR.base_packet(typed))
                        need(reviewed.get('structural_shape_valid') is True and reviewed.get('write_authorized') is False and type(reviewed.get('review_envelope_json')) is str,'auto_typed_pending')
                        env=E.parse(reviewed['review_envelope_json'])
                    raw_prior=state['prior'];history=state['trace'];fresh()
            finally:
                async with owner.lock:
                    if current_lease.get('row')==lease_json:current_lease.clear()
        async with owner.lock:
            now=fresh()
            if NS.is_recent(raw_prior,candidate):
                actual,state=executor.verified_records(current,binding)
                need(actual==stage_rows and state['recent_review_complete_shape_only'] is True and state['eligible_shape_only'] is False and state['trace']==history and len(guard_rows)==len(STAGES) and len(actual)==len(STAGES),'recent actual complete native ledger')
                def exact_guard(stage,row,prior):
                    idx=STAGES.index(stage);prepared,lease,raw,psha,asha,rsha,mj=guard_rows[idx]
                    return bool(row==actual[idx] and row['lease']==lease and row['raw']==raw and E.canon(executor.assert_artifact(prepared,lease,raw,psha,asha,rsha,require_settled=True))==mj)
                # Even read-only review completion must independently recheck all actual artifacts.
                for stage,row in zip(STAGES,actual):need(exact_guard(stage,row,raw_prior) is True,'recent review actual artifact changed')
                now=fresh()
                original_auto=bool(auto_candidate is True and SP.importance_auto_candidate(raw_prior['I']) and raw_prior['I']['c1']['v']=='USEFUL')
                need(state['recent_complete_shape_only'] is original_auto,'recent original auto qualification disagreement')
                need(not permit_attempts and not commit_attempts and not records and not guarded_runs and policy.permit is None and ref.source_id not in recent_ready,'recent separate authority')
                if not original_auto:
                    trace.append({'event':'review_complete_no_auto_authority','source_id':ref.source_id,'execution_mode':MODE,'trace_sha':E.dig(history),'settled_stages':[z['lease']['stage'] for z in stage_rows],'route':'recent_review_only','write_authorized':False})
                    return None
                projection=NR.build_projection(source=current.text,binding=asdict(binding),candidate=candidate,rows=E.L.source_evidence(current),records=actual,verify_artifact=exact_guard,now=now)
                need(not permit_attempts and not commit_attempts and not records and not guarded_runs and policy.permit is None and ref.source_id not in recent_ready,'recent separate authority')
                recent_ready[ref.source_id]=(ref,projection,tuple(guard_rows),actual,candidate,scope)
                trace.append({'event':'recent_integrated_final_evidence_verified','source_id':ref.source_id,'execution_mode':MODE,'projection_sha256':E.dig(projection),'write_authorized':False})
                return NR.RecentReview(E.canon(projection))
            need(type(env) is dict,'auto_missing_review')
            need(len(guard_rows)==len(STAGES),'auto_real_guard_count')
            for prepared,lease,raw,psha,asha,rsha,manifest_json in guard_rows:
                need(E.canon(executor.assert_artifact(prepared,lease,raw,psha,asha,rsha,require_settled=True))==manifest_json,'auto_real_artifact_changed')
            now=fresh()
            if auto_candidate is not True:
                # Review-only route cannot construct AutomaticEvidence,
                # populate guarded_runs, or issue native commit permit.
                trace.append({'event':'review_complete_no_auto_authority','source_id':ref.source_id,'execution_mode':MODE,'trace_sha':E.dig(history),'settled_stages':[z['lease']['stage'] for z in stage_rows]})
                return None
            eligible=eligibility_receipt(current,binding,scope,history,typed,candidate,stage_rows)
            now=fresh()
            body=SP.CR.render_verified(current.text,E.L.source_evidence(current),*(raw_prior[k] for k in ("RELATION","SUPPORT","QUALIFY","QUALIFY_SUPPORT")))["body"]
            need(0<len(body)<=480 and E.O.value_source_allowed(body),"r206_conditional_render_unsafe")
            proof=E.AutomaticEvidence(E.canon(asdict(ref.authority)),ref.binding_json,E.canon(scope),E.canon(candidate),E.canon(env),E.canon(history),E.canon(stage_rows),E.canon(reviewers),body,MODE)
            _NATIVE_PORT.bind_final(ref,proof,current,binding,source_deadline)
            E.validate(proof,current,'web',OWNER,binding.session,now)
            need(proof_eligibility(proof,ref)==eligible,'auto_integrated_final_eligibility_changed')
            guarded_runs[ref.source_id]=(E.dig(asdict(proof)),tuple(guard_rows),eligible)
            trace.append({'event':'auto_integrated_final_eligibility_verified','source_id':ref.source_id,'execution_mode':MODE,'eligibility_sha':E.sha(eligible),'write_authorized':False})
            records.append({'source_id':ref.source_id,'execution_mode':MODE,'proof':asdict(proof),'decision_sha':E.dig(asdict(proof)),'eligibility_receipt':E.parse(eligible),'eligibility_sha':E.sha(eligible)})
            return proof
    async def commit_recent(ref,review):
        need(type(review) is NR.RecentReview and ref.source_id in recent_ready and policy.active is ref and policy.permit is None,'private recent review reference')
        saved=recent_ready[ref.source_id];r,projection,grows,actual,candidate,scope=saved
        need(r is ref and E.canon(projection)==review.projection_json,'exact recent review identity')
        def verify_projection(ref2,p):
            if ref2 is not ref or p!=projection or policy.active is not ref or policy.permit is not None:return False
            c,b,now=load(ref,first=True);a,st=executor.verified_records(c,b)
            need(a==actual and st['recent_complete_shape_only'] is True and st['recent_review_complete_shape_only'] is True and SP.importance_auto_candidate(st['prior']['I']) and st['prior']['I']['c1']['v']=='USEFUL' and st['eligible_shape_only'] is False and E.native_scope(c,b)==(candidate,scope),'recent guarded source/stages changed')
            def exact_guard(stage,row,prior):
                idx=STAGES.index(stage);prepared,lease,raw,psha,asha,rsha,mj=grows[idx]
                return bool(row==a[idx] and row['lease']==lease and row['raw']==raw and E.canon(executor.assert_artifact(prepared,lease,raw,psha,asha,rsha,require_settled=True))==mj)
            return NR.build_projection(source=c.text,binding=asdict(b),candidate=candidate,rows=E.L.source_evidence(c),records=a,verify_artifact=exact_guard,now=now)==p
        recent_attempts.append(ref.source_id)
        try:
            need(recent_service[0] is None,'single isolated recent commit only')
            recent_service[0]=NR.NativeRecentCommit(owner,policy,window,foreground,home,lambda ref2:load(ref2,first=True),verify_projection)
            receipt=await recent_service[0].commit(ref,projection)
            recent_records.append({'receipt':receipt,'binding':E.parse(ref.binding_json),'candidate':candidate,'scope':scope,'source_evidence':E.L.source_evidence(load(ref,first=True)[0]),'committed_at':owner.clock()})
            return receipt
        finally:recent_ready.pop(ref.source_id,None)
    async def commit(ref,proof,permit):
        commit_attempts.append(ref.source_id)
        async with owner.lock:
            # Existing lock order, no model or I/O await under locks.
            with kb._memory_write_lock,window._lock,kb.memory_use.bind():
                current,binding,now=load(ref,first=True)
                need(not foreground.foregrounds and O.independent_of_catalog(owner,current.text,owner.items(scene_text=current.text)),'auto_catalog_conflict')
                meta=E.validate(proof,current,'web',OWNER,binding.session,now)
                prior=guarded_runs.pop(ref.source_id,None)
                need(prior is not None and prior[0]==E.dig(asdict(proof)) and len(prior[1])==len(STAGES),'auto_real_permit_guard_missing')
                verified_executor(executor)
                for prepared,lease,raw,psha,asha,rsha,manifest_json in prior[1]:
                    need(E.canon(executor.assert_artifact(prepared,lease,raw,psha,asha,rsha,require_settled=True))==manifest_json,'auto_real_precommit_artifact_changed')
                need(len(prior)==3 and proof_eligibility(proof,ref)==prior[2],'auto_integrated_precommit_eligibility_changed')
                need(live(ref) is True and not foreground.foregrounds,'auto_real_after_artifact_authority')
                env=E.parse(proof.review_json)
                meaning=G.GroupMeaning('knowledge','assertion',proof.body,proof.body[:80],tuple(G.EvidenceSpan(current,e['start'],e['end'],'assertion') for e in env['evidence']),typed_auto_v1=E.canon(meta))
                def allowed():return live(ref) and not foreground.foregrounds
                def exact(extra_epoch=None):
                    return G.read_automatic_receipt(owner,channel='web',subject=OWNER,session=binding.session,current=current,proof=proof,permit=permit,authorized=allowed if extra_epoch is None else lambda:live(ref,epoch_override=extra_epoch) and not foreground.foregrounds)
                def persist(repair=False):
                    return G.persist_group(owner,channel='web',subject=OWNER,bot_id=None,session=binding.session,current=current,meanings=(meaning,),now=owner.clock(),floor=max(binding.floor,binding.history_floor),authorized=allowed,allowed_text=O.value_source_allowed,automatic=True,complete=True,repair_only=repair,automatic_evidence=proof,automatic_permit=permit)
                outcome=None
                try:outcome=persist()
                except Exception:
                    try:committed=exact()
                    except Exception:return {'status':'commit_unknown_no_retry','execution_mode':MODE}
                    if committed is None:return {'status':'transaction_rejected_or_unknown_no_retry','execution_mode':MODE}
                else:
                    try:committed=exact()
                    except Exception:return {'status':'commit_unknown_no_retry','execution_mode':MODE}
                    if committed is None:return {'status':'commit_unknown_no_retry','execution_mode':MODE}
                repair_attempted=False
                if outcome is None or not outcome.context_ready or not outcome.complete or outcome.replayed:
                    # Only existing exact receipt, repair-only, no create.
                    trace.append({'event':'committed_needs_index_repair','source_id':ref.source_id,'item':committed,'execution_mode':MODE})
                    repair_attempted=True
                    try:repaired=persist(True)
                    except Exception:return {'status':'committed_needs_index_repair','items':[committed],'execution_mode':MODE}
                    if not repaired.context_ready or not repaired.complete or not repaired.replayed:return {'status':'committed_needs_index_repair','items':[committed],'execution_mode':MODE}
                need(allowed() is True,'auto_postindex_permission_changed')
                try:
                    owner.refresh_epoch()
                    after=state();need(after[0]!=binding.epoch and after[1:]==(binding.floor,binding.history_floor,binding.memory_use_epoch,binding.permission_version),'auto_epoch_changed_unknown')
                    _NATIVE_PORT.mark_readback_epoch(ref,after[0])
                    need(exact(after[0])==committed,'auto_epoch_readback')
                except Exception:
                    return {'status':'committed_needs_epoch_repair','items':[committed],'execution_mode':MODE}
                # Synthetic actual guarded model evidence, no production authority.
                return {'status':'committed_synthetic_real_host_strict_native_split_v1','items':[committed],'execution_mode':MODE,'repair_attempted':repair_attempted,'epoch_after':after[0],'decision_sha':meta['decision_sha']}
    global _NATIVE_PORT
    need(_NATIVE_PORT is None,'native port already mounted')
    _NATIVE_PORT=NativeEvidencePort(home,policy_version,guarded_permit,executor,owner,lambda:policy,load,foreground)
    try:
        policy=P.OrdinaryPolicy(enabled=True,fixture_root=home,policy_version=policy_version,reviewer_shas={'SUPPORT':REVIEW_SHA,'QUALIFY_SUPPORT':REVIEW_SHA},execution_mode=MODE,real_guard_check=guarded_permit)
    except BaseException:
        _NATIVE_PORT=None;raise
    app.state.owner_memory_web_turn=capture
    app.state.typed_auto_offer=offer
    app.state.typed_auto_handoff=handoff
    app.state.typed_background_delivery=delivered
    app.state.typed_background_discard=discard
    app.state.typed_background_foreground=foreground
    def terminal_state():
        return {'lease_empty':not current_lease,'guarded_runs_empty':not guarded_runs,'permit_absent':policy.permit is None,'active_absent':policy.active is None,'worker_absent':policy.worker is None,'queue_empty':not policy.ready and not policy.pending,'permit_attempts':len(permit_attempts),'commit_attempts':len(commit_attempts),'recent_commit_attempts':len(recent_attempts),'recent_permit_absent':not recent_ready and (recent_service[0] is None or recent_service[0].ledger.pending is None)}
    return {'policy':policy,'foreground':foreground,'trace':trace,'failures':failures,'proof_records':records,'execution_mode':MODE,'terminal_records':terminal_records,'recent_records':recent_records,'terminal_state':terminal_state}
