"""Prospective separate recent branch using existing nine actual stage labels.
No network, model, runtime, authority or mutation. Host/guard adapter still required.
"""
import json,hashlib,re,datetime,zoneinfo
RUNTIME_ENABLED=False
STAGES=('I','S0','ACTOR','ACTUALITY','RELATION','SUPPORT','L','QUALIFY','QUALIFY_SUPPORT')
RECENT_STAGES=STAGES[4:]
TRACE='native-source-scope-recent-event-v2'
def need(x,m):
 if x is not True:raise ValueError(m)
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def dig(x):return hashlib.sha256(canon(x).encode()).hexdigest()
def parse(raw):
 def uniq(items):
  d={}
  for k,v in items:need(k not in d,'duplicate_key');d[k]=v
  return d
 need(type(raw) is str and raw.startswith('{') and raw.endswith('}'),'strict JSON only')
 return json.loads(raw,object_pairs_hook=uniq,parse_constant=lambda x: (_ for _ in ()).throw(ValueError('nonfinite')))
def enum(*xs):return {'type':'string','enum':list(xs)}
def refs():return {'type':'array','items':enum('c1','c2'),'minItems':0,'maxItems':2}
def text(n):return {'type':'string','minLength':0,'maxLength':n}
def schema(stage,cid):
 q={'id':enum(cid)}
 if stage=='RELATION':q.update(relation=enum('event_time_context','same_span_time_context','no_relation','UNKNOWN'),event_ref=enum('c1','c2',''),time_ref=enum('c1','c2',''),conditions=enum('preserved','not_applicable','missing','unclear'),reason=text(120))
 elif stage=='SUPPORT':q.update(verdict=enum('SUPPORTED','REJECTED','PENDING'),actor=enum('owner','third_party','unknown'),actuality=enum('completed_event','plan','hypothetical','reported','unknown'),polarity=enum('affirmed','negated','mixed','unknown'),event_ref=enum('c1','c2',''),time_ref=enum('c1','c2',''),time_quote=text(28),relation=enum('event_time_context','same_span_time_context','no_relation','UNKNOWN'),conditions=enum('preserved','not_applicable','missing','unclear'),reason=text(120))
 elif stage=='L':q.update(lane=enum('RECENT','DROP','UNKNOWN','KEEP_DURABLE'),evidence=refs(),why=text(160))
 elif stage=='QUALIFY':q.update(kind=enum('completed_owner_event','unknown'),time_quote=text(28),event_ref=enum('c1','c2',''),time_ref=enum('c1','c2',''),excerpt_refs=refs(),expiry_restriction=enum('none_explicit','earlier_than_native_ttl','unknown'))
 elif stage=='QUALIFY_SUPPORT':q.update(verdict=enum('SUPPORTED','REJECTED','PENDING'),actor=enum('owner','third_party','unknown'),actuality=enum('completed_event','plan','reported','unknown'),polarity=enum('affirmed','negated','mixed','unknown'),utility=enum('recent_supported','durable_only','not_supported','unknown'),time_support=enum('exact','missing','unknown'),time_quote=text(28),event_ref=enum('c1','c2',''),time_ref=enum('c1','c2',''),excerpt_refs=refs(),expiry_restriction=enum('none_explicit','earlier_than_native_ttl','unknown'),reason=text(120))
 else:raise ValueError('recent_stage')
 return {'type':'object','properties':q,'required':list(q),'additionalProperties':False}
def shape(v,rule):
 need(type(v) is dict and set(v)==set(rule['required']),'exact schema fields')
 for k,r in rule['properties'].items():
  x=v[k];need((type(x) is str and ('enum' not in r or x in r['enum']) and len(x)<=r.get('maxLength',2400)) if r['type']=='string' else (type(x) is list and len(x)<=2 and all(type(y) is str and y in ('c1','c2') for y in x) and len(set(x))==len(x) and x==sorted(x)),'schema value')
 return v
def branch(prior,cid):
 # Distinct positive ACTUALITY actual anchor, not a failed durable classification.
 return prior.get('ACTOR')=={'id':cid,'actor':'owner','evidence':['c1']} and (prior.get('ACTUALITY') in ({'id':cid,'actuality':'actual','actuality_anchor':'c1','context_refs':['c2']},{'id':cid,'actuality':'actual','actuality_anchor':'c1','context_refs':[]}))
def context(stage,source,rows,candidate,prior,source_at):
 cid=candidate['id'];need(stage in RECENT_STAGES and set(prior)==set(STAGES[:STAGES.index(stage)]) and branch(prior,cid),'actual owner event branch only')
 need(type(source) is str and type(rows) is list and len(rows)==2 and [r['id'] for r in rows]==['c1','c2'] and all(type(r['start']) is int and type(r['end']) is int and 0<=r['start']<r['end']<=len(source) and source[r['start']:r['end']]==r['text'] for r in rows),'exact source addresses')
 need(rows[0]['end']<=rows[1]['start'] and type(source_at) in (int,float) and all(r.get('role')=='user' for r in rows),'source chronology/role')
 gaps=source[:rows[0]['start']]+source[rows[0]['end']:rows[1]['start']]+source[rows[1]['end']:]
 need(not re.search(r'[^，,。！？!?；;、\s]',gaps),'full substantive source coverage')
 return cid
PROMPTS={
 'RELATION':'只审核真实完成事件与同轮时间文字关系。不是standing惯例；若无明确时间关联或存在其他动作、条件歧义则UNKNOWN或no_relation。若明确时间在事件c1中且c2为同一事件相关背景，选same_span_time_context并time_ref=c1；否则仅明确跨句事件时间关联选event_time_context且time_ref=c2。c2无关或不清均拒绝，不合并独立事件。明确列事件地址和时间地址；不得凭邻接猜关联。',
 'SUPPORT':'独立审核原文是否证明主人自己的、肯定且已完成的事件及同轮时间关联。转述、计划、条件、否定或身份歧义均不能SUPPORTED。明确列事件和时间地址，time_quote仅原文明确日期文字，可在c1或c2，独立检查c2确实为该事件时间或背景，不能把背景误作实际性锚。不要复制前序判断来使之通过。',
 'L':'根据原文与已审真实完成事件，判断近期回顾是否具有明确用途。RECENT仅有近期价值，有准确双地址，用简短why。无依据DROP或UNKNOWN；不得把长期拒绝解释为近期。',
 'QUALIFY':'只整理这项已完成本人事件的原文证据、明确时间原文和相关地址。若明确限制更早清除，则earlier_than_native_ttl，不明则unknown；禁止猜测日期、补写事件。',
 'QUALIFY_SUPPORT':'独立从原文检查主人肯定完成事件、短期回顾用途、准确时间原文和事件地址，以及是否有更早的明确删除要求。与实际L和QUALIFY任何矛盾都拒绝或PENDING。不能授权保存。'}
def build(stage,source,rows,candidate,prior,source_at):
 cid=context(stage,source,rows,candidate,prior,source_at);rule=schema(stage,cid)
 visible={'source_text':source,'source_evidence':rows,'candidate_id':cid,'source_local_date':datetime.datetime.fromtimestamp(source_at,zoneinfo.ZoneInfo('Asia/Shanghai')).date().isoformat(),'prior_proposals':{k:prior[k] for k in STAGES[1:STAGES.index(stage)]}}
 return {'messages':[{'role':'system','content':PROMPTS[stage]+' 最终只输出严格JSON对象，无Markdown、无额外字符。无法确认必须拒绝或不确定。'},{'role':'user','content':canon(visible)}],'response_format':{'type':'json_schema','json_schema':{'name':'recent_event_'+stage.lower(),'strict':True,'schema':rule}}}
def resolve_day(quote,source_at):
 # Host derives only whitelisted literal day anchors, never a generated timestamp.
 day=datetime.datetime.fromtimestamp(source_at,zoneinfo.ZoneInfo('Asia/Shanghai')).date()
 if quote in ('今天','今日'):return day
 if quote in ('昨天','昨日'):return day-datetime.timedelta(days=1)
 m=re.fullmatch(r'(\d{4})年(\d{1,2})月(\d{1,2})日',quote)
 if not m:raise ValueError('time_anchor_unresolved')
 d=datetime.date(*map(int,m.groups()));need(0<=(day-d).days<=7,'event_day_outside_recent');return d
def validate(stage,raw,source,rows,candidate,prior,source_at):
 cid=context(stage,source,rows,candidate,prior,source_at);v=shape(parse(raw),schema(stage,cid));need(v['id']==cid,'exact id')
 reason=v.get('reason',v.get('why',''));ok=False
 if stage=='RELATION':ok=(v['relation'],v['time_ref']) in (('event_time_context','c2'),('same_span_time_context','c1')) and v['event_ref']=='c1' and v['conditions']=='not_applicable' and 8<=len(reason.strip())<=120
 elif stage=='SUPPORT':
  r=prior['RELATION'];ok=v['verdict']=='SUPPORTED' and v['actor']=='owner' and v['actuality']=='completed_event' and v['polarity']=='affirmed' and v['event_ref']==r['event_ref']=='c1' and v['time_ref']==r['time_ref'] and v['relation']==r['relation'] and (v['relation'],v['time_ref']) in (('event_time_context','c2'),('same_span_time_context','c1')) and v['conditions']==r['conditions']=='not_applicable' and 8<=len(reason.strip())<=120
  if ok:
   quote=v['time_quote'];need(bool(quote) and source.count(quote)==1 and rows[int(v['time_ref'][1:])-1]['text'].count(quote)==1,'exact unique time quote')
   resolve_day(quote,source_at)
 elif stage=='L':ok=v['lane']=='RECENT' and v['evidence']==['c1','c2'] and 8<=len(reason.strip())<=160
 elif stage=='QUALIFY':
  s=prior['SUPPORT'];ok=v['kind']=='completed_owner_event' and v['time_quote']==s['time_quote'] and v['event_ref']==s['event_ref']=='c1' and v['time_ref']==s['time_ref'] in ('c1','c2') and v['excerpt_refs']==['c1','c2'] and v['expiry_restriction']=='none_explicit'
 elif stage=='QUALIFY_SUPPORT':
  q=prior['QUALIFY'];ok=v['verdict']=='SUPPORTED' and v['actor']=='owner' and v['actuality']=='completed_event' and v['polarity']=='affirmed' and v['utility']=='recent_supported' and prior['L']['lane']=='RECENT' and v['time_support']=='exact' and v['time_quote']==q['time_quote'] and v['event_ref']==q['event_ref']=='c1' and v['time_ref']==q['time_ref'] in ('c1','c2') and v['excerpt_refs']==q['excerpt_refs']==['c1','c2'] and v['expiry_restriction']==q['expiry_restriction']=='none_explicit' and 8<=len(reason.strip())<=120
 return {'parsed':v,'positive_for_next_recent_stage':bool(ok),'write_authorized':False,'semantic_truth_proven':False,'raw_sha256':hashlib.sha256(raw.encode()).hexdigest()}
