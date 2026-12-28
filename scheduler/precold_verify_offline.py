"""Pure verification of recorded actual prewait proof. No queries or inference."""
from pathlib import Path
import ast,hashlib,json,math
from dataclasses import asdict
from precold_policy import Prewait,TOKEN_FRESH,CHILD_RESERVE
from sample_adapter_DISABLED import HELPER,PIN
TOPO=HELPER.with_name('tts-off-topology-r188-v1.py')
TOPO_SHA='0000000000000000000000000000000000000000000000000000000000000000'
def need(v,m):
    if not v:raise ValueError(m)
def pure_readiness():
    raw=HELPER.read_bytes();tr=TOPO.read_bytes();need(hashlib.sha256(raw).hexdigest()==PIN and hashlib.sha256(tr).hexdigest()==TOPO_SHA,'original pure readiness pin')
    a=ast.parse(tr);keep={'MAIN_CID','MAIN_GROUP','MAIN','GPU','UNITS','VOICE_CGROUPS','VOICE_PIDS'}
    nodes=[n for n in a.body if (isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in keep for t in n.targets)) or isinstance(n,ast.FunctionDef) and n.name in ('need','expected_unit','validate_snapshot','validate_sample')]
    d={};exec(compile(ast.Module(body=nodes,type_ignores=[]),'<pinned pure topology AST>','exec'),d)
    topology=type('PureTopology',(),{k:staticmethod(d[k]) for k in ('validate_snapshot','validate_sample')})
    node,=[n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='readiness_row']
    env={'math':math,'json':json,'canon':lambda x:json.dumps(x,sort_keys=True,separators=(',',':')),'need':need,'topology':topology}
    exec(compile(ast.Module(body=[node],type_ignores=[]),'<pinned pure readiness AST>','exec'),env);return env['readiness_row'],topology
def verify(proof,approved,global_started,parent,child,now,bootid):
    need(proof['schema']=='r207-source-free-precold-headroom-v1' and proof['approved_sha']==approved and proof['global_started']==global_started and proof['parent_pid']==parent['pid'] and proof['parent_start']==parent['start'] and proof['child']==child and proof['source_free'] is True and proof['model_request'] is False and proof['authorization'] is False and proof['success'] is True and 'error' not in proof,'exact owned source-free prewait proof')
    obs=proof['observations'];need(obs['source_free'] is True and obs['model_request'] is False and obs['authorization'] is False and obs['readiness_helper_sha256']==PIN and obs['boot_id']==bootid,'readiness proof identity')
    samples=obs['samples'];hist=proof['history'];need(type(samples) is list and type(hist) is list and len(samples)==len(hist)>0,'complete history')
    rd,topo=pure_readiness();counters=obs['counter_observations'];need(len(counters)==2*len(samples),'counter observations')
    for i,r in enumerate(samples):
        for k,d in [('before',counters[2*i]),('after',counters[2*i+1])]:
            need(d['kind']=='prewait-'+k and d['counters']==r['counter_'+k] and topo.validate_snapshot(d['topology_before']) and topo.validate_snapshot(d['topology_after']) and d['topology_before']['end_monotonic']<=d['topology_after']['start_monotonic'],'counter topology/ordering')
        need(hist[i]['before']<=counters[2*i]['topology_before']['start_monotonic']<=counters[2*i]['topology_after']['end_monotonic']<=r['sample']['tts_off_verified'][0]['start_monotonic']<=r['sample']['tts_off_verified'][1]['end_monotonic']<=counters[2*i+1]['topology_before']['start_monotonic']<=counters[2*i+1]['topology_after']['end_monotonic']<=hist[i]['after'],'counter sample timing')
    need(obs['transport_calls']==[x for r in samples for x in r['transport_calls']],'complete GET transcript')
    clock=iter([proof['wait_started']]+[t for row in hist for t in (row['before'],row['after'])]);rr=iter(samples)
    pw=Prewait(lambda:next(clock),lambda _:None,lambda _:next(rr),rd,global_started)
    token=pw.wait();need(asdict(token)==proof['token'] and pw.history==hist,'independent original readiness replay')
    need(0<=proof['finished_monotonic']-token.issued<=TOKEN_FRESH and 0<=now-proof['finished_monotonic'] and 0<=now-token.issued<=TOKEN_FRESH and token.global_deadline-now>=CHILD_RESERVE,'fresh token and global horizon')
    return True
