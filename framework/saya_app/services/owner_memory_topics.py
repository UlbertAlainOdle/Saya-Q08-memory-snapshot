"""Lexical evidence for personal-memory scope and conservative event identity."""

import re

from .memory_rules import fact_terms


_FILLER = re.compile(
    r'(?:从来没有|从没|之前|上个月|上次|上回|当时|最近|现在|目前|刚才|刚刚|昨天|前天|那天|最后|'
    r'记不记得|还记得|记得|记住|接着聊|继续聊|聊了|聊过|聊聊|我说过的?|说过|说的|提到|提过|告诉我|我说|'
    r'哪个|哪些|那个|这个|哪两个|什么|怎么样|怎样|怎么|多少|是不是|是什么|'
    r'进入|参加|通过|完成|进行|收到|提交|送交|交付|正在|已经|准备|去了|办理|报名|答复|'
    r'其中|进展|状态|结果|等待|还在等|馆方|录取|通知|入职|终面|初面|面试|笔试|审核|'
    r'习惯|平常|平时|一般|通常|一贯|偏爱|一向|总是|'
    r'项目|短片|计划|申请|话题|事情|候选|长期|名字|片名|阶段|报告|记忆|偏好|'
    r'忘掉|忘记|撤回|以后别再提|\b(?:remember|previously|yesterday|last|month|project|update|status)\b)',
    re.I,
)
_OPEN_RESUME = re.compile(
    r'\s*(?:请|我们|那就|那)?\s*(?:接着聊|继续聊|接着说|继续说)\s*'
    r'(?:刚才|刚刚|上一轮|前面|上次|上回|昨天|前天)?(?:聊的|聊过的|说的|说过的|提的|那个|这个)?'
    r'(?:的)?(?:这|那)?(?:一)?(?:件事(?:情)?|个话题|个项目|一下|事)?[。？！!?\s]*',
)
_STATE_CHANGE = re.compile(
    r'收到|拿到|获批|批准|过审|通过|没过|录取|拒绝|取消|延期|改期|结束|完成|交付|提交|'
    r'confirmed|cancelled|approved|finished|rejected|postponed',
    re.I,
)
_NAMED_NOUN = re.compile(
    r'([\u3400-\u9fffA-Za-z0-9_-]{2,32}?)(工作坊|专题会|(?:短片|播客|课程|演出|画册|报刊|团队|论坛)(?:项目)?|项目|草图|图纸|策划案)'
    r'(?:的?([\u3400-\u9fffA-Za-z0-9]{1,8}?(?:小组|组|分部|分队|分支))(?=$|[的了，。！？、,.!?]|[用在改说提按已]))?',
)
_INTRODUCTION = re.compile(r'还记得|记得|刚才|之前的?|以前|早先|先前|那张|这张|那份|这份|就是|我提过的?|我说过的?|我给|我把|我在|我参加了|我去了|我是|我有|我说|给|把|关于|叫做')
_JOINED_REQUEST = re.compile(r'分别|各自|都是什么|各是什么|以及|还有什么|再告诉我')
_NEXT_QUESTION = re.compile(r'(?<=[？?])\s*(?:另外|还有|顺便问(?:一下)?|再问(?:一下)?)\s*')


def topic_terms(text):
    value = text.replace('行程','日程')
    value = re.sub(r'(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)|(?:\d{4}年)?\d{1,2}月\d{1,2}(?:日|号)', ' ',value)
    return fact_terms(_FILLER.sub(' ',value))


def broad_resume(text):
    return bool(_OPEN_RESUME.fullmatch(text))


def request_parts(text):
    questions = [part for part in _NEXT_QUESTION.split(text) if topic_terms(part)]
    if 2 <= len(questions) <= 3:
        return questions
    if not _JOINED_REQUEST.search(text):
        return [text]
    parts = [part for part in re.split(r'以及|还有|和(?=我|.+的)|[、；;，,]',text) if topic_terms(part)]
    return parts if 2<=len(parts)<=3 else [text]


def named_topics(text):
    names = []
    for match in _NAMED_NOUN.finditer(text):
        stem = re.sub(r'^(?:我方|我的|你的|我|你|的)+','',_INTRODUCTION.split(match[1])[-1])
        terms = topic_terms(stem)
        if 2<=len(stem)<=16 and terms and stem not in {'临时','普通','之前的','那一个'}:
            names.append((terms,match[2].removesuffix('项目'),match[3] or ''))
    return names


def topic_match(query, fact):
    terms = topic_terms(fact)
    names = named_topics(query)
    if names:
        candidates = named_topics(fact)
        if candidates:
            return any(3*len(name & other)>=2*len(name) and (not kind or not other_kind or kind==other_kind)
                       and (not unit or unit==other_unit)
                       for name,kind,unit in names for other,other_kind,other_unit in candidates)
        return any(3*len(name & terms)>=2*len(name) and (not unit or unit in fact) for name,_,unit in names)
    return bool(topic_terms(query) & terms)


def same_event(left, right):
    if not topic_match(left,right) or not topic_match(right,left):
        return False
    left_names, right_names = named_topics(left), named_topics(right)
    if left_names and right_names:
        return any(a==b and left_unit==right_unit and (not left_kind or not right_kind or left_kind==right_kind)
                   for a,left_kind,left_unit in left_names for b,right_kind,right_unit in right_names)
    a, b = topic_terms(left), topic_terms(right)
    shared = a & b
    return bool(shared and (len(shared)>=2 or min(len(a),len(b))==1)
                and len(shared)/min(len(a),len(b)) >= .45)


def reports_progress(text):
    return bool(_STATE_CHANGE.search(text))


def project_named_history(history, text):
    """Keep this session's matching exchanges when shared recall misses a named topic."""
    if not named_topics(text):
        return None
    safe = []
    for user, answer in zip(history,history[1:]):
        if user.startswith('Doctor: ') and answer.startswith('Saya: ') and topic_match(text,user[8:]):
            safe.extend((user,answer))
    return safe


def missing_topic_reply(text):
    if re.search(r'[\u3400-\u9fff]',text):
        return '我没有找到这件事的可核验记录。你可以提醒我一句背景。'
    return 'I couldn’t find a record for that topic. A short reminder would help.'
