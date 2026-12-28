"""r179 isolated combined utility and reference-free auto provider, no write or authority.
Research module; relocate unchanged under isolated saya_app.services only.
No model A, source selection, relation inference, authorization or writes.
"""
from dataclasses import asdict
from . import owner_memory_source_address_model_provider as A
from . import owner_memory_scalar_reference_free_review_v3 as RR
from . import owner_memory_importance_compact as C
from . import owner_memory_actuality_anchor_v2 as AR
from . import owner_memory_conditional_roles_v1 as CR
V=A.V
B=V.B
G=V.G
INPUT_SOURCE_IDS={}  # private source allowlist removed
SURFACE_SCOPE='本候选由宿主覆盖当前完整原文的全部合法片段，未进行模型候选选择；candidate.claim是原文框架，不是已成立的合并记忆；atoms仅为逐字片段。不得因共同来源、完整覆盖或相邻位置断言语义关系，关系不成立或不明时保守拒绝。'
def _source(current,binding):
    V.require(type(current) is G.VerifiedSource and type(binding) is B.BackgroundBinding,'native_binding_type')
    V.require(binding.channel=='web' and binding.subject and binding.session and binding.message==current.message and binding.digest==V.digest(current.text) and current.observed_at==binding.received and current.prior_user is False,'native_source_mismatch')
    V.require(binding.digest in INPUT_SOURCE_IDS,'not_frozen_scope_synthetic_source')
    rows=V.R.source_evidence(current)
    V.require(type(rows) is list and 1<=len(rows)<=12,'native_source_count')
    last=0
    for i,r in enumerate(rows,1):
        V.strict(r,('id','role','start','end','text'))
        V.require(r['id']=='c'+str(i) and r['role']=='user' and type(r['start']) is int and type(r['end']) is int and last<=r['start']<r['end']<=len(current.text) and current.text[r['start']:r['end']]==r['text'],'native_scope_span_mismatch')
        last=r['end']
    return rows

def _surface(current,binding):
    rows=_source(current,binding)
    ids=[r['id'] for r in rows]
    candidate=None
    supported=len(rows)==2 and len(current.text)<=480
    if supported:
        base={'claim':current.text,'source_sha256':binding.digest,'version':'native-source-scope-v1',
              'refs':ids,'atoms':[{'claim':r['text'],'refs':[r['id']]} for r in rows]}
        candidate={'id':'u-'+V.objhash(base)[:16],**base}
    proof={'schema':'native-source-scope-v1','origin':'host_exact_current_source',
           'source_sha256':binding.digest,'stable_binding_sha256':V.objhash(asdict(binding)),
           'source_evidence_sha256':V.objhash(rows),
           'spans':[{'id':r['id'],'start':r['start'],'end':r['end'],'quote_sha256':V.digest(r['text'])} for r in rows],
           'coverage_refs':ids,'shape':'two_address_review' if supported else 'unsupported_surface_pending',
           'candidate_sha256':V.objhash(candidate) if supported else None,'write_authorized':False}
    return rows,candidate,proof

def scope_trace_seed(proof):
    return {'schema':'native-source-scope-proof-v1','scope_proof_sha256':V.objhash(proof)}

def _request(stage,rows,candidate):
    V.require(stage in ('I','S0','ACTOR','ACTUALITY','RELATION','L','QUALIFY'),'unsupported_scope_stage')
    if stage=='ACTUALITY':
        # Preserve complete source payload, separate direct anchor from optional context.
        r=A._request(stage,rows,candidate)
        r['messages'][0]['content']='只判断主要行动的实际性与时间状态。standing 只用于原文明确已采用的持续或反复做法；actual 为单次已发生；planned、reported、hypothetical、unknown 据实选择。actuality_anchor 是单一原文地址，它自身必须直接证明所选状态，不能依靠其他句子的推断。目的、理由、预期结果本身不能证明 standing，不能把条件、计划、假设、他人转述升格为已采用。context_refs 可为空或仅列不同于 anchor 的补充背景地址，文义使用不代表实际性证据。无直接 anchor 时用空字符串和 unknown。不重判主体、价值或关系。只输出JSON。'
        r['response_format']['json_schema']={'name':'q08_actuality_anchor_v2','strict':True,'schema':AR.schema(candidate['id'])}
    else:
        r=A._request(stage,rows,candidate)
    if stage=='QUALIFY':
        schema=r['response_format']['json_schema']['schema'];schema['properties']['conditional_roles']=CR.schema();schema['required'].append('conditional_roles');r['messages'][0]['content']+='\n'+CR.PROMPT
    # Existing A-derived scope text is neutral except historical A reference.
    # Remove exactly that one inherited phrase, preserving each stage duty.
    s=r['messages'][0]['content']
    s=s.replace('atoms.claim由宿主按A所选原文地址逐字截取，不是模型重写；引用不证明语义。','')
    r['messages'][0]['content']=s+'\n'+SURFACE_SCOPE
    return r

def _review_importance(prior,current,rows,candidate,proof,bsha):
    # First raw remains actual ledger; parsed compact I only for consistency.
    # REVIEW routing accepts any useful/uncertain; no automatic authority.
    V.require(type(prior) is dict and type(prior.get('I')) is dict and 'I_LOW_RECHECK' not in prior,'compact_actual_prior_required')
    iv=C.validate_importance_output(V.canonical(prior['I']),current.text,rows,candidate,proof,bsha)
    V.require(not iv['all_explicit_low'],'compact_importance_all_low')

def importance_auto_candidate(parsed):
    # Tentative shape eligibility only, not proof that c2 depends on c1.
    V.strict(parsed,('id','c1','c2'))
    return parsed['c1']['v']=='USEFUL' and parsed['c2']['v'] in ('USEFUL','UNCERTAIN')

class SourceScopeScalarAutoProvider(V.NativeProvider):
    def build_case(self,*args,**kwargs):
        raise ValueError('source_scope_requires_native_coverage')

    def build_scope_case(self,current,binding):
        """Trusted host calls only under current authenticated source guard.
        Candidate None: all available native span addresses recorded, but the
        bounded two-address review route cannot consume that whole surface.
        This is coverage, not a claim of semantic completeness or authority.
        """
        _,candidate,proof=_surface(current,binding)
        required={'context_refs':['c1'],'event_refs':[],'action_refs':['c1'],'relation_refs':['c2']} if candidate is not None else None
        return {'candidate':candidate,'required_refs':required,'allow_actor_recheck':candidate is not None,'scope_proof':proof}

    def prepare(self,stage,current,binding,payload,candidate_sha,trace_sha,*,prior=None,typed_packet=None):
        rows,full,proof=_surface(current,binding)
        V.require(full is not None,'unsupported_surface_pending')
        V.require(V._hex(trace_sha) and stage in ('I','I_LOW_RECHECK','S0','ACTOR','ACTUALITY','RELATION','SUPPORT','L','QUALIFY','QUALIFY_SUPPORT'),'unsupported_scope_stage')
        if stage=='I':
            V.require(trace_sha==V.objhash([scope_trace_seed(proof)]),'native_scope_trace_seed_mismatch')
        V.strict(payload,('source_role','speaker','source_evidence','candidate'))
        V.require(payload['source_role']=='user' and payload['speaker']=='authenticated_current_owner' and V.canonical(payload['source_evidence'])==V.canonical(rows),'native_source_rows_mismatch')
        visible=payload['candidate'];V.strict(visible,('id','claim','refs','atoms'))
        V.require(V.canonical(visible)==V.canonical({k:full[k] for k in ('id','claim','refs','atoms')}) and V._hex(candidate_sha) and candidate_sha==V.objhash(full),'candidate_sha_mismatch')
        bsha=V.objhash(asdict(binding))
        if stage=='I':
            V.require(prior is None and typed_packet is None,'unexpected_first_context')
            template=C.build_importance_request(stage,current.text,rows,full,proof,bsha)
        elif stage=='I_LOW_RECHECK':
            V.strict(prior,('I',));V.require(typed_packet is None,'unexpected_typed')
            iv=C.validate_importance_output(V.canonical(prior['I']),current.text,rows,full,proof,bsha)
            V.require(iv['all_explicit_low'],'challenge_not_all_low')
            # First parsed result is deliberately not passed to builder.
            template=C.build_importance_request(stage,current.text,rows,full,proof,bsha)
        elif stage=='RELATION':
            V.require(prior is None and typed_packet is None,'unexpected_relation_context')
            template=RR.build_relation_request(current.text,rows,full)
        elif stage=='L':
            V.require(typed_packet is None,'unexpected_typed')
            _review_importance(prior,current,rows,full,proof,bsha)
            template=RR.build_utility_request(current.text,rows,full,prior,proof,bsha)
        elif stage in RR.STAGES:
            _review_importance(prior,current,rows,full,proof,bsha)
            template=RR.build_review_request(stage,current.text,rows,full,prior,proof,bsha,typed_packet)
        else:
            V.require(prior is None and typed_packet is None,'unexpected_audit_context')
            template=_request(stage,rows,visible)
        wire={'model':V.MODEL,'temperature':0,'top_p':1,'max_tokens':3072,'stream':True,'stream_options':{'include_usage':True},
              'chat_template_kwargs':{'enable_thinking':True,'reasoning_effort':'xhigh'},'thinking_token_budget':1536,**template}
        wire_json=V.canonical(wire)
        metadata=V.canonical({'case_id':INPUT_SOURCE_IDS[binding.digest],'allowed_ids':[r['id'] for r in rows],'candidate_ids':[full['id']]})
        return V.Prepared(stage,wire_json,V.digest(wire_json),V.objhash(template),binding.digest,V.objhash(asdict(binding)),candidate_sha,trace_sha,metadata)

    def validate_importance(self,raw,current,binding,candidate):
        rows,full,proof=_surface(current,binding)
        V.require(full is not None and V.canonical(candidate)==V.canonical(full),'candidate_sha_mismatch')
        return C.validate_importance_output(raw,current.text,rows,full,proof,V.objhash(asdict(binding)))

    def resolve_importance(self,first_raw,current,binding,candidate,*,hard_gate_ok,challenge_enabled=False,challenge_attempted=False,challenge_raw=None):
        rows,full,proof=_surface(current,binding)
        V.require(full is not None and V.canonical(candidate)==V.canonical(full),'candidate_sha_mismatch')
        result=C.resolve_gate(first_raw,current.text,rows,full,proof,V.objhash(asdict(binding)),hard_gate_ok=hard_gate_ok,challenge_enabled=challenge_enabled,challenge_attempted=challenge_attempted,challenge_raw=challenge_raw)
        # Tentative route only. No dependency inferred by I. A challenged
        # first result may review but never becomes an auto candidate.
        candidate_for_review=(result['status']=='CONTINUE_REVIEW' and not challenge_attempted and challenge_raw is None and result.get('first') is not None and importance_auto_candidate(result['first']['parsed']))
        return {**result,'auto_importance_candidate':candidate_for_review,'write_authorized':False}

    def validate_relation(self,raw,current,binding,candidate):
        rows,full,proof=_surface(current,binding)
        V.require(full is not None and V.canonical(candidate)==V.canonical(full),'candidate_sha_mismatch')
        return RR.validate_relation_output(raw,current.text,rows,full)

    def validate_utility(self,raw,current,binding,candidate,prior):
        rows,full,proof=_surface(current,binding)
        V.require(full is not None and V.canonical(candidate)==V.canonical(full),'candidate_sha_mismatch')
        bsha=V.objhash(asdict(binding));_review_importance(prior,current,rows,full,proof,bsha)
        return RR.validate_utility_output(raw,current.text,rows,full,prior,proof,bsha)

    def validate_audit(self,stage,raw,current,binding,candidate,prior,typed_packet=None):
        """Structural reference-free audit, no write authority."""
        rows,full,proof=_surface(current,binding)
        V.require(full is not None and V.canonical(candidate)==V.canonical(full),'candidate_sha_mismatch')
        bsha=V.objhash(asdict(binding));_review_importance(prior,current,rows,full,proof,bsha)
        return RR.validate_review_output(stage,raw,current.text,rows,full,prior,proof,bsha,typed_packet)

    def build_typed_proposal(self,current,binding,candidate,raw):
        """Late structural map only. Host must separately prove relation,
        actual candidate semantics, settlement and live permission."""
        rows,full,_=_surface(current,binding)
        V.require(full is not None and V.canonical(candidate)==V.canonical(full),'candidate_sha_mismatch')
        d=V.parse(raw);V.strict(d,('id','kind','qualifier','refs','conditional_roles'))
        V.require(d['id']==full['id'] and d['refs']==full['refs'],'qualification_candidate_binding')
        V.require(d['kind'] in ('standing_statement','standing_policy') and d['qualifier'] in ('purpose','restriction'),'unsupported_typed_shape')
        return CR.typed(current.text,rows,d)


def make_factory(executor):
    def factory():return SourceScopeScalarAutoProvider(executor)
    return factory
