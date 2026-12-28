'''Default-off synthetic-only ordinary ingress writer ownership.

Pure in-process contract. No public route, model executor, database, durable
queue or real-world authority is created here. A future trusted host mount
must supply verified native ingress/delivery/current-state and independent
review callbacks. No model or client can issue these capabilities.
'''
import asyncio,inspect,os,secrets,math
from dataclasses import asdict,dataclass
from pathlib import Path
from . import owner_memory_automatic_evidence as E

def need(v,why):E.need(v,why)
@dataclass(frozen=True)
class Ref:
    authority:E.IngressAuthority
    binding_json:str
    source_id:str

@dataclass(frozen=True)
class _CommitPermit:
    policy:object
    ref:Ref
    decision_sha:str
    challenge:str

class OrdinaryPolicy:
    # Constructor remains default-off and environment-bound. Even configured
    # synthetic mode will not accept a reviewer whose pinned code identity is
    # not explicitly trusted by the future actual host.
    def __init__(self,*,enabled=False,fixture_root=None,policy_version=None,reviewer_shas=None,execution_mode=None,real_guard_check=None):
        self.enabled=False;self.pending={};self.ready=[];self.used=set()
        self.active=None;self.permit=None;self.worker=None;self.results=[]
        if enabled is not True:return
        p=Path(fixture_root).resolve()
        if execution_mode==E.HOST_STRICT_MODE:
            from . import owner_memory_native_evidence_v1 as native
            need(p.name=='fixture' and p.is_dir() and not Path(fixture_root).is_symlink()
                 and str(p)==os.environ.get('HOME')==os.environ.get('SAYA_TYPED_REVIEW_LAB'),
                 'r197_fixture_only')
            native.require_mount(p,policy_version,reviewer_shas,real_guard_check)
            self._native_root=p
            self._native_issued=set()
            self._native_attempt=None
        else:
            need(p.name=='fixture' and p.is_dir() and ((execution_mode==E.MANUAL_MODE and 'r174-auto-host-runs' in p.parts) or (execution_mode==E.REAL_MODE and 'r177d-compact-real-auto-host-runs' in p.parts) or (execution_mode==E.INTEGRATED_MODE and 'r178-integrated-utility-real-auto-host-runs' in p.parts) or (execution_mode==E.COMBINED_MODE and 'r179b-combined-utility-real-auto-host-runs' in p.parts) or (execution_mode in (E.BATCH_NINE_MODE,E.BATCH_SIX_MODE) and 'r180-paired-fact-runs' in p.parts) or (execution_mode==E.SPLIT_MODE and 'r189-objective-native-run-v2' in p.parts)) and str(p)==os.environ.get('HOME')==os.environ.get('SAYA_TYPED_REVIEW_LAB'),'auto_fixture_only')
            need(execution_mode in (E.MANUAL_MODE,E.REAL_MODE,E.INTEGRATED_MODE,E.COMBINED_MODE,E.BATCH_NINE_MODE,E.BATCH_SIX_MODE,E.SPLIT_MODE) and E.hx(policy_version) and type(reviewer_shas) is dict and set(reviewer_shas)=={'SUPPORT','QUALIFY_SUPPORT'} and all(E.hx(v) for v in reviewer_shas.values()),'auto_policy_pins')
            need((execution_mode==E.MANUAL_MODE and real_guard_check is None) or (execution_mode in (E.REAL_MODE,E.INTEGRATED_MODE,E.COMBINED_MODE,E.BATCH_NINE_MODE,E.BATCH_SIX_MODE,E.SPLIT_MODE) and callable(real_guard_check)),'auto_real_guard_check_required')
        self.real_guard_check=real_guard_check
        self.enabled=True;self.version=policy_version;self.execution_mode=execution_mode
        self.reviewers=dict(reviewer_shas);self.nonce=secrets.token_hex(16)
        self.wake=asyncio.Event()

    def admit(self,identity,*,source_id,channel,subject,session,message,source_sha,window,epoch,memory_use_epoch,permission_version,floor,history_floor,now,write_deadline,authorized):
        # Actual inbound callback, before old native prepare. No source text
        # stored here, and a request_id alone cannot serve as server identity.
        need(self.enabled and type(identity) is object and callable(authorized) and authorized() is True,'auto_ingress_not_authorized')
        need(channel=='web' and all(type(v) is str and bool(v) for v in (subject,session,message,epoch,memory_use_epoch,permission_version)) and all(E.hx(v) for v in (source_id,source_sha,window)) and all(E.finite(v) for v in (now,floor,history_floor,write_deadline)) and max(floor,history_floor)<now<write_deadline<=now+900,'auto_ingress_identity')
        need(identity not in self.pending and source_id not in self.used and len(self.pending)+len(self.ready)<8 and all(v[0]!=source_id for v in self.pending.values()),'auto_ingress_duplicate')
        a=E.IngressAuthority(self.nonce,self.version,'ordinary_background_auto_v1',channel,subject,session,message,source_sha,window,epoch,memory_use_epoch,permission_version,floor,history_floor,now,write_deadline)
        self.pending[identity]=(source_id,a,False)
        return a

    def handoff(self,identity,result,*,authorized):
        # Only the original native defer_ordinary branch can transfer writer
        # ownership. Explicit/control/correction and every other result leave
        # the old owner path untouched; no new background writer starts.
        row=self.pending.get(identity)
        if row is None:return False
        source_id,a,claimed=row
        d=result.get('deferred_retention') if type(result) is dict else None
        ok=bool(not claimed and authorized() is True and type(d) is dict and set(d)=={'at','epoch','floor','history_floor'} and result.get('stop_write') is True and result.get('retention_checked') is True and result.get('retention_unconfirmed') is True and result.get('public_lookup') is False and not any(result.get(k) for k in ('receipt','saved_automatically','saved_id','saved_ids','group_commit_receipt','automatic_group_receipt','write_opt_out','stop_read','restricted_context','memory_operation','today_plan','field_readback','joint_decision')) and d['epoch']==a.epoch and d['floor']==a.history_floor and d['history_floor']==a.floor and E.finite(d['at']) and a.admitted_at<=d['at']<min(a.absolute_deadline,a.admitted_at+120))
        if not ok:
            self.pending.pop(identity,None);return False
        self.pending[identity]=(source_id,a,True)
        return True

    def delivered(self,identity,binding,*,server_complete,pair_verified,authorized,now):
        # Only actual native outer stream normal completion and same original
        # request instance may enqueue. Client ID, preview or raw replay fail.
        row=self.pending.pop(identity,None)
        need(self.enabled and row is not None and row[2] is True and server_complete is True and pair_verified() is True and authorized() is True,'auto_delivered_without_handoff')
        source_id,a,_=row
        need(type(binding) is E.B.BackgroundBinding and (binding.channel,binding.subject,binding.session,binding.message,binding.digest,binding.epoch,binding.memory_use_epoch,binding.permission_version,binding.admitted_window,binding.floor,binding.history_floor)==(a.channel,a.subject,a.session,a.message,a.source_sha256,a.epoch,a.memory_use_epoch,a.permission_version,a.window,a.floor,a.history_floor) and E.hx(binding.delivery_sha) and E.hx(binding.source_version) and E.finite(now) and max(a.floor,a.history_floor)<min(a.admitted_at,binding.received) and math.floor(a.admitted_at)<=binding.received<=now<min(a.admitted_at+120,binding.received+120,a.absolute_deadline,binding.review_deadline,binding.retention_deadline),'auto_delivery_binding')
        need(source_id==E.G.source_id(a.channel,a.subject,a.session,a.message) and source_id not in self.used and len(self.used)<128 and len(self.ready)<8,'auto_delivery_duplicate')
        ref=Ref(a,E.canon(asdict(binding)),source_id);self.used.add(source_id);self.ready.append(ref);self.wake.set()
        return ref

    def discard(self,identity):self.pending.pop(identity,None)
    def revoke(self):
        self.pending.clear();self.ready.clear();self.active=None;self.permit=None
        if hasattr(self,'_native_attempt'):self._native_attempt=None
        # Deliberately keep consumed source IDs, no resurrection on re-enable.

    def issue(self,ref,proof,*,live):
        # Trusted host only, from current active job after all settled stages
        # and both independent audit records; a model/HTTP response cannot issue.
        need(self.enabled and self.active is ref and self.permit is None and type(proof) is E.AutomaticEvidence and proof.execution_mode==self.execution_mode and proof.authority_json==E.canon(asdict(ref.authority)) and proof.binding_json==ref.binding_json and live() is True,'auto_live_authority')
        if self.execution_mode in (E.REAL_MODE,E.INTEGRATED_MODE,E.COMBINED_MODE,E.BATCH_NINE_MODE,E.BATCH_SIX_MODE,E.SPLIT_MODE):
            need(self.real_guard_check(ref,proof) is True and self.active is ref and self.permit is None and live() is True,'auto_real_guard_permit_denied')
        records=E.parse(proof.reviewers_json)
        need(type(records) is dict and {k:v.get('verifier_sha256') for k,v in records.items()}==self.reviewers,'auto_reviewer_pin')
        if self.execution_mode==E.HOST_STRICT_MODE:
            from . import owner_memory_native_evidence_v1 as native
            native.require_issue(self,ref,proof,live)
        permit=_CommitPermit(self,ref,E.dig(asdict(proof)),secrets.token_hex(16))
        if self.execution_mode==E.HOST_STRICT_MODE:
            self._native_attempt=(permit,native.Attempt())
        self.permit=permit
        return permit

    def native_attempt(self,permit):
        need(type(permit) is _CommitPermit and permit is self.permit and permit.policy is self
             and self.active is permit.ref and self.execution_mode==E.HOST_STRICT_MODE
             and self._native_attempt is not None and self._native_attempt[0] is permit
             and permit.ref.source_id in self._native_issued,'r197_attempt_unbound')
        return self._native_attempt[1]

    def permit_live(self,permit,proof,live):
        if type(proof) is E.AutomaticEvidence and proof.execution_mode==E.HOST_STRICT_MODE:
            if not self.enabled or self.permit is not permit or self.active is None:
                return False
            self.native_attempt(permit)
            from . import owner_memory_native_evidence_v1 as native
            native.require_mount(self._native_root,self.version,self.reviewers,self.real_guard_check)
        return bool(self.enabled and self.permit is permit and self.active is permit.ref and type(proof) is E.AutomaticEvidence and proof.execution_mode==self.execution_mode and permit.decision_sha==E.dig(asdict(proof)) and live() is True)

    async def drain(self,*,foreground_idle,review,commit,live,recent_commit=None):
        # One internal task after delivery. No manual run route, no retry,
        # no state/authority creation while awaiting model/cooling.
        need(self.enabled and inspect.iscoroutinefunction(review) and inspect.iscoroutinefunction(commit) and callable(live),'auto_worker_contract')
        this=asyncio.current_task()
        need(self.worker is None or self.worker is this,'auto_single_worker')
        self.worker=this
        try:
            while self.ready:
                await foreground_idle.wait()
                if not self.ready:break
                ref=self.ready.pop(0)
                if live(ref) is not True:
                    self.results.append((ref.source_id,'revoked'));continue
                self.active=ref
                try:
                    proof=await review(ref)
                    # Separate recent authority, never pass this object to durable issue/commit.
                    if recent_commit is not None:
                        from . import native_recent_authority_v3_DISABLED as recent
                        if type(proof) is recent.RecentReview:
                            need(inspect.iscoroutinefunction(recent_commit) and self.active is ref and live(ref) is True and self.permit is None,'recent active policy authority')
                            result=await recent_commit(ref,proof)
                            self.results.append((ref.source_id,result));continue
                    if self.active is not ref or live(ref) is not True or type(proof) is not E.AutomaticEvidence:
                        self.results.append((ref.source_id,'pending'));continue
                    if self.execution_mode==E.HOST_STRICT_MODE:
                        from . import owner_memory_native_evidence_v1 as native
                        permit=await native._trusted_conductor().issue_locked(self,ref,proof,lambda:live(ref))
                    else:
                        permit=self.issue(ref,proof,live=lambda:live(ref))
                    result=await commit(ref,proof,permit)
                    self.results.append((ref.source_id,result))
                except (ValueError,RuntimeError,OSError,asyncio.TimeoutError):
                    self.results.append((ref.source_id,'pending_or_unknown_no_retry'))
                finally:
                    self.permit=None;self.active=None
                    if self.execution_mode==E.HOST_STRICT_MODE:self._native_attempt=None
        finally:self.worker=None

    def schedule(self,**callbacks):
        need(self.enabled and bool(self.ready),'auto_schedule_without_delivery')
        if self.worker is not None and not self.worker.done():return self.worker
        self.worker=asyncio.create_task(self.drain(**callbacks));return self.worker
