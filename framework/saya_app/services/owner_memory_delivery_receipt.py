"""Verify natural, scoped delivery against already committed observations."""
import re
import unicodedata


_COUNT = r'(?:[1-9]|1[0-2]|[一二两三四五六七八九]|十[一二]?)'
_SCOPE = rf'(?:你(?:刚才)?(?:所)?认可的)?(?:这|其中|刚才那)?(?P<count>{_COUNT})(?:条|项|点)(?:已认可的)?(?:观察|记忆|内容)?'
_GROUP_SENTENCE = (
    re.compile(rf'(?:我|这轮|本轮|这次)?(?:已|已经)?(?:把)?{_SCOPE}(?:已|已经)?(?:保存|记下|存入)(?:好了|好|了)?'),
    re.compile(rf'(?:我|这轮|本轮|这次)?(?:已|已经)?(?:保存|记下|存入)(?:好了|好|了)?{_SCOPE}'),
)
_INTRO = re.compile(r'^(?:(?:好|好的|嗯|明白了)[，,])?')
_DIGITS = dict(zip('一二三四五六七八九', range(1, 10))) | {'两': 2, '十': 10, '十一': 11, '十二': 12}
_NEGATIVE = re.compile(
    r'(?:这(?:轮|次|些话|一段|段(?:话)?|条|部分)|我|本轮|聊天|内容){0,3}'
    r'(?:不|不会|没有|没|未)(?:(?:再)?(?:将|把)?(?:这(?:段(?:话)?|些话|部分|条)|它))?'
    r'(?:写|存|保存|保留|留)(?:进|入|到|作|在)(?:我的|以后的|(?:长期|之后的))?记忆(?:里|中)?'
)
_FUTURE_CLAIM = re.compile(
    r'(?:下次|之后|将来|以后|往后).{0,16}(?:我.{0,4})?(?:记得|记住|想起|调用|沿用|拿来用)')
_APPROVAL_CUE = re.compile(r'我(?:也|很|挺|确实|只|仅|都|全都)?(?:认可|认同|同意)')

RECEIPT_GUIDANCE = (
    '你是 Saya。宿主只提供本轮已经核验的结果。回复一句自然的中文短句。'
    '如给出已提交条数，只确认保存这一次的确切数量，可以用中文数字。'
    '如给出本轮禁写，只说明这次对话内容不会放进记忆。'
    '不要复述观察内容、未来用途、承诺、推断、理由或额外操作。直接输出正文。'
)


def acknowledgement(group):
    """Only native commit results can mint this receipt. Replays and partial sets do not qualify."""
    if hasattr(group, 'items') and not isinstance(group, dict):
        versions, complete, ready, replay = group.items, group.complete, group.context_ready, group.replayed
    else:
        versions = group.get('items', ())
        complete, ready, replay = group.get('complete'), group.get('context_ready'), group.get('replayed')
    if (complete is not True or ready is not True or replay is not False
            or not isinstance(versions, (tuple, list)) or not 1 <= len(versions) <= 12):
        return None
    if not all(isinstance(pair, (tuple, list)) and len(pair) == 2 and isinstance(pair[0], str)
               and pair[0] and type(pair[1]) is int and pair[1] >= 1 for pair in versions):
        return None
    if len({key for key, _ in versions}) != len(versions):
        return None
    return {'operation': 'save_observations', 'versions': [list(pair) for pair in versions]}


def receipt_count(result):
    proof = result.get('group_commit_receipt')
    if not isinstance(proof, dict) or proof.get('operation') != 'save_observations':
        return 0
    saved = result.get('saved_ids')
    versions = proof.get('versions')
    if not isinstance(saved, (tuple, list)) or not isinstance(versions, list) or len(saved) != len(versions):
        return 0
    checked = acknowledgement({'items': versions, 'complete': True, 'context_ready': True, 'replayed': False})
    if checked is None or list(saved) != [row[0] for row in versions]:
        return 0
    return len(saved)


def count_ack(text, count):
    if not isinstance(text, str) or not count:
        return ''
    sentence = _INTRO.sub('', unicodedata.normalize('NFKC', text.strip()), count=1).rstrip('。！! ')
    for pattern in _GROUP_SENTENCE:
        match = pattern.fullmatch(sentence)
        if match:
            value = match['count']
            return text.strip() if (int(value) if value.isdecimal() else _DIGITS[value]) == count else ''
    return ''


def denied_ack(text):
    sentence = _INTRO.sub('', unicodedata.normalize('NFKC', text.strip()), count=1).rstrip('。！! ')
    return bool(_NEGATIVE.fullmatch(sentence))


def implies_future_memory(text):
    return bool(_FUTURE_CLAIM.search(text))


def is_approval(text):
    """Keep a modeled playback decision from taking priority over owner approval."""
    return bool(_APPROVAL_CUE.search(text))


def receipt_reply_schema(count):
    """Constrain the wording of a retry to the receipt gate's existing language."""
    if type(count) is not int or not 1 <= count <= 12:
        return None
    digits = [str(count),*(name for name,value in _DIGITS.items() if value==count)]
    numeral = '(?:'+'|'.join(digits)+')'
    count_capture = f'(?P<count>{_COUNT})'
    valid = '|'.join('(?:'+pat.pattern.replace(count_capture,numeral)+')' for pat in _GROUP_SENTENCE)
    pattern = _INTRO.pattern+'(?:'+valid+')[。！!]?$'
    return {'type':'object','properties':{'text':{'type':'string','pattern':pattern}},
            'required':['text'],'additionalProperties':False}


def automatic_group_acknowledgement(commit):
    """Bind an automatic save notice to a complete, new native commit."""
    proof = acknowledgement(commit)
    return {'operation': 'save_automatic_group', 'versions': proof['versions']} if proof else None


def automatic_group_count(result):
    proof = (result or {}).get('automatic_group_receipt')
    if not isinstance(proof, dict) or proof.get('operation') != 'save_automatic_group':
        return 0
    return receipt_count({**result, 'group_commit_receipt': {**proof, 'operation': 'save_observations'}})
