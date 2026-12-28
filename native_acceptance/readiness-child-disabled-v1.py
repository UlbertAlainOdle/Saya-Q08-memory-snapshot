"""Source-free pinned GET-only readiness worker. No model request, no writes except proof."""
import argparse,ctypes,fcntl,hashlib,http.client,importlib.util,io,json,math,os,pathlib,signal,sys,time
from urllib.request import Request
P=pathlib.Path(__file__).resolve().parent;I96=P.parent
RUNNER=P/'native-guard-disabled-v1.py';RUNNER_SHA='0000000000000000000000000000000000000000000000000000000000000000'
PROFILE=pathlib.Path('/nonexistent/local-user/Dear/.saya-tools/q08-owner-review-2026-12-22/independent-96/new-model-comparison-round1/screening')/'baseline-profile-native-xhigh.json';PROFILE_SHA='0000000000000000000000000000000000000000000000000000000000000000'
JOB_GATE=P/'native-job-gate-disabled-v1.py';JOB_GATE_SHA='0000000000000000000000000000000000000000000000000000000000000000'
READINESS_RUNTIME_ENABLED=False
ALLOWED={(18082,'/v1/models'),(18082,'/metrics')}
TOPOLOGY=pathlib.Path('/nonexistent/local-user/Dear/.saya-tools/q08-owner-review-2026-12-22/independent-96/new-model-comparison-round1/screening')/'tts-off-topology-r188-v1.py';TOPOLOGY_SHA='0000000000000000000000000000000000000000000000000000000000000000'
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def job_gate():
 need(sha(JOB_GATE)==JOB_GATE_SHA,'job gate pin');sp=importlib.util.spec_from_file_location('r189_native_readiness_job_gate',JOB_GATE);m=importlib.util.module_from_spec(sp);sys.modules[sp.name]=m;sp.loader.exec_module(m);return m
JG=job_gate()
def proc(pid):
 return JG.proc(pid)
def job_binding(x,pid,start):
 a=x['admission'];need(x['source_free'] is True and x['authorization'] is False,'job gate authority mismatch')
 return {'row':x['row'],'admission_sha256':x['admission_sha256'],'plan_sha256':a['plan_sha256'],'activation_sha256':x['activation_sha256'],'activation_expires_at':x['activation_expires_at'],'coordinator_pid':a['parent_pid'],'coordinator_start':a['parent_start'],'host_pid':pid,'host_start':start,'source_free':True,'authorization':False}
def parent_kind(pid,start):
 need(READINESS_RUNTIME_ENABLED is True,'r189 readiness child disabled')
 need(sha(JOB_GATE)==JOB_GATE_SHA,'job gate pin changed');gate=JG;pi=gate.proc(pid);need(pi is not None and pi['start']==start and pi['state']!='Z' and os.getppid()==pid,'parent host identity')
 x=gate.validate_host(pid,start,os.environ.get(gate.NONCE_ENV),os.environ.get(gate.ACTIVATION_ENV),require_isolated=True,expected_arm='nine')
 return pathlib.Path(x['out']),job_binding(x,pid,start)
def get_target(url):
 if isinstance(url,Request):
  need(url.get_method()=='GET' and url.data is None,'GET with no body only');url=url.full_url
 need(type(url) is str,'exact GET URL')
 for port,path in ALLOWED:
  if url==f'http://127.0.0.1:{port}{path}':return port,path
 raise RuntimeError('read-only exact endpoint allowlist')
class Transport:
 def __init__(self):self.calls=[];self.active=None
 def audit(self,event,args):
  if event=='socket.connect':
   addr=args[1];need(self.active is not None and addr==('127.0.0.1',self.active),'read-only socket outside active GET')
 def opener(self,*a,**kw):return self
 def open(self,url,timeout=4):
  port,path=get_target(url);need(type(timeout) in (int,float) and 0<timeout<=4 and self.active is None,'GET timeout/singleflight')
  self.active=port;con=None;record={'method':'GET','port':port,'path':path,'status':None,'bytes':None};self.calls.append(record)
  try:
   con=http.client.HTTPConnection('127.0.0.1',port,timeout=timeout)
   con.request('GET',path,headers={'Connection':'close','Accept':'application/json, text/plain'})
   r=con.getresponse();record['status']=r.status;need(r.status==200,'read-only GET non-200/no redirect');b=r.read(4*1024*1024+1);record['bytes']=len(b);need(len(b)<=4*1024*1024,'read-only response too large')
   return io.BytesIO(b)
  finally:
   if con is not None:con.close()
   self.active=None
def load_topology():
 need(sha(TOPOLOGY)==TOPOLOGY_SHA,'topology pin');sp=importlib.util.spec_from_file_location('r188_readiness_topology',TOPOLOGY);m=importlib.util.module_from_spec(sp);sys.modules[sp.name]=m;sp.loader.exec_module(m);return m

topology=load_topology()
def readiness_row(x,baseline):
 topology.validate_sample(x)
 need(set(x['metrics'])=={'18082'} and all(type(v['value']) in (int,float) and v['value']==0 for rows in x['metrics'].values() for v in rows),'endpoint not idle')
 for port,rows in x['metrics'].items():
  need(type(rows) is list and bool(rows) and all(v['metric'] in ('vllm:num_requests_running','vllm:num_requests_waiting','vllm:num_requests_waiting_by_reason') for v in rows),'metric row shape')
  for key in ('vllm:num_requests_running','vllm:num_requests_waiting'):
   group=[v for v in rows if v['metric']==key];need(bool(group),'missing running/waiting metric')
   if port=='18082':need(all(v['model']=='qwen4-35b-a3b-spark-uc-nvfp4' for v in group),'primary metric model mismatch')
   else:need({'0','1'}<={v['stage'] for v in group} and all(v['model']=='saya-qwen-tts' for v in group),'TTS metric stage/model mismatch')
 need(type(x['acpi']) is list and bool(x['acpi']) and all(type(v) in (float,int) and math.isfinite(v) and 0<v<60 for v in x['acpi']),'ACPI unavailable')
 need(type(x['gpu']) is list and bool(x['gpu']) and all(type(z) in (list,tuple) and len(z)==2 and all(type(v) is int for v in z) and 0<z[0]<65 and 0<=z[1]<=2 for z in x['gpu']),'GPU unavailable/activity')
 need(type(x['load']) in (list,tuple) and len(x['load'])==3 and all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in x['load']),'load unavailable')
 need(type(x['gpu_pids']) is list and all(type(v) is int and v>0 for v in x['gpu_pids']) and x['gpu_pids']==sorted(set(x['gpu_pids'])),'GPU PID shape')
 need(type(x['memory']) is dict and all(type(x['memory'].get(k)) is int and x['memory'][k]>=0 for k in ('MemAvailable','SwapFree','pswpout')),'memory counter shape')
 need(all(not z[k] for z in [*x['socket_brackets'],*x['sockets'].values()] for k in ('clients','servers','unmatched_server')),'unknown socket')
 need(not [i for i in x['issues'] if i!='GPU not idle'],'strict resource fence')
 util=max(u for _,u in x['gpu']);need(util<=2,'unexpected GPU activity')
 if baseline is None:need(x['issues']==[],'initial GPU not idle');baseline=json.loads(canon(x))
 else:need(x['gpu_pids']==baseline['gpu_pids'] and x['memory']['SwapFree']>=baseline['memory']['SwapFree'] and x['memory']['pswpout']==baseline['memory']['pswpout'],'baseline GPU/swap changed')
 need(max(x['acpi'])<60 and max(t for t,u in x['gpu'])<65 and x['load'][0]<2 and x['memory']['MemAvailable']>=20*1024**3,'resource threshold')
 cold=not x['issues'] and max(x['acpi'])<=50 and max(t for t,u in x['gpu'])<=44 and util==0 and x['load'][0]<=.6
 return baseline,cold
def next_interval(cold,streak,now,deadline):
    need(type(cold) is bool and type(streak) is int and streak>=0 and math.isfinite(now) and math.isfinite(deadline),'readiness scheduling shape')
    if now>=deadline:return None
    if streak>=2:return 0
    interval=1.05 if cold else 3.0
    return interval if now+interval<deadline-1 else None
def load_runner():
 need(sha(RUNNER)==RUNNER_SHA and sha(PROFILE)==PROFILE_SHA,'frozen runner/profile changed')
 s=importlib.util.spec_from_file_location('r177c_readiness_runner',RUNNER);r=importlib.util.module_from_spec(s);sys.modules[s.name]=r;s.loader.exec_module(r);need(sha(r.old.G)==r.old.GSHA,'frozen inherited metrics/identity guard changed');return r
def write(path,x):
 with path.open('x',encoding='utf-8') as f:f.write(canon(x)+'\n');f.flush();os.fsync(f.fileno())
def counter_observation(g,report,kind):
 before=topology.verify(g);cs=g.model_counters();after=topology.verify(g)
 need(topology.validate_snapshot(before) and topology.validate_snapshot(after) and before['end_monotonic']<=after['start_monotonic'],'counter topology unavailable')
 report['counter_observations'].append({'kind':kind,'topology_before':before,'topology_after':after,'counters':cs})
 return cs
def main():
 a=argparse.ArgumentParser();a.add_argument('--parent-pid',type=int,required=True);a.add_argument('--parent-start',required=True);a.add_argument('--output',required=True);a.add_argument('--prior');a.add_argument('--prior-sha');a.add_argument('--deadline-monotonic',type=float,required=True);a.add_argument('--budget-seconds',type=float,required=True);args=a.parse_args()
 root,job=parent_kind(args.parent_pid,args.parent_start);out=pathlib.Path(args.output)
 need(out.is_absolute() and out.parent==root and out.name.startswith('readiness-child-') and out.suffix=='.json' and not out.exists() and not out.is_symlink(),'unique isolated proof path')
 baseline=None
 if args.prior is not None:
  pp=pathlib.Path(args.prior);need(pp.is_absolute() and pp.parent==root and pp.name.startswith('readiness-child-') and not pp.is_symlink() and sha(pp)==args.prior_sha,'prior readiness proof path/hash');pr=read(pp);need(pr['schema']=='r189-native-readonly-readiness-child-v2' and pr['job_binding']==job and pr['success'] is True and pr['source_free'] is True and pr['model_request'] is False and pr['authorization'] is False,'prior proof not accepted');baseline=pr['baseline']
 else:need(args.prior_sha is None,'unexpected prior SHA')
 # Exact child is killed if the approved parent dies. No inference code invoked.
 libc=ctypes.CDLL(None,use_errno=True);need(libc.prctl(1,signal.SIGTERM,0,0,0)==0,'parent-death signal');need(os.getppid()==args.parent_pid,'parent gone')
 def interrupt(*_):raise TimeoutError('readiness deadline or parent cancellation')
 started=time.monotonic();deadline=args.deadline_monotonic;need(math.isfinite(deadline) and math.isfinite(args.budget_seconds) and 0<deadline-started<=args.budget_seconds<=90 and deadline-started<job['activation_expires_at']-time.time(),'bounded source-free child/activation deadline')
 signal.signal(signal.SIGTERM,interrupt);signal.signal(signal.SIGINT,interrupt);signal.signal(signal.SIGALRM,interrupt);signal.setitimer(signal.ITIMER_REAL,deadline-started)
 report={'schema':'r189-native-readonly-readiness-child-v2','job_binding':job,'counter_observations':[],'budget_seconds':args.budget_seconds,'deadline_monotonic':deadline,'started_monotonic':started,'finished_monotonic':None,'parent':{'pid':args.parent_pid,'start':args.parent_start},'child':proc(os.getpid()),'runner_sha256':RUNNER_SHA,'profile_sha256':PROFILE_SHA,'prior_sha256':args.prior_sha,'baseline':baseline,'samples':[],'counters_before':None,'counters_after':None,'transport_calls':[],'success':False,'source_free':True,'model_request':False,'authorization':False,'reason':None}
 tr=Transport();fd=None
 try:
  fd=os.open('/tmp/saya-q08-model-research.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600);fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
  sys.addaudithook(tr.audit);r=load_runner();g=r.old.guardmod();g.PORTS=(18082,);prof,_=r.profile(PROFILE,PROFILE_SHA)
  # All networking from these pinned read-only helpers is intercepted by fixed GET transport.
  r.old.build_opener=tr.opener;g.build_opener=tr.opener
  need(r.old.identity(prof),'formal identity mismatch');report['counters_before']=counter_observation(g,report,'initial');report['topology_open']=report['counter_observations'][0]['topology_before'];report['topology_after_before_counters']=report['counter_observations'][0]['topology_after'];r.counter_projection(report['counters_before'])
  streak=0
  while time.monotonic()<deadline-1:
   need(parent_kind(args.parent_pid,args.parent_start)==(root,job) and r.old.identity(prof),'parent/formal identity changed')
   x=topology.strict_sample(g,r.old,prof,'pre',base=baseline);x['observed_monotonic']=time.monotonic();report['samples'].append(x);baseline,cold=readiness_row(x,baseline);report['baseline']=baseline
   cs=counter_observation(g,report,'sample');need(cs==report['counters_before'],'counter changed during preflight')
   streak=streak+1 if cold else 0
   if streak>=2:
    need(time.monotonic()<deadline and r.old.identity(prof) and parent_kind(args.parent_pid,args.parent_start)==(root,job),'closing identity/deadline')
    report['counters_after']=counter_observation(g,report,'final');report['topology_final']=report['counter_observations'][-1]['topology_after'];need(time.monotonic()<deadline and parent_kind(args.parent_pid,args.parent_start)==(root,job),'final topology/job/deadline');need(report['counters_after']==report['counters_before'] and time.monotonic()<deadline,'closing counters changed/deadline');report['success']=True;report['reason']='two cold primary idle with explicit TTS absence and exact unchanged counters';break
   interval=next_interval(cold,streak,time.monotonic(),deadline)
   if interval is None:break
   time.sleep(interval)
  if not report['success']:report['reason']='readiness timeout'
 except BaseException as e:report['reason']=repr(e);report['success']=False
 finally:
  report['finished_monotonic']=time.monotonic();signal.setitimer(signal.ITIMER_REAL,0);report['transport_calls']=tr.calls
  try:write(out,report)
  finally:
   if fd is not None:os.close(fd)
 print(sha(out),report['success']);return 0 if report['success'] else 2
if __name__=='__main__':raise SystemExit(main())
