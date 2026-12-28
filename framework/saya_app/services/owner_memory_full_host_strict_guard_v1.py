"""Independent reconstruction of entire disabled protocol, no raw execution.
Do not import the host adapter or convert legacy Prepared with its transform."""
from dataclasses import asdict
import re,copy
from . import owner_memory_automatic_evidence as E
from . import owner_memory_source_scope_scalar_auto_provider_v2 as SP
from . import owner_memory_importance_compact as C
from . import owner_memory_scalar_reference_free_review_v2 as RR
MODE="host_strict_native_split_disabled_v1"
TRACE="native-source-scope-host-strict-disabled-actuality-anchor-v2"
STAGES=("I","S0","ACTOR","ACTUALITY","RELATION","SUPPORT","L","QUALIFY","QUALIFY_SUPPORT")
SUFFIX="\n严格遵守以下 JSON Schema（字段、类型、枚举、长度及禁止额外字段均为要求）：\n"
need=E.need
def verify(prepared,lease,current,binding,prior,trace,*,now,deadline):
    E.shape(prepared,("protocol","stage","wire_json","wire_sha256","template_sha256","schema_json","schema_sha256","old_prepared_sha256","old_template_sha256","source_sha256","stable_binding_sha256","candidate_sha256","trace_sha256","metadata_json","prior_sha256","packet_sha256","runtime_enabled"))
    stage=prepared["stage"];need(prepared["protocol"]==MODE and stage in STAGES and prepared["runtime_enabled"] is False,"disabled full mode")
    idx=STAGES.index(stage)
    rows,cand,scope=SP._surface(current,binding)
    need(cand is not None and (cand,scope)==E.native_scope(current,binding),"scope disagreement")
    bsha=E.dig(asdict(binding));csha=E.dig(cand);sh=E.dig({"grant":E.canon(asdict(binding)),"source_sha256":binding.digest})
    need(type(prior) is dict and tuple(prior)==STAGES[:idx] and type(trace) is list and len(trace)==idx+1 and trace[0]==SP.scope_trace_seed(scope),"prior/trace order")
    for i,s in enumerate(STAGES[:idx],1):
        row=trace[i];E.shape(row,("stage","schema","source_binding_sha256","candidate_sha256","previous_sha256","output_sha256"))
        need(row["stage"]==s and row["schema"]==TRACE and row["source_binding_sha256"]==sh and row["candidate_sha256"]==csha and row["previous_sha256"]==E.dig(trace[:i]) and E.hx(row["output_sha256"]),"trace prefix")
    visible={k:cand[k] for k in ("id","claim","refs","atoms")}
    packet=None
    if stage=="I":template=C.build_importance_request("I",current.text,rows,cand,scope,bsha)
    elif stage=="RELATION":template=RR.build_relation_request(current.text,rows,cand)
    elif stage=="L":template=RR.build_utility_request(current.text,rows,cand,prior,scope,bsha)
    elif stage in RR.STAGES:
        if stage=="QUALIFY_SUPPORT":
            q=prior["QUALIFY"];qual=q["qualifier"]
            packet={"kind":q["kind"],"addresses":[{"at":1,"quote":rows[0]["text"],"role":"primary"},{"at":2,"quote":rows[1]["text"],"role":qual}],"links":[{"from":2,"to":1,"kind":qual+"_of"}]}
        template=RR.build_review_request(stage,current.text,rows,cand,prior,scope,bsha,packet)
    else:template=SP._request(stage,rows,visible)
    params={"model":SP.V.MODEL,"temperature":0,"top_p":1,"max_tokens":3072,"stream":True,"stream_options":{"include_usage":True},"chat_template_kwargs":{"enable_thinking":True,"reasoning_effort":"xhigh"},"thinking_token_budget":1536}
    old_wire=E.canon({**params,**template});old_tsha=E.dig(template);meta=E.canon({"case_id":SP.INPUT_SOURCE_IDS[binding.digest],"allowed_ids":[r["id"] for r in rows],"candidate_ids":[cand["id"]]})
    legacy=SP.V.Prepared(stage,old_wire,E.sha(old_wire),old_tsha,binding.digest,bsha,csha,E.dig(trace),meta)
    schema=template["response_format"]["json_schema"]["schema"]
    messages=copy.deepcopy(template["messages"]);messages[0]["content"]+=SUFFIX+E.canon(schema)
    wire=E.canon({**params,"messages":messages})
    new_tsha=E.dig({"protocol":MODE,"messages":messages,"host_schema":schema,"old_template_sha256":old_tsha,"stage":stage,"prior_sha256":E.dig(prior),"packet_sha256":E.dig(packet)})
    exact={"protocol":MODE,"stage":stage,"wire_json":wire,"wire_sha256":E.sha(wire),"template_sha256":new_tsha,"schema_json":E.canon(schema),"schema_sha256":E.dig(schema),"old_prepared_sha256":E.dig(asdict(legacy)),"old_template_sha256":old_tsha,"source_sha256":binding.digest,"stable_binding_sha256":bsha,"candidate_sha256":csha,"trace_sha256":E.dig(trace),"metadata_json":meta,"prior_sha256":E.dig(prior),"packet_sha256":E.dig(packet),"runtime_enabled":False}
    need(exact==prepared,"full exact independent mismatch")
    E.shape(lease,("protocol","nonce","stage","binding_sha","candidate_sha","trace_sha","wire_sha","template_sha","host_schema_sha","old_template_sha","prior_sha","packet_sha","issued","expires"))
    need(type(lease["nonce"]) is str and re.fullmatch("[0-9a-f]{32}",lease["nonce"]) is not None,"nonce")
    p=prepared
    need((lease["protocol"],lease["stage"],lease["binding_sha"],lease["candidate_sha"],lease["trace_sha"],lease["wire_sha"],lease["template_sha"],lease["host_schema_sha"],lease["old_template_sha"],lease["prior_sha"],lease["packet_sha"])==(MODE,stage,bsha,csha,p["trace_sha256"],p["wire_sha256"],p["template_sha256"],p["schema_sha256"],p["old_template_sha256"],p["prior_sha256"],p["packet_sha256"]),"lease exact binding")
    need(all(E.finite(x) for x in (now,deadline,lease["issued"],lease["expires"],binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until)) and binding.received<=lease["issued"]<=now<lease["expires"]<=min(deadline,binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until,lease["issued"]+60),"lease expiry")
    return {"protocol":MODE,"stage":stage,"lease_sha256":E.dig(lease),"wire_sha256":E.sha(wire),"native_settlement":False,"authorization":False,"write_authorized":False}
