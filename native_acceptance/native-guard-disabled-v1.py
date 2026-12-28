#!/usr/bin/env python3
"""New isolated Qwen4 request runner. No service mutation; --execute separately authorized."""
import argparse,ctypes,dataclasses,fcntl,hashlib,importlib.util,json,math,os,pathlib,re,signal,subprocess,sys,time
from urllib.request import Request,ProxyHandler,build_opener
from urllib.error import HTTPError
P=pathlib.Path(__file__).resolve().parent;LEGACY=pathlib.Path('/nonexistent/local-user/Dear/.saya-tools/q08-owner-review-2026-12-22/independent-96/new-model-comparison-round1/screening');OLD=LEGACY/'screen-runner-thinking-v1.py';OSHA='0000000000000000000000000000000000000000000000000000000000000000';BC=LEGACY/'offline-request-boundary-v1/boundary-contract-v3-mode.py';BSHA='0000000000000000000000000000000000000000000000000000000000000000';BASE='qwen4-35b-a3b-spark-uc-nvfp4';PROFILES={'0000000000000000000000000000000000000000000000000000000000000000':'budget','0000000000000000000000000000000000000000000000000000000000000000':'off'}
def digest(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def require(ok,msg):
 if not ok:raise RuntimeError(msg)
def imp(p,h,name):
 require(digest(p)==h,'frozen dependency changed');s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);sys.modules[name]=m;s.loader.exec_module(m);return m
old=imp(OLD,OSHA,'strict_prior');bc=imp(BC,BSHA,'boundary_v2')
TRIAD=LEGACY/'offline-request-boundary-v1/boundary-contract-v4-triad-provisional.py';TRIAD_SHA='0000000000000000000000000000000000000000000000000000000000000000';triad=imp(TRIAD,TRIAD_SHA,'boundary_triad_v4')
strict_json=old.strict_json
SSE=LEGACY/'offline-request-boundary-v1/strict-sse-frames-v1.py';SSE_SHA='0000000000000000000000000000000000000000000000000000000000000000';sse=imp(SSE,SSE_SHA,'strict_sse_frames_v1')
REAP=LEGACY/'offline-request-boundary-v1/owned-worker-reap-r176-v1.py';REAP_SHA='0000000000000000000000000000000000000000000000000000000000000000';reap=imp(REAP,REAP_SHA,'r176_owned_reap')
CONTENT=LEGACY/'offline-request-boundary-v1/importance-content-bounds-r176-v1.py';CONTENT_SHA='0000000000000000000000000000000000000000000000000000000000000000';content_bounds=imp(CONTENT,CONTENT_SHA,'r176_content_bounds')

DRAIN=LEGACY/'offline-request-boundary-v1/closure-drain-r188-tts-off-v1.py';DRAIN_SHA='0000000000000000000000000000000000000000000000000000000000000000';drain=imp(DRAIN,DRAIN_SHA,'r189_native_post_drain')
HALF=LEGACY/'offline-request-boundary-v1/terminal-halfclose-contract-r188-tts-off-v1.py';HALF_SHA='0000000000000000000000000000000000000000000000000000000000000000';half=imp(HALF,HALF_SHA,'r189_native_exact_counter_labels')
TOPOLOGY=LEGACY/'tts-off-topology-r188-v1.py';TOPOLOGY_SHA='0000000000000000000000000000000000000000000000000000000000000000';topology=imp(TOPOLOGY,TOPOLOGY_SHA,'r189_native_topology');half.topology=topology;drain.topology=topology
# Guard-only draft. No marker/host readiness/admission wiring exists. No runtime release.
NATIVE_R189_RUNTIME_ENABLED=False
JOB_GATE=P/'native-job-gate-disabled-v1.py';JOB_GATE_SHA='0000000000000000000000000000000000000000000000000000000000000000';JG=imp(JOB_GATE,JOB_GATE_SHA,'r189_detached_native_guard_gate')


# Pin full isolated Python sources prior to import. Runtime remains hard disabled.
SRC=P/'source';SM=P/'guard-source-manifest.json'
require(digest(SM)=='0000000000000000000000000000000000000000000000000000000000000000','guard source manifest pin')
manifest=strict_json(SM.read_text());actual={str(x.relative_to(SRC)) for x in SRC.rglob('*.py')};require(actual==set(manifest),'guard source exact membership')
for rel,sha in manifest.items():
 q=SRC/rel;require(q.resolve()==q and q.is_relative_to(SRC) and q.is_file() and digest(q)==sha,'guard source dependency changed')
sys.path.insert(0,str(SRC))
from saya_app.services import owner_memory_native_host_strict_guard_v1 as GC,owner_memory_native_host_strict_v1 as NS,owner_memory_native_settled_prefix_v1 as NP
PRE=imp(P/'prepost-prefix-fence-v1.py','0000000000000000000000000000000000000000000000000000000000000000','r198_prepost_fence')
PF=imp(P/'native-prefix-physical-v1.py','0000000000000000000000000000000000000000000000000000000000000000','r197_physical')
INPUT=P/'native-writer-inputs.json'
INPUT_SHA='0000000000000000000000000000000000000000000000000000000000000000'

PC=imp(pathlib.Path('/nonexistent/local-user/Dear/.saya-tools/q08-owner-review-2026-12-22/independent-96/r194-native-host-strict-contract-v1/prepost_bridge_contract_v1.py'),'0000000000000000000000000000000000000000000000000000000000000000','r194_PC')

PT=imp(pathlib.Path('/nonexistent/local-user/Dear/.saya-tools/q08-owner-review-2026-12-22/independent-96/r194-native-host-strict-contract-v1/prepost_worker_transport_v2.py'),'0000000000000000000000000000000000000000000000000000000000000000','r194_PT')

PH=imp(pathlib.Path('/nonexistent/local-user/Dear/.saya-tools/q08-owner-review-2026-12-22/independent-96/r194-native-host-strict-contract-v1/prepost_host_controller_v3.py'),'0000000000000000000000000000000000000000000000000000000000000000','r194_PH')

def profile(path,sha):
 require(sha in PROFILES and digest(path)==sha,'known formal profile required');x=strict_json(pathlib.Path(path).read_text());require(x['port']==18082 and x['model']==BASE and x['root_sha256']==old.BASE_ROOT,'existing main only');return x,PROFILES[sha]
def inside(p):
 q=pathlib.Path(p);require(not q.is_symlink() and q.resolve().is_relative_to(P.resolve()),'wire plan path outside isolated screening');return q.resolve()
DYN=P/'dynamic'
def dynamic_path(path):
 q=inside(path);require(q.is_relative_to(DYN.resolve()),'dynamic artifact outside isolated adapter');return q
def digest_obj(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def dynamic_schema(value,rule,depth=0):
 require(depth<=6 and type(rule) is dict,'dynamic schema depth')
 t=rule.get('type');require(t in ('object','array','string','integer','boolean'),'unsupported dynamic schema type')
 if 'enum' in rule:require(value in rule['enum'] and any(type(value) is type(v) and value==v for v in rule['enum']),'dynamic enum')
 if t=='object':
  fields=rule.get('properties');required=rule.get('required');require(type(fields) is dict and type(required) is list and set(required)==set(fields) and rule.get('additionalProperties') is False and type(value) is dict and set(value)==set(fields),'dynamic exact object fields')
  for k,v in value.items():dynamic_schema(v,fields[k],depth+1)
 elif t=='array':
  require(type(value) is list and rule.get('minItems',0)<=len(value)<=rule.get('maxItems',24)<=24,'dynamic array bound')
  if all(type(v) is str for v in value):require(len(set(value))==len(value),'dynamic duplicate array reference')
  for v in value:dynamic_schema(v,rule['items'],depth+1)
 elif t=='string':require(type(value) is str and rule.get('minLength',0)<=len(value)<=rule.get('maxLength',2400)<=2400,'dynamic string bound')
 elif t=='integer':require(type(value) is int and rule.get('minimum',-100000)<=value<=rule.get('maximum',100000),'dynamic integer bound')
 else:require(type(value) is bool,'dynamic boolean')
 return value
def prefix_check(record,job_sha):
 q=PF.verify(P,record,job_sha);m=q['meta'];wire=record['wire_json'].encode()
 # Reparse exact SSE and prePOST receipt history independent of any caller's prior.
 PH.verify_history(PC,directory=pathlib.Path(q['directory']),wire=wire)
 fr=sse.Frames(BASE);contents=[];usage=[];ids=set();done=0;finish=[];reason=0
 for line in q['raw'].splitlines(keepends=True):
  fr.feed(line)
  if not line.startswith(b'data:'):continue
  z=line[5:].strip()
  if z==b'[DONE]':done+=1;continue
  x=strict_json(z.decode());ids.add(x['id'])
  if x.get('usage') is not None:usage.append(x['usage'])
  for c in x.get('choices',[]):
   require(c.get('index',0)==0,'prior multiple choices')
   d=c.get('delta') or {};contents.append(d.get('content') or '');reason+=len(d.get('reasoning_content') or d.get('reasoning') or '')
   if c.get('finish_reason'):finish.append(c['finish_reason'])
 fr.final()
 require(done==1 and len(ids)==1 and finish==['stop'] and len(usage)==1 and usage[0]==m['usage'] and ''.join(contents)==record['raw'] and reason==m['reasoning_chars'],'prior SSE reparse')
 require(all(type(usage[0].get(k)) is int for k in ('prompt_tokens','completion_tokens','total_tokens')) and usage[0]['total_tokens']==usage[0]['prompt_tokens']+usage[0]['completion_tokens'] and 0<usage[0]['completion_tokens']<=3072,'prior usage')
 t=[strict_json(z) for z in q['telemetry'].decode().splitlines()];phases=[x['phase'] for x in t]
 require(phases.count('complete')==phases.count('before-counters')==phases.count('after-counters')==1 and not any('sampling_error' in x for x in t),'prior counter transcript cardinality')
 before=next(x['counters'] for x in t if x['phase']=='before-counters');after=next(x['counters'] for x in t if x['phase']=='after-counters')
 require(half.exact_counter_labels(before,after,prompt=usage[0]['prompt_tokens'],completion=usage[0]['completion_tokens']),'prior counter attribution')
 return True
def observation_artifacts(row,wire,*,validation_at=None):
 check_at=time.time() if validation_at is None else validation_at
 q=dynamic_path(P/row['binding']);require(digest(q)==row['binding_sha256'],'dynamic binding changed');b=strict_json(q.read_text())
 require(set(b)=={'schema','stage','case_id','source_sha256','candidate_sha256','trace_sha256','template_sha256','grant_binding_sha256','execution_policy','lease','host_pid','host_start','prepared_sha256','scope_sha256','context_sha256','source_deadline','activation_deadline'} and b['schema']=='r197-native-host-strict-binding-v1' and b['stage']==row['lane'] and b['stage'] in NS.STAGES and b['execution_policy'] in ('static_mock_only','host_owned_lease_only'),'full stage binding')
 def pinned(name,key):
  f=dynamic_path(q.parent/name);require(f.parent==q.parent and digest(f)==b[key],'bound artifact changed');return strict_json(f.read_text())
 prep=pinned('prepared.json','prepared_sha256');scope=pinned('scope-proof.json','scope_sha256');ctx=pinned('review-context.json','context_sha256')
 require(set(ctx)=={'current','binding','job_sha256','records','trace','typed_packet'},'actual prefix context shape')
 require(digest(INPUT)==INPUT_SHA,'frozen input changed');cases=strict_json(INPUT.read_text())['cases'];require(len(cases)==1 and cases[0]['case_id']==b['case_id'] and cases[0]['source_sha256']==b['source_sha256'],'fresh source-only case')
 case=cases[0];current=NS.SP.G.VerifiedSource(**ctx['current']);binding=NS.SP.B.BackgroundBinding(**ctx['binding'])
 require(current.text==case['text'] and binding.digest==case['source_sha256'] and NS.E.native_scope(current,binding)[1]==scope,'exact source/binding scope')
 require(prep['wire_json']==NS.E.canon(wire) and prep['wire_sha256']==row['sha256'] and prep['source_sha256']==b['source_sha256'] and prep['candidate_sha256']==b['candidate_sha256'] and prep['trace_sha256']==b['trace_sha256'] and prep['template_sha256']==b['template_sha256'] and prep['stable_binding_sha256']==b['grant_binding_sha256'],'prepared/binding/wire mismatch')
 ident=NP.identity(current,binding,ctx['job_sha256'],b['source_deadline'])
 records=ctx['records']
 require(len(records)==NS.STAGES.index(b['stage']),'prefix length')
 for rec in records:require(prefix_check(rec,ident.job_sha256),'prior actual artifact revalidation')
 state=NP.replay_shape_only(records,current,binding,ident,now=check_at)
 require(state['pending'] is None and state['trace']==ctx['trace'],'prior terminal or trace changed')
 prior=state['prior'];packet=NS.SP.SourceScopeScalarAutoProvider(NS.denied).build_typed_proposal(current,binding,NS.E.native_scope(current,binding)[0],NS.E.canon(prior['QUALIFY'])) if b['stage']=='QUALIFY_SUPPORT' and not NS.is_recent(prior,NS.E.native_scope(current,binding)[0]) else None
 require(ctx['typed_packet']==packet,'exact typed packet')
 v=GC.verify(prep,b['lease'],current,binding,prior,state['trace'],now=check_at,deadline=min(b['source_deadline'],b['activation_deadline']))
 require(v['authorization'] is False and v['native_settlement'] is False and v['write_authorized'] is False and row['allowed_ids']==['c1','c2'] and row['candidate_ids']==strict_json(prep['metadata_json'])['candidate_ids'],'stage guard identity')
 lease_fields(b,row,wire)
 return b,prep,scope,ctx,case
def binding_for(row,wire):return observation_artifacts(row,wire)[0]
def proc_identity(pid):
 st=pathlib.Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split();return (st[1],st[19],st[0])
def lease_fields(b,row,wire):
 l=b['lease'];require(type(l) is dict and set(l)=={'protocol','host_schema_sha','old_template_sha','prior_sha','packet_sha','nonce','stage','binding_sha','candidate_sha','trace_sha','wire_sha','template_sha','issued','expires'} and l['protocol']==GC.MODE and l['stage']==b['stage']==row['lane'] and l['stage'] in NS.STAGES and l['wire_sha']==row['sha256'] and l['template_sha']==b['template_sha256'] and l['binding_sha']==b['grant_binding_sha256'] and l['candidate_sha']==b['candidate_sha256'] and l['trace_sha']==b['trace_sha256'],'I observation lease binding')
 require(type(b['host_pid']) is int and b['host_pid']>1 and type(b['host_start']) is str and b['host_start'].isdigit() and all(type(x) in (int,float) and math.isfinite(x) for x in (l['issued'],l['expires'],b['source_deadline'],b['activation_deadline'])) and 0<l['expires']-l['issued']<=60 and l['expires']<=min(b['source_deadline'],b['activation_deadline']),'I observation lease time/identity')
 return l
def job_from_frozen_binding(row,wire,plan_sha,b,ctx=None):
 require(NATIVE_R189_RUNTIME_ENABLED is True and digest(JOB_GATE)==JOB_GATE_SHA,'r189 native runtime/job gate disabled or changed')
 l=b['lease'];job=JG.validate_host(b['host_pid'],b['host_start'],os.environ.get(JG.NONCE_ENV),os.environ.get(JG.ACTIVATION_ENV),require_isolated=True,expected_arm='nine',caller_mode='guard')
 require(JG.row_permission(job['row']) is True and job['source_free'] is True and job['authorization'] is False and job['row']['source_sha256']==b['source_sha256'] and job['row']['case_id']==b['case_id'] and b['activation_deadline']==job['activation_expires_at'] and l['expires']<=job['activation_expires_at'] and time.time()<min(l['expires'],job['activation_expires_at']),'native job/source/activation horizon mismatch')
 q=dynamic_path(P/row['binding']).parent/'job-link.json';require(q.is_file() and not q.is_symlink(),'native job link missing')
 raw=q.read_bytes();link=strict_json(raw.decode());expected={'schema':'r189-native-stage-job-link-v2',**job['row'],'admission_sha256':job['admission_sha256'],'batch_plan_sha256':job['admission']['plan_sha256'],'activation_sha256':job['activation_sha256'],'nonce':l['nonce'],'stage':b['stage'],'guard_plan_sha256':plan_sha,'authorization':False}
 require(link==expected,'native job link mismatch')
 if ctx is None:ctx=strict_json((dynamic_path(P/row['binding']).parent/'review-context.json').read_text())
 actual_job=NS.E.dig({'row':job['row'],'admission_sha256':job['admission_sha256'],'activation_sha256':job['activation_sha256'],'batch_plan_sha256':job['admission']['plan_sha256']})
 require(ctx['job_sha256']==actual_job,'prefix context not current actual job')
 return {'job_link_sha256':hashlib.sha256(raw).hexdigest(),'admission_sha256':job['admission_sha256'],'activation_sha256':job['activation_sha256'],'activation_expires_at':job['activation_expires_at']}
def current_native_job(row,wire,plan_sha):
 b=binding_for(row,wire)
 return job_from_frozen_binding(row,wire,plan_sha,b)
def freeze_prepost_prefix(row,wire,plan_sha,expected,host_parent,host_parent_start):
 # First capture all exact file and directory identities, then FULL independent
 # prefix/semantic/root check, then require every captured identity unchanged.
 b=binding_for(row,wire);ctxp=dynamic_path(P/row['binding']).parent/'review-context.json'
 require(digest(ctxp)==b['context_sha256'],'frozen prepost context pin')
 ctx=strict_json(ctxp.read_text())
 job=JG.validate_host(b['host_pid'],b['host_start'],os.environ.get(JG.NONCE_ENV),os.environ.get(JG.ACTIVATION_ENV),require_isolated=True,expected_arm='nine',caller_mode='guard')
 files=PRE.paths_for(P,row,ctx,pathlib.Path(job['out']))
 stamp=PRE.capture(files,P)
 require(current_native_job(row,wire,plan_sha)==expected and PRE.recheck(stamp),'full prefix revalidation changed')
 require(os.getppid()==host_parent and proc_identity(host_parent)[1]==host_parent_start and time.time()<b['lease']['expires'],'prepost worker parent/lease changed')
 def verify_fast():
  require(PRE.recheck(stamp) and os.getppid()==host_parent and proc_identity(host_parent)[1]==host_parent_start,'prepost prefix or worker parent changed')
  # Exact root/activation/host/lease/job-link rechecks still run on EACH actual
  # send, with no historical semantic/SSE replay inside the 250ms grant.
  require(job_from_frozen_binding(row,wire,plan_sha,b,ctx)==expected and time.time()<b['lease']['expires'] and PRE.recheck(stamp),'prepost live root/lease/frozen prefix changed')
  return True
 return b,verify_fast
def start_receipt(row,wire,plan_sha,worker=False):
 b=binding_for(row,wire);l=b['lease'];require(NATIVE_R189_RUNTIME_ENABLED is True,'r189 native runtime disabled');require(l['expires']-l['issued']<=60,'native stage cap');require(b['execution_policy']=='host_owned_lease_only' and l['issued']<=time.time()<l['expires'],'host lease expired or mock');host=b['host_pid'];require(proc_identity(host)[1]==b['host_start'] and proc_identity(host)[2]!='Z','host process gone');parent=os.getppid();require((proc_identity(parent)[0]==str(host) if worker else parent==host),'not launched by owned host');q=dynamic_path(P/row['binding']).parent/'host-start.json';r=strict_json(q.read_text());require(r=={'schema':'host-start-receipt-v1','nonce':l['nonce'],'plan_sha256':plan_sha,'lease_sha256':digest_obj(l),'host_pid':host,'host_start':b['host_start'],'status':'running'},'host start receipt mismatch');current_native_job(row,wire,plan_sha);return l
def own_parent_death(expected):
 require(os.getppid()==expected,'parent gone');lib=ctypes.CDLL(None,use_errno=True);require(lib.prctl(1,signal.SIGTERM,0,0,0)==0,'parent death guard unavailable');require(os.getppid()==expected,'parent died during guard');signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGTERM,signal.SIGINT,signal.SIGALRM})
def read_plan(path,sha,prof,mode):
 path=dynamic_path(path);require(digest(path)==sha,'wire plan hash');x=strict_json(path.read_text());require(set(x)=={'schema','cases'} and x['schema']=='r197-native-host-strict-wire-plan-v1' and type(x['cases']) is list and len(x['cases'])==1,'native one-row plan schema');seen=set();cases=[]
 for row in x['cases']:
  require(set(row)=={'id','wire','sha256','kind','lane','allowed_ids','candidate_ids','expected_prompt_tokens','binding','binding_sha256'} and re.fullmatch('[A-Za-z0-9_-]{1,40}',row['id']) and row['id'] not in seen,'case schema');seen.add(row['id']);w=dynamic_path(P/row['wire']);require(digest(w)==row['sha256'],'wire hash');raw=w.read_bytes();j=strict_json(raw);require(j['model']==BASE and j['temperature']==0 and j['top_p']==1 and j['stream'] is True and j['stream_options']=={'include_usage':True} and type(j['max_tokens']) is int and 1<=j['max_tokens']<=3072 and j['chat_template_kwargs']==prof['chat_template_kwargs'],'wire settings');require('response_format' not in j and type(j['messages']) is list and len(j['messages'])==2 and [m['role'] for m in j['messages']]==['system','user'],'strict isolated messages');require(not any(k in j for k in ('tools','tool_choice','functions','extra_body','guided_json','user','conversation_id')),'nonlocal execution forbidden');require(type(row['allowed_ids']) is list and row['allowed_ids'] and all(type(i) is str for i in row['allowed_ids']) and len(set(row['allowed_ids']))==len(row['allowed_ids']),'allowed IDs');require(row['expected_prompt_tokens'] is None or type(row['expected_prompt_tokens']) is int and row['expected_prompt_tokens']>0,'prompt count');
  if mode=='budget':require(j.get('thinking_token_budget')==1536 and j['max_tokens']==3072,'budget fixed')
  else:require('thinking_token_budget' not in j,'off profile cannot set thinking budget')
  require(row['kind']=='dynamic' and row['lane'] in NS.STAGES and mode=='budget','dynamic only budget stage');require(type(row['candidate_ids']) is list and (row['candidate_ids']==[] if row['lane']=='A' else len(row['candidate_ids'])==1 and type(row['candidate_ids'][0]) is str),'dynamic candidate ids');require(set(j)=={'model','temperature','top_p','max_tokens','stream','stream_options','chat_template_kwargs','messages','thinking_token_budget'},'dynamic wire fields');binding_for(row,j)
  cases.append((row,raw))
 require(len(cases)==1,'dynamic one stage only');return cases

def semantic_validate(row,content,*,validation_at=None):
 j=strict_json(dynamic_path(P/row['wire']).read_text());b,p,scope,ctx,case=observation_artifacts(row,j,validation_at=validation_at)
 schema=strict_json(p['schema_json']);x=dynamic_schema(strict_json(content),schema)
 require(x['id']==strict_json(p['metadata_json'])['candidate_ids'][0],'exact candidate')
 # Existing I validator retained; later semantic gates evaluated at native host
 # after completed transport, including valid negative/pending outputs.
 if row['lane']=='I':
  current=NS.SP.G.VerifiedSource(**ctx['current']);binding=NS.SP.B.BackgroundBinding(**ctx['binding'])
  candidate=NS.E.native_scope(current,binding)[0]
  v=NS.SP.SourceScopeScalarAutoProvider(NS.denied).validate_importance(content,current,binding,candidate)
  require(v['parsed']==x and v['write_authorized'] is False and v['semantic_truth_proven'] is False,'dual strict I validator')
 return x

def raw_proof(raw,meta,row,wire,mode,*,validation_at=None):
 PH.verify_history(PC,directory=pathlib.Path(raw).parent,wire=wire)
 require(meta['status']==200 and meta['done_count']==1 and meta['finish']=='stop' and meta['error'] is None and meta['exit_identity'] and digest(raw)==meta['raw_sha256'],'transport incomplete');ids=set();done=0;fin=[];contents=[];reason_chars=0;usage=[]
 fr=sse.Frames(BASE)
 for line in pathlib.Path(raw).read_bytes().splitlines(keepends=True):fr.feed(line)
 fr.final()
 for l in pathlib.Path(raw).read_bytes().splitlines():
  if not l.startswith(b'data:'):continue
  d=l[5:].strip()
  if d==b'[DONE]':done+=1;continue
  z=strict_json(d.decode());require(type(z.get('id')) is str and z['id'],'response ID missing');ids.add(z['id']);
  if z.get('usage') is not None:usage.append(z['usage'])
  for c in z.get('choices',[]):
   require(c.get('index',0)==0,'multiple choices');v=c.get('delta') or {};contents.append(v.get('content') or '');reason_chars+=len(v.get('reasoning_content') or v.get('reasoning') or '')
   if c.get('finish_reason'):fin.append(c['finish_reason'])
 require(done==1 and len(ids)==1 and fin==['stop'] and len(usage)==1 and ''.join(contents)==meta['content'] and reason_chars==meta['reasoning_chars'],'raw event inconsistency');u=usage[0];require(u==meta['usage'],'usage mismatch');pt,ct,tot=(u.get(k) for k in ('prompt_tokens','completion_tokens','total_tokens'));require(all(type(v) is int for v in (pt,ct,tot)) and pt>0 and 0<ct<=strict_json(wire.decode())['max_tokens'] and tot==pt+ct,'usage incomplete');require(row['expected_prompt_tokens'] is None or pt==row['expected_prompt_tokens'],'prompt drift');r=(u.get('completion_tokens_details') or {}).get('reasoning_tokens');
 if mode=='budget':require(type(r) is int and 0<r<=1536 and r<ct and reason_chars>0,'budget evidence missing')
 else:require(r in (None,0) and reason_chars==0,'off emitted reasoning');r=0
 if row['lane']=='I':
  bounds=content_bounds.ContentBounds()
  for piece in contents:bounds.feed(piece)
  bounds.final()
 else:require(len(''.join(contents))<=24000,'semantic raw content bound')
 parsed=semantic_validate(row,''.join(contents),validation_at=validation_at);return {'parsed':parsed,'response_id':next(iter(ids)),'prompt_tokens':pt,'completion_tokens':ct,'reasoning_tokens':r,'total_tokens':tot,'usage':u}

def worker(profile_path,profile_sha,plan_path,plan_sha,rid,wire,raw,meta,parent,start):
 require(os.getppid()==int(parent) and pathlib.Path(f'/proc/{parent}/stat').read_text().rsplit(')',1)[1].split()[19]==start,'unowned worker');prof,mode=profile(profile_path,profile_sha);rows=read_plan(plan_path,plan_sha,prof,mode);row,b=next((r,w) for r,w in rows if r['id']==rid);own_parent_death(int(parent));lease=start_receipt(row,strict_json(b),plan_sha,worker=True);native_job=current_native_job(row,strict_json(b),plan_sha);require(pathlib.Path(wire).read_bytes()==b,'wire changed');t=time.monotonic();first=None;first_content=None;status=None;done=0;usage=None;finish=None;contents=[];reason_chars=0;err=None;worker_topology_sha=None
 try:
  with pathlib.Path(raw).open('xb') as out:
   try:
    require(digest(old.G)==old.GSHA,'inherited topology dependency changed');wg=old.guardmod();proof=topology.verify(wg);require(topology.validate_snapshot(proof) and time.time()<lease['expires'] and current_native_job(row,strict_json(b),plan_sha)==native_job,'pre-POST topology/lease/job');tp=pathlib.Path(meta).with_suffix('.topology.json');reap.write_exclusive(tp,{'schema':'r189-native-worker-prepost-topology-v2','job_link_sha256':native_job['job_link_sha256'],'activation_sha256':native_job['activation_sha256'],'nonce':lease['nonce'],'wire_sha':row['sha256'],'pid':os.getpid(),'start':pathlib.Path(f'/proc/{os.getpid()}/stat').read_text().rsplit(')',1)[1].split()[19],'topology':proof});worker_topology_sha=digest(tp);require(time.time()<min(lease['expires'],native_job['activation_expires_at']),'pre-POST topology receipt deadline')
    bind,verify_fast=freeze_prepost_prefix(row,strict_json(b),plan_sha,native_job,int(parent),start);ident=pathlib.Path(f'/proc/{os.getpid()}/stat').read_text().rsplit(')',1)[1].split()[19]
    prepost_expected={'protocol':PC.PROTOCOL,'nonce':lease['nonce'],'wire_sha':row['sha256'],'lease_sha':digest_obj(lease),'plan_sha':plan_sha,'activation_sha':native_job['activation_sha256'],'source_sha':bind['source_sha256'],'guard_pid':int(parent),'guard_start':start,'worker_pid':os.getpid(),'worker_start':ident}
    with PT.guarded_send(PC,directory=pathlib.Path(meta).parent,expected=prepost_expected,wire=b,lease_expires=lease['expires'],verify_job=verify_fast), build_opener(ProxyHandler({})).open(Request('http://127.0.0.1:18082/v1/chat/completions',data=b,headers={'Content-Type':'application/json','Connection':'close'},method='POST'),timeout=max(.001,min(55,lease['expires']-time.time()))) as r:
     status=r.status
     # Optional stronger evidence; ordinary acquisition unchanged if tuple unavailable.
     try:
      sk=r.fp.raw._sock; sl=sk.getsockname(); sp=sk.getpeername(); sock_pair=(f'{sl[0]}:{sl[1]}',f'{sp[0]}:{sp[1]}') if sl[0]==sp[0]=='127.0.0.1' and sp[1]==18082 else None
     except (AttributeError,OSError,TypeError):sock_pair=None
     receipt_ids=set();fr=sse.Frames(BASE);bounds=content_bounds.ContentBounds() if row['lane']=='I' else None;semantic_chars=0
     for l in r:
      out.write(l);out.flush();require(out.tell()<4*1024*1024,'response too large');fr.feed(l)
      if not l.startswith(b'data:'):continue
      z=l[5:].strip()
      if z==b'[DONE]':
       done+=1; done_at=time.monotonic()
       if done==1 and sock_pair and len(receipt_ids)==1 and finish=='stop' and usage is not None:
        out.flush();os.fsync(out.fileno()); rp=pathlib.Path(meta).with_suffix('.provisional.json'); tmp=rp.with_suffix('.tmp'); ident=pathlib.Path(f'/proc/{os.getpid()}/stat').read_text().rsplit(')',1)[1].split()[19]; rec={'nonce':lease['nonce'],'wire_sha':row['sha256'],'pid':os.getpid(),'start':ident,'local':sock_pair[0],'peer':sock_pair[1],'done_at':done_at,'raw_prefix_sha':digest(pathlib.Path(raw)),'raw_prefix_bytes':out.tell(),'response_id':next(iter(receipt_ids))};
        with tmp.open('xb') as rf:rf.write(json.dumps(rec,sort_keys=True).encode());rf.flush();os.fsync(rf.fileno())
        os.replace(tmp,rp)
       continue
      j=strict_json(z.decode());receipt_ids.add(j.get('id')) if type(j.get('id')) is str and j.get('id') else None;usage=j.get('usage') or usage
      for c in j.get('choices',[]):
       d=c.get('delta') or {};v=d.get('content') or '';rr=d.get('reasoning_content') or d.get('reasoning') or '';reason_chars+=len(rr)
       if (v or rr) and first is None:first=time.monotonic()-t
       if v:
        if bounds is not None:bounds.feed(v) # original frame already persisted; no repair/trimming
        else:
         semantic_chars+=len(v);require(semantic_chars<=24000,'semantic raw content bound')
        if first_content is None:first_content=time.monotonic()-t
        contents.append(v)
       if c.get('finish_reason'):finish=c['finish_reason']
     fr.final()
     if bounds is not None:bounds.final()
   except HTTPError as e:status=e.code;out.write(e.read(1024*1024));err='HTTP '+str(status)
 except BaseException as e:err=repr(e)
 finally:
  q=pathlib.Path(raw);pathlib.Path(meta).open('x').write(json.dumps({'status':status,'done_count':done,'finish':finish,'content':''.join(contents),'reasoning_chars':reason_chars,'ttft_seconds':first,'first_content_seconds':first_content,'elapsed_seconds':time.monotonic()-t,'usage':usage,'error':err,'worker_topology_sha256':worker_topology_sha,'raw_sha256':digest(q) if q.is_file() else None,'exit_identity':{'pid':os.getpid(),'start':pathlib.Path(f'/proc/{os.getpid()}/stat').read_text().rsplit(')',1)[1].split()[19]}},ensure_ascii=False)+'\n')
 return 0 if status==200 and done==1 and finish=='stop' and err is None else 1

def counter_projection(x):
 require(not x.get('counter_error') and x.get('model_root_digest')==old.BASE_ROOT,'counter identity unavailable');cs=x.get('counters',{});require(bool(cs),'counter rows unavailable');tot={'stop':0,'other':0,'prompt':0,'generation':0};seen=set()
 for k,v in cs.items():
  name,label=k.split('|',1);l=strict_json(label);require(type(v) in (int,float) and math.isfinite(v) and v>=0 and v==int(v),'invalid counter')
  if name=='vllm:request_success_total':
   require('finished_reason' in l,'success counter labels missing');tot['stop' if l['finished_reason']=='stop' else 'other']+=int(v);seen.add('success')
  elif name=='vllm:prompt_tokens_total':tot['prompt']+=int(v);seen.add('prompt')
  elif name=='vllm:generation_tokens_total':tot['generation']+=int(v);seen.add('generation')
 require(seen=={'success','prompt','generation'},'full counter window unavailable');return bc.Counters(**tot,keys=hashlib.sha256(json.dumps(sorted(cs)).encode()).hexdigest(),identity=x['model_root_digest'])

def sockets_to_obs(bracket,g,worker):
 out=[];require(not bracket['unmatched_server'],'unmatched server socket')
 for c in bracket['clients']:
  require(len(c['pids'])==1,'socket PID ambiguous');pid=c['pids'][0];ps=c.get('pid_start');require(type(ps) is str and bool(ps),'socket PID start unavailable at observation');out.append(bc.Sock(c['local']+'->'+c['peer'],pid,ps,bool(c['own'])))
 require(len(bracket['servers'])==len(out),'socket peer mismatch');return tuple(out)
def obs(g,raw,worker):
 met=raw['metrics'];rows=met['18082'];run=sum(z['value'] for z in rows if z['metric']=='vllm:num_requests_running');wait=sum(z['value'] for z in rows if z['metric']=='vllm:num_requests_waiting');require(run==int(run) and wait==int(wait),'fractional queue');require(not any(z['value'] for z in rows if z['metric'].startswith('vllm:num_requests_waiting_by_reason')),'waiting reason active');mem=raw['memory'];a,b=raw['socket_brackets'];return bc.Obs(time.monotonic(),int(run),int(wait),sockets_to_obs(a,g,worker),sockets_to_obs(b,g,worker),tuple(raw['issues']),topology.validate_sample(raw),tuple(raw['gpu_pids']),max(raw['acpi']),max(t for t,u in raw['gpu']),max(u for t,u in raw['gpu']),raw['load'][0],mem['MemAvailable']/1024**3,mem['SwapFree'],mem['pswpout'])
def strict_sample(g,prof,phase,leader=None,base=None):
 return topology.strict_sample(g,old,prof,phase,leader,base)

def certify_triad_raw(prior_raw,x,o,rec,workerid,lease,row,baseobs,end):
 def snap(z,at):
  return triad.Snapshot(at,tuple(triad.Socket(c['local'],c['peer'],c['pids'][0],c['pid_start'],c['own']) for c in z['clients'] if len(c['pids'])==1),tuple((q['local'],q['peer']) for q in z['servers']),tuple(z['unmatched_server']))
 pa,pb=prior_raw['socket_brackets'];aa,bb=x['socket_brackets'];cc=x['sockets']['18082'];ma,mb=x['metric_monotonic']['18082']
 require(all(len(z['clients'])==len(snap(z,z['monotonic_end']).clients) for z in (pa,pb,aa,cc,bb)),'ambiguous triad clients');require(aa['monotonic_end']<=ma<=mb<=cc['monotonic_start']<=cc['monotonic_end']<=bb['monotonic_start']<=bb['monotonic_end'],'triad sample order')
 e=triad.Edge(snap(pa,pa['monotonic_end']),snap(pb,pb['monotonic_end']),snap(aa,aa['monotonic_end']),mb,snap(cc,cc['monotonic_end']),snap(bb,bb['monotonic_start']),o.running,o.waiting,o.tts_idle,o.acpi,o.gpu,o.util,o.load,o.available_gib,o.swapfree,o.pageout,o.gpu_pids,o.issues)
 require(triad.closing_edge(e,rec,worker=workerid,nonce=lease['nonce'],wire_sha=row['sha256'],base_swapfree=baseobs.swapfree,base_pageout=baseobs.pageout,base_gpu_pids=baseobs.gpu_pids,deadline=end),'triad edge proof unavailable')
 return rec

def strict_proc_group(pid,root=pathlib.Path('/proc')):
 d=root/str(pid)
 try:raw=(d/'stat').read_bytes()
 except FileNotFoundError:
  try:d.stat()
  except FileNotFoundError:return None
  raise RuntimeError('existing PID stat missing')
 l,r=raw.rsplit(b')',1);z=r.split()
 require(l.startswith(str(pid).encode()+b' (') and r.startswith(b' ') and len(z)>=20 and all(z[k].isdigit() for k in (1,2,3,19)),'process identity/group unknown')
 return {'pid':pid,'ppid':int(z[1]),'pgrp':int(z[2]),'sid':int(z[3]),'start':z[19].decode('ascii')}
def validate_direct_session(z,pid,parent):
 require(type(z) is dict and set(z)=={'pid','ppid','pgrp','sid','start'} and type(pid) is int and pid>1 and type(parent) is int and parent>1 and type(z['start']) is str and z['start'].isdigit() and z['pid']==pid and z['ppid']==parent and z['pgrp']==pid and z['sid']==pid,'owned direct-session identity unknown')
 return z
def worker_group_absent(worker,root=pathlib.Path('/proc')):
 pid,start=worker;z=strict_proc_group(pid,root);require(z is None or z['start']!=start,'owned worker still present')
 for p in root.iterdir():
  if p.name.isdigit():
   r=strict_proc_group(int(p.name),root)
   if r is not None:require(r['pgrp']!=pid and r['sid']!=pid,'owned worker group/session exists')
 return True

def main():
 a=argparse.ArgumentParser();a.add_argument('--profile',required=True);a.add_argument('--profile-sha',required=True);a.add_argument('--wire-plan',required=True);a.add_argument('--plan-sha',required=True);a.add_argument('--run-name',required=True);a.add_argument('--batch-seconds',type=int,default=90);gg=a.add_mutually_exclusive_group(required=True);gg.add_argument('--static-only',action='store_true');gg.add_argument('--execute',action='store_true');args=a.parse_args();require(args.static_only or NATIVE_R189_RUNTIME_ENABLED is True,'r189 native runtime disabled');require(re.fullmatch('[A-Za-z0-9_-]{1,50}',args.run_name) and 60<=args.batch_seconds<=420,'run bounds');prof,mode=profile(args.profile,args.profile_sha);cases=read_plan(args.wire_plan,args.plan_sha,prof,mode);require(args.batch_seconds<=max(90,60*len(cases)+60),'batch cap');os.umask(0o077);out=P/('run-'+args.run_name);out.mkdir(mode=0o700)
 for row,w in cases:(out/(row['id']+'.request.json')).open('xb').write(w)
 if args.static_only:print('static only',len(cases),'wires');return 0
 lease=start_receipt(cases[0][0],strict_json(cases[0][1]),args.plan_sha);native_job=current_native_job(cases[0][0],strict_json(cases[0][1]),args.plan_sha);native_host=binding_for(cases[0][0],strict_json(cases[0][1]));own_parent_death(native_host['host_pid']);guard_identity=validate_direct_session(strict_proc_group(os.getpid()),os.getpid(),native_host['host_pid']);guard_identity_path=out/'guard-identity.json';guard_receipt={'schema':'r189-native-owned-guard-identity-v1','job_binding':native_job,'guard':guard_identity,'host_pid':native_host['host_pid'],'host_start':native_host['host_start'],'nonce':lease['nonce'],'lease_sha256':digest_obj(lease),'plan_sha256':args.plan_sha};reap.write_exclusive(guard_identity_path,guard_receipt);require(strict_json(guard_identity_path.read_text())==guard_receipt,'guard identity receipt mismatch');guard_identity_sha=digest(guard_identity_path)
 require(digest(old.G)==old.GSHA,'inherited topology dependency changed');g=old.guardmod();g.PORTS=(18082,);original_sockets=g.sockets;original_metrics=g.metrics;metric_timing={}
 def stamped_metrics(port):
  begin=time.monotonic();z=original_metrics(port);metric_timing[str(port)]=(begin,time.monotonic());return z
 g.metrics=stamped_metrics
 def stamped_sockets(port,leader):
  begin=time.monotonic();z=original_sockets(port,leader)
  for c in z['clients']:
   if len(c['pids'])==1:
    ps=g.read_proc(c['pids'][0]);c['pid_start']=ps['starttime'] if ps else None
  z['monotonic_start']=begin;z['monotonic_end']=time.monotonic();return z
 g.sockets=stamped_sockets;fd=os.open('/tmp/saya-q08-model-research.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600);fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);tele=out/'telemetry.jsonl';done=[];why=None;proc=None;workerid=None;raw=None;meta=None;rid=None;deadline=min(time.monotonic()+args.batch_seconds,time.monotonic()+max(0,lease['expires']-time.time()))
 def log(x):
  with tele.open('a') as f:f.write(json.dumps(x,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
 def sample(phase,leader=None,base=None):
  try:
   metric_timing.clear();x=strict_sample(g,prof,phase,leader,base);x['metric_monotonic']=dict(metric_timing)
  except BaseException as e:log({'phase':phase,'sampling_error':repr(e)});raise
  log({'phase':phase,'sample':x});return x
 counter_records={}
 def counters(phase):
  ta=topology.verify(g);x=g.model_counters();tb=topology.verify(g);require(topology.validate_snapshot(ta) and topology.validate_snapshot(tb),'counter topology');log({'phase':phase,'counters':x,'topology_before':ta,'topology_after':tb});counter_records[phase]=x;return counter_projection(x)
 shield=reap.TerminalShield();shield.install()
 def bound(end):signal.setitimer(signal.ITIMER_REAL,max(.001,min(end,deadline)-time.monotonic()))
 try:
  bound(deadline);require(old.identity(prof),'main identity');base=sample('pre');require(not base['issues'],base['issues'])
  for row,w in cases:
   bound(deadline);require(digest(pathlib.Path(args.profile))==args.profile_sha and digest(pathlib.Path(args.wire_plan))==args.plan_sha,'frozen plan changed');pre=sample('pre',base=base);require(not pre['issues'],pre['issues']);require(old.identity(prof),'main identity');cb=counters('before-counters');pre=sample('pre',base=base);require(not pre['issues'],pre['issues']);rid=row['id'];wire=out/(rid+'.request.json');raw=out/(rid+'.raw.sse');meta=out/(rid+'.meta.json');require(wire.read_bytes()==w,'wire mismatch');start=time.monotonic();end=min(start+60,deadline);parent=os.getpid();ps=g.read_proc(parent);require(ps is not None,'parent process identity');dispatch_topology=topology.verify(g);require(topology.validate_snapshot(dispatch_topology) and current_native_job(row,strict_json(w),args.plan_sha)==native_job and time.monotonic()<end and time.time()<min(lease['expires'],native_job['activation_expires_at']),'pre-spawn topology/job/deadline');log({'phase':'pre-spawn-topology','id':rid,'topology':dispatch_topology});mask=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM,signal.SIGTERM,signal.SIGINT})
   try:
    proc=subprocess.Popen([sys.executable,'-B',str(pathlib.Path(__file__).resolve()),'--worker',args.profile,args.profile_sha,args.wire_plan,args.plan_sha,rid,str(wire),str(raw),str(meta),str(parent),ps['starttime']],start_new_session=True);pi=strict_proc_group(proc.pid);require(pi is not None,'worker identity unavailable');workerid=(proc.pid,pi['start']);validate_direct_session(pi,proc.pid,parent);log({'phase':'worker-start','id':rid,'pid':workerid[0],'start':workerid[1],'parent':pi['ppid'],'pgrp':pi['pgrp'],'sid':pi['sid'],'guard_identity_sha256':guard_identity_sha,'job_link_sha256':native_job['job_link_sha256'],'activation_sha256':native_job['activation_sha256'],'wire_sha':digest(wire)})
   finally:signal.pthread_sigmask(signal.SIG_SETMASK,mask)
   bound(end);baseobs=obs(g,pre,workerid);boundary=bc.Boundary(workerid,baseobs,cb,end,max_wait=10,mode=mode);transition=False;prior_raw=None;triad_receipt=None;triad_receipt_sha=None;n=start+.25
   while proc.poll() is None:
    if time.monotonic()>=n:
     x=sample('active',proc.pid,base);o=obs(g,x,workerid)
     if transition:
      require(boundary.wait_observation(o),'unconfirmed transition stayed busy/unsafe')
     elif o.running==1:
      # Only normalize the two derived close issues after raw triad and actual worker receipt certify a narrow unconfirmed edge.
      original_issues=o.issues
      if prior_raw is not None and o.issues==('primary active requests cannot be fully attributed to experiment sockets','unattributed active request'):
       try:
        receipt_path=meta.with_suffix('.provisional.json');receipt_bytes=receipt_path.read_bytes();rec=triad.Receipt(**strict_json(receipt_bytes.decode()))
        certify_triad_raw(prior_raw,x,o,rec,workerid,lease,row,baseobs,end)
        triad_receipt=rec;triad_receipt_sha=hashlib.sha256(receipt_bytes).hexdigest();log({'phase':'triad-provisional-close','id':rid,'receipt':dataclasses.asdict(rec),'receipt_sha':hashlib.sha256(receipt_bytes).hexdigest(),'original_issues':list(original_issues),'authority':'unconfirmed_only'});o=dataclasses.replace(o,issues=('unattributed active request',))
       except TimeoutError:raise
       except (OSError,ValueError,TypeError,KeyError,RuntimeError,AttributeError,IndexError) as exc:log({'phase':'triad-proof-unavailable','id':rid,'reason':str(exc)})
      positive=boundary.observe_active(o)
      if positive:prior_raw=x
      if not positive:
       log({'phase':'first-failed-boundary','id':rid,'boundary_state':boundary.state,'issues':o.issues});require(boundary.state=='transition_unconfirmed','unattributed request; no unconfirmed continuation');transition=True;end=min(end,boundary.transition_at+boundary.max_wait);bound(end)
     else:
      # No active queue; do not invent positive attribution. Any issue/foreign socket is terminal.
      require(not o.issues and o.running==0 and o.waiting==0 and all(boundary.exact(z) or not z for z in (o.a,o.b)),'unattributed inactive socket')
     n=time.monotonic()+.5
    time.sleep(.05)
   rc=proc.wait();pident=workerid;bound(end);require(meta.is_file() and raw.is_file(),'raw completion unavailable');m=strict_json(meta.read_text());log({'phase':'raw','id':rid,'rc':rc,'raw_sha':digest(raw),'meta_sha':digest(meta),'status':m['status']});require(rc==0,'worker nonzero: '+str(m.get('error'))[:240]);require((m['exit_identity']['pid'],m['exit_identity']['start'])==pident,'worker exit proof');tp=meta.with_suffix('.topology.json');tv=strict_json(tp.read_text());require(not tp.is_symlink() and digest(tp)==m['worker_topology_sha256'] and tv['schema']=='r189-native-worker-prepost-topology-v2' and tv['job_link_sha256']==native_job['job_link_sha256'] and tv['activation_sha256']==native_job['activation_sha256'] and tv['nonce']==lease['nonce'] and tv['wire_sha']==row['sha256'] and (tv['pid'],tv['start'])==pident and topology.validate_snapshot(tv['topology']),'worker pre-POST topology proof');log({'phase':'worker-prepost-topology-verified','id':rid,'sha':digest(tp)});require(worker_group_absent(pident),'native exact worker group absent');proof=raw_proof(raw,m,row,w,mode);require(old.identity(prof),'main identity')
   if transition:
    if triad_receipt is not None:
     require(digest(meta.with_suffix('.provisional.json'))==triad_receipt_sha,'provisional receipt changed');require(triad.receipt_matches_final(triad_receipt,pid=pident[0],start=pident[1],nonce=lease['nonce'],wire_sha=row['sha256'],raw=raw.read_bytes(),response_id=proof['response_id']),'provisional receipt not final-prefix bound');log({'phase':'triad-final-prefix-confirmed','id':rid,'receipt_sha':digest(meta.with_suffix('.provisional.json')),'raw_sha':digest(raw)})
    c=bc.Completion(pident[0],pident[1],True,rc,m['status'],True,m['finish'],True,True,digest(wire)==row['sha256'],proof['response_id'],True,proof['prompt_tokens'],proof['completion_tokens'],proof['reasoning_tokens'],proof['total_tokens']);require(boundary.worker_exit(c,time.monotonic()),'transition worker proof unavailable');bound(end)
    # A completed worker may leave a brief utilization tail. Permit no
    # acceptance or dispatch on that sample; original end and lease never extend.
    drain_end=min(end,time.monotonic()+5);bound(drain_end)
    while len(boundary.post)<2:
     require(old.identity(prof),'main identity during closure drain')
     x=sample('post',base=base);o=obs(g,x,workerid);ca=counters('closure-drain-counters');require(half.exact_counter_labels(counter_records['before-counters'],counter_records['closure-drain-counters'],prompt=proof['prompt_tokens'],completion=proof['completion_tokens']),'closure exact counter labels')
     action=drain.classify(boundary,o,x,ca,time.monotonic(),drain_end)
     log({'phase':'closure-drain-decision','id':rid,'action':action,'deadline_monotonic':drain_end,'authority':'wait_only' if action=='wait' else 'post_proof_required'})
     require(action!='stop','transition post idle proof unavailable')
     if action=='idle':require(boundary.post_observation(o),'transition post idle proof unavailable')
     if len(boundary.post)<2:
      require(time.monotonic()+1.05<drain_end,'transition post drain deadline');time.sleep(1.05)
    require(old.identity(prof) and time.monotonic()<drain_end,'closure identity/deadline')
    ca=counters('after-counters');require(half.exact_counter_labels(counter_records['before-counters'],counter_records['after-counters'],prompt=proof['prompt_tokens'],completion=proof['completion_tokens']),'closure final exact counter labels');require(time.monotonic()<drain_end and boundary.finish(ca),'transition counter proof unavailable');classification='qualified_boundary_evidence_not_per_request_exclusivity'
   else:
    # Ordinary completion still must prove at least one positive own active sample; no fast-unobserved shortcut.
    require(boundary.previous is not None,'no positively attributed active sample');bound(min(end,time.monotonic()+20));consecutive=0
    while consecutive<2:
     x=sample('post',base=base);bad=[i for i in x['issues'] if i!='GPU not idle'];require(not bad,bad);consecutive=consecutive+1 if not x['issues'] else 0;time.sleep(1.05)
    ca=counters('after-counters');require(half.exact_counter_labels(counter_records['before-counters'],counter_records['after-counters'],prompt=proof['prompt_tokens'],completion=proof['completion_tokens']),'ordinary final exact counter labels');require(ca.keys==cb.keys and ca.identity==cb.identity and ca.stop-cb.stop==1 and ca.other==cb.other and ca.prompt-cb.prompt==proof['prompt_tokens'] and ca.generation-cb.generation==proof['completion_tokens'],'ordinary counter window mismatch');classification='ordinary_positive_attribution_counter_window'
   final_cap=drain_end if transition else end;require(time.monotonic()<final_cap,'terminal topology deadline before proof');final_topology=topology.verify(g);require(topology.validate_snapshot(final_topology) and current_native_job(row,strict_json(w),args.plan_sha)==native_job and time.monotonic()<final_cap and time.time()<min(lease['expires'],native_job['activation_expires_at']),'terminal topology/lease/job');log({'phase':'final-topology','id':rid,'topology':final_topology});bound(deadline);require(time.time()<lease['expires'],'host lease expired before guard completion');done.append({'id':rid,'raw_sha256':digest(raw),'meta_sha256':digest(meta),'request_sha256':digest(wire),'classification':classification,**proof});log({'phase':'complete','id':rid,'classification':classification});proc=None
  return 0
 except BaseException as e:shield.enter();why=repr(e);done=[];print('STOP',why);return 2
 finally:
  # Terminal-only cancellation mask. First signal already blocked all repeated signals;
  # no future model dispatch, bounded exact child reap only, never accept expired output.
  shield.enter();cleanup=None
  if why is not None or proc is not None:
   cleanup=reap.reap_exact(proc,workerid,timeout=2.0)
   if not cleanup['reaped']:why=(why or 'terminal cleanup unresolved')+'; owned child reap unresolved';done=[]
  q=out/'raw-index.json';reap.write_exclusive(q,{'profile_sha':args.profile_sha,'plan_sha':args.plan_sha,'complete':done if why is None else [],'stop_reason':why,'not_scored':True,'no_retry':True});
  if why is not None:
   artifact={'schema':'host-stage-failure-only-v1','guard_identity':guard_identity,'guard_identity_sha256':guard_identity_sha,'job_binding':native_job,'nonce':lease['nonce'],'lease_sha256':digest_obj(lease),'plan_sha256':args.plan_sha,'profile_sha256':args.profile_sha,'id':rid,'stop_reason':why,'terminal_signal':shield.first_signal,'terminal_at_monotonic':shield.first_at,'worker_reap':cleanup,'raw_index_sha256':digest(q),'telemetry_sha256':digest(tele) if tele.is_file() else None,'partial_raw_sha256':digest(raw) if cleanup and cleanup['reaped'] and raw is not None and raw.is_file() and raw.stat().st_size<=4*1024*1024 else None,'partial_raw_bytes':raw.stat().st_size if cleanup and cleanup['reaped'] and raw is not None and raw.is_file() else None,'native_settlement_authorized':False,'no_retry':True};reap.write_exclusive(out/'failure-cleanup.json',artifact)
  print(len(done) if why is None else 0,digest(q));os.close(fd)
if __name__=='__main__':
 if len(sys.argv)==12 and sys.argv[1]=='--worker':raise SystemExit(worker(*sys.argv[2:]))
 else:raise SystemExit(main())
