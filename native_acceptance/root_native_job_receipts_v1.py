"""Root-side physical stage receipt and exact process identity derivation."""
from pathlib import Path
import hashlib,json,re,importlib.util
import root_complete_receipts_v1 as R
from zero_terminal_v4 import validate_zero,validate_bootstrap,ZERO_STATUSES
from root_recent_readback_v3_DISABLED import STATUS as RECENT_STATUS,verify_host as verify_recent_host
from root_recent_scope_independent_v1 import rebuild as rebuild_recent_scope
P=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location("r197_root_physical",P/"native-prefix-physical-v1.py")
PF=importlib.util.module_from_spec(sp);sp.loader.exec_module(PF)
def need(v,msg):
 if v is not True:raise ValueError(msg)
def read(p,scope,h=None):return PF.read(p,scope,h)
def parse(p,scope,h=None):return PF.parse(read(p,scope,h))
def identity(z):return {"pid":z["pid"],"start":str(z["start"])}
def derive(root,job,out,result,host,*,case=None,row_permission=None):
 root=Path(root).resolve();out=Path(out).resolve()
 need(validate_bootstrap(out,result)==host["pid"] and result.get("denials")==[],"exact actual host bootstrap/denials")
 jobsha=PF.dig({"row":job["row"],"admission_sha256":job["admission_sha256"],"activation_sha256":job["activation_sha256"],"batch_plan_sha256":job["admission"]["plan_sha256"]})
 need(result['terminal_state']['recent_permit_absent'] is True,'recent permit remains')
 if result.get('status')!=RECENT_STATUS:
  need(result['terminal_state']['recent_commit_attempts']==0 and result.get('recent_records')==[],'nonrecent result has attempted recent write')
 else:
  need(result.get('recent_records')==[result['recent_native']],'exact single recent record')
 records=result["settled_records"];issued=[x for x in result["trace"] if x.get("event")=="issued"];running=[x for x in result["trace"] if x.get("event")=="running"];settled=[x for x in result["trace"] if x.get("event")=="settled"]
 if result.get('status') in ZERO_STATUSES:
  validate_zero(out,job,result,case,row_permission)
  need(records==issued==running==settled==[],"zero terminal has stage artifacts")
  need(not list(out.glob("readiness-child-*.json")) and not list(out.glob("readiness-parent-*.json")) and not list((root/"dynamic").iterdir()) and not list(root.glob("run-r197n-*")),"unexpected zero terminal transport artifact")
  return [],[],[],[R.exact_id(host)]
 need(type(records) is list and len(records)==len(issued)==len(running)==len(settled)>0,"missing stage receipt")
 stages=list(R.STAGES[:len(records)]);starts=[];ends=[];ready_paths=set()
 for i,(record,t1,t2,t3) in enumerate(zip(records,issued,running,settled)):
  le=record["lease"];nonce=le["nonce"];stage=stages[i]
  need(le["stage"]==t1["stage"]==t2["stage"]==t3["stage"]==stage and nonce==t1["nonce"]==t2["nonce"]==t3["nonce"] and t2["plan_sha"]==record["plan_sha"] and t3["artifact_sha"]==record["artifact_sha"] and t3["raw_sha"]==record["raw_sha"] and t3["at"]==record["settled_at"],"native host trace vs settlement")
  parsed=PF.verify(root,record,jobsha);stem="r197n-"+nonce[:28];d=root/"dynamic"/stem;q=root/("run-"+stem);a=record["artifact_manifest"]
  gi=parse(q/"guard-identity.json",root);guard=identity(gi["guard"]);need(gi["host_pid"]==host["pid"] and str(gi["host_start"])==host["start"] and gi["guard"]["ppid"]==host["pid"] and gi["nonce"]==nonce,"actual guard startup")
  telemetry=[PF.parse(x) for x in parsed["telemetry"].decode().splitlines()];w,=[x for x in telemetry if x.get("phase")=="worker-start"]
  worker=identity(w);need(w["parent"]==guard["pid"],"actual worker startup")
  ready=parse(d/"readiness-link.json",root,a["readiness_link_sha256"])["readiness"];pc=Path(ready["child_path"]);pp=Path(ready["parent_path"])
  need(pc.parent==out and pp.parent==out and pc not in ready_paths and pp not in ready_paths,"missing or reused readiness receipt")
  ready_paths.update((pc,pp));rc=parse(pc,root,ready["child_sha256"]);rp=parse(pp,root,ready["parent_sha256"])
  child=identity(rp["child"]);need(identity(rc["child"])==child and rc["child"]["ppid"]==host["pid"] and rp["child_exit"]==0 and rp["child_group_empty"] is True and rp["child_proof_sha256"]==ready["child_sha256"],"actual readiness identity")
  owned=parsed["owned"];need(owned["guard_exit"]==0 and owned["all_owned_groups_absent"] is True and owned["authorization"] is False,"owned exit record")
  starts.append({"stage":stage,"nonce":nonce,"guard_process":guard,"readiness_child":child,"worker_identities":[worker]})
  ends.append({"stage":stage,"nonce":nonce,"guard_process":owned["guard_process"],"readiness_child":owned["readiness_child"],"worker_identities":owned["worker_identities"]})
 # Reject orphan/unlisted readiness directories under this one job and any extra guard run/plan.
 need(set(out.glob("readiness-child-*.json"))|set(out.glob("readiness-parent-*.json"))==ready_paths,"readiness receipts not exact")
 expected={"r197n-"+z["lease"]["nonce"][:28] for z in records}
 need({z.name for z in (root/"dynamic").iterdir()}==expected and {z.name.removeprefix("run-") for z in root.glob("run-r197n-*")}==expected,"unexpected stage directories")
 if result.get("status")==RECENT_STATUS:
  verify_recent_host(out,job,result,case,row_permission,lambda stage,record,prior: bool(PF.verify(root,record,jobsha)),verify_scope=lambda delivery:rebuild_recent_scope(root,job,result,case,delivery,PF,jobsha))
 return starts,ends,stages,R.derive_owned(host,starts,ends,expected_stages=stages)
