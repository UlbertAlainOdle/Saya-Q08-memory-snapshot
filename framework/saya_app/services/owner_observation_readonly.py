"""Build a strictly read-only first observation from the current owner turn."""

import re

from . import owner_joint_decisions as joint
from .owner_memory_endorsement import requested_observation_count, source_spans
from .owner_memory_groups import MAX_GROUP_ITEMS
from .owner_memory_a_routes import _SOURCE_REPORT
from .owner_memory_coverage import _TRIGGER
from .owner_memory_operation import temporal_owner_subject


OBSERVE = (
    '宿主已确认这是本人要求看当前自述的观察。本任务只读，不能保存、认可、修订或读历史。'
    '按原文逐项选出当前请求的有据观察，每个独立观察对应一个编号。保留对象、条件、程度和否定。'
    'original 和 candidates 都是证据。只输出 {"observations":["u1","u2"]}。不完整、不确定或越界时返回空数组。'
)
# This route is a current-source request, not a general question about the
# user's past. The independent observation clauses are checked separately.
_CURRENT_SOURCE = re.compile(
    r'(?:^|(?<=[。！？；;]))\s*你?从(?:我(?:刚才|这次)?说的|这|上述|上面|刚才)'
    r'[^。！？；;]{0,30}?(?:看出|观察到|注意到)(?:了)?(?:哪|几|什么)'
)
_OWNER_REPORT = re.compile(
    r'^我(?=(?:只|仅|一向|一直|平时|通常|最近)?(?:会|要|想|希望|喜欢|有|听|不|常|先|每|总|仍|也|还|在))'
)
_REPORTED_OR_HYPOTHETICAL = re.compile(r'他说|她说|别人说|别人告诉我|听说|如果我|假设|要是我|[?？]')
_QUOTED = re.compile(r'“[^”]*”|「[^」]*」|『[^』]*』|"[^"]*"')
_PRIOR = re.compile(r'你(?:还|可)?记得|已记住的内容|(?:上次|上回|上一次).{0,12}你对我')
_COUNT = re.compile(r'(?:请)?给我\s*([一二两三四五六七八九十]|\d{1,2})\s*(?:条|项|点|个)\s*观察')
_DIGITS = dict(zip('一二三四五六七八九十',range(1,11))) | {'两':2}


# One bounded introductory clause may precede the explicit first-person subject.
# Keep the full span because the time or circumstance may limit the observation.
_CONTEXT_OWNER = re.compile(
    r'^([^，,。！？；;：:\n我]{1,36}?(?:时候|之前|之后|以前|以后|期间|之际|情况下|时|前|后|个月|周|天))'
    r'\s*[，,]?\s*(?=我)'
)
_REPORTED_FRAME = re.compile(r'说|告诉|转述|传闻|声称|问')


def owner_statement(quote):
    if _OWNER_REPORT.match(quote) or temporal_owner_subject(quote):
        return True
    match = _CONTEXT_OWNER.match(quote)
    if not match:
        return False
    prefix = match[1]
    return bool(
        not (_SOURCE_REPORT.match(prefix) or _TRIGGER.match(prefix) or _REPORTED_FRAME.search(prefix))
        and _OWNER_REPORT.match(quote[match.end():])
    )


def request_boundary(text):
    unquoted = _QUOTED.sub(lambda match: ' ' * len(match[0]), text)
    match = joint.OBSERVATION_PROMPT_OWNER.search(unquoted) or _CURRENT_SOURCE.search(unquoted)
    return match.start() if match and not _PRIOR.search(unquoted) else None


async def prepare_observations(classify, text, allowed):
    boundary = request_boundary(text)
    if boundary is None:
        return None, 'not_current_observation_request'
    unquoted = _QUOTED.sub(lambda match: ' ' * len(match[0]),text)
    inventory = {
        key:(position,quote) for key,(position,quote) in source_spans(text,'u').items()
        if position+len(quote)<=boundary and len(quote)<=320 and allowed(quote)
        and unquoted[position:position+len(quote)]==quote
        and owner_statement(quote)
        and not (_REPORTED_OR_HYPOTHETICAL.search(quote) or joint.OBSERVATION_UNSUPPORTED.search(quote))
    }
    expected = requested_observation_count(text)
    if expected is None and (count := _COUNT.search(unquoted,boundary)):
        value = count[1]
        expected = int(value) if value.isdecimal() else _DIGITS[value]
    if not inventory or len(inventory)>MAX_GROUP_ITEMS or (expected is not None and len(inventory)!=expected):
        return None, 'incomplete_owner_evidence'
    from .owner_memory_coverage import TASK, ProposalTask
    schema = {'type':'object','properties':{'observations':{
        'type':'array','items':{'enum':list(inventory)},'maxItems':len(inventory)}},
        'required':['observations'],'additionalProperties':False}
    token = TASK.set(ProposalTask(schema,budget=650))
    try:
        response = await classify(OBSERVE, {'original':text, 'candidates':{key:quote for key,(_,quote) in inventory.items()}})
    finally:
        TASK.reset(token)
    if not isinstance(response,dict) or response.keys()!={'observations'}:
        return None, 'invalid_readonly_observation'
    selected = response['observations']
    if not isinstance(selected,list) or not all(isinstance(key,str) for key in selected):
        return None, 'invalid_readonly_observation'
    if len(selected)!=len(inventory) or set(selected)!=set(inventory):
        return None, 'incomplete_observation_selection'
    return tuple(inventory.values()), None
