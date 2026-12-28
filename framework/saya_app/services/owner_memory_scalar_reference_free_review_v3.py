from . import owner_memory_conditional_roles_v1 as CR
"""Reference-free r181 scalar-role prospective integrated-utility audit request/validation contract (pure, no execution).
Trusted host must provide exact current source, actual prior settled outputs,
lease/trace and independent authority outside this module. No gold inputs.
A second same-model call is not independent human or model-weight evidence.
"""
import json,hashlib,unicodedata
from . import owner_memory_importance_compact as C
from . import owner_memory_actuality_anchor_v2 as AR
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def req(v,msg):
    if not v:raise ValueError(msg)
def strict(x,keys):req(type(x) is dict and set(x)==set(keys),'field_shape')
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def digest(o):return sha(canon(o))
def pairs(items):
    d={}
    for k,v in items:req(k not in d,'duplicate_key');d[k]=v
    return d
def const(_):raise ValueError('nonfinite')
def parse(raw):req(type(raw) is str and len(raw)<=24000,'invalid_raw');return json.loads(raw,object_pairs_hook=pairs,parse_constant=const)
def enums(v):return {'type':'string','enum':list(v)}
VALID_VERDICTS=('SUPPORTED','REJECTED','PENDING')
POLARITY=('affirmed','negated','refusal','withdrawal','mixed','unknown')
DIRECTIONS=('qualifier_to_action','action_to_qualifier','no_relation','unknown')
ACTORS=('owner','other','group','unknown')
ACTUALITY=('standing','actual','planned','reported','hypothetical','unknown')
RELATIONS=('purpose','restriction','condition','no_relation','unknown')
CONDITIONS=('preserved','missing','unclear','not_applicable')
KINDS=('standing_statement','standing_policy','other','unknown')
QUALIFIERS=('purpose','restriction','unknown')
STAGES=('SUPPORT','QUALIFY_SUPPORT')
REFS=('c1','c2')
def ref_schema():return {'type':'array','maxItems':2,'items':enums(REFS)}
def refs(x,empty=True):
    return type(x) is list and (empty or bool(x)) and all(type(k) is str and k in REFS for k in x) and len(x)==len(set(x))
SUPPORT_FIELDS=('id','verdict','actor','actuality','relation','conditions','polarity','actor_refs','actuality_anchor','context_refs','actuality_anchor_confirmation','action_ref','qualifier_ref','direction','reason','conditional_roles','conditional_confirmation')
Q_FIELDS=('id','verdict','kind','qualifier','typed_consistency','primary_refs','qualifier_refs','conditions','utility_consistency','dependent_contribution','utility_refs','dependent_refs','reason','conditional_roles','conditional_confirmation','condition_actor','condition_actuality','condition_polarity')
L_FIELDS=('id','lane','evidence','why')
PROMPTS={
'SUPPORT':'独立复核前序判断是否真正被原文支持。以前序输出为待审核建议，不是事实或答案；优先原文完整证据和候选原始引用。逐项检查行动者、实际或持续状态、具体行动与目的/限定的关系、条件是否完整。不要因相邻或同源合并，不把转述/计划/假设当成本人实际做法。独立识别肯定、否定、拒绝、撤回、混合或未知立场。动作与目的/限定分别选择单个地址，不可交换或用联合证据代替；明确从目的/限定到动作的有向关系(direction=qualifier_to_action)，否则据实反向、无关系或未知。任何矛盾、错误主体、缺失条件或不成立的关系必须拒绝；不能证明或存在多解则PENDING。只有完整语义和各自证据用途均明确才能SUPPORTED。不要重新评价重要性或保存期限。actor_refs、actuality_anchor只列实际对应原文地址，其余两个角色单值，reason简明说明依据或不确定。只返回JSON，不授权。',
'QUALIFY_SUPPORT':'独立复核后置结构提议是否忠实表示已审核的原文命题。以前序判定、期限和结构为待核建议，原文为证据。核对typed_packet的原始引用、主体动作与目的/限定关系、条件及关系方向，不能将目的写成限制或把假设变成已完成。若有矛盾REJECTED，缺证/多解PENDING，只有完整结构与原文及前序确认一致才SUPPORTED。独立核对L同一why是否同时包含有原文依据的具体跨会话用途，以及若省略从项会失去的实质目的或限定；若只支持其一、泛泛好处、假想新事实或缺证，不得判SUPPORTED。不要投票重判整体重要性或时效，不改变候选、不添加事实。分别列primary、qualifier及utility和dependent证据编号及简明原因；只返回JSON，不授权。'}
PROMPTS['SUPPORT']+='\n独立重新选择 actuality_anchor，不复制前序提议。只有 anchor 自身明确证明 standing 才选 actuality_anchor_confirmation=confirmed；目的、理由、预期结果或 context_refs 均不能升格为持续做法的证据。context_refs 可为空，不得与 anchor 重叠；如与前序角色分配不一致或不能证明，选 REJECTED/PENDING 而非调整以获得一致。'
def source_check(source_text,source_evidence,candidate):
    req(type(source_text) is str and 1<=len(source_text)<=480,'source_shape')
    req(type(source_evidence) is list and len(source_evidence)==2,'two_address_scope_only')
    prev=0;atoms=[]
    def boundary_only(text):return all(ch.isspace() or unicodedata.category(ch).startswith('P') for ch in text)
    for k,row in zip(REFS,source_evidence):
        strict(row,('id','role','start','end','text'))
        a,b=row['start'],row['end']
        req(row['id']==k and row['role']=='user' and type(a) is int and type(b) is int and prev<=a<b<=len(source_text) and source_text[a:b]==row['text'],'exact_native_row')
        req(boundary_only(source_text[prev:a]),'uncovered_source_content')
        prev=b;atoms.append({'claim':row['text'],'refs':[k]})
    req(boundary_only(source_text[prev:]),'uncovered_source_content')
    strict(candidate,('id','claim','source_sha256','version','refs','atoms'))
    base={'claim':source_text,'source_sha256':sha(source_text),'version':'native-source-scope-v1','refs':list(REFS),'atoms':atoms}
    req(candidate=={'id':'u-'+digest(base)[:16],**base},'exact_scope_candidate')
SEMANTIC_INVALID_CODES=frozenset(('relation_fields','relation_enum','relation_refs','relation_same_anchor','utility_fields','utility_lane','utility_refs','utility_explanation','utility_full_meaning_refs','support_fields','support_enum','support_role_refs','support_reason','support_positive_conflict'))
class SemanticOutputInvalid(ValueError):
    def __init__(self,code):
        if code not in SEMANTIC_INVALID_CODES:raise ValueError('unrecognized_semantic_invalid_code')
        self.code=code
        super().__init__(code)
def semreq(v,code):
    if not v:raise SemanticOutputInvalid(code)
def exact_id(d,cid):
    # Candidate ID/source mismatch or malformed JSON identity is hard failure,
    # not an eligible semantic-invalid continuation.
    req(type(d) is dict and d.get('id')==cid,'candidate_id')
def scalar_schema():return enums((*REFS,''))
def scalar(x):return type(x) is str and x in (*REFS,'')
REL_FIELDS=('id','relation','conditions','action_ref','qualifier_ref','conditional_roles')
REL_PROMPT="只判断完整原文内部动作与目的/限定的关系及条件是否保留。不重判主体、实际性、重要性或保存期限。动作和目的/限定各自选一个真实地址，两个角色必须不同；空字符串表示该角色无法证明。不要把两端的联合引用当作任一角色，也不要按原文先后、相邻或集合差猜角色。关系从限定或目的指向动作；如关系不成立、反向未明或证据不足，选no_relation或unknown；条件缺失或不清据实报告。只返回紧凑JSON。"
def build_relation_request(source_text,rows,candidate):
    source_check(source_text,rows,candidate)
    props={'id':enums([candidate['id']]),'relation':enums(RELATIONS),'conditions':enums(CONDITIONS),'action_ref':scalar_schema(),'qualifier_ref':scalar_schema()}
    props['conditional_roles']=CR.schema()
    visible={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':{k:candidate[k] for k in ('id','claim','refs','atoms')}}
    schema={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
    return {'messages':[{'role':'system','content':REL_PROMPT+'\n'+CR.PROMPT},{'role':'user','content':canon(visible)}],'response_format':{'type':'json_schema','json_schema':{'name':'q08_scalar_relation_v1','strict':True,'schema':schema}}}
def _validate_relation(d,cid):
    exact_id(d,cid)
    semreq(set(d)==set(REL_FIELDS),'relation_fields')
    semreq(d['relation'] in RELATIONS and d['conditions'] in CONDITIONS,'relation_enum')
    a,q=d['action_ref'],d['qualifier_ref']
    semreq(scalar(a) and scalar(q),'relation_refs')
    semreq(not a or not q or a!=q,'relation_same_anchor')
    joint=[k for k in REFS if k in (a,q)] if a and q else []
    # Existing exact renderer only supports action c1 then qualifier c2.
    # Other source order is a valid nonpositive unsupported representation,
    # never reordered or forced into the old packet.
    positive=d['relation'] in ('purpose','restriction') and d['conditions'] in ('preserved','not_applicable') and a=='c1' and q=='c2'
    return positive,joint
def validate_relation_output(raw,source_text,rows,candidate):
    build_relation_request(source_text,rows,candidate)
    d=parse(raw);positive,joint=_validate_relation(d,candidate['id'])
    if positive:
        try:
            p=CR.proposal(source_text,rows,d['conditional_roles']);positive=d['conditions']==('preserved' if p['condition']['presence']=='present' else 'not_applicable')
        except ValueError:positive=False
    return {'parsed':d,'positive':positive,'joint_refs':joint,'write_authorized':False,'semantic_truth_proven':False}
def prior_check(prior,candidate,stage,source_text,source_evidence,scope_proof,stable_binding_sha256):
    names=('I','S0','ACTOR','ACTUALITY','RELATION')
    strict(prior,names if stage=='SUPPORT' else ((*names,'SUPPORT') if stage=='L' else (*names,'SUPPORT','L','QUALIFY')))
    cid=candidate['id']
    # Host presents the parsed *actual compact* I output. Raw I is preserved
    # and strictly validated at native settlement; this canonical call only
    # rechecks shape and exact source, never fabricates an old-I verdict.
    i=prior['I']
    iv=C.validate_importance_output(canon(i),source_text,source_evidence,candidate,scope_proof,stable_binding_sha256)
    req(not iv['all_explicit_low'],'compact_importance_all_low')
    s=prior['S0'];strict(s,('id','support','evidence'));req(s['id']==cid and s['support']=='ENTAILED' and refs(s['evidence'],False) and set(s['evidence'])==set(REFS),'S0_gate')
    a=prior['ACTOR'];strict(a,('id','actor','evidence'));req(a=={'id':cid,'actor':'owner','evidence':['c1']},'ACTOR_gate')
    t=prior['ACTUALITY'];req(AR.check(t,cid),'ACTUALITY_gate')
    r=prior['RELATION'];req(validate_relation_output(canon(r),source_text,source_evidence,candidate)['positive'],'RELATION_gate')
    if stage in ('L','QUALIFY_SUPPORT'):
        sup=prior['SUPPORT'];_validate_support(sup,cid,r,t,positive=True);req(CR.same(source_text,source_evidence,r['conditional_roles'],sup['conditional_roles']),'conditional_support_prior')
    if stage=='QUALIFY_SUPPORT':
        l=prior['L'];req(_validate_utility(l,cid),'L_gate')
        q=prior['QUALIFY'];strict(q,('id','kind','qualifier','refs','conditional_roles'))
        req(q['id']==cid and q['kind'] in ('standing_statement','standing_policy') and q['qualifier']==r['relation'] and q['refs']==list(REFS),'Q_gate')
        req(CR.same(source_text,source_evidence,r['conditional_roles'],q['conditional_roles']),'conditional_qualification_prior')
    return r

UTILITY_PROMPT='仅判断已经过完整原文、主体、实际性、关系与独立支持审核的整体含义是否值得跨会话保留。不重新评定主体关系或首筛重要性。只用一个简短why说明：如果KEEP_DURABLE，必须同时说清：若今后遇到同类任务，原文支持的哪项具体回答、建议、约束或行动安排会怎样改变，以及若省略原文明确目的或限定会失去什么实质目标或限制。不要求以往已经跨会话使用或未来任务必然发生，也不推断已成功。不得把假想用途写成新事实，不能只说泛泛有用。若无法证明其中任一项，依实际选择UNKNOWN、RECENT或DROP，并在why简短说明依据或不确定；任何lane都不能留空理由。DROP或UNKNOWN可用空证据数组；RECENT需要对应原文地址；KEEP_DURABLE需要完整双地址。保持完整原文条件与证据地址，不改写候选或授权。只输出紧凑JSON。'
def build_utility_request(source_text,source_evidence,candidate,prior,scope_proof,stable_binding_sha256):
    source_check(source_text,source_evidence,candidate)
    prior_check(prior,candidate,'L',source_text,source_evidence,scope_proof,stable_binding_sha256)
    props={'id':enums([candidate['id']]),'lane':enums(['KEEP_DURABLE','RECENT','DROP','UNKNOWN']),'evidence':ref_schema(),
           'why':{'type':'string','minLength':8,'maxLength':160}}
    # First importance remains actual ledger evidence but is not visible in L.
    visible={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':source_evidence,'candidate':{k:candidate[k] for k in ('id','claim','refs','atoms')},'prior_proposals':{k:prior[k] for k in ('S0','ACTOR','ACTUALITY','RELATION','SUPPORT')}}
    schema={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
    return {'messages':[{'role':'system','content':UTILITY_PROMPT},{'role':'user','content':canon(visible)}],
            'response_format':{'type':'json_schema','json_schema':{'name':'q08_single_rationale_utility_L','strict':True,'schema':schema}}}

def _bounded_explanation(v):
    # Shape only; meaningful BOTH contributions require actual Q support.
    return type(v) is str and 8<=len(v)<=160 and v.strip()==v and any(x.isalnum() for x in v) and not any(unicodedata.category(x).startswith('C') for x in v)

def _validate_utility(d,cid):
    exact_id(d,cid)
    semreq(set(d)==set(L_FIELDS),'utility_fields')
    semreq(d['lane'] in ('KEEP_DURABLE','RECENT','DROP','UNKNOWN'),'utility_lane')
    positive=d['lane']=='KEEP_DURABLE'
    semreq(refs(d['evidence'],d['lane'] in ('DROP','UNKNOWN')),'utility_refs')
    semreq(_bounded_explanation(d['why']),'utility_explanation')
    if positive:semreq(d['evidence']==list(REFS),'utility_full_meaning_refs')
    return positive

def validate_utility_output(raw,source_text,source_evidence,candidate,prior,scope_proof,stable_binding_sha256):
    build_utility_request(source_text,source_evidence,candidate,prior,scope_proof,stable_binding_sha256)
    d=parse(raw);positive=_validate_utility(d,candidate['id'])
    return {'parsed':d,'positive':positive,'write_authorized':False,'semantic_truth_proven':False}

def packet_check(packet,rows,q,source_text):
    req(canon(packet)==canon(CR.typed(source_text,rows,q)),'exact_conditional_typed_packet')
def build_review_request(stage,source_text,source_evidence,candidate,prior,scope_proof,stable_binding_sha256,typed_packet=None):
    """Pure strict template only. prior must be parsed exact settled model raw
    by actual host; this function cannot certify execution/authorization."""
    req(stage in STAGES,'unsupported_stage')
    source_check(source_text,source_evidence,candidate);prior_check(prior,candidate,stage,source_text,source_evidence,scope_proof,stable_binding_sha256)
    props={'id':enums([candidate['id']]),'verdict':enums(VALID_VERDICTS)}
    if stage=='SUPPORT':
        req(typed_packet is None,'unexpected_typed')
        props.update(actor=enums(ACTORS),actuality=enums(ACTUALITY),relation=enums(RELATIONS),conditions=enums(CONDITIONS),polarity=enums(POLARITY),actor_refs=ref_schema(),actuality_anchor=scalar_schema(),context_refs={'type':'array','maxItems':1,'items':enums(REFS)},actuality_anchor_confirmation=enums(AR.CONFIRM),action_ref=scalar_schema(),qualifier_ref=scalar_schema(),direction=enums(DIRECTIONS))
    else:
        packet_check(typed_packet,source_evidence,prior['QUALIFY'],source_text)
        props.update(kind=enums(KINDS),qualifier=enums(QUALIFIERS),typed_consistency=enums(('exact','conflict','unknown')),primary_refs=ref_schema(),qualifier_refs=ref_schema(),conditions=enums(CONDITIONS),utility_consistency=enums(('supported','conflict','unknown')),dependent_contribution=enums(('supported','not_material','unknown')),utility_refs=ref_schema(),dependent_refs=ref_schema())
    props['conditional_roles']=CR.schema();props['conditional_confirmation']=enums(('confirmed','conflict','unknown'))
    if stage=='QUALIFY_SUPPORT':props.update(condition_actor=enums(ACTORS),condition_actuality=enums(ACTUALITY),condition_polarity=enums(POLARITY))
    props['reason']={'type':'string','minLength':1,'maxLength':240}
    visible={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':source_evidence,'candidate':{k:candidate[k] for k in ('id','claim','refs','atoms')},'prior_proposals':prior}
    if stage=='QUALIFY_SUPPORT':visible['typed_packet']=typed_packet
    schema={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
    return {'messages':[{'role':'system','content':PROMPTS[stage]+'\n'+CR.PROMPT+'\n独立核查角色及条件必要/充分/例外、唯一主语、无遗漏实质限制与完整目的；仅全部独立确认才 conditional_confirmation=confirmed，否则冲突或未知。QUALIFY_SUPPORT额外独立核对condition_actor、condition_actuality、condition_polarity。'},{'role':'user','content':canon(visible)}],'response_format':{'type':'json_schema','json_schema':{'name':'q08_reference_free_anchor_v2_'+stage,'strict':True,'schema':schema}}}

def _enum(v,allowed):req(type(v) is str and v in allowed,'enum')
def _reason(d):req(type(d['reason']) is str and 1<=len(d['reason'])<=240 and bool(d['reason'].strip()),'reason')
def _validate_support(d,cid,r,t,positive=False):
    exact_id(d,cid);semreq(set(d)==set(SUPPORT_FIELDS),'support_fields')
    for k,e in [('verdict',VALID_VERDICTS),('actor',ACTORS),('actuality',ACTUALITY),('relation',RELATIONS),('conditions',CONDITIONS),('polarity',POLARITY),('direction',DIRECTIONS)]:
        semreq(type(d[k]) is str and d[k] in e,'support_enum')
    semreq(refs(d['actor_refs']) and AR.shape(d['actuality_anchor'],d['context_refs']) and type(d['actuality_anchor_confirmation']) is str and d['actuality_anchor_confirmation'] in AR.CONFIRM and scalar(d['action_ref']) and scalar(d['qualifier_ref']) and (not d['action_ref'] or not d['qualifier_ref'] or d['action_ref']!=d['qualifier_ref']),'support_role_refs')
    semreq(type(d['reason']) is str and 1<=len(d['reason'])<=240 and bool(d['reason'].strip()),'support_reason')
    semreq(d['conditional_confirmation'] in ('confirmed','conflict','unknown'),'support_enum')
    if d['verdict']=='SUPPORTED':
        semreq(d['conditional_confirmation']=='confirmed','support_positive_conflict')
        semreq(d['actor']=='owner' and d['actuality']=='standing' and d['relation']==r['relation'] and d['conditions']==r['conditions'] and d['polarity']=='affirmed' and d['actor_refs']==['c1'] and AR.support_roles(d,t,cid) and d['action_ref']==r['action_ref']=='c1' and d['qualifier_ref']==r['qualifier_ref']=='c2' and d['direction']=='qualifier_to_action','support_positive_conflict')
    elif positive:raise ValueError('prior_support_not_positive')
    return d['verdict']=='SUPPORTED'

def validate_review_output(stage,raw,source_text,source_evidence,candidate,prior,scope_proof,stable_binding_sha256,typed_packet=None):
    """Local structural agreement only, not a proof of semantic truth.
    Invalid/discordant raises; supported means candidate for next host gate,
    not memory authority. Preserve raw externally and never retry to vote."""
    build_review_request(stage,source_text,source_evidence,candidate,prior,scope_proof,stable_binding_sha256,typed_packet)
    d=parse(raw);cid=candidate['id'];rel=prior['RELATION']
    if stage=='SUPPORT':
        accepted=_validate_support(d,cid,rel,prior['ACTUALITY'])
        if accepted:req(CR.same(source_text,source_evidence,rel['conditional_roles'],d['conditional_roles']),'conditional_support_disagreement')
    else:
        strict(d,Q_FIELDS);req(d['id']==cid,'candidate_id')
        for k,e in [('verdict',VALID_VERDICTS),('kind',KINDS),('qualifier',QUALIFIERS),('typed_consistency',('exact','conflict','unknown')),('conditions',CONDITIONS),('utility_consistency',('supported','conflict','unknown')),('dependent_contribution',('supported','not_material','unknown'))]:_enum(d[k],e)
        req(refs(d['primary_refs']) and refs(d['qualifier_refs']) and refs(d['utility_refs']) and refs(d['dependent_refs']),'role_ref_shape');_reason(d)
        accepted=d['verdict']=='SUPPORTED'
        _enum(d['conditional_confirmation'],('confirmed','conflict','unknown'));_enum(d['condition_actor'],ACTORS);_enum(d['condition_actuality'],ACTUALITY);_enum(d['condition_polarity'],POLARITY)
        if accepted:
            req(d['conditional_confirmation']=='confirmed' and d['condition_actor']=='owner' and d['condition_actuality']=='standing' and d['condition_polarity']=='affirmed' and CR.same(source_text,source_evidence,rel['conditional_roles'],d['conditional_roles']),'conditional_qualification_disagreement')
            q=prior['QUALIFY']
            req(d['typed_consistency']=='exact' and d['kind']==q['kind'] and d['qualifier']==q['qualifier'] and d['conditions']==rel['conditions'] and d['primary_refs']==['c1'] and d['qualifier_refs']==['c2'] and d['utility_consistency']=='supported' and d['dependent_contribution']=='supported' and d['utility_refs']==list(REFS) and d['dependent_refs']==['c2'],'positive_qualification_disagrees_or_incomplete')
    return {'parsed':d,'accepted_review_evidence':accepted,'mode':'same_model_reference_free_recheck','write_authorized':False,'semantic_truth_proven':False}
