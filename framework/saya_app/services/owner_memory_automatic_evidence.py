'''Isolated ordinary-memory auto-commit proof, API-independent. Not a scheduler,
public capability, semantic verifier, or authorization source. Never use test
reference/gold verdicts to construct an actual automatic write.'''
from dataclasses import dataclass,asdict
import hashlib,json,math,re
from . import owner_memory_typed_review as T,owner_memory_linear_review as L
from . import owner_memory_background_review as B,owner_memory_groups as G
from . import owner_memory as O
from . import owner_memory_reference_free_review as RR
from . import owner_memory_compact_reference_free_review as CRR,owner_memory_importance_compact as C
from . import owner_memory_source_scope_compact_auto_provider as CP
from . import owner_memory_source_scope_integrated_auto_provider as IP, owner_memory_integrated_reference_free_review as IRR
from . import owner_memory_source_scope_combined_auto_provider as NP, owner_memory_single_rationale_reference_free_review as NRR
from . import owner_memory_source_scope_batch_nine_provider as BN, owner_memory_source_scope_fact_auto_provider as FP, owner_memory_fact_reference_free_review as FRR
from . import owner_memory_source_scope_scalar_auto_provider as SP, owner_memory_scalar_reference_free_review as SRR
HOST_STRICT_MODE="synthetic_real_model_guarded_host_strict_split_v1"
SPLIT_MODE="synthetic_real_model_guarded_split_contract_only"
MANUAL_MODE="synthetic_manual_raw_only"
REAL_MODE="synthetic_real_model_guarded_only"
INTEGRATED_MODE="synthetic_real_model_guarded_integrated_utility_only"
COMBINED_MODE="synthetic_real_model_guarded_combined_utility_only"
BATCH_NINE_MODE="synthetic_real_model_guarded_batch_nine_only"
BATCH_SIX_MODE="synthetic_real_model_guarded_batch_six_only"

STAGES=('I','S0','ACTOR','ACTUALITY','RELATION','SUPPORT','L','QUALIFY','QUALIFY_SUPPORT')
FACT_STAGES=('I','FACT','SUPPORT','L','QUALIFY','QUALIFY_SUPPORT')
def stage_sequence(mode):return FACT_STAGES if mode==BATCH_SIX_MODE else STAGES
MODEL_STAGES=tuple(x for x in STAGES if x not in ('SUPPORT','QUALIFY_SUPPORT'))
BOTH=('c1','c2')
def need(v,why):
    if v is not True:raise ValueError(why)
def sha(x):return hashlib.sha256(x.encode()).hexdigest()
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def dig(x):return sha(canon(x))
def hx(x):return type(x) is str and re.fullmatch('[a-f0-9]{64}',x) is not None
def finite(x):return type(x) in (int,float) and math.isfinite(x)
def shape(x,keys):need(type(x) is dict and set(x)==set(keys),'auto_shape')
def parse(raw):
    need(type(raw) is str and len(raw)<=200000,'auto_raw_type')
    def pairs(rows):
        d={}
        for k,v in rows:
            need(k not in d,'auto_duplicate_json_key');d[k]=v
        return d
    def invalid(x):raise ValueError('auto_nonfinite_json')
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)

@dataclass(frozen=True)
class IngressAuthority:
    # Minted only by the explicitly enabled synthetic host policy at incoming
    # source; not the later review opt-in, Web token or model decision.
    policy_nonce:str;policy_version:str;writer:str;channel:str;subject:str
    session:str;message:str;source_sha256:str;window:str;epoch:str
    memory_use_epoch:str;permission_version:str;floor:float;history_floor:float
    admitted_at:float;absolute_deadline:float

@dataclass(frozen=True)
class AutomaticEvidence:
    authority_json:str;binding_json:str;scope_json:str;candidate_json:str
    review_json:str;trace_json:str;settlements_json:str;reviewers_json:str
    body:str
    execution_mode:str="UNSET"

def native_scope(current,binding):
    rows=L.source_evidence(current);ids=[r['id'] for r in rows]
    need(all(type(r['start']) is int and type(r['end']) is int and 0<=r['start']<r['end']<=len(current.text) and current.text[r['start']:r['end']]==r['text'] for r in rows),'native_scope_quote')
    need(len(ids)==len(set(ids)) and all(rows[i]['end']<=rows[i+1]['start'] for i in range(len(rows)-1)),'native_scope_overlap')
    base={'claim':current.text,'source_sha256':binding.digest,'version':'native-source-scope-v1','refs':ids,'atoms':[{'claim':r['text'],'refs':[r['id']]} for r in rows]}
    candidate=dict(base,id='u-'+dig(base)[:16]) if ids==list(BOTH) and len(current.text)<=480 else None
    # No claim about relationship or actor is established by this coverage.
    scope={'schema':'native-source-scope-v1','origin':'host_exact_current_source','source_sha256':binding.digest,'stable_binding_sha256':dig(asdict(binding)),'source_evidence_sha256':dig(rows),'spans':[{'id':r['id'],'start':r['start'],'end':r['end'],'quote_sha256':sha(r['text'])} for r in rows],'coverage_refs':ids,'shape':'two_address_review' if candidate else 'unsupported_surface_pending','candidate_sha256':dig(candidate) if candidate else None,'write_authorized':False}
    return candidate,scope

def third_person_body(current,env):
    # Narrow exact preservation only. No general pronoun rewriting. Reject
    # uncertain subject, quote, conditions, nested pronouns, other/collective,
    # multiple sentences or negatives; leave to review instead of inventing.
    es=env['evidence'];first,second=(e['quote'] for e in es)
    need(re.match(r'^我(?:每次|每周|每月|每天|每年|平时|通常|一直|固定)',first) is not None,'auto_render_owner_unclear')
    need(re.match(r'^(?:方便|便于|以便|以免|为了)',second) is not None,'auto_render_purpose_unclear')
    need(not re.search(r'[我你他她它]|我们|别人|同事|搭档|同学|朋友|亲属|家人|老师|如果|假如|假设|除非|计划|打算|也许|可能|没有|不再|不能|不会|不做|不想|不是|从不|从未|拒绝|["“”‘’「」『』]',first[1:]+second),'auto_render_unverified_qualification')
    a,b=env['source_span'];raw=current.text[a:b]
    need(raw.startswith('我') and not any(ch.isalnum() for ch in current.text[:a]+current.text[b:]) and not re.search(r'[。！？!?；;\n]',raw),'auto_render_incomplete')
    rendered='用户'+raw[1:]
    need(0<len(rendered)<=480 and O.value_source_allowed(rendered),'auto_render_unsafe')
    return rendered

def validate(proof,current,channel,subject,session,now):
    if type(proof) is AutomaticEvidence and proof.execution_mode==HOST_STRICT_MODE:
        from . import owner_memory_native_evidence_v1 as native
        return native.validate(proof,current,channel,subject,session,now)
    need(type(proof) is AutomaticEvidence and proof.execution_mode in (MANUAL_MODE,REAL_MODE,INTEGRATED_MODE,COMBINED_MODE,BATCH_NINE_MODE,BATCH_SIX_MODE,SPLIT_MODE) and type(current) is G.VerifiedSource and not current.prior_user,'auto_proof_type')
    split=proof.execution_mode==SPLIT_MODE
    batch_nine=proof.execution_mode==BATCH_NINE_MODE
    six=proof.execution_mode==BATCH_SIX_MODE
    combined=proof.execution_mode in (COMBINED_MODE,BATCH_NINE_MODE,BATCH_SIX_MODE,SPLIT_MODE)
    integrated=proof.execution_mode in (INTEGRATED_MODE,COMBINED_MODE,BATCH_NINE_MODE,BATCH_SIX_MODE,SPLIT_MODE)
    real=proof.execution_mode in (REAL_MODE,INTEGRATED_MODE,COMBINED_MODE,BATCH_NINE_MODE,BATCH_SIX_MODE,SPLIT_MODE)
    stages=stage_sequence(proof.execution_mode)
    parsed=[]
    for raw in (proof.authority_json,proof.binding_json,proof.scope_json,proof.candidate_json,proof.review_json,proof.trace_json,proof.settlements_json,proof.reviewers_json):
        obj=parse(raw);need(canon(obj)==raw,'auto_noncanonical');parsed.append(obj)
    au,bi,scope,candidate,env,trace,settled,reviewers=parsed
    a=IngressAuthority(**au);binding=B.BackgroundBinding(**bi)
    need(channel=='web' and binding.channel==channel==a.channel and binding.subject==subject==a.subject and binding.session==session==a.session and binding.message==current.message==a.message and binding.digest==sha(current.text)==a.source_sha256 and binding.received==current.observed_at,'auto_source_identity')
    need(a.writer=='ordinary_background_auto_v1' and type(a.policy_nonce) is str and re.fullmatch('[a-f0-9]{32}',a.policy_nonce) is not None and hx(a.policy_version),'auto_policy_identity')
    need((a.window,a.epoch,a.memory_use_epoch,a.permission_version,a.floor,a.history_floor)==(binding.admitted_window,binding.epoch,binding.memory_use_epoch,binding.permission_version,binding.floor,binding.history_floor) and hx(a.window) and hx(binding.source_version) and hx(binding.delivery_sha),'auto_authority_binding')
    need(all(finite(z) for z in (now,a.admitted_at,a.absolute_deadline,a.floor,a.history_floor,binding.received,binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until)) and max(a.floor,a.history_floor)<min(a.admitted_at,binding.received) and math.floor(a.admitted_at)<=binding.received<=now<min(a.absolute_deadline,binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until) and a.absolute_deadline<=a.admitted_at+900 and binding.received-a.admitted_at<120 and binding.review_deadline<=binding.received+900,'auto_ingress_deadline')
    expected,sc=native_scope(current,binding)
    need(expected is not None and expected==candidate and sc==scope,'auto_native_scope')
    csha,bsha=dig(candidate),dig(bi)
    sh=dig({'grant':proof.binding_json,'source_sha256':binding.digest})
    seed={'schema':'native-source-scope-proof-v1','scope_proof_sha256':dig(scope)}
    # Each exact model output is chained to the native scope seed; reference-free
    # review uses strict actual verdict and a separate artifact, never a
    # manufactured model stage A.
    need(type(trace) is list and len(trace)==1+len(stages) and trace[0]==seed and type(settled) is list and len(settled)==len(stages),'auto_stage_count')
    need(type(reviewers) is dict and set(reviewers)=={'SUPPORT','QUALIFY_SUPPORT'},'auto_reviewers_missing')
    last=binding.received;nonces=set();ti=1;data={};model_trace=[seed];rows=L.source_evidence(current)
    async def no_execute(*args,**kwargs):raise RuntimeError('evidence_validation_never_executes')
    provider=SP.SourceScopeScalarAutoProvider(no_execute) if split else FP.SourceScopeFactAutoProvider(no_execute) if six else BN.SourceScopeCombinedAutoProvider(no_execute) if batch_nine else NP.SourceScopeCombinedAutoProvider(no_execute) if combined else IP.SourceScopeIntegratedAutoProvider(no_execute) if integrated else CP.SourceScopeCompactAutoProvider(no_execute) if real else None
    for stage,record in zip(stages,settled):
        shape(record,('lease','plan_sha','artifact_sha','raw_sha','settled_at','raw','wire_json')+(('artifact_manifest',) if real else ()))
        if real:
            need(type(record['artifact_manifest']) is dict and dig(record['artifact_manifest'])==record['artifact_sha'],'auto_real_artifact_manifest')
        lease=record['lease'];shape(lease,('nonce','stage','binding_sha','candidate_sha','trace_sha','wire_sha','template_sha','issued','expires'))
        need(lease['stage']==stage and lease['binding_sha']==bsha and lease['candidate_sha']==csha and type(lease['nonce']) is str and re.fullmatch('[a-f0-9]{32}',lease['nonce']) is not None and lease['nonce'] not in nonces and all(hx(lease[k]) for k in ('trace_sha','wire_sha','template_sha')) and all(hx(record[k]) for k in ('plan_sha','artifact_sha','raw_sha')),'auto_stage_identity')
        nonces.add(lease['nonce'])
        need(all(finite(z) for z in (lease['issued'],lease['expires'],record['settled_at'])) and last<=lease['issued']<=record['settled_at']<lease['expires']<=min(lease['issued']+(60 if integrated else 120),a.absolute_deadline,binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until) and record['settled_at']<=now,'auto_stage_deadline')
        last=record['settled_at'];need(type(record['wire_json']) is str and sha(record['wire_json'])==lease['wire_sha'],'auto_stage_wire')
        need(type(record['raw']) is str and sha(record['raw'])==record['raw_sha'] and lease['trace_sha']==dig(model_trace),'auto_model_raw')
        row=trace[ti];shape(row,('stage','schema','source_binding_sha256','candidate_sha256','previous_sha256','output_sha256'))
        need(row=={'stage':stage,'schema':('native-source-scope-split-contract-auto-v1' if split else 'native-source-scope-batch-six-auto-v1' if six else 'native-source-scope-batch-nine-auto-v1' if batch_nine else 'native-source-scope-combined-auto-review-v4' if combined else 'native-source-scope-integrated-auto-review-v3' if integrated else 'native-source-scope-compact-auto-review-v2' if real else 'native-source-scope-auto-review-v1'),'source_binding_sha256':sh,'candidate_sha256':csha,'previous_sha256':dig(model_trace),'output_sha256':record['raw_sha']},'auto_trace_chain')
        wire=parse(record['wire_json']);need(canon(wire)==record['wire_json'] and type(wire.get('messages')) is list and len(wire['messages'])==2 and dig({'messages':wire['messages'],'response_format':wire['response_format']})==lease['template_sha'],'auto_model_template')
        visible=parse(wire['messages'][1]['content'])
        if real:
            native_visible={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':{k:candidate[k] for k in ('id','claim','refs','atoms')}}
            args=dict(prior={k:v['value'] for k,v in data.items()},typed_packet=env['packet'] if stage=='QUALIFY_SUPPORT' else None) if stage in reviewers or (integrated and stage=='L') else {}
            exact=provider.prepare(stage,current,binding,native_visible,csha,dig(model_trace),**args)
            need(exact.wire_json==record['wire_json'] and exact.wire_sha256==lease['wire_sha'] and exact.template_sha256==lease['template_sha'],'auto_real_wire_exact')
        if stage in reviewers:
            # These stages are genuine second model calls, not a held-out
            # fixture callback or a boolean manufactured by the host.
            prior={k:v['value'] for k,v in data.items()}
            typed=env['packet'] if stage=='QUALIFY_SUPPORT' else None
            expected=(SRR.build_review_request(stage,current.text,rows,candidate,prior,scope,bsha,typed) if split else FRR.build_review_request(stage,current.text,rows,candidate,prior,scope,bsha,typed) if six else NRR.build_review_request(stage,current.text,rows,candidate,prior,scope,bsha,typed) if combined else IRR.build_review_request(stage,current.text,rows,candidate,prior,scope,bsha,typed) if integrated else CRR.build_review_request(stage,current.text,rows,candidate,prior,scope,bsha,typed) if real else RR.build_review_request(stage,current.text,rows,candidate,prior,typed))
            need({'messages':wire['messages'],'response_format':wire['response_format']}==expected,'auto_reference_free_wire')
            reviewed=(SRR.validate_review_output(stage,record['raw'],current.text,rows,candidate,prior,scope,bsha,typed) if split else FRR.validate_review_output(stage,record['raw'],current.text,rows,candidate,prior,scope,bsha,typed) if six else NRR.validate_review_output(stage,record['raw'],current.text,rows,candidate,prior,scope,bsha,typed) if combined else IRR.validate_review_output(stage,record['raw'],current.text,rows,candidate,prior,scope,bsha,typed) if integrated else CRR.validate_review_output(stage,record['raw'],current.text,rows,candidate,prior,scope,bsha,typed) if real else RR.validate_review_output(stage,record['raw'],current.text,rows,candidate,prior,typed))
            need(reviewed['accepted_review_evidence'] is True and reviewed['mode']=='same_model_reference_free_recheck' and reviewed['write_authorized'] is False and reviewed['semantic_truth_proven'] is False,'auto_independent_false')
            value=reviewed['parsed']
            rv=reviewers[stage]
            shape(rv,('stage','verifier_sha256','mode','input_sha256','output_sha256','verdict','audit_sha256','audit_json'))
            need(rv['stage']==stage and rv['mode']=='same_model_reference_free_recheck' and rv['input_sha256']==lease['wire_sha'] and rv['output_sha256']==record['raw_sha'] and rv['verdict']=='SUPPORTED' and hx(rv['verifier_sha256']) and hx(rv['audit_sha256']),'auto_review_provenance')
            audit=parse(rv['audit_json'])
            expected_audit={'schema':('same-model-reference-free-split-contract-review-v1' if split else 'same-model-reference-free-batch-six-review-v1' if six else 'same-model-reference-free-batch-nine-review-v1' if batch_nine else 'same-model-reference-free-combined-review-v3' if combined else 'same-model-reference-free-integrated-review-v2' if integrated else 'same-model-reference-free-semantic-review-v1'),'stage':stage,'source_sha256':binding.digest,'candidate_sha256':csha,'input_sha256':lease['wire_sha'],'output_sha256':record['raw_sha'],'review':reviewed}
            need(canon(audit)==rv['audit_json'] and sha(rv['audit_json'])==rv['audit_sha256'] and audit==expected_audit,'auto_independent_audit_binding')
        elif real and stage=='I':
            result=C.validate_importance_output(record['raw'],current.text,rows,candidate,scope,bsha)
            value=result['parsed']
            if integrated:
                # Broader screening never constitutes write permission. Proof
                # construction is only for this narrow *candidate* combination,
                # and all later semantic/utility/authority guards still apply.
                need(value['c1']['v']=='USEFUL' and value['c2']['v'] in ('USEFUL','UNCERTAIN'),'auto_integrated_importance_candidate_required')
                routing=provider.resolve_importance(record['raw'],current,binding,candidate,hard_gate_ok=True,challenge_enabled=False)
                need(routing.get('status')=='CONTINUE_REVIEW' and routing.get('auto_importance_candidate') is True and routing.get('write_authorized') is False,'auto_integrated_importance_candidate_binding')
            else:need(all(z['importance']=='USEFUL' for z in result['normalized_assessments']),'auto_compact_importance_not_all_useful')
        elif six and stage=='FACT':
            fact=provider.validate_fact(record['raw'],current,binding,candidate)
            need(fact.get('positive') is True and fact.get('write_authorized') is False and fact.get('semantic_truth_proven') is False,'auto_fact_not_positive')
            value=fact['parsed']
            need(value==parse(record['raw']),'auto_fact_raw_changed')
        elif split and stage=='RELATION':
            relation=provider.validate_relation(record['raw'],current,binding,candidate)
            need(relation['positive'] is True and relation['joint_refs']==list(BOTH) and relation['write_authorized'] is False and relation['semantic_truth_proven'] is False,'auto_split_relation_nonpositive')
            value=relation['parsed'];need(value==parse(record['raw']),'auto_split_relation_raw_changed')
        elif integrated and stage=='L':
            # Independent raw utility validation receives exact earlier actual
            # semantic ledger, not an importance vote or generated authority.
            utility=provider.validate_utility(record['raw'],current,binding,candidate,{k:v['value'] for k,v in data.items()})
            need(utility.get('positive') is True and utility.get('write_authorized') is False and utility.get('semantic_truth_proven') is False,'auto_integrated_utility_not_positive')
            value=utility['parsed']
            need(value==parse(record['raw']),'auto_integrated_utility_raw_changed')
        else:
            need(visible=={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':{k:candidate[k] for k in ('id','claim','refs','atoms')}},'auto_model_visible_source')
            value=parse(record['raw'])
            fields={'I':('id','importance','evidence'),'S0':('id','support','evidence'),'ACTOR':('id','actor','evidence'),'ACTUALITY':('id','actuality','evidence'),'RELATION':('id','relation','conditions','action_refs','relation_refs'),'L':('id','lane','evidence'),'QUALIFY':('id','kind','qualifier','refs')}
            shape(value,fields[stage]);need(value['id']==candidate['id'],'auto_stage_candidate')
        data[stage]={'value':value,'raw_sha':record['raw_sha']};model_trace.append(row);ti+=1
    v=lambda stage:data[stage]['value']
    if six:
        # All six records are actual; never synthesize S0/ACTOR/ACTUALITY/RELATION.
        fact=v('FACT')
        semantic=(fact.get('support')=='ENTAILED' and fact.get('polarity')=='affirmed' and fact.get('evidence')==list(BOTH) and fact.get('actor')=='owner' and fact.get('actor_refs')==['c1'] and fact.get('actuality')=='standing' and fact.get('actuality_refs')==['c1'] and fact.get('relation')=='purpose' and fact.get('conditions') in ('preserved','not_applicable') and fact.get('action_refs')==['c1'] and fact.get('relation_refs')==['c2'])
    elif split:
        semantic=(v('S0').get('support')=='ENTAILED' and v('S0').get('evidence')==list(BOTH) and v('ACTOR').get('actor')=='owner' and v('ACTOR').get('evidence')==['c1'] and v('ACTUALITY').get('actuality')=='standing' and v('ACTUALITY').get('evidence')==['c1'] and v('RELATION').get('relation')=='purpose' and v('RELATION').get('conditions') in ('preserved','not_applicable') and v('RELATION').get('action_ref')=='c1' and v('RELATION').get('qualifier_ref')=='c2' and v('SUPPORT').get('polarity')=='affirmed' and v('SUPPORT').get('direction')=='qualifier_to_action' and v('SUPPORT').get('action_ref')=='c1' and v('SUPPORT').get('qualifier_ref')=='c2')
    else:
        semantic=(v('S0').get('support')=='ENTAILED' and v('S0').get('evidence')==list(BOTH) and v('ACTOR').get('actor')=='owner' and v('ACTOR').get('evidence')==['c1'] and v('ACTUALITY').get('actuality')=='standing' and v('ACTUALITY').get('evidence')==['c1'] and v('RELATION').get('relation')=='purpose' and v('RELATION').get('conditions') in ('preserved','not_applicable') and v('RELATION').get('action_refs')==['c1'] and v('RELATION').get('relation_refs')==['c2'])
    need((real or (v('I').get('importance')=='IMPORTANT' and v('I').get('evidence')==list(BOTH))) and semantic and v('L').get('lane')=='KEEP_DURABLE' and v('L').get('evidence')==list(BOTH) and v('QUALIFY').get('kind')=='standing_statement' and v('QUALIFY').get('qualifier')=='purpose' and v('QUALIFY').get('refs')==list(BOTH),'auto_semantic_stages')
    need(env.get('schema')=='typed-background-source-review-v1' and env.get('source_sha256')==binding.digest and env.get('binding_sha256')==bsha and env.get('relation_state')=='UNVERIFIED' and env.get('write_authorized') is False and env.get('confirmation_supported') is False,'auto_review_binding')
    packet=env['packet'];need(packet=={'kind':'standing_statement','addresses':[{'at':1,'quote':rows[0]['text'],'role':'primary'},{'at':2,'quote':rows[1]['text'],'role':'purpose'}],'links':[{'from':2,'to':1,'kind':'purpose_of'}]},'auto_graph')
    rows=L.source_evidence(current);evidence=env['evidence']
    need(len(evidence)==2 and all(e=={'start':r['start'],'end':r['end'],'quote':r['text'],'role':'assertion'} for e,r in zip(evidence,rows)) and env['source_span']==[rows[0]['start'],rows[1]['end']] and env['exact_source_text']==current.text[slice(*env['source_span'])],'auto_evidence_exact')
    body=third_person_body(current,env);need(body==proof.body,'auto_body_changed')
    source_id=G.source_id(channel,subject,session,current.message)
    meta={'version':1,'non_executable':True,'approval_kind':'ordinary_automatic_background_policy','execution_mode':proof.execution_mode,'source_sha':binding.digest,'source_id':source_id,'scope':G.SCOPE,'source_version':binding.source_version,'delivery_sha':binding.delivery_sha,'decision_sha':dig(asdict(proof)),'authority_sha':sha(proof.authority_json),'binding_sha':bsha,'scope_sha':dig(scope),'candidate_sha':csha,'review_sha':sha(proof.review_json),'trace_sha':sha(proof.trace_json),'settlements_sha':sha(proof.settlements_json),'reviewers_sha':sha(proof.reviewers_json),'body_sha':sha(body),'reference_until':current.reference_until,'write_deadline':a.absolute_deadline,'evidence_spans':[{'start':e['start'],'end':e['end'],'quote_sha':sha(e['quote'])} for e in evidence]}

    if split:meta['semantic_contract']={'schema':'r181-scalar-relationship-v1','action_ref':'c1','qualifier_ref':'c2','joint_refs':list(BOTH),'direction':'qualifier_to_action','polarity':'affirmed','relation':'purpose','conditions':v('RELATION')['conditions']}
    return meta

def meaning_metadata(meaning,current):
    m=parse(meaning.typed_auto_v1)
    if type(m) is dict and m.get('execution_mode')==HOST_STRICT_MODE:
        from . import owner_memory_native_evidence_v1 as native
        return native.meaning_metadata(meaning,current)
    if type(m) is dict:
        need('settlement_head_sha256' not in m and 'job_sha256' not in m,'auto_mixed_native_metadata')
    need(canon(m)==meaning.typed_auto_v1 and m.get('version')==1 and m.get('non_executable') is True and m.get('approval_kind')=='ordinary_automatic_background_policy' and m.get('execution_mode') in (MANUAL_MODE,REAL_MODE,INTEGRATED_MODE,COMBINED_MODE,BATCH_NINE_MODE,BATCH_SIX_MODE,SPLIT_MODE) and m.get('scope')==G.SCOPE and m.get('source_sha')==sha(current.text) and meaning.kind=='knowledge' and meaning.attitude=='assertion' and meaning.unit_v1 is None and meaning.typed_claim_v2 is None and len(meaning.evidence)==2 and m.get('body_sha')==sha(meaning.statement),'auto_meaning_metadata')
    if m['execution_mode']==SPLIT_MODE:
        rel=m.get('semantic_contract');shape(rel,('schema','action_ref','qualifier_ref','joint_refs','direction','polarity','relation','conditions'))
        need(rel=={'schema':'r181-scalar-relationship-v1','action_ref':'c1','qualifier_ref':'c2','joint_refs':list(BOTH),'direction':'qualifier_to_action','polarity':'affirmed','relation':'purpose','conditions':rel['conditions']} and rel['conditions'] in ('preserved','not_applicable'),'auto_split_contract_meta')
    else:need('semantic_contract' not in m,'auto_mixed_semantic_contract_meta')
    need(all(e.source==current and e.role=='assertion' and 0<=e.start<e.end<=len(current.text) for e in meaning.evidence),'auto_meaning_spans')
    need(m['evidence_spans']==[{'start':e.start,'end':e.end,'quote_sha':sha(e.quote)} for e in meaning.evidence],'auto_meaning_evidence')
    return m
