"""Root independent recent scope and all nine semantic/settlement proof checks.
Reads only independently verified source and exact frozen artifacts. No requests,
host mount, writes or authority. Source package must match detached activation pin.
"""
from pathlib import Path
from dataclasses import asdict
import hashlib,json,re,sys,importlib
def need(v,msg):
 if v is not True:raise ValueError(msg)
def load_pinned(root,job,PF):
 root=Path(root).resolve()
 act=PF.parse(PF.read(root/'root-activation.json',root,job['activation_sha256']))
 sm=root/'guard-source-manifest.json';entry=act['artifacts']['guard_sources']
 need(entry['path']==str(sm),'exact independent source manifest path')
 pins=PF.parse(PF.read(sm,root,entry['sha256']))
 source=root/'source';need(source.resolve()==source and source.is_dir(),'exact root source package')
 actual={str(x.relative_to(source)) for x in source.rglob('*.py')}
 need(type(pins) is dict and actual==set(pins),'exact source package Python membership')
 for name,sh in pins.items():
  p=source/name;need(p.resolve()==p and p.is_relative_to(source) and p.is_file() and PF.sha(p.read_bytes())==sh,'root independent source pin changed')
 # Import only the separately pinned guard source package, never host overlay.
 sys.path.insert(0,str(source))
 try:
  E=importlib.import_module('saya_app.services.owner_memory_automatic_evidence')
  NP=importlib.import_module('saya_app.services.owner_memory_native_settled_prefix_v1')
  P=importlib.import_module('saya_app.services.owner_memory_native_host_strict_v1')
  for mod in (E,NP,P,P.SP,P.RW,NP.G,E.L,E.B,E.O,E.G):
   f=Path(mod.__file__).resolve();need(f.is_relative_to(source) and str(f.relative_to(source)) in pins and PF.sha(f.read_bytes())==pins[str(f.relative_to(source))],'root imported exact independent module')
  return E,NP,P
 finally:sys.path.remove(str(source))
def rebuild(root,job,result,case,delivery,PF,jobsha):
 root=Path(root).resolve();E,NP,P=load_pinned(root,job,PF)
 n=result['recent_native'];b=n['binding'];records=result['settled_records']
 need(type(records) is list and len(records)==len(P.STAGES)==9 and b['channel']=='web' and b['subject']==delivery['subject'] and b['session']==delivery['session'] and b['message']==delivery['message'] and b['received']==delivery['source_at'] and b['digest']==delivery['source_sha256']==case['source_sha256']==E.sha(case['text']) and b['source_version']==b['delivery_sha']==delivery['pair_sha256'] and b['admitted_window']==delivery['window_sha256'],'actual source/binding independently verified')
 binding=E.B.BackgroundBinding(**b);at=delivery['source_at']
 # Exact ordinary host load constructs current from original persisted pair;
 # no host-supplied text, spans, or retention deadlines accepted.
 current=E.G.VerifiedSource(binding.message,case['text'],at,at+E.O.TTL,at+E.O.REFERENCE_TTL,False)
 rows=E.L.source_evidence(current);candidate,scope=E.native_scope(current,binding)
 need(candidate is not None and type(rows) is list and len(rows)==2 and [x['id'] for x in rows]==['c1','c2'],'complete independently derived native source')
 need(E.canon(rows)==E.canon(n['source_evidence']) and E.canon(candidate)==E.canon(n['candidate']) and E.canon(scope)==E.canon(n['scope']),'host source spans/candidate/scope differ from independent native reconstruction')
 deadline=min(binding.review_deadline,binding.retention_deadline,current.usable_until,current.reference_until)
 ident=NP.identity(current,binding,jobsha,deadline)
 need(ident.scope_sha256==E.dig(scope) and ident.candidate_sha256==E.dig(candidate),'independent native identity')
 now=n['committed_at'];need(E.finite(now) and now<job['activation_expires_at'] and now<deadline,'recent committed outside exact live source deadline')
 # Full semantic qualification chain, exact wires, leases, raw and settlements.
 state=NP.replay_shape_only(records,current,binding,ident,now=now)
 need(state['recent_complete_shape_only'] is True and state['recent_review_complete_shape_only'] is True and state['eligible_shape_only'] is False and state['pending'] is None and state['real_artifacts_verified'] is False and state['write_authorized'] is False,'independent recent native chain incomplete')
 # Distinct review-only versus write eligibility: root independently reruns
 # I on exact prepared/raw, not host claimed label/candidate.
 first=records[0];trace0=[P.SP.scope_trace_seed(scope)]
 i=P.validate_stage(P.FullStrictPrepared(**first['prepared']),first['raw'],current,binding,{},trace0)
 need(i['auto_importance_candidate'] is True and state['prior']['I']['c1']['v']=='USEFUL' and state['prior']['I']['c2']['v'] in ('USEFUL','UNCERTAIN'),'independent recent importance qualification')
 # Root binds independently reconstructed scope to every preserved actual
 # frozen scope file, stage binding, context prefix and receipt digest.
 for j,r in enumerate(records):
  le=r['lease'];a=r['artifact_manifest'];nonce=le['nonce'];stem='r197n-'+nonce[:28];d=root/'dynamic'/stem
  plan=PF.parse(PF.read(d/'plan.json',root,a['plan_sha256']));row,=plan['cases']
  need(row['id']==stem and row['lane']==P.STAGES[j] and row['binding']==str((d/'binding.json').relative_to(root)),'exact scope plan/binding path')
  stage=PF.parse(PF.read(d/'binding.json',root,row['binding_sha256']))
  frozen=PF.parse(PF.read(d/'scope-proof.json',root,stage['scope_sha256']))
  ctx=PF.parse(PF.read(d/'review-context.json',root,stage['context_sha256']))
  need(E.canon(frozen)==E.canon(scope) and a['scope_proof_sha256']==ident.scope_sha256==E.dig(frozen),'per-stage frozen scope proof differs from independent source')
  need(stage['source_sha256']==binding.digest and stage['candidate_sha256']==ident.candidate_sha256 and stage['grant_binding_sha256']==ident.binding_sha256 and stage['source_deadline']==deadline and stage['activation_deadline']==job['activation_expires_at'] and E.canon(stage['lease'])==E.canon(le),'per-stage scope binding/lease')
  need(E.canon(ctx)==E.canon({'current':asdict(current),'binding':asdict(binding),'job_sha256':jobsha,'records':records[:j],'trace':state['trace'][:j+1],'typed_packet':None}),'per-stage frozen context/prefix mismatch')
 return {'binding':asdict(binding),'candidate':candidate,'rows':rows,'scope':scope,'records':records,'state':state,'independent_scope_sha256':ident.scope_sha256}
