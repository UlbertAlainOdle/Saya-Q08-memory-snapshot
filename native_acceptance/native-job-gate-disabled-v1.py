"""Source-free detached root activation gate. Hard-disabled; no native authority."""
import hashlib,json,math,os,pathlib,re,sys,time
P=pathlib.Path(__file__).resolve().parent;I96=P.parent
ROOT=P;PLAN=ROOT/'batch-plan.json';RECORD=ROOT/'root-activation.json'
INPUT_SHA='0000000000000000000000000000000000000000000000000000000000000000'
HOST=ROOT/'host-actual.py';BATCH=ROOT/'run-batch.py'
HOST_MARKER='--root-authorized-r197-host-strict-native-nine-job';BATCH_MARKER='--root-authorized-r197-host-strict-native-nine-batch'
NONCE_ENV='SAYA_R197_NATIVE_JOB_NONCE';ACTIVATION_ENV='SAYA_R197_NATIVE_ACTIVATION_SHA'
RUNTIME_ENABLED=False
ARTIFACTS={
 'gate':P/'native-job-gate-disabled-v1.py',
 'host':HOST,'coordinator':BATCH,'plan':PLAN,
 'conductor':P/'native-conductor-disabled-v1.py',
 'guard':P/'native-guard-disabled-v1.py',
 'readiness_child':P/'readiness-child-disabled-v1.py',
 'readiness_supervisor':P/'readiness-supervisor-disabled-v1.py',
  'candidate_manifest':ROOT/'candidate-manifest.json',
 'global_plan':ROOT/'global-plan.json','input':ROOT/'native-writer-inputs.json','guard_sources':ROOT/'guard-source-manifest.json',
 'physical_prefix':ROOT/'native-prefix-physical-v1.py','prepost_prefix_fence':ROOT/'prepost-prefix-fence-v1.py','root_process':ROOT/'process_attribution_v2.py','root_process_v3':ROOT/'process_attribution_v3.py',
 'root_terminal':ROOT/'root_terminal_offline_v1.py','root_identity':ROOT/'root_complete_receipts_v1.py',
 'denied_ipv6_probe':ROOT/'denied_ipv6_probe.py','zero_probe_bootstrap':ROOT/'zero_probe_bootstrap.py','zero_terminal':ROOT/'zero_terminal_v4.py','root_disk':ROOT/'root_disk_native_readback_v1.py','root_receipts':ROOT/'root_native_job_receipts_v1.py','recent_wire':ROOT/'recent_event_wire_contract_v2_DISABLED.py', 'recent_authority':ROOT/'native_recent_authority_v3_DISABLED.py', 'recent_scope_independent':ROOT/'root_recent_scope_independent_v1.py','recent_readback':ROOT/'root_recent_readback_v3_DISABLED.py', 'cold_script':ROOT/'root-cold-preflight-v1.py','cold_proof':ROOT/'root-cold-preflight-first/proof.json'}
STAGES={'nine':['I','S0','ACTOR','ACTUALITY','RELATION','SUPPORT','L','QUALIFY','QUALIFY_SUPPORT']}
def need(v,msg):
 if not v:raise RuntimeError(msg)
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def hx(v,n):return type(v) is str and re.fullmatch('[a-f0-9]{%d}'%n,v) is not None
def pairs(items):
 d={}
 for k,v in items:need(k not in d,'duplicate job JSON key');d[k]=v
 return d
def parse(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite job JSON')))
def exact_file(path):
 need(path.is_absolute() and not path.is_symlink() and path.resolve()==path and path.is_file(),'exact regular immutable artifact path')
 need(0<path.stat().st_size<=8*1024*1024,'activation artifact size')
 return path.read_bytes()
GLOBAL_PLAN=ROOT/'global-plan.json'
GLOBAL_SHA='0000000000000000000000000000000000000000000000000000000000000000'
def frozen_global():
 b=exact_file(GLOBAL_PLAN);need(hashlib.sha256(b).hexdigest()==GLOBAL_SHA,'global admission changed')
 x=parse(b);need(x['schema']=='r206-global-source-free-plan-v1' and x['max_rows']==5 and x['max_model_requests']==36 and x['no_retry'] is True and x['stop_on_unknown'] is True,'global plan contract')
 return x
def validate_rows(rows):
 need(type(rows) is list and len(rows)==1,'per-row root exact singleton')
 x=frozen_global();matches=[z for z in x['rows'] if z['row']==rows[0]]
 need(len(matches)==1 and rows[0]['run_id']==ROOT.name,'exact global row and child root')
 raw=exact_file(ROOT/'native-writer-inputs.json');need(hashlib.sha256(raw).hexdigest()==INPUT_SHA,'source file pin')
 case,=parse(raw)['cases'];need(set(case)=={'case_id','source_sha256','text'} and case['case_id']==rows[0]['case_id'] and case['source_sha256']==rows[0]['source_sha256']==hashlib.sha256(case['text'].encode()).hexdigest(),'exact per-row source')
 return rows
def row_permission(row):
 validate_rows([row]);entry,=[z for z in frozen_global()['rows'] if z['row']==row]
 need(type(entry['memory_write_enabled']) is bool and entry['max_model_requests']==(9 if entry['memory_write_enabled'] else 0),'permission cap')
 return entry['memory_write_enabled']
def validate_activation_shape(record,now):
 need(type(record) is dict and set(record)=={'schema','execution_authorized','native_memory_authority','source_free','issued_at','expires_at','input_sha256','plan_sha256','rows','artifacts'},'activation record schema')
 need(record['schema']=='r197-native-nine-root-activation-v1' and record['execution_authorized'] is True and record['native_memory_authority'] is False and record['source_free'] is True and record['input_sha256']==INPUT_SHA and hx(record['plan_sha256'],64),'activation policy only')
 issued,expires=record['issued_at'],record['expires_at'];need(all(type(v) in (float,int) and math.isfinite(v) for v in (issued,expires,now)) and issued<=now<expires and 0<expires-issued<=900,'root activation absolute horizon')
 validate_rows(record['rows'])
 a=record['artifacts'];need(type(a) is dict and set(a)==set(ARTIFACTS),'exact activation artifact roles')
 for role,p in ARTIFACTS.items():
  item=a[role];need(type(item) is dict and set(item)=={'path','sha256'} and p!=RECORD and item['path']==str(p) and hx(item['sha256'],64),'exact activation artifact role/path/hash')
 need(a['plan']['sha256']==record['plan_sha256'] and a['input']['sha256']==record['input_sha256'],'activation plan/input digest mismatch')
 return record
def load_activation(activation_sha):
 need(RUNTIME_ENABLED is True and hx(activation_sha,64),'r189 detached activation disabled or missing')
 need(pathlib.Path(__file__).resolve()==ARTIFACTS['gate'],'exact enabled gate path')
 b=exact_file(RECORD);need(hashlib.sha256(b).hexdigest()==activation_sha,'external root activation SHA mismatch')
 a=validate_activation_shape(parse(b),time.time())
 for role,p in ARTIFACTS.items():
  need(hashlib.sha256(exact_file(p)).hexdigest()==a['artifacts'][role]['sha256'],'activation artifact changed:'+role)
 return a
def validate_plan_shape(x,record):
 need(type(x) is dict and set(x)=={'schema','formal_gate_credit','input_sha256','known_semantic_invalid_continuation_requires_terminal_proof','native_source_absolute_cap_seconds','native_stage_lease_cap_seconds','no_labels_in_runtime','no_retries','readiness_wait_cap_seconds','rows','stage_sequences','technical_unavailability_stops_remaining'},'exact source-free plan metadata schema')
 need(x['schema']=='r197-native-nine-plan-v1' and x['input_sha256']==INPUT_SHA and x['stage_sequences']==STAGES and x['native_source_absolute_cap_seconds']==900 and x['native_stage_lease_cap_seconds']==60 and x['readiness_wait_cap_seconds']==90 and x['no_retries'] is True and x['technical_unavailability_stops_remaining'] is True and x['no_labels_in_runtime'] is True and x['formal_gate_credit'] is False and x['known_semantic_invalid_continuation_requires_terminal_proof'] is True,'native objective plan mode')
 need(validate_rows(x['rows'])==record['rows'],'activation/plan rows changed');return x
def plan(record):
 b=exact_file(PLAN);need(hashlib.sha256(b).hexdigest()==record['plan_sha256'],'activation plan changed')
 return validate_plan_shape(parse(b),record)
def proc(pid,root=pathlib.Path('/proc')):
 d=root/str(pid)
 try:raw=(d/'stat').read_bytes()
 except FileNotFoundError:
  try:d.stat()
  except FileNotFoundError:return None
  raise RuntimeError('existing PID stat unavailable')
 l,r=raw.rsplit(b')',1);z=r.split();need(l.startswith(str(pid).encode()+b' (') and r.startswith(b' ') and len(z)>=20 and all(z[k].isdigit() for k in (1,2,3,19)),'process identity unknown')
 return {'pid':pid,'ppid':int(z[1]),'pgrp':int(z[2]),'sid':int(z[3]),'start':z[19].decode('ascii'),'state':z[0].decode('ascii')}
def argv(pid):return pathlib.Path(f'/proc/{pid}/cmdline').read_bytes().decode().rstrip(chr(0)).split(chr(0))
def check_batch_parent(parent_pid,parent_start,activation_sha):
 p=proc(parent_pid);need(p is not None and p['start']==parent_start and p['state']!='Z','batch parent identity unavailable')
 a=argv(parent_pid);need(len(a)==6 and a[1:]==['-B',str(BATCH),BATCH_MARKER,'--activation-sha',activation_sha] and hx(activation_sha,64),'exact root coordinator marker/external SHA required')
 return p
def parse_job_args(a):
 need(type(a) is list and len(a)==6 and pathlib.Path(a[0]).is_absolute() and pathlib.Path(a[0]).resolve()==HOST and a[1]=='job' and a[5]==HOST_MARKER,'exact absolute native job marker required')
 need(re.fullmatch(r'[0-9]{2}-nine-[A-Za-z0-9_-]{1,24}',a[2]) and a[3]=='nine' and re.fullmatch(r'[A-Za-z0-9_-]{1,24}',a[4]),'exact native job fields')
 return tuple(a[2:5])
def plan_row(args,record):
 z=next((x for x in plan(record)['rows'] if (x['run_id'],x['arm'],x['case_id'])==args),None);need(z is not None,'job not in frozen activation plan');return dict(z)
def check_admission(row,a,parent_pid,parent_start,nonce,activation_sha,plan_sha):
 need(type(a) is dict and set(a)=={'schema','plan_sha256','activation_sha256','run_id','arm','case_id','source_sha256','parent_pid','parent_start','job_nonce','status'},'native job admission schema')
 need(a=={'schema':'r197-native-nine-job-admission-v1','plan_sha256':plan_sha,'activation_sha256':activation_sha,**row,'parent_pid':parent_pid,'parent_start':parent_start,'job_nonce':nonce,'status':'issued'} and type(parent_pid) is int and parent_pid>1 and hx(nonce,32) and hx(activation_sha,64) and hx(plan_sha,64) and type(parent_start) is str and parent_start.isdigit(),'native job admission mismatch')
 return True
def validate_host(pid,start,nonce,activation_sha,*,require_isolated=True,expected_arm=None,caller_mode='host'):
 need(RUNTIME_ENABLED is True,'r189 native activation gate disabled')
 h=proc(pid);need(h is not None and h['start']==start and h['state']!='Z' and h['pgrp']==pid and h['sid']==pid,'host PID/start/session mismatch')
 aa=argv(pid);need(len(aa)==8 and aa[1]=='-B','exact host process argv');args=parse_job_args(aa[-6:]);need(expected_arm is None or args[1]==expected_arm,'cross-arm native job')
 out=ROOT/'jobs'/args[0];ad=out/'job-admission.json';need(out.is_dir() and not out.is_symlink() and not out.parent.is_symlink(),'job admission path')
 ab=exact_file(ad);a=parse(ab);need(type(a.get('parent_start')) is str,'batch parent start')
 check_batch_parent(h['ppid'],a['parent_start'],activation_sha)
 record=load_activation(activation_sha);row=plan_row(args,record);check_admission(row,a,h['ppid'],a['parent_start'],nonce,activation_sha,record['plan_sha256'])
 env=pathlib.Path(f'/proc/{pid}/environ').read_bytes().split(bytes([0]))
 for key,value in ((NONCE_ENV,nonce),(ACTIVATION_ENV,activation_sha)):
  need([v for v in env if v.startswith((key+'=').encode())]==[(key+'='+value).encode()],'host launch nonce/activation mismatch')
 if require_isolated:
  need(caller_mode in ('host','guard'),'exact caller isolation mode')
  expected=out/'fixture/app/source' if caller_mode=='host' else P
  need(pathlib.Path(os.readlink(f'/proc/{pid}/cwd'))==out/'fixture/app/source' and pathlib.Path(os.environ.get('HOME','/')).resolve()==out/'fixture' and pathlib.Path.cwd()==expected and os.environ.get(NONCE_ENV)==nonce and os.environ.get(ACTIVATION_ENV)==activation_sha,'exact isolated host/caller HOME/cwd/admission')
 return {'row':row,'admission':a,'admission_sha256':hashlib.sha256(ab).hexdigest(),'activation_sha256':activation_sha,'activation_expires_at':record['expires_at'],'out':str(out),'home':str(out/'fixture'),'source_dir':str(out/'fixture/app/source'),'source_free':True,'authorization':False}
def validate_current_job(expected_arm=None,*,require_isolated=True):
 h=proc(os.getpid());need(h is not None,'current host identity')
 x=validate_host(h['pid'],h['start'],os.environ.get(NONCE_ENV),os.environ.get(ACTIVATION_ENV),require_isolated=require_isolated,expected_arm=expected_arm)
 need((x['row']['run_id'],x['row']['arm'],x['row']['case_id'])==parse_job_args(sys.argv),'argv/kernel native job mismatch');return x
