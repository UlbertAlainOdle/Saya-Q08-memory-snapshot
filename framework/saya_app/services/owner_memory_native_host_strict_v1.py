"""Real-mode candidate, default disabled. No engine, real settlement, permit or write.
Actual transport and authority integration MUST be separately implemented and reviewed.
The old provider/evidence remain untouched; observation receipts never grant authority."""
from dataclasses import dataclass, asdict
from . import owner_memory_host_strict_observation_v2 as H
from . import owner_memory_source_scope_scalar_auto_provider_v3 as SP
from . import owner_memory_automatic_evidence as E
V=SP.V
from . import recent_event_wire_contract_v2_DISABLED as RW
from . import owner_memory_actuality_anchor_v2 as AR
MODE="synthetic_real_model_guarded_host_strict_split_v1"
TRACE="native-source-scope-host-strict-split-conditional-v3"
STAGES=H.STAGES
CONTEXT_STAGES=("SUPPORT","L","QUALIFY_SUPPORT")
PROMPT_CONTRACT='r206_conditional_contract_v3'
EXACT_FINAL_SUFFIX='\n请先在内部思考中逐项核对当前阶段涉及的原文与证据。推理过程不要进入最终内容；最终必须只输出一个紧凑的 JSON 对象，第一字符是 {，最后字符是 }。禁止 Markdown 代码块、标题、说明、附注、举例、JSON 外字符及尾随文字。若无法判断，使用当前阶段已有的不确定或拒绝枚举，不在 JSON 外补充解释。完成 JSON 即停止。'
I_CONTEXT_SUFFIX='\n首筛只评估可能用途，不确定句间关系是否成立。某片段的用途若可能依赖同一原文中的其它信息，例如目的、限制、理由或条件，但本步无法确认这种依赖，评为 UNCERTAIN；不得仅因它没有独立的可执行动作就直接评为 LOW。明确有具体未来用途仍给 USEFUL，只有明确没有可想见用途才给 LOW。不假定关系成立，不增加事实；之后由独立阶段审核。'
S0_SCOPE_SUFFIX='\nS0 的范围仅是逐项核对各 atom 与对应原文地址是否字面相符、引用是否充分。尚未证实两个片段之间的关系本身，不代表 atom 内容缺证，也不是本阶段的拒绝理由；关系和主体仍按后续原独立阶段判定。'
CONDITION_ENUM_SUFFIX='\nconditions 字段使用固定且互斥的含义：not_applicable 表示原文没有需要保留的明示前置条件或适用范围限制；目的、理由、预期结果、频率（例如“每次”“通常”）或一般背景本身不等同于条件；若这些句子同时包含明示的前提或适用范围（例如“只有……才”“如果……则”“仅限……”），必须单独核对真实条件，不能因它是目的句而忽略。preserved 仅用于原文明示了条件或适用范围且这些内容完整忠实保留；没有明示条件时不可因“未遗漏任何条件”而选 preserved。missing 表示原文明示条件被遗漏或改变；unclear 表示条件内容、适用范围或证据不清。按原文独立选择，不能从相邻、用途或前序标签猜测。'
REVIEW_CONFLICT_SUFFIX='\n独立复核时先按原文确定该字段。如果与前序 RELATION 判断不一致，不得复制其值来获得一致；应按原审核职责选择 REJECTED 或 PENDING，保持独立证据。'
need=E.need

@dataclass(frozen=True)
class FullStrictPrepared:
    protocol:str;stage:str;wire_json:str;wire_sha256:str;template_sha256:str
    schema_json:str;schema_sha256:str;old_prepared_sha256:str;old_template_sha256:str
    source_sha256:str;stable_binding_sha256:str;candidate_sha256:str;trace_sha256:str
    metadata_json:str;prior_sha256:str;packet_sha256:str
    runtime_enabled:bool=False

async def denied(*a,**kw):raise RuntimeError("native host-strict disabled; no inference, settlement or permit")

def _args(stage,prior,packet):
    return {"prior":prior,"typed_packet":packet} if stage in CONTEXT_STAGES else {}

def is_recent(prior,candidate):return RW.branch(prior,candidate["id"])

def _context(current,binding,prior,trace,stage):
    provider=SP.SourceScopeScalarAutoProvider(denied)
    candidate,scope=E.native_scope(current,binding)
    c=provider.build_scope_case(current,binding)
    need(candidate is not None and c["candidate"]==candidate and c["scope_proof"]==scope,"full scope mismatch")
    idx=STAGES.index(stage)
    need(type(prior) is dict and set(prior)==set(STAGES[:idx]) and len(prior)==idx,"full prior stage order")
    need(type(trace) is list and len(trace)==idx+1 and trace[0]==SP.scope_trace_seed(scope),"full trace count")
    csha=E.dig(candidate);bsha=E.dig(asdict(binding));sh=E.dig({"grant":E.canon(asdict(binding)),"source_sha256":binding.digest})
    for i,s in enumerate(STAGES[:idx],1):
        row=trace[i]; E.shape(row,("stage","schema","source_binding_sha256","candidate_sha256","previous_sha256","output_sha256"))
        need(row["stage"]==s and row["schema"]==TRACE and row["source_binding_sha256"]==sh and row["candidate_sha256"]==csha and row["previous_sha256"]==E.dig(trace[:i]) and E.hx(row["output_sha256"]),"full trace prefix")
    payload={"source_role":"user","speaker":"authenticated_current_owner","source_evidence":E.L.source_evidence(current),"candidate":{k:candidate[k] for k in ("id","claim","refs","atoms")}}
    packet=provider.build_typed_proposal(current,binding,candidate,E.canon(prior["QUALIFY"])) if stage=="QUALIFY_SUPPORT" and not is_recent(prior,candidate) else None
    return provider,candidate,scope,payload,packet,csha,bsha,sh

def prepare(stage,current,binding,prior,trace):
    need(stage in STAGES,"unsupported full stage")
    p,c,scope,payload,packet,csha,bsha,sh=_context(current,binding,prior,trace,stage)
    recent=stage in RW.RECENT_STAGES and is_recent(prior,c)
    if recent:
        template=RW.build(stage,current.text,payload["source_evidence"],c,prior,binding.received)
        params={"model":SP.V.MODEL,"temperature":0,"top_p":1,"max_tokens":3072,"stream":True,"stream_options":{"include_usage":True},"chat_template_kwargs":{"enable_thinking":True,"reasoning_effort":"xhigh"},"thinking_token_budget":1536}
        ow=E.canon({**params,**template});meta=E.canon({"case_id":SP.INPUT_SOURCE_IDS[binding.digest],"allowed_ids":[r["id"] for r in payload["source_evidence"]],"candidate_ids":[c["id"]]})
        old=SP.V.Prepared(stage,ow,E.sha(ow),E.dig(template),binding.digest,bsha,csha,E.dig(trace),meta)
    else:old=p.prepare(stage,current,binding,payload,csha,E.dig(trace),**_args(stage,prior,packet))
    converted=H._convert(old)
    wire=E.parse(converted.wire_json)
    if stage=="I":wire["messages"][0]["content"]+=I_CONTEXT_SUFFIX
    if stage=="S0":wire["messages"][0]["content"]+=S0_SCOPE_SUFFIX
    if not recent and stage in ("RELATION","SUPPORT","QUALIFY_SUPPORT"):wire["messages"][0]["content"]+=CONDITION_ENUM_SUFFIX
    if not recent and stage in ("SUPPORT","QUALIFY_SUPPORT"):wire["messages"][0]["content"]+=REVIEW_CONFLICT_SUFFIX
    wire["messages"][0]["content"]+=EXACT_FINAL_SUFFIX
    wj=E.canon(wire)
    t={"protocol":MODE,"prompt_contract":RW.TRACE if recent else PROMPT_CONTRACT,"messages":wire["messages"],"host_schema":E.parse(converted.schema_json),"old_template_sha256":old.template_sha256,"stage":stage,"prior_sha256":E.dig(prior),"packet_sha256":E.dig(packet)}
    return FullStrictPrepared(MODE,stage,wj,E.sha(wj),E.dig(t),converted.schema_json,converted.schema_sha256,converted.old_prepared_sha256,old.template_sha256,old.source_sha256,old.stable_binding_sha256,old.candidate_sha256,old.trace_sha256,old.metadata_json,E.dig(prior),E.dig(packet))

def validate_stage(prepared,raw,current,binding,prior,trace):
    need(type(prepared) is FullStrictPrepared and prepared.runtime_enabled is False and prepared==prepare(prepared.stage,current,binding,prior,trace),"full prepared changed")
    p,c,scope,payload,packet,csha,bsha,sh=_context(current,binding,prior,trace,prepared.stage)
    s=prepared.stage;value=V.parse(raw); rule=E.parse(prepared.schema_json);H.strict_schema(rule);H.schema_check(value,rule)
    need(type(value) is dict and value.get("id")==c["id"],"candidate changed")
    auto_candidate=None
    if s in RW.RECENT_STAGES and is_recent(prior,c):
        a=RW.validate(s,raw,current.text,payload["source_evidence"],c,prior,binding.received)
        need(a['parsed']==value and a['write_authorized'] is False and a['semantic_truth_proven'] is False,'recent semantic no authority')
        ok=a['positive_for_next_recent_stage'] is True
    elif s=="I":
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
        ok=AR.check(value,c["id"]) or is_recent({**prior,"ACTUALITY":value},c)
    elif s=="QUALIFY":
        ok=value.get("kind")=="standing_statement" and value.get("qualifier")=="purpose" and value.get("refs")==["c1","c2"] and SP.CR.same(current.text,E.L.source_evidence(current),prior["RELATION"]["conditional_roles"],value["conditional_roles"])
    else:
        expected={"S0":{"id":c["id"],"support":"ENTAILED","evidence":["c1","c2"]},"ACTOR":{"id":c["id"],"actor":"owner","evidence":["c1"]},"QUALIFY":{"id":c["id"],"kind":"standing_statement","qualifier":"purpose","refs":["c1","c2"]}}
        ok=value==expected[s]
    return {"protocol":MODE,"stage":s,"raw_sha256":E.sha(raw),"parsed":value,"positive_for_next_mock_stage":ok,"auto_importance_candidate":auto_candidate,"native_settlement":False,"write_authorized":False,"semantic_truth_proven":False}

def trace_row(prepared,raw,trace,binding):
    return {"stage":prepared.stage,"schema":TRACE,"source_binding_sha256":E.dig({"grant":E.canon(asdict(binding)),"source_sha256":binding.digest}),"candidate_sha256":prepared.candidate_sha256,"previous_sha256":E.dig(trace),"output_sha256":E.sha(raw)}

