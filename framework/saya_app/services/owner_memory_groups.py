"""Commit independently revisable meanings backed by one verified dialogue turn."""

from dataclasses import dataclass
from hashlib import sha256
import json
from sqlite3 import Error as SQLiteError

from .chat_time_context import parse_time
from .memory_origin import ingress
from .memory_v4.continuity import compute_forget_guards, has_forget_guard
from .memory_v4.models import MemoryEvidence, MemoryItemV4
from .memory_versions import MemoryVersionConflict
from .owner_memory_sources import remember_source
from .qq_tasks import checkpoint_current

SCOPE = 'saya-owner-shared'
MAX_GROUP_ITEMS = 12
ROLE_TYPES = {
    'assertion': 'user_message',
    'corroboration': 'user_message',
    'endorsement': 'user_message',
    'uptake': 'user_message',
    'observation': 'assistant_reply',
    'proposal': 'assistant_reply',
}
MEANING_ROLES = {
    'assertion': {'assertion'},
    'endorsed_observation': {'observation', 'endorsement'},
    'adopted_decision': {'proposal', 'uptake'},
}


@dataclass(frozen=True)
class VerifiedSource:
    message: str
    text: str
    observed_at: float
    usable_until: float
    reference_until: float
    prior_user: bool = False


@dataclass(frozen=True)
class EvidenceSpan:
    source: VerifiedSource
    start: int
    end: int
    role: str

    @property
    def quote(self):
        return self.source.text[self.start:self.end]


@dataclass(frozen=True)
class GroupMeaning:
    kind: str
    attitude: str
    statement: str
    topic: str
    evidence: tuple[EvidenceSpan, ...]
    endorsement_scope: str = ''
    unit_v1: dict | None = None
    typed_claim_v2: str | None = None
    typed_auto_v1: str | None = None


@dataclass(frozen=True)
class GroupCommit:
    items: tuple[tuple[str, int], ...]
    replayed: bool
    context_ready: bool
    complete: bool


def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def source_id(channel, subject, session, message):
    # Preserve the existing OwnerMemory source identity, including its JSON encoding.
    return sha256(json.dumps([channel, subject, session, message]).encode()).hexdigest()


def _validated_meanings(channel, subject, session, current, prior_sources, meanings, now, floor, allowed_text):
    if not 1 <= len(meanings) <= MAX_GROUP_ITEMS:
        raise ValueError('unsupported_group_size')
    verified = {(source.message, source.prior_user): source for source in prior_sources}
    if len(verified) != len(prior_sources) or any(message == current.message for message, _ in verified):
        raise ValueError('ambiguous_group_source')
    anchors = set()
    for meaning in meanings:
        if meaning.typed_claim_v2 is not None:
            _validate_typed_claim(meaning,current)
        if meaning.typed_auto_v1 is not None:
            from .owner_memory_automatic_evidence import meaning_metadata
            meaning_metadata(meaning,current)
        expected_roles = MEANING_ROLES.get(meaning.attitude)
        roles = {span.role for span in meaning.evidence}
        corroborated = meaning.attitude == 'endorsed_observation' and 'corroboration' in roles
        if corroborated:
            roles.remove('corroboration')
        if not expected_roles or roles != expected_roles:
            raise ValueError('unverified_attitude')
        if meaning.attitude == 'endorsed_observation' and meaning.endorsement_scope not in {'whole', 'partial'}:
            raise ValueError('unverified_endorsement_scope')
        if not meaning.statement.strip() or len(meaning.statement) > 480 or not allowed_text(meaning.statement):
            raise ValueError('invalid_group_statement')
        if len(meaning.topic) > 80 or meaning.topic and not allowed_text(meaning.topic):
            raise ValueError('invalid_group_topic')
        distinct = set()
        support_anchors = set()
        for span in meaning.evidence:
            proof = span.source
            corroboration = span.role == 'corroboration'
            current_user = ROLE_TYPES[span.role] == 'user_message' and not corroboration
            if current_user != (proof == current) or corroboration != proof.prior_user:
                raise ValueError('unverified_dialogue_role')
            if not current_user and verified.get((proof.message, corroboration)) != proof:
                raise ValueError('unknown_delivered_source')
            if corroboration and not any(other.role == 'observation' and other.source.message == proof.message
                                        and proof.observed_at <= other.source.observed_at for other in meaning.evidence):
                raise ValueError('unpaired_corroboration')
            # QQ ingress timestamps are whole seconds. The broker has already
            # resolved the delivered predecessor in this verified conversation.
            same_qq_second = channel == 'qq' and int(proof.observed_at) == int(current.observed_at)
            if not current_user and (proof.message == current.message
                                     or proof.observed_at > current.observed_at and not same_qq_second):
                raise ValueError('invalid_reply_order')
            if not (floor < proof.observed_at <= now
                    and now < min(proof.usable_until, proof.reference_until)):
                raise ValueError('expired_group_source')
            if not 0 <= span.start < span.end <= len(proof.text) or not span.quote.strip():
                raise ValueError('invalid_group_span')
            if len(span.quote) > 320 or not allowed_text(span.quote):
                raise ValueError('unsafe_group_evidence')
            anchor = (source_id(channel, subject, session, proof.message), span.start, span.end)
            distinct.add((*anchor, span.role))
            if span.role in {'assertion', 'observation', 'proposal'}:
                support_anchors.add(anchor)
        if len(distinct) != len(meaning.evidence):
            raise ValueError('duplicate_group_evidence')
        anchors_key = tuple(sorted(support_anchors))
        if anchors_key in anchors:
            raise ValueError('ambiguous_group_identity')
        anchors.add(anchors_key)
        yield meaning, anchors_key


def _canon(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)

def _sha(x):
    return sha256(x.encode()).hexdigest()

def _hash(x):
    return type(x) is str and len(x)==64 and all(c in '0123456789abcdef' for c in x)

@dataclass(frozen=True)
class TypedConfirmation:
    # Internal, ephemeral server-side confirmation input. Never construct from model.
    review_json: str
    grant_json: str
    candidate_sha: str
    trace_json: str
    token_sha: str

def typed_confirmation_metadata(confirmation,current,channel,subject,session):
    if type(confirmation) is not TypedConfirmation:
        raise ValueError('typed_confirmation_required')
    env=json.loads(confirmation.review_json);grant=json.loads(confirmation.grant_json);trace=json.loads(confirmation.trace_json)
    if _canon(env)!=confirmation.review_json or _canon(grant)!=confirmation.grant_json or _canon(trace)!=confirmation.trace_json:
        raise ValueError('typed_confirmation_noncanonical')
    source_sha=_sha(current.text)
    if channel!='web' or grant.get('channel')!=channel or grant.get('subject')!=subject or grant.get('session')!=session or grant.get('message')!=current.message or grant.get('digest')!=source_sha or grant.get('received')!=current.observed_at or grant.get('bot_id') is not None:
        raise ValueError('typed_confirmation_source_binding')
    if not all(_hash(grant.get(k)) for k in ('window','source_version')) or not all(type(grant.get(k)) is str and grant[k] for k in ('epoch','memory_use_epoch','permission_version')) or not _hash(confirmation.candidate_sha) or not _hash(confirmation.token_sha):
        raise ValueError('typed_confirmation_binding')
    if env.get('schema')!='typed-claim-source-review-v3' or env.get('source_sha256')!=source_sha or env.get('binding_sha256')!=_sha(confirmation.grant_json) or env.get('relation_state')!='UNVERIFIED' or env.get('write_authorized') is not False:
        raise ValueError('typed_confirmation_review_binding')
    if not isinstance(trace,list) or [r.get('stage') for r in trace]!=['I','S','L'] or any(r.get('candidate_sha256')!=confirmation.candidate_sha or r.get('source_binding_sha256')!=_sha(_canon({'grant':confirmation.grant_json,'source_sha256':source_sha})) or r.get('previous_sha256')!=_sha(_canon(trace[:i])) or not _hash(r.get('output_sha256')) for i,r in enumerate(trace)):
        raise ValueError('typed_confirmation_trace')
    packet=env['packet'];roles=[r['role'] for r in packet['addresses']]
    if packet.get('kind') not in ('standing_statement','standing_policy') or roles not in (['primary','purpose'],['primary','restriction']) or packet['links']!=[{'from':2,'to':1,'kind':roles[1]+'_of'}]:
        raise ValueError('typed_confirmation_graph')
    evidence=env['evidence']
    if len(evidence)!=2 or len(packet['addresses'])!=2:
        raise ValueError('typed_confirmation_evidence')
    for i,(e,addr) in enumerate(zip(evidence,packet['addresses']),1):
        if addr['at']!=i or e['role']!='assertion' or type(e['start']) is not int or type(e['end']) is not int or not 0<=e['start']<e['end']<=len(current.text) or current.text[e['start']:e['end']]!=e['quote'] or e['quote']!=addr['quote']:
            raise ValueError('typed_confirmation_exact_span')
    if env['source_span']!=[evidence[0]['start'],evidence[1]['end']] or env['exact_source_text']!=current.text[slice(*env['source_span'])]:
        raise ValueError('typed_confirmation_whole_source')
    return {'version':2,'non_executable':True,'approval_kind':'explicit_web_owner_confirmation',
      'approval_sha':confirmation.token_sha,'review_sha':_sha(confirmation.review_json),'packet_sha':_sha(_canon(packet)),
      'candidate_sha':confirmation.candidate_sha,'trace_sha':_sha(confirmation.trace_json),'grant_sha':_sha(confirmation.grant_json),
      'source_sha':source_sha,'source_version':grant['source_version'],'source_id':source_id(channel,subject,session,current.message),'scope':SCOPE,
      'roles':roles,'relation':packet['links'][0],
      'evidence_spans':[{'start':e['start'],'end':e['end'],'quote_sha':_sha(e['quote'])} for e in evidence]}

def _validate_typed_claim(meaning,current):
    # Non-executable metadata; the full confirmation is validated separately in persist_group.
    try:
        row=json.loads(meaning.typed_claim_v2)
        if _canon(row)!=meaning.typed_claim_v2 or type(row['version']) is not int or row['version']!=2 or row['non_executable'] is not True or row['approval_kind']!='explicit_web_owner_confirmation' or row['scope']!=SCOPE:
            raise ValueError('typed_claim_metadata')
        if not all(_hash(row[k]) for k in ('approval_sha','review_sha','packet_sha','candidate_sha','trace_sha','grant_sha','source_sha','source_version','source_id')):
            raise ValueError('typed_claim_identity')
        if row['source_sha']!=_sha(current.text) or meaning.unit_v1 is not None or meaning.attitude!='assertion' or meaning.kind!='knowledge' or len(meaning.evidence)!=2:
            raise ValueError('typed_claim_source')
        if row['roles'] not in (['primary','purpose'],['primary','restriction']) or row['relation']!={'from':2,'to':1,'kind':row['roles'][1]+'_of'}:
            raise ValueError('typed_claim_relation')
        a,b=meaning.evidence
        if a.source!=current or b.source!=current or a.role!='assertion' or b.role!='assertion' or not 0<=a.start<a.end<=b.start<b.end<=len(current.text):
            raise ValueError('typed_claim_spans')
        if row['evidence_spans']!=[{'start':e.start,'end':e.end,'quote_sha':_sha(e.quote)} for e in meaning.evidence]:
            raise ValueError('typed_claim_spans')
        if meaning.statement!='用户原话：'+current.text[a.start:b.end] or any(ch.isalnum() for ch in current.text[:a.start]+current.text[a.end:b.start]+current.text[b.end:]):
            raise ValueError('typed_claim_incomplete')
        return row
    except (AttributeError,TypeError,KeyError,json.JSONDecodeError):
        raise ValueError('typed_claim_metadata') from None

def _make_record(group_id, meaning, anchors, channel, subject, bot_id, session, current, now, automatic, complete):
    observation = meaning.attitude == 'endorsed_observation'
    adoption = meaning.attitude == 'adopted_decision'
    prefix = 'owner-observation:' if observation else 'owner-joint:' if adoption else 'memory:owner-group-'
    identifier = prefix + digest([group_id, anchors])[:32]
    origin = ingress(channel, subject=subject, bot_id=bot_id, session_id=session, message_id=current.message,
                     observed_at=parse_time(current.observed_at).isoformat(timespec='seconds'))['origin']
    metadata = {
        'origin': origin,
        'last_modified_origin': origin,
        'last_modified_channel': channel,
        'owner_automatic': automatic,
        'owner_group': {'id': group_id, 'attitude': meaning.attitude,
                        'endorsement_scope': meaning.endorsement_scope, 'saved_complete': complete},
    }
    if meaning.typed_claim_v2 is not None:
        metadata['owner_group']['typed_claim_v2'] = _validate_typed_claim(meaning,current)
    if meaning.typed_auto_v1 is not None:
        from .owner_memory_automatic_evidence import meaning_metadata
        metadata['owner_group']['typed_auto_v1'] = meaning_metadata(meaning,current)
    if meaning.unit_v1 is not None:
        # Anchors are independent of the storage query's evidence row order.
        metadata['owner_group']['unit_v1'] = {**meaning.unit_v1, 'evidence': [
            {'source': source_id(channel, subject, session, span.source.message),
             'start': span.start, 'end': span.end, 'role': span.role}
            for span in meaning.evidence
        ]}
    if observation or adoption:
        metadata['joint_topic'] = meaning.topic
    if observation:
        predicate = 'endorsed_observation'
    elif adoption:
        predicate = 'joint_decision'
    else:
        predicate = 'owner_group_' + identifier.rsplit('-', 1)[-1]
    item = MemoryItemV4(
        id=identifier, scope_type='project', scope_id=SCOPE, predicate=predicate,
        kind=meaning.kind, canonical_text=meaning.statement, value=meaning.statement,
        authority='observed' if meaning.typed_claim_v2 is not None or meaning.typed_auto_v1 is not None else 'inferred' if observation or adoption else 'user_confirmed',
        updated_at=parse_time(now).isoformat(timespec='seconds'), metadata=metadata,
    )
    proof = []
    reference_until = {}
    for span in meaning.evidence:
        reference = source_id(channel, subject, session, span.source.message)
        proof.append(MemoryEvidence(
            f'{identifier}:{span.role}:{reference}:{span.start}:{span.end}', identifier, ROLE_TYPES[span.role],
            f'{channel}:{reference}', role=span.role, quote=span.quote, quote_start=span.start, quote_end=span.end,
            observed_at=parse_time(span.source.observed_at).isoformat(timespec='seconds'),
        ))
        reference_until[reference] = span.source.reference_until
    return item, proof, reference_until


def _exact_automatic_receipt(owner,store,receipt_key,receipt,auto_meta,current,input_key):
    # Exact active logical item/version/evidence. Internal read-only helper;
    # caller has already verified scoped live policy and holds the KB lock.
    if receipt.get('automatic_evidence')!=auto_meta or receipt.get('complete') is not True or type(receipt.get('items')) is not list or len(receipt['items'])!=1 or json.loads(store.get_meta(receipt_key))!=receipt:
        raise MemoryVersionConflict('typed_auto_committed_receipt_unverified')
    identifier,revision=receipt['items'][0]
    if type(identifier) is not str or type(revision) is not int or revision<1:
        raise MemoryVersionConflict('typed_auto_receipt_item_shape')
    items=owner.current_items((identifier,))
    if identifier not in items or items[identifier].revision!=revision:
        raise MemoryVersionConflict('typed_auto_inactive_or_changed')
    item=store.get_memory(identifier)
    actual_proof=store.list_evidence(identifier)
    record={'id':identifier,'revision':revision,'body_sha':_sha(item.canonical_text) if item else '', 'evidence_sha':_sha(_canon([z.to_dict() for z in sorted(actual_proof,key=lambda z:z.id)]))}
    versions=store.list_versions(identifier,limit=2)
    if (item is None or item.lifecycle!='active' or item.revision!=revision or item.scope_id!=SCOPE or item.kind!='knowledge' or item.authority!='observed' or item.metadata.get('owner_automatic') is not True or item.metadata.get('owner_group',{}).get('typed_auto_v1')!=auto_meta or record!=receipt.get('automatic_record') or record['body_sha']!=auto_meta['body_sha'] or len(actual_proof)!=2 or receipt['refs']!={input_key:current.reference_until} or len(versions)!=1 or versions[0].revision!=revision or versions[0].operation!='owner_group_create'):
        raise MemoryVersionConflict('typed_auto_committed_record_unverified')
    evidence=sorted(actual_proof,key=lambda z:(z.quote_start,z.quote_end))
    if [{'start':z.quote_start,'end':z.quote_end,'quote_sha':_sha(z.quote)} for z in evidence]!=auto_meta['evidence_spans'] or any(z.source_id!='web:'+input_key or z.source_type!='user_message' or z.role!='assertion' or z.quote!=current.text[z.quote_start:z.quote_end] for z in evidence):
        raise MemoryVersionConflict('typed_auto_exact_evidence_unverified')
    snapshot=versions[0].snapshot
    if (snapshot.get('id')!=item.id or snapshot.get('revision')!=revision or snapshot.get('canonical_text')!=item.canonical_text or snapshot.get('scope_id')!=SCOPE or snapshot.get('kind')!='knowledge' or snapshot.get('authority')!='observed' or (snapshot.get('metadata') or {}).get('owner_automatic') is not True or (snapshot.get('metadata') or {}).get('owner_group',{}).get('typed_auto_v1')!=auto_meta):
        raise MemoryVersionConflict('typed_auto_version_body_unverified')
    return (identifier,revision)


def read_automatic_receipt(owner,*,channel,subject,session,current,proof,permit,authorized):
    # Ambiguous postcommit reconciliation, without create, revision, expiry
    # refresh or source index repair. No read on revocation or stale permit.
    from . import owner_memory_automatic_evidence as AE
    from .owner_memory_automatic_policy import OrdinaryPolicy,_CommitPermit
    if type(permit) is not _CommitPermit or type(permit.policy) is not OrdinaryPolicy or permit.policy.permit_live(permit,proof,authorized) is not True:
        raise MemoryVersionConflict('typed_auto_live_internal_permit_required')
    with owner.kb._memory_write_lock:
        meta=AE.validate(proof,current,channel,subject,session,owner.clock())
        key=source_id(channel,subject,session,current.message)
        receipt_key='owner_group:'+digest(['owner_group_v1',key])
        store=owner.kb._open_memory_v4_store_for_read()
        if store is None:
            raise MemoryVersionConflict('typed_auto_store_unavailable')
        raw=store.get_meta(receipt_key)
        result=None if raw is None else _exact_automatic_receipt(owner,store,receipt_key,json.loads(raw),meta,current,key)
        if permit.policy.permit_live(permit,proof,authorized) is not True:
            raise MemoryVersionConflict('typed_auto_read_revoked')
        if proof.execution_mode==AE.HOST_STRICT_MODE and result is not None:
            permit.policy.native_attempt(permit).readback()
        return result


def persist_group(owner, *, channel, subject, bot_id, session, current, meanings, now,
                  floor, authorized, allowed_text, prior_sources=(), automatic=True, complete=True, typed_confirmation=None, repair_only=False, automatic_evidence=None, automatic_permit=None):
    """A replay returns the surviving committed versions and never reinterprets the turn."""
    typed=[m for m in meanings if m.typed_claim_v2 is not None]
    typed_meta=None
    typed_auto=[m for m in meanings if m.typed_auto_v1 is not None]
    auto_meta=None
    if repair_only and typed_confirmation is None and automatic_evidence is None:raise MemoryVersionConflict("typed_repair_requires_confirmation")
    if typed_auto or automatic_evidence is not None or automatic_permit is not None:
        from . import owner_memory_automatic_evidence as AE
        from .owner_memory_automatic_policy import OrdinaryPolicy,_CommitPermit
        if type(automatic_permit) is not _CommitPermit or type(automatic_permit.policy) is not OrdinaryPolicy or automatic_permit.policy.permit_live(automatic_permit,automatic_evidence,authorized) is not True:
            raise MemoryVersionConflict('typed_auto_live_internal_permit_required')
        if channel!='web' or automatic is not True or complete is not True or typed or typed_confirmation is not None or len(typed_auto)!=1 or len(meanings)!=1 or automatic_evidence is None or authorized() is not True:
            raise MemoryVersionConflict('typed_auto_evidence_required')
        auto_meta=AE.validate(automatic_evidence,current,channel,subject,session,now)
        if _canon(auto_meta)!=typed_auto[0].typed_auto_v1 or AE.meaning_metadata(typed_auto[0],current)!=auto_meta:
            raise MemoryVersionConflict('typed_auto_metadata_mismatch')
        if automatic_evidence.execution_mode==AE.HOST_STRICT_MODE:
            ingress=automatic_permit.ref.authority
            if (bot_id is not None or type(prior_sources) is not tuple or prior_sources
                    or not AE.finite(floor) or floor!=max(ingress.floor,ingress.history_floor)
                    or allowed_text is not AE.O.value_source_allowed):
                raise MemoryVersionConflict('r197_exact_current_only')
            # Consume before any DB mutation. A failed first attempt is spent.
            # A single repair requires positive independent receipt readback.
            automatic_permit.policy.native_attempt(automatic_permit).begin(repair_only)
    if typed or typed_confirmation is not None:
        if channel!='web' or automatic or not complete or len(typed)!=1 or len(meanings)!=1 or typed_confirmation is None or authorized() is not True:
            raise MemoryVersionConflict('typed_claim_explicit_owner_confirmation_required')
        typed_meta=typed_confirmation_metadata(typed_confirmation,current,channel,subject,session)
        if _canon(typed_meta)!=typed[0].typed_claim_v2 or _validate_typed_claim(typed[0],current)!=typed_meta:
            raise MemoryVersionConflict('typed_confirmation_metadata_mismatch')
    if channel not in {'web', 'qq'} or not subject or (channel == 'qq' and session != f'{bot_id}:private:{subject}'):
        raise MemoryVersionConflict('unverified_group_subject')

    epoch = owner.empty()['epoch']

    def verify():
        checkpoint_current()
        status = owner.empty()
        if (not authorized() or not epoch or status['epoch'] != epoch or owner.restore_pending()
                or not status['read_enabled'] or not status['write_enabled']
                or automatic and owner.observe_mode() != 'auto'):
            raise MemoryVersionConflict('group_not_write_authorized')
        if auto_meta is not None:
            if automatic_permit.policy.permit_live(automatic_permit,automatic_evidence,authorized) is not True or AE.validate(automatic_evidence,current,channel,subject,session,owner.clock())!=auto_meta:
                raise MemoryVersionConflict('typed_auto_live_proof_changed')

    verify()
    input_key = source_id(channel, subject, session, current.message)
    group_id = digest(['owner_group_v1', input_key])
    receipt_key = 'owner_group:' + group_id
    fingerprint = digest(current.text)
    with owner.kb._memory_write_lock:
        store = owner.kb._open_memory_v4_store_for_read()
        if store is None:
            if repair_only or auto_meta is not None:
                raise MemoryVersionConflict('typed_auto_or_repair_store_absent')
            owner.kb.initialize_memory_v4_store()
            store = owner.kb.memory_v4_store
        with store.checked_write({}, verify), store._connection() as db:
            stored = store.get_meta(receipt_key)
            replayed = stored is not None
            if replayed:
                receipt = json.loads(stored)
                if receipt.get('typed_confirmation')!=typed_meta or receipt.get('automatic_evidence')!=auto_meta:
                    raise MemoryVersionConflict('typed_receipt_mismatch')
                if auto_meta is not None and not repair_only:
                    raise MemoryVersionConflict('typed_auto_first_creation_receipt_exists')
                if receipt['fingerprint'] != fingerprint:
                    raise MemoryVersionConflict('group_input_changed')
            else:
                if repair_only:raise MemoryVersionConflict('typed_repair_receipt_missing')
                receipt = {'fingerprint': fingerprint, 'items': [], 'refs': {}, 'complete': complete}
                if typed_meta is not None:receipt['typed_confirmation']=typed_meta
                if auto_meta is not None:receipt['automatic_evidence']=auto_meta
                for meaning, anchors in _validated_meanings(
                        channel, subject, session, current, prior_sources, meanings, now, floor, allowed_text):
                    item, proof, references = _make_record(
                        group_id, meaning, anchors, channel, subject, bot_id, session, current, now, automatic, complete)
                    _, guards, _ = compute_forget_guards(db, item, proof)
                    if any(has_forget_guard(db, guard) for guard in guards):
                        raise MemoryVersionConflict('group_contains_forgotten_source')
                    written = store.upsert_memory(item, proof, operation='owner_group_create', actor='owner_dialogue')
                    if written['status'] != 'created':
                        raise MemoryVersionConflict('group_member_exists')
                    receipt['items'].append([item.id, written['revision']])
                    receipt['refs'].update(references)
                    if auto_meta is not None:
                        receipt['automatic_record']={'id':item.id,'revision':written['revision'],'body_sha':_sha(item.canonical_text),'evidence_sha':_sha(_canon([z.to_dict() for z in sorted(proof,key=lambda z:z.id)]))}
                verify()
                store.set_meta(receipt_key, json.dumps(receipt))
        items = owner.current_items(identifier for identifier, _ in receipt['items'])
        active = tuple((identifier, revision) for identifier, revision in receipt['items']
                       if identifier in items and items[identifier].revision == revision)
        complete = receipt.get('complete', True) and len(active) == len(receipt['items'])
        if auto_meta is not None:
            verify()
            _exact_automatic_receipt(owner,store,receipt_key,receipt,auto_meta,current,input_key)
        try:
            verify()
            with owner.db() as db, db:
                for identifier, revision in active:
                    for proof in store.list_evidence(identifier):
                        _, _, reference = proof.source_id.partition(':')
                        if now < (expiry := receipt['refs'].get(reference, 0)):
                            remember_source(db, subject=subject, source_id=reference, purpose='evidence',
                                            memory_id=identifier, revision=revision, expiry=expiry,
                                            span=(proof.quote_start, proof.quote_end))
                if auto_meta is not None:
                    identifier,revision=active[0]
                    got=db.execute('SELECT span_start,span_end,expires_at FROM owner_source_refs WHERE subject=? AND source_id=? AND purpose=? AND memory_id=? AND revision=? ORDER BY span_start,span_end',(str(subject),input_key,'evidence',identifier,revision)).fetchall()
                    expected=sorted((e.start,e.end,current.reference_until) for e in typed_auto[0].evidence)
                    if [tuple(z) for z in got]!=expected:
                        raise MemoryVersionConflict('typed_auto_context_index_unverified')
        except (SQLiteError, OSError, MemoryVersionConflict):
            return GroupCommit(active, replayed, False, complete)
    return GroupCommit(active, replayed, True, complete)
