"""Disabled full-chain protocol prototype. No engine, real settlement, permit or write.
Actual transport and authority integration MUST be separately implemented and reviewed.
The old provider/evidence remain untouched; observation receipts never grant authority."""
from dataclasses import dataclass, asdict
from . import owner_memory_host_strict_observation_v2 as H
from . import owner_memory_source_scope_scalar_auto_provider_v2 as SP
from . import owner_memory_automatic_evidence as E
V=SP.V
from . import owner_memory_actuality_anchor_v2 as AR
MODE="host_strict_native_split_disabled_v1"
TRACE="native-source-scope-host-strict-disabled-actuality-anchor-v2"
STAGES=H.STAGES
CONTEXT_STAGES=("SUPPORT","L","QUALIFY_SUPPORT")
need=E.need

@dataclass(frozen=True)
class FullStrictPrepared:
    protocol:str;stage:str;wire_json:str;wire_sha256:str;template_sha256:str
    schema_json:str;schema_sha256:str;old_prepared_sha256:str;old_template_sha256:str
    source_sha256:str;stable_binding_sha256:str;candidate_sha256:str;trace_sha256:str
    metadata_json:str;prior_sha256:str;packet_sha256:str
    runtime_enabled:bool=False

async def denied(*a,**kw):raise RuntimeError("full host-strict disabled; no inference, settlement or permit")

def _args(stage,prior,packet):
    return {"prior":prior,"typed_packet":packet} if stage in CONTEXT_STAGES else {}

def _context(current,binding,prior,trace,stage):
    provider=SP.SourceScopeScalarAutoProvider(denied)
    candidate,scope=E.native_scope(current,binding)
    c=provider.build_scope_case(current,binding)
    need(candidate is not None and c["candidate"]==candidate and c["scope_proof"]==scope,"full scope mismatch")
    idx=STAGES.index(stage)
    need(type(prior) is dict and tuple(prior)==STAGES[:idx],"full prior stage order")
    need(type(trace) is list and len(trace)==idx+1 and trace[0]==SP.scope_trace_seed(scope),"full trace count")
    csha=E.dig(candidate);bsha=E.dig(asdict(binding));sh=E.dig({"grant":E.canon(asdict(binding)),"source_sha256":binding.digest})
    for i,s in enumerate(STAGES[:idx],1):
        row=trace[i]; E.shape(row,("stage","schema","source_binding_sha256","candidate_sha256","previous_sha256","output_sha256"))
        need(row["stage"]==s and row["schema"]==TRACE and row["source_binding_sha256"]==sh and row["candidate_sha256"]==csha and row["previous_sha256"]==E.dig(trace[:i]) and E.hx(row["output_sha256"]),"full trace prefix")
    payload={"source_role":"user","speaker":"authenticated_current_owner","source_evidence":E.L.source_evidence(current),"candidate":{k:candidate[k] for k in ("id","claim","refs","atoms")}}
    packet=provider.build_typed_proposal(current,binding,candidate,E.canon(prior["QUALIFY"])) if stage=="QUALIFY_SUPPORT" else None
    return provider,candidate,scope,payload,packet,csha,bsha,sh

def prepare(stage,current,binding,prior,trace):
    need(stage in STAGES,"unsupported full stage")
    p,c,scope,payload,packet,csha,bsha,sh=_context(current,binding,prior,trace,stage)
    old=p.prepare(stage,current,binding,payload,csha,E.dig(trace),**_args(stage,prior,packet))
    converted=H._convert(old)
    t={"protocol":MODE,"messages":E.parse(converted.wire_json)["messages"],"host_schema":E.parse(converted.schema_json),"old_template_sha256":old.template_sha256,"stage":stage,"prior_sha256":E.dig(prior),"packet_sha256":E.dig(packet)}
    return FullStrictPrepared(MODE,stage,converted.wire_json,converted.wire_sha256,E.dig(t),converted.schema_json,converted.schema_sha256,converted.old_prepared_sha256,old.template_sha256,old.source_sha256,old.stable_binding_sha256,old.candidate_sha256,old.trace_sha256,old.metadata_json,E.dig(prior),E.dig(packet))

def validate_stage(prepared,raw,current,binding,prior,trace):
    need(type(prepared) is FullStrictPrepared and prepared.runtime_enabled is False and prepared==prepare(prepared.stage,current,binding,prior,trace),"full prepared changed")
    p,c,scope,payload,packet,csha,bsha,sh=_context(current,binding,prior,trace,prepared.stage)
    s=prepared.stage;value=V.parse(raw); rule=E.parse(prepared.schema_json);H.strict_schema(rule);H.schema_check(value,rule)
    need(type(value) is dict and value.get("id")==c["id"],"candidate changed")
    auto_candidate=None
    if s=="I":
        a=p.resolve_importance(raw,current,binding,c,hard_gate_ok=True,challenge_enabled=False)
        need(a.get("write_authorized") is False,"importance authorization")
        ok=a.get("status")=="CONTINUE_REVIEW";auto_candidate=a.get("auto_importance_candidate") is True
    elif s=="RELATION":
        a=p.validate_relation(raw,current,binding,c)
        need(a["parsed"]==value and a["write_authorized"] is False and a["semantic_truth_proven"] is False,"relation contract")
        ok=a["positive"] is True and value["relation"]=="purpose" and a["joint_refs"]==["c1","c2"]
    elif s=="L":
        a=p.validate_utility(raw,current,binding,c,prior)
        need(a["parsed"]==value and a["write_authorized"] is False and a["semantic_truth_proven"] is False,"utility contract")
        ok=a["positive"] is True
    elif s in ("SUPPORT","QUALIFY_SUPPORT"):
        a=p.validate_audit(s,raw,current,binding,c,prior,packet)
        need(a["parsed"]==value and a["mode"]=="same_model_reference_free_recheck" and a["write_authorized"] is False and a["semantic_truth_proven"] is False,"review contract")
        ok=a["accepted_review_evidence"] is True
    elif s=="ACTUALITY":
        ok=AR.check(value,c["id"])
    else:
        expected={"S0":{"id":c["id"],"support":"ENTAILED","evidence":["c1","c2"]},"ACTOR":{"id":c["id"],"actor":"owner","evidence":["c1"]},"QUALIFY":{"id":c["id"],"kind":"standing_statement","qualifier":"purpose","refs":["c1","c2"]}}
        ok=value==expected[s]
    return {"protocol":MODE,"stage":s,"raw_sha256":E.sha(raw),"parsed":value,"positive_for_next_mock_stage":ok,"auto_importance_candidate":auto_candidate,"native_settlement":False,"write_authorized":False,"semantic_truth_proven":False}

def trace_row(prepared,raw,trace,binding):
    return {"stage":prepared.stage,"schema":TRACE,"source_binding_sha256":E.dig({"grant":E.canon(asdict(binding)),"source_sha256":binding.digest}),"candidate_sha256":prepared.candidate_sha256,"previous_sha256":E.dig(trace),"output_sha256":E.sha(raw)}

class OfflineReplay:
    """Only explicitly synthetic receipts accepted. No arbitrary claimed true evidence.
    Replaying validates all earlier raw outputs anew, not a caller's prior verdict."""
    def __init__(self,current,binding):
        self.current=current;self.binding=binding
        c,s=E.native_scope(current,binding)
        need(c is not None,"unsupported scope")
        self.seed=SP.scope_trace_seed(s)
    def replay(self,records,*,now,deadline):
        from . import owner_memory_full_host_strict_guard_v1 as guard
        need(type(records) is list and len(records)<=len(STAGES),"receipt count")
        need(E.finite(now) and E.finite(deadline) and now<deadline,"replay deadline")
        prior={};trace=[self.seed];nonces=set();last=self.binding.received;auto=False;pending=None
        for i,r in enumerate(records):
            E.shape(r,("kind","prepared","lease","raw","raw_sha256","observed_at"))
            need(r["kind"]=="EXPLICIT_SYNTHETIC_ONLY" and pending is None,"nonmock or after pending")
            p=FullStrictPrepared(**r["prepared"]);lease=r["lease"]
            need(p.stage==STAGES[i] and type(r["raw"]) is str and r["raw_sha256"]==E.sha(r["raw"]),"stage/raw mismatch")
            guard.verify(r["prepared"],lease,self.current,self.binding,prior,trace,now=r["observed_at"],deadline=deadline)
            need(lease["nonce"] not in nonces and last<=lease["issued"]<=r["observed_at"]<=now,"duplicate nonce or order")
            nonces.add(lease["nonce"]);last=r["observed_at"]
            verdict=validate_stage(p,r["raw"],self.current,self.binding,prior,trace)
            trace.append(trace_row(p,r["raw"],trace,self.binding))
            if not verdict["positive_for_next_mock_stage"]:pending=p.stage
            else:prior[p.stage]=verdict["parsed"]
            if p.stage=="I":auto=verdict["auto_importance_candidate"] is True
        return {"prior":prior,"trace":trace,"pending":pending,"complete_mock_chain":len(records)==len(STAGES) and pending is None,"mock_auto_shape_eligible":len(records)==len(STAGES) and pending is None and auto,"native_settlement":False,"write_authorized":False}
    async def execute(self,*a,**kw):return await denied(*a,**kw)
