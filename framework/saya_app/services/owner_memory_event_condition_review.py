"""Independent native event/condition review-only representation.
No GroupMeaning, database, persistence, model, host or write authority.
"""
from dataclasses import asdict
import json,re
from . import owner_memory_background_review as B
from . import owner_memory_typed_review as T
from . import owner_memory_a_routes as A,owner_memory_frames as F,owner_memory as O,owner_memory_groups as G,owner_memory_mixed as M
canonical,digest,finite=T.canonical,T.digest,T.finite
KINDS={'event_frame','standing_policy'}
NODE_KINDS={'context','event','action','result','rule','restriction','condition','exception'}
ACTORS={'owner','other','group','unknown','not_applicable'}
ACTUAL={'occurred','standing','planned','hypothetical','reported','unknown','not_applicable'}
CONDITION={'present','not_applicable','unknown'}
# Direction explicit and typed. All semantic links remain proposed.
EDGES={
 'context_of':({'context'},{'event','action','rule'}),
 'action_related_to':({'action'},{'event'}),
 'causes':({'event','action'},{'event','result'}),
 'enables':({'action'},{'result'}),
 'result_of':({'result'},{'event','action'}),
 'followed_by_rule':({'rule'},{'event'}),
 'restricts':({'restriction'},{'rule','action'}),
 'condition_of':({'condition'},{'rule','action','restriction'}),
 'exception_to':({'exception'},{'restriction','condition'}),
 'superseded_context_of':({'context'},{'rule'}),
}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def strict(d,keys):need(type(d) is dict and set(d)==set(keys),'invalid_shape')
def enum(v,opts):need(type(v) is str and v in opts,'invalid_enum')
def pending(reason):return {'status':'REVIEW_REQUIRED','why':reason,'semantic_relation_verified':False,'write_authorized':False,'authority':'none','confirmation_supported':False,'task_binding':None}
def binding_check(current,binding,guard):
    need(type(current) is G.VerifiedSource and type(binding) is B.BackgroundBinding,'native_binding_type')
    sb=canonical(asdict(current));gb=canonical(asdict(binding))
    c=G.VerifiedSource(**json.loads(sb));g=B.BackgroundBinding(**json.loads(gb))
    def check():
        need(canonical(asdict(current))==sb and canonical(asdict(binding))==gb,'binding_changed')
        live_c,live_g,now=guard()
        need(type(live_c) is G.VerifiedSource and type(live_g) is B.BackgroundBinding and canonical(asdict(live_c))==sb and canonical(asdict(live_g))==gb,'source_or_grant_changed')
        need(all(finite(x) for x in (now,g.received,g.floor,g.history_floor,g.review_deadline,g.retention_deadline,c.usable_until,c.reference_until)) and g.channel=='web' and g.subject and g.session and g.message==c.message and g.digest==digest(c.text) and c.observed_at==g.received and c.prior_user is False and max(g.floor,g.history_floor)<g.received<=now<min(g.review_deadline,g.retention_deadline,c.usable_until,c.reference_until) and g.review_deadline<=g.received+900,'background_authority_expired')
        need(all(type(x) is str and bool(x.strip()) for x in (g.epoch,g.memory_use_epoch,g.source_version,g.permission_version,g.delivery_sha,g.admitted_window,g.opt_in_nonce)),'missing_native_binding')
        need(canonical(asdict(current))==sb and canonical(asdict(binding))==gb,'binding_changed')
        return now
    return c,g,check
def _refs(v,source):
    need(type(v) is list and 1<=len(v)<=12 and all(type(i) is int and i in source.segments for i in v) and v==sorted(set(v)),'invalid_or_duplicate_reference')
    return set(v)
def _graph(packet,source):
    strict(packet,('kind','root','nodes','links'));enum(packet['kind'],KINDS)
    nodes=packet['nodes'];links=packet['links']
    need(type(nodes) is list and 2<=len(nodes)<=10 and type(links) is list and 1<=len(links)<=16,'graph_limit')
    by={};used=set()
    for n in nodes:
        strict(n,('id','kind','refs','actor_hint','actuality_hint','condition_hint'))
        i=n['id'];need(type(i) is str and re.fullmatch(r'n[1-9][0-9]?',i) is not None and i not in by,'node_id')
        enum(n['kind'],NODE_KINDS);enum(n['actor_hint'],ACTORS);enum(n['actuality_hint'],ACTUAL);enum(n['condition_hint'],CONDITION)
        used.update(_refs(n['refs'],source));by[i]=n
    root=packet['root'];need(type(root) is str and root in by,'root')
    need(by[root]['kind']==('event' if packet['kind']=='event_frame' else 'rule'),'root_kind')
    seen=set();adj={i:[] for i in by};und={i:set() for i in by}
    for edge in links:
        strict(edge,('from','to','kind','refs'))
        i,j,k=edge['from'],edge['to'],edge['kind']
        need(type(i) is str and type(j) is str and i in by and j in by and i!=j and type(k) is str and k in EDGES and (i,j,k) not in seen,'edge_identity')
        seen.add((i,j,k));a,b=EDGES[k];need(by[i]['kind'] in a and by[j]['kind'] in b,'edge_role_pair')
        er=_refs(edge['refs'],source);need(set(by[i]['refs'])|set(by[j]['refs'])<=er,'missing_link_endpoint_evidence')
        used.update(er);adj[i].append(j);und[i].add(j);und[j].add(i)
    # Every nonroot is connected. Direction must be acyclic, but topology is not semantics.
    todo=[root];visited=set()
    while todo:
        i=todo.pop()
        if i not in visited:visited.add(i);todo.extend(und[i]-visited)
    need(visited==set(by),'disconnected_node')
    visiting=set();done=set()
    def visit(i):
        need(i not in visiting,'cyclic_dependency')
        if i in done:return
        visiting.add(i)
        for j in adj[i]:visit(j)
        visiting.remove(i);done.add(i)
    for i in by:visit(i)
    for i,n in by.items():
        if n['kind']=='exception':need(any(e['from']==i and e['kind']=='exception_to' for e in links),'unlinked_exception')
        if n['kind']=='condition':need(any(e['from']==i and e['kind']=='condition_of' for e in links),'unlinked_condition')
        if n['kind']=='restriction':need(any(e['from']==i and e['kind']=='restricts' for e in links),'unlinked_restriction')
    return used,by
def compile_event_condition_review(*,current,binding,guard,proposal):
    payload=canonical(proposal);packet=json.loads(payload)
    c,g,check=binding_check(current,binding,guard)
    def live():
        need(canonical(proposal)==payload,'proposal_changed')
        now=check()
        need(canonical(proposal)==payload,'proposal_changed')
        return now
    live()
    text=c.text
    need(type(text) is str and 1<=len(text)<=1200 and O.value_source_allowed(text),'unsafe_source')
    source=A.Source(text,O.value_source_allowed)
    need(1<=len(source.segments)<=20,'source_count')
    if O._QUOTED.search(text) or re.search(r'["“”‘’「」『』]',text) or M._ATTRIBUTED_TEXT.search(text) or M._REPORTED_PERSON.search(text):
        live();return pending('whole_source_quotation_or_attribution')
    used,by=_graph(packet,source)
    # Use actual source address/quote and consume each selected span once;
    # multiple graph purposes may point to the same exact address.
    addresses=[]
    for i in sorted(used):
        r=source.address(i);q=source.quote(r)
        if not F.eligible(source,r):
            live();return pending('existing_source_owner_or_uncertainty_gate')
        source.consume(r,'assertion')
        need(text[r.start:r.end]==q and len(q)>0,'native_quote_mismatch')
        addresses.append({'at':i,'start':r.start,'end':r.end,'quote':q})
    # Unselected source may be necessary context; it is not classified skipped.
    unused=[i for i in source.segments if i not in used]
    live()
    env={'schema':'typed-event-condition-source-review-v1','packet':packet,
         'source_sha256':g.digest,'binding_sha256':digest(canonical(asdict(g))),
         'addresses':addresses,'unassessed_source_refs':unused,
         'completeness_state':'UNVERIFIED','node_semantics_state':'UNVERIFIED',
         'relation_state':'UNVERIFIED','write_authorized':False,'confirmation_supported':False}
    encoded=canonical(env)
    return {**pending('typed_graph_semantics_unverified'),'structural_shape_valid':True,
            'review_envelope_json':encoded,'review_envelope_sha256':digest(encoded),'packet_sha256':digest(payload)}
def review_shape(review_packet,report):
    """Validate bound independent review report shape only; no semantic authority."""
    need(review_packet.get('status')=='REVIEW_REQUIRED' and review_packet.get('write_authorized') is False,'not_review_packet')
    raw=review_packet['review_envelope_json'];need(digest(raw)==review_packet['review_envelope_sha256'],'review_packet_tampered')
    e=json.loads(raw);need(canonical(e)==raw and e['schema']=='typed-event-condition-source-review-v1' and e['write_authorized'] is False and e['relation_state']=='UNVERIFIED','invalid_review_packet')
    strict(report,('envelope_sha256','nodes','links'))
    need(report['envelope_sha256']==digest(raw),'report_binding')
    p=e['packet'];nodes=report['nodes'];links=report['links'];need(type(nodes) is list and type(links) is list and len(nodes)==len(p['nodes']) and len(links)==len(p['links']),'review_coverage')
    any_unconfirmed=False
    for r,n in zip(nodes,p['nodes']):
        strict(r,('id','support','actor','actuality','conditions','refs'))
        need(r['id']==n['id'] and r['refs']==n['refs'],'review_node_binding')
        enum(r['support'],{'ENTAILED','CONTRADICTED','INSUFFICIENT'})
        enum(r['actor'],ACTORS);enum(r['actuality'],ACTUAL);enum(r['conditions'],{'PRESERVED','MISSING','UNCLEAR','NOT_APPLICABLE'})
        if r['support']!='ENTAILED' or r['actor']!=n['actor_hint'] or r['actor']=='unknown' or r['actuality']!=n['actuality_hint'] or r['actuality']=='unknown' or r['conditions'] in ('MISSING','UNCLEAR'):any_unconfirmed=True
    for r,l in zip(links,p['links']):
        strict(r,('from','to','kind','refs','support'))
        need({k:r[k] for k in ('from','to','kind','refs')}==l,'review_edge_binding')
        enum(r['support'],{'ENTAILED','CONTRADICTED','INSUFFICIENT'})
        if r['support']!='ENTAILED':any_unconfirmed=True
    # Even all match is merely reviewer-reported. No authenticated review service.
    return pending('reported_semantic_disagreement_or_uncertainty' if any_unconfirmed else 'reviewer_authority_unverified')
