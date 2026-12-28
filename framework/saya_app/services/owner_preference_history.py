"""Only verified preference changes grant a dated predecessor to shared recall."""

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import timedelta
import re

from .chat_time_context import parse_time
from .memory_temporal_history import text_hash
from .owner_memory_scene import restricted_recall


KEY = 'owner_preference_predecessor'
_CHANGE = re.compile(r'^我(?:以前|过去|从前|曾经)(?:很|比较|挺)?'
                     r'(?P<old>不太喜欢|不喜欢|不太偏好|不偏好|喜欢|偏好)'
                     r'(?P<topic>[^，。！？!?；;]{2,60})[，,；;]\s*(?:但(?:是)?|不过)?'
                     r'(?:现在|如今)(?:我)?(?P<current>不再喜欢|不太喜欢|不喜欢|不再偏好|开始喜欢|喜欢|偏好)'
                     r'(?P<now_topic>[^，。！？!?；;]{0,60})[。！!]*$')
_UNSAFE = re.compile(r'记错|说错|从未|从没|假如|假设|如果|可能|也许|[？?「“”]')
_NEGATIVE = re.compile(r'不(?:再|太)?(?:喜欢|偏好)|讨厌')
_ACTIVE_CHANGE = ContextVar('owner_preference_change', default=None)


def preference_change(text):
    change = _CHANGE.fullmatch(text.strip()) if not _UNSAFE.search(text) else None
    if (change and change['old'].startswith('不') != change['current'].startswith('不')
            and change['now_topic'].rstrip('了').strip() in {'', change['topic'].rstrip('了').strip()}):
        return change
    return None


def agrees_with_past(item, change, subject):
    topic = change['topic'].rstrip('了').strip()
    origin = item.metadata.get('origin') or {}
    recorded = preference_change(item.canonical_text)
    negative = recorded['current'].startswith('不') if recorded else bool(_NEGATIVE.search(item.canonical_text))
    return (len(topic) >= 2 and item.kind == 'preference' and topic in item.canonical_text
            and negative == change['old'].startswith('不') and origin.get('verification') == 'verified'
            and origin.get('verified_subject') == str(subject))


@contextmanager
def bind_preference_change(current, text, fact, at, subject):
    change = preference_change(text)
    token = _ACTIVE_CHANGE.set((current.id, current.revision, text_hash(fact), at)
                               if current and change and agrees_with_past(current, change, subject) else None)
    try:
        yield
    finally:
        _ACTIVE_CHANGE.reset(token)


def mark_preference_change(metadata, previous, canonical_text):
    """Write the proof and the new start in the same revision as the updated fact."""
    metadata.pop(KEY, None)
    change = _ACTIVE_CHANGE.get()
    if not previous or not change or change[:3] != (previous.id, previous.revision, text_hash(canonical_text)):
        return None
    effective = parse_time(change[3])
    metadata[KEY] = {'revision': previous.revision, 'old_hash': text_hash(previous.canonical_text),
                     'current_hash': change[2], 'effective_at': effective.isoformat()}
    return effective.isoformat()


def is_verified_predecessor(current, previous):
    proof = current.metadata.get(KEY)
    return (isinstance(proof, dict) and previous.id == current.id and previous.kind == 'preference'
            and previous.lifecycle == 'active' and not previous.metadata.get('do_not_mention')
            and not restricted_recall(previous.metadata) and previous.sensitivity != 'secret'
            and all(getattr(current, key) == getattr(previous, key)
                    for key in ('scope_type', 'scope_id', 'subject', 'sensitivity'))
            and proof.get('revision') == previous.revision < current.revision
            and proof.get('old_hash') == text_hash(previous.canonical_text)
            and proof.get('current_hash') == text_hash(current.canonical_text)
            and proof.get('effective_at') == current.valid_from)


def predecessor_on_day(current, previous, day, *, reported_at, floor, report_query):
    reported, effective = parse_time(reported_at), parse_time(current.valid_from)
    start = parse_time(previous.valid_from) if previous.valid_from else reported
    end = parse_time(previous.valid_to) if previous.valid_to else None
    if end and len(previous.valid_to) == 10:
        end += timedelta(days=1)
    if not (reported and start and effective and reported.timestamp() > floor and effective.date() > day):
        return False
    if report_query:
        return reported.date() == day
    return start.date() <= day and (not end or day < end.date())
