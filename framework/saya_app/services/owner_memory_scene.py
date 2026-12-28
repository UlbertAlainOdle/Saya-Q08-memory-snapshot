"""Owner-granted memory scopes are derived only from the verified current text."""

import re


_WORK_REQUEST = re.compile(
    r'^(?P<target>[^，。！？?!；;]{1,60}?)[，,]?\s*(?:以后)?(?:只|仅)在(?:我)?(?:工作|上班|办公)(?:时|场景下)'
    r'(?:使用|适用|用得上|才用)[。！!]?$')
_WORK_UNRESTRICT = re.compile(
    r'^(?P<target>[^，。！？?!；;]{1,60}?)[，,]?\s*(?:请)?(?:解除|取消)工作场景(?:使用)?限制[。！!]?$')
_WORK_FRAME = re.compile(
    r'^(?:(?:在(?:我)?)?(?:工作|上班|办公)(?:时|场景下)|这是工作场景)(?:[，,：:\s]|(?=我|请|帮|你))')
_OTHER_FRAME = re.compile(r'下班后|休息时|私人(?:时间|场景)|与工作无关|并非工作')
_DEICTIC = re.compile(r'(?:这|那)(?:个|条|项|段)?(?:记忆|偏好|规则)?')


def work_only_request(text):
    match = _WORK_REQUEST.fullmatch(text.strip())
    return match['target'].strip() if match and not re.search(r'[“”「」"《》]', match['target']) else None


def work_unrestricted_request(text):
    match = _WORK_UNRESTRICT.fullmatch(text.strip())
    return match['target'].strip() if match else None


def work_context(text):
    return bool(text and _WORK_FRAME.match(text.lstrip()) and not _OTHER_FRAME.search(text))


def needs_work_antecedent(text):
    target = work_only_request(text) or work_unrestricted_request(text)
    return bool(target and _DEICTIC.fullmatch(target))


def restricted_recall(metadata):
    return bool(metadata.get('owner_scene') or metadata.get('owner_mention_policy') == 'direct_only')


def preserve_recall_restrictions(metadata, previous, *, restoring=False, importing_snapshot=False):
    """A fact edit or content restore keeps the active scope and mention policy."""
    for key in ('owner_scene', 'owner_mention_policy'):
        if key in previous:
            metadata[key] = previous[key]
        elif not importing_snapshot:
            metadata.pop(key, None)
    for key in ('do_not_mention', 'owner_disputed'):
        if previous.get(key):
            metadata[key] = True
        elif restoring:
            metadata.pop(key, None)
