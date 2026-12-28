"""r194 one native I-only observation root. HARD DISABLED. No settlement or retry."""
from pathlib import Path
import hashlib,importlib.util,json,os,re,secrets,subprocess,sys,time,sqlite3
P=Path(__file__).resolve().parent;X=P.parent;ROOT=X.parents[2]
EXPECTED=P/'run-batch.py';MARKER='--root-authorized-r197-host-strict-native-nine-batch'
GATE=P/'native-job-gate-disabled-v1.py';GATE_SHA='0000000000000000000000000000000000000000000000000000000000000000'
PLAN=P/'batch-plan.json';CAND=P/'candidate-enabled';MANIFEST=P/'candidate-manifest.json';HOST=P/'host-actual.py'
PY=Path('/nonexistent/local-user/Dear/.saya-tools/python/bin/python');REAL_ENABLED=False
def need(v,msg):
 if not v:raise RuntimeError(msg)

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def write(p,obj):
 with p.open('x',encoding='utf8') as f:json.dump(obj,f,ensure_ascii=False,indent=2)

def resource(*,strict=True):
 temps=[int((q/'temp').read_text())/1000 for q in Path('/sys/class/thermal').glob('thermal_zone*') if (q/'type').read_text().strip()=='acpitz'];gpu=[[int(y.strip()) for y in z.split(',')] for z in subprocess.check_output(['nvidia-smi','--query-gpu=temperature.gpu,utilization.gpu','--format=csv,noheader,nounits'],text=True,timeout=5).strip().splitlines()];load=float(Path('/proc/loadavg').read_text().split()[0])
 ok=bool(temps and max(temps)<70 and gpu and all(t<75 and u==0 for t,u in gpu) and load<3)
 if strict:need(ok,'BATCH_RESOURCE_GUARD')
 return {'acpi':temps,'gpu':gpu,'load':load,'guard_pass':ok}

def listeners():return sorted(z for z in subprocess.check_output(['ss','-Hltnp'],text=True,timeout=5).splitlines() if re.search(r':(?:18082|18105)\b',z))

def deny(event,args):
 if event=='socket.connect':raise AssertionError('batch coordinator no network')

def load_gate():
 spec=importlib.util.spec_from_file_location('r181_batch_gate',GATE);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);return m

def truly_absent(pid):
 try:os.stat('/proc/'+str(pid))
 except FileNotFoundError:return True
 return False

def strict_proc(pid):
 try:
  row=Path('/proc',str(pid),'stat').read_text()
 except (FileNotFoundError,ProcessLookupError):
  need(truly_absent(pid),'EXISTING_PROC_ROW_UNAVAILABLE')
  return None
 # A present malformed or unreadable row is UNKNOWN, never absent.
 need(row.startswith(str(pid)+' (') and ') ' in row,'MALFORMED_PROC_ROW')
 a=row.rsplit(')',1)[1].split();need(len(a)>=20 and len(a[0])==1 and all(a[i].isdigit() for i in (1,2,3,19)),'MALFORMED_PROC_FIELDS')
 return {'pid':pid,'ppid':int(a[1]),'pgrp':int(a[2]),'sid':int(a[3]),'start':a[19],'state':a[0]}

def scan_proc():
 for p in Path('/proc').iterdir():
  if p.name.isdigit():
   z=strict_proc(int(p.name))
   if z is not None:yield z

def group_members(gate,pgid):
 return [z for z in scan_proc() if z['pgrp']==pgid or z['sid']==pgid]

def stop_owned(p,identity,gate):
 # Retained direct child handle and original group only. Separate-session descendants
 # are not proven terminal by this function; callers must record unknown on interruption.
 if p.poll() is None:
  now=strict_proc(p.pid);need(now is not None and identity is not None and (now['pid'],now['ppid'],now['start'],now['pgrp'],now['sid'])==(identity['pid'],identity['ppid'],identity['start'],identity['pgrp'],identity['sid']),'UNKNOWN_CHILD_IDENTITY_STOP')
  p.terminate()
  try:p.wait(timeout=10)
  except subprocess.TimeoutExpired:
   now=strict_proc(p.pid);need(now is not None and now['start']==identity['start'] and now['ppid']==os.getpid(),'UNKNOWN_CHILD_KILL_REFUSED');p.kill();p.wait(timeout=5)
 need(p.returncode is not None and not group_members(gate,p.pid),'OWNED_CHILD_GROUP_NOT_REAPED')
 return 'direct_child_and_original_group_terminal_only'


def pins(record):
 need(sha(PLAN)==record['plan_sha256'] and sha(GATE)==GATE_SHA and sha(MANIFEST)==record['artifacts']['candidate_manifest']['sha256'] and sha(HOST)==record['artifacts']['host']['sha256'],'frozen bundle pins')
 manifest=json.loads(MANIFEST.read_bytes());seen={}
 for p in CAND.rglob('*'):
  need(not p.is_symlink() and (p.is_dir() or p.is_file()),'candidate regular only')
  if p.is_file():seen[p.relative_to(CAND).as_posix()]=sha(p)
 need(seen==manifest,'candidate exact full membership')

for name,expected in {'process_attribution_v2.py': '0000000000000000000000000000000000000000000000000000000000000000', 'process_attribution_v3.py': '0000000000000000000000000000000000000000000000000000000000000000', 'root_terminal_offline_v1.py': '0000000000000000000000000000000000000000000000000000000000000000', 'root_complete_receipts_v1.py': '0000000000000000000000000000000000000000000000000000000000000000', 'denied_ipv6_probe.py': '0000000000000000000000000000000000000000000000000000000000000000', 'zero_probe_bootstrap.py': '0000000000000000000000000000000000000000000000000000000000000000', 'zero_terminal_v4.py': '0000000000000000000000000000000000000000000000000000000000000000', 'recent_event_wire_contract_v2_DISABLED.py': '0000000000000000000000000000000000000000000000000000000000000000', 'native_recent_authority_v3_DISABLED.py': '0000000000000000000000000000000000000000000000000000000000000000', 'root_recent_scope_independent_v1.py': '0000000000000000000000000000000000000000000000000000000000000000', 'root_recent_readback_v3_DISABLED.py': '0000000000000000000000000000000000000000000000000000000000000000', 'root_disk_native_readback_v1.py': '0000000000000000000000000000000000000000000000000000000000000000', 'root_native_job_receipts_v1.py': '0000000000000000000000000000000000000000000000000000000000000000', 'native-prefix-physical-v1.py': '0000000000000000000000000000000000000000000000000000000000000000'}.items():
 need(sha(P/name)==expected,'root dependency pin changed')
import root_complete_receipts_v1 as RC
import process_attribution_v3 as PA
import root_disk_native_readback_v1 as DB
import root_native_job_receipts_v1 as JR
def main():
 need(REAL_ENABLED is True and Path(__file__).resolve()==EXPECTED and len(sys.argv)==4 and sys.argv[1:3]==[MARKER,'--activation-sha'] and re.fullmatch('[a-f0-9]{64}',sys.argv[3]),'actual nine root hard disabled')
 gate=load_gate();activation=sys.argv[3];record=gate.load_activation(activation);pins(record);row,=gate.plan(record)['rows']
 cold=json.loads((P/'root-cold-preflight-first/proof.json').read_bytes())
 need(cold['success'] is True and cold['source_free'] is True and cold['model_request'] is False and cold['authorization'] is False and cold['boot_id']==Path('/proc/sys/kernel/random/boot_id').read_text().strip() and 60<=cold['cold_elapsed_seconds']<=100 and 0<=time.monotonic()-cold['finished_monotonic']<=30 and 0<=time.time()-cold['finished_wall']<=30 and cold['finished_wall']<=record['issued_at']<=time.time(),'root cold proof stale or unavailable')
 need(len(cold['samples'])>=12 and all(z['method']=='GET' and z['port']==18082 and z['path'] in ('/v1/models','/metrics') and z['status']==200 for z in cold['transport_calls']),'root source-free cold transcript')
 parent=strict_proc(os.getpid());need(parent is not None,'root identity');gate.check_batch_parent(parent['pid'],parent['start'],activation)
 resource_pre=resource();formal=listeners();need(formal and all(re.search(r':18082\b',x) and not re.search(r':18105\b',x) for x in formal),'voice paused')
 need(record['expires_at']-time.time()>=840,'insufficient native nine root horizon')
 sys.addaudithook(deny)
 jobs=P/'jobs';jobs.mkdir(mode=0o700,exist_ok=False);(P/'dynamic').mkdir(mode=0o700,exist_ok=False);out=jobs/row['run_id'];out.mkdir(mode=0o700,exist_ok=False)
 # Persist exact prelaunch snapshot BEFORE actual child spawn. On pre-existing unknown stop.
 baseline=PA.snapshot(P,HOST);write(out/'root-before.json',baseline);RC.baseline_check(baseline)
 nonce=secrets.token_hex(16);ad={'schema':'r197-native-nine-job-admission-v1','plan_sha256':record['plan_sha256'],'activation_sha256':activation,**row,'parent_pid':parent['pid'],'parent_start':parent['start'],'job_nonce':nonce,'status':'issued'}
 gate.check_admission(row,ad,parent['pid'],parent['start'],nonce,activation,record['plan_sha256']);write(out/'job-admission.json',ad)
 env={'HOME':str(out),'PATH':'/usr/bin:/bin','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','TZ':'Asia/Shanghai',gate.NONCE_ENV:nonce,gate.ACTIVATION_ENV:activation}
 cmd=[str(PY),'-B',str(HOST),'job',row['run_id'],row['arm'],row['case_id'],gate.HOST_MARKER]
 proc=None;identity=None;v=None;after=None;after_error=None;process_proof=None;disk=None;errors={};cleanup='not_spawned'
 try:
  with (out/'job-run.log').open('xb') as log:
   need(gate.load_activation(activation)==record,'activation changed')
   proc=subprocess.Popen(cmd,cwd=P,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
   identity=strict_proc(proc.pid);need(identity is not None and identity['ppid']==os.getpid() and identity['pgrp']==proc.pid and identity['sid']==proc.pid,'owned direct host startup')
   write(out/'root-host-start.json',identity)
   ret=proc.wait(timeout=max(.001,min(840,record['expires_at']-time.time())))
  need(ret==0 and not group_members(gate,proc.pid) and gate.load_activation(activation)==record,'child exit or activation unknown')
  v=json.loads((out/'result.json').read_bytes());need(v['job']==row and v['admission_sha256']==sha(out/'job-admission.json') and v['formal_before']==v['formal_after']==formal,'actual job output mismatch')
 except BaseException as e:
  errors['job']={'type':type(e).__name__,'reason':str(e)[:180]}
  if proc is not None:
   try:cleanup=stop_owned(proc,identity,gate)
   except BaseException as ce:cleanup='unknown_cleanup';errors['cleanup']={'type':type(ce).__name__,'reason':str(ce)[:180]}
 # No early raise may skip both independently recorded terminal branches.
 try:
  after=PA.snapshot(P,HOST);write(out/'root-after.json',after)
 except BaseException as e:after_error={'type':type(e).__name__,'reason':str(e)[:180]};errors['after_snapshot']=after_error
 try:
  need(type(v) is dict and type(identity) is dict and after_error is None,'actual startup/terminal receipts unavailable')
  host={'pid':identity['pid'],'start':identity['start']}
  job={'row':row,'admission':ad,'admission_sha256':sha(out/'job-admission.json'),'activation_sha256':activation,'activation_expires_at':record['expires_at']}
  case,=json.loads((P/"native-writer-inputs.json").read_bytes())["cases"];need(sha(P/"native-writer-inputs.json")==gate.INPUT_SHA,"input pin")
  starts,ends,expected,owned=JR.derive(P,job,out,v,host,case=case,row_permission=gate.row_permission(row))
  process_proof=PA.evaluate(baseline,after,owned)
 except BaseException as e:errors['process']={'type':type(e).__name__,'reason':str(e)[:180]}
 try:
  case,=json.loads((P/'native-writer-inputs.json').read_bytes())['cases']
  need(sha(P/'native-writer-inputs.json')==gate.INPUT_SHA,'input pin')
  disk=DB.independent(out,v,case)
 except BaseException as e:errors['disk']={'type':type(e).__name__,'reason':str(e)[:180]}
 post=None
 try:
  post=resource(strict=False);need(post['guard_pass'] is True,'BATCH_RESOURCE_GUARD');need(listeners()==formal,'formal listeners changed')
 except BaseException as e:errors['resource']={'type':type(e).__name__,'reason':str(e)[:180]}
 partial_sha=sha(out/'partial-review-proof.json') if (out/'partial-review-proof.json').is_file() else None
 process_ok=type(process_proof) is dict and process_proof['pass'] is True
 db_ok=type(disk) is dict and disk['semantic_disk_exact'] is True
 ok=not errors and process_ok and db_ok
 terminal={'schema':'r197-root-native-nine-terminal-v1','row':row,'process':process_proof,'disk':disk,'errors':errors,'cleanup':cleanup,'process_pass':process_ok,'db_exact':db_ok,'reported_status':v.get('status') if type(v) is dict else None,'partial_host_evidence_sha256':partial_sha,'authorization':False,'formal_gate_credit':False}
 write(out/'coordinator-terminal-proof.json',terminal)
 write(P/'batch-summary.json',{'row':row,'status':v['status'] if ok else 'technical_or_unknown_unavailable','model_request_count':len(v['settled_records']) if ok and type(v) is dict and type(v.get('settled_records')) is list else None,'result_sha256':sha(out/'result.json') if (out/'result.json').is_file() else None,'terminal_sha256':sha(out/'coordinator-terminal-proof.json'),'pre':resource_pre,'post':post,'no_retry':True,'formal_gate_credit':False})
 return 0 if ok else 2
if __name__=='__main__':raise SystemExit(main())
