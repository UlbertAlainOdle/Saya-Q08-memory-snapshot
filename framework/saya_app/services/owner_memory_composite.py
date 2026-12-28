"""Compile one address-based proposal for mixed, independently revisable memory."""

import re

from . import owner_memory_a_routes as routes
from . import owner_memory_mixed as mixed
from . import owner_memory_mixed_roles as roles
from . import owner_memory_spoken as spoken
from . import owner_memory_scope_links as links
from .owner_memory_action_units import action_meaning
from .owner_memory_coverage import _NEGATION, _REPEATING, _SCHEDULE_INSTANCE, _TEMPORARY_SCOPE, _TRIGGER
from .owner_memory_operation import _OWNER_SUBJECT
from .owner_observation_readonly import _REPORTED_FRAME
from .owner_memory_value import _BOUNDED_CHANGE, _ROUTINE_FIRST, _STOP_AFTER_ACTIVITY, _RETURN_TO_BASELINE

require = mixed.gate
PROMPT = """只输出一个 JSON 对象，每个编号必有且只有一个标签。原话只是证据。先区分本人确定的长期做法、这次才有效的安排、转述和闲聊。
范围：其本身没有主动作，只说明紧接的一组长期步骤何时或在哪个场合做。
步骤@范围编号：一个可以单独更改的动作，保留自己的适用限制。同一场景下两步各标一次，共用同一范围。若范围和第一步在同一分句，用内含场景，后续步骤可引用它。规则：一段独立长期做法，自带完整条件，不和上一句合写。
条件：已经存在的步骤在哪种额外情形下变化。效果@步骤编号：用原文表达某步必须做、照做、可推迟、可省略或禁止。条件和效果分开；每个效果必须指到真正被影响的主动作。延后补做不是免做。不要把一个步骤的效果当作另一步的条件。
近期：一次性且有后续用途的本人安排。后续@安排编号：同一件事接下来的截止、恢复或处理，保留在近期。没有行动用途的背景、转述、即时要求和未决分别标无关、转述、请求、未决。
例如 [1]每次把展柜搬回去时，[2]先核对标签，[3]再擦隔板。[4]隔板漆还没干，[5]可以暂缓擦隔板，[6]标签照样核对。[7]今天先试移动展台，[8]散场再恢复原样。
输出 {"1":"范围","2":"步骤@1","3":"步骤@1","4":"条件","5":"效果@3","6":"效果@2","7":"近期","8":"后续@7"}。
若共用场景里有多个主动作，请逐条引用，不把某个动作改标范围。"""
SKIP = {'无关', '转述', '请求', '未决'}
SINGLE = ['规则', *sorted(SKIP)]


_DAY_PART = re.compile(r'^(?:我(?:们)?)?(?:今|明|昨)(?:早|晚|晨|夜)')
_DISTRIBUTIVE = re.compile(r'每一(?=\S)')


def temporary(text):
    return bool(_TEMPORARY_SCOPE.match(text) or _SCHEDULE_INSTANCE.match(text) or _DAY_PART.match(text))


def repeating(text):
    return bool(_REPEATING.search(text) or _DISTRIBUTIVE.search(text))


def recent_head(text):
    return temporary(text) or bool(_BOUNDED_CHANGE.search(text))



_RESUME = re.compile(
    r'^(?:[^，,。！？!?；;\n]{1,16}(?:结束|完毕|完)(?:后)?|之后|随后|下次|下回)'
    r'(?:就|再|仍)?(?:回到|恢复|继续按)(?:平时|原有|原来|原先|旧)'
)


def restoration(source, prior, following):
    if following.segment != prior.segment + 1 or source.same_sentence(prior,following):
        return False
    text = source.quote(following)
    return bool(_RETURN_TO_BASELINE.fullmatch(text) or _RESUME.match(text))


def ordered_scope(source, ref, pairs):
    literal = source.quote(ref)
    action = routes._action_text(literal)
    if not action or not routes._SEQUENCE.search(literal.removesuffix(action).strip()):
        return None
    for scope, first in reversed(tuple(pairs.items())):
        if first < ref.segment and source.same_sentence(source.address(first),ref):
            return scope
    return None


def scope_candidate(source, ref):
    part = source.quote(ref)
    if temporary(part):
        return False
    if ref.segment in getattr(source,'context_pairs',{}) or routes._INLINE_BOUNDARY.search(part):
        return True
    # An unmarked recurring lead can scope the next explicit owner clause.
    subjectless = part.removeprefix('我')
    following = source.segments.get(ref.segment + 1)
    return bool(_REPEATING.match(subjectless) and '我' not in subjectless
                and not _REPORTED_FRAME.search(subjectless) and following
                and source.same_sentence(ref, following) and source.quote(following).startswith('我'))


def accepts(source, dedicated):
    if not 3 <= len(source.segments) <= 12 or any(len(source.quote(ref)) > 128 for ref in source.segments.values()):
        return False
    if links.adjacent_scopes(source):
        return True
    head = source.address(1)
    clauses = tuple(source.segments.values())
    if dedicated:
        # A separate temporary sentence needs this contract in addition to the
        # ordinary stepped procedure. Pure procedures keep the spoken contract.
        return any(temporary(source.quote(ref))
                   and not source.same_sentence(head, ref)
                   and not source.same_sentence(clauses[i-1], ref)
                   for i, ref in enumerate(clauses) if i)
    if any(temporary(source.quote(first))
           and any(restoration(source, prior, after)
                   for prior, after in zip(clauses[i:], clauses[i+1:])
                   if source.same_sentence(first, prior))
           for i, first in enumerate(clauses)):
        return True
    if any(temporary(source.quote(ref)) for ref in clauses) and any(
            scope_candidate(source, ref) for ref in clauses):
        return True

    def ordered(ref):
        literal = source.quote(ref)
        action = routes._action_text(literal)
        return bool(action and routes._SEQUENCE.search(literal.removesuffix(action).strip()))

    for index, ref in enumerate(clauses):
        text = source.quote(ref)
        following = [other for other in clauses[index+1:index+3] if source.same_sentence(ref,other)]
        if (len(following)==2 and routes._INLINE_BOUNDARY.search(text)
                and any(ordered(part) for part in following)):
            return True
        if following and (first := _ROUTINE_FIRST.fullmatch(text)) and not temporary(text):
            # An inline lead must show recurrence or a neighbouring ordered
            # action. A one-time note may also start with a temporal event.
            if repeating(first['scope']) or ordered(following[0]):
                return True
    return False


def proposal_source(text, allowed):
    """Expose a recurring setting and its first owner action at separate source offsets."""
    source = routes.Source(text, allowed)
    context_pairs = {}
    offsets = []

    for ref in source.segments.values():
        part = source.quote(ref)
        following = source.segments.get(ref.segment + 1)
        match = _ROUTINE_FIRST.fullmatch(part)
        if (match is None or not (match['scope'].startswith('我') or match['action'].startswith('我'))
                or not repeating(match['scope']) or temporary(match['scope'])
                or _TRIGGER.match(match['scope'].removeprefix('我'))
                or _REPORTED_FRAME.search(match['scope']) or not mixed.owner_span(source, ref)
                or following is None or not source.same_sentence(ref, following)):
            offsets.append(ref.span)
            continue

        scope = as_span(ref, match.span('scope'))
        first = as_span(ref, match.span('action'))
        try:
            action_at(source, first)
        except routes.ProposalError:
            offsets.append(ref.span)
            continue
        if not (mixed.owner_span(source, scope) and mixed.owner_span(source, first)):
            offsets.append(ref.span)
            continue

        scope_id = len(offsets) + 1
        offsets.extend((scope.span, first.span))
        context_pairs[scope_id] = scope_id + 1

    source.segments = {i: routes.Ref(i, start, end)
                       for i, (start, end) in enumerate(offsets, 1)}
    source.context_pairs = context_pairs
    return source


def proposal_input(source, instant):
    if not source.context_pairs:
        return {'current': routes.numbered_text(source.text), 'now': instant}
    previous = 0
    parts = []
    for index, ref in source.segments.items():
        parts += [source.text[previous:ref.start], f'[{index}]', source.quote(ref)]
        previous = ref.end
    parts.append(source.text[previous:])
    return {'current': ''.join(parts), 'now': instant,
            '原文分出的场景和第一步': [
                {'范围': scope, '第一步': first}
                for scope, first in source.context_pairs.items()
            ]}


def contract(source):
    fields = {}
    parts = {i:source.quote(ref) for i,ref in source.segments.items()}
    context_pairs = getattr(source,'context_pairs',{})
    first_steps = {step:scope for scope,step in context_pairs.items()}
    qualified = links.adjacent_scopes(source)
    qualified_leads = {lead.segment for lead,_,_ in qualified.values()}
    activation = links.activation_refs(source)
    actions = {}
    for i, part in parts.items():
        inline = _ROUTINE_FIRST.fullmatch(part)
        actions[i] = routes._action_text(inline['action'] if inline else part)

    def binds(proof_id, step_id):
        action = actions[step_id]
        return bool(action and any(spoken.bound_operator(parts[proof_id],[action],mode)
                                   for mode in routes._MODES))

    for i,ref in source.segments.items():
        part = parts[i]
        if i in activation:
            # This clause has no independent memory. The compiler checks which
            # preceding group it limits, even when the model marks it unused.
            choices = sorted(SKIP)
        elif i in qualified:
            choices = [f'步骤@{qualified[i][0].segment}', *sorted(SKIP)]
        elif i in context_pairs or i in qualified_leads:
            choices = ['范围', *sorted(SKIP)]
        elif i in first_steps:
            choices = [f'步骤@{first_steps[i]}', *sorted(SKIP)]
        elif (scope := ordered_scope(source, ref, context_pairs)) is not None:
            choices = [f'步骤@{scope}', *sorted(SKIP)]
        else:
            choices = list(SINGLE)
            if recent_head(part):
                choices.append('近期')
            if scope_candidate(source,ref):
                choices.append('范围')
            if _ROUTINE_FIRST.fullmatch(part):
                choices.append('内含场景')
            following = source.segments.get(i+1)
            if following and source.same_sentence(ref,following) and any(binds(i+1,j) for j in range(1,i)):
                choices.append('条件')
            effect = any(binds(i,j) for j in range(1,i))
            for j in range(1,i):
                if source.same_sentence(source.address(j),ref):
                    if scope_candidate(source,source.address(j)) or _ROUTINE_FIRST.fullmatch(parts[j]):
                        choices.append(f'步骤@{j}')
                if (recent_head(parts[j]) and (source.same_sentence(source.address(j),ref)
                        or restoration(source,source.address(i-1),ref)
                        and source.same_sentence(source.address(j),source.address(i-1)))):
                    choices.append(f'后续@{j}')
                if effect:
                    choices.append(f'效果@{j}')
        fields[str(i)] = {'type':'string','enum':choices}
    return mixed.record(**fields)

def as_span(ref, match):
    return routes.Ref(ref.segment,ref.start+match[0],ref.start+match[1])


def action_at(source, address):
    value = source.quote(address)
    literal = routes._action_text(value)
    evidence, prefix = routes._primary(source,address,literal)
    return routes.Ref(address.segment,*evidence), prefix


def compile_composite(data, source, current):
    roles.check_schema(data,contract(source))
    tags = {i:data[str(i)].partition('@') for i in source.segments}
    roles.trigger_guard({f'{i}.{source.quote(ref)}':'例外条件' if tags[i][0]=='条件' else ''
                         for i,ref in source.segments.items()},source)
    scopes, steps, upcoming = {}, {}, {}
    qualified = links.adjacent_scopes(source)
    occupied = set()
    previous = None
    for i, ref in source.segments.items():
        role, _, target = tags[i]
        value = source.quote(ref)
        if role in SKIP:
            continue
        require(mixed.owner_span(source,ref),'composite_unverified_owner_span')
        if role in ('规则','范围','内含场景','步骤'):
            require(not temporary(value),'composite_temporary_as_durable')
        if role=='范围':
            require(scope_candidate(source,ref) and routes._mode(value) is None,
                    'composite_unverified_scope')
            scopes[i] = ref
        elif role in ('规则','内含场景','步骤'):
            scope = None
            prefix = ''
            local_scope = None
            if role=='内含场景':
                hit = _ROUTINE_FIRST.fullmatch(value)
                scope = scopes[i] = as_span(ref,hit.span('scope'))
                action,prefix = action_at(source,as_span(ref,hit.span('action')))
                occupied.add(i)
            elif role=='步骤':
                scope_id = int(target)
                scope = scopes.get(scope_id)
                require(scope is not None and source.same_sentence(scope,ref),'composite_unverified_scope')
                # Every intervening clause must belong to this same procedure.
                require(all(j in steps and steps[j]['scope']==scope for j in range(scope_id+1,i)),
                        'composite_scope_gap')
                primary = ref
                if i in qualified:
                    lead, local_scope, primary = qualified[i]
                    require(lead==scope,'composite_nested_scope_mismatch')
                action,prefix = action_at(source,primary)
                occupied.add(scope_id)
            else:
                if hit := _ROUTINE_FIRST.fullmatch(value):
                    scope = as_span(ref,hit.span('scope'))
                    action,prefix = action_at(source,as_span(ref,hit.span('action')))
                else:
                    require(value.startswith('我') or routes._action_text(value)==value,
                            'composite_unscoped_step')
                    require(routes._mode(value) is None,'composite_effect_as_rule')
                    # The independent clause is its own evidence, including
                    # an inseparable contextual prefix, tense or negation.
                    action = ref
            before = None
            if scope and previous and previous['scope']==scope and routes._SEQUENCE.search(prefix):
                before = previous['action'].span
            steps[i] = previous = {'action':action,'scope':scope,'before':before,'effects':[],
                                   'sequence':routes._SEQUENCE.search(prefix),'local_scope':local_scope}
        elif role=='近期':
            require(recent_head(value),'composite_unverified_recent')
            upcoming[i] = [ref]
        elif role=='后续':
            refs = upcoming.get(int(target))
            require(refs and refs[-1].segment+1==i and (source.same_sentence(refs[-1],ref) or restoration(source, refs[-1],ref)),
                    'composite_recent_gap')
            refs.append(ref)
    require(scopes.keys() <= occupied,'composite_unused_scope')

    triggers = set()
    for i, ref in source.segments.items():
        role, _, target = tags[i]
        if role!='效果':
            continue
        predecessor = i-1
        while predecessor>0 and tags[predecessor][0]=='效果':
            predecessor -= 1
        require(predecessor in tags and tags[predecessor][0]=='条件','composite_missing_trigger')
        trigger = source.address(predecessor)
        step = steps.get(int(target))
        require(step is not None and step['action'].end < trigger.start and source.same_sentence(trigger,ref),
                'composite_condition_crossed')
        scope = step['scope']
        grouped = {key:(source.quote(row['action']),row['action'].span,0)
                   for key,row in steps.items() if row['scope']==scope and row['action'].end < trigger.start}
        require(scope is not None and len(grouped)>0,'composite_condition_missing_scope')
        require(not any(scope.end < other.start < trigger.start for other in scopes.values()),
                'composite_condition_crossed')
        action = source.quote(step['action'])
        proof = source.quote(ref)
        modes = [mode for mode in routes._MODES if spoken.bound_operator(proof,[action],mode)]
        require(len(modes)==1,'composite_operator_not_unique')
        routes._targets(proof,grouped,{int(target)},None)
        step['effects'].append((modes[0],trigger.span,ref.span))
        triggers.add(predecessor)
    require(triggers=={i for i,(role,_,_) in tags.items() if role=='条件'},'composite_unused_trigger')

    activation = links.activation_spans(source,steps,links.activation_refs(source))
    items = []
    for i,value in steps.items():
        action, scope, before, effects = (value[k] for k in ('action','scope','before','effects'))
        scene_text = source.quote(scope).removeprefix('我') if scope else ''
        clause = source.quote(action).strip()
        # Render the owner's explicit subject in the storage perspective and
        # retain the full literal clause and offsets for verification.
        statement = _OWNER_SUBJECT.sub('用户',clause)
        if statement.startswith('我') and not statement.startswith(('我们','我的')):
            statement = '用户'+statement[1:]
        if scene_text:
            order = value['sequence'].group() if value['sequence'] else ''
            if local_scope := value['local_scope']:
                statement = scene_text+'，'+source.quote(local_scope)+'，用户'+order+statement.removeprefix('用户')
            else:
                statement = '用户'+scene_text+'，'+order+statement.removeprefix('用户')
        elif not statement.startswith('用户') and '用户' not in statement:
            statement = '用户'+statement.removeprefix('我')
        tail = ''.join('；'+source.text[slice(*when)]+'，'+source.text[slice(*proof)]
                       for _,when,proof in effects)
        context = [ref.span for ref in (scope,value['local_scope']) if ref]
        if start := activation.get(i):
            context.append(start)
            statement = source.text[slice(*start)]+'，'+statement
        items.append(action_meaning(('procedure',(scene_text or clause)[:80],statement+tail+'。',
                                     action.span,tuple(context),before,tuple(effects)),
                                    current,semantics_version=2))
    excerpts, rejected = [], []
    for refs in upcoming.values():
        followups = [source.quote(ref) for ref in refs[1:]]
        if not followups or any(_NEGATION.search(part) and not _STOP_AFTER_ACTIVITY.fullmatch(part) for part in followups):
            rejected.append((tuple(ref.segment for ref in refs),'composite_unproven_recent_followup'))
        else:
            excerpts.append(source.text[refs[0].start:refs[-1].end])
    recent = '\n'.join(excerpts)
    require(recent or items or not rejected,'composite_unproven_recent_followup')
    require(len(recent)<=320 and len(items)<=12,'composite_limits')
    return tuple(items),recent,tuple(rejected)


async def propose(owner,current,instant,allowed):
    source = proposal_source(current.text,allowed)
    token = spoken.TASK.set(contract(source))
    try:
        data = await owner.classify_turn(PROMPT,proposal_input(source,instant))
    finally:
        spoken.TASK.reset(token)
    try:
        return compile_composite(data,source,current)
    except routes.ProposalError as failure:
        from .owner_memory_frames import isolated_plan
        return isolated_plan(data,source,current,failure)
