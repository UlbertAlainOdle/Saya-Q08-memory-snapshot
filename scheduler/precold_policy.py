"""Pure prospective r206 pre-cold scheduler. No IO/network/model/clock globals."""
from dataclasses import dataclass
import math
WAIT_CAP=180
CADENCE=5
COLD_STREAK=7
HEADROOM_WINDOW=30
HEADROOM_LOAD=.30
HEADROOM_GPU=42
HEADROOM_ACPI=48
TOKEN_FRESH=5
GLOBAL_CAP=3600
CHILD_RESERVE=1020 # unchanged cold subprocess 115 + root activation 900 + margin
def need(x,msg):
    if x is not True:raise ValueError(msg)
def finite(x):return type(x) in (int,float) and math.isfinite(x)
@dataclass(frozen=True)
class ColdToken:
    issued:float
    global_deadline:float
    sample_count:int
    final_load:float
class Prewait:
    def __init__(self,clock,sleep,observe,readiness_row,global_started):
        self.clock=clock;self.sleep=sleep;self.observe=observe;self.readiness_row=readiness_row
        need(finite(global_started),'global clock')
        self.global_started=global_started;self.token=None;self.used=False;self.attempted=False;self.history=[]
        self.last=global_started
    def now(self):
        n=self.clock();need(finite(n) and n>=self.last,'monotonic clock regressed');self.last=n;return n
    def wait(self):
        need(not self.attempted and self.token is None and not self.used,'one prewait only')
        self.attempted=True
        start=self.now();self.wait_started=start;global_deadline=self.global_started+GLOBAL_CAP
        deadline=min(start+WAIT_CAP,global_deadline-CHILD_RESERVE)
        need(start<deadline,'insufficient remaining global horizon')
        baseline=None;counters=None;streak=0;last_cold=None;first_cold=None
        while True:
            before=self.now();need(before<deadline,'precold wait deadline')
            r=self.observe(baseline);after=self.now();need(after<=deadline,'sample completed beyond deadline')
            need(type(r) is dict and set(r)=={'sample','counter_before','counter_after','formal_before','formal_after','transport_calls','source_free','model_request','authorization'},'source-free sample exact fields')
            need(r['source_free'] is True and r['model_request'] is False and r['authorization'] is False and r['formal_before'] is True and r['formal_after'] is True,'formal source-free identity')
            calls=r['transport_calls'];need(type(calls) is list and bool(calls) and all(type(z) is dict and z.get('method')=='GET' and z.get('port')==18082 and z.get('path') in ('/v1/models','/metrics') and z.get('status')==200 for z in calls),'GET-only exact transport')
            need(r['counter_before']==r['counter_after'] and type(r['counter_before']) in (dict,list) and bool(r['counter_before']),'counter change/unknown')
            if counters is None:counters=r['counter_before']
            need(counters==r['counter_before'],'between-sample counter changed')
            x=r['sample']
            # The independent original helper validates topology, metrics, exact
            # memory/GPU identities and original outer safety thresholds.
            base,cold=self.readiness_row(x,baseline)
            need(type(base) is dict and type(cold) is bool,'original readiness receipt')
            if baseline is None:baseline=base
            else:need(base==baseline,'readiness baseline replaced')
            # Prewait is narrowly warmer-load/temperature only, never busy/unknown.
            need(x['issues']==[] and type(x['gpu']) is list and bool(x['gpu']) and all(type(t) is int and type(u) is int and u==0 for t,u in x['gpu']),'GPU active or sample issue')
            need(type(x['acpi']) is list and bool(x['acpi']) and all(finite(v) and 0<v<60 for v in x['acpi']) and all(0<t<65 for t,u in x['gpu']) and len(x['load'])==3 and all(finite(v) and v>=0 for v in x['load']) and x['load'][0]<2 and type(x['memory']['MemAvailable']) is int and x['memory']['MemAvailable']>=20*1024**3,'original safety envelope')
            need(set(x['metrics'])=={'18082'} and all(type(v['value']) in (int,float) and v['value']==0 for rows in x['metrics'].values() for v in rows),'nonzero running/waiting')
            observed=(max(x['acpi'])<=50 and max(t for t,u in x['gpu'])<=44 and x['load'][0]<=.6)
            need(cold is observed,'original cold classification mismatch')
            headroom=cold and max(x['acpi'])<=HEADROOM_ACPI and max(t for t,u in x['gpu'])<=HEADROOM_GPU and x['load'][0]<=HEADROOM_LOAD
            if headroom:
                if first_cold is None:first_cold=after
                if last_cold is not None:need(before>=last_cold+CADENCE,'cold streak cadence')
                streak+=1;last_cold=after
            else:streak=0;last_cold=None;first_cold=None
            self.history.append({'before':before,'after':after,'classification':'headroom_cold' if headroom else ('margin_not_ready' if cold else 'safe_warm'),'acpi_max':max(x['acpi']),'gpu_max':max(t for t,u in x['gpu']),'load_1min':x['load'][0],'streak':streak})
            if streak>=COLD_STREAK and after-first_cold>=HEADROOM_WINDOW:
                need(global_deadline-after>=CHILD_RESERVE,'insufficient cold+root reservation')
                self.token=ColdToken(after,global_deadline,len(self.history),x['load'][0]);return self.token
            need(after+CADENCE<deadline,'precold wait deadline before next sample')
            self.sleep(CADENCE)
    def consume(self,token):
        # Caller must persist unrepeatable child admission/reservation only after success.
        now=self.now();need(self.token is token and not self.used and 0<=now-token.issued<=TOKEN_FRESH and token.global_deadline-now>=CHILD_RESERVE,'missing/stale/used precold token or insufficient horizon')
        self.used=True;return True
