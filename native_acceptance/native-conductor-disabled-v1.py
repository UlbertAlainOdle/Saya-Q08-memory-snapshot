"""Isolated I-only observation conductor, hard disabled. Never settles or issues.
Only future exact root job approval can activate this derivative. No runtime work on import.
"""
import asyncio,hashlib,importlib.util,inspect,json,math,os,re,sys,time,types
from pathlib import Path
from dataclasses import asdict,is_dataclass
D=Path(__file__).resolve().parent;P=D;STAGE_DIR=P/'dynamic';LEGACY=Path('/nonexistent/local-user/Dear/.saya-tools/q08-owner-review-2026-12-22/independent-96/new-model-comparison-round1/screening')
RUNNER=P/'native-guard-disabled-v1.py';RUNNER_SHA='0000000000000000000000000000000000000000000000000000000000000000'
PROFILE=LEGACY/'baseline-profile-native-xhigh.json';PROFILE_SHA='0000000000000000000000000000000000000000000000000000000000000000'
JOB_GATE=P/'native-job-gate-disabled-v1.py';JOB_GATE_SHA='0000000000000000000000000000000000000000000000000000000000000000'
READINESS_SUPERVISOR=P/'readiness-supervisor-disabled-v1.py';READINESS_SUPERVISOR_SHA='0000000000000000000000000000000000000000000000000000000000000000'
ROOT=Path('/nonexistent/local-user/Dear/.saya-tools/q08-owner-review-2026-12-22/independent-96/r194-native-host-strict-contract-v1');INPUT=P/'native-writer-inputs.json';INPUT_SHA='0000000000000000000000000000000000000000000000000000000000000000'
RUNTIME_ENABLED=False
ARM='nine'
class Pending(RuntimeError):pass
def need(ok,msg):
 if not ok:raise Pending(msg)

def sha(b):return hashlib.sha256(b).hexdigest()

def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)

def dig(x):return sha(canonical(x).encode())

def pairs(items):
 d={}
 for k,v in items:need(k not in d,'duplicate JSON key');d[k]=v
 return d

def bad(_):raise Pending('invalid JSON constant')

def parse(s):return json.loads(s,object_pairs_hook=pairs,parse_constant=bad)

def read(f,h=None):
 b=Path(f).read_bytes();need(h is None or sha(b)==h,'artifact hash mismatch');return b

def put(f,x):
 b=(json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode();Path(f).open('xb').write(b);return sha(b)

def proc(pid):
 q=Path(f'/proc/{pid}/stat')
 try:s=q.read_text().rsplit(')',1)[1].split();return {'state':s[0],'parent':int(s[1]),'start':s[19]}
 except (FileNotFoundError,ProcessLookupError):return None

def load_pure(path,h,name):
 read(path,h);spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);return m


RS=load_pure(READINESS_SUPERVISOR,READINESS_SUPERVISOR_SHA,'r194_readiness_supervisor')
JG=load_pure(JOB_GATE,JOB_GATE_SHA,'r194_detached_job_gate')
PC=load_pure(ROOT/'prepost_bridge_contract_v1.py','0000000000000000000000000000000000000000000000000000000000000000','r194_conductor_PC')
PH=load_pure(ROOT/'prepost_host_controller_v3.py','0000000000000000000000000000000000000000000000000000000000000000','r194_conductor_PH')
from saya_app.services import owner_memory_native_host_strict_v1 as NS,owner_memory_native_settled_prefix_v1 as NP
def runtime_gate_issue():
 if RUNTIME_ENABLED is not True:return 'runtime_disabled'
 try: job_context()
 except BaseException as e:return 'paired_job_gate:'+type(e).__name__
 return None

def runtime_authorized():return runtime_gate_issue() is None

def job_context():
 need(sha(read(JOB_GATE))==JOB_GATE_SHA,'paired job gate changed');return JG.validate_current_job(expected_arm=ARM,require_isolated=True)

def load_runner():
 read(RUNNER,RUNNER_SHA);s=importlib.util.spec_from_file_location('host_lease_guarded_runner',RUNNER);m=importlib.util.module_from_spec(s);sys.modules[s.name]=m;s.loader.exec_module(m);return m

def digest_plan(bundle):return sha(read(bundle['plan']))

def verify_topology_telemetry(rows,proof,runner):
 phases=[r['phase'] for r in rows];need(all('sampling_error' not in r for r in rows),'sampling-error artifact')
 need(phases.count('pre-spawn-topology')==phases.count('final-topology')==phases.count('before-counters')==phases.count('after-counters')==phases.count('complete')==1,'topology phase cardinality')
 need(phases.index('before-counters')<phases.index('pre-spawn-topology')<phases.index('worker-start')<phases.index('after-counters')<phases.index('final-topology')<phases.index('complete'),'topology phase order')
 need(all(phases.count(k)>0 for k in ('pre','active','post')),'topology sample phases missing')
 before=None;previous=0.0
 for r in rows:
  phase=r['phase'];snapshots=[]
  if phase in ('pre-spawn-topology','final-topology'):snapshots=[r['topology']]
  elif phase in ('pre','active','post'):
   x=r['sample'];need(runner.topology.validate_sample(x),'recorded sample topology');snapshots=x['tts_off_verified']
  elif phase in ('before-counters','after-counters','closure-drain-counters'):
   snapshots=[r['topology_before'],r['topology_after']]
   if phase=='before-counters':before=r['counters']
   else:need(before is not None and runner.half.exact_counter_labels(before,r['counters'],prompt=proof['prompt_tokens'],completion=proof['completion_tokens']),'recorded exact counter labels')
  for x in snapshots:
   need(runner.topology.validate_snapshot(x) and previous<=x['start_monotonic']<=x['end_monotonic'],'topology artifact chronology');previous=x['end_monotonic']
 return True

def verify_native_guard_receipts(bundle,lease,guard_dir,meta,telemetry,runner):
 job=job_context();link_path=bundle['directory']/'job-link.json';link=parse(read(link_path).decode())
 expected_link={'schema':'r189-native-stage-job-link-v2',**job['row'],'admission_sha256':job['admission_sha256'],'batch_plan_sha256':job['admission']['plan_sha256'],'activation_sha256':job['activation_sha256'],'nonce':lease['nonce'],'stage':lease['stage'],'guard_plan_sha256':bundle['plan_sha'],'authorization':False}
 need(link==expected_link and lease['expires']<=job['activation_expires_at'],'current native guard link/horizon')
 binding={'job_link_sha256':sha(read(link_path)),'admission_sha256':job['admission_sha256'],'activation_sha256':job['activation_sha256'],'activation_expires_at':job['activation_expires_at']}
 gi=guard_dir/'guard-identity.json';g=parse(read(gi).decode());need(set(g)=={'schema','job_binding','guard','host_pid','host_start','nonce','lease_sha256','plan_sha256'} and g['schema']=='r189-native-owned-guard-identity-v1' and g['job_binding']==binding and g['host_pid']==os.getpid() and g['host_start']==bundle['host_start'] and g['nonce']==lease['nonce'] and g['lease_sha256']==dig(lease) and g['plan_sha256']==bundle['plan_sha'],'native guard identity receipt')
 x=g['guard'];need(set(x)=={'pid','ppid','pgrp','sid','start'} and x['ppid']==os.getpid() and x['pgrp']==x['sid']==x['pid'],'guard direct owned session')
 starts=[r for r in telemetry if r.get('phase')=='worker-start'];need(len(starts)==1,'native worker start count');w=starts[0]
 need(w['guard_identity_sha256']==sha(read(gi)) and w['job_link_sha256']==binding['job_link_sha256'] and w['activation_sha256']==binding['activation_sha256'] and w['parent']==x['pid'] and w['pgrp']==w['sid']==w['pid'] and w['wire_sha']==bundle['row']['sha256'],'guard/worker identity linkage')
 mp=guard_dir/(bundle['row']['id']+'.meta.json');tp=mp.with_suffix('.topology.json');tv=parse(read(tp).decode())
 need(set(tv)=={'schema','job_link_sha256','activation_sha256','nonce','wire_sha','pid','start','topology'} and tv['schema']=='r189-native-worker-prepost-topology-v2' and tv['job_link_sha256']==binding['job_link_sha256'] and tv['activation_sha256']==binding['activation_sha256'] and tv['nonce']==lease['nonce'] and tv['wire_sha']==bundle['row']['sha256'] and (tv['pid'],str(tv['start']))==(w['pid'],str(w['start'])) and meta['worker_topology_sha256']==sha(read(tp)) and runner.topology.validate_snapshot(tv['topology']),'native worker prePOST proof')
 need(sum(r.get('phase')=='worker-prepost-topology-verified' and r.get('sha')==meta['worker_topology_sha256'] for r in telemetry)==1,'worker topology telemetry link')
 exact_absent([{'pid':x['pid'],'start':str(x['start'])},{'pid':w['pid'],'start':str(w['start'])}])
 return True

def collect_artifact(bundle,prepared,lease,coverage_proof,*,write_manifest=True,require_live=True,validation_at=None):
 v=asdict(prepared);scope_sha=dig(coverage_proof);need(bundle['scope_sha']==scope_sha and sha(read(bundle['scope_path']))==scope_sha,'scope artifact changed');need(not bundle['static_only'],'static mock cannot produce observation');q=P/('run-'+bundle['stem']);need(q.is_dir() and not q.is_symlink(),'guard output missing');idx=q/'raw-index.json';x=parse(read(idx).decode());need(x['profile_sha']==PROFILE_SHA and x['plan_sha']==bundle['plan_sha'] and x['stop_reason'] is None and x['no_retry'] is True and len(x['complete'])==1,'strict guard incomplete');c=x['complete'][0];rid=bundle['row']['id'];need(c['id']==rid and c['request_sha256']==v['wire_sha256'] and c['classification']=='ordinary_positive_attribution_counter_window','guard request binding');raw=q/(rid+'.raw.sse');meta=q/(rid+'.meta.json');wire=q/(rid+'.request.json');read(raw,c['raw_sha256']);mm=parse(read(meta,c['meta_sha256']).decode());wb=read(wire,c['request_sha256']);need(wb==v['wire_json'].encode(),'raw wire mismatch');runner=load_runner();proof=runner.raw_proof(raw,mm,bundle['row'],wb,'budget',validation_at=validation_at);need(all(c[k]==a for k,a in proof.items()),'raw proof mismatch');tp=q/'telemetry.jsonl';t=[parse(z) for z in read(tp).decode().splitlines()];need(sum(z.get('phase')=='complete' and z.get('id')==rid and z.get('classification')==c['classification'] for z in t)==1,'guard completion telemetry missing');verify_native_guard_receipts(bundle,lease,q,mm,t,runner);verify_topology_telemetry(t,proof,runner);need(not require_live or time.time()<lease['expires'],'lease expired at harvest');manifest={'schema':'r197-native-host-strict-guard-artifact-v1','stage':lease['stage'],'job_sha256':bundle['job_sha256'],'owned_exit_sha256':sha(read(bundle['directory']/'owned-exit.json')),'readiness_link_sha256':sha(read(bundle['directory']/'readiness-link.json')),'scope_proof_sha256':scope_sha,'nonce':lease['nonce'],'lease_sha256':dig(lease),'plan_sha256':bundle['plan_sha'],'raw_index_sha256':sha(read(idx)),'raw_sse_sha256':c['raw_sha256'],'meta_sha256':c['meta_sha256'],'wire_sha256':c['request_sha256'],'telemetry_sha256':sha(read(tp)),'raw_sha256':sha(mm['content'].encode()),'prepost_request_sha256':sha(read(q/'prepost-request.json')),'prepost_grant_sha256':sha(read(q/'prepost-grant.json')),'prepost_sent_sha256':sha(read(q/'prepost-sent.json')),'prepost_host_confirm_sha256':sha(read(q/'prepost-host-confirm.json'))};need(digest_plan(bundle)==bundle['plan_sha'] and sha(read(bundle['scope_path']))==scope_sha,'plan/scope bytes changed');mp=bundle['directory']/'strict-artifact.json'
 if write_manifest:put(mp,manifest)
 else:need(parse(read(mp).decode())==manifest,'strict manifest changed')
 return mm['content'],dig(manifest),manifest['raw_sha256'],manifest

def live_workers(bundle):
 q=P/('run-'+bundle['stem'])/'telemetry.jsonl'
 if not q.exists():return []
 found=[]
 for l in q.read_text().splitlines():
  try:z=parse(l)
  except (ValueError,Pending):continue
  if z.get('phase')=='worker-start':
   a=strict_owned_proc(z['pid'])
   if a is not None and a['start']==z['start']:found.append({'pid':z['pid'],'state':a['state'],'start':a['start']})
 return found

async def cleanup(process,bundle):
 # Exact subprocess handle only; no service-wide or name-pattern kill.
 if process.returncode is None:
  try:process.terminate()
  except ProcessLookupError:pass
  try:await asyncio.wait_for(process.wait(),timeout=8)
  except asyncio.TimeoutError:
   try:process.kill()
   except ProcessLookupError:pass
   await asyncio.wait_for(process.wait(),timeout=3)
 end=time.monotonic()+2
 while live_workers(bundle) and time.monotonic()<end:await asyncio.sleep(.05)
 need(not live_workers(bundle),'owned worker still present; operator investigation required')

async def terminal_wait(task,seconds):
 # Only for owned spawn/reap after terminal failure. No stage/model continuation.
 end=time.monotonic()+seconds
 while not task.done():
  remain=end-time.monotonic();need(remain>0,'terminal cleanup deadline; operator verification required')
  try:await asyncio.wait_for(asyncio.shield(task),timeout=remain)
  except asyncio.CancelledError:continue
 return task.result()

def strict_owned_proc(pid,*,root=Path('/proc')):
 # ENOENT alone is not enough if the numeric PID directory still exists.
 # Permission, malformed stat, unknown group/session or any other I/O failure
 # cannot be represented as absence, even for otherwise unrelated scan rows.
 need(type(pid) is int and pid>0,'invalid proc PID')
 d=root/str(pid);q=d/'stat'
 try:raw=q.read_bytes()
 except FileNotFoundError:
  try:d.stat()
  except FileNotFoundError:return None
  raise Pending('proc stat missing for existing PID')
 try:
  left,right=raw.rsplit(b')',1);prefix=str(pid).encode()+b' ('
  need(left.startswith(prefix) and right.startswith(b' '),'proc stat identity malformed')
  fields=right.split();need(len(fields)>=20 and len(fields[0])==1 and fields[0].isalpha(),'proc stat state malformed')
  need(all(fields[i].isdigit() for i in (1,2,3,19)),'proc stat ownership malformed')
  return {'pid':pid,'start':fields[19].decode('ascii'),'ppid':int(fields[1]),'pgrp':int(fields[2]),'sid':int(fields[3]),'state':fields[0].decode('ascii')}
 except (ValueError,IndexError,UnicodeError) as e:raise Pending('proc stat unreadable') from e

def exact_absent(identities,*,root=Path('/proc')):
 # Exact positive PID/start identity and full group/session scan; fail closed
 # for any existing numeric process whose state cannot be authenticated.
 for a in identities:
  need(type(a) is dict and set(a)=={'pid','start'} and type(a['pid']) is int and a['pid']>0 and type(a['start']) is str and a['start'].isdigit(),'owned identity malformed')
  now=strict_owned_proc(a['pid'],root=root);need(now is None or now['start']!=a['start'],'owned process still present')
 groups={a['pid'] for a in identities}
 for f in root.iterdir():
  if f.name.isdigit():
   z=strict_owned_proc(int(f.name),root=root)
   if z is not None:need(z['pgrp'] not in groups and z['sid'] not in groups,'owned process group or session still present')
 return True

def owned_exit_proof(bundle,guard,ready):
 run=P/('run-'+bundle['stem']);gi=parse(read(run/'guard-identity.json').decode());need(all(gi['guard'][k]==guard[k] for k in ('pid','ppid','pgrp','sid','start')),'guard receipt differs from observed direct process');q=run/'telemetry.jsonl';workers=[]
 for line in read(q).decode().splitlines():
  z=parse(line)
  if z.get('phase')=='worker-start':workers.append({'pid':z['pid'],'start':str(z['start'])})
 need(len(workers)==1 and len({w['pid'] for w in workers})==1,'exact owned model worker identity')
 rp=parse(read(Path(ready['parent_path'])).decode());rc=rp['child'];need(rp['child_exit']==0 and rp['child_group_empty'] is True,'readiness cleanup unavailable')
 g={'pid':guard['pid'],'start':str(guard['start'])};r={'pid':rc['pid'],'start':str(rc['start'])}
 need(len({g['pid'],r['pid'],workers[0]['pid']})==3,'owned process identity collision')
 exact_absent([g,r,*workers])
 return {'guard_process':g,'worker_identities':workers,'readiness_child':r,'guard_exit':0,'all_owned_groups_absent':True,'authorization':False}


def prepare_artifacts(prepared,lease,coverage_proof,review_context,*,source_deadline,activation_deadline):
 need(runtime_authorized(),'native conductor hard disabled')
 r=load_runner();v=asdict(prepared);job=job_context()
 need(prepared.stage in NS.STAGES and lease['stage']==prepared.stage and source_deadline>=lease['expires'] and activation_deadline==job['activation_expires_at'],'full stage root/source deadline')
 rows=parse(read(INPUT,INPUT_SHA).decode())['cases'];need(len(rows)==1 and rows[0]['case_id']==job['row']['case_id'] and rows[0]['source_sha256']==job['row']['source_sha256'],'frozen I input')
 current=NS.SP.G.VerifiedSource(**review_context['current']);binding=NS.SP.B.BackgroundBinding(**review_context['binding']);ident=NP.identity(current,binding,review_context['job_sha256'],source_deadline);prefix=NP.replay_shape_only(review_context['records'],current,binding,ident,now=time.time());need(prefix['pending'] is None and prefix['trace']==review_context['trace'],'settled prefix shape');rec=r.GC.verify(v,lease,current,binding,prefix['prior'],prefix['trace'],now=time.time(),deadline=min(source_deadline,activation_deadline))
 need(rec['authorization'] is False and rec['native_settlement'] is False and rec['write_authorized'] is False,'I-only reconstructed guard')
 meta=parse(v['metadata_json']);host=proc(os.getpid());need(host is not None,'host identity')
 stem='r197n-'+lease['nonce'][:28];d=STAGE_DIR/stem;d.mkdir(mode=0o700,exist_ok=False)
 def pin_json(name,obj):
  p=d/name
  with p.open('xb') as f:f.write(canonical(obj).encode());f.flush();os.fsync(f.fileno())
  return p,sha(read(p))
 pp,p_sha=pin_json('prepared.json',v);sp,s_sha=pin_json('scope-proof.json',coverage_proof);cp,c_sha=pin_json('review-context.json',review_context)
 wire=d/'wire.json'
 with wire.open('xb') as f:f.write(v['wire_json'].encode());f.flush();os.fsync(f.fileno())
 need(sha(read(wire))==v['wire_sha256'],'frozen actual wire')
 bp=d/'binding.json';bh=put(bp,{'schema':'r197-native-host-strict-binding-v1','stage':prepared.stage,'case_id':meta['case_id'],'source_sha256':v['source_sha256'],'candidate_sha256':v['candidate_sha256'],'trace_sha256':v['trace_sha256'],'template_sha256':v['template_sha256'],'grant_binding_sha256':v['stable_binding_sha256'],'execution_policy':'host_owned_lease_only','lease':lease,'host_pid':os.getpid(),'host_start':host['start'],'prepared_sha256':p_sha,'scope_sha256':s_sha,'context_sha256':c_sha,'source_deadline':source_deadline,'activation_deadline':activation_deadline})
 row={'id':stem,'wire':str(wire.relative_to(P)),'sha256':v['wire_sha256'],'kind':'dynamic','lane':prepared.stage,'allowed_ids':meta['allowed_ids'],'candidate_ids':meta['candidate_ids'],'expected_prompt_tokens':None,'binding':str(bp.relative_to(P)),'binding_sha256':bh}
 plan=d/'plan.json';ph=put(plan,{'schema':'r197-native-host-strict-wire-plan-v1','cases':[row]})
 cmd=[sys.executable,'-B',str(RUNNER),'--profile',str(PROFILE),'--profile-sha',PROFILE_SHA,'--wire-plan',str(plan),'--plan-sha',ph,'--run-name',stem,'--batch-seconds','90','--execute']
 return {'directory':d,'row':row,'plan':plan,'plan_sha':ph,'cmd':cmd,'stem':stem,'host_start':host['start'],'lease_sha':dig(lease),'static_only':False,'scope_sha':s_sha,'scope_path':sp,'job_sha256':review_context['job_sha256']}

class NativeGuardExecutor:
 def __init__(self):
  self._attempted=set();self._terminal=False;self._supervisor=RS.Supervisor();self._ready=None;self._last_ready=None;self._job_dir=None;self._pending=None;self._records=[];self._entries={};self._identity=None
 def current_activation_horizon(self):
  need(runtime_authorized(),'native root activation not current');job=job_context();return job['activation_expires_at']

 @property
 def last_readiness_proof(self):
  return None if self._last_ready is None else parse(canonical(self._last_ready))

 def _verify_readiness_files(self,receipt):
  child=Path(receipt['child_path']);parent=Path(receipt['parent_path'])
  need(child.is_absolute() and child.parent==self._job_dir and parent.parent==self._job_dir and child.name.startswith('readiness-child-') and parent.name==child.name.replace('readiness-child-','readiness-parent-') and not child.is_symlink() and not parent.is_symlink(),'readiness proof paths')
  need(sha(read(child))==receipt['child_sha256'] and sha(read(parent))==receipt['parent_sha256'],'readiness proof hash changed')
  c=parse(read(child).decode());p=parse(read(parent).decode())
  need(c['success'] is True and p['success'] is True and c['source_free'] is True and p['source_free'] is True and c['model_request'] is False and p['model_request'] is False and c['authorization'] is False and p['authorization'] is False and p['child_proof_sha256']==receipt['child_sha256'] and p['child_exit']==0 and p['child_group_empty'] is True and p['child_script_sha256']==RS.CHILD_SHA,'readiness proof authority/exit mismatch')
  job=job_context();host=JG.proc(os.getpid());a=job['admission'];expected_job={'row':job['row'],'admission_sha256':job['admission_sha256'],'plan_sha256':a['plan_sha256'],'activation_sha256':job['activation_sha256'],'activation_expires_at':job['activation_expires_at'],'coordinator_pid':a['parent_pid'],'coordinator_start':a['parent_start'],'host_pid':host['pid'],'host_start':host['start'],'source_free':True,'authorization':False}
  need(c['job_binding']==p['job_binding']==expected_job,'readiness current job binding changed')
  need(receipt['source_free'] is True and receipt['model_request'] is False and receipt['authorization'] is False,'readiness local authority mismatch')
  return True

 async def readiness(self,*,remaining_seconds):
  # No direct parent networking. Fixed source-free GET child only.
  if self._terminal or not RUNTIME_ENABLED:return False
  need(runtime_authorized(),'prelease_runtime_gate:'+str(runtime_gate_issue()))
  need(self._ready is None,'unconsumed prior readiness proof')
  try:
   need(sha(read(READINESS_SUPERVISOR))==READINESS_SUPERVISOR_SHA,'readiness supervisor changed')
   job=job_context();root=Path(job['out']);need(self._job_dir is None or self._job_dir==root,'paired job path changed');self._job_dir=root
   remaining=min(remaining_seconds,job['activation_expires_at']-time.time());need(remaining>0,'native source/root horizon expired');need(await self._supervisor.readiness(remaining_seconds=remaining) is True,'isolated GET-only readiness unavailable')
   x=self._supervisor.last_proof;need(type(x) is dict and set(x)=={'path','sha256'},'readiness supervisor proof missing')
   child=Path(x['path']);parent=child.with_name(child.name.replace('readiness-child-','readiness-parent-'))
   ready={'child_path':str(child),'child_sha256':x['sha256'],'parent_path':str(parent),'parent_sha256':sha(read(parent)),'ready_at':time.time(),'ready_monotonic':time.monotonic(),'source_free':True,'model_request':False,'authorization':False}
   self._verify_readiness_files(ready);self._ready=ready;self._last_ready=parse(canonical(ready));return True
  except BaseException:
   self._terminal=True;self._ready=None;raise

 def _consume_readiness(self,lease):
  ready=self._ready;self._ready=None
  try:
   need(type(ready) is dict and ready['ready_at']<=lease['issued']<=time.time() and 0<=time.monotonic()-ready['ready_monotonic']<=15,'fresh one-use readiness proof missing or expired')
   self._verify_readiness_files(ready);return ready
  except BaseException:self._terminal=True;raise


 async def execute(self,prepared,lease,mark_running,settle,*,coverage_proof,current,binding,trace,source_deadline,activation_deadline,live_check,reserve_send):
  need(not self._terminal and self._pending is None and len(self._records)<len(NS.STAGES) and prepared.stage==NS.STAGES[len(self._records)] and lease['nonce'] not in self._attempted,'one attempt per ordered stage')
  self._attempted.add(lease['nonce']);process=None;spawn=None;bundle=None;d=None;wait_task=None
  try:
   need(runtime_authorized(),'observation conductor hard disabled')
   need(inspect.iscoroutinefunction(mark_running) and inspect.iscoroutinefunction(live_check) and inspect.iscoroutinefunction(reserve_send) and inspect.iscoroutinefunction(settle),'actual host callbacks required')
   need(type(prepared) is NS.FullStrictPrepared and prepared.protocol==NS.MODE and prepared.runtime_enabled is False,'exact native type')
   job=job_context();need(self._job_dir==Path(job['out']) and job['row']['source_sha256']==prepared.source_sha256 and job['row']['case_id']==parse(prepared.metadata_json)['case_id'] and activation_deadline==job['activation_expires_at'] and lease['expires']<=min(source_deadline,activation_deadline),'isolated current source/activation')
   job_sha=NS.E.dig({'row':job['row'],'admission_sha256':job['admission_sha256'],'activation_sha256':job['activation_sha256'],'batch_plan_sha256':job['admission']['plan_sha256']})
   ident=NP.identity(current,binding,job_sha,source_deadline);need(self._identity is None or self._identity==ident,'native job/source/deadline changed')
   self._identity=ident
   for record in self._records:
    entry=self._entries[record['lease']['nonce']];self.assert_artifact(entry['prepared_obj'],record['lease'],record['raw'],record['plan_sha'],record['artifact_sha'],record['raw_sha'],require_settled=True)
   prefix=NP.replay_shape_only(self._records,current,binding,ident,now=time.time())
   need(prefix['pending'] is None and prefix['trace']==trace and NS.prepare(prepared.stage,current,binding,prefix['prior'],prefix['trace'])==prepared,'actual settled prefix and prepared')
   packet=NS.SP.SourceScopeScalarAutoProvider(NS.denied).build_typed_proposal(current,binding,NS.E.native_scope(current,binding)[0],NS.E.canon(prefix['prior']['QUALIFY'])) if prepared.stage=='QUALIFY_SUPPORT' and not NS.is_recent(prefix['prior'],NS.E.native_scope(current,binding)[0]) else None
   review_context={'current':asdict(current),'binding':asdict(binding),'job_sha256':job_sha,'records':parse(canonical(self._records)),'trace':prefix['trace'],'typed_packet':packet}
   ready=self._consume_readiness(lease)
   bundle=prepare_artifacts(prepared,lease,coverage_proof,review_context,source_deadline=source_deadline,activation_deadline=activation_deadline);d=bundle['directory']
   job_link={'schema':'r189-native-stage-job-link-v2',**job['row'],'admission_sha256':job['admission_sha256'],'batch_plan_sha256':job['admission']['plan_sha256'],'activation_sha256':job['activation_sha256'],'nonce':lease['nonce'],'stage':prepared.stage,'guard_plan_sha256':bundle['plan_sha'],'authorization':False}
   job_link_sha=put(d/'job-link.json',job_link);need(parse(read(d/'job-link.json').decode())==job_link,'job link changed')
   link={'schema':'native-stage-readiness-link-v1','nonce':lease['nonce'],'lease_sha256':dig(lease),'plan_sha256':bundle['plan_sha'],'readiness':ready,'authorization':False}
   link_sha=put(d/'readiness-link.json',link);need(parse(read(d/'readiness-link.json').decode())==link,'readiness link changed')
   need(await mark_running(lease,bundle['plan_sha']) is True,'native mark running denied')
   need(await live_check() is True and runtime_authorized() and time.time()<lease['expires'],'pre-spawn grant revoked/expired')
   put(d/'host-start.json',{'schema':'host-start-receipt-v1','nonce':lease['nonce'],'plan_sha256':bundle['plan_sha'],'lease_sha256':bundle['lease_sha'],'host_pid':os.getpid(),'host_start':bundle['host_start'],'status':'running'})
   with (d/'guard.log').open('xb') as fh:
    need(await live_check() is True and time.time()<lease['expires'],'last pre-spawn permission')
    spawn=asyncio.create_task(asyncio.create_subprocess_exec(*bundle['cmd'],cwd=str(P),stdout=fh,stderr=asyncio.subprocess.STDOUT,start_new_session=True,env={'HOME':job['home'],'PATH':'/usr/bin:/bin','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','TZ':'Asia/Shanghai',JG.NONCE_ENV:job['admission']['job_nonce'],JG.ACTIVATION_ENV:job['activation_sha256']}))
    process=await asyncio.shield(spawn);guard_identity=JG.proc(process.pid);need(guard_identity is not None and guard_identity['ppid']==os.getpid() and guard_identity['pgrp']==process.pid and guard_identity['sid']==process.pid,'owned direct guard')
    wait_task=asyncio.create_task(process.wait());prepost_done=False;run=P/('run-'+bundle['stem'])
    while not wait_task.done():
     remain=lease['expires']-time.time();need(remain>0 and await live_check() is True and runtime_authorized(),'active grant revoked/expired')
     reqpath=run/'prepost-request.json'
     if reqpath.is_file() and not prepost_done:
      # Request is written after exact worker topology; wait for owned worker start telemetry.
      tele=run/'telemetry.jsonl'
      starts=[x for x in [parse(z) for z in read(tele).decode().splitlines()] if x.get('phase')=='worker-start'] if tele.is_file() else []
      if starts:
       need(len(starts)==1,'prepost one worker');w=starts[0];wp=strict_owned_proc(w['pid'])
       need(wp is not None and wp['start']==str(w['start']) and wp['ppid']==guard_identity['pid'] and wp['pgrp']==wp['sid']==wp['pid'],'prepost current exact child')
       expect={'protocol':PC.PROTOCOL,'nonce':lease['nonce'],'wire_sha':prepared.wire_sha256,'lease_sha':dig(lease),'plan_sha':bundle['plan_sha'],'activation_sha':job['activation_sha256'],'source_sha':prepared.source_sha256,'guard_pid':guard_identity['pid'],'guard_start':str(guard_identity['start']),'worker_pid':wp['pid'],'worker_start':wp['start']}
       need(await PH.locked_bridge(PC,directory=run,expected=expect,wire=prepared.wire_json.encode(),lease_expires=lease['expires'],authorize_under_lock=reserve_send),'prepost host grant/ack missing')
       prepost_done=True
     try:await asyncio.wait_for(asyncio.shield(wait_task),timeout=min(.025 if not prepost_done else .25,remain))
     except asyncio.TimeoutError:pass
    need(prepost_done and wait_task.result()==0 and not live_workers(bundle),'guard/prepost unavailable or owned worker remains')
   need(await live_check() is True and time.time()<lease['expires'],'post-return grant revoked/expired')
   owned=owned_exit_proof(bundle,guard_identity,ready);owned_sha=put(d/'owned-exit.json',owned);need(parse(read(d/'owned-exit.json').decode())==owned,'owned exit proof changed')
   raw,ah,rh,manifest=collect_artifact(bundle,prepared,lease,coverage_proof)
   self._pending={'prepared':asdict(prepared),'prepared_obj':prepared,'lease':parse(canonical(lease)),'raw':raw,'plan_sha':bundle['plan_sha'],'artifact_sha':ah,'raw_sha':rh,'scope':parse(canonical(coverage_proof)),'bundle':bundle,'link':link,'link_sha':link_sha,'job_link':job_link,'job_link_sha':job_link_sha,'owned_exit':owned,'owned_exit_sha':owned_sha,'manifest':manifest}
   need(await live_check() is True and time.time()<lease['expires'],'post-harvest grant revoked/expired')
   native=await settle(lease,bundle['plan_sha'],ah,rh)
   expected={'nonce':lease['nonce'],'lease_sha256':dig(lease),'plan_sha256':bundle['plan_sha'],'artifact_sha256':ah,'raw_sha256':rh,'native_settlement':True,'write_authorized':False}
   need(type(native) is dict and set(native)==set(expected)|{'settled_at'} and all(native[k]==v for k,v in expected.items()) and native['native_settlement'] is True and native['write_authorized'] is False and NS.E.finite(native['settled_at']) and lease['issued']<=native['settled_at']<=time.time()<lease['expires'],'native host settle callback denied or changed')
   entry=self._pending;need(entry is not None,'pending actual record lost')
   record={'lease':parse(canonical(lease)),'plan_sha':bundle['plan_sha'],'artifact_sha':ah,'raw_sha':rh,'settled_at':native['settled_at'],'raw':raw,'wire_json':prepared.wire_json,'artifact_manifest':manifest,'prepared':asdict(prepared)}
   previous=NP.seed(ident) if not self._records else NS.E.dig(self._records[-1]['settlement'])
   record['settlement']=NP.expected_settlement(ident,record,previous)
   host_settle_sha=put(d/'native-settle-callback.json',native);settled_sha=put(d/'settled.json',record['settlement'])
   entry.update(record=record,host_settle_sha=host_settle_sha,settled_sha=settled_sha,settled=True)
   self._entries[lease['nonce']]=entry;self._records.append(record);self._pending=None
   self.assert_artifact(prepared,lease,raw,bundle['plan_sha'],ah,rh,require_settled=True)
   return raw
  except BaseException as e:
   self._terminal=True;self._pending=None
   try:
    if process is None and spawn is not None:process=await terminal_wait(spawn,3)
    if process is not None and bundle is not None:await terminal_wait(asyncio.create_task(cleanup(process,bundle)),14)
   finally:
    if d is not None and not (d/'pending.json').exists():put(d/'pending.json',{'nonce':lease['nonce'],'status':'pending','reason':type(e).__name__,'authority':'none','no_retry':True})
   raise
 def assert_pending_settlement(self,prepared,lease,plan_sha,artifact_sha,raw_sha):
  need(not self._terminal and self._pending is not None,'no pending actual guarded record')
  rec=self._pending
  return self.assert_artifact(prepared,lease,rec['raw'],plan_sha,artifact_sha,raw_sha,require_settled=False)
 def assert_artifact(self,prepared,lease,raw,plan_sha,artifact_sha,raw_sha,*,require_settled=False):
  need(not self._terminal and runtime_authorized(),'terminal executor or inactive root')
  rec=self._entries.get(lease['nonce']) if require_settled else self._pending
  need(type(rec) is dict and (not require_settled or rec.get('settled') is True),'actual guarded record missing')
  need(rec['prepared']==asdict(prepared) and rec['lease']==lease and rec['raw']==raw and rec['plan_sha']==plan_sha and rec['artifact_sha']==artifact_sha and rec['raw_sha']==raw_sha,'actual record identity mismatch')
  job=job_context();jp=rec['bundle']['directory']/'job-link.json'
  need(sha(read(jp))==rec['job_link_sha'] and parse(read(jp).decode())==rec['job_link'] and job['admission_sha256']==rec['job_link']['admission_sha256'] and job['activation_sha256']==rec['job_link']['activation_sha256'] and job['admission']['plan_sha256']==rec['job_link']['batch_plan_sha256'] and all(job['row'][k]==rec['job_link'][k] for k in job['row']),'actual current job link changed')
  lp=rec['bundle']['directory']/'readiness-link.json'
  need(sha(read(lp))==rec['link_sha'] and parse(read(lp).decode())==rec['link'],'readiness link changed')
  self._verify_readiness_files(rec['link']['readiness'])
  at=rec['record']['settled_at'] if require_settled else None
  observed,ah,rh,manifest=collect_artifact(rec['bundle'],prepared,lease,rec['scope'],write_manifest=False,require_live=not require_settled,validation_at=at)
  need((observed,ah,rh)==(raw,artifact_sha,raw_sha) and manifest==rec['manifest'] and not live_workers(rec['bundle']),'actual artifact revalidation failed')
  ex=rec['bundle']['directory']/'owned-exit.json';need(sha(read(ex))==rec['owned_exit_sha'] and parse(read(ex).decode())==rec['owned_exit'],'owned exit changed')
  ids=[rec['owned_exit']['guard_process'],rec['owned_exit']['readiness_child'],*rec['owned_exit']['worker_identities']];need(exact_absent(ids),'owned process still present')
  if require_settled:
   d=rec['bundle']['directory'];record=rec['record']
   need(sha(read(d/'settled.json'))==rec['settled_sha'] and parse(read(d/'settled.json').decode())==record['settlement'],'native settlement changed')
   cb=read(d/'native-settle-callback.json',rec['host_settle_sha']);want={'nonce':lease['nonce'],'lease_sha256':dig(lease),'plan_sha256':plan_sha,'artifact_sha256':artifact_sha,'raw_sha256':raw_sha,'native_settlement':True,'write_authorized':False,'settled_at':record['settled_at']}
   need(parse(cb.decode())==want,'native host settle callback changed')
  else:need(time.time()<lease['expires'],'pending settlement deadline')
  return manifest
 def verified_records(self,current,binding,*,require_full=False):
  need(runtime_authorized() and not self._terminal and self._pending is None and self._identity is not None,'native root or record unavailable')
  for record in self._records:
   rec=self._entries[record['lease']['nonce']];self.assert_artifact(rec['prepared_obj'],record['lease'],record['raw'],record['plan_sha'],record['artifact_sha'],record['raw_sha'],require_settled=True)
  state=NP.replay_shape_only(self._records,current,binding,self._identity,now=time.time())
  if require_full:need(state['eligible_shape_only'] and len(self._records)==len(NS.STAGES),'not eligible complete actual chain')
  return parse(canonical(self._records)),state
