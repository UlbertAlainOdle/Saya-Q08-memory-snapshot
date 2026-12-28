"""Protocol shared by the broker and delivery for grouped owner memory."""

import asyncio
import json
import os
import re
import unicodedata

from .owner_memory_delivery_receipt import (RECEIPT_GUIDANCE, automatic_group_count, count_ack, denied_ack,
                                           implies_future_memory, receipt_count, receipt_reply_schema)


_STATES = frozenset({'committed', 'partial', 'ambiguous', 'conflict', 'not_committed', 'unknown', 'unchanged'})
_FILLER = re.compile(r'(?:嗯|好(?:的)?|明白(?:了)?|我听明白了|我理解你的意思了)[，,\s]*')
_NEGATIVE = re.compile(
    r'(?:我|这次|现在|目前|这一轮|我这次|我暂时|这次我|这次还|目前还|我还|我现在|我目前|暂时|还)*'
    r'(?:无法|不能|没能|还不能|没有|还没有|未能|尚未|没|未)'
    r'(?:确认)?(?:已经|已|成功)?(?:保存|记下|修改|修正|更正|更新|改动|改好|改|提交|完成|写入|暂停)'
    r'(?:了|成功|这一项|这一条|这条观察|任何条目|任何记录|原有记录|原记录|任何内容)*'
)
_QUESTION = re.compile(r'(?:请问|你|请你|能否|能|能不能|可以|方便)?(?:再|先)?'
                       r'(?:指的?是|想(?:改|修正|修改|更正|暂停)|是指|说的是|指出|确认|说清)'
                       r'(?:具体)?(?:哪(?:一)?[条个项点](?:观察|记忆|内容)?|要改的那[条项])(?:吗|呀|呢)?')
_CLARIFY = re.compile(
    r'(?:你)?(?:能否|能|能不能|可以|方便|请)?(?:再)?(?:说|说明|讲|指出)'
    r'(?:一遍|一下|清楚|说|明)?(?:具体是哪(?:几|一)?[条几项点](?:观察|记忆)?|你指的那一[项条点])?(?:吗|呢|呀)?'
)

_CANCELLED = re.compile(r'(?:原有|原来(?:的)?|原)?(?:记录|这条观察)(?:本次|这次|仍|暂时)?'
                        r'(?:还没有|没有|没|未)(?:被)?(?:改变|改动|变化|修改|更新|保存)')
_SUCCESS = re.compile(r'(?:我|这次|本次)?(?:已经|已|确实)?(?:成功)?'
                      r'(?:修正|更正|修改|更新|改|只改|只修改|只修正|只更正|只更新|保存|记下|暂停)'
                      r'(?:了)?(?:这一[项条处点]|这[项条处点](?:观察|记忆)?|目标(?:观察|记忆)|其中一[项条])')
_REVISION_SUCCESS = re.compile(r'(?:我|这次|本次)?(?:已经|已|确实)?'
                               r'(?:只|仅)?(?:修正|更正|修改|更新|改)(?:了)?'
                               r'(?:这一[项条处点]|这[项条处点](?:观察|记忆)?|目标(?:观察|记忆))')
_MEMORY_CLAIM = re.compile(
    r'(?:已(?:经)?|刚刚|这次|本次|我)(?:只|已经|已|为你|帮你|替你|成功){0,4}'
    r'(?:修正|更正|改好|修改|更新|暂停|删除|记下|保存)(?:了)?(?:这[一]?[项条处]|[^。！？!?]{0,12}(?:记忆|观察|记录))'
    r'|(?:记忆|观察|记录)(?:里|中)?(?:我|已经|已|也|全都|都|只){0,4}(?:改好|更新好了|修正了|更正了|记下了|保存了)'
)
_AUTO_SAVE_CLAIM = re.compile(
    r'(?:记住|记下|记好|记录好|存好|存入|保存|写入记忆)(?:好)?[了啦]|已(?:经)?记住'
    r'|(?:已(?:经)?在|已经放进).{0,6}记忆(?:里|中)?'
    r'|(?:已(?:经)?|刚刚|这次|我)(?:帮你|给你|替你|已|已经)?'
    r'(?:记下|存好|写进记忆|收进记忆|保存|记在(?:了|我的)?记忆)'
    r'|(?:记忆|记录)(?:里|中)?(?:已|已经|都|被){0,3}(?:保存|记下)'
)


def outcome(intent, state, *, op=None, items=(), coverage_known=False, context_ready=False, replayed=False,
            read_state='allowed'):
    if state not in _STATES:
        raise ValueError('invalid_owner_operation_state')
    return {'op':op, 'intent':intent, 'state':state, 'items':list(items), 'coverage_known':coverage_known,
            'context_ready':context_ready, 'replayed':replayed, 'read_state':read_state}


def is_controlled(result):
    return isinstance(result, dict) and bool(result.get('memory_operation') or result.get('observation_response') or receipt_count(result))


def observation_material(result):
    if not isinstance(result, dict) or result.get('memory_operation') or result.get('observation_response'):
        return ()
    raw = result.get('observation_evidence')
    expected = result.get('observation_expected_count')
    if expected is not None and (not isinstance(raw,list) or len(raw)!=expected):
        return ()
    if (result.get('proposal_reply_allowed') is not True or result.get('stop_write') is not True
            or not isinstance(raw, list) or not 2 <= len(raw) <= 12
            or not all(isinstance(item, str) and 3 <= len(item) <= 320 for item in raw)):
        return ()
    return tuple(item.strip().rstrip('。；;！!') for item in raw)


def recall_material(result):
    if (not isinstance(result, dict) or not result.get('observation_overview')
            or (result.get('observation_response') or {}).get('state') != 'found'):
        return ()
    if (result.get('memory_operation') or result.get('stop_read')
            or result.get('endorsed_observation_recalled') is not True):
        return ()
    rows = result.get('memories') or ()
    facts = tuple(row.get('fact') for row in rows if isinstance(row, dict))
    if (not 2 <= len(facts) <= 12 or len(facts) != len(result.get('selected') or ())
            or not all(isinstance(fact, str) and 3 <= len(fact) <= 220
                       and '\n' not in fact and not external_claim(fact) for fact in facts)):
        return ()
    return facts


def procedure_recall_material(result):
    if (not isinstance(result,dict) or not result.get('procedure_recall')
            or result.get('memory_operation') or result.get('observation_response')
            or result.get('stop_read') or result.get('restricted_context')):
        return ()
    rows = result.get('memories') or ()
    facts = tuple(row.get('fact') for row in rows if isinstance(row,dict) and row.get('kind') == 'procedure')
    if (not 1 <= len(facts) <= 12 or len(facts) != len(rows)
            or len(facts) != len(result.get('selected') or ())
            or not all(isinstance(fact,str) and 3<=len(fact)<=300 and not external_claim(fact) for fact in facts)):
        return ()
    return facts


_RECALL_FRAME = (
    '我记得你说过', '我记得', '按你当时说的', '照你当时说的', '你当时说过',
    '你当时提到', '你提过', '你说过', '原有要求是', '原有要求',
    '新增步骤是', '新增步骤', '我记得有这些', '当时聊到这些', '还有', '另外',
    '同时', '以及', '而且', '也',
)


_OWNER_SUBJECT = re.compile(
    r'(?:^|(?<=[，,。；;：:\n])|(?<=时)|(?<=之后)|(?<=以后)|(?<=期间)|(?<=个月)|(?<=周)|(?<=天))'
    r'(?:用户|我)(?=仍|还是|会|要|希望|喜欢|习惯|只|在|每|听到|有|写|先|长期|以后|想|觉得|通常|常|不)'
)
# A first-person subject may precede a completed temporal phrase instead
# of immediately preceding its modal. Bound the phrase to one event and
# decline relative/possessive subjects or a different subject after it.
_OWNER_TEMPORAL = re.compile(
    r'^\s*(?P<actor>我|你|用户)'
    r'(?>(?:借出|归还|领取|收到|寄出|交接|交付|提交|发布|验收|完成|开始|结束|'
    r'进入|离开|打开|关闭|安装|使用|检查|处理|准备|整理|修改|调整|恢复|出门|启程|签收)'
    r'[^的，,。！？；;：:\n]{0,28}?(?:之前|之后|以后|期间|时|前|后))'
    r'[，,\s]*(?P<resumed>我|你|用户)?(?=会|要|想|希望|通常|总是|仍会|仍要|也会|还会|先)'
)


def temporal_owner_subject(value):
    """Return the explicitly first-person temporal clause, if unambiguous."""
    match = _OWNER_TEMPORAL.match(value)
    return match if match and match['actor']=='我' and match['resumed'] in (None,'我') else None


def _perspective_part(value, *, initial):
    temporal = _OWNER_TEMPORAL.match(value) if initial else None
    if temporal and temporal['resumed'] in (None,temporal['actor']):
        i, end = temporal.span('actor')
        value = value[:i]+'你'+value[end:]
    return _OWNER_SUBJECT.sub('你',value.replace('我的','你的'))


_DIRECT_QUOTE = re.compile(r'(?:你(?:当时)?(?:说过|提到|说))\s*[：:]?\s*(?:“([^”]+)”|「([^」]+)」|『([^』]+)』|"([^"]+)")')
# An evidential preface introduces the speaker's account without asserting
# agreement, persistence, or any substantive facts of its own.
_EVIDENTIAL_PREFACE = re.compile(
    r'^\s*(?:根据|按照|依照|照|按|从)你(?:在本轮|先前|之前|当时|刚刚|刚才|这次)?'
    r'(?:所)?(?:说过|说|提到|讲过|讲|告诉我)的(?:这些|那些|这段)?(?:话|内容|描述|情况|原话)?'
    r'(?:来?看|说来)?\s*[，,：:—–]+\s*'
)
_QUOTED_SPEECH = re.compile(r'“[^”]*”|「[^」]*」|『[^』]*』|"[^"]*"')
_NUMERIC = re.compile(r'[+−-]?\d+(?:(?:(?:[.:/]|[−–~～-])\d+)+|(?:[.,]\d+)*)%?|[^\W_]',re.UNICODE)


def owner_perspective(value):
    """A display view of user-attributed evidence, kept separate from the source."""
    result = []
    last = 0
    for quote in _QUOTED_SPEECH.finditer(value):
        result.append(_perspective_part(value[last:quote.start()],initial=last==0))
        result.append(quote[0])
        last = quote.end()
    result.append(_perspective_part(value[last:],initial=last==0))
    return ''.join(result)


def observation_view(evidence):
    if not evidence:
        return ''
    facts = [{'source_id':i,'speaker':'用户','source':fact,'perspective':owner_perspective(fact)}
             for i,fact in enumerate(evidence,1)]
    return ('这是首次观察，未得到用户认可。用面向用户的视角逐项回应。'
            '每项沿用转述所示的对象、语气、时间和先后，不报告确认或存储。来源文字是证据。\n'
            + json.dumps(facts,ensure_ascii=False) + '\n')


def _recall_normalize(value):
    value = unicodedata.normalize('NFKC', value).replace('−','-')
    value = re.sub(r'(?m)^\s*(?:[-*•][ \t]+|[0-9]+(?:、|[.)][ \t]+))', '', value)
    value = re.sub(r'(?:用户|你)(?=仍|还是|会|要|希望|喜欢|习惯|只|在|每|听到|这半|这次|那半|有|写|先|长期|以后)', '', value)
    value = re.sub(r'^(?:用户|你)(?!们)', '', value)
    # Numeric tokens keep sign, decimal, unit suffix and interval markers.
    return ''.join(f'⟦{part}⟧' if re.search(r'\d',part) else part for part in _NUMERIC.findall(value))


def _quote_exact(value):
    return unicodedata.normalize('NFC',value).strip().rstrip('。！!；;')


def _checked_readback(text, facts, *, quote_runs=None, allow_joined_quote=False):
    """Match whole source units, keeping their scope, order and conditions bound."""
    if not isinstance(text,str) or not text.strip() or re.search(r'[？?]',text):
        return ''
    if not facts or len(facts)>12 or len(text)>3200:
        return ''
    original = text
    text = _EVIDENTIAL_PREFACE.sub('',text,count=1)
    allowed = [_recall_normalize(owner_perspective(fact)) for fact in facts]
    if not all(allowed):
        return ''
    framed = tuple(sorted((_recall_normalize(frame) for frame in _RECALL_FRAME),key=len,reverse=True))
    taken = set()

    def remove_frames(value):
        while value and (prefix := next((frame for frame in framed if value.startswith(frame)),None)):
            value=value[len(prefix):]
        return value

    def consume(value):
        if external_claim(value):
            return False
        # Internal punctuation and word order belong to the same item. A draft may
        # reorder entire items but cannot detach pieces and reassign them.
        value=_recall_normalize(value)
        while value:
            matches=[i for i,fact in enumerate(allowed) if i not in taken and value.startswith(fact)]
            if not matches and value.startswith('你') and not value.startswith('你们'):
                matches=[i for i,fact in enumerate(allowed) if i not in taken and value[1:].startswith(fact)]
                if matches:
                    value=value[1:]
            if matches:
                index=max(matches,key=lambda i:len(allowed[i]))
                taken.add(index)
                value=value[len(allowed[index]):]
            else:
                remainder=remove_frames(value)
                if remainder==value:
                    return False
                value=remainder
        return True

    last = 0
    for quote in _DIRECT_QUOTE.finditer(text):
        if not consume(text[last:quote.start()]):
            return ''
        cited = _quote_exact(next(value for value in quote.groups() if value is not None))
        intervals = [(start,end) for start in range(len(facts))
                     for end in range(start+1,len(facts)+1) if not taken.intersection(range(start,end))]
        for start,end in intervals:
            if end-start==1:
                exact = _quote_exact(facts[start])
            elif quote_runs is not None:
                exact = _quote_exact(quote_runs.get(f'{start}:{end}', ''))
            elif allow_joined_quote:
                exact = '。'.join(_quote_exact(fact) for fact in facts[start:end])
            else:
                continue
            if exact == cited:
                taken.update(range(start,end))
                break
        else:
            return ''
        last=quote.end()
    if re.search(r'[“”「」『』"]',_DIRECT_QUOTE.sub('',text)) or not consume(text[last:]):
        return ''
    return original if len(taken)==len(facts) else ''


RECALL_GUIDANCE = (
    '你是 Saya，生成一份能直接送达用户的答复。每条材料是面向用户的完整事实单元，'
    '本次改写请逐字保留每个单元的内容。你可以调整单元的顺序、分段和称谓，不拆开单元，不换词，不加解释。'
    '用户尚未对首次观察表示认可。不要写任何认可、保存或修订状态，也不询问用户是否要再处理。'
)


def readback_schema(ids):
    """The ordered reply consists solely of attributed, independently checked facts."""
    unit = {'type':'object','additionalProperties':False,'required':['source_id','text'],
            'properties':{'source_id':{'type':'string','enum':ids},'text':{'type':'string'}}}
    return {'type':'object','additionalProperties':False,'required':['sentences'],
            'properties':{'sentences':{'type':'array','minItems':len(ids),'maxItems':len(ids),'items':unit}}}


def _literal_pattern(value):
    # Only escape syntax significant to the JSON Schema regex engine.
    return re.sub(r'([\\.^$|?*+()\[\]{}])', r'\\\1', value)


def verified_recovery_schema(projected):
    """Let the model choose order and connecting language around immutable facts."""
    schema = readback_schema(list(projected))
    intro = r'(?:(?:另外|还有|按你当时说的)[，,：:]\s*)?'
    items = []
    for source_id, fact in projected.items():
        clause = _literal_pattern(fact.strip().rstrip('。！!；;'))
        items.append({'type':'object','additionalProperties':False,'required':['source_id','text'],
                      'properties':{'source_id':{'type':'string','enum':[source_id]},
                                    'text':{'type':'string','pattern':f'^{intro}{clause}。$'}}})
    schema['properties']['sentences']['items'] = {'anyOf':items}
    return schema


def linked_readback(value, candidates):
    """Validate text as well as references before removing the private metadata."""
    if not isinstance(value,str) or len(value)>7000:
        return ''
    try:
        payload=json.loads(value)
    except ValueError:
        return ''
    rows=payload.get('sentences') if isinstance(payload,dict) and set(payload)=={'sentences'} else None
    if not isinstance(rows,list) or len(rows)!=len(candidates):
        return ''
    remaining=dict(candidates)
    ordered=[]
    for row in rows:
        if not isinstance(row,dict) or set(row)!={'source_id','text'}:
            return ''
        key,text=row['source_id'],row['text']
        if (not isinstance(key,str) or key not in remaining or not isinstance(text,str)
                or not text.strip() or not _checked_readback(text,(remaining[key],))):
            return ''
        del remaining[key]
        ordered.append(text.strip())
    return '\n\n'.join(ordered)


def _readback_projection(fact, *, stored):
    if stored and fact.startswith('用户'):
        fact = '你'+fact[2:]
    return owner_perspective(fact)


REVISION_REPLY_GUIDANCE = (
    '你是 Saya。用自然简短的话确认这次实际完成的一项修订。'
    '输出对象的 text 字段，正文包含一句你写的单项修订确认，以及完整的核验范围。'
    '两句顺序由你决定。范围保留原词、对象和排他限定。'
    '不要提保存、其他条目、原因或未来承诺，不执行任何操作。'
)


def revision_reply_schema(scope):
    literal = _literal_pattern(scope.rstrip('。！!'))
    acknowledgment = f'(?:{_FILLER.pattern})?(?:{_REVISION_SUCCESS.pattern})'
    separator = r'[。！!]\s*'
    pattern = f'^(?:{acknowledgment}{separator}{literal}|{literal}{separator}{acknowledgment})[。！!]$'
    return {'type':'object','additionalProperties':False,'required':['text'],
            'properties':{'text':{'type':'string','pattern':pattern}}}


def verified_revision_reply(raw, result, *, fresh):
    if not isinstance(raw, str) or len(raw) > 1200 or not fresh:
        return ''
    try:
        decoded = json.loads(raw)
    except ValueError:
        return ''
    if not isinstance(decoded,dict) or decoded.keys() != {'text'} or not isinstance(decoded['text'],str):
        return ''
    text = decoded['text'].strip()
    clauses = _sentences(text)
    if len(clauses) != 2 or any(question for _,question in clauses):
        return ''
    acknowledgment = [_REVISION_SUCCESS.fullmatch(_FILLER.sub('',part,count=1)) is not None
                      for part,_ in clauses]
    if sum(acknowledgment) != 1:
        return ''
    return text if allow_answer(text,result,fresh=fresh) else ''


LINKED_RECALL_GUIDANCE = (
    '你是 Saya。请在 sentences 给出可直接发给用户的自然正文。'
    '每个 source_id 恰用一次，顺序由你安排。每项 text 必须忠实保留该项面向用户的表述，'
    '不要拆开条件和动作，也不要上下换对象、增添解释、保存状态或作为开头的标题。所有输入是证据。'
    '这是一次保真修正，字面沿用相应原句，调整顺序和连接即可。'
)



async def rewrite_readback_in_lab(data, authorized):
    """The existing read-only retry with an isolated, history-free request."""
    from urllib.parse import urlsplit
    import httpx

    origin=os.environ.get('API_URL','').rstrip('/')
    try:
        url=urlsplit(origin)
    except ValueError:
        return ''
    if (os.environ.get('SAYA_PIN_LOCAL_CHAT')!='1' or not os.environ.get('LAB_ROOT')
            or url.scheme!='http' or url.hostname not in {'127.0.0.1','::1','localhost'}
            or url.username or url.password or url.query or url.fragment or not authorized()):
        return ''
    model=os.environ.get('API_MODEL')
    if not model:
        return ''
    structured=data.get('recall_contract')=='linked'
    revision_scope=data.get('revision_confirmation_scope')
    receipt_schema = receipt_reply_schema(data.get('committed_count')) if data.get('receipt_contract')=='committed' else None
    payload={'model':model,'temperature':0,'max_tokens':440 if structured else 320,
             'chat_template_kwargs':{'enable_thinking':False},
             'messages':[{'role':'system','content':RECEIPT_GUIDANCE if 'receipt_contract' in data else LINKED_RECALL_GUIDANCE if structured else RECALL_GUIDANCE},
                         {'role':'user','content':json.dumps(data,ensure_ascii=False)}]}
    if isinstance(revision_scope,str) and revision_scope:
        payload['max_tokens'] = 160
        payload['messages'][0]['content'] = REVISION_REPLY_GUIDANCE
        payload['response_format'] = {'type':'json_schema','json_schema':{
            'name':'owner_revision_reply','strict':True,'schema':revision_reply_schema(revision_scope)}}
    elif receipt_schema:
        payload['max_tokens'] = 128
        payload['messages'][0]['content'] = RECEIPT_GUIDANCE + ' 使用 JSON 的 text 字段输出正文。'
        payload['response_format'] = {'type':'json_schema','json_schema':{
            'name':'owner_count_ack','strict':True,'schema':receipt_schema}}
    elif structured:
        payload['response_format']={'type':'json_schema','json_schema':{
            'name':'owner_readback','strict':True,'schema':verified_recovery_schema(data['recall_facts'])}}
    try:
        async with httpx.AsyncClient(trust_env=False,timeout=5) as client:
            reply=await client.post(origin+'/chat/completions',json=payload)
            reply.raise_for_status()
        choice=reply.json()['choices'][0]
        body=choice['message']['content']
        if receipt_schema:
            value = json.loads(body)
            body = value.get('text') if isinstance(value,dict) and set(value)=={'text'} else ''
        return body if authorized() and choice.get('finish_reason')=='stop' and isinstance(body,str) else ''
    except (httpx.HTTPError,ValueError,IndexError,KeyError,TypeError):
        return ''



def exact_field_answer(result):
    if not isinstance(result,dict) or result.get('stop_read') or result.get('restricted_context'):return ''
    field=result.get('field_readback')
    if (not isinstance(field,dict) or set(field)!={'id','revision','channel','session','turn','mode','value','answer'}
            or type(field.get('revision')) is not int or not isinstance(field.get('answer'),str)
            or not isinstance(field.get('value'),str) or not 2<=len(field['value'])<=24
            or not 2<=len(field['answer'])<=160 or field['answer'].count(field['value'])!=1):
        return ''
    if field['mode']=='read':
        selected=result.get('selected') or ()
        if (result.get('receipt') or result.get('memory_operation') or len(selected)!=1
                or selected[0].get('id')!=field['id'] or selected[0].get('revision')!=field['revision']
                or not field['answer'].startswith('你') or external_claim(field['answer'])):
            return ''
    elif field['mode']=='update':
        if (result.get('receipt')!='好，我按你新的说法记下了。'
                or not field['answer'].startswith('好，已按你的要求更正这一条。你')):
            return ''
    else:return ''
    return field['answer']


def controls_delivery(result):
    if isinstance(result,dict) and result.get('field_readback'):
        return True
    if isinstance(result, dict) and result.get('retention_unconfirmed'):
        return True
    if isinstance(result,dict) and result.get('observation_source_incomplete'):
        return True
    if observation_material(result) or recall_material(result) or procedure_recall_material(result):
        return True
    if isinstance(result,dict) and (result.get('coverage_status') or result.get('write_opt_out')):
        return True
    if not is_controlled(result):
        return False
    response = result.get('observation_response') or {}
    return bool(receipt_count(result) or result.get('memory_operation') or response.get('state') in {'unchanged', 'unsaved', 'empty', 'not_read'})


def _sentences(text):
    normalized = unicodedata.normalize('NFKC', text)
    return [(re.sub(r'\s+', '', match[1]), match[2] == '?')
            for match in re.finditer(r'([^。.!！？?；;：:\n]+)([。.!！？?；;：:\n]?)', normalized)
            if match[1].strip()]


def _safe_negative(sentence, question, state):
    sentence = _FILLER.sub('', sentence, count=1)
    if not sentence:
        return False
    if question:
        return bool(_QUESTION.fullmatch(sentence) or _CLARIFY.fullmatch(sentence))
    if state == 'unknown' and '确认' not in sentence:
        return False
    return bool(_NEGATIVE.fullmatch(sentence) or state != 'unknown' and _CANCELLED.fullmatch(sentence))


def external_claim(text):
    """Detect memory-operation claims in otherwise ordinarily streamed text."""
    return any(_MEMORY_CLAIM.search(sentence) and not _safe_negative(sentence, question, 'not_committed')
               for sentence, question in _sentences(text))


def _scope_commit_sentence(sentence, result):
    op = result.get('memory_operation') or {}
    slots = result.get('observation_revision_slots')
    if (op.get('intent') != 'revise' or op.get('state') != 'committed'
            or not op.get('context_ready') or not op.get('coverage_known')
            or op.get('replayed') or len(op.get('items') or ()) != 1
            or not slots or not slots.get('audience') or not slots.get('labels')):
        return False

    def action(value):
        return re.sub(r'(?<=[听看收得])到', '', value).replace('的', '')

    body = _FILLER.sub('', sentence, count=1).replace('**', '')
    # These forms express an exclusive audience, with no open-text tail.
    match = re.fullmatch(
        r'(?:(?:我|这次)?只把["“「]?(?P<direct>[^"”」,，]+?)["”」]?(?:这一?点|这一?项|这件事)'
        r'(?:限定|限)(?:在|为)|'
        r'(?:这个限定很清晰[—–-]+)?["“「]?(?P<topic>[^"”」,，]+?)["”」]?(?:这一?点|这一?项|这件事)'
        r'[,，]?(?:范围收拢到|只适用于|仅限于|只限于))'
        r'(?P<audience>[^,，]+?)(?:身上|面前)?'
        r'(?:[,，](?:其他都没变|其余都没变|其它保持原样|其他内容保持原样))?', body)
    if not match:
        return False
    label = match['direct'] or match['topic']
    return (action(label) in {action(item) for item in slots['labels']}
            and match['audience'] in {slots['audience'], '你'+slots['audience'], '你的'+slots['audience']})


def _approved_focuses(result):
    focus = result.get('observation_focus')
    if not isinstance(focus, str) or not focus:
        return set()
    approved = set()
    for variant in (focus, result.get('observation_requested_scope')):
        if not isinstance(variant, str):
            continue
        for phrase, question in _sentences(re.sub(r'^用户', '你', variant)):
            if not question:
                approved.update((phrase, phrase.removeprefix('但')))
    return approved


def allow_answer(text, result=None, *, fresh=True):
    """Validate the actual visible draft. Unclassified mutation prose fails closed."""
    if not isinstance(text, str) or not text.strip():
        return False
    if not is_controlled(result):
        return not external_claim(text)
    if not fresh:
        return False
    op = result.get('memory_operation') or {}
    response = result.get('observation_response') or {}
    state = op.get('state')
    if state is None and response.get('state') in {'found', 'empty', 'not_read'}:
        return not external_claim(text)
    if state is None:
        state = 'unknown'
    clauses = _sentences(text)
    if state in {'ambiguous', 'conflict', 'not_committed', 'unknown', 'unchanged'}:
        return bool(clauses) and all(_safe_negative(sentence, question, state) for sentence, question in clauses)
    if state not in {'committed', 'partial'} or not op.get('items'):
        return False
    if not op.get('context_ready'):
        return all(_safe_negative(sentence, question, 'unknown') for sentence, question in clauses)
    if op.get('replayed'):
        return all(_safe_negative(sentence, question, 'unchanged') for sentence, question in clauses)
    supported = {sentence for row in result.get('memories', ()) if isinstance(row.get('fact'), str)
                 for sentence, _ in _sentences(re.sub(r'^用户', '你', row['fact']))}
    supported = _approved_focuses(result) or supported
    if op.get('intent') == 'revise' and not supported:
        return False
    acknowledgement = _REVISION_SUCCESS if op.get('intent') == 'revise' else _SUCCESS
    for sentence, question in clauses:
        body = _FILLER.sub('', sentence, count=1)
        if (not question and (body in supported or op['state'] == 'committed' and acknowledgement.fullmatch(body) or _scope_commit_sentence(body, result)
                              or op.get('coverage_known') and len(op['items']) == 1
                              and op['state'] == 'committed'
                              and body in {'其他部分保持原样','其他部分保持不变','其余部分保持原样',
                                           '其余保持原样','其他内容照旧','其他内容保持原样'})):
            continue
        return False
    return bool(clauses) and (op.get('intent') != 'revise' or any(
        _FILLER.sub('', sentence, count=1) in supported or _scope_commit_sentence(sentence, result)
        for sentence, question in clauses if not question))


_OPERATION_VOCABULARY = re.compile(
    r'记(?:住|下|好|录|牢|在|进|忆)|(?:存|入|留|归)档|保(?:存|留)|写(?:进|入)|录入|收录|'
    r'存(?:进|下|入|于|了|好)|更新|修正|更正|修改|删除|遗忘|撤回|提交|认可|确认'
)
_DENIED_MUTATION = re.compile(r'^(?:我|本轮|这次)?[^；;。！？]{0,10}(?:从未|不曾|没有|没|未|并未)'
                              r'[^；;。！？]{0,8}(?:修改|更正|修正|写入|存档|保存|更新|改(?:了|动|过|好|$))')
_NO_WRITE = re.compile(
    r'(?:(?:好的?|嗯|明白了)[，,]\s*)?(?:(?:聊天)?这(?:轮|次|段(?:话)?|条|件事)|我|本轮|暂时|这次我){0,2}'
    r'(?:不|不会|没有|没|未)(?:将|把)?(?:这(?:段(?:话)?|条|件事)|它)?'
    r'(?:写(?:进|入)(?:长期)?记忆|存档|留档|录入|保存|存入(?:长期)?记忆)'
    r'(?:了)?[。！!\s]*'
)


class PendingReplyFilter:
    """Hold one sentence boundary so partial save claims do not reach the client."""

    def __init__(self):
        self.buffer = ''

    def feed(self, text, *, final=False):
        parts = re.split(r'(?<=[。！？!?；;])|(?<=\n)', self.buffer + text)
        self.buffer = '' if final else parts.pop()
        return ''.join(part for part in parts if not (_AUTO_SAVE_CLAIM.search(part)
                       or _MEMORY_CLAIM.search(part) or implies_future_memory(part)))


def pending_reply_text(text):
    return PendingReplyFilter().feed(text, final=True).strip()


def _no_operation_claims(text, *, write_opt_out=False):
    parts = re.split(r'(?<=[。！？!?；;])|\n', text)
    kept = [part for part in parts if (not _OPERATION_VOCABULARY.search(part)
                                       and not _AUTO_SAVE_CLAIM.search(part)
                                       and not external_claim(part) and not (write_opt_out and implies_future_memory(part)))
            or write_opt_out and (_NO_WRITE.fullmatch(part.strip()) or denied_ack(part))]
    return text if len(parts)==len(kept) else ''.join(kept).strip()


# These outcomes describe this lookup only, never the contents of the complete store.
_OBSERVATION_UNAVAILABLE = {
    'empty': re.compile(
        r'(?:(?:我|这次|本轮|目前|我这次|暂时|我暂时)\s*){0,3}'
        r'(?:还)?(?:没有|没|未能)(?:找到|查到|看到|检索到)'
        r'(?:任何)?(?:这组|这些|对应的|相关的|可核验的|有关的|相关的可核验)?'
        r'(?:观察(?:记录)?|相关记录|对应记录)[。！!\s]*'
    ),
    'not_read': re.compile(
        r'(?:(?:我|这次|本轮|目前|我这次|暂时|我暂时)\s*){0,3}'
        r'(?:还)?(?:没有|没|未能)(?:读取|查看|核实|查阅)'
        r'(?:长期记忆|这组观察|这些记录|这些观察|相关记录)[。！!\s]*'
    ),
}


def verified_dialogue(text, result, *, fresh):
    """Keep whole independently honest sentences when a refused edit draft wanders."""
    if isinstance(result,dict) and result.get('field_readback'):
        return exact_field_answer(result) if fresh else ''
    if isinstance(result,dict) and result.get('observation_source_incomplete'):
        return ''
    if isinstance(result, dict) and result.get('retention_unconfirmed'):
        return pending_reply_text(text) if fresh and isinstance(text, str) else ''
    if count := receipt_count(result or {}):
        return count_ack(text, count) if fresh and not result.get('write_opt_out') else ''
    response = (result or {}).get('observation_response') or {}
    if not (result or {}).get('memory_operation') and (bound := _OBSERVATION_UNAVAILABLE.get(response.get('state'))):
        return text if fresh and isinstance(text,str) and bound.fullmatch(text.strip()) else ''
    if material := observation_material(result) or recall_material(result) or procedure_recall_material(result):
        return _checked_readback(text, material, quote_runs=result.get('observation_quote_runs'),
                                 allow_joined_quote=bool(observation_material(result))) if fresh else ''
    if (isinstance(result,dict) and (result.get('coverage_status') or result.get('write_opt_out'))
            and not is_controlled(result)):
        if not fresh or not isinstance(text,str):
            return ''
        return _no_operation_claims(text, write_opt_out=result.get('write_opt_out') is True)
    op = (result or {}).get('memory_operation') or {}
    if op.get('state') in {'committed','partial'} and isinstance(text,str):
        if any(not question and _safe_negative(sentence,question,'not_committed')
               or not question and _DENIED_MUTATION.search(sentence)
               for sentence,question in _sentences(text)):
            return ''
    if allow_answer(text, result, fresh=fresh):
        return text
    op = result.get('memory_operation') or {}
    response = result.get('observation_response') or {}
    state = op.get('state') or ('unknown' if response.get('state') in {'unchanged', 'unsaved'} else '')
    if fresh and state == 'committed' and isinstance(text, str):
        focuses = (_approved_focuses(result) if op.get('intent') == 'revise'
                   and op.get('context_ready') and op.get('coverage_known')
                   and not op.get('replayed') and len(op.get('items') or ()) == 1 else set())
        for part in re.split(r'(?<=[。！？!?；;])|\n', text):
            clauses = _sentences(part)
            if len(clauses) == 1 and not clauses[0][1] and _scope_commit_sentence(clauses[0][0], result):
                return part.strip()
            if not focuses or re.search(r'[“”「」『』"]', part):
                continue
            # Admit a complete approved clause only at a sentence boundary,
            # or before a separate explanatory aside in a completed sentence.
            head, _, tail = part.partition('——')
            if tail:
                slots = result.get('observation_revision_slots') or {}
                audience = slots.get('audience')
                if (not isinstance(audience, str) or not audience or audience not in tail
                        or not tail.rstrip().endswith('。')
                        or not re.match(r'\s*这(?:份|个|类|点|条|种)', tail)
                        or re.search(r'不是|并非|并没|不对|不准确|其实|也许|或者|是指|[？?]', tail)):
                    continue
            head = head.strip().removeprefix('但').rstrip('。').strip()
            if head and len(parsed := _sentences(head)) == 1 and not parsed[0][1] and parsed[0][0] in focuses:
                return head + '。'
        return ''
    if (not fresh or state not in {'ambiguous', 'not_committed', 'conflict', 'unknown', 'unchanged'}
            or not isinstance(text, str) or re.search(r'["“”「」『』]', text)):
        return ''
    supported = []
    for part in re.split(r'(?<=[。！？!?；;])|\n', text):
        part = part.strip()
        clauses = _sentences(part)
        if (part and part.endswith(('。','？','?','！','!'))
                and len(clauses) == 1 and _safe_negative(*clauses[0], state)):
            supported.append(part)
    return '\n'.join(supported)

CONFIRMATION_GUIDANCE = (
    '你是 Saya。用户这次的单项修订已核实。若材料提供范围原话，返回 JSON 对象'
    ' {"scope":"已核验","intro":"一句自然的单项修订确认"}。scope 必须为「已核验」。'
    'intro 只确认改了这一点，十余字即可；范围会和说法一起显示，无须在 intro 复述。'
    '不要说保存、停用或改了别的。材料未给范围原话 时，只返回一句自然确认并逐字保留排他限定和对象。'
    '不引入理由、看法或感受，不再执行修改。'
)


def verified_requested_scope(result, *, fresh):
    requested = result.get('observation_requested_scope')
    if not fresh or not isinstance(requested, str) or not requested:
        return ''
    sentence = requested.rstrip('。') + '。'
    return sentence if allow_answer(sentence, result, fresh=True) else ''


def _bind_revision_choice(response, verified_scope, *, require_intro=False):
    if not verified_scope or not isinstance(response, str):
        return ''
    try:
        choice = json.loads(re.sub(r'^```(?:json)?\s*|\s*```$', '', response.strip()))
    except ValueError:
        return ''
    if not isinstance(choice, dict) or choice.get('scope') != '已核验':
        return ''
    intro = choice.get('intro')
    if isinstance(intro, str) and len(parts := _sentences(intro)) == 1 and not parts[0][1]:
        if _REVISION_SUCCESS.fullmatch(_FILLER.sub('', parts[0][0], count=1)):
            return intro.strip().rstrip('。') + '。' + verified_scope
    return '' if require_intro else verified_scope


def verified_automatic_group_count(result, *, fresh):
    if (not fresh or not result or not result.get('saved_automatically') or result.get('retention_unconfirmed')
            or result.get('stop_write') or result.get('write_opt_out') or result.get('stop_read')
            or result.get('restricted_context') or result.get('receipt') or is_controlled(result)
            or observation_material(result) or recall_material(result) or procedure_recall_material(result)):
        return 0
    return automatic_group_count(result)


def verified_automatic_group_notice(result, *, fresh):
    count = verified_automatic_group_count(result, fresh=fresh)
    return count_ack(f'这次已保存{count}项记忆。', count)


class AutomaticReplyFilter:
    """Allow independently checked, complete conversational sentences before the final body."""

    def __init__(self):
        self.buffer = ''

    def feed(self, text, *, final=False):
        parts = re.split(r'(?<=[。！？!?；;])|(?<=\n)', self.buffer + text)
        self.buffer = '' if final else parts.pop()
        return ''.join(part for part in parts if pending_reply_text(part) and _no_operation_claims(part))



def pending_dialogue_ack():
    return pending_reply_text('好，我明白你的意思了。')


def verified_empty_draft_fallback(result, *, fresh):
    """Do not turn an unverified memory claim into a failure to communicate.
    This is only dialogue; it neither authorizes nor executes a memory write.
    """
    if not fresh or not isinstance(result,dict) or any(result.get(k) for k in (
            'receipt','write_opt_out','stop_read','restricted_context',
            'observation_source_incomplete','coverage_status','observation_response')) or (
            observation_material(result) or recall_material(result) or procedure_recall_material(result)):
        return ''
    op=result.get('memory_operation') or {}
    if (result.get('retention_unconfirmed') and not op and not result.get('saved_automatically') and not result.get('stop_write')):
        return pending_dialogue_ack()
    if op.get('intent')=='revise' and op.get('state') in {'ambiguous','conflict','not_committed'} and not op.get('items') and not op.get('replayed'):
        text='这次没有修改任何记录。'
        if op.get('state')=='ambiguous':text+='你指的是哪条记忆？'
        return verified_dialogue(text,result,fresh=True)
    return ''


async def approved_revision_dialogue(text, result, fresh, rewrite=None):
    """Rephrase a confirmed edit at most once, with the same delivery gate."""
    material = observation_material(result) or recall_material(result) or procedure_recall_material(result)
    approved = verified_dialogue(text, result, fresh=fresh())
    if material:
        result['recall_delivery'] = 'original' if approved else 'withheld'
        if approved or not fresh() or rewrite is None:
            _trace_recall(result, material, text)
            return approved
        observation = bool(observation_material(result))
        linked = bool(os.environ.get('LAB_ROOT') and os.environ.get('SAYA_PIN_LOCAL_CHAT')=='1')
        mode = '首次观察，未认可' if observation else '已认可观察的回顾' if recall_material(result) else '流程回顾'
        candidates = {f's{i}':fact for i,fact in enumerate(material,1)}
        projections = {key:_readback_projection(fact,stored=not observation) for key,fact in candidates.items()}
        payload = {'recall_facts': projections if linked else list(projections.values()),'mode':mode}
        if linked:
            payload['recall_contract']='linked'
        try:
            async with asyncio.timeout(6):
                raw = await rewrite(payload)
        except TimeoutError:
            _trace_recall(result, material, text)
            return ''
        rephrased = linked_readback(raw, candidates) if linked else raw
        approved = verified_dialogue(rephrased, result, fresh=fresh())
        if approved:
            result['recall_delivery'] = 'revised'
        _trace_recall(result, material, text, rephrased, proposal=raw if linked else None)
        return approved
    if approved or not fresh():
        return approved
    fallback=verified_empty_draft_fallback(result,fresh=fresh())
    if fallback:
        return fallback if fresh() else ''
    count = receipt_count(result)
    if rewrite is not None and (count or result.get('write_opt_out')):
        contract = {'receipt_contract': 'committed' if count else 'opt_out'}
        if count:
            contract['committed_count'] = count
        try:
            async with asyncio.timeout(6):
                corrected = await rewrite(contract)
        except TimeoutError:
            return ''
        return verified_dialogue(corrected, result, fresh=fresh())
    operation = result.get('memory_operation') or {}
    focus = result.get('observation_focus')
    if (operation.get('intent') != 'revise' or operation.get('state') != 'committed'
            or operation.get('replayed') or not operation.get('context_ready')
            or not operation.get('coverage_known') or len(operation.get('items') or ()) != 1
            or not isinstance(focus, str) or not focus):
        return ''
    require_intro = result.get('observation_requires_natural_confirmation') is True
    if require_intro:
        scope = verified_requested_scope(result, fresh=fresh())
        if rewrite is None or not scope or len(_sentences(scope)) != 1:
            return ''
        try:
            async with asyncio.timeout(6):
                raw = await rewrite({'revision_confirmation_scope':scope})
        except TimeoutError:
            return ''
        return verified_revision_reply(raw,result,fresh=fresh())
    if rewrite is None:
        return verified_requested_scope(result, fresh=fresh())
    data = {'核验的改动': focus}
    requested = result.get('observation_requested_scope')
    if requested:
        data['范围原话'] = requested
    try:
        async with asyncio.timeout(6):
            rephrased = await rewrite(data)
    except TimeoutError:
        rephrased = ''
    current = fresh()
    scope = verified_requested_scope(result, fresh=current)
    return (_bind_revision_choice(rephrased, scope, require_intro=require_intro)
            or verified_dialogue(rephrased, result, fresh=current)
            or ('' if require_intro else scope))


def _trace_recall(result, material, draft, rephrased=None, *, proposal=None):
    from pathlib import Path

    if not (os.environ.get('LAB_RETENTION_TRACE') == '1' and os.environ.get('LAB_ROOT')
            and os.environ.get('SAYA_PIN_LOCAL_CHAT') == '1'):
        return
    event = {'source':result['recall_delivery'],'authorized':list(material),'draft':draft,
             'rewrite':rephrased,'linked_proposal':proposal,
             'type':'observation' if result.get('observation_evidence') else 'readback'}
    try:
        with (Path(os.environ['LAB_ROOT'])/'owner-recall-delivery.jsonl').open('a') as handle:
            handle.write(json.dumps(event,ensure_ascii=False)+'\n')
    except OSError:
        import logging
        logging.getLogger(__name__).warning('Isolated recall trace could not be written')
