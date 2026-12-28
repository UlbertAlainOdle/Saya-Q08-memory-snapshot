"""A proof is publishable only when an operator binds the whole cited action."""

import re

_OWNER_STEP = re.compile(
    r'(?:我(?:们)?\s*)?(?:总是|固定|通常|每次|一律|定期)?'
    r'(?:会|要|就|都会|都要)?(?:先|再|然后|接着|随后|最后|最终|接下来)?'
)
_LEAD = re.compile(r'^(?:(?:但(?:是)?|不过|然而|却)\s*)?(?:我(?:们)?\s*)?(?:也|就|则)?')
_STATE = r'(?:仍然?|依然|依旧|照常|照样|还是|继续)'
_OBLIGATION = r'(?:得|必须|需要|应当|一定要|要|须)'
_PROHIBITION = r'(?:不能|不得|禁止|别|勿|不要|不再|不可以|不准|必须不)'
_PERMISSION = r'(?:可以|可|允许|能(?:够)?)'
_DELAY = r'(?:先不|暂(?:时|且)?不|暂缓|稍后(?:再)?|延后|推迟|晚(?:点|些|一点|一些)(?:再)?)'
_OPERATORS = {
    'continues': re.compile(_STATE + r'(?:会|做)?'),
    'cannot_skip': re.compile(
        rf'(?:{_STATE}?{_OBLIGATION}|(?:不可以|不能|不得|不可|禁止)(?:省略|省掉|跳过|不))'
    ),
    'must_skip': re.compile(rf'(?:{_PROHIBITION}|{_OBLIGATION}(?:省略|省掉|跳过))'),
    'may_skip_if': re.compile(rf'(?:{_PERMISSION}(?:不|省略|省掉|跳过)|不用|不必|无需)'),
    'may_defer_if': re.compile(rf'{_PERMISSION}(?P<temporal>{_DELAY})'),
}
_SCOPED_ACTION_START = re.compile(rf'^(?:不|没|未|无须|{_PROHIBITION}|{_PERMISSION}|{_STATE}|{_OBLIGATION}|{_DELAY})')
_CONNECTOR = re.compile(r'\s*(?:以及|和|与|及|并且|并)\s*')


def positive_step(prefix, action):
    """Both an extracted action and its unused prefix must support a positive step."""
    return bool(_OWNER_STEP.fullmatch(prefix) and not _SCOPED_ACTION_START.match(action))


def return_operator(proof, action, mode):
    """Bind a repeated return action when its destination is implicit in the effect."""
    if not action.startswith(('把', '将')):
        return None
    matcher = _OPERATORS[mode]
    text = _LEAD.sub('', proof.strip(), count=1)
    # Exact object and return verb, in predicate-object order. Leave the
    # original destination in the main action. Changed locations are rejected.
    matches = []
    for boundary in range(3, len(action) - 2):
        object_ = action[1:boundary]
        for end in range(boundary + 2, min(len(action) - 1, boundary + 5)):
            verb = action[boundary:end]
            if not verb.endswith('回'):
                continue
            repeated = verb + object_
            if text.endswith(repeated) and (operator := matcher.fullmatch(text[:-len(repeated)])):
                matches.append(operator)
    return matches[0] if len(matches) == 1 else None


def bound_operator(proof, actions, mode):
    """Return the exact operator match, or fail closed for unsupported scope."""
    text = _LEAD.sub('', proof.strip(), count=1)
    positions = [(text.find(action), action) for action in actions]
    matcher = _OPERATORS[mode]
    if all(start >= 0 and text.count(action) == 1 for start, action in positions):
        positions.sort()
        end = positions[-1][0] + len(positions[-1][1])
        if end == len(text) and all(
            _CONNECTOR.fullmatch(text[start+len(action):next_start])
            for (start, action), (next_start, _) in zip(positions, positions[1:])
        ):
            return matcher.fullmatch(text[:positions[0][0]].strip())
    if len(actions) != 1:
        return None
    action, = actions
    if implicit := return_operator(proof, action, mode):
        return implicit
    if mode not in {'continues','cannot_skip'}:
        return None
    if text.startswith(action) and text.endswith('做'):
        return matcher.fullmatch(text[len(action):-1])
    matches = []
    for cut in range(1, len(action)):
        verb, obj = action[:cut], action[cut:]
        if len(text) > len(action) and text.startswith(obj) and text.endswith(verb):
            if operator := matcher.fullmatch(text[len(obj):-len(verb)]):
                matches.append(operator)
    return matches[0] if len(matches) == 1 else None
