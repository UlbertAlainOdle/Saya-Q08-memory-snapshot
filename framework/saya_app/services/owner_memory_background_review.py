'''Synthetic Web background review only; no commit/confirmation consumer.'''
from dataclasses import dataclass,asdict
import json,re
from . import owner_memory_typed_review as T
from .owner_memory_typed_review import require,canonical,digest,finite
from . import owner_memory_frames as F, owner_memory_a_routes as A, owner_memory as O, owner_memory_groups as G, owner_memory_mixed as M, owner_memory_scope_links as L

@dataclass(frozen=True)
class BackgroundBinding:
    channel:str;subject:str;session:str;message:str;digest:str;epoch:str
    floor:float;history_floor:float;received:float;memory_use_epoch:str
    source_version:str;permission_version:str;delivery_sha:str
    admitted_window:str;review_deadline:float;retention_deadline:float
    opt_in_nonce:str

def compile_background(*, current,binding,guard,typed_proposal):
    require(type(current) is G.VerifiedSource and type(binding) is BackgroundBinding,'background_binding_type')
    source_bytes=canonical(asdict(current));binding_bytes=canonical(asdict(binding))
    packet_bytes=canonical(typed_proposal);packet=json.loads(packet_bytes)
    c=G.VerifiedSource(**json.loads(source_bytes));g=BackgroundBinding(**json.loads(binding_bytes))
    def check_both():
        require(canonical(typed_proposal)==packet_bytes and canonical(asdict(current))==source_bytes and canonical(asdict(binding))==binding_bytes,'background_packet_changed')
        actual_current,actual_binding,now=guard()
        require(type(actual_current) is G.VerifiedSource and type(actual_binding) is BackgroundBinding and actual_current==c and actual_binding==g,'background_source_changed')
        require(all(finite(x) for x in (now,g.received,g.floor,g.history_floor,g.review_deadline,g.retention_deadline,c.usable_until,c.reference_until)) and g.channel=='web' and g.subject and g.session and g.message==c.message and g.digest==digest(c.text) and c.observed_at==g.received and c.prior_user is False and max(g.floor,g.history_floor)<g.received<=now<min(g.review_deadline,g.retention_deadline,c.usable_until,c.reference_until) and g.review_deadline<=g.received+900,'background_authority_expired')
        require(canonical(typed_proposal)==packet_bytes and canonical(asdict(current))==source_bytes and canonical(asdict(binding))==binding_bytes,'background_packet_changed')
        return now
    now=check_both()
    text=c.text;source=A.Source(text,O.value_source_allowed)
    if O._QUOTED.search(text) or re.search(r'["“”‘’「」『』]',text) or M._ATTRIBUTED_TEXT.search(text) or M._REPORTED_PERSON.search(text):
        return T.pending('whole_source_quotation_or_attribution')
    if type(packet) is not dict or packet.get('kind') not in ('standing_statement','standing_policy'):
        return T.pending('explicit_name_or_kind')
    groups=F.envelope(source)
    if len(groups)!=1 or len(groups[0])!=2:return T.pending('cross_frame_or_scope_complexity')
    ids=groups[0]
    if any(A._mode(source.quote(source.address(i))) for i in ids) or any(i in L.activation_refs(source) for i in ids):
        return T.pending('existing_effect_or_activation_guard')
    a=packet.get('addresses');require(type(a) is list and len(a)==2 and all(type(r) is dict for r in a),'typed_address_shape')
    if [r.get('role') for r in a] not in (['primary','purpose'],['primary','restriction']):return T.pending('complex_relation')
    lo,hi,raw,evidence=T._validate_packet(source,ids,packet,c,now,g.floor,g.subject,g.session)
    check_both()
    envelope={'schema':'typed-background-source-review-v1','packet':packet,'source_sha256':g.digest,
              'binding_sha256':digest(canonical(asdict(g))),'source_span':[lo,hi],'exact_source_text':raw,
              'evidence':[{'start':e.start,'end':e.end,'quote':e.quote,'role':e.role} for e in evidence],
              'relation_state':'UNVERIFIED','write_authorized':False,'confirmation_supported':False}
    encoded=canonical(envelope)
    return {'status':'REVIEW_REQUIRED','why':'semantic_edges_unverified','structural_shape_valid':True,
            'semantic_relation_verified':False,'write_authorized':False,'review_envelope_json':encoded,
            'review_envelope_sha256':digest(encoded),'packet_sha256':digest(packet_bytes)}
