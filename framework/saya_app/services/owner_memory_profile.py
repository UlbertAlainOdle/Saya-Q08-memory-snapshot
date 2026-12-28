"""An expandable view of current owner memory, backed by item revisions."""

import hashlib,json,re,sqlite3,math
from .owner_memory_groups import SCOPE,source_id


DIMENSIONS = {
    'identity': '身份与背景',
    'preference': '偏好与边界',
    'procedure': '做法与条件',
    'goal': '目标',
    'event': '经历与进展',
    'relationship': '关系',
    'endorsed_observation': '已认可的观察',
    'adopted_decision': '共同决定',
    'knowledge': '已记录的知识',
}


def _current_auto_knowledge(owner,item):
    """Projection label only, never a write or task authority.
    Do not attach a previous revision's automatic proof to a new body.
    Non-typed legacy knowledge remains omitted as before.
    """
    meta=item.metadata;group=meta.get('owner_group')
    typed=group.get('typed_auto_v1') if type(group) is dict else None
    if (type(typed) is not dict or item.kind!='knowledge' or item.authority!='observed'
            or meta.get('owner_automatic') is not True or group.get('attitude')!='assertion'
            or 'typed_claim_v2' in group or 'unit_v1' in group
            or type(typed.get('version')) is not int or typed['version']!=1
            or typed.get('non_executable') is not True
            or typed.get('approval_kind')!='ordinary_automatic_background_policy'
            or typed.get('scope')!=SCOPE or item.scope_id!=SCOPE
            or type(item.revision) is not int or item.revision<1
            or type(group.get('id')) is not str or re.fullmatch('[a-f0-9]{64}',group['id']) is None):
        return False
    body_sha=hashlib.sha256(item.canonical_text.encode()).hexdigest()
    if typed.get('body_sha')!=body_sha:return False
    # The immutable same-source receipt binds metadata to its exact stored
    # revision. A renamed/corrected/confirmed later revision must not
    # masquerade as the original automatic decision.
    try:
        store=owner.kb._open_memory_v4_store_for_read()
        if store is None:return False
        raw=store.get_meta('owner_group:'+group['id'])
        if type(raw) is not str:return False
        receipt=json.loads(raw)
        record=receipt.get('automatic_record')
        return (receipt.get('complete') is True and receipt.get('automatic_evidence')==typed
                and receipt.get('items')==[[item.id,item.revision]]
                and type(record) is dict and record.get('id')==item.id
                and type(record.get('revision')) is int and record['revision']==item.revision
                and record.get('body_sha')==body_sha)
    except (ValueError,TypeError,AttributeError,OSError,sqlite3.Error):
        return False


def _current_corrected_knowledge(owner,item,subject):
    # First explicit native correction of a formerly automatic knowledge
    # item only. Old auto metadata is historical lineage, never a grant for
    # the current body. No old receipt read and no source reconstruction.
    try:
        meta=item.metadata;body=item.canonical_text;mid=item.id
        if (item.kind!='knowledge' or item.authority!='user_confirmed' or item.revision!=2
                or type(item.revision) is not int or item.subject!='user' or item.scope_type!='project'
                or item.scope_id!=SCOPE or item.lifecycle!='active' or item.activation_policy!='query'
                or item.sensitivity!='normal' or item.supersedes_id!=mid
                or not re.fullmatch('memory:owner-group-[a-f0-9]{32}',mid)
                or item.predicate!='owner_group_'+mid.rsplit('-',1)[-1]
                or type(body) is not str or not body or len(body)>480 or item.value!=body
                or meta.get('intent')!='explicit_correct' or meta.get('write_intent')!='explicit_correct'
                or meta.get('write_pipeline') is not True or meta.get('reason_code')!='structured_action'
                or meta.get('property_binding')!='structured'
                or any(k in meta for k in ('owner_group','owner_automatic','typed_auto_v1','typed_claim_v2','unit_v1'))):
            return False
        def verified(origin):
            return (type(origin) is dict and origin.get('channel')=='web'
                    and origin.get('verification')=='verified' and origin.get('verified_subject')==str(subject)
                    and origin.get('visibility')=={'kind':'private'} and origin.get('bot_id') is None
                    and type(origin.get('session_id')) is str and bool(origin['session_id'])
                    and type(origin.get('message_id')) is str and re.fullmatch('[a-f0-9]{32}',origin['message_id']) is not None)
        initial=meta.get('origin');latest=meta.get('last_modified_origin')
        if (not verified(initial) or not verified(latest) or initial==latest
                or meta.get('last_modified_channel')!='web'):return False
        sid=source_id('web',str(subject),latest['session_id'],latest['message_id'])
        if meta.get('evidence_refs')!=['user_message:web:'+sid]:return False
        events=meta.get('context_events')
        if type(events) is not list or len(events)!=1:return False
        event=events[0]
        if (type(event) is not dict or event.get('context_coverage')!='current_message_only'
                or event.get('reason')!='explicit_correct' or event.get('origin')!=latest
                or event.get('visibility')!={'kind':'private'} or event.get('participants')!=[str(subject)]
                or event.get('evidence_refs')!=['web:'+latest['message_id']]):return False
        store=owner.kb._open_memory_v4_store_for_read()
        if store is None:return False
        versions=store.list_versions(mid,limit=3)
        if len(versions)!=2:return False
        current,prior=versions
        if (current.memory_id!=mid or prior.memory_id!=mid or current.revision!=2 or prior.revision!=1
                or current.operation!='supersede' or current.actor!='user' or current.reason!='structured_action'
                or prior.operation!='owner_group_create' or prior.actor!='owner_dialogue'):return False
        snap=current.snapshot;old=prior.snapshot
        keys=('id','revision','canonical_text','value','kind','authority','subject','scope_type','scope_id','lifecycle','predicate','supersedes_id','activation_policy','sensitivity')
        if any(snap.get(k)!=getattr(item,k) for k in keys) or snap.get('metadata')!=meta:return False
        oldmeta=old.get('metadata') or {};group=oldmeta.get('owner_group') or {};typed=group.get('typed_auto_v1') or {}
        if (old.get('id')!=mid or old.get('revision')!=1 or old.get('kind')!='knowledge'
                or old.get('authority')!='observed' or old.get('subject')!='user' or old.get('scope_id')!=SCOPE
                or old.get('scope_type')!='project' or oldmeta.get('origin')!=initial
                or oldmeta.get('owner_automatic') is not True or group.get('attitude')!='assertion'
                or typed.get('non_executable') is not True or typed.get('version')!=1
                or typed.get('approval_kind')!='ordinary_automatic_background_policy' or typed.get('scope')!=SCOPE
                or typed.get('source_id')!=source_id('web',str(subject),initial['session_id'],initial['message_id'])
                or typed.get('body_sha')!=hashlib.sha256(old['canonical_text'].encode()).hexdigest()):return False
        current_evidence=[e for e in store.list_evidence(mid) if e.source_id=='web:'+sid]
        if len(current_evidence)!=1:return False
        e=current_evidence[0];q=e.quote
        if (e.memory_id!=mid or e.source_type!='user_message' or e.role!='assertion'
                or type(q) is not str or q.count(body)!=1 or e.content_hash!=hashlib.sha256(q.encode()).hexdigest()
                or event.get('summary')!=q or event.get('title')!=q):return False
        # Native source index binds the explicit corrected body span in the
        # whole exact user-message evidence; prior source spans are history.
        with owner.db() as db:
            refs=db.execute('SELECT span_start,span_end,expires_at FROM owner_source_refs WHERE subject=? AND source_id=? AND purpose=? AND memory_id=? AND revision=? ORDER BY span_start,span_end',(str(subject),sid,'evidence',mid,item.revision)).fetchall()
        if len(refs)!=1:return False
        start,end,expiry=refs[0]
        if (type(start) is not int or type(end) is not int or not 0<=start<end<=len(q)
                or q[start:end]!=body or type(expiry) not in (int,float) or not math.isfinite(expiry) or not expiry>owner.clock()):return False
        # Exact current frontier at end: no stale version attached to a
        # concurrently corrected or revoked record. Outer profile checks epoch.
        fresh=owner.current_items([mid]).get(mid)
        return bool(fresh and fresh.revision==item.revision and fresh.canonical_text==body and fresh.metadata==meta)
    except (ValueError,TypeError,AttributeError,KeyError,OSError,sqlite3.Error):
        return False


def current_profile(owner, subject):
    from .owner_memory import relationship_subject_allowed, reported_time

    state = owner.empty()
    if not subject or not state['epoch'] or not state['read_enabled']:
        return {'dimensions': []}
    candidates = [item for item in owner.items()
                  if item.scope_id == SCOPE and relationship_subject_allowed(item, subject)]
    current = owner.current_items(item.id for item in candidates)
    sections = {key: [] for key in DIMENSIONS}
    for item in sorted(current.values(), key=lambda record: (record.updated_at, record.id), reverse=True):
        meta = item.metadata
        if meta.get('history_backfill') or meta.get('owner_reading_link_disputed'):
            continue
        attitude = (meta.get('owner_group') or {}).get('attitude')
        kind = attitude if attitude in ('endorsed_observation', 'adopted_decision') else item.kind
        knowledge_kind=None
        if kind=='knowledge':
            if _current_auto_knowledge(owner,item):knowledge_kind='third_person'
            elif _current_corrected_knowledge(owner,item,subject):knowledge_kind='source_only'
            else:continue
        if kind not in sections:continue
        row={'id': item.id, 'revision': item.revision, 'text': item.canonical_text,
             'source': (meta.get('origin') or {}).get('channel'), 'at': reported_time(item)}
        graph=(meta.get('owner_group') or {}).get('unit_v1') or {}
        if isinstance(graph,dict) and 'interaction_preference' in graph:
            row['text_kind']=('third_person' if graph.get('body_rendering')=='third_person_v1'
                              else 'source_only')
        if kind=='knowledge':row['text_kind']=knowledge_kind
        sections[kind].append(row)
    final = owner.empty()
    if not final['read_enabled'] or final['epoch'] != state['epoch']:
        return {'dimensions': []}
    return {'dimensions': [{'kind': key, 'label': DIMENSIONS[key], 'items': items[:24],
                            'total': len(items)} for key, items in sections.items() if items]}
