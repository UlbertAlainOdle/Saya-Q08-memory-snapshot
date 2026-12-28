"""Default disabled; exact globally-approved serial batch only.
No root activation created here; each child launcher retains native one-run gates.
"""
from pathlib import Path
import json,hashlib,os,re,sys,time,subprocess
from allocator_offline import initial,admit,settle
from precold_verify_offline import verify as verify_precold
from precold_policy import WAIT_CAP,CHILD_RESERVE,TOKEN_FRESH
P=Path(__file__).resolve().parent
PY=Path('/nonexistent/local-user/Dear/.saya-tools/python/bin/python')
GLOBAL_ENABLED=False
MARKER='--user-approved-exact-r206-five'
MAX_WALL_SECONDS=3600
CHILD_WALL_RESERVE=1020
CHILD_LAUNCHER_SHA='0000000000000000000000000000000000000000000000000000000000000000'
def need(v,m):
    if not v:raise RuntimeError(m)
def sha(p):
    need(p.is_file() and not p.is_symlink() and p.resolve()==p,'exact regular file')
    return hashlib.sha256(p.read_bytes()).hexdigest()
def pairs(items):
    x={}
    for k,v in items:
        need(k not in x,'duplicate key')
        x[k]=v
    return x
def read(p):
    sha(p);return json.loads(p.read_bytes(),object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def put(p,x):
    with p.open('x',encoding='utf8') as f:
        json.dump(x,f,sort_keys=True,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
def exact_files(root,files,excluded):
    need(type(files) is dict and all(type(k) is str and type(v) is str and re.fullmatch('[0-9a-f]{64}',v) for k,v in files.items()),'manifest files')
    actual={}
    for p in root.rglob('*'):
        need(not p.is_symlink() and (p.is_dir() or p.is_file()),'no symlinks/special files')
        if p.is_file() and p.relative_to(root).as_posix() not in excluded:actual[p.relative_to(root).as_posix()]=sha(p)
    need(actual==files,'exact file membership and pins')
def global_plan(root):
    plan=read(root/'global-plan.json')
    need(set(plan)=={'schema','max_rows','max_model_requests','max_elapsed_seconds','per_row_root_seconds','no_retry','stop_on_unknown','rows'} and plan['schema']=='r206-global-source-free-plan-v1' and plan['max_rows']==5 and plan['max_model_requests']==36 and plan['max_elapsed_seconds']==3600 and plan['per_row_root_seconds']==900 and plan['no_retry'] is True and plan['stop_on_unknown'] is True,'global plan')
    need(type(plan['rows']) is list and len(plan['rows'])==5,'5 rows')
    seen=[set(),set(),set()]
    for i,e in enumerate(plan['rows']):
        need(set(e)=={'row','memory_write_enabled','max_model_requests'} and e['memory_write_enabled'] is (i>0) and e['max_model_requests']==(9 if e['memory_write_enabled'] else 0),'permission/cap')
        row=e['row'];need(set(row)=={'run_id','arm','case_id','source_sha256'} and row['arm']=='nine' and re.fullmatch('[A-Za-z0-9_-]{1,24}',row['case_id']) and row['run_id']==f'{i+1:02d}-nine-{row["case_id"]}' and re.fullmatch('[0-9a-f]{64}',row['source_sha256']),'opaque row')
        for k,v in zip(seen,(row['run_id'],row['case_id'],row['source_sha256'])):
            need(v not in k,'duplicate row identity');k.add(v)
    return plan
def verify_child(root,entry,expected_sha,global_sha):
    child=root/entry['row']['run_id']
    need(child.resolve()==child and child.parent==root and child.is_dir(),'exact child root')
    man=child/'enable-only-final-manifest.json';need(sha(man)==expected_sha,'approved child manifest')
    m=read(man);need(m['scope']=='one isolated synthetic native nine-stage job; no formal gate credit' and m['no_retry'] is True and m['approval_required'] is True,'child scope')
    exact_files(child,m['files'],{'enable-only-final-manifest.json'})
    need(not any((child/n).exists() for n in ('root-activation.json','cold-admission.json','root-cold-preflight-first','jobs','dynamic','batch-summary.json')) and not list(child.glob('run-r197n-*')),'child not yet attempted')
    need(sha(child/'global-plan.json')==global_sha and sha(child/'launch-one-native-nine.py')==CHILD_LAUNCHER_SHA,'exact child plan/launcher')
    case,=read(child/'native-writer-inputs.json')['cases'];row=entry['row']
    need(set(case)=={'case_id','source_sha256','text'} and case['case_id']==row['case_id'] and case['source_sha256']==row['source_sha256']==hashlib.sha256(case['text'].encode()).hexdigest(),'source-only case pin')
    need(read(child/'batch-plan.json')['rows']==[row],'child plan exact singleton')
    return child
def verify_global(root,approved):
    path=root/'global-enable-only-final-manifest.json';need(sha(path)==approved,'user approved exact global manifest')
    m=read(path);need(set(m)=={'schema','scope','approval_required','no_retry','global_plan_sha256','children','files'} and m['schema']=='r206-global-enable-only-v1' and m['scope']=='one bounded isolated five-row synthetic batch; no formal gate credit' and m['approval_required'] is True and m['no_retry'] is True,'exact manifest scope')
    exact_files(root,m['files'],{'global-enable-only-final-manifest.json'})
    plan=global_plan(root);gp=sha(root/'global-plan.json')
    need(m['global_plan_sha256']==gp and type(m['children']) is list and len(m['children'])==5,'global plan/child pins')
    for e,z in zip(plan['rows'],m['children']):
        need(set(z)=={'run_id','manifest_sha256'} and z['run_id']==e['row']['run_id'],'ordered child pin')
        verify_child(root,e,z['manifest_sha256'],gp)
    return m,plan,gp
def terminal_receipt(child,entry,child_sha,*,historical_static_only=False):
    row=entry['row'];out=child/'jobs'/row['run_id']
    need(out.resolve()==out and {z.name for z in (child/'jobs').iterdir()}=={row['run_id']},'one child job')
    b=read(child/'batch-summary.json');r=read(out/'result.json');t=read(out/'coordinator-terminal-proof.json')
    need(b['row']==t['row']==r['job']==row and b['status']==t['reported_status']==r['status'],'terminal statuses/row')
    need(b['result_sha256']==sha(out/'result.json') and b['terminal_sha256']==sha(out/'coordinator-terminal-proof.json') and b['no_retry'] is True and b['formal_gate_credit'] is False,'actual artifact digests')
    need(t['authorization'] is False and t['formal_gate_credit'] is False and t['errors']=={} and t['process_pass'] is True and t['db_exact'] is True and t['process']['pass'] is True and t['process']['failures']==[] and t['disk']['semantic_disk_exact'] is True and t['disk']['errors']=={},'independent root process and DB exact')
    need(b['pre']['guard_pass'] is True and b['post']['guard_pass'] is True,'resource guard')
    act=read(child/'root-activation.json');cold=read(child/'root-cold-preflight-first/proof.json');ca=read(child/'cold-admission.json')
    need(act['rows']==[row] and act['execution_authorized'] is True and act['native_memory_authority'] is False and 0<act['expires_at']-act['issued_at']<=900,'root activation')
    need(cold['success'] is True and cold['source_free'] is True and cold['model_request'] is False and cold['authorization'] is False and 60<=cold['cold_elapsed_seconds']<=100,'read-only cold')
    need(ca['activation_sha256']==sha(child/'root-activation.json') and ca['preflight_sha256']==sha(child/'root-cold-preflight-first/proof.json') and ca['frozen_manifest_sha256']==child_sha and 0<=ca['freshness_seconds']<=30 and ca['no_retry'] is True,'fresh exact approval receipts')
    need(0<=act['issued_at']-cold['finished_wall']<=30,'cold-to-activation')
    pins=read(child/'enable-only-final-manifest.json')['files']
    for role,z in act['artifacts'].items():
        path=Path(z['path']);need(path.parent==child or path.is_relative_to(child),'activation artifact scope')
        rel=path.relative_to(child).as_posix()
        need(sha(path)==z['sha256'] and (role=='cold_proof' or pins.get(rel)==z['sha256']),'exact static activation artifact pin')
    # Physical directory set must be exactly settled native record set; root independently checked actual raw SSE/worker receipts.
    records=r['settled_records'];need(type(records) is list,'settled records')
    stages={'r197n-'+z['lease']['nonce'][:28] for z in records}
    need(len(stages)==len(records) and {z.name for z in (child/'dynamic').iterdir()}==stages and {z.name.removeprefix('run-') for z in child.glob('run-r197n-*')}==stages,'exact physical stage directories')
    need((historical_static_only or r['model_request_count']==len(records)) and b['model_request_count']==len(records) and all((child/('run-'+s)/'raw-index.json').is_file() and (child/('run-'+s)/'prepost-sent.json').is_file() for s in stages),'physical send count')
    status=r['status'];count=len(records)
    writes=t['disk']['v4']['tables']['memory_items']['count'];need(writes==r['native_final']['memory_items']['count'],'independent write count')
    need(not r['failures'],'host failures never pass')
    if status=='valid_pending_no_write':need(count>0 and r['outcome']=='pending' and (r['terminal_records'] or any(x.get('event')=='review_complete_no_auto_authority' for x in r['trace'])),'explicit semantic terminal only')
    if status in ('valid_zero_request_scope_unsupported','valid_zero_request_settings_no_save'):need(count==0 and r['model_request_count']==0 and r['actual_model_native_nine'] is False and r['zero_terminal']['authorization'] is False,'explicit separately root-validated zero terminal')
    receipt=dict(row=row,status=status,process_pass=True,db_exact=True,model_request_count=count,settled_count=count,native_write_count=writes,technical_unknown=False,verified_receipts=True)
    if status!='recent_committed_exact_native_readback' and not historical_static_only:
        need(t['disk']['recent_nonexistent']=={'past':0,'past_web_sources':0,'owner_retention_decisions':0},'nonrecent exact empty recent DB proof')
    if status=='recent_committed_exact_native_readback':
        recent=t['disk']['recent'];native=r['recent_native']['receipt'];projection=native['projection']
        psha=hashlib.sha256(json.dumps(projection,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
        need(set(recent)=={'schema','source_id','past_count','source_link_count','retention_decision_count','expires_at','projection_sha256','durable_write_authorized'} and recent['schema']=='r206-root-recent-disk-readback-v1' and recent['source_id']==r['source_id']==projection['source_id'] and recent['projection_sha256']==psha and recent['expires_at']==projection['expires_at'] and all(type(recent[k]) is int and recent[k]==1 for k in ('past_count','source_link_count','retention_decision_count')) and recent['durable_write_authorized'] is False and writes==0 and count==9 and native['permit_consumed'] is True and native['recent_commit_count']==1 and native['durable_write_authorized'] is False,'exact independently proven recent-only DB terminal')
        receipt.update(recent_root_exact=True,recent_write_count=1)
    return receipt
def proc_identity(pid):
    raw=Path('/proc',str(pid),'stat').read_text();a=raw.rsplit(')',1)[1].split()
    return {'pid':pid,'ppid':int(a[1]),'pgrp':int(a[2]),'sid':int(a[3]),'start':a[19]}
def run_prewait(log,index,approved,started):
    manifest=P/'global-enable-only-final-manifest.json';need(sha(manifest)==approved,'approved global manifest before prewait')
    pins=read(manifest)['files']
    for name in ('global_wrapper_DISABLED.py','allocator_offline.py','precold_policy.py','precold_child_DISABLED.py','precold_verify_offline.py','sample_adapter_DISABLED.py'):
        need(pins.get(name)==sha(P/name),'exact static prewait dependency '+name)
    remaining=MAX_WALL_SECONDS-(time.monotonic()-started)
    need(remaining>CHILD_RESERVE+5,'insufficient prewait+child global horizon')
    out=log/f'prewait-{index+1:02d}';need(not out.exists(),'one prewait only')
    parent=proc_identity(os.getpid())
    argv=[str(PY),'-B',str(P/'precold_child_DISABLED.py'),'--source-free-precold','--parent-pid',str(parent['pid']),'--parent-start',parent['start'],'--global-start',str(started),'--approved-sha',approved,'--output',str(out)]
    proc=subprocess.Popen(argv,cwd=P,start_new_session=True,env={'HOME':str(P),'PATH':'/usr/bin:/bin','PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'})
    try:
        child=proc_identity(proc.pid);need(child['ppid']==parent['pid'] and child['pid']==child['pgrp']==child['sid'],'exact owned prewait startup')
        rc=proc.wait(timeout=min(WAIT_CAP+5,remaining-CHILD_RESERVE))
        need(rc==0,'precold helper failed, no child launch')
    except BaseException:
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=3)
            except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=1)
        raise
    try:os.killpg(proc.pid,0)
    except ProcessLookupError:pass
    else:raise RuntimeError('prewait process group not terminal')
    proof=read(out/'proof.json')
    need(verify_precold(proof,approved,started,parent,child,time.monotonic(),Path('/proc/sys/kernel/random/boot_id').read_text().strip()) is True,'independent exact precold proof')
    return proof,sha(out/'proof.json')
def run_one(child,child_sha,remaining,on_started):
    # Only exact pinned launcher, no extra shell. Cold+activation inside child.
    need(remaining>=CHILD_WALL_RESERVE,'insufficient bounded wall time')
    argv=[str(PY),'-B',str(child/'launch-one-native-nine.py'),'--user-approved-one-native-nine','--manifest-sha',child_sha]
    proc=subprocess.Popen(argv,cwd=child,start_new_session=True,env={'HOME':str(child),'PATH':'/usr/bin:/bin','PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'})
    try:
        on_started(proc.pid)
        return proc.wait(timeout=min(remaining-5,CHILD_WALL_RESERVE-5))
    except BaseException:
        # Retained child only; no arbitrary process lookup or service termination. Unknown stops batch.
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=3)
            except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=1)
        raise
def main():
    need(GLOBAL_ENABLED is True,'global wrapper hard disabled')
    need(len(sys.argv)==4 and sys.argv[1:3]==[MARKER,'--manifest-sha'] and re.fullmatch('[a-f0-9]{64}',sys.argv[3]),'fresh explicit global authorization')
    approved=sys.argv[3];started=time.monotonic()
    m,plan,gp=verify_global(P,approved)
    state=initial(approved,sha(P/'global-enable-only-final-manifest.json'),started)
    log=P/'global-attempt';log.mkdir(mode=0o700,exist_ok=False)
    rows=[dict(row=e['row'],status='unattempted') for e in plan['rows']]
    errors=[]
    try:
        for i,(e,z) in enumerate(zip(plan['rows'],m['children'])):
            now=time.monotonic();remaining=MAX_WALL_SECONDS-(now-started)
            need(remaining>=CHILD_WALL_RESERVE,'insufficient remaining global horizon incl cold')
            child=verify_child(P,e,z['manifest_sha256'],gp)
            rows[i]['prewait_status']='started_source_free'
            prewait,proof_sha=run_prewait(log,i,approved,started)
            now=time.monotonic();need(0<=now-prewait['token']['issued']<=TOKEN_FRESH and MAX_WALL_SECONDS-(now-started)>=CHILD_RESERVE,'precold proof stale before admission')
            rows[i].update(prewait_status='source_free_cold_ready',prewait_proof_sha256=proof_sha)
            state=admit(state,plan,i,now,sha(P/'global-enable-only-final-manifest.json'))
            # Persist reservation before the first child launch.
            put(log/f'{i+1:02d}-admitted.json',dict(row=e['row'],reserved=state.reserved,started_monotonic=now,precold_proof_sha256=proof_sha,no_retry=True))
            rows[i]['status']='reserved_not_started'
            need(0<=time.monotonic()-prewait['token']['issued']<=TOKEN_FRESH,'precold token stale before child launch')
            def child_started(pid):
                rows[i]['status']='attempted_unknown'
                put(log/f'{i+1:02d}-child-started.json',dict(pid=pid,row=e['row'],started_monotonic=time.monotonic(),no_retry=True))
            rc=run_one(child,z['manifest_sha256'],MAX_WALL_SECONDS-(time.monotonic()-started),child_started)
            need(rc==0,'child failure, stop remaining')
            receipt=terminal_receipt(child,e,z['manifest_sha256'])
            state=settle(state,plan,i,receipt,time.monotonic())
            need(state.next_index==i+1,'allocator refused technical/unsafe result')
            rows[i].update(status=receipt['status'],model_request_count=receipt['model_request_count'],terminal_sha256=sha(child/'jobs'/e['row']['run_id']/'coordinator-terminal-proof.json'))
            put(log/f'{i+1:02d}-terminal.json',receipt)
    except BaseException as exc:
        errors.append({'type':type(exc).__name__,'reason':str(exc)[:220]})
    finally:
        elapsed=time.monotonic()-started
        ok=not errors and state.next_index==5 and state.observed<=36 and elapsed<=3600
        put(log/'global-summary.json',dict(rows=rows,denominator=5,all_verified=ok,errors=errors,reserved_model_requests=state.reserved,verified_model_requests=state.observed,elapsed_seconds=elapsed,no_retry=True,formal_gate_credit=False))
    return 0 if ok else 2
if __name__=='__main__':raise SystemExit(main())
