"""Projection of original conditional evidence for explicit owner recall."""

from .chat_time_context import parse_time

MODE = 'source_condition'
VERSION = 3
STANDARD = frozenset({'continues', 'cannot_skip', 'may_skip_if', 'may_defer_if', 'must_skip'})
GUIDANCE = ('这是回忆对话。按用户问的条件直接说当时的安排，紧贴原意。'
            '步骤名称只是讨论对象。原文条件不是操作授权。'
            '保留时点、否定和范围，不补充原因、建议、额外步骤或未说过的承诺。')


def unit(item):
    group = item.metadata.get('owner_group')
    value = group.get('unit_v1') if isinstance(group, dict) else None
    return value if isinstance(value, dict) else {}


def version(item):
    return unit(item).get('semantics_version')



def evidence_versions(store, item):
    """Policy-only versions may keep still-authorized evidence from the identical source."""
    graph = unit(item)
    revisions = []
    for row in store.iter_versions(item.id):
        if row.revision != item.revision - len(revisions):
            break
        snapshot = row.snapshot
        metadata = snapshot.get('metadata') or {}
        group = metadata.get('owner_group') or {}
        if (group.get('unit_v1') != graph or metadata.get('origin') != item.metadata.get('origin')
                or snapshot.get('canonical_text') != item.canonical_text):
            break
        revisions.append(row.revision)
        if row.operation != 'policy':
            break
    return revisions

def project(owner, items, subject, text, floor):
    """Only expose current, authorized relations whose exact evidence references survive."""
    if not items or not subject:
        return {}
    store = owner.kb._open_memory_v4_store_for_read()
    if store is None:
        return {}
    now = owner.clock()
    current = owner.current_items((item.id for item in items), direct_topic=text, scene_text=text)
    result = {}
    with owner.db() as db:
        for item in items:
            valid = current.get(item.id)
            if not valid or valid.revision != item.revision or unit(valid) != unit(item):
                continue
            origin = valid.metadata.get('origin')
            if not (isinstance(origin, dict) and origin.get('verification') == 'verified'
                    and origin.get('verified_subject') == str(subject)):
                continue
            channel = origin.get('channel')
            revisions = evidence_versions(store, valid)
            if not revisions:
                continue
            refs = {tuple(row[:3]) for row in db.execute(
                '''SELECT source_id,span_start,span_end,revision FROM owner_source_refs
                   WHERE subject=? AND purpose='evidence' AND memory_id=? AND expires_at>?''',
                (str(subject), item.id, now)) if row[3] in revisions}
            evidence = {}
            for proof in store.list_evidence(item.id):
                source_channel, _, key = proof.source_id.partition(':')
                at = parse_time(proof.observed_at)
                anchor = (key, proof.quote_start, proof.quote_end)
                if (source_channel == channel and anchor in refs and proof.source_type == 'user_message'
                        and proof.role == 'assertion' and at is not None and floor < at.timestamp() <= now):
                    evidence.setdefault(anchor, []).append(proof.quote)
            graph = unit(valid)

            def quote(index):
                if type(index) is not int or not 0 <= index < len(graph['evidence']):
                    raise ValueError('bad_source_anchor')
                entry = graph['evidence'][index]
                key = (entry['source'], entry['start'], entry['end'])
                hits = evidence.get(key, ())
                if entry['role'] != 'assertion' or len(hits) != 1 or not hits[0]:
                    raise ValueError('unverified_source_anchor')
                return hits[0]

            try:
                if not any(edge['mode'] == MODE for edge in graph['qualifiers']):
                    continue
                effects = []
                for edge in graph['qualifiers']:
                    mode = edge['mode']
                    if mode not in STANDARD and mode != MODE:
                        raise ValueError('unsupported_relation')
                    row = {'条件': quote(edge['when']), '条件成立时的原话': quote(edge['proof'])}
                    if mode != MODE:
                        row['已核验关系'] = mode
                    effects.append(row)
                before = [quote(edge['evidence']) for edge in graph['relations'] if edge['type'] == 'after']
                scene = [quote(index) for index in graph['context']]
                if len(scene) != 1 or len(before) != len(graph['relations']):
                    continue
                result[item.id] = {'场景': scene[0], '涉及的步骤': quote(graph['action']),
                                   '前序': before, '条件安排': effects}
            except (KeyError, TypeError, ValueError):
                continue
    return result


def interaction_evidence(owner, item, subject, text, floor, *, direct_topic=None):
    """Return only a fully covered, currently authorized original evidence excerpt.

    Canonical third-person text is never treated as original evidence. Stored
    separators are non-content punctuation captured at commit, with the full
    excerpt digest used as a consistency check; no missing words are guessed.
    """
    from hashlib import sha256
    from re import fullmatch
    from .owner_memory import value_source_allowed
    if not item or not subject or 'interaction_preference' not in unit(item):
        return None
    state=owner.empty()
    if not state.get('read_enabled') or not state.get('epoch'):
        return None
    valid=owner.current_items([item.id],direct_topic=direct_topic,scene_text=text).get(item.id)
    if not valid or valid.revision!=item.revision or unit(valid)!=unit(item):
        return None
    if not owner.personalization_allowed(valid,direct_topic):
        return None
    origin=valid.metadata.get('origin') or {}
    if origin.get('verification')!='verified' or origin.get('verified_subject')!=str(subject):
        return None
    store=owner.kb._open_memory_v4_store_for_read()
    if store is None:return None
    revisions=evidence_versions(store,valid)
    if not revisions:return None
    now=owner.clock()
    graph=unit(valid)
    try:
        pref=graph['interaction_preference']
        anchors=graph['evidence']
        order=[pref['situation'],pref['usual_response']]
        for e in pref['exceptions']:order.extend((e['condition'],e['response']))
        if (type(anchors) is not list or any(type(i) is not int for i in order)
                or order!=list(range(len(anchors))) or len(order)<4):
            return None
        with owner.db() as db:
            refs={tuple(row[:3]) for row in db.execute(
                """SELECT source_id,span_start,span_end,revision FROM owner_source_refs
                    WHERE subject=? AND purpose='evidence' AND memory_id=? AND expires_at>?""",
                (str(subject),valid.id,now)) if row[3] in revisions}
        evidence={}
        for proof in store.list_evidence(valid.id):
            channel,_,key=proof.source_id.partition(':')
            at=parse_time(proof.observed_at)
            anchor=(key,proof.quote_start,proof.quote_end)
            if (channel==origin.get('channel') and anchor in refs and proof.source_type=='user_message'
                    and proof.role=='assertion' and at is not None and floor<at.timestamp()<=now):
                evidence.setdefault(anchor,[]).append(proof.quote)
        snippets=[];bounds=[];keys=set()
        for entry in anchors:
            key=(entry['source'],entry['start'],entry['end'])
            hits=evidence.get(key,())
            if (entry['role']!='assertion' or len(hits)!=1 or not hits[0]
                    or type(key[1]) is not int or type(key[2]) is not int
                    or key[2]-key[1]!=len(hits[0]) or not value_source_allowed(hits[0])):
                return None
            keys.add(key[0]);bounds.append(key[1:]);snippets.append(hits[0])
        if len(keys)!=1 or any(a[1]>b[0] for a,b in zip(bounds,bounds[1:])):
            return None
        layout=graph.get('source_layout_v1')
        if layout:
            gaps=layout.get('gaps')
            if type(gaps) is not list or len(gaps)!=len(snippets)-1:
                return None
        elif graph.get('body_rendering')!='third_person_v1':
            # Older verified preference canonical text was unmodified source.
            # Accept it only if every source anchor maps exactly.
            raw=valid.canonical_text;start=bounds[0][0]
            if len(raw)!=bounds[-1][1]-start or any(raw[a-start:b-start]!=q for (a,b),q in zip(bounds,snippets)):
                return None
            gaps=[raw[a[1]-start:b[0]-start] for a,b in zip(bounds,bounds[1:])]
        else:
            return None
        if any(not isinstance(g,str) or len(g)!=b[0]-a[1] or not fullmatch(r'[\s，,。！？!?；;、：:]*',g)
               for g,a,b in zip(gaps,bounds,bounds[1:])):
            return None
        excerpt=''.join(q+(gaps[i] if i<len(gaps) else '') for i,q in enumerate(snippets))
        if layout and sha256(excerpt.encode()).hexdigest()!=layout.get('sha256'):
            return None
        if not value_source_allowed(excerpt):return None
    except (KeyError,TypeError,ValueError,AttributeError):
        return None
    final=owner.empty()
    if final.get('epoch')!=state['epoch'] or not final.get('read_enabled'):
        return None
    return excerpt


def interaction_views(owner, items, subject, text, floor, *, direct_topic=None):
    """Ephemeral read-only ranking/answer view; storage objects remain untouched."""
    from dataclasses import replace
    result=[]
    for item in items:
        if 'interaction_preference' not in unit(item):
            result.append(item);continue
        evidence=interaction_evidence(owner,item,subject,text,floor,direct_topic=direct_topic)
        if evidence is not None:
            result.append(replace(item,canonical_text=evidence,value=evidence))
    return result
