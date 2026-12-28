"""Recognize explicit owner controls without authorizing a write or cancellation."""
from dataclasses import dataclass
from functools import lru_cache
import re


@dataclass(frozen=True)
class Control:
    operation: str
    scope: str
    target: str = ''


_QUOTE = re.compile(r'「[^」]*」|『[^』]*』|“[^”]*”|"[^"]*"')
_REQUEST = r'(?:请(?:你)?|麻烦你|帮我|你)?'
_PRIOR = r'(?:上面|上一(?:轮|条|句)|刚才|刚刚|之前|前面|刚说的)(?:说的|的)?(?:那|这)?(?:一)?(?:条|段|件|点|句话|记忆|内容)?'
_MEMORY = r'(?:长期|共享)?记忆|偏好|记录'
_STOP = r'(?:以后|今后|往后|从现在起)?(?:别|不要|不用|不必)(?:再|继续)?(?:拿来)?(?:使用|用|引用|参考|提及|提|召回)'
_PAUSE = rf'(?:{_STOP}|暂停(?:使用|召回)|停止(?:使用|召回))'
_FORGET = r'(?:从(?:长期|共享)?记忆(?:里|中)?(?:删掉|删除|移除)|忘掉|忘记|撤回|删除|删掉)'
_GLOBAL = r'(?:所有(?:的)?|全部(?:的)?|一切|任何)(?:长期|共享)?记忆|整个(?:长期|共享)?记忆'
_SCOPE = rf'(?:{_GLOBAL}|{_PRIOR}|(?:这|那)(?:一)?(?:条|段|项|件事|份)(?:{_MEMORY})?|[^，。！？；]{{1,56}}(?:{_MEMORY}))'
_END = r'(?:吧|好了|就好|了)?[。！!]*'
_SHAPES = [
    (verb, operation, re.compile(pattern))
    for verb, operation in ((_PAUSE, 'pause'), (_FORGET, 'forget'))
    for pattern in (
        rf'{_REQUEST}(?P<verb>{verb})(?P<target>{_SCOPE}){_END}',
        rf'{_REQUEST}(?:把|将)?(?P<target>{_SCOPE})(?:[，,])?(?P<verb>{verb}){_END}',
    )
]
_EXPLICIT_ADDITION = re.compile(
    rf'{_REQUEST}(?:记住|记下|记一下|收进记忆|保存到记忆)(?P<value>[^。！？!?]+)[。！!]*')
_UNCERTAIN = re.compile(
    rf'(?:{_REQUEST}(?:撤掉|移除|取消)(?:{_PRIOR})|(?:{_PRIOR})(?:先)?(?:别再|不要再)(?:碰|留着))[。！!]*')


@lru_cache(maxsize=32)
def control_intent(text):
    value = text.strip()
    # An outer negation, reported clause or quotation cannot supply authorization.
    if not value or value.endswith(('？', '?')) or _QUOTE.search(value):
        return None
    for verb, operation, pattern in _SHAPES:
        match = pattern.fullmatch(value)
        if not match:
            continue
        target = match['target']
        if re.fullmatch(_GLOBAL, target):
            scope = 'global'
        elif re.fullmatch(_PRIOR, target) and re.match(r'上面|上一|刚才|刚刚|刚说', target):
            scope = 'previous'
        else:
            scope = 'named'
        # The imperative verbs must appear as a unit, outside subject or object words.
        return Control(operation, scope, target)
    if _UNCERTAIN.fullmatch(value):
        return Control('uncertain', 'previous')
    if _EXPLICIT_ADDITION.fullmatch(value):
        return Control('save', 'current')
    return None
