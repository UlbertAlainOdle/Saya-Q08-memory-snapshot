"""Identify explicit observation operations that cannot fall through to chat."""

import re

_EDIT_HEAD = re.compile(r'^\s*(?:请(?:你)?|帮我|麻烦你)?\s*(?:只|仅|单独)?(?:修正|更正|修改|纠正|调整)')
_KEEP_OTHERS = re.compile(r'(?:其他|另外|其余|剩下)(?:的)?观察[^。！？!?；;\n]{0,16}(?:保持原样|保持不变|照旧|不改)')
_REVISED_RECALL = re.compile(
    r'^\s*(?:请(?:你)?)?(?:只|仅)(?:根据|依据|按)当前长期记忆(?:逐项|分别)?'
    r'(?:回顾|回想|列出)(?:刚才|刚刚|刚)(?:修订|修正|修改|更正)后(?:的)?观察[。！？!?]?\s*$'
)


def unbound_observation_edit(text):
    return bool(_EDIT_HEAD.search(text) and _KEEP_OTHERS.search(text))


def revision_recall_without_anchor(text):
    return bool(_REVISED_RECALL.fullmatch(text))
