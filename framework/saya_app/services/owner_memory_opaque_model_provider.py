"""Isolated r169 opaque extraction, with late typed structure proposal.
No network, grant creation, persistence or authorization. Host must lease
and settle every stage, and independently verify support and type relation.
"""
from dataclasses import asdict
from . import owner_memory_native_model_provider as V
from . import owner_memory_background_review as B, owner_memory_groups as G

INPUT_SOURCE_IDS={}  # private source allowlist removed
A_PROMPT='只从完整当前用户原话提出值得以后独立审核的完整命题候选，不分类，不判断重要性或保存期限。可逐字保留原话或忠实简述；主体、时间、否定、目的及限制不可丢。每项claim附支持的原文refs，不能凭邻接增加关系或把他人说法变成本人。只返回JSON；没有可提议命题才空数组。无权写入、执行或授权。'
Q_PROMPT='只判断给定候选在完整原文中是否属于持续性陈述或规则、第二分句与第一分句是否明确有目的或限制关系。不是这两类或缺证时输出other或unknown；不重判价值、来源审核、保存期限，不改写候选，不推断关系或授权。引用支持完整结构的原文编号。只返回JSON。'

def _source(current,binding):
    V.require(type(current) is G.VerifiedSource and type(binding) is B.BackgroundBinding,'native_binding_type')
    V.require(binding.channel=='web' and binding.subject and binding.session and binding.message==current.message and binding.digest==V.digest(current.text) and current.observed_at==binding.received and current.prior_user is False,'native_source_mismatch')
    V.require(binding.digest in INPUT_SOURCE_IDS,'not_frozen_opaque_synthetic_source')
    rows=V.R.source_evidence(current)
    V.require([r['id'] for r in rows]==['c1','c2'],'narrow_native_two_addresses_required')
    return rows

def _request(stage,rows,candidate=None):
    if stage not in ('A','QUALIFY'):return V._request(stage,rows,candidate)
    ids=[r['id'] for r in rows]
    V.require(ids==['c1','c2'],'narrow_sources')
    if stage=='A':
        ap={'claim':{'type':'string','minLength':1,'maxLength':240},'refs':V.ref_schema(ids)}
        props={'atoms':{'type':'array','maxItems':4,'items':{'type':'object','properties':ap,'required':list(ap),'additionalProperties':False}}}
        visible={'source_evidence':rows};prompt=A_PROMPT
    else:
        V.require(type(candidate) is dict,'missing_candidate')
        props={'id':V.enums([candidate['id']]),'kind':V.enums(['standing_statement','standing_policy','other']),
               'qualifier':V.enums(['purpose','restriction','unknown']),'refs':V.ref_schema(ids)}
        visible={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':candidate};prompt=Q_PROMPT
    sch={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
    return {'messages':[{'role':'system','content':prompt},{'role':'user','content':V.canonical(visible)}],
            'response_format':{'type':'json_schema','json_schema':{'name':'q08_native_opaque_'+stage,'strict':True,'schema':sch}}}

class OpaqueProvider(V.NativeProvider):
    def prepare(self,stage,current,binding,payload,candidate_sha,trace_sha):
        rows=_source(current,binding)
        V.require(V._hex(trace_sha),'trace_sha')
        if stage=='A':
            V.require(payload=={} and candidate_sha=='pre-candidate' and trace_sha==V.objhash([]),'A_binding')
            candidate=None
        else:
            V.strict(payload,('source_role','speaker','source_evidence','candidate'))
            V.require(payload['source_role']=='user' and payload['speaker']=='authenticated_current_owner' and V.canonical(payload['source_evidence'])==V.canonical(rows),'native_source_rows_mismatch')
            visible=payload['candidate'];V.strict(visible,('id','claim','refs'))
            full=V._candidate(visible['claim'],visible['refs'],binding.digest)
            V.require(visible['id']==full['id'] and V._hex(candidate_sha) and candidate_sha==V.objhash(full),'candidate_sha_mismatch')
            candidate=visible
        template=_request(stage,rows,candidate)
        wire={'model':V.MODEL,'temperature':0,'top_p':1,'max_tokens':3072,'stream':True,'stream_options':{'include_usage':True},
              'chat_template_kwargs':{'enable_thinking':True,'reasoning_effort':'xhigh'},'thinking_token_budget':1536,**template}
        wire_json=V.canonical(wire)
        metadata=V.canonical({'case_id':INPUT_SOURCE_IDS[binding.digest],'allowed_ids':['c1','c2'],
                            'candidate_ids':[] if candidate is None else [candidate['id']]})
        return V.Prepared(stage,wire_json,V.digest(wire_json),V.objhash(template),binding.digest,V.objhash(asdict(binding)),candidate_sha,trace_sha,metadata)
    def build_case(self,*args,**kwargs):
        raise ValueError('opaque_requires_late_qualification')
    def build_opaque_case(self,current,binding,raw):
        """Call only after exact settled A under fresh host guard.
        One complete two-address candidate is the narrow test capability,
        not an extraction quality or arbitrary real multi-atom assertion.
        """
        _source(current,binding);d=V.parse(raw);V.strict(d,('atoms',));a=d['atoms']
        V.require(type(a) is list and len(a)==1,'A_empty_or_multiple_pending')
        atom=a[0];V.strict(atom,('claim','refs'))
        c=V._candidate(atom['claim'],atom['refs'],binding.digest)
        # Fixed narrow host role contract; never visible in model prompts.
        # Its semantic fulfillment requires independent host support review.
        required={'context_refs':['c1'],'event_refs':[],'action_refs':['c1'],'relation_refs':['c2']}
        return {'candidate':c,'required_refs':required,'allow_actor_recheck':True}
    def build_typed_proposal(self,current,binding,candidate,raw):
        """Call only after gated I/S/support/L and exact settled QUALIFY.
        This maps structure, not the truth of the proposed purpose/restriction.
        Final independent exact relation confirmation and fresh host compiler
        are still required before even review-only preview.
        """
        rows=_source(current,binding)
        V.strict(candidate,('id','claim','source_sha256','version','refs'))
        full=V._candidate(candidate['claim'],candidate['refs'],binding.digest)
        V.require(V.canonical(candidate)==V.canonical(full),'candidate_sha_mismatch')
        d=V.parse(raw);V.strict(d,('id','kind','qualifier','refs'))
        V.require(d['id']==full['id'] and d['refs']==full['refs'],'qualification_candidate_binding')
        V.require(d['kind'] in ('standing_statement','standing_policy') and d['qualifier'] in ('purpose','restriction'),'unsupported_typed_shape')
        q=d['qualifier']
        return {'kind':d['kind'],'addresses':[{'at':1,'quote':rows[0]['text'],'role':'primary'},{'at':2,'quote':rows[1]['text'],'role':q}],
                'links':[{'from':2,'to':1,'kind':q+'_of'}]}

def make_factory(executor):
    def factory():return OpaqueProvider(executor)
    return factory
