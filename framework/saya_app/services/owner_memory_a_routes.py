"""Compile position-backed proposals for the disposable memory host."""
from dataclasses import dataclass
import re

import httpx

from .owner_memory_action_units import action_meaning
from .owner_memory_coverage import _ACTION_HEAD, effect_mode
from .owner_memory_groups import EvidenceSpan, GroupMeaning
from .owner_memory_effect_scope import bound_operator, positive_step, return_operator


CONTROL_PROMPT = """当前文本是对话证据。判断这次用户本人是否要求 Saya 不将当前内容存为记忆。返回 {"kind":"deny|reported|unrelated|uncertain","quote":"用于判定的完整逐字分句"}。deny 必须是本人对这次记忆用途的直接约束。第三人称转述、引用中的话、讨论方案或在外部业务中停记不是对 Saya 的约束。分清不保存和不读取。quote 带上说话者或外层框架，原样引用。不能可靠区分时返回 uncertain。本任务不更改权限，也不生成答复。"""

_NEGATIVE = re.compile(r'不要|别|不(?:用|必|要|许|应|想|需)|无需|禁止|don.t|do not', re.I)
_MEMORY = re.compile(r'记忆|记住|记下|留存|留档|留到|留下|存档|留底|memor|retain|remember', re.I)


async def turn_opt_out(owner, text, known):
    """Consult A only for possible negative memory instructions, before enqueue."""
    if known:
        return True
    if not (_NEGATIVE.search(text) and _MEMORY.search(text)):
        return False
    try:
        data = await owner.classify_turn(CONTROL_PROMPT, {'current': text, 'speaker': 'owner'})
    except (OSError, ValueError, RuntimeError, httpx.HTTPError):
        return True
    if not isinstance(data, dict):
        return True
    quote = data.get('quote')
    if not isinstance(quote, str) or not quote.strip() or quote not in text:
        return True
    kind = data.get('kind')
    if kind in ('reported', 'unrelated'):
        return False
    return True


PROCEDURE_PROMPT = """读取本轮带编号的用户原话。编号是原文地址，不表示该段的角色。按 JSON 结构只返回提议。
procedures 包含本人明确而持续的流程。一组的 scene 是共享场景段号。每个 step 用 segment 指定主动作段，action 引用该段动作原文，after 填明确的直接前一步段号，没有前序填 0。先、再、最后的动作都要列出。
每个 condition 只报一个 trigger 地址。effects 列出该触发下的全部后果。proof 只写完整效果的段号。targets 复制对应主动作的 action 字段；原文完全相同才加 @段号。force 表示原话对动作的许可或义务，只选一个。「许可不做」是可选择不做，「必须不做」是明确禁止。「保持做法」只表示说话人照样会做，「必须照做」须有不能省略或必须做的明示。time 单独保留 proof 内明确暂时或延后的原话词组，没有该限制填空字符串。时间存在于触发而不在效果时仍填空字符串。anchors 只有倒装时才填能拼成主动作的两个原文词组，其余用空数组。
trigger 和 proof 通常直接用数字。仅在条件和效果写在同一段、没有分隔标点时，trigger 用 {"segment":段号,"through":"唯一的条件界标"}，对应 proof 用 {"segment":同一段号,"after":"同一界标"}。其他完整效果仍用数字。把这个条件的所有效果放在同一个 effects 中。
独立事实放 facts，按段编号，近期才有用则用 recent。unused 逐段交代其它内容（无关、转述、一次性、未决）。已经使用的段不得再填入 facts 或 unused。关键条件或主体不确定则整个流程标为未决。不要给用户答复。"""


class ProposalError(ValueError):
    pass


_SEGMENTS = re.compile(r'[^，,。！？!?；;、\r\n]+')
_IMPLICIT_CLAUSE_BREAK = re.compile(
    r'(?:情况下|之后|之前|期间|之际|时)(?=\s*(?:可以|可(?=不|暂|延|推)|能(?:够|不)|必须|仍|还是|就|则|应当|不必|无需))'
)
_HARD_BREAK = re.compile(r'[。！？!?；;\n]')
_INLINE_BOUNDARY = re.compile(r'(?:时|前|后|期间|情况下|之际)$')
_SEQUENCE = re.compile(r'(?:先|再|然后|接着|随后|最后|接下来)$')
_FINAL_STEP = re.compile(r'^(?:(?:我(?:们)?)?(?:会|要|就)?)?(?:最后|最终|接下来)')
_BEFORE = re.compile(r'^(?:(?:但(?:是)?|不过|然而|却)\s*)?(?:我(?:们)?\s*)?')
_SOURCE_REPORT = re.compile(r'^(?:有人|听说|据说|据传|他|她|他们|她们|人家|同事|朋友|原文|假设|如果我想|举个例子)')
_ORDINAL = re.compile(r'(?:第)([一二三四五六七八九十]|[1-9][0-9]?)(?:步|项|个动作)')
_DEFER = re.compile(r'^(?:(?:就|才|也)?(?:可(?:以)?|允许)?(?:先不|暂(?:时|且)?不|暂缓|稍后(?:再)?|延后|推迟|晚(?:点|些|一点|一些)(?:再)?|等.{1,10}再))')
_MANDATORY = re.compile(r'^(?:也|仍然?|依然|照常|还是)?(?:得|必须|需要|应当|要|须)')
_EXPLICIT_REQUIREMENT = re.compile(r'(?:仍然?|依然|还是)(?:得|必须|需要|应当|要|须)')
_NEGATED = re.compile(r'^(?:也|就|还是|仍然?|照样|照常)?(?:不能|不得|禁止|别|不要|不再|不可以)(?!不|省略|省掉|跳过)')
_CONTINUE = re.compile(r'(?:仍然?|依然|依旧|照常|照样|还是|继续)')
_INFIX_MODAL = re.compile(r'(?:也|都|仍然?|依然|依旧|照常|照样|还是|继续|会|须|得|要|必须|需要|应当)+')
_MODES = {'continues', 'cannot_skip', 'may_skip_if', 'may_defer_if', 'must_skip'}
_FORCE = {'保持做法':'continues','必须照做':'cannot_skip','许可不做':'may_skip_if','必须不做':'must_skip'}
_DISPOSITIONS = {'unrelated', 'reported', 'temporary', 'uncertain'}
_FACT_KINDS = {'preference', 'event', 'knowledge'}


def segment_spans(text):
    for part in _SEGMENTS.finditer(text):
        start, end = part.span()
        for separator in _IMPLICIT_CLAUSE_BREAK.finditer(text, start, end):
            if start < separator.end() < end:
                yield start, separator.end()
                start = separator.end()
        yield start, end


def numbered_text(text):
    output, cursor = [], 0
    for number, (start, end) in enumerate(segment_spans(text), 1):
        output.extend((text[cursor:start], f'[{number}]', text[start:end]))
        cursor = end
    output.append(text[cursor:])
    return ''.join(output)


def proposal_schema():
    def record(**fields):
        return {'type':'object', 'properties':fields, 'required':list(fields), 'additionalProperties':False}

    def rows(items, limit):
        return {'type':'array', 'items':items, 'maxItems':limit}

    integer = {'type':'integer', 'minimum':0, 'maximum':80}
    address = {'type':'integer', 'minimum':1, 'maximum':80}
    literal = {'type':'string'}
    before = {'anyOf':[address, record(segment=address, through=literal)]}
    after = {'anyOf':[address, record(segment=address, after=literal)]}
    effect = record(proof=after, targets=rows(literal, 12), force={'enum':list(_FORCE)}, time=literal, anchors=rows(literal, 2))
    return record(
        procedures=rows(record(scene=address, steps=rows(record(segment=address, action=literal, after=integer), 12),
                               conditions=rows(record(trigger=before, effects=rows(effect, 18)), 18)), 12),
        facts=rows(record(segment=address, tier={'enum':['long_term','recent']}, kind={'enum':sorted(_FACT_KINDS)},
                          body=literal), 12),
        unused=rows(record(segment=address, reason={'enum':sorted(_DISPOSITIONS)}), 80),
    )


def _strict_row(row, keys):
    if not isinstance(row, dict) or row.keys() != set(keys):
        raise ProposalError('invalid_named_record')
    return [row[key] for key in keys]


def _action_text(value):
    return _ACTION_HEAD.sub('', _FINAL_STEP.sub('', value.strip(), count=1), count=1).strip()


def _procedure_rows(group, source, literal_effects):
    scene, steps, conditions = _strict_row(group, ('scene', 'steps', 'conditions'))
    if not isinstance(steps, list) or not isinstance(conditions, list):
        raise ProposalError('unverified_steps_or_conditions')
    parsed_steps = [_strict_row(step, ('segment','action','after')) for step in steps]
    inventory = []
    for segment, action, _ in parsed_steps:
        if type(segment) is not int or not isinstance(action, str):
            raise ProposalError('invalid_step')
        inventory.append((segment, _action_text(action)))
    parsed_conditions = {}
    for condition in conditions:
        trigger, effects = _strict_row(condition, ('trigger','effects'))
        if not isinstance(effects, list):
            raise ProposalError('invalid_condition')
        parsed = []
        for effect in effects:
            proof, targets, force, time, anchors = _strict_row(effect, ('proof','targets','force','time','anchors'))
            if (not isinstance(targets, list) or not targets or not isinstance(anchors, list) or len(anchors)>2
                    or not isinstance(force,str) or force not in (*_FORCE, '仅原文') or not isinstance(time,str)):
                raise ProposalError('invalid_effect_shape')
            mode = 'source_condition' if force == '仅原文' else _FORCE[force]
            addressed = source.address(proof, side='after')
            effect_text = source.quote(addressed)
            if time:
                if mode != 'may_skip_if' or not time.strip() or effect_text.count(time) != 1:
                    raise ProposalError('unverified_time_qualifier')
                mode = 'may_defer_if'
            resolved = []
            for target in targets:
                if not isinstance(target,str) or not target.strip():
                    raise ProposalError('invalid_target_address')
                action, separator, index = target.partition('@')
                action = _action_text(action)
                matches = [key for key, name in inventory
                           if name == action and (not separator or str(key) == index)]
                if not matches and not separator and len(action) >= 2 and effect_text.count(action) == 1:
                    # A noun or a full effect quote can name this target only
                    # when the whole effect independently identifies one full
                    # action and the supplied hint selects part (or all) of it.
                    direct = [(key,name) for key,name in inventory if name and name in effect_text]
                    if len(direct) == 1 and (action in direct[0][1] or direct[0][1] in action):
                        matches = [direct[0][0]]
                if len(matches) != 1:
                    raise ProposalError('invalid_target_address')
                resolved.extend(matches)
            if mode == 'source_condition' and (
                    type(proof) is not int or len(resolved) != 1 or (proof, resolved[0]) not in literal_effects):
                raise ProposalError('unauthorized_source_condition')
            parsed.append([proof, resolved, mode, anchors or None, time])
        ref = source.address(trigger, side='through', allow_segment_end=True)
        if isinstance(trigger, dict) and ref == source.address(ref.segment):
            # A complete trigger needs no same-segment tail. Each separate effect
            # must be in the same sentence, after the trigger, without a gap.
            effect_addresses = [source.address(row[0], side='after') for row in parsed]
            sequence = sorted(ref.segment for ref in effect_addresses)
            if (not sequence or sequence != list(range(ref.segment + 1, ref.segment + 1 + len(sequence)))
                    or any(not source.same_sentence(ref, effect) for effect in effect_addresses)
                    or any(isinstance(row[0], dict) for row in parsed)):
                raise ProposalError('unverified_full_segment_trigger')
            trigger = ref.segment
        if ref not in parsed_conditions:
            parsed_conditions[ref] = [trigger, parsed]
        else:
            parsed_conditions[ref][1].extend(parsed)
    groups = list(parsed_conditions.items())
    for index, (trigger_ref, (_, rows)) in enumerate(groups):
        next_ref = groups[index + 1][0] if index + 1 < len(groups) else None
        placed = [(source.address(row[0], side='after'), row) for row in rows]
        if any(ref.start < trigger_ref.end or not source.same_sentence(trigger_ref, ref)
               or (next_ref is not None and ref.end > next_ref.start) for ref, _ in placed):
            raise ProposalError('crossed_condition')
        placed.sort(key=lambda pair: pair[0].start)
        if any(left.end > right.start for (left, _), (right, _) in zip(placed, placed[1:])):
            raise ProposalError('position_reused')
        rows[:] = [row for _, row in placed]
    return {'scene':scene,'steps':parsed_steps,'conditions':list(parsed_conditions.values())}


@dataclass(frozen=True)
class Ref:
    segment: int
    start: int
    end: int

    @property
    def span(self):
        return self.start, self.end


class Source:
    def __init__(self, text, allowed):
        self.text = text
        self.allowed = allowed
        self.segments = {
            index: Ref(index, start, end)
            for index, (start, end) in enumerate(segment_spans(text), 1)
        }
        self.used = {}

    def address(self, value, *, side=None, allow_segment_end=False):
        if type(value) is int and value in self.segments:
            return self.segments[value]
        if not isinstance(value, dict) or not side or set(value) not in (
            {'segment', side}, {'segment', side, 'occurrence'},
        ):
            raise ProposalError('unverified_address')
        base = self.address(value.get('segment'))
        delimiter, ordinal = value[side], value.get('occurrence')
        if not isinstance(delimiter, str) or not delimiter.strip() or len(delimiter) > 32:
            raise ProposalError('unverified_boundary')
        matches = list(re.finditer(re.escape(delimiter), self.quote(base)))
        if ordinal is None and len(matches) == 1:
            ordinal = 1
        if type(ordinal) is not int or not 1 <= ordinal <= len(matches):
            raise ProposalError('ambiguous_boundary')
        boundary = base.start + matches[ordinal-1].end()
        if boundary >= base.end:
            if allow_segment_end and side == 'through':
                return base
            raise ProposalError('empty_effect')
        return Ref(base.segment, base.start, boundary) if side == 'through' else Ref(base.segment, boundary, base.end)

    def quote(self, ref):
        return self.text[ref.start:ref.end]

    def consume(self, ref, purpose):
        other = self.used.setdefault(ref.segment, [])
        if any(ref.start < item.end and item.start < ref.end for item, _ in other):
            raise ProposalError('position_reused')
        if purpose != 'unused' and not self.allowed(self.quote(ref)):
            raise ProposalError('source_not_allowed')
        other.append((ref, purpose))

    def same_sentence(self, left, right):
        return not _HARD_BREAK.search(self.text[left.end:right.start])

    def complete(self):
        for key, base in self.segments.items():
            cursor = base.start
            for ref, _ in sorted(self.used.get(key, ()), key=lambda row: row[0].start):
                if cursor != ref.start:
                    raise ProposalError('uncovered_source')
                cursor = ref.end
            if cursor != base.end:
                raise ProposalError('uncovered_source')


def _primary(source, address, quote):
    units = tuple(re.finditer(re.escape(quote), source.quote(address)))
    if len(units) != 1:
        raise ProposalError('missing_or_repeated_action_address')
    match, = units
    prefix = source.quote(address)[:match.start()].strip()
    suffix = source.quote(address)[match.end():].strip()
    if suffix or not positive_step(prefix, quote):
        raise ProposalError('action_missing_subject_or_scope')
    return (address.start + match.start(), address.start + match.end()), prefix


def _mode(proof):
    text = _BEFORE.sub('', proof.strip(), count=1)
    if _DEFER.match(text) and not re.search(r'才可(?:以)?|只有.{0,12}才', text):
        return 'may_defer_if'
    if literal := effect_mode(proof):
        if literal == 'continues' and (_MANDATORY.match(text) or _EXPLICIT_REQUIREMENT.search(text)):
            return 'cannot_skip'
        return literal
    if _NEGATED.match(text):
        return 'must_skip'
    if _MANDATORY.match(text):
        return 'cannot_skip'
    if _CONTINUE.search(text) and not re.search(r'不|没|未|勿|别|禁止', text):
        return 'cannot_skip' if _EXPLICIT_REQUIREMENT.search(text) else 'continues'
    return None


def _targets(effect, actions, targets, evidence):
    direct = {key for key, (action, _, _) in actions.items() if action in effect}
    returns = {key for key, (action, _, _) in actions.items()
               if any(return_operator(effect, action, mode) for mode in _MODES)}
    if returns:
        if len(returns) != 1 or (direct | returns) != targets or evidence is not None:
            raise ProposalError('effect_target_not_proven')
        return
    if direct:
        if direct != targets:
            raise ProposalError('effect_wrong_target')
        if len(direct) > 1:
            sites = sorted((effect.index(actions[key][0]),actions[key][0]) for key in direct)
            if any(not re.fullmatch(r'\s*(?:以及|和|与|及|并且|并)\s*',effect[left+len(action):right])
                   for (left,action),(right,_) in zip(sites,sites[1:])):
                raise ProposalError('shared_effect_scope_unclear')
        if evidence is None or (len(evidence) == 1 and any(
            evidence[0] == actions[key][0] for key in direct
        )):
            return
    if isinstance(evidence, list) and len(evidence) == 2 and all(
        isinstance(word, str) and word.strip() and effect.count(word) == 1 for word in evidence
    ):
        left, right = evidence
        matches = {key for key, (action, _, _) in actions.items() if action in (left + right, right + left)}
        if len(matches) == 1 and matches == targets:
            return
    if evidence is None:
        literal = _BEFORE.sub('', effect.strip(), count=1)
        matches = set()
        for key, (action, _, _) in actions.items():
            for cut in range(1, len(action)):
                verb, obj = action[:cut], action[cut:]
                if literal.startswith(obj) and literal.endswith(verb):
                    operator = literal[len(obj):-len(verb)]
                    if _INFIX_MODAL.fullmatch(operator) and _mode(operator) in {'continues', 'cannot_skip'}:
                        matches.add(key)
        if len(matches) == 1 and matches == targets:
            return
        ordinal = _ORDINAL.search(effect)
        if ordinal:
            label = ordinal[1]
            index = int(label) if label.isdecimal() else '一二三四五六七八九十'.index(label) + 1
            if 0 < index <= len(actions) and {list(actions)[index-1]} == targets:
                return
        if len(actions) == 1 and re.search(r'(?:这|该)(?:一)?步', effect):
            return
    raise ProposalError('effect_target_not_proven')


def _procedure(source, group, current):
    if not isinstance(group, dict) or set(group) != {'scene', 'steps', 'conditions'}:
        raise ProposalError('unverified_group_shape')
    scene = source.address(group['scene'])
    scope = source.quote(scene)
    if _SOURCE_REPORT.match(scope.strip()):
        raise ProposalError('reported_scope')
    steps, conditions = group['steps'], group['conditions']
    if not isinstance(steps, list) or not 1 <= len(steps) <= 12 or not isinstance(conditions, list):
        raise ProposalError('unverified_steps_or_conditions')
    source.consume(scene, 'scene')
    actions = {}
    last_address = scene
    for step in steps:
        if (not isinstance(step, list) or len(step) != 3 or type(step[0]) is not int
                or not isinstance(step[1], str) or not 1 <= len(step[1].strip()) <= 160
                or type(step[2]) is not int):
            raise ProposalError('invalid_step')
        key, quote, previous = step
        quote = _action_text(quote)
        if not quote:
            raise ProposalError('invalid_step')
        address = source.address(key)
        if address.start < last_address.end or key in actions or not source.same_sentence(scene, address):
            raise ProposalError('action_cross_scene_or_order')
        span, prefix = _primary(source, address, quote)
        if previous != (last_address.segment if actions and _SEQUENCE.search(prefix) else 0):
            raise ProposalError('order_conflict')
        source.consume(address, 'step')
        actions[key] = (quote, span, previous)
        last_address = address
    bounds = {key: [] for key in actions}
    effect_count = 0
    for group in conditions:
        if not isinstance(group, list) or len(group) != 2 or not isinstance(group[1], list) or not group[1]:
            raise ProposalError('invalid_condition')
        address, effects = group
        trigger = source.address(address, side='through')
        if isinstance(address, dict) and not _INLINE_BOUNDARY.search(source.quote(trigger).strip()):
            raise ProposalError('unverified_inline_trigger_boundary')
        if trigger.start < last_address.end:
            raise ProposalError('unordered_trigger')
        source.consume(trigger, 'condition')
        last_address = trigger
        for row in effects:
            if not isinstance(row, list) or len(row) != 5:
                raise ProposalError('invalid_effect')
            address, target, mode, anchors, time = row
            effect = source.address(address, side='after')
            ids = target if isinstance(target, list) else [target]
            if (not ids or any(type(key) is not int or key not in actions for key in ids)
                    or len(set(ids)) != len(ids) or not isinstance(mode, str) or mode not in (*_MODES, 'source_condition')):
                raise ProposalError('invalid_target_or_mode')
            if any(effect.start < prior.end and prior.start < effect.end
                   for prior, _ in source.used.get(effect.segment, ())):
                raise ProposalError('position_reused')
            if not source.same_sentence(trigger, effect) or effect.start < last_address.end:
                raise ProposalError('crossed_condition')
            if isinstance(address, dict) and (effect.segment != trigger.segment or effect.start != trigger.end):
                raise ProposalError('unmatched_shared_boundary')
            proof = source.quote(effect)
            _targets(proof, actions, set(ids), anchors)
            if mode == 'source_condition':
                from .owner_memory_spoken import binding, eligible
                action = actions[ids[0]][0]
                if (time or not eligible(proof, action)
                        or (anchors or []) != binding(proof, action)[0]
                        or any(binding(proof, entry[0]) for key, entry in actions.items() if key not in ids)):
                    raise ProposalError('unverified_source_condition')
            else:
                operator = bound_operator(proof, [actions[key][0] for key in ids], mode)
                if operator is None:
                    raise ProposalError('mode_conflict')
                if time and time not in (operator.groupdict().get('temporal') or ''):
                    raise ProposalError('unverified_time_qualifier')
            source.consume(effect, 'effect')
            for key in ids:
                bounds[key].append((mode, trigger.span, effect.span))
            effect_count += len(ids)
            last_address = effect
    units = []
    for key, (action, primary, previous) in actions.items():
        conditions = ''.join('；' + source.text[slice(*when)] + '，' + source.text[slice(*proof)]
                             for _, when, proof in bounds[key])
        body = '用户' + scope.removeprefix('我') + '，' + action + conditions + '。'
        after = actions[previous][1] if previous else None
        version = 3 if any(mode == 'source_condition' for mode, _, _ in bounds[key]) else 2
        units.append(action_meaning(('procedure', scope[:80], body, primary, (scene.span,),
                                     after, tuple(bounds[key])), current, semantics_version=version))
    return units, effect_count, (scene, {quote for quote, _, _ in actions.values()})


def _unconsumed_effect(source, procedures):
    if not procedures:
        return False
    # A new verified scene ends the preceding scope. A sentence boundary
    # alone cannot hide an entire omitted trigger/effect pair.
    for index, (scene, actions) in enumerate(procedures):
        limit = procedures[index+1][0].start if index+1 < len(procedures) else len(source.text)
        for references in source.used.values():
            for ref, purpose in references:
                if scene.end <= ref.start < limit and purpose in {'unused', 'fact'}:
                    proof = source.quote(ref)
                    if _mode(proof) is not None and any(action in proof for action in actions):
                        return True
    return False


def meanings_from_a(data, text, current, allowed, *, literal_effects=frozenset()):
    if not isinstance(data, dict) or set(data) != {'procedures', 'facts', 'unused'}:
        raise ProposalError('proposal_shape')
    procedures, facts, unused = (data[key] for key in ('procedures', 'facts', 'unused'))
    if not all(isinstance(parts, list) for parts in (procedures, facts, unused)):
        raise ProposalError('proposal_shape')
    if len(procedures) + len(facts) > 12 or len(unused) > 80:
        raise ProposalError('proposal_limits')
    source = Source(text, allowed)
    units, effect_count, scopes = [], 0, []
    for group in procedures:
        meanings, n, scope = _procedure(source, _procedure_rows(group,source,literal_effects), current)
        units.extend(meanings)
        effect_count += n
        scopes.append(scope)
    if len(units) + len(facts) > 12 or effect_count > 18:
        raise ProposalError('proposal_limits')
    recent = []
    for item in facts:
        if not isinstance(item, dict) or set(item) != {'segment', 'tier', 'kind', 'body'}:
            raise ProposalError('invalid_fact')
        evidence = source.address(item['segment'])
        source.consume(evidence, 'fact')
        body, tier, kind = (item[key] for key in ('body', 'tier', 'kind'))
        if not isinstance(kind, str) or kind not in _FACT_KINDS:
            raise ProposalError('invalid_fact')
        if tier == 'recent':
            recent.append(source.quote(evidence))
        elif tier == 'long_term' and isinstance(body, str) and body.startswith('用户') and allowed(body):
            units.append(GroupMeaning(kind, 'assertion', body, '',
                                      (EvidenceSpan(current, *evidence.span, 'assertion'),)))
        else:
            raise ProposalError('invalid_fact')
    for row in unused:
        address, reason = _strict_row(row, ('segment', 'reason'))
        if not isinstance(reason, str) or reason not in _DISPOSITIONS:
            raise ProposalError('invalid_disposition')
        source.consume(source.address(address), 'unused')
    source.complete()
    if _unconsumed_effect(source, sorted(scopes, key=lambda row:row[0].start)):
        raise ProposalError('unconsumed_procedure_or_condition')
    entries = sorted((ref.start, ref.end, kind, ref) for group in source.used.values() for ref, kind in group)
    domain = None
    last = None
    for _, _, purpose, ref in entries:
        if last is not None and not source.same_sentence(last, ref):
            domain = None
        if purpose in {'scene', 'condition'}:
            domain = purpose
        elif domain and purpose in {'unused', 'fact'}:
            raise ProposalError('unconsumed_procedure_or_condition')
        last = ref
    return tuple(units), '\n'.join(recent)
