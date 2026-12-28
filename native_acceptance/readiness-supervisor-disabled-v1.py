"""Parent-side source-free readiness supervisor. No parent network and no model execution."""
import asyncio,hashlib,importlib.util,json,math,os,pathlib,signal,sys,time
P=pathlib.Path(__file__).resolve().parent
CHILD=P/'readiness-child-disabled-v1.py';CHILD_SHA='0000000000000000000000000000000000000000000000000000000000000000'
READINESS_RUNTIME_ENABLED=False
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def load():
 need(sha(CHILD)==CHILD_SHA,'readiness child changed');sp=importlib.util.spec_from_file_location('r177c_getonly_child_contract',CHILD);m=importlib.util.module_from_spec(sp);sys.modules[sp.name]=m;sp.loader.exec_module(m);return m
C=load()
def exact_parent_gate():
 need(READINESS_RUNTIME_ENABLED is True and C.READINESS_RUNTIME_ENABLED is True,'r189 readiness supervisor disabled')
 need(sha(C.JOB_GATE)==C.JOB_GATE_SHA,'job gate pin changed')
 g=C.JG;job=g.validate_current_job(expected_arm='nine',require_isolated=True);p=g.proc(os.getpid());need(p is not None,'exact native parent identity')
 return pathlib.Path(job['out']),C.job_binding(job,p['pid'],p['start'])
def parse_exact(path):
 b=path.read_bytes();x=json.loads(b);need(b==(C.canon(x)+'\n').encode(),'noncanonical child proof');return x
def verify_counter_observations(x):
 rows=x['counter_observations'];samples=x['samples'];need(type(rows) is list and len(rows)==len(samples)+2 and rows[0]['kind']=='initial' and rows[-1]['kind']=='final' and all(q['kind']=='sample' for q in rows[1:-1]),'exact counter observation sequence')
 prev=x['started_monotonic'];before=x['counters_before']
 for i,q in enumerate(rows):
  need(set(q)=={'kind','topology_before','topology_after','counters'} and q['counters']==before,'counter window changed')
  a,b=q['topology_before'],q['topology_after'];need(C.topology.validate_snapshot(a) and C.topology.validate_snapshot(b) and prev<=a['start_monotonic']<=a['end_monotonic']<=b['start_monotonic']<=b['end_monotonic']<=x['finished_monotonic'],'counter topology chronology')
  if 1<=i<=len(samples):
   z=samples[i-1];sa,sb=z['tts_off_verified'];need(C.topology.validate_sample(z) and prev<=sa['start_monotonic']<=sa['end_monotonic']<=sb['start_monotonic']<=sb['end_monotonic']<=z['observed_monotonic']<=a['start_monotonic'],'sample/counter topology chronology')
  prev=b['end_monotonic']
 need(rows[0]['topology_before']==x['topology_open'] and rows[0]['topology_after']==x['topology_after_before_counters'] and rows[-1]['topology_after']==x['topology_final'] and rows[-1]['counters']==x['counters_after'],'counter boundary receipts changed')
 return True
def verify_proof(x,parent,child,prior_sha,prior_baseline,budget,deadline,job):
 need(x['schema']=='r189-native-readonly-readiness-child-v2' and x['job_binding']==job and job['source_free'] is True and job['authorization'] is False and x['parent']=={'pid':parent['pid'],'start':parent['start']} and (x['child']['pid'],x['child']['start'],x['child']['ppid'],x['child']['pgrp'],x['child']['sid'])==(child['pid'],child['start'],parent['pid'],child['pid'],child['pid']),'exact child proof identity')
 need(x['runner_sha256']==C.RUNNER_SHA and x['profile_sha256']==C.PROFILE_SHA and x['prior_sha256']==prior_sha and x['source_free'] is True and x['model_request'] is False and x['authorization'] is False and x['success'] is True,'readiness proof flags/pins')
 need(type(budget) in (int,float) and 0<budget<=90 and x['budget_seconds']==budget and x['deadline_monotonic']==deadline and deadline-budget<=x['started_monotonic']<x['finished_monotonic']<=deadline,'readiness bounded deadline proof')
 calls=x['transport_calls'];need(type(calls) is list and bool(calls) and all(set(v)=={'method','port','path','status','bytes'} and v['method']=='GET' and (v['port'],v['path']) in C.ALLOWED and v['status']==200 and type(v['bytes']) is int and 0<v['bytes']<=4*1024*1024 for v in calls),'GET-only transcript')
 need({(v['port'],v['path']) for v in calls}==C.ALLOWED,'missing read-only endpoint evidence')
 need(all(C.topology.validate_snapshot(x[k]) for k in ('topology_open','topology_after_before_counters','topology_final')),'readiness explicit topology receipts');need(x['topology_open']['end_monotonic']<=x['topology_after_before_counters']['start_monotonic']<=x['topology_final']['start_monotonic'] and x['topology_final']['end_monotonic']<=x['finished_monotonic'],'readiness topology chronology');need(verify_counter_observations(x),'counter observation unavailable');r=C.load_runner();cb=x['counters_before'];ca=x['counters_after'];need(cb==ca and r.counter_projection(cb)==r.counter_projection(ca),'counter changed or unknown')
 base=prior_baseline;streak=0;previous=None;previous_cold=None
 for z in x['samples']:
  at=z['observed_monotonic'];need(type(at) in (int,float) and x['started_monotonic']<=at<=x['finished_monotonic'] and (previous is None or at-previous>=(1.0 if previous_cold else 3.0)),'independent readiness sample timing');previous=at
  base,cold=C.readiness_row(z,base);previous_cold=cold;streak=streak+1 if cold else 0
 need(streak>=2 and C.canon(base)==C.canon(x['baseline']),'two cold samples or baseline missing')
 return base
async def terminal_wait(task,seconds):
 end=time.monotonic()+seconds
 while not task.done():
  remain=end-time.monotonic();need(remain>0,'readiness child cleanup deadline')
  try:await asyncio.wait_for(asyncio.shield(task),timeout=remain)
  except asyncio.CancelledError:continue
 return task.result()
def group_members(pgid):
 return [x for f in pathlib.Path('/proc').iterdir() if f.name.isdigit() and (x:=C.proc(int(f.name))) and (x['pgrp']==pgid or x['sid']==pgid)]
async def reap_child(process,identity):
 # Only exact owned direct child, unique process group created by this parent.
 if process.returncode is None:
  now=C.proc(process.pid);need(now is not None and now['ppid']==os.getpid() and now['start']==identity['start'] and now['pgrp']==process.pid and now['sid']==process.pid,'readiness child identity changed')
  try:os.killpg(process.pid,signal.SIGTERM)
  except ProcessLookupError:pass
  try:await asyncio.wait_for(process.wait(),timeout=3)
  except asyncio.TimeoutError:
   now=C.proc(process.pid);need(now is not None and now['start']==identity['start'] and now['ppid']==os.getpid() and now['pgrp']==process.pid and now['sid']==process.pid,'readiness cleanup identity changed');os.killpg(process.pid,signal.SIGKILL);await asyncio.wait_for(process.wait(),timeout=2)
 need(process.returncode is not None and not group_members(process.pid),'readiness child/group not reaped')
def minimal_child_env(root,job):
 nonce=os.environ.get(C.JG.NONCE_ENV);activation=os.environ.get(C.JG.ACTIVATION_ENV)
 need(C.JG.hx(nonce,32) and C.JG.hx(activation,64) and activation==job['activation_sha256'],'minimal readiness admission environment')
 return {'HOME':str(root/'fixture'),'PATH':'/usr/bin:/bin','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','TZ':'Asia/Shanghai',C.JG.NONCE_ENV:nonce,C.JG.ACTIVATION_ENV:activation}
def bounded_activation_remaining(remaining_seconds,job,wall_now):
 need(type(remaining_seconds) in (int,float) and math.isfinite(remaining_seconds) and 17<=remaining_seconds<=900 and type(wall_now) in (int,float) and math.isfinite(wall_now),'invalid original source horizon')
 expiry=job['activation_expires_at'];need(type(expiry) in (int,float) and math.isfinite(expiry) and expiry>wall_now,'root activation expired')
 return min(remaining_seconds,expiry-wall_now)
def calculate_budget(remaining_seconds,now):
 # Numeric remaining horizon is supplied by trusted live host after fresh
 # source authorization. No receipt, source, or permission sent to child.
 need(type(remaining_seconds) in (int,float) and math.isfinite(remaining_seconds) and type(now) in (int,float) and math.isfinite(now) and 17<=remaining_seconds<=900,'insufficient original horizon')
 budget=min(90.0,remaining_seconds-12.0);need(budget>=5,'insufficient child+cleanup budget')
 return budget,now+budget,now+remaining_seconds

class Supervisor:
 def __init__(self):self._prior=None;self._prior_sha=None;self._base=None;self._seq=0;self._terminal=False;self._running=False;self.last_proof=None
 def prior_pin(self):
  if self._prior is not None:
   try:need(sha(self._prior)==self._prior_sha,'previous readiness proof changed')
   except BaseException:self._terminal=True;raise
  return self._prior_sha
 def persist_summary(self,summary,record,*,accepted=None):
  # Publish prior only after exclusive summary write and exact readback.
  try:
   C.write(summary,record);need(parse_exact(summary)==record,'readiness parent receipt readback mismatch')
   if accepted is not None:
    out,base,pin=accepted;need(sha(out)==pin,'readiness child proof changed before publish')
    self._base=base;self._prior=out;self._prior_sha=pin;self.last_proof={'path':str(out),'sha256':pin}
  except BaseException:self._terminal=True;raise
 async def readiness(self,*,remaining_seconds):
  need(not self._terminal and not self._running,'readiness terminal/concurrent');self.last_proof=None
  try:
   root,job=exact_parent_gate();need(sha(CHILD)==CHILD_SHA,'child pin changed');budget,deadline,source_end=calculate_budget(bounded_activation_remaining(remaining_seconds,job,time.time()),time.monotonic());prior_sha=self.prior_pin()
  except BaseException:self._terminal=True;raise
  self._running=True;self._seq+=1
  out=root/('readiness-child-%03d.json'%self._seq);log=root/('readiness-child-%03d.log'%self._seq);summary=root/('readiness-parent-%03d.json'%self._seq)
  try:
   need(not any(x.exists() or x.is_symlink() for x in (out,log,summary)),'readiness proof path exists')
   parent=C.proc(os.getpid());need(parent is not None and (parent['pid'],parent['start'])==(job['host_pid'],job['host_start']),'parent identity missing or changed');child_env=minimal_child_env(root,job)
   cmd=[sys.executable,'-B',str(CHILD),'--parent-pid',str(parent['pid']),'--parent-start',parent['start'],'--output',str(out),'--deadline-monotonic',str(deadline),'--budget-seconds',str(budget)]
   if self._prior is not None:cmd+=['--prior',str(self._prior),'--prior-sha',prior_sha]
  except BaseException:self._terminal=True;self._running=False;raise
  proc=None;child=None;spawn=None;reason=None;success=False;accepted=None
  try:
   with log.open('xb') as fh:
    spawn=asyncio.create_task(asyncio.create_subprocess_exec(*cmd,stdout=fh,stderr=asyncio.subprocess.STDOUT,start_new_session=True,env=child_env,cwd=str(root/'fixture/app/source')));proc=await asyncio.shield(spawn)
    child=C.proc(proc.pid);need(child is not None and child['ppid']==parent['pid'] and child['pgrp']==proc.pid and child['sid']==proc.pid,'owned readiness child identity')
    remain=min(deadline+3,source_end-7)-time.monotonic();need(remain>0,'bounded readiness wait unavailable');await asyncio.wait_for(proc.wait(),timeout=remain)
   need(proc.returncode==0 and not group_members(proc.pid),'readiness child exit/group failure')
   need(out.is_file() and not out.is_symlink(),'readiness child proof unavailable')
   x=parse_exact(out);base=verify_proof(x,parent,child,prior_sha,self._base,budget,deadline,job);need(time.monotonic()<source_end and exact_parent_gate()==(root,job),'original source horizon/job changed after readiness')
   accepted=(out,base,sha(out));success=True;reason='verified child exit and two cold primary idle/counter/TTS-absence proofs';return True
  except BaseException as e:
   self._terminal=True;reason=repr(e)
   try:
    if proc is None and spawn is not None:proc=await terminal_wait(spawn,3)
    if proc is not None:
     if child is None:child=C.proc(proc.pid)
     need(child is not None or proc.returncode is not None,'child identity unknown')
     if child is not None:await terminal_wait(asyncio.create_task(reap_child(proc,child)),7)
     else:need(not group_members(proc.pid),'unknown child group')
   except BaseException as cleanup:reason+='; cleanup='+repr(cleanup)
   raise
  finally:
   self._running=False;ready_before_cleanup=success
   try:group_empty=proc is not None and not group_members(proc.pid)
   except BaseException as cleanup:
    group_empty=False;self._terminal=True;reason=(reason or 'terminal')+'; group scan unknown='+repr(cleanup)
   if success and not group_empty:self._terminal=True;success=False;accepted=None
   self.persist_summary(summary,{'schema':'r189-native-readiness-parent-v2','job_binding':job,'budget_seconds':budget,'deadline_monotonic':deadline,'child_script_sha256':CHILD_SHA,'parent':parent,'child':child,'child_exit':proc.returncode if proc is not None else None,'child_group_empty':group_empty,'child_proof_sha256':sha(out) if out.is_file() else None,'success':success,'source_free':True,'model_request':False,'authorization':False,'reason':reason},accepted=accepted if success else None)
   if ready_before_cleanup and not success:raise RuntimeError('readiness terminal cleanup unknown')
