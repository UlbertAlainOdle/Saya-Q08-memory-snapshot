"""Candidate ranking for facts that have already passed owner authorization."""

import math
import re
from pathlib import Path

from .embedding_provider import EmbeddingProviderError, SentenceTransformerEmbeddingProvider
from .memory_v4.retrieval import MemoryRetriever
from .owner_memory_topics import named_topics, request_parts, topic_match, topic_terms


_TITLE = re.compile(r"《([^《》]{1,60})》")
_CALENDAR = re.compile(r"日程|行程|日历|预约")
_CLOCK_STYLE = re.compile(r"(?:24|12|二十四|十二)\s*小时(?:制|格式)")
_FORMAT_CALENDAR_TIME = re.compile(r"(?:写成|写为|记成|转换成)[^。！？?！]{0,18}(?:日程|行程|日历|预约)(?:的)?(?:时间|时刻)")


def schedule_format_fact(query, facts):
    """Apply an unambiguous clock format only to an explicit scheduling-format request."""
    if _CLOCK_STYLE.search(query) or not _FORMAT_CALENDAR_TIME.search(query):
        return None
    matching = [item.id for item in facts if item.kind == 'preference'
                and _CALENDAR.search(item.canonical_text) and _CLOCK_STYLE.search(item.canonical_text)]
    return matching[0] if len(matching) == 1 else None


def _rank(query, facts, semantic):
    titles = set(_TITLE.findall(query))
    named = bool(titles or named_topics(query))
    terms = topic_terms(query)

    def score(item):
        match_title = bool(titles & set(_TITLE.findall(item.canonical_text)))
        match_topic = bool(terms and topic_match(query, item.canonical_text))
        relevance = MemoryRetriever._relevance(query, item)
        vector = semantic.get(item.id, 0.0) if not named or match_title or match_topic else 0.0
        return (match_title, match_topic if named else False, relevance+vector*.35)

    return sorted(facts, key=score, reverse=True)


def rank_facts(query, facts, semantic=None):
    semantic = semantic or {}
    ranked = _rank(query, facts, semantic)
    parts = request_parts(query)
    if len(parts) == 1:
        return ranked

    # Give explicitly requested topics separate room within the candidate budget.
    priority = {}
    for part in parts:
        matching = [fact for fact in ranked if topic_match(part, fact.canonical_text)]
        for fact in _rank(part, matching, semantic)[:3]:
            priority[fact.id] = fact
    for fact in ranked:
        priority.setdefault(fact.id, fact)
    return list(priority.values())


def semantic_scores(query, facts, provider):
    """Use an already-loaded local model. Never download a model or call a service here."""
    if (not isinstance(provider, SentenceTransformerEmbeddingProvider)
            or not Path(provider.model_name).is_absolute()
            or not provider.status().get('model_loaded')):
        return {}
    pool = list(facts)[:32]
    if not pool:
        return {}
    try:
        vectors = provider.embed([query, *(item.canonical_text for item in pool)])
    except (EmbeddingProviderError, OSError, ValueError):
        return {}
    if len(vectors) != len(pool)+1:
        return {}
    base = vectors[0]
    norm = math.sqrt(sum(value*value for value in base))
    if not norm or not math.isfinite(norm):
        return {}
    scores = {}
    for item, vector in zip(pool, vectors[1:]):
        magnitude = math.sqrt(sum(value*value for value in vector))
        if len(vector) == len(base) and magnitude and math.isfinite(magnitude):
            similarity = sum(a*b for a, b in zip(base, vector))/(norm*magnitude)
            if math.isfinite(similarity) and similarity >= .35:
                scores[item.id] = min(1.0, similarity)
    return scores
