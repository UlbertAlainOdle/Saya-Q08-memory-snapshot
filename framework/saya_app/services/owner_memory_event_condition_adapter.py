"""Isolated native EVENT_GRAPH settled-stage adapter. No writes or dispatch.

Only the authenticated host may call this with its process-private settled
receipt after actual same-nonce mark_running/settle and raw-hash verification.
Model/client fields are not receipts; this module cannot issue one.
"""
from dataclasses import asdict
import json,re
from . import owner_memory_event_condition_review as V
from . import owner_memory_typed_review as T

FIELDS=('nonce','stage','binding_sha','candidate_sha','trace_sha','wire_sha','template_sha',
        'issued','expires','plan_sha','artifact_sha','raw_sha','settled_at','phase')
def need(ok,reason):
    if not ok:raise ValueError(reason)
def strict(value,keys):
    need(type(value) is dict and set(value)==set(keys),'event_stage_receipt_shape')
def pairs(items):
    out={}
    for key,value in items:
        need(key not in out,'event_graph_duplicate_json_key')
        out[key]=value
    return out
def constant(_):
    raise ValueError('event_graph_nonfinite_json')
def hexsha(value):
    return type(value) is str and re.fullmatch('[a-f0-9]{64}',value) is not None

def compile_settled_event_review(*,current,binding,guard,raw,stage_receipt,verify_settled):
    """Validate process-private stage receipt and native source before/after review.
    This trusts ONLY the host-provided actual settled metadata; no receipt is
    cryptographically self-authorized here and no public caller may invoke it.
    """
    need(type(raw) is str and 1<=len(raw)<=24000,'event_graph_raw_size')
    strict(stage_receipt,FIELDS)
    receipt_bytes=T.canonical(stage_receipt);r=json.loads(receipt_bytes)
    need(r['stage']=='EVENT_GRAPH' and r['phase']=='settled' and r['candidate_sha']=='pre-candidate' and r['trace_sha']==T.digest(T.canonical([])),'event_stage_identity')
    need(type(r['nonce']) is str and re.fullmatch('[a-f0-9]{32}',r['nonce']) is not None,'event_stage_nonce')
    need(all(hexsha(r[k]) for k in ('binding_sha','trace_sha','wire_sha','template_sha','plan_sha','artifact_sha','raw_sha')),'event_stage_hashes')
    need(r['raw_sha']==T.digest(raw),'event_stage_raw_mismatch')
    c,g,check=V.binding_check(current,binding,guard)
    bsha=T.digest(T.canonical(asdict(g)))
    need(r['binding_sha']==bsha,'event_stage_binding_mismatch')
    need(all(T.finite(r[k]) for k in ('issued','expires','settled_at')),'event_stage_nonfinite_time')
    need(g.received<=r['issued']<=r['settled_at']<r['expires']<=min(r['issued']+120,g.review_deadline,g.retention_deadline,c.usable_until,c.reference_until),'event_stage_lease_time')
    def live():
        need(callable(verify_settled) and verify_settled(stage_receipt) is True,'event_stage_not_host_verified')
        now=check()
        need(T.canonical(stage_receipt)==receipt_bytes,'event_stage_receipt_changed')
        need(r['settled_at']<=now<r['expires'],'event_stage_expired')
        return now
    live()
    packet=json.loads(raw,object_pairs_hook=pairs,parse_constant=constant)
    need(type(packet) is dict,'event_graph_packet_shape')
    # The graph itself remains an unverified suggestion. Native source checks
    # carry the same trusted guard; no GroupMeaning/confirmation/write path.
    review=V.compile_event_condition_review(current=current,binding=binding,guard=guard,proposal=packet)
    live()
    need(type(review) is dict and review.get('status')=='REVIEW_REQUIRED' and review.get('write_authorized') is False and review.get('semantic_relation_verified') is False and review.get('confirmation_supported') is False,'event_review_authority')
    receipt_sha=T.digest(receipt_bytes)
    settled={'schema':'typed-event-condition-settled-review-v1','stage_receipt_sha256':receipt_sha,
             'stage':'EVENT_GRAPH','source_sha256':g.digest,'binding_sha256':bsha,
             'raw_sha256':r['raw_sha'],'review_envelope_sha256':review.get('review_envelope_sha256'),
             'packet_sha256':review.get('packet_sha256'),'relation_state':'UNVERIFIED',
             'write_authorized':False,'confirmation_supported':False}
    encoded=T.canonical(settled)
    # Outer proof binds actual stage, raw and graph packet without duplicating text.
    return {**review,'stage_receipt_sha256':receipt_sha,'settled_review_envelope_json':encoded,
            'settled_review_envelope_sha256':T.digest(encoded)}
