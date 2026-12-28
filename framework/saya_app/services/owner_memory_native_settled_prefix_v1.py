"""r197 native chain record validation; runtime hard-disabled.
This checks content/identity/time/semantic consistency, never proves a caller's
alleged transport happened. An actual conductor must drive mark/settle under live
native lock and independently verify each real artifact from exact files.
There is deliberately no callable accepting alleged real settlement to dispatch."""
from dataclasses import dataclass,asdict
from . import owner_memory_automatic_evidence as E
from . import owner_memory_native_host_strict_v1 as P
from . import owner_memory_native_host_strict_guard_v1 as G
MODE=P.MODE
STAGES=P.STAGES
ART_SCHEMA="r197-native-host-strict-guard-artifact-v1"
SETTLE_SCHEMA="r197-native-settlement-v1"
need=E.need
ART_KEYS=("schema","scope_proof_sha256","nonce","lease_sha256","plan_sha256","raw_index_sha256","raw_sse_sha256","meta_sha256","wire_sha256","telemetry_sha256","raw_sha256","prepost_request_sha256","prepost_grant_sha256","prepost_sent_sha256","prepost_host_confirm_sha256","stage","job_sha256","owned_exit_sha256","readiness_link_sha256")
SETTLE_KEYS=("schema","job_sha256","source_sha256","binding_sha256","candidate_sha256","nonce","stage","lease_sha256","plan_sha256","artifact_sha256","raw_sha256","settled_at","previous_settlement_sha256","native_settlement","write_authorized")
ROW_KEYS=("lease","plan_sha","artifact_sha","raw_sha","settled_at","raw","wire_json","artifact_manifest","prepared","settlement")

@dataclass(frozen=True)
class PrefixIdentity:
    job_sha256:str;source_sha256:str;binding_sha256:str;candidate_sha256:str
    scope_sha256:str;deadline:float;received:float

def identity(current,binding,job_sha,deadline):
    candidate,scope=E.native_scope(current,binding)
    need(candidate is not None and E.hx(job_sha) and E.finite(deadline) and binding.received<deadline<=min(binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until) and deadline<=binding.received+900,"prefix identity")
    return PrefixIdentity(job_sha,binding.digest,E.dig(asdict(binding)),E.dig(candidate),E.dig(scope),deadline,binding.received)

def seed(ident):
    need(type(ident) is PrefixIdentity,"identity type")
    return E.dig({"schema":"r197-native-settled-prefix-seed-v1",**asdict(ident)})

def expected_settlement(ident,record,previous):
    le=record["lease"];a=record["artifact_manifest"]
    return {"schema":SETTLE_SCHEMA,"job_sha256":ident.job_sha256,"source_sha256":ident.source_sha256,"binding_sha256":ident.binding_sha256,"candidate_sha256":ident.candidate_sha256,"nonce":le["nonce"],"stage":le["stage"],"lease_sha256":E.dig(le),"plan_sha256":record["plan_sha"],"artifact_sha256":E.dig(a),"raw_sha256":E.sha(record["raw"]),"settled_at":record["settled_at"],"previous_settlement_sha256":previous,"native_settlement":True,"write_authorized":False}

def verify_shape(record,ident,current,binding,prior,trace,previous,*,now,last):
    """Untrusted-shape validation only. Do not use alone for dispatch or commit."""
    E.shape(record,ROW_KEYS)
    need(type(ident) is PrefixIdentity and ident==identity(current,binding,ident.job_sha256,ident.deadline),"scope identity mismatch")
    stage=STAGES[len(prior)]
    p=record["prepared"];le=record["lease"];a=record["artifact_manifest"];settle=record["settlement"]
    E.shape(a,ART_KEYS);E.shape(settle,SETTLE_KEYS)
    need(a["schema"]==ART_SCHEMA and a["stage"]==stage and a["job_sha256"]==ident.job_sha256 and a["scope_proof_sha256"]==ident.scope_sha256,"artifact mode, stage, job or scope changed")
    for k in set(ART_KEYS)-{"schema","stage","nonce"}:need(E.hx(a[k]),"artifact hash shape")
    need(settle["schema"]==SETTLE_SCHEMA and settle["native_settlement"] is True and settle["write_authorized"] is False,"wrong settlement role")
    need(record["wire_json"]==p["wire_json"] and E.sha(record["wire_json"])==p["wire_sha256"]==a["wire_sha256"] and record["raw_sha"]==E.sha(record["raw"])==a["raw_sha256"] and record["plan_sha"]==a["plan_sha256"] and record["artifact_sha"]==E.dig(a) and a["nonce"]==le["nonce"] and a["lease_sha256"]==E.dig(le),"raw/wire/artifact/plan linkage")
    need(settle==expected_settlement(ident,record,previous),"settlement exact linkage")
    need(all(E.finite(x) for x in (now,last,record["settled_at"])) and ident.received<=last<=le["issued"]<=record["settled_at"]<=now<ident.deadline,"settlement chronology")
    # Check expiry against time of actual recorded settlement, not a later prefix replay time.
    G.verify(p,le,current,binding,prior,trace,now=record["settled_at"],deadline=ident.deadline)
    checked=P.validate_stage(P.FullStrictPrepared(**p),record["raw"],current,binding,prior,trace)
    need(checked["native_settlement"] is False and checked["write_authorized"] is False,"shape validator cannot authorize")
    return checked

def replay_shape_only(records,current,binding,ident,*,now):
    """Test/inspection helper: independently derive every prior from record.raw.
    The result has NO runtime credit. Does not accept mock records or legacy
    receipts, and cannot be passed as a real transport verification receipt."""
    need(type(records) is list and len(records)<=len(STAGES),"prefix size")
    candidate,scope=E.native_scope(current,binding)
    need(candidate is not None,"prefix surface")
    prior={};trace=[P.SP.scope_trace_seed(scope)];prev=seed(ident);last=ident.received;nonces=set();pending=None;auto=False
    for record in records:
        need(pending is None,"record after semantic terminal")
        checked=verify_shape(record,ident,current,binding,prior,trace,prev,now=now,last=last)
        p=P.FullStrictPrepared(**record["prepared"]);nonce=record["lease"]["nonce"]
        need(nonce not in nonces,"replayed nonce");nonces.add(nonce)
        trace.append(P.trace_row(p,record["raw"],trace,binding));prev=E.dig(record["settlement"]);last=record["settled_at"]
        if p.stage=="I":auto=checked["auto_importance_candidate"] is True
        if checked["positive_for_next_mock_stage"] is not True:pending=p.stage
        else:prior[p.stage]=checked["parsed"]
    recent=P.is_recent(prior,candidate)
    recent_review_complete=len(records)==len(STAGES) and pending is None and recent
    # Actual first-I original automatic gate remains mandatory for RECENT.
    # Uncertain can complete read-only review; never capability/permit.
    recent_auto=bool(recent_review_complete and auto and P.SP.importance_auto_candidate(prior['I']) and prior['I']['c1']['v']=='USEFUL')
    return {"recent_review_complete_shape_only":recent_review_complete,"recent_complete_shape_only":recent_auto,"prior":prior,"trace":trace,"last_settlement_sha256":prev,"pending":pending,"eligible_shape_only":len(records)==len(STAGES) and pending is None and auto and not recent,"runtime_enabled":False,"real_artifacts_verified":False,"native_settlement_proven":False,"write_authorized":False}

class ActualPrefixLedger:
    """Reserved actual interface. No runtime path can be reached by this candidate."""
    def __init__(self,*args,**kwargs):
        raise RuntimeError("r197 actual ledger disabled pending exact real conductor/receipt verifier integration")
