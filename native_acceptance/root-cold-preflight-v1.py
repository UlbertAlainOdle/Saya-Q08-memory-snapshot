# r189 root-only sterile cold preflight, no native source/model/activation.
import pathlib,sys,os,hashlib,importlib.util,json,time,fcntl,signal
P=pathlib.Path(__file__).resolve().parent
S=pathlib.Path('/nonexistent/local-user/Dear/.saya-tools/q08-owner-review-2026-12-22/independent-96/new-model-comparison-round1/screening')
R=S/'readonly-readiness-budget-r189-native-activation-disabled-v3b.py'
SHA='0000000000000000000000000000000000000000000000000000000000000000'
def need(x,msg):
 if not x:raise RuntimeError(msg)
def h(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def save(path,data):
 with path.open('x',encoding='utf8') as f:
  json.dump(data,f,ensure_ascii=False,sort_keys=True,indent=2);f.flush();os.fsync(f.fileno())
def main():
 need(pathlib.Path(sys.argv[0]).is_absolute() and pathlib.Path(sys.argv[0]).resolve()==P/'root-cold-preflight-v1.py' and sys.argv[1:]==['--root-r198-native-nine-source-free-cold-preflight'],'exact root marker')
 need(h(R)==SHA,'readiness pin changed')
 out=P/'root-cold-preflight-first';out.mkdir(mode=0o700,exist_ok=False)
 cwd=out/'fixture'/'app'/'source';cwd.mkdir(parents=True,mode=0o700)
 os.environ.clear();os.environ.update({'HOME':str(out/'fixture'),'PATH':'/usr/bin:/bin','PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'});os.chdir(cwd)
 sp=importlib.util.spec_from_file_location('r189_root_sterile_readiness',R);m=importlib.util.module_from_spec(sp);sys.modules[sp.name]=m;sp.loader.exec_module(m)
 rep={'schema':'r190-root-sterile-cold-preflight-v1','readiness_sha256':SHA,'success':False,'source_free':True,'model_request':False,'authorization':False,'samples':[],'counter_observations':[],'transport_calls':[],'started_monotonic':time.monotonic(),'boot_id':pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip()}
 fd=None;tr=m.Transport()
 try:
  fd=os.open('/tmp/saya-q08-model-research.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600);fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
  sys.addaudithook(tr.audit);r=m.load_runner();g=r.old.guardmod();g.PORTS=(18082,);prof,_=r.profile(m.PROFILE,m.PROFILE_SHA)
  r.old.build_opener=tr.opener;g.build_opener=tr.opener
  need(r.old.identity(prof),'formal identity mismatch')
  initial=m.counter_observation(g,rep,'initial');r.counter_projection(initial)
  baseline=None;first=None
  while True:
   need(time.monotonic()-rep['started_monotonic']<100,'cold preflight deadline')
   need(r.old.identity(prof),'formal identity changed')
   sample=m.topology.strict_sample(g,r.old,prof,'pre',base=baseline);sample['observed_monotonic']=time.monotonic();rep['samples'].append(sample)
   baseline,cold=m.readiness_row(sample,baseline);need(cold,'noncold resource condition')
   need(m.counter_observation(g,rep,'sample')==initial,'model counters changed')
   if first is None:first=sample['observed_monotonic']
   if sample['observed_monotonic']-first>=60:break
   time.sleep(5)
  need(m.counter_observation(g,rep,'final')==initial,'final counters changed')
  rep['cold_elapsed_seconds']=sample['observed_monotonic']-first;rep['success']=True
 except BaseException as e:rep['error']=type(e).__name__+': '+str(e);raise
 finally:
  rep['finished_monotonic']=time.monotonic();rep['finished_wall']=time.time();rep['transport_calls']=tr.calls;save(out/'proof.json',rep)
  if fd is not None:os.close(fd)
  print(h(out/'proof.json'),rep['success'],flush=True)
if __name__=='__main__':main()

