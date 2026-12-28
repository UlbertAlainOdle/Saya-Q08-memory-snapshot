"""Linear isolated owner review. All proposals are untrusted; no write API."""
import json,hashlib
from . import owner_memory_a_routes as A, owner_memory as O
from . import owner_memory_typed_review as T

ROLES=('context_refs','event_refs','action_refs','relation_refs')
def require(v,m):
    if not v:raise ValueError(m)
def canonical(x):return T.canonical(x)
def dig(x):return T.digest(canonical(x))
def strict(d,keys):require(type(d) is dict and set(d)==set(keys),'invalid_fields')
def _pairs(items):
    result={}
    for k,v in items:require(k not in result,'duplicate_json_key');result[k]=v
    return result
def _constant(_):raise ValueError('invalid_json_constant')
def parse(raw):
    require(type(raw) is str and len(raw)<=24000,'invalid_model_response')
    return json.loads(raw,object_pairs_hook=_pairs,parse_constant=_constant)
def _enum(v,allowed):require(type(v) is str and v in allowed,'invalid_enum');return v

def source_evidence(current):
    require(type(current.text) is str and 1<=len(current.text)<=1200 and O.value_source_allowed(current.text),'unsafe_source')
    src=A.Source(current.text,O.value_source_allowed)
    require(1<=len(src.segments)<=12,'source_count')
    rows=[]
    for i,r in src.segments.items():
        q=src.quote(r);require(bool(q) and O.value_source_allowed(q),'unsafe_source_segment')
        rows.append({'id':'c'+str(i),'role':'user','start':r.start,'end':r.end,'text':q})
    return rows
def run_linear_review(*,current,grant,get_live_grant,authorized,clock,candidate,required_refs,propose,confirm_support,typed_proposal,allow_actor_recheck=False):
    """Run bounded I/S/(optional actor)/L → actual typed review compiler.
    propose(stage,payload) is caller-owned, returns raw JSON. Never invoked by
    model unless host explicitly supplies one; synthetic fixtures must label stubs.
    confirm_support is independent host review, not model self-confidence.
    Result never authorizes write. Explicit approval/persistence are host concerns.
    """
    c,g,check=T.snapshot(current=current,grant=grant,get_live_grant=get_live_grant,authorized=authorized,clock=clock)
    check()
    frozen=canonical(candidate); cand=json.loads(frozen)
    required_frozen=canonical(required_refs);required=json.loads(required_frozen)
    typed_bytes=canonical(typed_proposal);typed=json.loads(typed_bytes)
    strict(cand,('id','claim','source_sha256','version','refs'))
    require(type(cand['id']) is str and bool(cand['id']) and len(cand['id'])<=80 and type(cand['version']) is str and bool(cand['version']) and type(cand['claim']) is str and 1<=len(cand['claim'])<=480 and cand['source_sha256']==g.digest,'candidate_binding')
    rows=source_evidence(c);ids=[r['id'] for r in rows]
    def refs(v,empty=False):
        require(type(v) is list and (empty or bool(v)) and all(type(x) is str and x in ids for x in v) and len(v)==len(set(v)),'invalid_refs')
        return set(v)
    candidate_refs=refs(cand['refs'])
    strict(required,ROLES)
    for k,v in required.items():require(refs(v,True)<=candidate_refs,'unverified_required_refs')
    require(set().union(*(set(v) for v in required.values()))==candidate_refs,'incomplete_host_role_contract')
    trace=[];base={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':{'id':cand['id'],'claim':cand['claim'],'refs':cand['refs']}}
    source_hash=dig({'grant':T.canonical(vars(g)),'source_sha256':g.digest});candidate_hash=dig(cand)
    def guard():
        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen and canonical(typed_proposal)==typed_bytes,'input_mutated')
        now=check()
        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen and canonical(typed_proposal)==typed_bytes,'input_mutated')
        return now
    def out(status,reason,**extra):
        guard()
        return {'status':status,'why':reason,'write_authorized':False,'semantic_relation_verified':False,
                'authority':'none','task_binding':None,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                'source_binding_sha256':source_hash,'trace':tuple(trace),**extra}
    def stage(name,fields):
        guard();payload=json.loads(canonical(base))
        raw=propose(name,payload);guard()
        d=parse(raw);strict(d,fields);require(d['id']==cand['id'],'candidate_id_mismatch')
        trace.append({'stage':name,'schema':'linear-review-v1','source_binding_sha256':source_hash,
                      'candidate_sha256':candidate_hash,'previous_sha256':dig(trace),'output_sha256':T.digest(raw)})
        return d
    def role_refs(d,complete):
        out={}
        for k in ROLES:
            value=d[k];require(type(value) is str,'invalid_subset')
            parts=[] if value=='NONE' else value.split('+')
            chosen=refs(parts,True)
            require(parts==[x for x in ids if x in chosen],'noncanonical_subset')
            require(not complete or set(required[k])<=chosen,'missing_evidence_role_'+k)
            out[k]=tuple(parts)
        return out
    def confirmed(ev,actor,which):
        guard()
        # Callback receives immutable canonical evidence/context; string "denied"
        # never passes. A true result is a trusted independent host/reviewer
        # attestation for this request, never authorization to write.
        proof=canonical({'source_binding_sha256':source_hash,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                         'candidate':cand,'evidence_roles':ev,'actor':actor,'stage':which,'trace':trace})
        ok=confirm_support(proof)
        guard()
        return ok is True
    i=stage('I',('id','importance','evidence'))
    importance=_enum(i['importance'],('IMPORTANT','LOW','UNCERTAIN'));refs(i['evidence'],importance=='UNCERTAIN')
    if importance=='LOW':return out('DROP','low_value')
    s=stage('S',('id','support','actor','actuality','conditions',*ROLES))
    support=_enum(s['support'],('ENTAILED','CONTRADICTED','INSUFFICIENT'))
    actor=_enum(s['actor'],('owner','other','group','unknown'))
    actuality=_enum(s['actuality'],('actual','standing','planned','hypothetical','reported','unknown'))
    cond=_enum(s['conditions'],('preserved','not_applicable','missing','unclear'))
    role_refs(s,False)
    if support=='CONTRADICTED':return out('DROP','contradicted')
    if support=='INSUFFICIENT':return out('UNKNOWN','insufficient_source')
    if actor=='other' or actuality in ('hypothetical','reported'):return out('DROP','other_or_hypothetical')
    ev=role_refs(s,True)
    if actuality=='unknown' or cond in ('missing','unclear'):return out('UNKNOWN','condition_or_actuality')
    if actor=='group':return out('UNKNOWN','group_participation_unverified')
    if actor=='unknown':
        if allow_actor_recheck is not True:return out('UNKNOWN','actor_pending')
        a=stage('ACTOR',('id','binding',*ROLES));binding=_enum(a['binding'],('USER_ACTION_IN_EVENT','USER_CONTEXT_ONLY','OTHER_ACTION','UNKNOWN'))
        ev=role_refs(a,True)
        if binding!='USER_ACTION_IN_EVENT' or not confirmed(ev,'owner','ACTOR'):
            return out('UNKNOWN','actor_proposal_pending')
    elif not confirmed(ev,'owner','S'):
        return out('UNKNOWN','host_support_confirmation_absent')
    l=stage('L',('id','lane','evidence'));lane=_enum(l['lane'],('KEEP_DURABLE','RECENT','DROP','UNKNOWN'));lr=refs(l['evidence'],lane=='UNKNOWN')
    if lane=='DROP':return out('DROP','lane')
    if lane=='UNKNOWN':return out('UNKNOWN','lane_unknown')
    require(candidate_refs<=lr,'incomplete_lane_evidence')
    if actuality=='planned' and lane=='KEEP_DURABLE':return out('UNKNOWN','planned_not_durable')
    if lane!='KEEP_DURABLE':return out('REVIEW_REQUIRED','typed_recent_not_supported',lane=lane)
    # Existing v31 typed compiler is intentionally narrow; it processes the
    # entire source. Do not broaden the candidate or infer new claim semantics.
    require(type(typed) is dict and type(typed.get('addresses')) is list,'typed_proposal_required')
    trefs={'c'+str(a['at']) for a in typed['addresses'] if type(a) is dict and type(a.get('at')) is int}
    require(trefs==candidate_refs,'typed_candidate_address_mismatch')
    guard()
    result=T.compile_for_review(current=current,grant=grant,get_live_grant=get_live_grant,authorized=authorized,clock=clock,typed_proposal=typed)
    require(result.get('write_authorized') is False and result.get('semantic_relation_verified') is False,'invalid_typed_authority')
    return out('REVIEW_REQUIRED','typed_review_only',lane=lane,typed_review=result,typed_proposal_sha256=dig(typed))


async def run_linear_review_async(*,current,grant,guard_live,typed_compile,candidate,required_refs,propose,confirm_support,typed_proposal,allow_actor_recheck=False,stage_timeout=25):
    """Async clone of the frozen linear stage semantics. Host owns short-lock source guard and final typed compiler; callbacks must be awaitable and cooperative. No write API."""
    import asyncio,inspect
    from dataclasses import asdict
    source_bytes=canonical(asdict(current));grant_bytes=canonical(asdict(grant))
    c=T.G.VerifiedSource(**json.loads(source_bytes));g=T.Grant(**json.loads(grant_bytes))
    require(T.finite(stage_timeout) and 0<stage_timeout<=30,'stage_timeout_range')
    frozen=canonical(candidate); cand=json.loads(frozen)
    required_frozen=canonical(required_refs);required=json.loads(required_frozen)
    typed_bytes=canonical(typed_proposal);typed=json.loads(typed_bytes)
    strict(cand,('id','claim','source_sha256','version','refs'))
    require(type(cand['id']) is str and bool(cand['id']) and len(cand['id'])<=80 and type(cand['version']) is str and bool(cand['version']) and type(cand['claim']) is str and 1<=len(cand['claim'])<=480 and cand['source_sha256']==g.digest,'candidate_binding')
    rows=source_evidence(c);ids=[r['id'] for r in rows]
    def refs(v,empty=False):
        require(type(v) is list and (empty or bool(v)) and all(type(x) is str and x in ids for x in v) and len(v)==len(set(v)),'invalid_refs')
        return set(v)
    candidate_refs=refs(cand['refs'])
    strict(required,ROLES)
    for k,v in required.items():require(refs(v,True)<=candidate_refs,'unverified_required_refs')
    require(set().union(*(set(v) for v in required.values()))==candidate_refs,'incomplete_host_role_contract')
    trace=[];base={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':{'id':cand['id'],'claim':cand['claim'],'refs':cand['refs']}}
    source_hash=dig({'grant':T.canonical(vars(g)),'source_sha256':g.digest});candidate_hash=dig(cand)
    async def guard():
        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen and canonical(typed_proposal)==typed_bytes,'input_mutated')
        require(canonical(asdict(current))==source_bytes and canonical(asdict(grant))==grant_bytes,'source_mutated')
        actual_current,actual_grant,now=await guard_live()
        require(type(actual_current) is T.G.VerifiedSource and type(actual_grant) is T.Grant and canonical(asdict(actual_current))==source_bytes and canonical(asdict(actual_grant))==grant_bytes,'live_source_binding_changed')
        require(T.finite(now) and g.received<=now<min(g.received+120,c.usable_until,c.reference_until),'source_expired')

        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen and canonical(typed_proposal)==typed_bytes,'input_mutated')
        return now
    async def out(status,reason,**extra):
        await guard()
        return {'status':status,'why':reason,'write_authorized':False,'semantic_relation_verified':False,
                'authority':'none','task_binding':None,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                'source_binding_sha256':source_hash,'trace':tuple(trace),**extra}
    async def invoke(callback,args,now):
        limit=min(stage_timeout,g.received+120-now,c.usable_until-now,c.reference_until-now)
        require(T.finite(limit) and limit>0,'source_expired')
        require(inspect.iscoroutinefunction(callback),'async_provider_required')
        value=callback(*args)
        require(inspect.isawaitable(value),'async_provider_required')
        return await asyncio.wait_for(value,timeout=limit)
    async def stage(name,fields):
        now=await guard();payload=json.loads(canonical(base))
        raw=await invoke(propose,(name,payload),now);await guard()
        d=parse(raw);strict(d,fields);require(d['id']==cand['id'],'candidate_id_mismatch')
        trace.append({'stage':name,'schema':'linear-review-v1','source_binding_sha256':source_hash,
                      'candidate_sha256':candidate_hash,'previous_sha256':dig(trace),'output_sha256':T.digest(raw)})
        return d
    def role_refs(d,complete):
        out={}
        for k in ROLES:
            value=d[k];require(type(value) is str,'invalid_subset')
            parts=[] if value=='NONE' else value.split('+')
            chosen=refs(parts,True)
            require(parts==[x for x in ids if x in chosen],'noncanonical_subset')
            require(not complete or set(required[k])<=chosen,'missing_evidence_role_'+k)
            out[k]=tuple(parts)
        return out
    async def confirmed(ev,actor,which):
        now=await guard()
        # Callback receives immutable canonical evidence/context; string "denied"
        # never passes. A true result is a trusted independent host/reviewer
        # attestation for this request, never authorization to write.
        proof=canonical({'source_binding_sha256':source_hash,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                         'candidate':cand,'evidence_roles':ev,'actor':actor,'stage':which,'trace':trace})
        ok=await invoke(confirm_support,(proof,),now)
        await guard()
        return ok is True
    i=await stage('I',('id','importance','evidence'))
    importance=_enum(i['importance'],('IMPORTANT','LOW','UNCERTAIN'));refs(i['evidence'],importance=='UNCERTAIN')
    if importance=='LOW':return await out('DROP','low_value')
    s=await stage('S',('id','support','actor','actuality','conditions',*ROLES))
    support=_enum(s['support'],('ENTAILED','CONTRADICTED','INSUFFICIENT'))
    actor=_enum(s['actor'],('owner','other','group','unknown'))
    actuality=_enum(s['actuality'],('actual','standing','planned','hypothetical','reported','unknown'))
    cond=_enum(s['conditions'],('preserved','not_applicable','missing','unclear'))
    role_refs(s,False)
    if support=='CONTRADICTED':return await out('DROP','contradicted')
    if support=='INSUFFICIENT':return await out('UNKNOWN','insufficient_source')
    if actor=='other' or actuality in ('hypothetical','reported'):return await out('DROP','other_or_hypothetical')
    ev=role_refs(s,True)
    if actuality=='unknown' or cond in ('missing','unclear'):return await out('UNKNOWN','condition_or_actuality')
    if actor=='group':return await out('UNKNOWN','group_participation_unverified')
    if actor=='unknown':
        if allow_actor_recheck is not True:return await out('UNKNOWN','actor_pending')
        a=await stage('ACTOR',('id','binding',*ROLES));binding=_enum(a['binding'],('USER_ACTION_IN_EVENT','USER_CONTEXT_ONLY','OTHER_ACTION','UNKNOWN'))
        ev=role_refs(a,True)
        if binding!='USER_ACTION_IN_EVENT' or not await confirmed(ev,'owner','ACTOR'):
            return await out('UNKNOWN','actor_proposal_pending')
    elif not await confirmed(ev,'owner','S'):
        return await out('UNKNOWN','host_support_confirmation_absent')
    l=await stage('L',('id','lane','evidence'));lane=_enum(l['lane'],('KEEP_DURABLE','RECENT','DROP','UNKNOWN'));lr=refs(l['evidence'],lane=='UNKNOWN')
    if lane=='DROP':return await out('DROP','lane')
    if lane=='UNKNOWN':return await out('UNKNOWN','lane_unknown')
    require(candidate_refs<=lr,'incomplete_lane_evidence')
    if actuality=='planned' and lane=='KEEP_DURABLE':return await out('UNKNOWN','planned_not_durable')
    if lane!='KEEP_DURABLE':return await out('REVIEW_REQUIRED','typed_recent_not_supported',lane=lane)
    # Existing v31 typed compiler is intentionally narrow; it processes the
    # entire source. Do not broaden the candidate or infer new claim semantics.
    require(type(typed) is dict and type(typed.get('addresses')) is list,'typed_proposal_required')
    trefs={'c'+str(a['at']) for a in typed['addresses'] if type(a) is dict and type(a.get('at')) is int}
    require(trefs==candidate_refs,'typed_candidate_address_mismatch')
    await guard()
    result=await typed_compile(typed)
    require(result.get('write_authorized') is False and result.get('semantic_relation_verified') is False,'invalid_typed_authority')
    return await out('REVIEW_REQUIRED','typed_review_only',lane=lane,typed_review=result,typed_proposal_sha256=dig(typed))


async def run_background_review_async(*,current,grant,guard_live,typed_compile,lease_invoke,candidate,required_refs,propose,confirm_support,typed_proposal,allow_actor_recheck=False,stage_timeout=25):
    """Async clone of the frozen linear stage semantics. Host owns short-lock source guard and final typed compiler; callbacks must be awaitable and cooperative. No write API."""
    import asyncio,inspect
    from dataclasses import asdict
    source_bytes=canonical(asdict(current));grant_bytes=canonical(asdict(grant))
    c=T.G.VerifiedSource(**json.loads(source_bytes));from .owner_memory_background_review import BackgroundBinding
    require(type(grant) is BackgroundBinding,"background_binding_type")
    g=BackgroundBinding(**json.loads(grant_bytes))
    require(T.finite(stage_timeout) and 0<stage_timeout<=30,'stage_timeout_range')
    frozen=canonical(candidate); cand=json.loads(frozen)
    required_frozen=canonical(required_refs);required=json.loads(required_frozen)
    typed_bytes=canonical(typed_proposal);typed=json.loads(typed_bytes)
    strict(cand,('id','claim','source_sha256','version','refs'))
    require(type(cand['id']) is str and bool(cand['id']) and len(cand['id'])<=80 and type(cand['version']) is str and bool(cand['version']) and type(cand['claim']) is str and 1<=len(cand['claim'])<=480 and cand['source_sha256']==g.digest,'candidate_binding')
    rows=source_evidence(c);ids=[r['id'] for r in rows]
    def refs(v,empty=False):
        require(type(v) is list and (empty or bool(v)) and all(type(x) is str and x in ids for x in v) and len(v)==len(set(v)),'invalid_refs')
        return set(v)
    candidate_refs=refs(cand['refs'])
    strict(required,ROLES)
    for k,v in required.items():require(refs(v,True)<=candidate_refs,'unverified_required_refs')
    require(set().union(*(set(v) for v in required.values()))==candidate_refs,'incomplete_host_role_contract')
    trace=[];base={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':{'id':cand['id'],'claim':cand['claim'],'refs':cand['refs']}}
    source_hash=dig({'grant':T.canonical(vars(g)),'source_sha256':g.digest});candidate_hash=dig(cand)
    async def guard():
        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen and canonical(typed_proposal)==typed_bytes,'input_mutated')
        require(canonical(asdict(current))==source_bytes and canonical(asdict(grant))==grant_bytes,'source_mutated')
        actual_current,actual_grant,now=await guard_live()
        require(type(actual_current) is T.G.VerifiedSource and type(actual_grant) is BackgroundBinding and canonical(asdict(actual_current))==source_bytes and canonical(asdict(actual_grant))==grant_bytes,'live_source_binding_changed')
        require(T.finite(now) and g.received<=now<min(g.review_deadline,c.usable_until,c.reference_until),'source_expired')

        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen and canonical(typed_proposal)==typed_bytes,'input_mutated')
        return now
    async def out(status,reason,**extra):
        await guard()
        return {'status':status,'why':reason,'write_authorized':False,'semantic_relation_verified':False,
                'authority':'none','task_binding':None,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                'source_binding_sha256':source_hash,'trace':tuple(trace),**extra}
    async def invoke(callback,args,now,stage_name):
        limit=min(stage_timeout,g.review_deadline-now,c.usable_until-now,c.reference_until-now)
        require(T.finite(limit) and limit>0,'source_expired')
        require(inspect.iscoroutinefunction(callback),'async_provider_required')
        return await lease_invoke(stage_name,callback,args,limit,candidate_hash,dig(trace))
    async def stage(name,fields):
        now=await guard();payload=json.loads(canonical(base))
        raw=await invoke(propose,(name,payload),now,name);await guard()
        d=parse(raw);strict(d,fields);require(d['id']==cand['id'],'candidate_id_mismatch')
        trace.append({'stage':name,'schema':'background-linear-review-v1','source_binding_sha256':source_hash,
                      'candidate_sha256':candidate_hash,'previous_sha256':dig(trace),'output_sha256':T.digest(raw)})
        return d
    def role_refs(d,complete):
        out={}
        for k in ROLES:
            value=d[k];require(type(value) is str,'invalid_subset')
            parts=[] if value=='NONE' else value.split('+')
            chosen=refs(parts,True)
            require(parts==[x for x in ids if x in chosen],'noncanonical_subset')
            require(not complete or set(required[k])<=chosen,'missing_evidence_role_'+k)
            out[k]=tuple(parts)
        return out
    async def confirmed(ev,actor,which):
        now=await guard()
        # Callback receives immutable canonical evidence/context; string "denied"
        # never passes. A true result is a trusted independent host/reviewer
        # attestation for this request, never authorization to write.
        proof=canonical({'source_binding_sha256':source_hash,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                         'candidate':cand,'evidence_roles':ev,'actor':actor,'stage':which,'trace':trace})
        ok=await invoke(confirm_support,(proof,),now,"SUPPORT")
        await guard()
        return ok is True
    i=await stage('I',('id','importance','evidence'))
    importance=_enum(i['importance'],('IMPORTANT','LOW','UNCERTAIN'));refs(i['evidence'],importance=='UNCERTAIN')
    if importance=='LOW':return await out('DROP','low_value')
    s=await stage('S',('id','support','actor','actuality','conditions',*ROLES))
    support=_enum(s['support'],('ENTAILED','CONTRADICTED','INSUFFICIENT'))
    actor=_enum(s['actor'],('owner','other','group','unknown'))
    actuality=_enum(s['actuality'],('actual','standing','planned','hypothetical','reported','unknown'))
    cond=_enum(s['conditions'],('preserved','not_applicable','missing','unclear'))
    role_refs(s,False)
    if support=='CONTRADICTED':return await out('DROP','contradicted')
    if support=='INSUFFICIENT':return await out('UNKNOWN','insufficient_source')
    if actor=='other' or actuality in ('hypothetical','reported'):return await out('DROP','other_or_hypothetical')
    ev=role_refs(s,True)
    if actuality=='unknown' or cond in ('missing','unclear'):return await out('UNKNOWN','condition_or_actuality')
    if actor=='group':return await out('UNKNOWN','group_participation_unverified')
    if actor=='unknown':
        if allow_actor_recheck is not True:return await out('UNKNOWN','actor_pending')
        a=await stage('ACTOR',('id','binding',*ROLES));binding=_enum(a['binding'],('USER_ACTION_IN_EVENT','USER_CONTEXT_ONLY','OTHER_ACTION','UNKNOWN'))
        ev=role_refs(a,True)
        if binding!='USER_ACTION_IN_EVENT' or not await confirmed(ev,'owner','ACTOR'):
            return await out('UNKNOWN','actor_proposal_pending')
    elif not await confirmed(ev,'owner','S'):
        return await out('UNKNOWN','host_support_confirmation_absent')
    l=await stage('L',('id','lane','evidence'));lane=_enum(l['lane'],('KEEP_DURABLE','RECENT','DROP','UNKNOWN'));lr=refs(l['evidence'],lane=='UNKNOWN')
    if lane=='DROP':return await out('DROP','lane')
    if lane=='UNKNOWN':return await out('UNKNOWN','lane_unknown')
    require(candidate_refs<=lr,'incomplete_lane_evidence')
    if actuality=='planned' and lane=='KEEP_DURABLE':return await out('UNKNOWN','planned_not_durable')
    if lane!='KEEP_DURABLE':return await out('REVIEW_REQUIRED','typed_recent_not_supported',lane=lane)
    # Existing v31 typed compiler is intentionally narrow; it processes the
    # entire source. Do not broaden the candidate or infer new claim semantics.
    require(type(typed) is dict and type(typed.get('addresses')) is list,'typed_proposal_required')
    trefs={'c'+str(a['at']) for a in typed['addresses'] if type(a) is dict and type(a.get('at')) is int}
    require(trefs==candidate_refs,'typed_candidate_address_mismatch')
    await guard()
    result=await typed_compile(typed)
    require(result.get('write_authorized') is False and result.get('semantic_relation_verified') is False,'invalid_typed_authority')
    return await out('REVIEW_REQUIRED','typed_review_only',lane=lane,typed_review=result,typed_proposal_sha256=dig(typed))


async def run_background_opaque_review_async(*,current,grant,guard_live,qualify_compile,lease_invoke,candidate,required_refs,propose,confirm_support,allow_actor_recheck=False,stage_timeout=25):
    """Opaque extraction path. Type qualification is a separate settled stage after value, support and retention; no write API."""
    import asyncio,inspect
    from dataclasses import asdict
    source_bytes=canonical(asdict(current));grant_bytes=canonical(asdict(grant))
    c=T.G.VerifiedSource(**json.loads(source_bytes));from .owner_memory_background_review import BackgroundBinding
    require(type(grant) is BackgroundBinding,"background_binding_type")
    g=BackgroundBinding(**json.loads(grant_bytes))
    require(T.finite(stage_timeout) and 0<stage_timeout<=30,'stage_timeout_range')
    frozen=canonical(candidate); cand=json.loads(frozen)
    required_frozen=canonical(required_refs);required=json.loads(required_frozen)
    strict(cand,('id','claim','source_sha256','version','refs'))
    require(type(cand['id']) is str and bool(cand['id']) and len(cand['id'])<=80 and type(cand['version']) is str and bool(cand['version']) and type(cand['claim']) is str and 1<=len(cand['claim'])<=480 and cand['source_sha256']==g.digest,'candidate_binding')
    rows=source_evidence(c);ids=[r['id'] for r in rows]
    def refs(v,empty=False):
        require(type(v) is list and (empty or bool(v)) and all(type(x) is str and x in ids for x in v) and len(v)==len(set(v)),'invalid_refs')
        return set(v)
    candidate_refs=refs(cand['refs'])
    strict(required,ROLES)
    for k,v in required.items():require(refs(v,True)<=candidate_refs,'unverified_required_refs')
    require(set().union(*(set(v) for v in required.values()))==candidate_refs,'incomplete_host_role_contract')
    trace=[];base={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':{'id':cand['id'],'claim':cand['claim'],'refs':cand['refs']}}
    source_hash=dig({'grant':T.canonical(vars(g)),'source_sha256':g.digest});candidate_hash=dig(cand)
    async def guard():
        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen,'input_mutated')
        require(canonical(asdict(current))==source_bytes and canonical(asdict(grant))==grant_bytes,'source_mutated')
        actual_current,actual_grant,now=await guard_live()
        require(type(actual_current) is T.G.VerifiedSource and type(actual_grant) is BackgroundBinding and canonical(asdict(actual_current))==source_bytes and canonical(asdict(actual_grant))==grant_bytes,'live_source_binding_changed')
        require(T.finite(now) and g.received<=now<min(g.review_deadline,c.usable_until,c.reference_until),'source_expired')

        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen,'input_mutated')
        return now
    async def out(status,reason,**extra):
        await guard()
        return {'status':status,'why':reason,'write_authorized':False,'semantic_relation_verified':False,
                'authority':'none','task_binding':None,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                'source_binding_sha256':source_hash,'trace':tuple(trace),**extra}
    async def invoke(callback,args,now,stage_name):
        limit=min(stage_timeout,g.review_deadline-now,c.usable_until-now,c.reference_until-now)
        require(T.finite(limit) and limit>0,'source_expired')
        require(inspect.iscoroutinefunction(callback),'async_provider_required')
        return await lease_invoke(stage_name,callback,args,limit,candidate_hash,dig(trace))
    async def stage(name,fields,return_raw=False):
        now=await guard();payload=json.loads(canonical(base))
        raw=await invoke(propose,(name,payload),now,name);await guard()
        d=parse(raw);strict(d,fields);require(d['id']==cand['id'],'candidate_id_mismatch')
        trace.append({'stage':name,'schema':'opaque-background-linear-review-v1','source_binding_sha256':source_hash,
                      'candidate_sha256':candidate_hash,'previous_sha256':dig(trace),'output_sha256':T.digest(raw)})
        return (d,raw) if return_raw else d
    def role_refs(d,complete):
        out={}
        for k in ROLES:
            value=d[k];require(type(value) is str,'invalid_subset')
            parts=[] if value=='NONE' else value.split('+')
            chosen=refs(parts,True)
            require(parts==[x for x in ids if x in chosen],'noncanonical_subset')
            require(not complete or set(required[k])<=chosen,'missing_evidence_role_'+k)
            out[k]=tuple(parts)
        return out
    async def confirmed(ev,actor,which):
        now=await guard()
        # Callback receives immutable canonical evidence/context; string "denied"
        # never passes. A true result is a trusted independent host/reviewer
        # attestation for this request, never authorization to write.
        proof=canonical({'source_binding_sha256':source_hash,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                         'candidate':cand,'evidence_roles':ev,'actor':actor,'stage':which,'trace':trace})
        ok=await invoke(confirm_support,(proof,),now,"SUPPORT")
        await guard()
        return ok is True
    i=await stage('I',('id','importance','evidence'))
    importance=_enum(i['importance'],('IMPORTANT','LOW','UNCERTAIN'));refs(i['evidence'],importance=='UNCERTAIN')
    if importance=='LOW':return await out('DROP','low_value')
    s=await stage('S',('id','support','actor','actuality','conditions',*ROLES))
    support=_enum(s['support'],('ENTAILED','CONTRADICTED','INSUFFICIENT'))
    actor=_enum(s['actor'],('owner','other','group','unknown'))
    actuality=_enum(s['actuality'],('actual','standing','planned','hypothetical','reported','unknown'))
    cond=_enum(s['conditions'],('preserved','not_applicable','missing','unclear'))
    role_refs(s,False)
    if support=='CONTRADICTED':return await out('DROP','contradicted')
    if support=='INSUFFICIENT':return await out('UNKNOWN','insufficient_source')
    if actor=='other' or actuality in ('hypothetical','reported'):return await out('DROP','other_or_hypothetical')
    ev=role_refs(s,True)
    if actuality=='unknown' or cond in ('missing','unclear'):return await out('UNKNOWN','condition_or_actuality')
    if actor=='group':return await out('UNKNOWN','group_participation_unverified')
    if actor=='unknown':
        if allow_actor_recheck is not True:return await out('UNKNOWN','actor_pending')
        a=await stage('ACTOR',('id','binding',*ROLES));binding=_enum(a['binding'],('USER_ACTION_IN_EVENT','USER_CONTEXT_ONLY','OTHER_ACTION','UNKNOWN'))
        ev=role_refs(a,True)
        if binding!='USER_ACTION_IN_EVENT' or not await confirmed(ev,'owner','ACTOR'):
            return await out('UNKNOWN','actor_proposal_pending')
    elif not await confirmed(ev,'owner','S'):
        return await out('UNKNOWN','host_support_confirmation_absent')
    l=await stage('L',('id','lane','evidence'));lane=_enum(l['lane'],('KEEP_DURABLE','RECENT','DROP','UNKNOWN'));lr=refs(l['evidence'],lane=='UNKNOWN')
    if lane=='DROP':return await out('DROP','lane')
    if lane=='UNKNOWN':return await out('UNKNOWN','lane_unknown')
    require(candidate_refs<=lr,'incomplete_lane_evidence')
    if actuality=='planned' and lane=='KEEP_DURABLE':return await out('UNKNOWN','planned_not_durable')
    if lane!='KEEP_DURABLE':return await out('REVIEW_REQUIRED','typed_recent_not_supported',lane=lane)
    # Only now ask a separate type/condition qualifier. The A proposal has
    # never carried a trusted type, and S/L cannot silently manufacture one.
    if actuality!='standing':return await out('REVIEW_REQUIRED','standing_actuality_unverified',lane=lane)
    q,raw=await stage('QUALIFY',('id','kind','qualifier','refs'),return_raw=True)
    kind=_enum(q['kind'],('standing_statement','standing_policy','other','unknown'))
    qualifier=_enum(q['qualifier'],('purpose','restriction','unknown'))
    if kind not in ('standing_statement','standing_policy') or qualifier=='unknown':
        return await out('REVIEW_REQUIRED','qualification_unresolved',lane=lane)
    require(refs(q['refs'])==candidate_refs and q['refs']==cand['refs'],'typed_candidate_address_mismatch')
    await guard()
    result=await qualify_compile(cand,raw)
    require(result.get('write_authorized') is False and result.get('semantic_relation_verified') is False,'invalid_typed_authority')
    return await out('REVIEW_REQUIRED','typed_review_only',lane=lane,typed_review=result,qualification_output_sha256=T.digest(raw))


async def run_background_bundle_review_async(*,current,grant,guard_live,qualify_compile,lease_invoke,candidate,required_refs,propose,confirm_support,allow_actor_recheck=False,stage_timeout=25):
    """Opaque source-addressed bundle. Original A fragments remain immutable review evidence, never merged by inferred semantics."""
    import asyncio,inspect
    from dataclasses import asdict
    source_bytes=canonical(asdict(current));grant_bytes=canonical(asdict(grant))
    c=T.G.VerifiedSource(**json.loads(source_bytes));from .owner_memory_background_review import BackgroundBinding
    require(type(grant) is BackgroundBinding,"background_binding_type")
    g=BackgroundBinding(**json.loads(grant_bytes))
    require(T.finite(stage_timeout) and 0<stage_timeout<=30,'stage_timeout_range')
    frozen=canonical(candidate); cand=json.loads(frozen)
    required_frozen=canonical(required_refs);required=json.loads(required_frozen)
    strict(cand,('id','claim','source_sha256','version','refs','atoms'))
    require(type(cand['id']) is str and bool(cand['id']) and len(cand['id'])<=80 and type(cand['version']) is str and bool(cand['version']) and type(cand['claim']) is str and 1<=len(cand['claim'])<=480 and cand['source_sha256']==g.digest,'candidate_binding')
    rows=source_evidence(c);ids=[r['id'] for r in rows]
    def refs(v,empty=False):
        require(type(v) is list and (empty or bool(v)) and all(type(x) is str and x in ids for x in v) and len(v)==len(set(v)),'invalid_refs')
        return set(v)
    candidate_refs=refs(cand['refs'])
    require(cand['version']=='native-bundle-A-v1' and cand['claim']==c.text and cand['refs']==ids and type(cand['atoms']) is list and 1<=len(cand['atoms'])<=2,'opaque_bundle_source_shape')
    coverage=[]
    for atom in cand['atoms']:
        strict(atom,('claim','refs'))
        require(type(atom['claim']) is str and 1<=len(atom['claim'])<=240 and bool(atom['claim'].strip()),'opaque_bundle_atom_claim')
        refs(atom['refs']);coverage.extend(atom['refs'])
    require(len(coverage)==len(set(coverage)) and set(coverage)==candidate_refs,'opaque_bundle_coverage')
    require(cand['id']=='b-'+dig({k:v for k,v in cand.items() if k!='id'})[:16],'opaque_bundle_identity')

    strict(required,ROLES)
    for k,v in required.items():require(refs(v,True)<=candidate_refs,'unverified_required_refs')
    require(set().union(*(set(v) for v in required.values()))==candidate_refs,'incomplete_host_role_contract')
    trace=[];base={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':{'id':cand['id'],'claim':cand['claim'],'refs':cand['refs'],'atoms':cand['atoms']}}
    source_hash=dig({'grant':T.canonical(vars(g)),'source_sha256':g.digest});candidate_hash=dig(cand)
    async def guard():
        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen,'input_mutated')
        require(canonical(asdict(current))==source_bytes and canonical(asdict(grant))==grant_bytes,'source_mutated')
        actual_current,actual_grant,now=await guard_live()
        require(type(actual_current) is T.G.VerifiedSource and type(actual_grant) is BackgroundBinding and canonical(asdict(actual_current))==source_bytes and canonical(asdict(actual_grant))==grant_bytes,'live_source_binding_changed')
        require(T.finite(now) and g.received<=now<min(g.review_deadline,c.usable_until,c.reference_until),'source_expired')

        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen,'input_mutated')
        return now
    async def out(status,reason,**extra):
        await guard()
        return {'status':status,'why':reason,'write_authorized':False,'semantic_relation_verified':False,
                'authority':'none','task_binding':None,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                'source_binding_sha256':source_hash,'trace':tuple(trace),**extra}
    async def invoke(callback,args,now,stage_name):
        limit=min(stage_timeout,g.review_deadline-now,c.usable_until-now,c.reference_until-now)
        require(T.finite(limit) and limit>0,'source_expired')
        require(inspect.iscoroutinefunction(callback),'async_provider_required')
        return await lease_invoke(stage_name,callback,args,limit,candidate_hash,dig(trace))
    async def stage(name,fields,return_raw=False):
        now=await guard();payload=json.loads(canonical(base))
        raw=await invoke(propose,(name,payload),now,name);await guard()
        d=parse(raw);strict(d,fields);require(d['id']==cand['id'],'candidate_id_mismatch')
        trace.append({'stage':name,'schema':'bundle-background-linear-review-v1','source_binding_sha256':source_hash,
                      'candidate_sha256':candidate_hash,'previous_sha256':dig(trace),'output_sha256':T.digest(raw)})
        return (d,raw) if return_raw else d
    def role_refs(d,complete):
        out={}
        for k in ROLES:
            value=d[k];require(type(value) is str,'invalid_subset')
            parts=[] if value=='NONE' else value.split('+')
            chosen=refs(parts,True)
            require(parts==[x for x in ids if x in chosen],'noncanonical_subset')
            require(not complete or set(required[k])<=chosen,'missing_evidence_role_'+k)
            out[k]=tuple(parts)
        return out
    async def confirmed(ev,actor,which):
        now=await guard()
        # Callback receives immutable canonical evidence/context; string "denied"
        # never passes. A true result is a trusted independent host/reviewer
        # attestation for this request, never authorization to write.
        proof=canonical({'source_binding_sha256':source_hash,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                         'candidate':cand,'evidence_roles':ev,'actor':actor,'stage':which,'trace':trace})
        ok=await invoke(confirm_support,(proof,),now,"SUPPORT")
        await guard()
        return ok is True
    i=await stage('I',('id','importance','evidence'))
    importance=_enum(i['importance'],('IMPORTANT','LOW','UNCERTAIN'));refs(i['evidence'],importance=='UNCERTAIN')
    if importance=='LOW':return await out('DROP','low_value')
    s=await stage('S',('id','support','actor','actuality','conditions',*ROLES))
    support=_enum(s['support'],('ENTAILED','CONTRADICTED','INSUFFICIENT'))
    actor=_enum(s['actor'],('owner','other','group','unknown'))
    actuality=_enum(s['actuality'],('actual','standing','planned','hypothetical','reported','unknown'))
    cond=_enum(s['conditions'],('preserved','not_applicable','missing','unclear'))
    role_refs(s,False)
    if support=='CONTRADICTED':return await out('DROP','contradicted')
    if support=='INSUFFICIENT':return await out('UNKNOWN','insufficient_source')
    if actor=='other' or actuality in ('hypothetical','reported'):return await out('DROP','other_or_hypothetical')
    ev=role_refs(s,True)
    if actuality=='unknown' or cond in ('missing','unclear'):return await out('UNKNOWN','condition_or_actuality')
    if actor=='group':return await out('UNKNOWN','group_participation_unverified')
    if actor=='unknown':
        if allow_actor_recheck is not True:return await out('UNKNOWN','actor_pending')
        a=await stage('ACTOR',('id','binding',*ROLES));binding=_enum(a['binding'],('USER_ACTION_IN_EVENT','USER_CONTEXT_ONLY','OTHER_ACTION','UNKNOWN'))
        ev=role_refs(a,True)
        if binding!='USER_ACTION_IN_EVENT' or not await confirmed(ev,'owner','ACTOR'):
            return await out('UNKNOWN','actor_proposal_pending')
    elif not await confirmed(ev,'owner','S'):
        return await out('UNKNOWN','host_support_confirmation_absent')
    l=await stage('L',('id','lane','evidence'));lane=_enum(l['lane'],('KEEP_DURABLE','RECENT','DROP','UNKNOWN'));lr=refs(l['evidence'],lane=='UNKNOWN')
    if lane=='DROP':return await out('DROP','lane')
    if lane=='UNKNOWN':return await out('UNKNOWN','lane_unknown')
    require(candidate_refs<=lr,'incomplete_lane_evidence')
    if actuality=='planned' and lane=='KEEP_DURABLE':return await out('UNKNOWN','planned_not_durable')
    if lane!='KEEP_DURABLE':return await out('REVIEW_REQUIRED','typed_recent_not_supported',lane=lane)
    # Only now ask a separate type/condition qualifier. The A proposal has
    # never carried a trusted type, and S/L cannot silently manufacture one.
    if actuality!='standing':return await out('REVIEW_REQUIRED','standing_actuality_unverified',lane=lane)
    q,raw=await stage('QUALIFY',('id','kind','qualifier','refs'),return_raw=True)
    kind=_enum(q['kind'],('standing_statement','standing_policy','other','unknown'))
    qualifier=_enum(q['qualifier'],('purpose','restriction','unknown'))
    if kind not in ('standing_statement','standing_policy') or qualifier=='unknown':
        return await out('REVIEW_REQUIRED','qualification_unresolved',lane=lane)
    require(refs(q['refs'])==candidate_refs and q['refs']==cand['refs'],'typed_candidate_address_mismatch')
    await guard()
    result=await qualify_compile(cand,raw)
    require(result.get('write_authorized') is False and result.get('semantic_relation_verified') is False,'invalid_typed_authority')
    return await out('REVIEW_REQUIRED','typed_review_only',lane=lane,typed_review=result,qualification_output_sha256=T.digest(raw))


async def run_background_split_review_async(*,current,grant,guard_live,qualify_compile,lease_invoke,candidate,required_refs,propose,confirm_support,allow_actor_recheck=False,stage_timeout=25):
    """Separate source support, actor, actuality and relation/condition gates. No evidence union or type fallback; no write API."""
    import asyncio,inspect
    from dataclasses import asdict
    source_bytes=canonical(asdict(current));grant_bytes=canonical(asdict(grant))
    c=T.G.VerifiedSource(**json.loads(source_bytes));from .owner_memory_background_review import BackgroundBinding
    require(type(grant) is BackgroundBinding,"background_binding_type")
    g=BackgroundBinding(**json.loads(grant_bytes))
    require(T.finite(stage_timeout) and 0<stage_timeout<=30,'stage_timeout_range')
    frozen=canonical(candidate); cand=json.loads(frozen)
    required_frozen=canonical(required_refs);required=json.loads(required_frozen)
    strict(cand,('id','claim','source_sha256','version','refs','atoms'))
    require(type(cand['id']) is str and bool(cand['id']) and len(cand['id'])<=80 and type(cand['version']) is str and bool(cand['version']) and type(cand['claim']) is str and 1<=len(cand['claim'])<=480 and cand['source_sha256']==g.digest,'candidate_binding')
    rows=source_evidence(c);ids=[r['id'] for r in rows]
    def refs(v,empty=False):
        require(type(v) is list and (empty or bool(v)) and all(type(x) is str and x in ids for x in v) and len(v)==len(set(v)),'invalid_refs')
        return set(v)
    candidate_refs=refs(cand['refs'])
    require(cand['version']=='native-bundle-A-v1' and cand['claim']==c.text and cand['refs']==ids and type(cand['atoms']) is list and 1<=len(cand['atoms'])<=2,'opaque_bundle_source_shape')
    coverage=[]
    for atom in cand['atoms']:
        strict(atom,('claim','refs'))
        require(type(atom['claim']) is str and 1<=len(atom['claim'])<=240 and bool(atom['claim'].strip()),'opaque_bundle_atom_claim')
        refs(atom['refs']);coverage.extend(atom['refs'])
    require(len(coverage)==len(set(coverage)) and set(coverage)==candidate_refs,'opaque_bundle_coverage')
    require(cand['id']=='b-'+dig({k:v for k,v in cand.items() if k!='id'})[:16],'opaque_bundle_identity')

    strict(required,ROLES)
    for k,v in required.items():require(refs(v,True)<=candidate_refs,'unverified_required_refs')
    require(set().union(*(set(v) for v in required.values()))==candidate_refs,'incomplete_host_role_contract')
    trace=[];base={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':{'id':cand['id'],'claim':cand['claim'],'refs':cand['refs'],'atoms':cand['atoms']}}
    source_hash=dig({'grant':T.canonical(vars(g)),'source_sha256':g.digest});candidate_hash=dig(cand)
    async def guard():
        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen,'input_mutated')
        require(canonical(asdict(current))==source_bytes and canonical(asdict(grant))==grant_bytes,'source_mutated')
        actual_current,actual_grant,now=await guard_live()
        require(type(actual_current) is T.G.VerifiedSource and type(actual_grant) is BackgroundBinding and canonical(asdict(actual_current))==source_bytes and canonical(asdict(actual_grant))==grant_bytes,'live_source_binding_changed')
        require(T.finite(now) and g.received<=now<min(g.review_deadline,c.usable_until,c.reference_until),'source_expired')

        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen,'input_mutated')
        return now
    async def out(status,reason,**extra):
        await guard()
        return {'status':status,'why':reason,'write_authorized':False,'semantic_relation_verified':False,
                'authority':'none','task_binding':None,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                'source_binding_sha256':source_hash,'trace':tuple(trace),**extra}
    async def invoke(callback,args,now,stage_name):
        limit=min(stage_timeout,g.review_deadline-now,c.usable_until-now,c.reference_until-now)
        require(T.finite(limit) and limit>0,'source_expired')
        require(inspect.iscoroutinefunction(callback),'async_provider_required')
        return await lease_invoke(stage_name,callback,args,limit,candidate_hash,dig(trace))
    async def stage(name,fields,return_raw=False):
        now=await guard();payload=json.loads(canonical(base))
        raw=await invoke(propose,(name,payload),now,name);await guard()
        d=parse(raw);strict(d,fields);require(d['id']==cand['id'],'candidate_id_mismatch')
        trace.append({'stage':name,'schema':'split-background-linear-review-v1','source_binding_sha256':source_hash,
                      'candidate_sha256':candidate_hash,'previous_sha256':dig(trace),'output_sha256':T.digest(raw)})
        return (d,raw) if return_raw else d
    i=await stage('I',('id','importance','evidence'))
    importance=_enum(i['importance'],('IMPORTANT','LOW','UNCERTAIN'));refs(i['evidence'],importance=='UNCERTAIN')
    if importance=='LOW':return await out('DROP','low_value')
    s0=await stage('S0',('id','support','evidence'))
    support=_enum(s0['support'],('ENTAILED','CONTRADICTED','INSUFFICIENT','UNKNOWN'))
    refs(s0['evidence'],support!='ENTAILED')
    if support!='ENTAILED':return await out('UNKNOWN','source_support_pending')
    if refs(s0['evidence'])!=candidate_refs or s0['evidence']!=cand['refs']:
        return await out('UNKNOWN','source_support_incomplete')
    a=await stage('ACTOR',('id','actor','evidence'))
    actor=_enum(a['actor'],('owner','other','group','unknown'));refs(a['evidence'],actor!='owner')
    if actor!='owner' or a['evidence']!=required['action_refs']:
        return await out('UNKNOWN','actor_or_actor_evidence_pending')
    act=await stage('ACTUALITY',('id','actuality','evidence'))
    actuality=_enum(act['actuality'],('actual','standing','planned','hypothetical','reported','unknown'))
    refs(act['evidence'],actuality!='standing')
    if actuality!='standing' or act['evidence']!=required['context_refs']:
        return await out('UNKNOWN','actuality_or_context_evidence_pending')
    rel=await stage('RELATION',('id','relation','conditions','action_refs','relation_refs'))
    relation=_enum(rel['relation'],('purpose','restriction','condition','no_relation','unknown'))
    cond=_enum(rel['conditions'],('preserved','not_applicable','missing','unclear','unknown'))
    refs(rel['action_refs'],True);refs(rel['relation_refs'],True)
    if relation not in ('purpose','restriction') or cond not in ('preserved','not_applicable') or rel['action_refs']!=required['action_refs'] or rel['relation_refs']!=required['relation_refs']:
        return await out('UNKNOWN','relation_or_condition_evidence_pending')
    # Only explicitly emitted per-purpose evidence is reported. No set union
    # substitutes for actor, condition, or relation. Independent evaluator
    # must bind raw stages and verify semantic owner/scope/relation.
    ev={'context_refs':act['evidence'],'event_refs':[],'action_refs':a['evidence'],'relation_refs':rel['relation_refs']}
    require(ev==required,'split_role_contract_mismatch')
    now=await guard()
    proof=canonical({'source_binding_sha256':source_hash,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                    'candidate':cand,'evidence_roles':ev,'actor':actor,'actuality':actuality,'relation':relation,'conditions':cond,'stage':'RELATION',
                    'role_evidence':{'S0':s0,'ACTOR':a,'ACTUALITY':act,'RELATION':rel},'trace':trace})
    ok=await invoke(confirm_support,(proof,),now,'SUPPORT');await guard()
    if ok is not True:return await out('UNKNOWN','host_support_confirmation_absent')
    l=await stage('L',('id','lane','evidence'));lane=_enum(l['lane'],('KEEP_DURABLE','RECENT','DROP','UNKNOWN'));lr=refs(l['evidence'],lane=='UNKNOWN')
    if lane=='DROP':return await out('DROP','lane')
    if lane=='UNKNOWN':return await out('UNKNOWN','lane_unknown')
    require(candidate_refs<=lr,'incomplete_lane_evidence')
    if actuality=='planned' and lane=='KEEP_DURABLE':return await out('UNKNOWN','planned_not_durable')
    if lane!='KEEP_DURABLE':return await out('REVIEW_REQUIRED','typed_recent_not_supported',lane=lane)
    # Only now ask a separate type/condition qualifier. The A proposal has
    # never carried a trusted type, and S/L cannot silently manufacture one.
    if actuality!='standing':return await out('REVIEW_REQUIRED','standing_actuality_unverified',lane=lane)
    q,raw=await stage('QUALIFY',('id','kind','qualifier','refs'),return_raw=True)
    kind=_enum(q['kind'],('standing_statement','standing_policy','other','unknown'))
    qualifier=_enum(q['qualifier'],('purpose','restriction','unknown'))
    if kind not in ('standing_statement','standing_policy') or qualifier=='unknown':
        return await out('REVIEW_REQUIRED','qualification_unresolved',lane=lane)
    if qualifier!=relation:return await out('REVIEW_REQUIRED','qualification_relation_conflict',lane=lane)
    require(refs(q['refs'])==candidate_refs and q['refs']==cand['refs'],'typed_candidate_address_mismatch')
    await guard()
    result=await qualify_compile(cand,raw)
    require(result.get('write_authorized') is False and result.get('semantic_relation_verified') is False,'invalid_typed_authority')
    return await out('REVIEW_REQUIRED','typed_review_only',lane=lane,typed_review=result,qualification_output_sha256=T.digest(raw))


async def run_background_source_address_review_async(*,current,grant,guard_live,qualify_compile,lease_invoke,candidate,required_refs,propose,confirm_support,allow_actor_recheck=False,stage_timeout=25,scope_proof=None):
    """Source-address-selected native exact quotes, then each independent split support gate. No model claim rewriting or write authority."""
    import asyncio,inspect
    from dataclasses import asdict
    source_bytes=canonical(asdict(current));grant_bytes=canonical(asdict(grant))
    c=T.G.VerifiedSource(**json.loads(source_bytes));from .owner_memory_background_review import BackgroundBinding
    require(type(grant) is BackgroundBinding,"background_binding_type")
    g=BackgroundBinding(**json.loads(grant_bytes))
    require(T.finite(stage_timeout) and 0<stage_timeout<=30,'stage_timeout_range')
    frozen=canonical(candidate); cand=json.loads(frozen)
    required_frozen=canonical(required_refs);required=json.loads(required_frozen)
    strict(cand,('id','claim','source_sha256','version','refs','atoms'))
    require(type(cand['id']) is str and bool(cand['id']) and len(cand['id'])<=80 and type(cand['version']) is str and bool(cand['version']) and type(cand['claim']) is str and 1<=len(cand['claim'])<=480 and cand['source_sha256']==g.digest,'candidate_binding')
    rows=source_evidence(c);ids=[r['id'] for r in rows]
    def refs(v,empty=False):
        require(type(v) is list and (empty or bool(v)) and all(type(x) is str and x in ids for x in v) and len(v)==len(set(v)),'invalid_refs')
        return set(v)
    candidate_refs=refs(cand['refs'])
    scope_mode=scope_proof is not None
    scope_frozen=canonical(scope_proof) if scope_mode else None
    scope_sha=dig(scope_proof) if scope_mode else None
    if scope_mode:
        require(scope_proof['schema']=='native-source-scope-v1' and scope_proof['origin']=='host_exact_current_source' and scope_proof['shape']=='two_address_review' and scope_proof['source_sha256']==g.digest and scope_proof['stable_binding_sha256']==dig(asdict(g)) and scope_proof['source_evidence_sha256']==dig(rows) and scope_proof['coverage_refs']==ids and scope_proof['candidate_sha256']==dig(cand) and scope_proof['write_authorized'] is False and len(rows)==2 and cand['atoms']==[{'claim':r['text'],'refs':[r['id']]} for r in rows],'native_scope_contract')
        require(scope_proof['spans']==[{'id':r['id'],'start':r['start'],'end':r['end'],'quote_sha256':T.digest(r['text'])} for r in rows],'native_scope_spans')
    require(cand['version']==('native-source-scope-v1' if scope_mode else 'native-source-address-A-v1') and cand['claim']==c.text and cand['refs']==ids and type(cand['atoms']) is list and 1<=len(cand['atoms'])<=2,'opaque_bundle_source_shape')
    coverage=[]
    for atom in cand['atoms']:
        strict(atom,('claim','refs'))
        require(type(atom['claim']) is str and 1<=len(atom['claim'])<=480 and bool(atom['claim'].strip()),'opaque_bundle_atom_claim')
        refs(atom['refs']);coverage.extend(atom['refs'])
        by_id={r['id']:r for r in rows}
        positions=[ids.index(v) for v in atom['refs']]
        require(positions==list(range(positions[0],positions[-1]+1)),'source_address_noncontiguous')
        first,last=by_id[atom['refs'][0]],by_id[atom['refs'][-1]]
        require(all(c.text[by_id[k]['start']:by_id[k]['end']]==by_id[k]['text'] for k in atom['refs']) and atom['claim']==c.text[first['start']:last['end']],'source_address_quote_mismatch')
    require(len(coverage)==len(set(coverage)) and set(coverage)==candidate_refs,'opaque_bundle_coverage')
    require(cand['id']==('u-' if scope_mode else 'r-')+dig({k:v for k,v in cand.items() if k!='id'})[:16],'opaque_bundle_identity')

    strict(required,ROLES)
    for k,v in required.items():require(refs(v,True)<=candidate_refs,'unverified_required_refs')
    require(set().union(*(set(v) for v in required.values()))==candidate_refs,'incomplete_host_role_contract')
    trace=[{'schema':'native-source-scope-proof-v1','scope_proof_sha256':scope_sha}] if scope_mode else [];base={'source_role':'user','speaker':'authenticated_current_owner','source_evidence':rows,'candidate':{'id':cand['id'],'claim':cand['claim'],'refs':cand['refs'],'atoms':cand['atoms']}}
    source_hash=dig({'grant':T.canonical(vars(g)),'source_sha256':g.digest});candidate_hash=dig(cand)
    async def guard():
        require(not scope_mode or canonical(scope_proof)==scope_frozen,'scope_proof_mutated')
        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen,'input_mutated')
        require(canonical(asdict(current))==source_bytes and canonical(asdict(grant))==grant_bytes,'source_mutated')
        actual_current,actual_grant,now=await guard_live()
        require(type(actual_current) is T.G.VerifiedSource and type(actual_grant) is BackgroundBinding and canonical(asdict(actual_current))==source_bytes and canonical(asdict(actual_grant))==grant_bytes,'live_source_binding_changed')
        require(T.finite(now) and g.received<=now<min(g.review_deadline,c.usable_until,c.reference_until),'source_expired')

        require(canonical(candidate)==frozen and canonical(required_refs)==required_frozen,'input_mutated')
        return now
    async def out(status,reason,**extra):
        await guard()
        return {'status':status,'why':reason,'write_authorized':False,'semantic_relation_verified':False,
                'authority':'none','task_binding':None,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                'source_binding_sha256':source_hash,'trace':tuple(trace),**({'scope_proof':json.loads(scope_frozen),'scope_proof_sha256':scope_sha} if scope_mode else {}),**extra}
    async def invoke(callback,args,now,stage_name):
        limit=min(stage_timeout,g.review_deadline-now,c.usable_until-now,c.reference_until-now)
        require(T.finite(limit) and limit>0,'source_expired')
        require(inspect.iscoroutinefunction(callback),'async_provider_required')
        return await lease_invoke(stage_name,callback,args,limit,candidate_hash,dig(trace))
    async def stage(name,fields,return_raw=False):
        now=await guard();payload=json.loads(canonical(base))
        raw=await invoke(propose,(name,payload),now,name);await guard()
        d=parse(raw);strict(d,fields);require(d['id']==cand['id'],'candidate_id_mismatch')
        trace.append({'stage':name,'schema':'source-scope-background-linear-review-v1' if scope_mode else 'source-address-background-linear-review-v1','source_binding_sha256':source_hash,
                      'candidate_sha256':candidate_hash,'previous_sha256':dig(trace),'output_sha256':T.digest(raw),**({'scope_proof_sha256':scope_sha} if scope_mode else {})})
        return (d,raw) if return_raw else d
    i=await stage('I',('id','importance','evidence'))
    importance=_enum(i['importance'],('IMPORTANT','LOW','UNCERTAIN'));refs(i['evidence'],importance=='UNCERTAIN')
    if importance=='LOW':return await out('DROP','low_value')
    s0=await stage('S0',('id','support','evidence'))
    support=_enum(s0['support'],('ENTAILED','CONTRADICTED','INSUFFICIENT','UNKNOWN'))
    refs(s0['evidence'],support!='ENTAILED')
    if support!='ENTAILED':return await out('UNKNOWN','source_support_pending')
    if refs(s0['evidence'])!=candidate_refs or s0['evidence']!=cand['refs']:
        return await out('UNKNOWN','source_support_incomplete')
    a=await stage('ACTOR',('id','actor','evidence'))
    actor=_enum(a['actor'],('owner','other','group','unknown'));refs(a['evidence'],actor!='owner')
    if actor!='owner' or a['evidence']!=required['action_refs']:
        return await out('UNKNOWN','actor_or_actor_evidence_pending')
    act=await stage('ACTUALITY',('id','actuality','evidence'))
    actuality=_enum(act['actuality'],('actual','standing','planned','hypothetical','reported','unknown'))
    refs(act['evidence'],actuality!='standing')
    if actuality!='standing' or act['evidence']!=required['context_refs']:
        return await out('UNKNOWN','actuality_or_context_evidence_pending')
    rel=await stage('RELATION',('id','relation','conditions','action_refs','relation_refs'))
    relation=_enum(rel['relation'],('purpose','restriction','condition','no_relation','unknown'))
    cond=_enum(rel['conditions'],('preserved','not_applicable','missing','unclear','unknown'))
    refs(rel['action_refs'],True);refs(rel['relation_refs'],True)
    if relation not in ('purpose','restriction') or cond not in ('preserved','not_applicable') or rel['action_refs']!=required['action_refs'] or rel['relation_refs']!=required['relation_refs']:
        return await out('UNKNOWN','relation_or_condition_evidence_pending')
    # Only explicitly emitted per-purpose evidence is reported. No set union
    # substitutes for actor, condition, or relation. Independent evaluator
    # must bind raw stages and verify semantic owner/scope/relation.
    ev={'context_refs':act['evidence'],'event_refs':[],'action_refs':a['evidence'],'relation_refs':rel['relation_refs']}
    require(ev==required,'split_role_contract_mismatch')
    now=await guard()
    proof=canonical({'source_binding_sha256':source_hash,'source_sha256':g.digest,'candidate_sha256':candidate_hash,
                    'candidate':cand,'evidence_roles':ev,'actor':actor,'actuality':actuality,'relation':relation,'conditions':cond,'stage':'RELATION',
                    'role_evidence':{'S0':s0,'ACTOR':a,'ACTUALITY':act,'RELATION':rel},'trace':trace,**({'scope_proof':json.loads(scope_frozen),'scope_proof_sha256':scope_sha} if scope_mode else {})})
    ok=await invoke(confirm_support,(proof,),now,'SUPPORT');await guard()
    if ok is not True:return await out('UNKNOWN','host_support_confirmation_absent')
    l=await stage('L',('id','lane','evidence'));lane=_enum(l['lane'],('KEEP_DURABLE','RECENT','DROP','UNKNOWN'));lr=refs(l['evidence'],lane=='UNKNOWN')
    if lane=='DROP':return await out('DROP','lane')
    if lane=='UNKNOWN':return await out('UNKNOWN','lane_unknown')
    require(candidate_refs<=lr,'incomplete_lane_evidence')
    if actuality=='planned' and lane=='KEEP_DURABLE':return await out('UNKNOWN','planned_not_durable')
    if lane!='KEEP_DURABLE':return await out('REVIEW_REQUIRED','typed_recent_not_supported',lane=lane)
    # Only now ask a separate type/condition qualifier. The A proposal has
    # never carried a trusted type, and S/L cannot silently manufacture one.
    if actuality!='standing':return await out('REVIEW_REQUIRED','standing_actuality_unverified',lane=lane)
    q,raw=await stage('QUALIFY',('id','kind','qualifier','refs'),return_raw=True)
    kind=_enum(q['kind'],('standing_statement','standing_policy','other','unknown'))
    qualifier=_enum(q['qualifier'],('purpose','restriction','unknown'))
    if kind not in ('standing_statement','standing_policy') or qualifier=='unknown':
        return await out('REVIEW_REQUIRED','qualification_unresolved',lane=lane)
    if qualifier!=relation:return await out('REVIEW_REQUIRED','qualification_relation_conflict',lane=lane)
    require(refs(q['refs'])==candidate_refs and q['refs']==cand['refs'],'typed_candidate_address_mismatch')
    await guard()
    result=await qualify_compile(cand,raw)
    require(result.get('write_authorized') is False and result.get('semantic_relation_verified') is False,'invalid_typed_authority')
    return await out('REVIEW_REQUIRED','typed_review_only',lane=lane,typed_review=result,qualification_output_sha256=T.digest(raw))
