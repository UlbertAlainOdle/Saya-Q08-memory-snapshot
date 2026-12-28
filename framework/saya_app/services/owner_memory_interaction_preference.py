"""Original-source conditions for standing preferences about assistant behavior."""
import re

from . import owner_memory_a_routes as routes, owner_memory_mixed as mixed
from .owner_memory_groups import EvidenceSpan, GroupMeaning

# Grammatical ownership and time boundaries apply independently of topic.
# An ASCII assistant identifier must have real identifier boundaries even
# when directly adjacent to CJK text. Do not fold lookalike Unicode letters
# or match a substring of another identifier (including other scripts).
ASSISTANT_NAME = (r'(?<![^\W\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af\u3040-\u30ff\u31f0-\u31ff\uac00-\ud7af])'
                  r'(?<![A-Za-z0-9_][.-])(?ai:\bSaya\b)(?![.-][A-Za-z0-9_])'
                  r'(?![^\W\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af\u3040-\u30ff\u31f0-\u31ff\uac00-\ud7af])')
_ASSISTANT_ADDRESSEE = re.compile(r'你|'+ASSISTANT_NAME)
# Unlike an exact name token, a name-only reference in a response must
# express a local assistant directive or owner request, not merely mention
# an assistant product, model, team or third party.
_NAME_PREFIX = r'(?:(?:就|才|再|则|那么|这时|先|直接|然后|接着)\s*)*'
_NAME_ACTION = (r'(?:可以|应该|需要|最好|不用|不必|不要|别|就|再|先|能|必须|直接|尽量|只|仅|'
                r'帮(?=我|用户|忙|着|助)|替(?=我|用户)|提醒|提示|问|询问|核对|检查|查找|整理|'
                r'记录|登记|填写|列出|保存|保留|展示|确认|反馈|说明|标记|查|看|写|记|填|改)')
_NAME_DIRECTIVE = re.compile(
    r'^'+_NAME_PREFIX+ASSISTANT_NAME+r'\s*'+_NAME_ACTION
    +r'|^(?:我\s*)?'+_NAME_PREFIX
    +r'(?:希望|建议|要求|请|麻烦|需要|不需要|不用|不必|不希望|不要求|不建议)\s*'
    +ASSISTANT_NAME+r'\s*'+_NAME_ACTION
)


def _response_addressee(text):
    # Preserve the established second-person branch; names alone must be
    # direct local grammatical addressees, not incidental mentions.
    return bool('你' in text or _NAME_DIRECTIVE.search(text))
_CONDITIONAL_OPENING = re.compile(r'^(?:除非|只有|如果|要是|若|一旦|当(?=我|你|遇到|'+ASSISTANT_NAME+r')|遇到|在.{1,24}(?:时|情况下))')
_RECURRING_SCOPE = re.compile(r'下次|今后|以后|往后|平时|每(?:次|当)|通常|一直|习惯|一贯|经常|向来')
_GENERIC_CONDITION = re.compile(r'^(?:如果|要是|若|当(?=我|你|遇到|'+ASSISTANT_NAME+r')|遇到)')
_ASSISTANT_DIRECTIVE = re.compile(r'你.{0,10}(?:可以|应该|需要|最好|不用|不必|不要|别|就|再|先|能|必须|直接|尽量)|(?:希望|建议|要求)你|'+_NAME_DIRECTIVE.pattern)
_TIME_BOUND = re.compile(r'今天|这次|本次|本轮|这轮|这回|此刻|眼下|暂时|目前|刚刚|现在|当前')
_NON_STANDING = re.compile(r'假设|万一|假如|举例|比如说|他(?:说|告诉)|她(?:说|告诉)|我听说|只是试试|仅本轮')


def generic_conditional_opening(value):
    # 当 + event/state can be an alternative condition without a first-person
    # pronoun. Limit this wider form to the two-scenario assistant directive.
    return bool(_CONDITIONAL_OPENING.match(value) or re.match(r'^当(?!前|天|然|初|时|作|成|选|兵|事|中|年|面|晚|场|心|堂).{2,}',value)
                or re.match(r'^(?:当然|不过|但是|但)?[^，。！？；]{1,32}(?:的话|的时候|情况下)(?:$|就|才|则|你|'+ASSISTANT_NAME+r')',value))


def implicit_standing(source, addresses):
    """A general two-scenario instruction to the assistant, not a one-off."""
    if len(addresses)<3:
        return False
    parts=[source.quote(source.address(i)) for i in addresses]
    body=source.text[source.address(addresses[0]).start:source.address(addresses[-1]).end]
    return bool(_GENERIC_CONDITION.match(parts[0]) and _ASSISTANT_ADDRESSEE.search(parts[0])
        and _ASSISTANT_DIRECTIVE.search(parts[1]) and any(generic_conditional_opening(v) for v in parts[2:])
        and not (_TIME_BOUND.search(body) or _NON_STANDING.search(body) or re.search(r'[?？]|https?://',body,re.I)))



def eligible_for_preference(source, addresses):
    spans = [source.address(index) for index in addresses]
    opening = source.quote(spans[0])
    return (3 <= len(spans) <= 12 and len(source.text[spans[0].start:spans[-1].end]) <= 320
            and (_RECURRING_SCOPE.search(opening) or implicit_standing(source,addresses)) and not mixed.finite_span(opening)
            and all(mixed.owner_span(source, span) for span in spans)
            and any(_response_addressee(source.quote(span)) for span in spans[1:]))


def conditional_preference_schema(addresses, ordinary):
    positions = {'type':'array', 'items':{'type':'integer', 'enum':addresses},
                 'maxItems':len(addresses)}
    return mixed.record(kind={'type':'string','enum':['互动偏好', *ordinary]},
                        situation=positions, usual_response=positions,
                        exceptions={'type':'array',
                                    'items':mixed.record(condition=positions, response=positions),
                                    'maxItems':4})


# Renderer is restricted to verified owner-addressed interaction preferences.
# Ambiguous group pronouns, foreign/quoted text and lexical ambiguity are not
# guessed. A source-only item is marked unresolved rather than called G3 pass.
_AMBIGUOUS_PERSON = re.compile(r'我们|咱们|咱|你们|我方|你方|我国|我军|我党|我辈|彼我|[“”「」『』‘’]' + '|'+re.escape(chr(34))+'|'+re.escape(chr(39)))
_PERSON_TOKEN = re.compile(r'(?<![自忘无唯本超小大])我|你')
# Positive possessive/collective grammar only. A bare single-character
# institution prefix is not enough: 校样/校对, 处理, 组装 and 部署 are
# ordinary owner predicates. Never infer the organization or its membership.
# Require an organization noun/abbreviation AND an explicit grammatical
# affiliation, existence, temporal, organizational action or member cue.
_REFERENT_PERSON = r'(?:(?<![自忘无唯本超小大])我|你)'
_ORGANIZATION_HEAD = (r'(?:机构|单位|公司|部门|团队|学校|学院|医院|实验室|研究所|研究院|'
                      r'课题组|工作组|项目组|图书馆|协会|委员会|[校院司馆厂部局处系班组队])')
_ORGANIZATION_CUE = (r'(?:的|有|无|将|已经|已|正在|还|都|也|各|全|'
                     r'每(?:周|月|年|天|次)|(?:本|下|上)(?:周|月|年|次)|'
                     r'所属|下属|领导|成员|人员|老师|学生|职工|员工|同学|代表|负责人|'
                     r'发布|通知|安排|提交|召开|要求)')
_INSTITUTIONAL_POSSESSIVE = re.compile(_REFERENT_PERSON+_ORGANIZATION_HEAD+r'(?='+_ORGANIZATION_CUE+r')')
# Explicit owner + named other remains distinct; unresolved dyads and formal
# plural pronouns without identified participants cannot be forced to one user.
_UNBOUND_COLLECTIVE = re.compile(_REFERENT_PERSON+r'(?:俩|两人|二人|三人|等(?=均|皆|共同|一致|各自|都))')

_IMPLICIT_RESPONSE = re.compile(r'^(就|才|再|则|那么|这时|先|直接|可以|不用|不必|别|不要|请|麻烦)')


def third_person_body(source_text, spans):
    """Render only directly addressed, verified clauses; keep their source spans.

    The renderer never paraphrases, invents objects, strips negation or changes
    conditions. If a referent cannot be resolved, retain source as unresolved.
    """
    start,end=spans[0].start,spans[-1].end
    raw=source_text[start:end]
    if _AMBIGUOUS_PERSON.search(raw) or _INSTITUTIONAL_POSSESSIVE.search(raw) or _UNBOUND_COLLECTIVE.search(raw):
        return None
    parts=[]
    cursor=start
    for n,span in enumerate(spans):
        parts.append(source_text[cursor:span.start])
        text=_PERSON_TOKEN.sub(lambda m: '用户' if m[0]=='我' else 'Saya',span.quote)
        if n%2==1:
            # Scope validation has already established this is a response
            # addressed to Saya, not a second owner activity.
            if (not re.search(r'用户|Saya',text,re.I) and _IMPLICIT_RESPONSE.match(text)):
                text='Saya'+text
            elif re.match(r'^(?:希望|建议|要求|不希望|不要求)Saya',text):
                text='用户'+text
        parts.append(text)
        cursor=span.end
    parts.append(source_text[cursor:end])
    rendered=''.join(parts)
    if _PERSON_TOKEN.search(rendered):
        return None
    return rendered


def conditional_preference(source, addresses, proposal, current):
    fail = 'unverified_interaction_preference'
    mixed.gate(eligible_for_preference(source, addresses), fail)
    mixed.gate(type(proposal) is dict and set(proposal) == {'kind','situation','usual_response','exceptions'}
               and proposal['kind'] == '互动偏好', fail)
    # A recurring marker inside someone else's report cannot establish
    # ownership. Apply the same outer-scope guard as implicit directives.
    first = source.quote(source.address(addresses[0]))
    marker = _RECURRING_SCOPE.search(first)
    mixed.gate(not marker or not _NON_STANDING.search(first[:marker.start()]), fail)
    exceptions = proposal['exceptions']
    mixed.gate(type(exceptions) is list and 1 <= len(exceptions) <= 4, fail)
    ranges = [proposal['situation'], proposal['usual_response']]
    for edge in exceptions:
        mixed.gate(type(edge) is dict and set(edge) == {'condition','response'}, fail)
        ranges.extend((edge['condition'], edge['response']))
    mixed.gate(all(type(part) is list and part and all(type(i) is int for i in part)
                   for part in ranges), fail)
    mixed.gate([index for part in ranges for index in part] == addresses, fail)

    def evidence(part):
        first, last = source.address(part[0]), source.address(part[-1])
        span = EvidenceSpan(current, first.start, last.end, 'assertion')
        mixed.gate(source.allowed(span.quote) and len(span.quote) <= 320, fail)
        return span

    spans = [evidence(part) for part in ranges]
    mixed.gate(_response_addressee(spans[1].quote), fail)
    # A separate addressed default instruction cannot belong to the scene.
    # The first default atom must itself be an addressed/implicit response,
    # rather than placing an antecedent personal fact into the response.
    mixed.gate(not any(_ASSISTANT_DIRECTIVE.search(source.quote(source.address(i)))
                       for i in proposal['situation'][1:]), fail)
    default_head = source.quote(source.address(proposal['usual_response'][0]))
    mixed.gate(bool(_response_addressee(default_head)
                    or re.match(r'^(?:就|才|再|则|那么|这时|先|直接|可以|不用|不必|别|不要|请|麻烦)', default_head)), fail)
    opening = generic_conditional_opening if implicit_standing(source,addresses) else _CONDITIONAL_OPENING.match
    mixed.gate(all(opening(spans[i].quote) for i in range(2,len(spans),2)), fail)
    # Every explicit condition opener after the first situation must be
    # represented as a condition head, not swallowed into an adjacent
    # situation, condition tail, default or exception response. A nested or
    # ambiguous construction that cannot be represented must abstain.
    condition_heads = {edge['condition'][0] for edge in exceptions}
    actual_heads = {i for i in addresses[1:] if opening(source.quote(source.address(i)))}
    mixed.gate(condition_heads == actual_heads, fail)
    # A standalone assistant directive inside a condition tail is a possible
    # response boundary; do not silently absorb it into the trigger.
    mixed.gate(not any(_ASSISTANT_DIRECTIVE.search(source.quote(source.address(i)))
                       for edge in exceptions for i in edge['condition'][1:]), fail)
    # Every response includes an actual assistant instruction or an explicit
    # implicit-response connector, not simply another condition or topic.
    def response_cue(part):
        q = evidence(part).quote
        return bool(_response_addressee(q) or re.match(r'^(?:就|才|再|则|那么|这时|先|直接|可以|不用|不必|别|不要)',q))
    mixed.gate(all(response_cue(edge['response']) for edge in exceptions), fail)
    body = source.text[spans[0].start:spans[-1].end]
    mixed.gate(source.allowed(body), fail)
    qualifiers = [{'condition':i, 'response':i+1} for i in range(2,len(spans),2)]
    unit = {'interaction_preference':{'situation':0, 'usual_response':1, 'exceptions':qualifiers}}
    # Exact separators only. No second stored copy of the utterance. The
    # authorized evidence spans remain the only content source at read time.
    from hashlib import sha256
    gaps=[source.text[left.end:right.start] for left,right in zip(spans,spans[1:])]
    if all(re.fullmatch(r'[\s，,。！？!?；;、：:]*',gap) for gap in gaps):
        unit['source_layout_v1']={'gaps':gaps,'sha256':sha256(body.encode()).hexdigest()}

    # Keep all original source spans, including polarity and alternatives.
    # The canonical body is a narrowly derived third-person rendering; ambiguous
    # subjects remain explicitly source-only, never a fabricated interpretation.
    derived = third_person_body(source.text,spans)
    if derived and len(derived)<=480 and source.allowed(derived):
        body=derived
        unit['body_rendering']='third_person_v1'
    else:
        unit['body_rendering']='source_only_v1'
    return GroupMeaning('preference','assertion',body,spans[0].quote[:80],tuple(spans),unit_v1=unit)


def recover_unique_partition(source, addresses, proposal, current):
    """Recover only a fully covered but mispartitioned, explicit preference.

    The existing compiler is the only acceptor. Never supply an omitted
    address, reorder evidence, or choose among several valid interpretations.
    """
    from itertools import combinations
    if (not eligible_for_preference(source,addresses) or type(proposal) is not dict
            or set(proposal)!={'kind','situation','usual_response','exceptions'}
            or proposal['kind']!='互动偏好'):
        return None
    exceptions=proposal['exceptions']
    if type(exceptions) is not list or not 1<=len(exceptions)<=4:
        return None
    ranges=[proposal['situation'],proposal['usual_response']]
    for edge in exceptions:
        if type(edge) is not dict or set(edge)!={'condition','response'}:
            return None
        ranges.extend((edge['condition'],edge['response']))
    if (not all(type(part) is list and part and all(type(i) is int for i in part) for part in ranges)
            or [i for part in ranges for i in part]!=addresses):
        return None
    accepted=None
    for cuts in combinations(range(1,len(addresses)),len(ranges)-1):
        parts=[addresses[a:b] for a,b in zip((0,*cuts),(*cuts,len(addresses)))]
        alternate={'kind':'互动偏好','situation':parts[0],'usual_response':parts[1],
                   'exceptions':[{'condition':parts[i],'response':parts[i+1]}
                                 for i in range(2,len(parts),2)]}
        try:
            verified=conditional_preference(source,addresses,alternate,current)
        except routes.ProposalError:
            continue
        if accepted is not None:
            return None
        accepted=verified
    return accepted


def partition_options(source, addresses, current):
    """Enumerate ordered, full-source alternatives BEFORE inference.

    The output enum is a commitment to all ranges, not a repair of an
    incomplete answer. Keep existing structural verification on both sides.
    """
    from itertools import combinations
    if not eligible_for_preference(source, addresses):
        return {}
    choices = {}
    n = len(addresses)
    for size in range(4, min(n, 10) + 1, 2):
        for cuts in combinations(range(1,n),size-1):
            parts = [addresses[lo:hi] for lo,hi in zip((0,*cuts),(*cuts,n))]
            proposal = dict(kind='互动偏好', situation=parts[0], usual_response=parts[1],
                            exceptions=[dict(condition=parts[i], response=parts[i+1])
                                        for i in range(2,size,2)])
            try:
                conditional_preference(source,addresses,proposal,current)
            except routes.ProposalError:
                continue
            def indices(part):
                return ','.join(map(str,part))
            name = '互动偏好 情境[' + indices(parts[0]) + '] 默认[' + indices(parts[1]) + ']'
            for edge in proposal['exceptions']:
                name += ' 条件[' + indices(edge['condition']) + '] 例外回应[' + indices(edge['response']) + ']'
            choices[name] = proposal
            if len(choices)>16:
                # Never truncate alternatives and force a choice.
                return {}
    return choices
