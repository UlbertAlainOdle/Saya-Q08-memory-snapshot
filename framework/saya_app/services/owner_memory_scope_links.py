"""Resolve adjacent scope evidence in a verified owner turn."""

import re

from . import owner_memory_a_routes as routes
from . import owner_memory_mixed as mixed
from .owner_memory_coverage import _SCHEDULE_INSTANCE, _TEMPORARY_SCOPE, _TRIGGER
from .owner_observation_readonly import _REPORTED_FRAME

_LOCAL_BOUNDARY = re.compile(
    r'(?P<scope>[^，,。！？；;\n我]{2,64}?(?:之前|以后|之后|时候|期间|时|前|后))'
    r'(?P<action>我(?:总会|总是|一向|一直|通常|习惯|固定|一律)[^，,。！？；;\n]{2,100})'
)
_WORKFLOW = r'(?:这(?:个|套|一套)?(?:办法|做法|流程|规则|步骤)|(?:上述|以上)(?:的)?(?:这些|(?:两|二|三|四|五|六|七|八|九|十|[2-9]))?(?:步|项|步骤|流程|规则))'
_START = r'(?:从|自)(?:下次|下回|下一(?:批|轮|次)|明天|明日|下周|下个月|明年)(?:开始|起)'
_ACTIVATION = re.compile(
    rf'^{_WORKFLOW}\s*(?P<start>{_START})(?:都(?:如此|照做|照办)|执行|施行|生效|照做|照办|实施|一直照做)?$'
)
_ACTIVATION_LEAD = re.compile(rf'^{_WORKFLOW}\s*(?:从|自)')


def adjacent_scopes(source):
    """Pair a detached scope with a self-reported action carrying its own qualifier."""
    pairs = {}
    for i, action in source.segments.items():
        if i==1:
            continue
        lead = source.address(i-1)
        outer = source.quote(lead)
        match = _LOCAL_BOUNDARY.fullmatch(source.quote(action))
        if (match is None or not routes._INLINE_BOUNDARY.search(outer)
                or not source.same_sentence(lead,action)
                or routes._mode(outer) or not all(mixed.owner_span(source, span) for span in (lead,action))):
            continue
        qualifiers = (outer,match['scope'])
        if any(_TRIGGER.match(part) or _REPORTED_FRAME.search(part)
               or _TEMPORARY_SCOPE.match(part) or _SCHEDULE_INSTANCE.match(part) for part in qualifiers):
            continue
        local = routes.Ref(i,action.start+match.start('scope'),action.start+match.end('scope'))
        primary = routes.Ref(i,action.start+match.start('action'),action.end)
        pairs[i] = (lead, local, primary)
    return pairs


def activation_refs(source):
    return {i:ref for i,ref in source.segments.items()
            if _ACTIVATION_LEAD.match(source.quote(ref))}


def activation_spans(source, steps, references):
    """Bind a complete forward modifier to the one preceding, fully covered workflow."""
    applied = {}
    for i, ref in references.items():
        prior = source.segments.get(i-1)
        if prior is None or source.same_sentence(prior,ref):
            continue
        sentence = [member for index,member in source.segments.items()
                    if index<i and source.same_sentence(member,prior)]
        members = [(member.segment,steps[member.segment]) for member in sentence if member.segment in steps]
        if not members:
            continue
        declared = _ACTIVATION.fullmatch(source.quote(ref))
        following = source.segments.get(i+1)
        groups = {row['scope'] for _,row in members}
        covered = {key for key,_ in members} | {scope.segment for scope in groups if scope}
        if (declared is None or not mixed.owner_span(source,ref) or i+1 in references
                or (following is not None and source.same_sentence(ref,following))
                or len(groups)!=1 or None in groups or len(members)<2
                or covered!={part.segment for part in sentence}
                or any(key in applied for key,_ in members)):
            raise routes.ProposalError('composite_activation_unresolved')
        count = re.match(r'(?:上述|以上)(?:的)?([两二三四五六七八九十2-9])(?:步|项)',source.quote(ref))
        counts = dict(zip('二三四五六七八九十',range(2,11),strict=True)) | {'两':2}
        if count:
            stated = int(count[1]) if count[1].isdigit() else counts[count[1]]
            if len(members)!=stated:
                raise routes.ProposalError('composite_activation_count')
        span = ref.start+declared.start('start'),ref.start+declared.end('start')
        for key,_ in members:
            applied[key] = span
    return applied
