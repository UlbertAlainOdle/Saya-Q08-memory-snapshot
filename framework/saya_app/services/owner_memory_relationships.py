"""Derive Q05 scope tags and explicit ordering from current verified V4 records."""

from collections import defaultdict


def project(owner, subject, *, include_overridden=False):
    """Return a read-only view. Source offsets never link different turns."""
    result = {'items': [], 'edges': []}
    if not subject:
        return result
    records = {}
    for item in owner.items():
        group = item.metadata.get('owner_group') or {}
        origin = item.metadata.get('origin') or {}
        if (item.kind == 'procedure' and group.get('attitude') == 'assertion'
                and origin.get('verified_subject') == str(subject) and isinstance(group.get('id'), str)
                and isinstance(group.get('unit_v1'), dict)):
            records[item.id] = (item, group)
    if not records:
        return result

    with owner.db() as db:
        valid = set(db.execute(
            """SELECT memory_id, revision, source_id, span_start, span_end FROM owner_source_refs
               WHERE subject=? AND purpose='evidence' AND expires_at>?""", (str(subject), owner.clock())))
    store = owner.kb._open_memory_v4_store_for_read()
    if store is None:
        return result
    with store._lock, store._connection() as db:
        overrides = {tuple(row) for row in db.execute(
            'SELECT left_id, right_id FROM owner_relation_overrides WHERE subject=?', (str(subject),)
        )} if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_relation_overrides'").fetchone() else set()
    units = {}
    anchors = defaultdict(list)
    for memory_id, (item, group) in records.items():
        unit = group['unit_v1']
        evidence = {(proof.source_id.partition(':')[2], proof.quote_start, proof.quote_end): proof.quote
                    for proof in store.list_evidence(memory_id) if proof.role == 'assertion'}

        def anchor(index):
            spans = unit.get('evidence') or []
            if type(index) is not int or not 0 <= index < len(spans) or not isinstance(spans[index], dict):
                return None
            span = spans[index]
            key = span.get('source'), span.get('start'), span.get('end')
            if span.get('role') == 'assertion' and key in evidence and (memory_id, item.revision, *key) in valid:
                return key
            return None

        action = anchor(unit.get('action'))
        context = unit.get('context') or []
        scene = anchor(context[0]) if context else None
        if action is None or scene is None or action[0] != scene[0]:
            continue
        address = (group['id'], action)
        anchors[address].append(memory_id)
        predecessors = [anchor(relation.get('evidence')) for relation in unit.get('relations') or []
                        if isinstance(relation, dict) and relation.get('type') == 'after']
        units[memory_id] = (item.revision, group['id'], action, scene, evidence[scene], predecessors)

    # Recheck the authorized current revisions after reading evidence. A projection
    # never supplies an earlier revision or creates another copy of a memory.
    available = owner.current_items(units)
    for memory_id, (revision, group_id, action, scene, label, predecessors) in units.items():
        if memory_id not in available or available[memory_id].revision != revision:
            continue
        result['items'].append({'id': memory_id, 'revision': revision, 'tags': [label],
                                'scope_key': [group_id, *scene]})
        for previous in predecessors:
            matching = anchors.get((group_id, previous), ())
            if len(matching) != 1:
                continue
            target, = matching
            if not include_overridden and tuple(sorted((memory_id, target))) in overrides:
                continue
            target_revision, _, _, target_scene, _, _ = units[target]
            if (target in available and available[target].revision == target_revision and scene == target_scene
                    and previous[0] == action[0] and previous[2] <= action[1]):
                result['edges'].append({'source': memory_id, 'target': target, 'relation': 'follows',
                                        'source_revision': revision, 'target_revision': target_revision})
    return result


def validate_order(db, subject, source, target, requested, derived):
    """Validate a manual edit against the order edges that would be visible after it."""
    from .memory_graph import closes_directed_cycle
    from .memory_v4.models import ValidationError

    pair = tuple(sorted((source, target)))
    overrides = {}
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_relation_overrides'").fetchone():
        overrides = {(left, right): (direction, kind) for left, right, direction, kind in db.execute(
            'SELECT left_id, right_id, source_id, relation FROM owner_relation_overrides WHERE subject=?', (subject,))}
    overrides.pop(pair, None)
    order = [(direction, right if direction == left else left)
             for (left, right), (direction, kind) in overrides.items() if kind == 'follows']
    auto = [(edge['source'], edge['target']) for edge in derived]
    restored = []
    for left, right in auto:
        key = tuple(sorted((left, right)))
        if key == pair:
            if requested == 'automatic':
                restored.append((left, right))
        elif key not in overrides:
            order.append((left, right))
    if requested == 'follows':
        restored.append((source, target))
    for left, right in restored:
        if closes_directed_cycle(order, left, right):
            raise ValidationError('ordered owner relationship would form a cycle')
        order.append((left, right))
