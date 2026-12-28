"""Prospective adapter; hard disabled and no executable CLI.
Future independently audited isolated source-free helper process only.
Never import an actual runner before the enable gate. No source/row arguments.
"""
from pathlib import Path
import hashlib,importlib.util,sys,os,fcntl,stat,copy
PREWAIT_RUNTIME_ENABLED=False
PIN='0000000000000000000000000000000000000000000000000000000000000000'
HELPER=Path('/nonexistent/local-user/Dear/.saya-tools/q08-owner-review-2026-12-22/independent-96/new-model-comparison-round1/screening/readonly-readiness-budget-r189-native-activation-disabled-v3b.py')
def need(v,m):
    if not v:raise RuntimeError(m)
class SourceFreeAdapter:
    def __init__(self,sterile_root,lock_fd):
        need(PREWAIT_RUNTIME_ENABLED is True,'r206 pre-cold actual adapter disabled')
        root=Path(sterile_root).resolve()
        need(Path.cwd()==root/'fixture/app/source' and Path(os.environ.get('HOME','/')).resolve()==root/'fixture' and type(lock_fd) is int and lock_fd>=0,'isolated source-free root and external exclusive research lock')
        lockpath=Path('/tmp/saya-q08-model-research.lock');actual=os.fstat(lock_fd);named=lockpath.lstat()
        need(stat.S_ISREG(actual.st_mode) and stat.S_ISREG(named.st_mode) and (actual.st_dev,actual.st_ino)==(named.st_dev,named.st_ino),'exact lock FD identity')
        fcntl.flock(lock_fd,fcntl.LOCK_EX|fcntl.LOCK_NB) # confirm exact exclusive lock, release by helper before original child cold
        need(not HELPER.is_symlink() and HELPER.resolve()==HELPER and hashlib.sha256(HELPER.read_bytes()).hexdigest()==PIN,'exact readiness helper')
        s=importlib.util.spec_from_file_location('r206_get_only_readiness',HELPER);m=importlib.util.module_from_spec(s);sys.modules[s.name]=m;s.loader.exec_module(m)
        tr=m.Transport();sys.addaudithook(tr.audit)
        r=m.load_runner();g=r.old.guardmod();g.PORTS=(18082,);prof,_=r.profile(m.PROFILE,m.PROFILE_SHA)
        r.old.build_opener=tr.opener;g.build_opener=tr.opener
        self.m=m;self.r=r;self.g=g;self.prof=prof;self.tr=tr;self.report={'counter_observations':[]};self.readiness_row=m.readiness_row;self.samples=[]
    def observe(self,baseline):
        m,r,g,prof,tr=self.m,self.r,self.g,self.prof,self.tr
        i=len(tr.calls)
        first=r.old.identity(prof)
        before=m.counter_observation(g,self.report,'prewait-before');r.counter_projection(before)
        x=m.topology.strict_sample(g,r.old,prof,'pre',base=baseline)
        after=m.counter_observation(g,self.report,'prewait-after');r.counter_projection(after)
        last=r.old.identity(prof)
        receipt={'sample':x,'counter_before':before,'counter_after':after,'formal_before':first,'formal_after':last,'transport_calls':list(tr.calls[i:]),'source_free':True,'model_request':False,'authorization':False}
        self.samples.append(copy.deepcopy(receipt));return receipt
    def proof_inputs(self):
        return {'source_free':True,'model_request':False,'authorization':False,'readiness_helper_sha256':PIN,'samples':copy.deepcopy(self.samples),'counter_observations':copy.deepcopy(self.report['counter_observations']),'transport_calls':copy.deepcopy(self.tr.calls),'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip()}
