"""Isolated r171 source-addressed bundles with single-duty support stages.
A retains one or two original proposals verbatim. The full source frame
is exact host source, not a merged semantic claim. No write or network.
"""
from dataclasses import asdict
from . import owner_memory_opaque_model_provider as O
V=O.V
G=V.G
B=V.B
INPUT_SOURCE_IDS={}  # private source allowlist removed
FRAME_SCOPE='candidate.claim是宿主逐字完整原文框架，并非已成立的合并命题；atoms是未验证的原始候选。不得仅凭相邻、共同来源或refs覆盖推断同一主体、因果、目的、时间或关系；必须保留每项原意，关系不成立或不明应保守返回不支持或不确定。'
def _source(current,binding):
    V.require(type(current) is G.VerifiedSource and type(binding) is B.BackgroundBinding,'native_binding_type')
    V.require(binding.channel=='web' and binding.subject and binding.session and binding.message==current.message and binding.digest==V.digest(current.text) and current.observed_at==binding.received and current.prior_user is False,'native_source_mismatch')
    V.require(binding.digest in INPUT_SOURCE_IDS,'not_frozen_bundle_synthetic_source')
    rows=V.R.source_evidence(current)
    V.require([r['id'] for r in rows]==['c1','c2'],'narrow_native_two_addresses_required')
    return rows

def _candidate(current,binding,atoms):
    """Structural source coverage only; disjoint atoms may be unrelated."""
    _source(current,binding)
    V.require(type(atoms) is list and 1<=len(atoms)<=2,'A_bundle_empty_or_unsupported_count')
    seen=set();claims=set()
    for a in atoms:
        V.strict(a,('claim','refs'))
        claim=a['claim'];refs=a['refs']
        V.require(type(claim) is str and 1<=len(claim)<=240 and claim.strip()==claim and claim not in claims,'invalid_bundle_atom_claim')
        V.require(type(refs) is list and refs in (['c1'],['c2'],['c1','c2']) and not seen.intersection(refs),'invalid_bundle_atom_refs')
        claims.add(claim);seen.update(refs)
    V.require(seen=={'c1','c2'},'A_bundle_partial_source')
    V.require(type(current.text) is str and 1<=len(current.text)<=480,'invalid_source_frame')
    # Canonical round-trip only copies immutable JSON values; no rewriting.
    frozen_atoms=V.parse(V.canonical(atoms))
    base={'claim':current.text,'source_sha256':binding.digest,'version':'native-bundle-A-v1','refs':['c1','c2'],'atoms':frozen_atoms}
    return {'id':'b-'+V.objhash(base)[:16],**base}

SPLIT_PROMPTS={"S0":"\u53ea\u6838\u5bf9\u5019\u9009\u5404\u539f\u59cbatom\u662f\u5426\u5fe0\u5b9e\u4e8e\u5404\u81ea\u539f\u6587\u8bc1\u636e\uff0c\u5e76\u4fdd\u6301\u539f\u8bdd\u5185\u5bb9\u5b8c\u6574\u3002\u662f\u5426\u786e\u4e3a\u7528\u6237\u672c\u4eba\u3001\u5b9e\u9645\u53d1\u751f\u6216\u957f\u671f\u505a\u6cd5\uff0c\u4ee5\u53ca\u4e24\u9879\u4e4b\u95f4\u7684\u5173\u7cfb\u53e6\u6709\u72ec\u7acb\u5ba1\u6838\uff0c\u672c\u6b65\u4e0d\u8981\u5224\u65ad\u3002\u5185\u5bb9\u660e\u786e\u76f8\u7b26\u4e3aENTAILED\uff0c\u539f\u6587\u660e\u786e\u76f8\u53cd\u4e3aCONTRADICTED\uff0c\u7f3a\u8bc1\u4e3aINSUFFICIENT\uff0c\u4e0d\u80fd\u5224\u65ad\u4e3aUNKNOWN\u3002\u5f15\u7528\u76f8\u5173\u539f\u6587\u7f16\u53f7\u3002\u56de\u590dJSON\uff0c\u4e0d\u6388\u6743\u3002","ACTOR":"\u53ea\u5b9a\u4f4d\u5019\u9009\u4e3b\u8981\u884c\u52a8\u7684\u884c\u52a8\u8005\u3002\u5f53\u524d\u7528\u6237\u8bf4\u8bdd\u8005\u7531\u5bbf\u4e3b\u786e\u8ba4\uff0c\u975e\u5f15\u8ff0\u7684\u7b2c\u4e00\u4eba\u79f0\u53ef\u6307\u5f53\u524d\u7528\u6237\uff0c\u4f46\u8f6c\u8ff0\u6216\u5f15\u7528\u5185\u7684\u7b2c\u4e00\u4eba\u79f0\u4e0d\u81ea\u52a8\u7b49\u4e8e\u7528\u6237\u3002\u672c\u4eba\u660e\u786e\u6267\u884c\u4e3aowner\uff0c\u5176\u4ed6\u4eba\u4e3aother\uff0c\u660e\u786e\u5171\u540c\u53c2\u4e0e\u4e3agroup\uff0c\u65e0\u6cd5\u5224\u65ad\u4e3aunknown\u3002\u5f15\u7528\u8bc1\u660e\u884c\u52a8\u8005\u7684\u539f\u6587\u7f16\u53f7\uff0c\u4e0d\u5224\u65ad\u65f6\u95f4\u3001\u4ef7\u503c\u6216\u4e24\u53e5\u5173\u7cfb\u3002\u53ea\u8fd4\u56deJSON\u3002","ACTUALITY":"\u53ea\u5224\u65ad\u5019\u9009\u4e3b\u8981\u884c\u52a8\u7684\u5b9e\u9645\u6027\u53ca\u65f6\u95f4\u72b6\u6001\uff1a\u5df2\u7ecf\u53d1\u751f\u4e3aactual\uff0c\u660e\u786e\u6301\u7eed\u6216\u53cd\u590d\u505a\u6cd5\u4e3astanding\uff0c\u4ec5\u8ba1\u5212\u4e3aplanned\uff0c\u5047\u8bbe\u4e3ahypothetical\uff0c\u8f6c\u8ff0\u4e3areported\uff0c\u8bc1\u636e\u4e0d\u8db3unknown\u3002\u5f15\u7528\u4f53\u73b0\u8be5\u72b6\u6001\u7684\u539f\u6587\u7f16\u53f7\uff0c\u4e0d\u5224\u65ad\u4e3b\u4f53\u3001\u4ef7\u503c\u6216\u884c\u52a8\u4e0e\u76ee\u7684\u7684\u5173\u7cfb\u3002\u53ea\u8fd4\u56deJSON\u3002","RELATION":"\u53ea\u6838\u5bf9\u539f\u6587\u4e2d\u4e3b\u8981\u884c\u52a8\u4e0e\u53e6\u4e00\u5206\u53e5\u4e4b\u95f4\u7684\u5b9e\u9645\u5173\u7cfb\u53ca\u5176\u9650\u5b9a\u542b\u4e49\u662f\u5426\u4fdd\u7559\u3002\u660e\u786e\u76ee\u7684\u4e3apurpose\uff0c\u9650\u5236\u4e3arestriction\uff0c\u9002\u7528\u6761\u4ef6\u4e3acondition\uff0c\u72ec\u7acb\u4e8b\u9879\u4e3ano_relation\uff0c\u8bc1\u636e\u4e0d\u8db3unknown\u3002conditions\u8868\u793a\u8be5\u5173\u7cfb\u4e2d\u7684\u76ee\u7684/\u9650\u5b9a\u662f\u5426\u5b8c\u6574\u4fdd\u7559\uff1apreserved\u3001not_applicable\u3001missing\u3001unclear\u3002action_refs\u53ea\u5217\u5b9e\u9645\u884c\u52a8\u5730\u5740\uff0crelation_refs\u53ea\u5217\u8bc1\u660e\u76ee\u7684/\u6761\u4ef6/\u9650\u5236\u5173\u7cfb\u7684\u539f\u6587\u5730\u5740\uff0c\u4e0d\u80fd\u7528\u6765\u6e90\u5e76\u96c6\u4ee3\u66ff\u5404\u7528\u9014\u3002\u4e0d\u8981\u91cd\u5224\u4e3b\u4f53\u3001\u65f6\u95f4\u3001\u4ef7\u503c\uff0c\u4e0d\u63a8\u65ad\u90bb\u63a5\u5173\u7cfb\u3002\u53ea\u8fd4\u56deJSON\u3002"}
def _request(stage,rows,candidate=None):
    if stage not in SPLIT_PROMPTS:
        V.require(stage in ('A','I','L','QUALIFY'),'unsupported_split_stage')
        r=O._request(stage,rows,candidate)
        if stage!='A':r['messages'][0]['content']+='\n'+FRAME_SCOPE
        return r
    ids=[r['id'] for r in rows];V.require(ids==['c1','c2'],'narrow_sources')
    V.require(type(candidate) is dict,'missing_candidate')
    props={'id':V.enums([candidate['id']])}
    if stage=='S0':
        props.update(support=V.enums(['ENTAILED','CONTRADICTED','INSUFFICIENT','UNKNOWN']),evidence=V.ref_schema(ids))
    elif stage=='ACTOR':
        props.update(actor=V.enums(['owner','other','group','unknown']),evidence=V.ref_schema(ids))
    elif stage=='ACTUALITY':
        props.update(actuality=V.enums(['actual','standing','planned','hypothetical','reported','unknown']),evidence=V.ref_schema(ids))
    else:
        props.update(relation=V.enums(['purpose','restriction','condition','no_relation','unknown']),
                     conditions=V.enums(['preserved','not_applicable','missing','unclear']),
                     action_refs=V.ref_schema(ids),relation_refs=V.ref_schema(ids))
    visible={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':candidate}
    sch={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
    return {'messages':[{'role':'system','content':SPLIT_PROMPTS[stage]+'\n'+FRAME_SCOPE},{'role':'user','content':V.canonical(visible)}],
            'response_format':{'type':'json_schema','json_schema':{'name':'q08_split_support_'+stage,'strict':True,'schema':sch}}}

class SplitSupportProvider(V.NativeProvider):
    def prepare(self,stage,current,binding,payload,candidate_sha,trace_sha):
        rows=_source(current,binding)
        V.require(V._hex(trace_sha),'trace_sha')
        if stage=='A':
            V.require(payload=={} and candidate_sha=='pre-candidate' and trace_sha==V.objhash([]),'A_binding')
            candidate=None
        else:
            V.strict(payload,('source_role','speaker','source_evidence','candidate'))
            V.require(payload['source_role']=='user' and payload['speaker']=='authenticated_current_owner' and V.canonical(payload['source_evidence'])==V.canonical(rows),'native_source_rows_mismatch')
            visible=payload['candidate'];V.strict(visible,('id','claim','refs','atoms'))
            full=_candidate(current,binding,visible['atoms'])
            V.require(V.canonical(visible)==V.canonical({k:full[k] for k in ('id','claim','refs','atoms')}) and V._hex(candidate_sha) and candidate_sha==V.objhash(full),'candidate_sha_mismatch')
            candidate=visible
        template=_request(stage,rows,candidate)
        wire={'model':V.MODEL,'temperature':0,'top_p':1,'max_tokens':3072,'stream':True,'stream_options':{'include_usage':True},
              'chat_template_kwargs':{'enable_thinking':True,'reasoning_effort':'xhigh'},'thinking_token_budget':1536,**template}
        wire_json=V.canonical(wire)
        metadata=V.canonical({'case_id':INPUT_SOURCE_IDS[binding.digest],'allowed_ids':['c1','c2'],'candidate_ids':[] if candidate is None else [candidate['id']]})
        return V.Prepared(stage,wire_json,V.digest(wire_json),V.objhash(template),binding.digest,V.objhash(asdict(binding)),candidate_sha,trace_sha,metadata)

    def build_case(self,*args,**kwargs):
        raise ValueError('bundle_requires_late_qualification')

    def build_bundle_case(self,current,binding,raw):
        """Host after actual settled A. No authority, relation or type."""
        _source(current,binding);d=V.parse(raw);V.strict(d,('atoms',))
        c=_candidate(current,binding,d['atoms'])
        # Fixed narrow review-role requirements, not labels sent to model.
        # Even if S fulfills these refs, independent support must establish
        # original atom fidelity + actual relationship (not mere adjacency).
        required={'context_refs':['c1'],'event_refs':[],'action_refs':['c1'],'relation_refs':['c2']}
        return {'candidate':c,'required_refs':required,'allow_actor_recheck':True}

    def build_typed_proposal(self,current,binding,candidate,raw):
        """Host after actual settled Q, not semantic proof. Independent exact
        qualification support and live host review compiler remain mandatory."""
        rows=_source(current,binding)
        V.strict(candidate,('id','claim','source_sha256','version','refs','atoms'))
        full=_candidate(current,binding,candidate['atoms'])
        V.require(V.canonical(candidate)==V.canonical(full),'candidate_sha_mismatch')
        d=V.parse(raw);V.strict(d,('id','kind','qualifier','refs'))
        V.require(d['id']==full['id'] and d['refs']==full['refs'],'qualification_candidate_binding')
        V.require(d['kind'] in ('standing_statement','standing_policy') and d['qualifier'] in ('purpose','restriction'),'unsupported_typed_shape')
        q=d['qualifier']
        return {'kind':d['kind'],'addresses':[{'at':1,'quote':rows[0]['text'],'role':'primary'},{'at':2,'quote':rows[1]['text'],'role':q}],
                'links':[{'from':2,'to':1,'kind':q+'_of'}]}
def make_factory(executor):
    def factory():return SplitSupportProvider(executor)
    return factory
