"""Isolated native model provider preparation only; no network or memory write.
Factory receives no source. Host owns fresh source binding, leases, execution
authorization, settlement and independent support review. External conductor
is an injected trusted callback; no default executor or endpoint.
"""
from dataclasses import dataclass,asdict
import inspect,itertools,json,hashlib
from . import owner_memory_background_review as B, owner_memory_linear_review as R, owner_memory_typed_review as T
from . import owner_memory_groups as G

INPUT_SOURCE_IDS={}  # private source allowlist removed
MODEL='qwen4-35b-a3b-spark-uc-nvfp4'
ROLES=('context_refs','event_refs','action_refs','relation_refs')
PROMPTS={
'A':'只从当前用户原话提出值得后续审核的独立完整命题候选。保留具体主体、长期或过去/计划状态、否定、限制和目的；不把第三人说法变成本人事实，不猜任务完成。若一项明确长期做法或规则由两个分句组成，可提出一个保留两句完整含义的claim，refs列支持的原文编号；kind/qualifier仅是候选结构建议，unknown/other可用，不代表已接受。若无可提议内容可返回空atoms。只返回JSON，不执行、不授权、不添加事实。',
'I':'只评估给定候选如果成立是否具有实际未来用途。明确低价值才LOW，不确定UNCERTAIN继续。不要重写候选，不判断最终长期/近期或来源真实性。引用实际来源编号，返回JSON。',
'S':'只依据完整原话检验给定候选是否被支持、主体以及实际性和限定。明确反驳CONTRADICTED，缺证/多解INSUFFICIENT，完整支持ENTAILED。第一人称未引述通常指用户；引述内可能是第三人。四角色refs分别为场景、事件、行动与关系，规范子集字符串，NONE为空。不以同源邻近猜关系，不评价持久价值。无权写或授权。',
'ACTOR':'只复核原候选的用户本人行动与关系，原话第一人称与引述区分。USER_ACTION_IN_EVENT须本人参与有明确支持；背景、第三方或缺证分别区分。不重新投票，不证明授权。四角色refs规范子集字符串，NONE为空；只返回JSON。',
'L':'只判断已经待核候选的时间适用类别：已发生的重要历史经历可长期，明确稳定规则为KEEP_DURABLE，有限近期安排及停止界为RECENT，不适用DROP或不确定UNKNOWN。不要重判价值、改写原候选、推断完成或权限。返回JSON。'}
def require(v,msg):
    if not v:raise ValueError(msg)
canonical=T.canonical
digest=T.digest
def objhash(x):return digest(canonical(x))
def strict(d,keys):require(type(d) is dict and set(d)==set(keys),'provider_field_mismatch')
def enums(v):return {'type':'string','enum':list(v)}
def ref_schema(ids):return {'type':'array','maxItems':len(ids),'items':enums(ids)}
def _pairs(items):
    d={}
    for k,v in items:require(k not in d,'duplicate_json_key');d[k]=v
    return d
def _constant(_):raise ValueError('invalid_json_constant')
def parse(raw):
    require(type(raw) is str and len(raw)<=24000,'invalid_raw')
    return json.loads(raw,object_pairs_hook=_pairs,parse_constant=_constant)
def _hex(x):return type(x) is str and len(x)==64 and all(c in '0123456789abcdef' for c in x)
def _source(current,binding):
    require(type(current) is G.VerifiedSource and type(binding) is B.BackgroundBinding,'native_binding_type')
    require(binding.channel=='web' and binding.subject and binding.session and binding.message==current.message and binding.digest==digest(current.text) and current.observed_at==binding.received and current.prior_user is False,'native_source_mismatch')
    require(binding.digest in INPUT_SOURCE_IDS,'not_frozen_synthetic_source')
    rows=R.source_evidence(current)
    require([r['id'] for r in rows]==['c1','c2'],'narrow_native_two_addresses_required')
    return rows
def _candidate(claim,refs,source_sha):
    require(type(claim) is str and 1<=len(claim)<=240 and claim.strip()==claim and refs==['c1','c2'],'incomplete_candidate')
    return {'id':'a-'+objhash({'source_sha256':source_sha,'claim':claim,'refs':refs})[:16],
            'claim':claim,'source_sha256':source_sha,'version':'native-A-v1','refs':refs}
def _request(stage,rows,candidate=None):
    require(stage in PROMPTS,'unknown_stage')
    ids=[r['id'] for r in rows];require(ids==['c1','c2'],'narrow_sources')
    if stage=='A':
        ap={'claim':{'type':'string','minLength':1,'maxLength':240},'refs':ref_schema(ids),
            'kind':enums(['standing_statement','standing_policy','other']),'qualifier':enums(['purpose','restriction','unknown'])}
        props={'atoms':{'type':'array','maxItems':4,'items':{'type':'object','properties':ap,'required':list(ap),'additionalProperties':False}}}
        visible={'source_evidence':rows}
    else:
        require(candidate is not None,'missing_candidate');props={'id':enums([candidate['id']])}
        visible={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':candidate}
        if stage=='I':props.update(importance=enums(['IMPORTANT','LOW','UNCERTAIN']),evidence=ref_schema(ids))
        elif stage=='S':
            props.update(support=enums(['ENTAILED','CONTRADICTED','INSUFFICIENT']),actor=enums(['owner','other','group','unknown']),actuality=enums(['actual','standing','planned','hypothetical','reported','unknown']),conditions=enums(['preserved','not_applicable','missing','unclear']))
            props.update({k:enums(['NONE','c1','c2','c1+c2']) for k in ROLES})
        elif stage=='ACTOR':
            props.update(binding=enums(['USER_ACTION_IN_EVENT','USER_CONTEXT_ONLY','OTHER_ACTION','UNKNOWN']))
            props.update({k:enums(['NONE','c1','c2','c1+c2']) for k in ROLES})
        else:props.update(lane=enums(['KEEP_DURABLE','RECENT','DROP','UNKNOWN']),evidence=ref_schema(ids))
    sch={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
    return {'messages':[{'role':'system','content':PROMPTS[stage]},{'role':'user','content':canonical(visible)}],
            'response_format':{'type':'json_schema','json_schema':{'name':'q08_native_linear_'+stage,'strict':True,'schema':sch}}}

@dataclass(frozen=True)
class Prepared:
    stage:str
    wire_json:str
    wire_sha256:str
    template_sha256:str
    source_sha256:str
    stable_binding_sha256:str
    candidate_sha256:str
    trace_sha256:str
    metadata_json:str
class NativeProvider:
    def __init__(self,executor):
        require(callable(executor) and inspect.iscoroutinefunction(executor),'trusted_async_executor_required')
        self._executor=executor
    def prepare(self,stage,current,binding,payload,candidate_sha,trace_sha):
        """Pure builder under host's fresh short lock; no model network or authority."""
        rows=_source(current,binding)
        require(_hex(trace_sha),'trace_sha')
        if stage=='A':
            require(payload=={} and candidate_sha=='pre-candidate' and trace_sha==objhash([]),'A_binding')
            candidate=None
        else:
            strict(payload,('source_role','speaker','source_evidence','candidate'))
            require(payload['source_role']=='user' and payload['speaker']=='authenticated_current_owner' and canonical(payload['source_evidence'])==canonical(rows),'native_source_rows_mismatch')
            visible=payload['candidate'];strict(visible,('id','claim','refs'))
            full=_candidate(visible['claim'],visible['refs'],binding.digest)
            require(visible['id']==full['id'] and _hex(candidate_sha) and candidate_sha==objhash(full),'candidate_sha_mismatch')
            candidate=visible
        template=_request(stage,rows,candidate)
        wire={'model':MODEL,'temperature':0,'top_p':1,'max_tokens':3072,'stream':True,'stream_options':{'include_usage':True},
              'chat_template_kwargs':{'enable_thinking':True,'reasoning_effort':'xhigh'},'thinking_token_budget':1536,**template}
        wire_json=canonical(wire)
        metadata=canonical({'case_id':INPUT_SOURCE_IDS[binding.digest],'allowed_ids':['c1','c2'],
                            'candidate_ids':[] if candidate is None else [candidate['id']]})
        return Prepared(stage,wire_json,digest(wire_json),objhash(template),binding.digest,objhash(asdict(binding)),candidate_sha,trace_sha,metadata)
    def build_case(self,current,binding,raw):
        """Host calls only AFTER exact A lease settlement, under fresh source guard."""
        rows=_source(current,binding);d=parse(raw);strict(d,('atoms',));a=d['atoms']
        require(type(a) is list and len(a)==1,'A_empty_or_multiple_pending')
        atom=a[0];strict(atom,('claim','refs','kind','qualifier'))
        c=_candidate(atom['claim'],atom['refs'],binding.digest)
        require(atom['kind'] in ('standing_statement','standing_policy') and atom['qualifier'] in ('purpose','restriction'),'unsupported_typed_shape')
        q=atom['qualifier']
        typed={'kind':atom['kind'],'addresses':[{'at':1,'quote':rows[0]['text'],'role':'primary'},{'at':2,'quote':rows[1]['text'],'role':q}],
               'links':[{'from':2,'to':1,'kind':q+'_of'}]}
        # Structural task requirements, not model truth or authorization.
        required={'context_refs':['c1'],'event_refs':[],'action_refs':['c1'],'relation_refs':['c2']}
        return {'candidate':c,'required_refs':required,'typed_proposal':typed,'allow_actor_recheck':True}
    async def execute(self,prepared,lease,mark_running,settle):
        """Outside owner.lock; host controls lease/settlement. Delegates guarded conductor."""
        require(type(prepared) is Prepared and digest(prepared.wire_json)==prepared.wire_sha256,'prepared_wire_changed')
        require(inspect.iscoroutinefunction(mark_running) and inspect.iscoroutinefunction(settle),'host_async_callbacks_required')
        raw=await self._executor(prepared,lease,mark_running,settle)
        require(type(raw) is str,'guarded_execution_no_raw')
        # Transport/settlement proof is host-owned; parsing this is never authority.
        parse(raw)
        return raw
def make_factory(executor):
    """Host supplies reviewed strict external conductor (or explicitly synthetic fixture)."""
    require(callable(executor) and inspect.iscoroutinefunction(executor),'trusted_async_executor_required')
    def factory():return NativeProvider(executor)
    return factory
