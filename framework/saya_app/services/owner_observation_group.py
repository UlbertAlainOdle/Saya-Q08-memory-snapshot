"""Resolve whole approved observation groups from the current authorized catalog."""

import re

from .owner_memory_endorsement import overview_topic
from .owner_memory_groups import MAX_GROUP_ITEMS


_OVERVIEW = re.compile(
    r'^\s*(?:先前|之前|上回|上次|此前)?(?:关于|有关)(?P<label>[^，,。！？!?；;]{2,60})'
    r'[，,](?=[^。！？!?；;]{1,80}(?:观察|看法))'
)
_APPROVED = re.compile(r'(?:已|曾经|之前|先前)(?:经|确实)?(?:经本人|被我|本人|我)?(?:认可|认同|确认|保存)')
_ENUMERATE = re.compile(r'哪(?:些|几点|几条|几项)|逐项|每项|分别|全部|所有')
_HAN = re.compile(r'[\u3400-\u9fff]+')
_PARTS = re.compile(r'和|与|及|、')


def explicit_overview_topic(text):
    if topic := overview_topic(text):
        return topic
    match = _OVERVIEW.match(text)
    return match['label'].strip() if match and _APPROVED.search(text) and _ENUMERATE.search(text) else ''


def _terms(text):
    return {chars[i:i+2] for chars in _HAN.findall(text) for i in range(len(chars)-1)}


def _matches(label, items):
    if any(label == item.metadata.get('joint_topic') for item in items):
        return True
    anchors = [part.removeprefix('我').strip() for part in _PARTS.split(label) if part.strip()]
    have = set().union(*(_terms(item.canonical_text) | _terms(item.metadata.get('joint_topic') or '')
                         for item in items))
    for anchor in anchors:
        parts = _terms(anchor)
        overlap = len(parts & have)
        if len(parts) < 2 or overlap < 2 or 3*overlap < 2*len(parts):
            return False
    return bool(anchors)


def _groups(items):
    by_group = {}
    for item in items:
        if item.predicate != 'endorsed_observation':
            continue
        meta = item.metadata.get('owner_group')
        group = meta.get('id') if isinstance(meta,dict) else None
        if isinstance(group,str) and group:
            by_group.setdefault(group,[]).append(item)
    return by_group


def _unique(selected):
    if len(selected)!=1:
        return (), 'ambiguous' if selected else 'missing'
    rows = selected[0]
    if not 2 <= len(rows) <= MAX_GROUP_ITEMS:
        return (), 'incomplete'
    return tuple(rows), 'found'


def resolve_group(label, items):
    return _unique([rows for rows in _groups(items).values() if _matches(label, rows)])


def resolve_revised_group(items, refs, store, now):
    """Follow subject-scoped evidence back to an active committed revision."""
    if store is None:
        return (), 'missing'
    current = {item.id:item.revision for item in items}
    verified = set()
    for source,key,version in refs:
        if current.get(key) != version:
            continue
        receipt = store.owner_revision_operation(source, now)
        if receipt and (receipt['memory_id'],receipt['result_revision']) == (key,version):
            verified.add(key)
    return _unique([rows for rows in _groups(items).values() if any(item.id in verified for item in rows)])
