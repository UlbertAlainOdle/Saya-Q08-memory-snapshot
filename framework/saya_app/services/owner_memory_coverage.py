"""One-turn coverage and explicit, source-checked procedure relationships."""
from contextvars import ContextVar
from dataclasses import dataclass
import re

from .owner_memory_value import grounded_value

COVERAGE_PROMPT = """逐段处置获准本人原话，返回一个 JSON 对象。units 每个编号均须有非空角色数组。
角色 action 表示独立、持续、已确定的本人动作。场景 scene、触发 trigger、效果 effect 均不算动作。
另可用 ordinary、recent、ignore、uncertain、stop_write、stop_read。转述、假设、无用内容选 ignore。
一个分句有多个角色或动作时，各写 role:确切原文片段，并在关系中用 s1.1、s1.2 等指对应数组位置。
links 中每条为一个字符串，用空格分隔。例如 scene s2 s1，after s3 s2，
may_skip_if s5 s4 s3，continues s6 s4 s2。效果顺序为效果段、触发段、受影响动作。
只有原话明确“只有…才”时用 may_skip_only_if。禁止省略用 cannot_skip，必须省略用 must_skip。
同时满足多个触发用 s4+s5，任选用 s4|s5，须有原话的连接词支撑。不可从例外反推一个动作。
read 列出现有获准别名（m 开头的旧事实至多三个，h 开头的原话至多两个），可为空。
other 仅输出 ordinary 或 recent 单元，填 at、tier、kind、statement、continuation。无其它事实返回空数组。"""

TASK = ContextVar('owner_memory_coverage_task', default=None)
_ROLES = {'scene','action','trigger','effect','ordinary','recent','ignore','uncertain','stop_write','stop_read'}
_MODES = {'may_skip_if','may_skip_only_if','continues','cannot_skip','must_skip'}
_SENTENCE = re.compile(r'[。！？!?；;\n]')
_SCOPE = re.compile(r'(?:时候|期间|之前|之后|时|前|后)$')
_TRIGGER = re.compile(r'^(?:只有|若|如果|遇到|碰到|碰上|当|一旦)')
_ACTION_HEAD = re.compile(r'^(?:我(?:们)?)?(?:(?:总是|固定|通常|每次)?(?:会|要|就|都会)?)(?:先|再|接着|然后|随后)?')
_ACTION_CUE = re.compile(r'^(?:我(?:们)?(?:会|要|先|再|固定|总是|通常|每次)'
                         r'|固定|总是|通常|先|再|接着|然后|随后)')
_TEMPORARY_SCOPE = re.compile(r'^(?:我(?:们)?)?(?:仅|只)?(?:这次|这回|本次|本轮|这轮|今天|明天|昨天|这周|本周|临时|暂时)')
_SCHEDULE_INSTANCE = re.compile(
    r'^(?:我(?:们)?)?(?:(?:本|这|下|上)(?:个)?(?:周|星期|礼拜|月|年)|'
    r'(?:今天|明天|后天|昨天|前天|今年|明年)|(?:\d{1,4}年)?\d{1,2}月\d{1,2}[号日])')
_REPEATING = re.compile(r'每(?:周|天|月|年|次|到|逢|个)|定期|一律')
_STOP = {'stop_write':re.compile(r'(?:不(?:要|必|用)|别|停止|禁止).{0,10}(?:写进|记进|写入|保存到).{0,4}记忆'
                                 r'|(?:这轮|这次|本轮|这段话|这件事).{0,6}(?:不要|别)(?:再)?记(?:住|下|进记忆)?$'),
         'stop_read':re.compile(r'(?:不(?:要|必|用)|别|关闭|停止).{0,10}(?:读|读取|检索|查|使用).{0,8}(?:长期)?记忆')}
_PERMISSION = re.compile(r'^(?:就|才)?(?:可以不|可不|不用|不必|无需|可以省略|可以省掉|可以跳过)')
_CONTINUES = re.compile(r'(?:还是|仍然|仍须|仍要|仍会|照常|依旧|依然)')
_NEGATION = re.compile(r'不|没|未|无须|勿|别|禁止|跳过|免做|省掉')
_NEGATED_ACTION = re.compile(r'(?:不会|不要|不再|不必|不做|不能|没|未|避免|放弃|别|无需|不得)')
_ORDINARY_KINDS = {'identity','preference','relationship','goal','event','knowledge','reflection'}


def effect_mode(text):
    """Identify literal modality before checking the target; unknown turns fail closed."""
    text = re.sub(r'^(?:但(?:是)?|不过)\s*(?:我(?:们)?)?', '', text.strip())
    if _PERMISSION.match(text):
        return 'may_skip_if'
    if re.match(r'^(?:必须|一定要|要|应当)(?:省略|省掉|跳过)', text):
        return 'must_skip'
    if re.match(r'^(?:不可以|不能|不得|不可|禁止)(?:省略|省掉|跳过|不)', text):
        return 'cannot_skip'
    if _CONTINUES.search(text) and not _NEGATION.search(text):
        return 'continues'
    return None


def _effect_action(mode, proof, action):
    action = _ACTION_HEAD.sub('', action, count=1)
    if len(action) < 2:
        return False
    proof = re.sub(r'^(?:但(?:是)?|不过)\s*(?:我(?:们)?)?', '', proof)
    if mode in {'may_skip_if','may_skip_only_if'}:
        marker = _PERMISSION.match(proof)
        value = proof[marker.end():] if marker else ''
    elif mode == 'must_skip':
        value = re.sub(r'^(?:必须|一定要|要|应当)(?:省略|省掉|跳过)', '', proof)
    elif mode == 'cannot_skip':
        value = re.sub(r'^(?:不可以|不能|不得|不可|禁止)(?:省略|省掉|跳过|不)', '', proof)
    else:
        value = re.sub(r'(?:我(?:们)?)?(?:还是|仍然|仍须|仍要|仍会|照常|依旧|依然)(?:会|要|须)?(?:照常)?', '@', proof, count=1)
        left, _, right = value.partition('@')
        return bool(right and right + left == action)
    # Compact verb alternations with literal evidence, e.g. 填/填写.
    return value == action or any(value == action.replace(long, short, 1)
                                 for long,short in (('填写','填'),('检查','查'),('核对','核')) if action.startswith(long))


@dataclass(frozen=True)
class ProposalTask:
    schema: dict
    budget: int = 500
    web_sync_turn: str = ""


def prepare_input(data, allowed_quote):
    matches = list(re.finditer(r'[^，,。！？!?；;\n]+', data['current']))
    units = {f's{i}':match.group().strip() for i,match in enumerate(matches,1)
             if match.group().strip() and allowed_quote(match.group().strip())}
    memory_ids, history_ids = {}, {}
    memories, past = [], []
    for index,row in enumerate(data.get('memories', ())):
        key = f'm{index}'
        memory_ids[key] = row['id']
        memories.append({**row,'id':key})
    for index,row in enumerate(data.get('past', ())):
        key = f'h{index}'
        history_ids[key] = row['id']
        past.append({**row,'id':key})
    return {'current':data['current'],'units':units,'memories':memories,'past':past}, memory_ids, history_ids


def response_schema(units):
    strings = {'type':'array','items':{'type':'string'}}
    def obj(properties):
        return {'type':'object','properties':properties,'required':list(properties),'additionalProperties':False}
    return obj({'units':obj(dict.fromkeys(units,strings)), 'links':strings,'read':strings,
                'other':{'type':'array','items':obj(dict.fromkeys(
                    ('at','tier','kind','statement','continuation'),{'type':'string'}))}})


def compile_proposal(raw, data, memory_ids, history_ids, allowed_quote, allowed_text):
    text, units = data['current'], data['units']
    empty = ({'public_lookup':False}, (), ())
    if (not isinstance(raw, dict) or set(raw) != {'units','links','read','other'}
            or not isinstance(raw['units'], dict) or raw['units'].keys() != units.keys()
            or not all(isinstance(raw[key], list) for key in ('links','read','other'))
            or len(raw['links']) > 36 or len(raw['other']) > 12 or len(raw['read']) > 5):
        return (*empty,'incomplete_coverage')
    if any(not isinstance(key,str) or key not in (memory_ids | history_ids) for key in raw['read']):
        return (*empty,'unavailable_read_alias')
    chosen = {'public_lookup':False,
              'read_memories':list(dict.fromkeys(memory_ids[key] for key in raw['read'] if key in memory_ids))[:3],
              'read_context':list(dict.fromkeys(history_ids[key] for key in raw['read'] if key in history_ids))[:2]}
    role_rows = {}
    for index,match in enumerate(re.finditer(r'[^，,。！？!?；;\n]+', text),1):
        unit = f's{index}'
        if unit not in units:
            continue
        raw_roles = raw['units'][unit]
        if not isinstance(raw_roles,list) or not 1 <= len(raw_roles) <= 5:
            return (*empty,'missing_disposition')
        for role_index,entry in enumerate(raw_roles,1):
            if not isinstance(entry,str):
                return (*empty,'invalid_role')
            role, delimiter, part = entry.partition(':')
            part = part if delimiter else units[unit]
            if (role not in _ROLES or not part or match.group().count(part) != 1
                    or not allowed_quote(part) or len(raw_roles)>1 and not delimiter):
                return (*empty,'invalid_evidence')
            left = match.start() + match.group().index(part)
            role_rows[unit if len(raw_roles)==1 else f'{unit}.{role_index}'] = role, (left,left+len(part)), part
    def gap(reason):
        return (chosen,(),(),reason)

    for role,_,proof in role_rows.values():
        if role in _STOP:
            if not _STOP[role].search(proof):
                return (*empty,'unverified_control')
            chosen[role] = True
    if chosen.get('stop_read') or chosen.get('stop_write'):
        return ({key:val for key,val in chosen.items() if key in _STOP or key=='public_lookup'},(),(),'explicit_control')

    actions = {key:row for key,row in role_rows.items() if row[0]=='action'}
    if len(actions)>12 or any(not _ACTION_CUE.match(row[2]) or _NEGATED_ACTION.search(row[2])
                              or _PERMISSION.match(row[2]) for row in actions.values()):
        return gap('unsupported_action_polarity')
    if any(a[1][0] < b[1][1] and b[1][0] < a[1][1] for i,a in enumerate(actions.values())
           for b in list(actions.values())[i+1:]):
        return gap('overlapping_actions')

    scenes = {}
    previous = {}
    bounds = {key:[] for key in actions}
    consumed = set()
    def within(left,right):
        return left[1][1] <= right[1][0] and not _SENTENCE.search(text[left[1][1]:right[1][0]])

    for link in raw['links']:
        parts = link.split() if isinstance(link,str) else []
        if len(parts) not in (3,4):
            return gap('invalid_link')
        kind,left_id,right_id = parts[:3]
        left,right = role_rows.get(left_id),role_rows.get(right_id)
        if kind in ('scene','after'):
            if len(parts)!=3 or left_id not in actions or right is None or not within(right,left):
                return gap('invalid_action_relation')
            if kind=='scene':
                if (left_id in scenes or right[0]!='scene' or not _SCOPE.search(right[2])
                        or _TEMPORARY_SCOPE.match(right[2])
                        or data.get('plan_mode') and _SCHEDULE_INSTANCE.match(right[2])
                        and not _REPEATING.search(right[2])):
                    return gap('unverified_scene')
                scenes[left_id] = right
            else:
                if left_id in previous or right_id not in actions or not re.match(r'^(?:再|接着|然后|随后)',left[2]):
                    return gap('unverified_order')
                previous[left_id] = right_id
            continue
        if kind not in _MODES or len(parts)!=4 or left is None or left[0]!='effect':
            return gap('invalid_effect_link')
        target = parts[3]
        if target not in actions or left_id in consumed:
            return gap('effect_target_missing')
        trigger_ids = re.split(r'[+|]',right_id)
        triggers = [role_rows.get(key) for key in trigger_ids]
        if (len(set(trigger_ids))!=len(trigger_ids) or '+' in right_id and '|' in right_id
                or any(row is None or row[0]!='trigger' or not within(row,left) for row in triggers)
                or not _TRIGGER.match(triggers[0][2]) or any(row[1][0]<=actions[target][1][1] for row in triggers)
                or triggers!=sorted(triggers,key=lambda row:row[1])):
            return gap('invalid_trigger')
        if any(key not in trigger_ids and row[0]=='trigger' and within(triggers[0],row) and within(row,left)
               for key,row in role_rows.items()):
            return gap('intervening_trigger')
        trigger = (triggers[0][1][0],triggers[-1][1][1])
        condition = text[slice(*trigger)]
        if len(triggers)>1:
            joiner = r'或|任一' if '|' in right_id else r'且|同时|并且|都满足'
            if any(not re.search(joiner,text[a[1][1]:b[1][0]]+b[2]) for a,b in zip(triggers,triggers[1:])):
                return gap('unsupported_condition_join')
        actual = effect_mode(left[2])
        if condition.startswith('只有') and actual=='may_skip_if' and left[2].startswith('才'):
            actual = 'may_skip_only_if'
        if actual!=kind or not _effect_action(kind,left[2],actions[target][2]):
            return gap('contradictory_effect')
        if sum(_effect_action(kind,left[2],row[2]) for row in actions.values()) != 1:
            return gap('ambiguous_effect_target')
        if any(bound[1]==trigger for bound in bounds[target]):
            return gap('duplicate_or_conflicting_effect')
        # Original connector stays in the evidence, including any all/any semantics.
        bounds[target].append((kind,trigger,left[1]))
        consumed.update((left_id,*trigger_ids))

    if (any(role in {'effect','trigger'} and key not in consumed for key,(role,_,_) in role_rows.items())
            or any(role not in {'action','ordinary','recent'} and _ACTION_CUE.match(part)
                   and not _NEGATED_ACTION.search(part) and effect_mode(part) is None
                   for role,_,part in role_rows.values() if role in {'ignore','uncertain'})
            or any((_TRIGGER.match(part) or effect_mode(part) is not None) and role not in {'trigger','effect'}
                   for role,_,part in role_rows.values() if role in {'ignore','uncertain','ordinary','recent'})):
        return gap('uncovered_procedure_evidence')

    missing = set(actions) - scenes.keys()
    if (missing or any(scenes[key]!=scenes[prior] for key,prior in previous.items())
            or any(re.match(r'^(?:再|然后|随后|接着)',row[2]) and key not in previous for key,row in actions.items())):
        return gap('incomplete_action_group')

    converted = []
    for key,(_,primary,action) in actions.items():
        scene = scenes[key]
        body = '用户'+scene[2].removeprefix('我')+'，'+action.removeprefix('我')
        body += ''.join('；'+text[slice(*when)]+'，'+text[slice(*proof)].replace('我','用户')
                        for _,when,proof in bounds[key])
        if len(body)>299 or not allowed_text(body):
            return gap('unsafe_statement')
        after = actions[previous[key]][1] if key in previous else None
        converted.append(('procedure',scene[2],body+'。',primary,[scene[1]],after,tuple(bounds[key])))

    ordinary_rows = []
    expected = {key for key,(role,_,_) in role_rows.items() if role in {'ordinary','recent'}}
    for item in raw['other']:
        if not isinstance(item,dict) or set(item)!={'at','tier','kind','statement','continuation'}:
            return gap('invalid_other')
        key = item['at']
        if (not isinstance(key,str) or key not in expected or key not in units
                or not isinstance(item['kind'],str) or item['kind'] not in _ORDINARY_KINDS):
            return gap('unverified_other')
        role,_,part = role_rows[key]
        tier = 'recent' if role=='recent' else 'long_term'
        if item['tier']!=tier or _ACTION_CUE.match(part) or _TRIGGER.match(part) or effect_mode(part):
            return gap('ordinary_role_conflict')
        expected.remove(key)
        ordinary_rows.append({**item,'quote':part,'topic':part[:64],'support':[]})
    if expected or any(role=='uncertain' for role,_,_ in role_rows.values()):
        return gap('unresolved_disposition')
    plan = grounded_value({'value':{'items':ordinary_rows}},data,allowed_quote) if ordinary_rows else ()
    # Keep related groups atomic. No generic save fallback follows a rejected proposal.
    if plan is None or len(plan)!=len(ordinary_rows):
        return gap('unverified_other')
    return chosen, tuple(plan), tuple(converted), ''


SPARSE_PROMPT = """按原话给每个编号选一个允许的角色。action 仅为本人长期独立动作，effect 仅为对动作的限定，场景用 scene。
忽略转述或随口闲聊，时间明确但尚未确定用 uncertain，真正只留近期用 recent。候选不表示用户已经确认。
从 edges 选择符合原话的关系编号。持续流程要给每个 action 选择它的 scene，有顺序再选 after；例外分别选择实际约束的边。
read 只选当前有关旧事实或上下文的 m 或 h 别名。other 只填非流程长期或近期事实，无则为空。只返回 schema 要求的 JSON。"""


def sparse_input(data):
    """Enumerate literal candidates, leaving disposition and link selection to the model."""
    text = data['current']
    spans = {}
    allowed = {}
    for index,match in enumerate(re.finditer(r'[^，,。！？!?；;\n]+',text),1):
        key = f's{index}'
        if key not in data['units']:
            continue
        value = data['units'][key]
        spans[key] = (match.start(),match.end())
        choices = ['ignore','uncertain']
        if mode := effect_mode(value):
            choices.insert(0,'effect')
        elif _TRIGGER.match(value):
            choices.insert(0,'trigger')
        elif _SCOPE.search(value) and not _ACTION_CUE.match(value):
            choices.insert(0,'scene')
        elif _ACTION_CUE.match(value) and not _NEGATED_ACTION.search(value):
            choices.insert(0,'action')
        else:
            choices[:0] = ['ordinary','recent']
        choices.extend(role for role, pattern in _STOP.items() if pattern.search(value))
        allowed[key] = choices

    def adjacent(left,right):
        return (spans[left][1] <= spans[right][0]
                and not _SENTENCE.search(text[spans[left][1]:spans[right][0]]))

    edges = {}
    def offer(edge):
        edges[f'e{len(edges)+1}'] = edge

    actions = [key for key in allowed if 'action' in allowed[key]]
    for key in actions:
        for prior in allowed:
            if not adjacent(prior,key):
                continue
            if 'scene' in allowed[prior]:
                offer(f'scene {key} {prior}')
            elif prior in actions and re.match(r'^(?:再|接着|然后|随后)', data['units'][key]):
                offer(f'after {key} {prior}')
    for key,choices in allowed.items():
        if 'effect' not in choices:
            continue
        proof = data['units'][key]
        mode = effect_mode(proof)
        for trigger in allowed:
            if 'trigger' not in allowed[trigger] or not adjacent(trigger,key):
                continue
            tag = ('may_skip_only_if' if mode=='may_skip_if' and data['units'][trigger].startswith('只有')
                   and proof.startswith('才') else mode)
            for action in actions:
                if spans[action][1] <= spans[trigger][0] and _effect_action(tag,proof,data['units'][action]):
                    offer(f'{tag} {key} {trigger} {action}')
    return {**data,'edges':edges}, allowed


def sparse_schema(data, allowed, aliases):
    schema = response_schema(data['units'])
    schema['properties']['units']['properties'] = {key:{'type':'string','enum':values}
                                                   for key,values in allowed.items()}
    if data['edges']:
        schema['properties']['links'] = {'type':'array','items':{'type':'string','enum':list(data['edges'])}}
    if aliases:
        schema['properties']['read'] = {'type':'array','items':{'type':'string','enum':list(aliases)}}
    return schema


def expand_sparse(raw, data, allowed):
    if not isinstance(raw,dict) or set(raw) != {'units','links','read','other'}:
        return None
    units, links = raw['units'], raw['links']
    if (not isinstance(units,dict) or units.keys()!=allowed.keys()
            or any(not isinstance(role,str) or role not in allowed[key] for key,role in units.items())
            or not isinstance(links,list)
            or any(not isinstance(key,str) or key not in data['edges'] for key in links)
            or len(set(links))!=len(links)):
        return None
    return {**raw,'units':{key:[role] for key,role in units.items()},'links':[data['edges'][key] for key in links]}


CLOSED_PROMPT = """完成 units 的每个角色和 links 的每个判断，输出 schema 规定的 JSON。
scene 是固定流程的适用场景，action 是已确定会做的独立步骤，trigger 是条件本身，effect 是条件下的限定。
触发条件还没发生也可以是 trigger；uncertain 表示连流程或限定都还没决定。真正随口或转述才用 ignore。
edges 是候选关系，不是命令。根据原话逐个选 yes 或 no。场景和顺序边使用当前动作和前置项。
例外边连接效果、触发和目标，允许省与照常是两种不同效果。不得把一个效果推给两项。
read 可为空，只选本轮有用的 m 或 h 别名。other 只装普通长期事实或有后续的近期项。"""

_EDGE_LABELS = {'scene':'场景','after':'顺序','may_skip_if':'可以省',
                'may_skip_only_if':'只有此条件才可省','continues':'照常',
                'cannot_skip':'不得省','must_skip':'必须省'}


def describe_edges(data):
    grouped = data.get('grouped_scenes', {})
    shared = {key for scope_ids, _ in grouped.values() for key in scope_ids}
    edges = {
        key: dict(zip(('关系','动作','场景或前置动作') if len(parts)==3
                      else ('关系','效果','触发','动作'),
                      (_EDGE_LABELS[parts[0]],*parts[1:]),strict=True))
        for key,value in data['edges'].items() if key not in shared
        for parts in (value.split(),)
    }
    for key, (scope_ids, _) in grouped.items():
        members = [data['edges'][scope].split() for scope in scope_ids]
        edges[key] = {'关系':'共用一个场景','场景':members[0][2],'所有成员':[parts[1] for parts in members]}
    return {key:value for key,value in (data | {'edges':edges}).items()
            if key not in {'grouped_scenes','bind_triggers'}}


def _edge_choices(data, allowed, bind_effects):
    keys = [key for key,link in data['edges'].items() if not bind_effects or len(link.split())==3]
    if not bind_effects:
        return keys,allowed
    roles = {}
    for unit,values in allowed.items():
        effects = [f'effect@{key}' for key,link in data['edges'].items()
                   if len(parts := link.split())==4 and parts[1]==unit]
        roles[unit] = [value for value in values if value!='effect'] + effects
    return keys,roles


def _scene_edge_units(data, allowed):
    return {scene for link in data['edges'].values()
            for kind, _, scene, *remaining in (link.split(),)
            if kind == 'scene' and not remaining and set(allowed[scene]) == {'scene', 'ignore', 'uncertain'}}


def group_shared_scenes(data, allowed, *, bind_triggers=False):
    """Offer one scope decision for an explicit, unambiguous ordered action group."""
    scene_only = _scene_edge_units(data, allowed)
    scopes, order, candidates = {}, {}, {}
    for key, link in data['edges'].items():
        kind, action, target, *effect = link.split()
        if effect:
            continue
        if kind == 'scene':
            candidates.setdefault(action, []).append(key)
            if target in scene_only:
                scopes.setdefault(target, []).append((action, key))
        elif kind == 'after':
            order[action, target] = key

    groups = {}
    for members in scopes.values():
        if len(members) < 2 or any(len(candidates[action]) != 1 for action, _ in members):
            continue
        chain = [order.get((right[0], left[0])) for left, right in zip(members, members[1:])]
        if all(chain):
            groups[f'g{len(groups)+1}'] = (tuple(key for _, key in members), tuple(chain))
    return {**data, 'grouped_scenes': groups, 'bind_triggers': bind_triggers}


def _effect_trigger_units(data, allowed):
    if not data.get('bind_triggers'):
        return set()
    return {trigger for link in data['edges'].values()
            if len(parts := link.split()) == 4 for trigger in (parts[2],)
            if set(allowed[trigger]) == {'trigger', 'ignore', 'uncertain'}}


def _closed_keys(data, keys):
    groups = data.get('grouped_scenes', {})
    shared = {key for scope_ids, _ in groups.values() for key in scope_ids}
    return [key for key in keys if key not in shared] + list(groups)


def closed_schema(data, allowed, aliases, *, bind_effects=False, bind_scenes=False):
    keys,roles = _edge_choices(data,allowed,bind_effects)
    keys = _closed_keys(data,keys)
    scene_units = _scene_edge_units(data, allowed) if bind_scenes else set()
    related_units = scene_units | _effect_trigger_units(data, allowed)
    schema = sparse_schema(data,{key: role for key, role in roles.items() if key not in related_units},aliases)
    schema['properties']['units']['required'] = [key for key in roles if key not in related_units]
    schema['properties']['links'] = {
        'type':'object', 'additionalProperties':False, 'required':keys,
        'properties':{key:{'type':'string','enum':['yes','no']} for key in keys},
    }
    ordinary = [key for key,values in allowed.items() if {'ordinary','recent'}.intersection(values)]
    if not ordinary:
        # This request has no admissible ordinary slot; omit the section instead
        # of asking the model to emit facts or an empty container speculatively.
        del schema['properties']['other']
        schema['required'].remove('other')
    else:
        fields = schema['properties']['other']['items']['properties']
        fields['at'] = {'type':'string','enum':ordinary}
        fields['tier'] = {'type':'string','enum':['long_term','recent']}
        fields['kind'] = {'type':'string','enum':sorted(_ORDINARY_KINDS)}
    return schema


def expand_closed(raw, data, allowed, *, bind_effects=False, bind_scenes=False):
    if not isinstance(raw,dict) or not isinstance(raw.get('links'),dict) or not isinstance(raw.get('units'),dict):
        return None
    links = raw['links']
    keys,roles = _edge_choices(data,allowed,bind_effects)
    keys = _closed_keys(data,keys)
    scene_units = _scene_edge_units(data, allowed) if bind_scenes else set()
    trigger_units = _effect_trigger_units(data, allowed)
    roles = {key: role for key, role in roles.items() if key not in (scene_units | trigger_units)}
    if (set(links)!=set(keys) or any(value not in ('yes','no') for value in links.values())
            or raw['units'].keys()!=roles.keys()
            or any(not isinstance(role,str) or role not in roles[unit] for unit,role in raw['units'].items())):
        return None
    ordinary = any({'ordinary','recent'}.intersection(values) for values in allowed.values())
    if not ordinary and set(raw)=={'units','links','read'}:
        raw = {**raw,'other':[]}
    elif not ordinary:
        return None
    grouped = data.get('grouped_scenes', {})
    selected = [key for key,value in links.items() if value=='yes' and key not in grouped]
    units = dict(raw['units'])
    for key, (scope_ids, sequence_ids) in grouped.items():
        if links[key] != 'yes':
            continue
        members = [data['edges'][scope].split()[1] for scope in scope_ids]
        if any(units.get(member) != 'action' for member in members) or not set(sequence_ids).issubset(selected):
            return None
        # A group selection explicitly covers these exact members. Each expanded
        # edge must still pass the ordinary evidence and scope validation.
        selected.extend(scope_ids)
    if scene_units:
        accepted_scenes = {parts[2] for key in selected
                           if (parts := data['edges'][key].split())[0] == 'scene'}
        # Every omitted unit was explicitly covered by a yes/no scene edge.
        # A declined scene cannot satisfy an action's required scope.
        units.update({key: 'scene' if key in accepted_scenes else 'ignore' for key in scene_units})
    # These positions are only trigger candidates. The compiler still requires
    # each one to be traced to a selected, source-checked effect or rejects the group.
    units.update(dict.fromkeys(trigger_units, 'trigger'))
    if bind_effects:
        for unit,role in units.items():
            if role.startswith('effect@'):
                selected.append(role.split('@',1)[1])
                units[unit] = 'effect'
    return expand_sparse({**raw,'units':units,'links':selected},data,allowed)


def _group_plans(data):
    plans = {}
    for name, (scopes, sequence) in data.get('grouped_scenes', {}).items():
        written = tuple(data['edges'][key].split() for key in scopes)
        members = [parts[1] for parts in written]
        internal = {key for key,link in data['edges'].items()
                    if len(parts := link.split()) == 3 and parts[0] == 'after'
                    and parts[1] in members and parts[2] in members}
        plans[name] = (members, written[0][2], sequence, internal)
    return plans


def describe_plans(data):
    presented = describe_edges(data)
    plans = _group_plans(data)
    for name, (_, _, _, internal) in plans.items():
        for edge in {name} | internal:
            presented['edges'].pop(edge,None)
    offsets = {}
    for index, part in enumerate(re.finditer(r'[^，,。！？!?；;\n]+', data['current']),1):
        offsets[f's{index}'] = [part.start()+len(part[0])-len(part[0].lstrip()),
                                part.start()+len(part[0].rstrip())]
    presented['groups'] = {
        name:{'plan1':{'场景':scene,'成员顺序':members,'原话位置':{key:offsets[key] for key in [scene,*members]}}}
        for name,(members,scene,_,_) in plans.items()}
    presented.pop('plan_mode',None)
    return presented


def plan_schema(data, allowed, aliases):
    result = closed_schema(data, allowed, aliases, bind_effects=True, bind_scenes=True)
    plans = _group_plans(data)
    units, links = (result['properties'][key] for key in ('units','links'))
    for name, (members, _, _, internal) in plans.items():
        for member in members:
            units['properties'].pop(member)
            units['required'].remove(member)
        for edge in {name} | internal:
            links['properties'].pop(edge)
            links['required'].remove(edge)
    if plans:
        result['properties']['groups'] = {
            'type':'object','additionalProperties':False,'required':list(plans),
            'properties':{key:{'type':'string','enum':['plan1','reject','uncertain']} for key in plans}}
        result['required'].append('groups')
    return result



def _ignored_selected_effect_options(raw, data, schema):
    """Only a complete non-abstaining decision can reconsider one explicit omission."""
    if not isinstance(raw,dict) or not isinstance(raw.get('groups'),dict) or not isinstance(raw.get('units'),dict):
        return {}
    plans=_group_plans(data)
    if raw['groups'].keys()!=plans.keys() or any(choice!='plan1' for choice in raw['groups'].values()):
        return {}
    if any(not isinstance(role,str) or role=='uncertain' for role in raw['units'].values()):
        return {}
    members={member for plan in plans.values() for member in plan[0]}
    if not members:return {}
    options=schema.get('properties',{}).get('units',{}).get('properties',{})
    missing={}
    for key,role in raw['units'].items():
        if role!='ignore' or not effect_mode(data.get('units',{}).get(key,'')):continue
        edges=[]
        for option in options.get(key,{}).get('enum',()):
            if not isinstance(option,str) or not option.startswith('effect@'):continue
            link=data.get('edges',{}).get(option[7:],'').split()
            if len(link)==4 and link[1]==key and link[3] in members:edges.append(option)
        if len(edges)==1:missing[key]=edges[0]
    return missing


def ignored_selected_effects(raw, data, schema):
    """A model review request, never a new decision or automatic role fill."""
    return tuple(_ignored_selected_effect_options(raw,data,schema))


def preserves_coverage_retry(first, second, data, schema):
    """Reject any second proposal changing a non-omitted decision or reference.

    The model must select the exact supported effect. This validator is a
    comparison only: we never mutate the proposal or invent a selection.
    """
    missing=_ignored_selected_effect_options(first,data,schema)
    if not missing or not isinstance(second,dict) or second.keys()!=first.keys():
        return False
    if not isinstance(second.get('units'),dict) or second['units'].keys()!=first['units'].keys():
        return False
    if any(second[key]!=value for key,value in first.items() if key!='units'):
        return False
    return all(second['units'][key]==missing.get(key,value) for key,value in first['units'].items())


def expand_plans(raw, data, allowed):
    plans = _group_plans(data)
    if not plans:
        return expand_closed(raw, data, allowed, bind_effects=True, bind_scenes=True)
    if not isinstance(raw,dict):
        return None
    groups, units, links = (raw.get(key) for key in ('groups','units','links'))
    if not all(isinstance(group,dict) for group in (groups,units,links)) or groups.keys()!=plans.keys():
        return None
    units, links = units.copy(),links.copy()
    for name,(members,_,sequence,internal) in plans.items():
        choice=groups[name]
        if (choice not in ('plan1','reject','uncertain') or set(members).intersection(units)
                or ({name} | internal).intersection(links)):
            return None
        selected=choice=='plan1'
        units.update(dict.fromkeys(members, 'action' if selected else 'uncertain' if choice=='uncertain' else 'ignore'))
        links[name]='yes' if selected else 'no'
        links.update({edge:'yes' if selected and edge in sequence else 'no' for edge in internal})
    expanded = {key: value for key,value in raw.items() if key!='groups'}
    return expand_closed({**expanded,'units':units,'links':links},data,allowed,bind_effects=True,bind_scenes=True)
