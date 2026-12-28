"""Independent reconstruction of entire native candidate protocol (runtime disabled), no raw execution.
Do not import the host adapter or convert legacy Prepared with its transform."""
from dataclasses import asdict
import re,copy
from . import owner_memory_automatic_evidence as E
from . import owner_memory_source_scope_scalar_auto_provider_v3 as SP
from . import owner_memory_importance_compact as C
from . import owner_memory_scalar_reference_free_review_v3 as RR
from . import recent_event_wire_contract_v2_DISABLED as RW
MODE="synthetic_real_model_guarded_host_strict_split_v1"
TRACE="native-source-scope-host-strict-split-conditional-v3"
STAGES=("I","S0","ACTOR","ACTUALITY","RELATION","SUPPORT","L","QUALIFY","QUALIFY_SUPPORT")
SUFFIX="\n严格遵守以下 JSON Schema（字段、类型、枚举、长度及禁止额外字段均为要求）：\n"
PROMPT_CONTRACT='r206_conditional_contract_v3'
EXACT_FINAL_SUFFIX='\n请先在内部思考中逐项核对当前阶段涉及的原文与证据。推理过程不要进入最终内容；最终必须只输出一个紧凑的 JSON 对象，第一字符是 {，最后字符是 }。禁止 Markdown 代码块、标题、说明、附注、举例、JSON 外字符及尾随文字。若无法判断，使用当前阶段已有的不确定或拒绝枚举，不在 JSON 外补充解释。完成 JSON 即停止。'
I_CONTEXT_SUFFIX='\n首筛只评估可能用途，不确定句间关系是否成立。某片段的用途若可能依赖同一原文中的其它信息，例如目的、限制、理由或条件，但本步无法确认这种依赖，评为 UNCERTAIN；不得仅因它没有独立的可执行动作就直接评为 LOW。明确有具体未来用途仍给 USEFUL，只有明确没有可想见用途才给 LOW。不假定关系成立，不增加事实；之后由独立阶段审核。'
S0_SCOPE_SUFFIX='\nS0 的范围仅是逐项核对各 atom 与对应原文地址是否字面相符、引用是否充分。尚未证实两个片段之间的关系本身，不代表 atom 内容缺证，也不是本阶段的拒绝理由；关系和主体仍按后续原独立阶段判定。'
CONDITION_ENUM_SUFFIX='\nconditions 字段使用固定且互斥的含义：not_applicable 表示原文没有需要保留的明示前置条件或适用范围限制；目的、理由、预期结果、频率（例如“每次”“通常”）或一般背景本身不等同于条件；若这些句子同时包含明示的前提或适用范围（例如“只有……才”“如果……则”“仅限……”），必须单独核对真实条件，不能因它是目的句而忽略。preserved 仅用于原文明示了条件或适用范围且这些内容完整忠实保留；没有明示条件时不可因“未遗漏任何条件”而选 preserved。missing 表示原文明示条件被遗漏或改变；unclear 表示条件内容、适用范围或证据不清。按原文独立选择，不能从相邻、用途或前序标签猜测。'
REVIEW_CONFLICT_SUFFIX='\n独立复核时先按原文确定该字段。如果与前序 RELATION 判断不一致，不得复制其值来获得一致；应按原审核职责选择 REJECTED 或 PENDING，保持独立证据。'
need=E.need
def verify(prepared,lease,current,binding,prior,trace,*,now,deadline):
    E.shape(prepared,("protocol","stage","wire_json","wire_sha256","template_sha256","schema_json","schema_sha256","old_prepared_sha256","old_template_sha256","source_sha256","stable_binding_sha256","candidate_sha256","trace_sha256","metadata_json","prior_sha256","packet_sha256","runtime_enabled"))
    stage=prepared["stage"];need(prepared["protocol"]==MODE and stage in STAGES and prepared["runtime_enabled"] is False,"disabled full mode")
    idx=STAGES.index(stage)
    rows,cand,scope=SP._surface(current,binding)
    need(cand is not None and (cand,scope)==E.native_scope(current,binding),"scope disagreement")
    bsha=E.dig(asdict(binding));csha=E.dig(cand);sh=E.dig({"grant":E.canon(asdict(binding)),"source_sha256":binding.digest})
    need(type(prior) is dict and set(prior)==set(STAGES[:idx]) and len(prior)==idx and type(trace) is list and len(trace)==idx+1 and trace[0]==SP.scope_trace_seed(scope),"prior/trace order")
    for i,s in enumerate(STAGES[:idx],1):
        row=trace[i];E.shape(row,("stage","schema","source_binding_sha256","candidate_sha256","previous_sha256","output_sha256"))
        need(row["stage"]==s and row["schema"]==TRACE and row["source_binding_sha256"]==sh and row["candidate_sha256"]==csha and row["previous_sha256"]==E.dig(trace[:i]) and E.hx(row["output_sha256"]),"trace prefix")
    visible={k:cand[k] for k in ("id","claim","refs","atoms")}
    packet=None
    recent=stage in RW.RECENT_STAGES and RW.branch(prior,cand["id"])
    if recent:template=RW.build(stage,current.text,rows,cand,prior,binding.received)
    elif stage=="I":template=C.build_importance_request("I",current.text,rows,cand,scope,bsha)
    elif stage=="RELATION":template=RR.build_relation_request(current.text,rows,cand)
    elif stage=="L":template=RR.build_utility_request(current.text,rows,cand,prior,scope,bsha)
    elif stage in RR.STAGES:
        if stage=="QUALIFY_SUPPORT":
            q=prior["QUALIFY"];qual=q["qualifier"]
            packet=SP.CR.typed(current.text,rows,q)
        template=RR.build_review_request(stage,current.text,rows,cand,prior,scope,bsha,packet)
    else:template=SP._request(stage,rows,visible)
    params={"model":SP.V.MODEL,"temperature":0,"top_p":1,"max_tokens":3072,"stream":True,"stream_options":{"include_usage":True},"chat_template_kwargs":{"enable_thinking":True,"reasoning_effort":"xhigh"},"thinking_token_budget":1536}
    old_wire=E.canon({**params,**template});old_tsha=E.dig(template);meta=E.canon({"case_id":SP.INPUT_SOURCE_IDS[binding.digest],"allowed_ids":[r["id"] for r in rows],"candidate_ids":[cand["id"]]})
    legacy=SP.V.Prepared(stage,old_wire,E.sha(old_wire),old_tsha,binding.digest,bsha,csha,E.dig(trace),meta)
    schema=template["response_format"]["json_schema"]["schema"]
    messages=copy.deepcopy(template["messages"]);messages[0]["content"]+=SUFFIX+E.canon(schema)
    if stage=="I":messages[0]["content"]+=I_CONTEXT_SUFFIX
    if stage=="S0":messages[0]["content"]+=S0_SCOPE_SUFFIX
    if not recent and stage in ("RELATION","SUPPORT","QUALIFY_SUPPORT"):messages[0]["content"]+=CONDITION_ENUM_SUFFIX
    if not recent and stage in ("SUPPORT","QUALIFY_SUPPORT"):messages[0]["content"]+=REVIEW_CONFLICT_SUFFIX
    messages[0]["content"]+=EXACT_FINAL_SUFFIX
    wire=E.canon({**params,"messages":messages})
    new_tsha=E.dig({"protocol":MODE,"prompt_contract":RW.TRACE if recent else PROMPT_CONTRACT,"messages":messages,"host_schema":schema,"old_template_sha256":old_tsha,"stage":stage,"prior_sha256":E.dig(prior),"packet_sha256":E.dig(packet)})
    exact={"protocol":MODE,"stage":stage,"wire_json":wire,"wire_sha256":E.sha(wire),"template_sha256":new_tsha,"schema_json":E.canon(schema),"schema_sha256":E.dig(schema),"old_prepared_sha256":E.dig(asdict(legacy)),"old_template_sha256":old_tsha,"source_sha256":binding.digest,"stable_binding_sha256":bsha,"candidate_sha256":csha,"trace_sha256":E.dig(trace),"metadata_json":meta,"prior_sha256":E.dig(prior),"packet_sha256":E.dig(packet),"runtime_enabled":False}
    need(exact==prepared,"full exact independent mismatch")
    E.shape(lease,("protocol","nonce","stage","binding_sha","candidate_sha","trace_sha","wire_sha","template_sha","host_schema_sha","old_template_sha","prior_sha","packet_sha","issued","expires"))
    need(type(lease["nonce"]) is str and re.fullmatch("[0-9a-f]{32}",lease["nonce"]) is not None,"nonce")
    p=prepared
    need((lease["protocol"],lease["stage"],lease["binding_sha"],lease["candidate_sha"],lease["trace_sha"],lease["wire_sha"],lease["template_sha"],lease["host_schema_sha"],lease["old_template_sha"],lease["prior_sha"],lease["packet_sha"])==(MODE,stage,bsha,csha,p["trace_sha256"],p["wire_sha256"],p["template_sha256"],p["schema_sha256"],p["old_template_sha256"],p["prior_sha256"],p["packet_sha256"]),"lease exact binding")
    need(all(E.finite(x) for x in (now,deadline,lease["issued"],lease["expires"],binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until)) and binding.received<=lease["issued"]<=now<lease["expires"]<=min(deadline,binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until,lease["issued"]+60),"lease expiry")
    return {"protocol":MODE,"stage":stage,"lease_sha256":E.dig(lease),"wire_sha256":E.sha(wire),"native_settlement":False,"authorization":False,"write_authorized":False}
