"""Separate retention and attribution for one delivered owner turn."""

import json
import re

from . import owner_memory_a_routes as routes
from . import owner_memory_spoken as spoken
from .owner_memory_action_units import action_meaning
from .owner_memory_coverage import _TEMPORARY_SCOPE
from .owner_memory_groups import EvidenceSpan, GroupMeaning

KINDS = ('procedure', 'event', 'preference', 'identity', 'relationship', 'goal', 'knowledge', 'reflection')
SKIPPED = ('reported', 'request', 'background', 'uncertain')
PROMPT = """对本轮编号原话做一次记忆提议。先区分说话者和时间范围，再分配每个原文编号。
long 写本人已确定、在未来反复有用的做法或事实。每一步可独立修改就单列。action 逐字引主动作。scope 引必要的共同场景或动作自己的时间边界，可以来自同一句的另一段或主动作分句的前缀。限定只在未来出现某条件时执行，仍可属于长期。实际顺序明确时 after 指前一步的分句，否则填 0。特殊条件及效果分别引用 when 与 proof，效果只能约束实际对应的步骤。
recent 是一次性、待执行或有恢复条件的本人安排。parts 连续列出这件事的安排和恢复条件，plan 指明其中待执行或已改期的安排。不要因为说了“先”就当成长期。没有下一步的临时背景和仍未决定的事项跳过。
excluded 仅列未被 long 或 recent 使用的分句。转述第三方、小说或引文填 reported，当前问题或即时请求填 request，背景填 background，未决填 uncertain。提到第三方出现在条件里，并不把本人规则变成转述。不要把正在转述这个动作本身当作长期事实。
每个编号都必须得到交代。long 的多个动作可共享 scope，除此之外，同一证据不能同时落在 long、recent 或 excluded。在一轮内并存多种内容时分别给出它们，不能把陌生事项合入前一组。引用是 {at,quote}，quote 只选逐字子串。输出提议，不给用户回复，不改权限。"""

def record(**fields):
    return {'type': 'object', 'properties': fields, 'required': list(fields), 'additionalProperties': False}


def gate(condition, code):
    if not condition:
        raise routes.ProposalError(code)


def usable(source):
    return 1 <= len(source.segments) <= 20 and len(source.text) <= 1200


def contract(source):
    numbers = list(source.segments)
    address = {'type': 'integer', 'enum': numbers}
    ref = record(at=address, quote={'type': 'string', 'minLength': 2, 'maxLength': 320})
    durable = record(kind={'type': 'string', 'enum': list(KINDS)}, action=ref,
                     scope={'type': 'array', 'items': ref, 'maxItems': 4},
                     after={'type': 'integer', 'enum': [0, *numbers]},
                     effects={'type': 'array', 'items': record(when=address, proof=address), 'maxItems': 5})
    upcoming = record(parts={'type': 'array', 'items': address, 'minItems': 1, 'maxItems': 5}, plan=address)
    omitted = record(at=address, reason={'type': 'string', 'enum': list(SKIPPED)})
    return record(**{
        'long': {'type': 'array', 'items': durable, 'maxItems': 12},
        'recent': {'type': 'array', 'items': upcoming, 'maxItems': 5},
        'excluded': {'type': 'array', 'items': omitted, 'maxItems': len(numbers)},
    })


def dedicated_procedure(text):
    """Keep the existing action/exception contract when the clauses form its explicit structure."""
    if not spoken.fits(text):
        return False
    source = routes.Source(text, lambda _: True)
    scene = source.address(1)
    later_effects = [part for part in source.segments.values() if not source.same_sentence(scene, part)]
    if any(routes._mode(source.quote(effect)) and any(
            trigger.end <= effect.start and source.same_sentence(trigger, effect)
            for trigger in later_effects) for effect in later_effects):
        return True

    steps = []
    later = []
    for part in list(source.segments.values())[1:]:
        quote = source.quote(part)
        if not source.same_sentence(scene, part):
            later.append(part)
            continue
        action = routes._action_text(quote)
        try:
            _, prefix = routes._primary(source, part, action)
        except routes.ProposalError:
            return False
        if steps and not routes._SEQUENCE.search(prefix):
            return False
        steps.append(action)
    # A separate sentence without an action/condition linkage needs the mixed contract.
    for index, part in enumerate(later):
        quote = source.quote(part)
        if any(spoken.binding(quote, action) for action in steps):
            continue
        if not any(source.same_sentence(part, follow) and any(
                spoken.binding(source.quote(follow), action) for action in steps)
                for follow in later[index + 1:]):
            return False
    return bool(steps)


_ATTRIBUTED_TEXT = re.compile(
    r'(?:台词|对白|引文|原文|稿件)(?:里|中)(?:有(?:一[句段条])?|写着|写的是|说的是)'
)


# A first-person hearing/reading verb is not ownership of the following
# statement. Match the attribution before the reported subject rather than
# treating every occurrence of another person's name as disqualifying.
_REPORTED_PERSON = re.compile(
    r'(?:^(?:我(?:刚刚|刚才|之前|曾经|今天)?(?:听|听到|听见|看到|看见|读到)[^，。！？；]{0,24}?(?:说|讲|提到|表示|告诉|建议))'
    r'|^(?:我(?:的)?)?(?:同事|朋友|同学|室友|老师|家人|客户|其他人|他|她|他们|她们)[^，。！？；]{0,12}?(?:说|讲|提到|表示|告诉|建议|要求|希望|认为))'
    r'(?=[，,]?[\s]*(?:[我你他她]|别人|某人|自己|每次|以后|今后|通常|平时))'
)


def owner_span(source, span):
    from .owner_memory import _QUOTED

    quote = source.quote(span).strip()
    # Use the existing source guards and reject questions ending this span.
    tail = source.text[span.end:].lstrip()
    sentence = '，'.join(source.quote(part) for part in source.segments.values()
                        if source.same_sentence(*sorted((part, span), key=lambda ref: ref.start)))
    # Reports of authored dialogue are not self-assertions, including unquoted text.
    return bool(source.allowed(quote) and not routes._SOURCE_REPORT.match(quote)
                and not _ATTRIBUTED_TEXT.search(sentence)
                and not _REPORTED_PERSON.search(sentence)
                and not _QUOTED.search(quote) and not tail.startswith(('?', '？')))


def finite_span(text):
    mark = _TEMPORARY_SCOPE.match(text)
    if not mark:
        return False
    return not text[mark.end():].startswith(('起','开始','以后','之后','往后'))


def finite_step(source, full):
    """A preparatory step does not outlive the finite plan introducing it."""
    evidence = source.quote(full)
    if finite_span(evidence):
        return True
    action = routes._action_text(evidence)
    if not action or not routes._SEQUENCE.search(evidence.removesuffix(action).strip()):
        return False
    return any(ref.segment < full.segment and source.same_sentence(ref, full)
               and finite_span(source.quote(ref)) for ref in source.segments.values())


def interpret(data, source, current):
    gate(isinstance(data, dict) and data.keys() == {'long', 'recent', 'excluded'}, 'mixed_proposal_shape')
    long, recent, excluded = (data[key] for key in ('long', 'recent', 'excluded'))
    gate(all(isinstance(rows, list) for rows in (long, recent, excluded))
         and len(long) <= 12 and len(recent) <= 5 and len(excluded) <= len(source.segments), 'mixed_limits')
    ignored = {}
    for row in excluded:
        at, reason = routes._strict_row(row, ('at', 'reason'))
        gate(type(at) is int and at in source.segments and at not in ignored and reason in SKIPPED, 'mixed_exclusion')
        ignored[at] = reason

    def resolve(raw):
        at, quote = routes._strict_row(raw, ('at', 'quote'))
        gate(type(at) is int and at in source.segments and at not in ignored, 'mixed_evidence_excluded')
        full = source.address(at)
        text = source.quote(full)
        gate(isinstance(quote, str) and 2 <= len(quote) <= 320 and text.count(quote) == 1
             and quote == quote.strip() and owner_span(source, full) and source.allowed(quote),
             'mixed_evidence_address')
        start = full.start + text.index(quote)
        return routes.Ref(at, start, start + len(quote))

    timed = set()
    excerpts = []
    for item in recent:
        ids, plan = routes._strict_row(item, ('parts', 'plan'))
        gate(isinstance(ids, list) and 1 <= len(ids) <= 5
             and all(type(i) is int and i in source.segments and i not in ignored for i in ids)
             and ids == list(range(ids[0], ids[-1] + 1)) and not timed.intersection(ids)
             and type(plan) is int and plan in ids, 'mixed_recent_scope')
        parts = [source.address(i) for i in ids]
        gate(all(owner_span(source, ref) for ref in parts), 'mixed_recent_unverified')
        fragment = source.text[parts[0].start:parts[-1].end]
        gate(len(fragment) <= 320, 'mixed_recent_size')
        timed.update(ids)
        excerpts.append(fragment)

    plans = {}
    supporting = set()
    for item in long:
        kind, action, scopes, after, effects = routes._strict_row(item, ('kind', 'action', 'scope', 'after', 'effects'))
        gate(kind in KINDS and type(after) is int and isinstance(scopes, list) and len(scopes) <= 4
             and isinstance(effects, list) and len(effects) <= 5, 'mixed_rule_shape')
        head = resolve(action)
        scope = sorted((resolve(ref) for ref in scopes), key=lambda ref: ref.start)
        gate(head.segment not in timed and head.segment not in plans and
             all(ref.segment not in timed for ref in scope), 'mixed_claim_collision')
        gate(len(set(scope)) == len(scope) and all(
            (span.segment != head.segment or span.end <= head.start) for span in scope), 'mixed_scope_overlap')
        gate(not any(routes._mode(source.quote(span)) for span in scope), 'mixed_effect_as_scope')
        # Keep all modifiers of an action, including words that a proposed
        # substring could omit. Only explicitly evidenced prefixes may be moved.
        full = source.address(head.segment)
        gate(not (finite_step(source, full) or any(finite_span(source.quote(span)) for span in scope)),
             'mixed_temporary_as_durable')
        prefixes = [ref for ref in scope if ref.segment == head.segment]
        start = full.start
        for ref in prefixes:
            gate(not source.text[start:ref.start].strip(), 'mixed_uncovered_prefix')
            start = ref.end
        while start < head.start and source.text[start].isspace():
            start += 1
        complete = routes.Ref(head.segment, start, full.end)
        literal = source.quote(complete)
        gate(not routes._SOURCE_REPORT.match(literal.strip()) and source.allowed(literal), 'mixed_rule_unverified')
        for edge in effects:
            when_id, proof_id = routes._strict_row(edge, ('when', 'proof'))
            gate(type(when_id) is int and type(proof_id) is int and when_id in source.segments
                 and proof_id in source.segments and not ({when_id, proof_id} & (timed | ignored.keys())),
                 'mixed_effect_role')
            when, proof = source.address(when_id), source.address(proof_id)
            # A condition that immediately precedes and scopes this very
            # assertion is applicability, not a second effect on an old step.
            if proof_id == head.segment and when_id + 1 == proof_id:
                gate(source.same_sentence(when, proof) and owner_span(source, when)
                     and not routes._mode(source.quote(when)), 'mixed_applicability_unverified')
                if when not in scope:
                    scope.append(when)
                    scope.sort(key=lambda ref: ref.start)
                continue
            # A detached exception needs the original closed procedure
            # validator. Retain independent components without this rule.
            raise routes.ProposalError('mixed_detached_exception_not_verified')
        plans[head.segment] = (complete, kind, scope, after)
        supporting.update(ref.segment for ref in scope if ref.segment != head.segment)

    gate(not (plans.keys() & supporting), 'mixed_scope_action_collision')
    gate(plans.keys() | timed | ignored.keys() | supporting == source.segments.keys(),
         'mixed_unclassified_source')
    meanings = []
    for head, kind, scopes, after in plans.values():
        previous = plans.get(after)
        gate(not after or kind == 'procedure' and previous is not None and previous[1] == 'procedure'
             and previous[0].end <= head.start, 'mixed_unverified_predecessor')
        action = source.quote(head)
        scoped = '，'.join(source.quote(span).removeprefix('我') for span in scopes)
        if action.startswith('我们'):
            body = (f'{scoped}，' if scoped else '') + '用户的安排是“' + action + '”'
        else:
            body = (f'{scoped}，' if scoped else '') + '用户' + action.removeprefix('我')
        topic = (scoped or action)[:80]
        if kind == 'procedure':
            meanings.append(action_meaning((kind, topic, body + '。', head.span, tuple(s.span for s in scopes),
                previous[0].span if after else None, ()), current, semantics_version=2))
        else:
            gate(not after, 'mixed_fact_has_procedure_edges')
            proof = tuple(EvidenceSpan(current, *span.span, 'assertion') for span in [head, *scopes])
            meanings.append(GroupMeaning(kind, 'assertion', body + '。', topic, proof))
    combined = '\n'.join(excerpts)
    gate(len(combined) <= 320, 'mixed_recent_size')
    return tuple(meanings), combined


def interpret_components(data, source, current):
    try:
        meanings, recent = interpret(data, source, current)
        return meanings, recent, ()
    except routes.ProposalError as first_failure:
        original_reason = str(first_failure)
        if original_reason in {'mixed_proposal_shape', 'mixed_limits', 'mixed_exclusion',
                               'mixed_unclassified_source', 'mixed_claim_collision'}:
            raise

    groups = []
    excluded = {row['at']: row['reason'] for row in data['excluded']}
    for lane in ('long', 'recent'):
        for row in data[lane]:
            if lane == 'long':
                action, scopes, after, effects = [row[key] for key in ('action', 'scope', 'after', 'effects')]
                gate(isinstance(action, dict) and isinstance(scopes, list) and all(isinstance(ref, dict) for ref in scopes)
                     and type(after) is int and isinstance(effects, list) and all(isinstance(edge, dict) for edge in effects),
                     'mixed_component_shape')
                claimed = [action.get('at'), *(scope.get('at') for scope in scopes)]
                claimed.extend(value for edge in effects for value in (edge.get('when'), edge.get('proof')))
                if after:
                    claimed.append(after)
            else:
                claimed = row.get('parts')
                gate(isinstance(claimed, list), 'mixed_component_shape')
            gate(claimed and all(type(i) is int and i in source.segments for i in claimed), 'mixed_component_address')
            groups.append({'long': [row] if lane == 'long' else [], 'recent': [row] if lane == 'recent' else [],
                           'positions': set(claimed)})
    claimed = set().union(*(group['positions'] for group in groups))
    gate(claimed | excluded.keys() == source.segments.keys(), 'mixed_unclassified_source')

    def connected(left, right):
        for first in left['positions']:
            for second in right['positions']:
                earlier, later = sorted((first, second))
                if earlier == later or source.same_sentence(source.address(earlier), source.address(later)):
                    return True
        return False

    components = []
    for group in groups:
        linked = [part for part in components if connected(group, part)]
        for part in linked:
            group['positions'].update(part['positions'])
            group['long'].extend(part['long'])
            group['recent'].extend(part['recent'])
            components.remove(part)
        components.append(group)
    gate(len(components) > 1, original_reason)

    accepted, excerpts, rejected = [], [], []
    for part in components:
        keep = part['positions']
        remainder = [{'at': i, 'reason': excluded.get(i, 'background')} for i in source.segments
                     if i not in keep or i in excluded]
        subproposal = {'long': part['long'], 'recent': part['recent'], 'excluded': remainder}
        try:
            meanings, recent = interpret(subproposal, source, current)
        except routes.ProposalError as error:
            rejected.append((tuple(sorted(keep)), str(error)))
            continue
        accepted.extend(meanings)
        if recent:
            excerpts.append(recent)
    gate(accepted or excerpts, original_reason)
    combined = '\n'.join(excerpts)
    gate(len(combined) <= 320, 'mixed_recent_size')
    return tuple(accepted), combined, tuple(rejected)


async def propose(owner,current,instant,allowed):
    from . import owner_memory_frames as frames
    return await frames.propose(owner,current,instant,allowed)
