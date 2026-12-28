"""Reference-free r179 six-stage FACT integrated-utility audit request/validation contract (pure, no execution).
Trusted host must provide exact current source, actual prior settled outputs,
lease/trace and independent authority outside this module. No gold inputs.
A second same-model call is not independent human or model-weight evidence.
"""
import json,hashlib,unicodedata
from . import owner_memory_importance_compact as C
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
SUPPORT_FIELDS=('id','verdict','actor','actuality','relation','conditions','polarity','actor_refs','actuality_refs','action_refs','relation_refs','reason')
Q_FIELDS=('id','verdict','kind','qualifier','typed_consistency','primary_refs','qualifier_refs','conditions','utility_consistency','dependent_contribution','utility_refs','dependent_refs','reason')
L_FIELDS=('id','lane','evidence','why')
PROMPTS={
'SUPPORT':'独立复核前序判断是否真正被原文支持。以前序输出为待审核建议，不是事实或答案；优先原文完整证据和候选原始引用。逐项检查行动者、实际或持续状态、具体行动与目的/限定的关系、条件是否完整，以及肯定、否定、拒绝、撤回或混合立场。不能将否定或拒绝认作肯定行动。不要因相邻或同源合并，不把转述/计划/假设当成本人实际做法。任何矛盾、错误主体、缺失条件或不成立的关系必须拒绝；不能证明或存在多解则PENDING。只有完整语义和各自证据用途均明确才能SUPPORTED。不要重新评价重要性或保存期限。各refs只列实际对应原文地址，reason简明说明依据或不确定。只返回JSON，不授权。',
'QUALIFY_SUPPORT':'独立复核后置结构提议是否忠实表示已审核的原文命题。以前序判定、期限和结构为待核建议，原文为证据。核对typed_packet的原始引用、主体动作与目的/限定关系、条件及关系方向，不能将目的写成限制或把假设变成已完成。若有矛盾REJECTED，缺证/多解PENDING，只有完整结构与原文及前序确认一致才SUPPORTED。独立核对L同一why是否同时包含有原文依据的具体跨会话用途，以及若省略从项会失去的实质目的或限定；若只支持其一、泛泛好处、假想新事实或缺证，不得判SUPPORTED。不要投票重判整体重要性或时效，不改变候选、不添加事实。分别列primary、qualifier及utility和dependent证据编号及简明原因；只返回JSON，不授权。'}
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
SUPPORTS=('ENTAILED','CONTRADICTED','INSUFFICIENT','UNKNOWN')
FACT_FIELDS=('id','support','actor','actuality','relation','conditions','polarity','evidence','actor_refs','actuality_refs','action_refs','relation_refs')
FACT_PROMPT="只判断当前完整原文框架的事实含义，各维度独立。原文地址不是事实成立证明。分别判断整体蕴含、主体、实际或持续状态、动作与目的或限定的有向关系、条件是否完整、立场是肯定/否定/拒绝/撤回/混合/不明。已明确他人、计划、转述、假设、否定或不相关从句必须据实表达；没有足够证据可逐项unknown/INSUFFICIENT，不能猜测。只列各用途实际对应的原文地址，未知可空；不能用全部引用充当每项证据，不得因相邻合并。不要评定重要性、保留期限或授权。只输出紧凑JSON。"
def build_fact_request(source_text,rows,candidate):
    source_check(source_text,rows,candidate)
    props={'id':enums([candidate['id']]),'support':enums(SUPPORTS),'actor':enums(ACTORS),'actuality':enums(ACTUALITY),'relation':enums(RELATIONS),'conditions':enums(CONDITIONS),'polarity':enums(POLARITY)}
    props.update({k: ref_schema() for k in ('evidence','actor_refs','actuality_refs','action_refs','relation_refs')})
    visible={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':{k:candidate[k] for k in ('id','claim','refs','atoms')}}
    schema={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
    return {'messages':[{'role':'system','content':FACT_PROMPT},{'role':'user','content':canon(visible)}],'response_format':{'type':'json_schema','json_schema':{'name':'q08_FACT_v1','strict':True,'schema':schema}}}
def _validate_fact(d,cid):
    strict(d,FACT_FIELDS);req(d['id']==cid,'candidate_id')
    for k,e in [('support',SUPPORTS),('actor',ACTORS),('actuality',ACTUALITY),('relation',RELATIONS),('conditions',CONDITIONS),('polarity',POLARITY)]:_enum(d[k],e)
    for k in ('evidence','actor_refs','actuality_refs','action_refs','relation_refs'):req(refs(d[k]),'fact_ref_shape')
    # Valid nonpositive replies remain genuine settled evidence, but cannot continue.
    return d['support']=='ENTAILED' and set(d['evidence'])==set(REFS) and d['actor']=='owner' and d['actor_refs']==['c1'] and d['actuality']=='standing' and d['actuality_refs']==['c1'] and d['relation'] in ('purpose','restriction') and d['conditions'] in ('preserved','not_applicable') and d['polarity']=='affirmed' and d['action_refs']==['c1'] and d['relation_refs']==['c2']
def validate_fact_output(raw,source_text,rows,candidate):
    build_fact_request(source_text,rows,candidate)
    d=parse(raw)
    return {'parsed':d,'positive':_validate_fact(d,candidate['id']),'write_authorized':False,'semantic_truth_proven':False}
def prior_check(prior,candidate,stage,source_text,source_evidence,scope_proof,stable_binding_sha256):
    names=('I','FACT')
    strict(prior,names if stage=='SUPPORT' else ((*names,'SUPPORT') if stage=='L' else (*names,'SUPPORT','L','QUALIFY')))
    cid=candidate['id']
    iv=C.validate_importance_output(canon(prior['I']),source_text,source_evidence,candidate,scope_proof,stable_binding_sha256)
    req(not iv['all_explicit_low'],'compact_importance_all_low')
    r=prior['FACT'];req(_validate_fact(r,cid),'FACT_gate')
    if stage in ('L','QUALIFY_SUPPORT'):
        _validate_support(prior['SUPPORT'],cid,r,positive=True)
    if stage=='QUALIFY_SUPPORT':
        req(_validate_utility(prior['L'],cid),'L_gate')
        q=prior['QUALIFY'];strict(q,('id','kind','qualifier','refs'))
        req(q['id']==cid and q['kind'] in ('standing_statement','standing_policy') and q['qualifier']==r['relation'] and q['refs']==list(REFS),'Q_gate')
    return r

UTILITY_PROMPT='仅判断已经过完整原文、主体、实际性、关系与独立支持审核的整体含义是否值得跨会话保留。不重新评定主体关系或首筛重要性。只用一个简短why说明：如果KEEP_DURABLE，必须同时说清原文支持的具体未来情境中哪项回答、建议、约束或行动安排会怎样改变，以及若省略原文明确目的或限定会失去什么实质目标或限制。不得把假想用途写成新事实，不能只说泛泛有用。若无法证明其中任一项，依实际选择UNKNOWN、RECENT或DROP，并在why简短说明依据或不确定；任何lane都不能留空理由。保持完整原文条件与证据地址，不改写候选或授权。只输出紧凑JSON。'
def build_utility_request(source_text,source_evidence,candidate,prior,scope_proof,stable_binding_sha256):
    source_check(source_text,source_evidence,candidate)
    prior_check(prior,candidate,'L',source_text,source_evidence,scope_proof,stable_binding_sha256)
    props={'id':enums([candidate['id']]),'lane':enums(['KEEP_DURABLE','RECENT','DROP','UNKNOWN']),'evidence':ref_schema(),
           'why':{'type':'string','minLength':8,'maxLength':160}}
    # First importance remains actual ledger evidence but is not visible in L.
    visible={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':source_evidence,'candidate':{k:candidate[k] for k in ('id','claim','refs','atoms')},'prior_proposals':{k:prior[k] for k in ('FACT','SUPPORT')}}
    schema={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
    return {'messages':[{'role':'system','content':UTILITY_PROMPT},{'role':'user','content':canon(visible)}],
            'response_format':{'type':'json_schema','json_schema':{'name':'q08_single_rationale_utility_L','strict':True,'schema':schema}}}

def _bounded_explanation(v):
    # Shape only; meaningful BOTH contributions require actual Q support.
    return type(v) is str and 8<=len(v)<=160 and v.strip()==v and any(x.isalnum() for x in v) and not any(unicodedata.category(x).startswith('C') for x in v)

def _validate_utility(d,cid):
    strict(d,L_FIELDS);req(d['id']==cid and d['lane'] in ('KEEP_DURABLE','RECENT','DROP','UNKNOWN'),'utility_identity_or_lane')
    positive=d['lane']=='KEEP_DURABLE'
    req(refs(d['evidence'],d['lane']=='UNKNOWN'),'utility_refs')
    req(_bounded_explanation(d['why']),'utility_explanation')
    if positive:req(d['evidence']==list(REFS),'utility_full_meaning_refs')
    return positive

def validate_utility_output(raw,source_text,source_evidence,candidate,prior,scope_proof,stable_binding_sha256):
    build_utility_request(source_text,source_evidence,candidate,prior,scope_proof,stable_binding_sha256)
    d=parse(raw);positive=_validate_utility(d,candidate['id'])
    return {'parsed':d,'positive':positive,'write_authorized':False,'semantic_truth_proven':False}

def packet_check(packet,rows,q):
    qual=q['qualifier']
    expected={'kind':q['kind'],'addresses':[{'at':1,'quote':rows[0]['text'],'role':'primary'},{'at':2,'quote':rows[1]['text'],'role':qual}],'links':[{'from':2,'to':1,'kind':qual+'_of'}]}
    req(packet==expected,'exact_typed_packet')
def build_review_request(stage,source_text,source_evidence,candidate,prior,scope_proof,stable_binding_sha256,typed_packet=None):
    """Pure strict template only. prior must be parsed exact settled model raw
    by actual host; this function cannot certify execution/authorization."""
    req(stage in STAGES,'unsupported_stage')
    source_check(source_text,source_evidence,candidate);prior_check(prior,candidate,stage,source_text,source_evidence,scope_proof,stable_binding_sha256)
    props={'id':enums([candidate['id']]),'verdict':enums(VALID_VERDICTS)}
    if stage=='SUPPORT':
        req(typed_packet is None,'unexpected_typed')
        props.update(actor=enums(ACTORS),actuality=enums(ACTUALITY),relation=enums(RELATIONS),conditions=enums(CONDITIONS),polarity=enums(POLARITY),actor_refs=ref_schema(),actuality_refs=ref_schema(),action_refs=ref_schema(),relation_refs=ref_schema())
    else:
        packet_check(typed_packet,source_evidence,prior['QUALIFY'])
        props.update(kind=enums(KINDS),qualifier=enums(QUALIFIERS),typed_consistency=enums(('exact','conflict','unknown')),primary_refs=ref_schema(),qualifier_refs=ref_schema(),conditions=enums(CONDITIONS),utility_consistency=enums(('supported','conflict','unknown')),dependent_contribution=enums(('supported','not_material','unknown')),utility_refs=ref_schema(),dependent_refs=ref_schema())
    props['reason']={'type':'string','minLength':1,'maxLength':240}
    visible={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':source_evidence,'candidate':{k:candidate[k] for k in ('id','claim','refs','atoms')},'prior_proposals':prior}
    if stage=='QUALIFY_SUPPORT':visible['typed_packet']=typed_packet
    schema={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
    return {'messages':[{'role':'system','content':PROMPTS[stage]},{'role':'user','content':canon(visible)}],'response_format':{'type':'json_schema','json_schema':{'name':'q08_reference_free_'+stage,'strict':True,'schema':schema}}}

def _enum(v,allowed):req(type(v) is str and v in allowed,'enum')
def _reason(d):req(type(d['reason']) is str and 1<=len(d['reason'])<=240 and bool(d['reason'].strip()),'reason')
def _validate_support(d,cid,r,positive=False):
    strict(d,SUPPORT_FIELDS);req(d['id']==cid,'candidate_id')
    for k,e in [('verdict',VALID_VERDICTS),('actor',ACTORS),('actuality',ACTUALITY),('relation',RELATIONS),('conditions',CONDITIONS),('polarity',POLARITY)]:_enum(d[k],e)
    for k in ('actor_refs','actuality_refs','action_refs','relation_refs'):req(refs(d[k]),'role_ref_shape')
    _reason(d)
    if d['verdict']=='SUPPORTED':
        req(d['actor']=='owner' and d['actuality']=='standing' and d['relation']==r['relation'] and d['conditions']==r['conditions'] and d['polarity']==r['polarity']=='affirmed' and d['actor_refs']==['c1'] and d['actuality_refs']==['c1'] and d['action_refs']==['c1'] and d['relation_refs']==['c2'],'positive_support_disagrees_or_incomplete')
    elif positive:raise ValueError('prior_support_not_positive')
    return d['verdict']=='SUPPORTED'

def validate_review_output(stage,raw,source_text,source_evidence,candidate,prior,scope_proof,stable_binding_sha256,typed_packet=None):
    """Local structural agreement only, not a proof of semantic truth.
    Invalid/discordant raises; supported means candidate for next host gate,
    not memory authority. Preserve raw externally and never retry to vote."""
    build_review_request(stage,source_text,source_evidence,candidate,prior,scope_proof,stable_binding_sha256,typed_packet)
    d=parse(raw);cid=candidate['id'];rel=prior['FACT']
    if stage=='SUPPORT':
        accepted=_validate_support(d,cid,rel)
    else:
        strict(d,Q_FIELDS);req(d['id']==cid,'candidate_id')
        for k,e in [('verdict',VALID_VERDICTS),('kind',KINDS),('qualifier',QUALIFIERS),('typed_consistency',('exact','conflict','unknown')),('conditions',CONDITIONS),('utility_consistency',('supported','conflict','unknown')),('dependent_contribution',('supported','not_material','unknown'))]:_enum(d[k],e)
        req(refs(d['primary_refs']) and refs(d['qualifier_refs']) and refs(d['utility_refs']) and refs(d['dependent_refs']),'role_ref_shape');_reason(d)
        accepted=d['verdict']=='SUPPORTED'
        if accepted:
            q=prior['QUALIFY']
            req(d['typed_consistency']=='exact' and d['kind']==q['kind'] and d['qualifier']==q['qualifier'] and d['conditions']==rel['conditions'] and d['primary_refs']==['c1'] and d['qualifier_refs']==['c2'] and d['utility_consistency']=='supported' and d['dependent_contribution']=='supported' and d['utility_refs']==list(REFS) and d['dependent_refs']==['c2'],'positive_qualification_disagrees_or_incomplete')
    return {'parsed':d,'accepted_review_evidence':accepted,'mode':'same_model_reference_free_recheck','write_authorized':False,'semantic_truth_proven':False}
