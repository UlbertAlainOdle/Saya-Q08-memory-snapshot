"""Prospective compact importance triage v3. Pure template/parser, no model/host.
Caller must independently verify current native scope, stage leases/settlement,
and hard permission/expiry gates. Never writes or proves semantic truth.
"""
import json,hashlib,unicodedata
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def digest(o):return sha(canon(o))
def need(ok,msg):
    if not ok:raise ValueError(msg)
def strict(d,keys):need(type(d) is dict and set(d)==set(keys),'field_shape')
def pairs(items):
    d={}
    for k,v in items:need(k not in d,'duplicate_key');d[k]=v
    return d
def nonfinite(_):raise ValueError('nonfinite')
MAX_RAW_CHARS=2048
MAX_TOTAL_WHITESPACE=256
MAX_WHITESPACE_RUN=32
MAX_TRAILING_WHITESPACE=16
def check_content_bounds(raw):
    """Exact decoded content, not SSE transport formatting. Never strips/fixes."""
    need(type(raw) is str and len(raw)<=MAX_RAW_CHARS,'content_length')
    total=run=0
    for ch in raw:
        if ch.isspace():total+=1;run+=1
        else:run=0
        need(total<=MAX_TOTAL_WHITESPACE and run<=MAX_WHITESPACE_RUN,'excess_content_whitespace')
    need(run<=MAX_TRAILING_WHITESPACE,'excess_trailing_whitespace')
def parse(raw):
    check_content_bounds(raw)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=nonfinite)
def hx(s):return type(s) is str and len(s)==64 and all(x in '0123456789abcdef' for x in s)
CLASSES=('USEFUL','LOW','UNCERTAIN')
STAGES=('I','I_LOW_RECHECK')
PROMPTS={'I': '只做未来用途首筛。分别看每个原文片段，假定片段所述成立：会不会改变以后某次具体回答、建议、行动安排、限制、任务衔接，或留下值得回顾的经历？近期也算。每个地址给USEFUL（具体可能用途）、LOW（明确没有可想见用途）、UNCERTAIN（证据不足或用途不明），e为对应原文地址，why为一句具体情境或排除理由。不要判断主体、实际性、句间关系、条件成立、期限、类型或授权，不合并相邻句、不添加事实、不强求积极用途。只输出紧凑JSON，勿输出多余空格、解释或尾随空白，JSON结束即停止。', 'I_LOW_RECHECK': '独立查看每个原文片段有没有原文支持的具体未来或近期用途：会改变什么回答、决定、安排、约束、任务衔接，或保留值得回顾的经历？允许明确没有，USEFUL/LOW/UNCERTAIN分别对应有用、明确无用、不确定。e为该项原文地址，why一句具体用途或排除理由。不要判断主体、实际性、关系、条件成立、期限、类型或授权，不合并相邻句，不添加事实。只输出紧凑JSON，勿输出多余空格、解释或尾随空白，JSON结束即停止。'}
def enums(xs):return {'type':'string','enum':list(xs)}
def source_scope_check(source_text,rows,candidate,proof,stable_binding_sha256):
    """Reconstruct narrow bounded exact scope; no relation assertion.
    Host source proof still required independently; this is not authenticity.
    """
    need(type(source_text) is str and 1<=len(source_text)<=480 and hx(stable_binding_sha256),'source_shape')
    need(type(rows) is list and len(rows)==2,'unsupported_surface_pending')
    ids=[];atoms=[];spans=[];prev=0
    def boundary_only(s):return all(ch.isspace() or unicodedata.category(ch).startswith('P') for ch in s)
    for i,row in enumerate(rows,1):
        strict(row,('id','role','start','end','text'))
        a,b=row['start'],row['end'];ref='c'+str(i)
        need(row['id']==ref and row['role']=='user' and type(a) is int and type(b) is int and prev<=a<b<=len(source_text) and source_text[a:b]==row['text'] and boundary_only(source_text[prev:a]),'native_span_binding')
        ids.append(ref);atoms.append({'claim':row['text'],'refs':[ref]})
        spans.append({'id':ref,'start':a,'end':b,'quote_sha256':sha(row['text'])});prev=b
    need(boundary_only(source_text[prev:]),'uncovered_source_content')
    base={'claim':source_text,'source_sha256':sha(source_text),'version':'native-source-scope-v1','refs':ids,'atoms':atoms}
    expected={'id':'u-'+digest(base)[:16],**base}
    need(candidate==expected,'candidate_scope_mismatch')
    scope={'schema':'native-source-scope-v1','origin':'host_exact_current_source','source_sha256':sha(source_text),'stable_binding_sha256':stable_binding_sha256,'source_evidence_sha256':digest(rows),'spans':spans,'coverage_refs':ids,'shape':'two_address_review','candidate_sha256':digest(expected),'write_authorized':False}
    need(proof==scope,'native_scope_mismatch')
    return ids

def build_importance_request(stage,source_text,source_evidence,candidate,scope_proof,stable_binding_sha256):
    """Pure compact schema, no previous verdict or reason in challenge."""
    need(stage in STAGES,'unsupported_importance_stage')
    ids=source_scope_check(source_text,source_evidence,candidate,scope_proof,stable_binding_sha256)
    props={'id':enums([candidate['id']])}
    for ref in ids:
        fields={'v':enums(CLASSES),'e':enums([ref,'+'.join(ids)]),'why':{'type':'string','minLength':4,'maxLength':100}}
        props[ref]={'type':'object','properties':fields,'required':['v','e','why'],'additionalProperties':False}
    schema={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
    visible={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':source_evidence,'candidate':{k:candidate[k] for k in ('id','claim','refs','atoms')}}
    return {'messages':[{'role':'system','content':PROMPTS[stage]},{'role':'user','content':canon(visible)}],
            'response_format':{'type':'json_schema','json_schema':{'name':'q08_importance_compact_v3_'+stage,'strict':True,'schema':schema}}}

def validate_importance_output(raw,source_text,source_evidence,candidate,scope_proof,stable_binding_sha256):
    """Structural only. Compact why must be independently judged for actual usefulness."""
    ids=source_scope_check(source_text,source_evidence,candidate,scope_proof,stable_binding_sha256)
    d=parse(raw);strict(d,('id',*ids));need(d['id']==candidate['id'],'candidate_id')
    normalized=[]
    for ref in ids:
        item=d[ref];strict(item,('v','e','why'))
        imp=item['v'];e=item['e'];why=item['why']
        need(type(imp) is str and imp in CLASSES and type(e) is str and e in (ref,'+'.join(ids)),'assessment_ref_or_enum')
        need(type(why) is str and 4<=len(why)<=100 and why.strip()==why and any(ch.isalnum() for ch in why) and not any(unicodedata.category(ch).startswith('C') for ch in why),'why_shape')
        normalized.append({'ref':ref,'importance':imp,'scenario':why,'evidence_refs':e.split('+')})
    labels=[x['importance'] for x in normalized]
    return {'parsed':d,'normalized_assessments':normalized,'all_explicit_low':all(x=='LOW' for x in labels),'aggregate':'LOW' if all(x=='LOW' for x in labels) else ('USEFUL' if 'USEFUL' in labels else 'UNCERTAIN'),'write_authorized':False,'semantic_truth_proven':False}

def resolve_gate(first_raw,source_text,source_evidence,candidate,scope_proof,stable_binding_sha256,*,hard_gate_ok,challenge_enabled=False,challenge_attempted=False,challenge_raw=None):
    """Compare single vs optional LOW-only challenge on identical first raw.
    No authority inference. The host must independently attest actual settled
    raw and hard gate; false/missing/expired/error is not a model uncertainty.
    """
    def result(status,why,**extra):
        return {'status':status,'why':why,'write_authorized':False,'semantic_truth_proven':False,**extra}
    if hard_gate_ok is not True:return result('PENDING','hard_gate_blocked')
    try:
        f=validate_importance_output(first_raw,source_text,source_evidence,candidate,scope_proof,stable_binding_sha256)
    except (ValueError,TypeError,KeyError):return result('PENDING','invalid_first_output')
    if not f['all_explicit_low']:
        if challenge_attempted or challenge_raw is not None:return result('PENDING','unexpected_challenge')
        return result('CONTINUE_REVIEW','first_useful_or_uncertain',first=f)
    if not challenge_enabled:
        if challenge_attempted or challenge_raw is not None:return result('PENDING','unexpected_challenge')
        return result('DROP','single_strict_all_low',first=f)
    if not challenge_attempted:
        if challenge_raw is not None:return result('PENDING','unverified_challenge')
        return result('CHALLENGE_REQUIRED','strict_all_low_first',first=f)
    if challenge_raw is None:return result('PENDING','challenge_unavailable',first=f)
    try:
        q=validate_importance_output(challenge_raw,source_text,source_evidence,candidate,scope_proof,stable_binding_sha256)
    except (ValueError,TypeError,KeyError):return result('PENDING','invalid_challenge_output',first=f)
    if q['all_explicit_low']:return result('DROP','both_strict_all_low',first=f,challenge=q)
    return result('CONTINUE_REVIEW','valid_disagreement_uncertain',first=f,challenge=q,aggregate='UNCERTAIN')
