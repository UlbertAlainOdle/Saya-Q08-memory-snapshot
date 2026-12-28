"""Resolve an explicitly named audience field before accepting a local patch."""

from dataclasses import dataclass
import re

from . import owner_joint_decisions as joint


_AUDIENCE_CHANGE = re.compile(
    r'^\s*(?:请(?:你)?|帮我)?\s*(?:只|仅|单独)?(?:修正|更正|修改|纠正)'
    r'(?:我)?(?P<reference>[^，,。！？!?；;\n]{3,36}?)的对象[，,]\s*'
    r'(?P<proof>(?:现在|以后|目前)(?:只|仅)[^，,。！？!?；;\n]{3,50})[，,]\s*'
    r'(?:其余|其他|别的)(?:的)?观察(?:保持原样|保持不变|照旧|不改)[。！!]?\s*$'
)
_AUDIENCE_PREFIX = re.compile(r'^(?:现在|以后|目前)(?:只|仅)')
_AUDIENCE_PATCH = (
    '你只提出对一条已定位的用户观察中对象的局部替换。输入是证据。'
    '保留主体、动作、排他词、适用范围和其余正文。返回 '
    '{"old":"从原条目逐字摘出的旧对象","new":"本轮明确给出的新对象","evidence":"支持新对象的完整本轮分句"}。'
    '旧值及新值均只包含对象本身。不同意、假设、范围不明或没有局部替换时返回空对象。'
)


@dataclass(frozen=True)
class AudienceRequest:
    reference: str
    proof: str


def audience_request(text):
    match = _AUDIENCE_CHANGE.fullmatch(text)
    if not match:
        return None
    return AudienceRequest(match['reference'],match['proof'])


def audience_slot(request, item, allowed):
    original=item.canonical_text
    statement=original.rstrip('。')
    if not statement.startswith(('用户只','用户仅')):
        return None
    content=statement[3:]
    new_content=_AUDIENCE_PREFIX.sub('',request.proof,count=1)
    slots=[]
    for cut in range(1,len(request.reference)-1):
        action, context = request.reference[:cut], request.reference[cut:]
        if not (content.startswith(action) and content.endswith('的'+context) and new_content.startswith(action)):
            continue
        start=3+len(action)
        end=len(statement)-len(context)-1
        old, new=original[start:end],new_content[len(action):]
        if (old==new or not 2<=len(old)<=36 or not 2<=len(new)<=36
                or not allowed(old) or not allowed(new) or re.search(r'[，,。！？!?；;\n]',old+new)):
            continue
        slots.append((start,end,old,new))
    return slots[0] if len(slots)==1 else None


async def judge_audience(classify, current, item, request, allowed):
    slot=audience_slot(request,item,allowed)
    if slot is None or current.count(request.proof)!=1 or not allowed(request.proof):
        return None
    start,end,old,new=slot
    from .owner_memory_coverage import TASK, ProposalTask
    properties = {'old':{'enum':['',old]},'new':{'enum':['',new]},
                  'evidence':{'enum':list(dict.fromkeys(('',request.proof,current)))}}
    schema={'type':'object','properties':properties,'required':list(properties),'additionalProperties':False}
    token=TASK.set(ProposalTask(schema,budget=650))
    try:
        raw=await classify(_AUDIENCE_PATCH,{'current':current,'reference':request.reference,
                                           'item':{'id':item.id,'revision':item.revision,'body':item.canonical_text}})
    finally:
        TASK.reset(token)
    if not isinstance(raw,dict) or raw.keys()!={'old','new','evidence'} or (raw['old'],raw['new'])!=(old,new):
        return None
    evidence = raw['evidence']
    if (not isinstance(evidence,str) or request.proof not in evidence or current.count(evidence)!=1
            or not allowed(evidence)):
        return None
    statement=item.canonical_text[:start]+new+item.canonical_text[end:]
    if not allowed(statement) or joint.OBSERVATION_UNSUPPORTED.search(statement):
        return None
    return joint.Decision('revise_observation',item.metadata['joint_topic'],statement,evidence,target=item)
