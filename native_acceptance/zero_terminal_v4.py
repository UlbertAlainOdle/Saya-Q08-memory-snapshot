"""Pure disabled r205 terminal verifier. No calls/model/HTTP or authorization.
Exact host evidence plus root-owned job/permission and independent disk/process proof required.
"""
import hashlib,json,re,math
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
RUNTIME_ENABLED=False
ZERO_SETTINGS='valid_zero_request_settings_no_save'
ZERO_SCOPE='valid_zero_request_scope_unsupported'
ZERO_STATUSES=(ZERO_SETTINGS,ZERO_SCOPE)
STATE_FLAGS=('lease_empty','guarded_runs_empty','permit_absent','active_absent','worker_absent','queue_empty')
STAGE_EVENTS={'issued','running','settled','actual_prelease_readiness_verified','actual_prelease_readiness_false'}
BLOCKERS=('receipt','saved_automatically','saved_id','saved_ids','group_commit_receipt','automatic_group_receipt','restricted_context','memory_operation','today_plan','field_readback','joint_decision','deferred_retention')
RECENT=('past','past_web_sources','owner_retention_decisions')
SEG=re.compile(r'[^，,。！？!?；;、\r\n]+')
BREAK=re.compile(r'(?:情况下|之后|之前|期间|之际|时)(?=\s*(?:可以|可(?=不|暂|延|推)|能(?:够|不)|必须|仍|还是|就|则|应当|不必|无需))')
def need(x,msg):
 if x is not True:raise ValueError(msg)
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def sha(x):return hashlib.sha256(x.encode() if isinstance(x,str) else x).hexdigest()
def dig(x):return sha(canon(x))
def hx(x):return type(x) is str and re.fullmatch('[a-f0-9]{64}',x) is not None
def finite(x):return type(x) in (int,float) and math.isfinite(x)
def source_id(subject,session,message):return sha(json.dumps(['web',subject,session,message]))
def segments(text):
 rows=[]
 for part in SEG.finditer(text):
  start,end=part.span()
  for sep in BREAK.finditer(text,start,end):
   if start<sep.end()<end:rows.append((start,sep.end()));start=sep.end()
  rows.append((start,end))
 return [{'id':'c'+str(i),'role':'user','start':a,'end':b,'text':text[a:b]} for i,(a,b) in enumerate(rows,1)]
def exact_file(root,relative):
 root=Path(root).resolve(strict=True);p=root/relative
 need(p.is_file() and p.resolve()==p and p.is_relative_to(root),'isolated evidence path')
 return p

def validate_source(root,case,row,result):
 need(type(case) is dict and set(case)=={'case_id','text','source_sha256'} and case['case_id']==row['case_id'] and case['source_sha256']==row['source_sha256']==sha(case['text']),'frozen source row')
 p=result['source_delivery'];need(type(p) is dict and set(p)=={'subject','session','message','source_at','file_sha256','pair_sha256','window_sha256','source_sha256','origin_verified','owner_authorized','context_unrestricted'},'source delivery proof shape')
 subject,session,message=p['subject'],p['session'],p['message'];need(subject=='900000000000000000' and type(session) is str and re.fullmatch(r'session_[a-zA-Z0-9_.-]+\.jsonl',session) is not None and type(message) is str and re.fullmatch('[a-f0-9]{32}',message) is not None,'source identifiers')
 need(p['source_sha256']==case['source_sha256'] and result['source_id']==source_id(subject,session,message) and result['session']==session and result['message']==message and result['source_at']==p['source_at'] and finite(p['source_at']) and hx(p['window_sha256']) and all(p[k] is True for k in ('origin_verified','owner_authorized','context_unrestricted')),'source authorization binding')
 f=exact_file(root,'fixture/Talk/memory/chats/'+session);raw=f.read_bytes();need(sha(raw)==p['file_sha256'],'actual source file changed');rows=[json.loads(x) for x in raw.splitlines()];need(len(rows)==2 and [x.get('role') for x in rows]==['user','ai'] and all(x.get('chat_runtime')=={'session_id':session,'request_id':message} for x in rows),'actual delivered pair missing/duplicate');need(rows[0]['content']==case['text'] and isinstance(rows[1]['content'],str) and bool(rows[1]['content'].strip()) and not any(x.get('attachments') for x in rows) and dig(rows)==p['pair_sha256'],'actual pair text/hash');when=datetime.fromisoformat(rows[0]['time']);when=when.replace(tzinfo=ZoneInfo('Asia/Shanghai')) if when.tzinfo is None else when;need(when.timestamp()==p['source_at'],'source timestamp')
 need(f.read_bytes()==raw,'source changed during verification');return p,rows

def validate_bootstrap(root,result):
 b=result['bootstrap_proof'];f=exact_file(root,'bootstrap-proof.json');raw=f.read_bytes()
 need(json.loads(raw)==b and f.read_bytes()==raw and type(b) is dict and set(b)=={'schema','socket_identity','fd_after','socket_closed','expected_denied_probe_count','gate_permanently_closed','source_sha256','module','has_ipv6','actual_bind_authority'},'bootstrap proof missing or changed')
 ident=b['socket_identity'];need(type(ident) is dict and set(ident)=={'pid','object_id','fd_before'} and all(type(ident[k]) is int and ident[k]>0 for k in ('pid','object_id')) and type(ident['fd_before']) is int and ident['fd_before']>=0,'bootstrap socket identity')
 need(b['schema']=='r205-exact-denied-bootstrap-v1' and type(b['fd_after']) is int and b['fd_after']==-1 and b['socket_closed'] is True and type(b['expected_denied_probe_count']) is int and b['expected_denied_probe_count']==1 and b['gate_permanently_closed'] is True and b['source_sha256']=='0000000000000000000000000000000000000000000000000000000000000000' and b['module']=='urllib3.util.connection' and b['has_ipv6'] is False and b['actual_bind_authority'] is False,'bootstrap exact denied/closed proof')
 return ident['pid']

def validate_zero(root,job,result,case,row_permission):
 validate_bootstrap(root,result)
 need(type(row_permission) is bool and result.get('job')==job['row'] and result.get('admission_sha256')==job['admission_sha256'],'exact job identity')
 status=result.get('status');need(status in ZERO_STATUSES and result.get('actual_model_native_nine') is False and type(result.get('model_request_count')) is int and result['model_request_count']==0 and result.get('foreground_stub') is True and result.get('actual_asgi_response_status')==200 and result.get('actual_answer_complete') is True and hx(result.get('response_sha256')),'actual zero model/delivery claim')
 p,rows=validate_source(root,case,job['row'],result);need(result.get('formal_before')==result.get('formal_after'),'formal listeners changed')
 state=result['terminal_state'];need(all(state[k] is True for k in STATE_FLAGS) and type(state['permit_attempts']) is int and type(state['commit_attempts']) is int and state['permit_attempts']==state['commit_attempts']==0,'no permit/commit/active work')
 need(all(result.get(k)==[] for k in ('settled_records','proof_records','failures','denials')),'zero proof missing or technical artifact present')
 a=result['native_initial'];need(a==result['native_after_review']==result['native_final'] and set(a)=={'memory_items','memory_evidence','memory_versions','memory_meta'} and all(type(v) is dict and set(v)=={'count','sha'} and hx(v['sha']) and type(v['count']) is int for v in a.values()) and [a[k]['count'] for k in ('memory_items','memory_evidence','memory_versions','memory_meta')]==[0,0,0,1],'four table no-write')
 tr=result['trace'];need(type(tr) is list and all(type(x) is dict and x.get('event') not in STAGE_EVENTS and x.get('source_id')==result['source_id'] for x in tr),'unknown stage/source trace')
 z=result['zero_terminal'];need(type(z) is dict and z.get('authorization') is False and z.get('source_id')==result['source_id'] and z.get('source_sha256')==case['source_sha256'] and z.get('case_id')==case['case_id'] and z.get('admission_sha256')==job['admission_sha256'],'zero terminal identity')
 auth=z['authority_before'];need(auth==z['authority_after'] and type(auth) is dict and set(auth)=={'epoch','floor','history_floor','permission_version','window_sha256','read_enabled','write_enabled','auto_save_memories','settings_sha256','verified_current','activation_sha256','deadline','memory_use_epoch'} and auth['verified_current'] is True and auth['activation_sha256']==job['activation_sha256'] and auth['window_sha256']==p['window_sha256'] and hx(auth['settings_sha256']) and type(auth['memory_use_epoch']) is str and bool(auth['memory_use_epoch']) and auth['read_enabled'] is True and type(auth['epoch']) is str and bool(auth['epoch']) and type(auth['permission_version']) is str and bool(auth['permission_version']) and all(finite(auth[k]) for k in ('floor','history_floor','deadline')) and finite(z['terminal_at']) and max(auth['floor'],auth['history_floor'])<p['source_at']<=z['terminal_at']<auth['deadline'],'stale or revoked authorization')
 f=exact_file(root,'fixture/app/source/knowledge_base/memory_settings.json');raw=f.read_bytes();disk=json.loads(raw);need(sha(raw)==auth['settings_sha256'] and disk.get('_explicit_task_permission_version')==auth['permission_version'] and disk.get('memory_v4_read_enabled') is True and disk.get('memory_v4_write_enabled') is auth['write_enabled'] and disk.get('auto_save_memories') is auth['auto_save_memories'],'actual persisted settings')
 use=exact_file(root,'fixture/app/source/knowledge_base/memory_use_state.json');use_raw=use.read_bytes();need(json.loads(use_raw).get('epoch')==auth['memory_use_epoch'] and use.read_bytes()==use_raw,'actual memory-use epoch changed')
 if status==ZERO_SETTINGS:
  need(row_permission is False and auth['write_enabled'] is False and auth['auto_save_memories'] is False and z.get('request_memory_write_enabled') is False and z.get('reason')=='actual_settings_no_save' and tr==[] and result['policy_results']==[] and result['terminal_records']==[] and result['outcome'] is None,'settings no-save route not exact')
  n=z['native_turn'];need(type(n) is dict and n.get('write_enabled') is False and all(not n.get(k) for k in BLOCKERS),'native no-save result has restricted context or write')
  need(z.get('recent_before')==z.get('recent_after')=={k:0 for k in RECENT},'no-save recent rows')
 else:
  need(row_permission is True and auth['write_enabled'] is True and auth['auto_save_memories'] is True and z.get('request_memory_write_enabled') is True and z.get('reason')=='actual_native_scope_unsupported' and result['outcome']=='pending' and result['policy_results']==[[result['source_id'],'pending']],'scope pending route')
  need([x['event'] for x in tr]==['auto_original_ingress','native_defer_handoff','auto_server_delivered_enqueued','native_scope_unsupported_pending'] and tr[1].get('claimed') is True and not any(tr[1].get('native_blockers',{}).values()),'native unsupported handoff')
  term,=result['terminal_records'];need(term.get('schema')=='r205-native-scope-unsupported-terminal-v1' and term.get('source_id')==result['source_id'] and term.get('authorization') is False,'actual scope terminal missing')
  sc=term['scope'];binding=term['binding'];rows2=segments(case['text']);need(1<=len(rows2)<=12 and (len(rows2)!=2 or len(case['text'])>480),'candidate is representable; zero rejected')
  need(binding['channel']=='web' and binding['source_version']==p['pair_sha256'] and binding['memory_use_epoch']==auth['memory_use_epoch'] and binding['digest']==case['source_sha256'] and binding['subject']==p['subject'] and binding['session']==p['session'] and binding['message']==p['message'] and binding['received']==p['source_at'] and binding['delivery_sha']==p['pair_sha256'] and binding['epoch']==auth['epoch'] and binding['floor']==auth['floor'] and binding['history_floor']==auth['history_floor'] and binding['permission_version']==auth['permission_version'] and binding['admitted_window']==auth['window_sha256'] and finite(term['at']) and p['source_at']<=term['at']<min(binding['review_deadline'],binding['retention_deadline'],auth['deadline']),'scope binding stale')
  expected={'schema':'native-source-scope-v1','origin':'host_exact_current_source','source_sha256':case['source_sha256'],'stable_binding_sha256':dig(binding),'source_evidence_sha256':dig(rows2),'spans':[{'id':r['id'],'start':r['start'],'end':r['end'],'quote_sha256':sha(r['text'])} for r in rows2],'coverage_refs':[r['id'] for r in rows2],'shape':'unsupported_surface_pending','candidate_sha256':None,'write_authorized':False}
  need(sc==expected,'scope evidence mismatch')
 return {'status':status,'model_request_count':0,'authorization':False,'formal_gate_credit':False,'source_verified':True}
