"""Independent I-only guard admission contract. Pure validation only.
No network, source lookup, authority, permit, process or execution.
Trusted host must separately prove fresh actual grant, job/owner, receipt, readiness,
resource/queue/socket ownership and terminal cleanup. Here job times are inputs.
"""
import hashlib,json,math,re
from dataclasses import asdict
from . import owner_memory_importance_compact as C
MODE="host_strict_json_observation_v2"
SUFFIX="\n严格遵守以下 JSON Schema（字段、类型、枚举、长度及禁止额外字段均为要求）：\n"
def need(ok,msg):
    if not ok:raise ValueError(msg)
def hx(v):return type(v) is str and re.fullmatch("[0-9a-f]{64}",v) is not None
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def strict(d,keys):need(type(d) is dict and set(d)==set(keys),"exact fields")
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def dig(x):return sha(canon(x))
def parse(raw):
    def pairs(p):
        x={}
        for k,v in p:need(k not in x,"duplicate key");x[k]=v
        return x
    def bad(v):raise ValueError("nonfinite")
    need(type(raw) is str and len(raw)<=24000,"raw length")
    x=json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
    need(canon(x)==raw,"noncanonical")
    return x
def verify(prepared,lease,coverage,context,case,*,now,source_deadline,activation_deadline):
    # Accept plain serialized record only. Independently reconstruct all fields.
    strict(prepared,("protocol","stage","wire_json","wire_sha256","template_sha256","schema_json","schema_sha256","old_prepared_sha256","old_template_sha256","source_sha256","stable_binding_sha256","candidate_sha256","trace_sha256","metadata_json","write_authorized","native_settlement"))
    need(prepared["protocol"]==MODE and prepared["stage"]=="I" and prepared["write_authorized"] is False and prepared["native_settlement"] is False,"I-only mode")
    strict(case,("case_id","source_sha256","text"));need(type(case["case_id"]) is str and case["case_id"] and sha(case["text"])==case["source_sha256"]==prepared["source_sha256"],"frozen source case")
    strict(context,("trace","typed_packet"));need(context["typed_packet"] is None and context["trace"]==[{"schema":"native-source-scope-proof-v1","scope_proof_sha256":dig(coverage)}] and dig(context["trace"])==prepared["trace_sha256"],"first stage only, no prior or packet")
    for k in ("wire_sha256","template_sha256","schema_sha256","old_prepared_sha256","old_template_sha256","source_sha256","stable_binding_sha256","candidate_sha256","trace_sha256"):need(hx(prepared[k]),"hash shape")
    w=parse(prepared["wire_json"]);schema=parse(prepared["schema_json"]);meta=parse(prepared["metadata_json"])
    strict(w,("model","temperature","top_p","max_tokens","stream","stream_options","chat_template_kwargs","thinking_token_budget","messages"))
    need(sha(prepared["wire_json"])==prepared["wire_sha256"] and sha(prepared["schema_json"])==prepared["schema_sha256"],"wire/schema pin")
    m=w["messages"];need(type(m) is list and len(m)==2 and all(type(x) is dict and set(x)=={"role","content"} and type(x["content"]) is str for x in m) and [x["role"] for x in m]==["system","user"],"two messages")
    visible=parse(m[1]["content"]);strict(visible,("source_role","speaker","source_evidence","candidate"));need(visible["source_role"]=="user" and visible["speaker"]=="authenticated_current_owner","source role")
    rows=visible["source_evidence"];v=visible["candidate"];strict(v,("id","claim","refs","atoms"))
    full={**v,"source_sha256":case["source_sha256"],"version":"native-source-scope-v1"}
    need(dig(full)==prepared["candidate_sha256"],"candidate pin")
    C.source_scope_check(case["text"],rows,full,coverage,prepared["stable_binding_sha256"])
    t=C.build_importance_request("I",case["text"],rows,full,coverage,prepared["stable_binding_sha256"])
    expected_params={"model":"qwen4-35b-a3b-spark-uc-nvfp4","temperature":0,"top_p":1,"max_tokens":3072,"stream":True,"stream_options":{"include_usage":True},"chat_template_kwargs":{"enable_thinking":True,"reasoning_effort":"xhigh"},"thinking_token_budget":1536}
    old_wire={**expected_params,**t};need(dig(t)==prepared["old_template_sha256"],"old template")
    new_messages=[{"role":"system","content":t["messages"][0]["content"]+SUFFIX+canon(t["response_format"]["json_schema"]["schema"])},t["messages"][1]]
    need(canon({**expected_params,"messages":new_messages})==prepared["wire_json"] and canon(t["response_format"]["json_schema"]["schema"])==prepared["schema_json"],"exact prompt/wire/schema reconstruction")
    new_template={"protocol":MODE,"messages":new_messages,"host_schema":schema,"old_template_sha256":dig(t),"stage":"I"}
    need(dig(new_template)==prepared["template_sha256"],"new template")
    need(meta=={"case_id":case["case_id"],"allowed_ids":["c1","c2"],"candidate_ids":[full["id"]]},"metadata")
    old={"stage":"I","wire_json":canon(old_wire),"wire_sha256":dig(old_wire),"template_sha256":dig(t),"source_sha256":prepared["source_sha256"],"stable_binding_sha256":prepared["stable_binding_sha256"],"candidate_sha256":prepared["candidate_sha256"],"trace_sha256":prepared["trace_sha256"],"metadata_json":prepared["metadata_json"]}
    need(dig(old)==prepared["old_prepared_sha256"],"old prepared pin")
    strict(lease,("protocol","host_schema_sha","old_template_sha","nonce","stage","binding_sha","candidate_sha","trace_sha","wire_sha","template_sha","issued","expires"))
    need(lease["protocol"]==MODE and lease["stage"]=="I" and type(lease["nonce"]) is str and re.fullmatch("[0-9a-f]{32}",lease["nonce"]) is not None,"lease identity")
    need((lease["host_schema_sha"],lease["old_template_sha"],lease["binding_sha"],lease["candidate_sha"],lease["trace_sha"],lease["wire_sha"],lease["template_sha"])==(prepared["schema_sha256"],prepared["old_template_sha256"],prepared["stable_binding_sha256"],prepared["candidate_sha256"],prepared["trace_sha256"],prepared["wire_sha256"],prepared["template_sha256"]),"lease binding mismatch")
    need(all(finite(x) for x in (now,source_deadline,activation_deadline,lease["issued"],lease["expires"])) and lease["issued"]<=now<lease["expires"]<=min(source_deadline,activation_deadline) and 0<lease["expires"]-lease["issued"]<=60,"lease deadline")
    return {"protocol":MODE,"stage":"I","nonce":lease["nonce"],"lease_sha256":dig(lease),"wire_sha256":prepared["wire_sha256"],"schema_sha256":prepared["schema_sha256"],"full_candidate_sha256":dig(full),"source_sha256":case["source_sha256"],"trace_sha256":prepared["trace_sha256"],"host_structure_only":True,"authorization":False,"write_authorized":False,"native_settlement":False,"advance":False}

