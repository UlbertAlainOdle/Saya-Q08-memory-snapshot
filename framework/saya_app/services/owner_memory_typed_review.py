"""Isolated typed source-review boundary. No persistence or write authorization."""
import json,hashlib,math,re
from dataclasses import dataclass,asdict
from . import owner_memory_frames as F, owner_memory_a_routes as A, owner_memory as O, owner_memory_groups as G, owner_memory_mixed as M, owner_memory_scope_links as L

def require(v,msg):
    if not v:raise ValueError(msg)
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(x.encode('utf8')).hexdigest()
def finite(x):return type(x) in (int,float) and math.isfinite(x)
@dataclass(frozen=True)
class Grant:
    channel:str;subject:str;session:str;message:str;digest:str;epoch:str
    floor:float;history_floor:float;received:float;memory_use_epoch:str
    bot_id:str|None=None
    window:str=''
    source_version:str=''
    permission_version:str=''

def snapshot(*,current,grant,get_live_grant,authorized,clock):
    require(type(current) is G.VerifiedSource and type(grant) is Grant,'invalid_binding_type')
    source_bytes=canonical(asdict(current));grant_bytes=canonical(asdict(grant))
    c=G.VerifiedSource(**json.loads(source_bytes));g=Grant(**json.loads(grant_bytes))
    def check():
        require(canonical(asdict(current))==source_bytes and canonical(asdict(grant))==grant_bytes,'source_binding_changed')
        before=clock()
        require(all(finite(x) for x in (before,g.floor,g.history_floor,g.received,c.observed_at,c.usable_until,c.reference_until)),'invalid_nonfinite_source_clock')
        require(authorized() is True,'host_authority_denied')
        live=get_live_grant();require(type(live) is Grant and canonical(asdict(live))==grant_bytes,'host_binding_changed')
        now=clock()
        require(finite(now) and now>=before,'invalid_post_callback_clock')
        require(canonical(asdict(current))==source_bytes and canonical(asdict(grant))==grant_bytes,'source_binding_changed')
        require(g.channel=='web' and g.bot_id is None,'QQ_or_channel_not_verified')
        require(all(type(x) is str and bool(x.strip()) for x in (g.subject,g.session,g.message,g.epoch,g.memory_use_epoch,g.window,g.source_version,g.permission_version)),'host_binding_missing')
        require(g.message==c.message and g.digest==digest(c.text) and g.received==c.observed_at,'source_binding_mismatch')
        require(type(c.prior_user) is bool and not c.prior_user and g.floor<g.received<=now and g.history_floor<g.received and now-g.received<120 and now<c.usable_until and now<c.reference_until,'expired_or_noncurrent_source')
        return now
    return c,g,check
def pending(reason):return {'status':'REVIEW_REQUIRED','why':reason,'write_authorized':False,'semantic_relation_verified':False}
def _validate_packet(source,ids,packet,current,now,floor,subject,session):
    require(type(packet) is dict and set(packet)=={'kind','addresses','links'},'typed_shape')
    require(packet['kind'] in ('standing_statement','standing_policy'),'typed_kind')
    require(ids in F.envelope(source) and len(ids)==2,'complete_frame_required')
    rows=packet['addresses'];require(type(rows) is list and len(rows)==2,'complete_frame_required')
    by={}
    for i,row in zip(ids,rows):
        require(type(row) is dict and set(row)=={'at','quote','role'} and type(row['at']) is int and row['at']==i,'exact_order_address')
        a=source.address(i)
        require(type(row['quote']) is str and row['quote']==source.quote(a),'exact_source_quote')
        require(row['role'] in ('primary','purpose','restriction'),'role')
        require(F.eligible(source,a) and not F.finite(row['quote']) and not M.finite_step(source,a),'existing_owner_or_time_gate')
        by[i]=row['role']
    require(list(by.values()) in (['primary','purpose'],['primary','restriction']),'role_order')
    links=packet['links'];require(type(links) is list and len(links)==1,'unlinked_qualifier')
    e=links[0];require(type(e) is dict and set(e)=={'from','to','kind'} and type(e['from']) is int and type(e['to']) is int,'edge_shape')
    require(e['from']==ids[1] and e['to']==ids[0] and e['kind']=={'purpose':'purpose_of','restriction':'restriction_of'}[by[ids[1]]],'edge_role_or_scope')
    lo,hi=source.address(ids[0]).start,source.address(ids[1]).end
    raw=source.text[lo:hi];require(2<=len(raw)<=320 and O.value_source_allowed(raw),'unsafe_source')
    whole=G.GroupMeaning('procedure','assertion','用户原话：'+raw,raw[:80],(G.EvidenceSpan(current,lo,hi,'assertion'),))
    require(len(list(G._validated_meanings('web',subject,session,current,(),(whole,),now,floor,O.value_source_allowed)))==1,'whole_evidence_validation')
    evidence=tuple(G.EvidenceSpan(current,*source.address(i).span,'assertion') for i in ids)
    meaning=G.GroupMeaning('procedure','assertion','用户原话：'+raw,raw[:80],evidence)
    require(len(list(G._validated_meanings('web',subject,session,current,(),(meaning,),now,floor,O.value_source_allowed)))==1,'evidence_validation')
    return lo,hi,raw,evidence

def compile_for_review(*,current,grant,get_live_grant,authorized,clock,typed_proposal):
    packet_bytes=canonical(typed_proposal);packet=json.loads(packet_bytes)
    c,g,check=snapshot(current=current,grant=grant,get_live_grant=get_live_grant,authorized=authorized,clock=clock)
    def check_both():
        require(canonical(typed_proposal)==packet_bytes,'proposal_changed_during_review')
        now=check()
        require(canonical(typed_proposal)==packet_bytes,'proposal_changed_during_review')
        return now
    now=check_both()
    text=c.text;source=A.Source(text,O.value_source_allowed)
    if O._QUOTED.search(text) or re.search(r'["“”‘’「」『』]',text) or M._ATTRIBUTED_TEXT.search(text) or M._REPORTED_PERSON.search(text):
        return pending('whole_source_quotation_or_attribution')
    if type(packet) is not dict or packet.get('kind') not in ('standing_statement','standing_policy'):
        return pending('explicit_name_or_kind')
    groups=F.envelope(source)
    if len(groups)!=1 or len(groups[0])!=2:return pending('cross_frame_or_scope_complexity')
    ids=groups[0]
    if any(A._mode(source.quote(source.address(i))) for i in ids) or any(i in L.activation_refs(source) for i in ids):
        return pending('existing_effect_or_activation_guard')
    a=packet.get('addresses');require(type(a) is list and len(a)==2 and all(type(r) is dict for r in a),'typed_address_shape')
    if [r.get('role') for r in a] not in (['primary','purpose'],['primary','restriction']):return pending('complex_relation')
    lo,hi,raw,evidence=_validate_packet(source,ids,packet,c,now,g.floor,g.subject,g.session)
    check_both()
    envelope={'schema':'typed-claim-source-review-v3','packet':packet,'source_sha256':g.digest,
              'binding_sha256':digest(canonical(asdict(g))),'source_span':[lo,hi],'exact_source_text':raw,
              'evidence':[{'start':e.start,'end':e.end,'quote':e.quote,'role':e.role} for e in evidence],
              'relation_state':'UNVERIFIED','write_authorized':False}
    encoded=canonical(envelope)
    return {'status':'REVIEW_REQUIRED','why':'semantic_edges_unverified','structural_shape_valid':True,
            'semantic_relation_verified':False,'write_authorized':False,'review_envelope_json':encoded,
            'review_envelope_sha256':digest(encoded),'packet_sha256':digest(packet_bytes)}
def review_shape(review_packet,verdict):
    require(review_packet['status']=='REVIEW_REQUIRED' and review_packet['write_authorized'] is False,'not_review_packet')
    raw=review_packet['review_envelope_json'];require(digest(raw)==review_packet['review_envelope_sha256'],'review_packet_tampered')
    env=json.loads(raw);require(canonical(env)==raw and env['relation_state']=='UNVERIFIED' and env['write_authorized'] is False,'noncanonical_review_packet')
    require(type(verdict) is dict and set(verdict)=={'envelope_sha256','relation','edges'} and verdict['envelope_sha256']==digest(raw),'verdict_binding')
    require(verdict['relation'] in ('MATCH','MISMATCH','UNCERTAIN'),'verdict_kind')
    if verdict['relation']!='MATCH' or canonical(verdict['edges'])!=canonical(env['packet']['links']):return pending('semantic_relation_not_matched')
    return pending('reviewer_authority_unverified')
