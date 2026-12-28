"""Prospective exact source-free child. HARD DISABLED; no actual run here."""
from pathlib import Path
import argparse,ctypes,fcntl,hashlib,json,os,re,signal,sys,time
from dataclasses import asdict
P=Path(__file__).resolve().parent
PRECOLD_CHILD_ENABLED=False
def need(x,m):
    if not x:raise RuntimeError(m)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def proc(pid):
    raw=Path('/proc',str(pid),'stat').read_text();a=raw.rsplit(')',1)[1].split()
    return {'pid':pid,'ppid':int(a[1]),'pgrp':int(a[2]),'sid':int(a[3]),'start':a[19]}
def save(p,x):
    with p.open('x',encoding='utf8') as f:json.dump(x,f,sort_keys=True,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
def main():
    need(PRECOLD_CHILD_ENABLED is True,'r206 precold hard disabled')
    a=argparse.ArgumentParser();a.add_argument('--source-free-precold',action='store_true',required=True);a.add_argument('--parent-pid',type=int,required=True);a.add_argument('--parent-start',required=True);a.add_argument('--global-start',type=float,required=True);a.add_argument('--approved-sha',required=True);a.add_argument('--output',required=True);z=a.parse_args()
    need(os.getppid()==z.parent_pid and proc(z.parent_pid)['start']==z.parent_start,'exact retained parent')
    argv=Path('/proc',str(z.parent_pid),'cmdline').read_bytes().decode().rstrip(chr(0)).split(chr(0))
    need(len(argv)==6 and argv[1:]==['-B',str(P/'global_wrapper_DISABLED.py'),'--user-approved-exact-r206-five','--manifest-sha',z.approved_sha],'exact approved global wrapper')
    need(re.fullmatch('[0-9a-f]{64}',z.approved_sha) and sha(P/'global-enable-only-final-manifest.json')==z.approved_sha,'exact approved manifest')
    pins=json.loads((P/'global-enable-only-final-manifest.json').read_bytes())['files']
    for name in ('global_wrapper_DISABLED.py','allocator_offline.py','precold_policy.py','precold_child_DISABLED.py','precold_verify_offline.py','sample_adapter_DISABLED.py'):
        path=P/name;need(path.resolve()==path and not path.is_symlink() and pins.get(name)==sha(path),'exact static prewait dependency '+name)
    from precold_policy import Prewait
    from sample_adapter_DISABLED import SourceFreeAdapter
    out=Path(z.output);need(out.is_absolute() and out.resolve()==out and out.parent==P/'global-attempt' and re.fullmatch('prewait-0[1-5]',out.name),'exclusive source-free path')
    ident=proc(os.getpid());need(ident['ppid']==z.parent_pid and ident['pid']==ident['pgrp']==ident['sid'],'direct owned session')
    libc=ctypes.CDLL(None,use_errno=True);need(libc.prctl(1,signal.SIGTERM,0,0,0)==0 and os.getppid()==z.parent_pid,'parent death fence')
    out.mkdir(mode=0o700,exist_ok=False);cwd=out/'fixture/app/source';cwd.mkdir(parents=True,mode=0o700)
    os.environ.clear();os.environ.update(HOME=str(out/'fixture'),PATH='/usr/bin:/bin',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1');os.chdir(cwd)
    fd=None;adapter=None;wait=None;proof={'schema':'r207-source-free-precold-headroom-v1','approved_sha':z.approved_sha,'parent_pid':z.parent_pid,'parent_start':z.parent_start,'child':ident,'global_started':z.global_start,'source_free':True,'model_request':False,'authorization':False,'success':False}
    try:
        fd=os.open('/tmp/saya-q08-model-research.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600);fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        adapter=SourceFreeAdapter(out,fd)
        wait=Prewait(time.monotonic,time.sleep,adapter.observe,adapter.readiness_row,z.global_start);tok=wait.wait()
        proof.update(success=True,wait_started=wait.wait_started,history=wait.history,token=asdict(tok),observations=adapter.proof_inputs())
    except BaseException as exc:proof['error']={'type':type(exc).__name__,'reason':str(exc)[:200]};raise
    finally:
        if fd is not None:os.close(fd)
        proof['finished_monotonic']=time.monotonic();proof['finished_wall']=time.time()
        save(out/'proof.json',proof)
if __name__=='__main__':main()
