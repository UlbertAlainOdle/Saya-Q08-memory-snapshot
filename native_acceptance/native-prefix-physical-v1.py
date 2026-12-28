"""Rehash the exact prior stage's files; caller must additionally reparse semantic
and guard counter/transport evidence, and pin job using live root.
No write/launch/authorization; no synthetic or legacy artifacts accepted."""
from pathlib import Path
import hashlib,json,re
def need(v,m):
    if v is not True:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
def dig(x):return sha(canon(x).encode())
def pairs(rows):
    d={}
    for k,v in rows:need(k not in d,"duplicate JSON");d[k]=v
    return d
def parse(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite")))
def read(p,scope,h=None):
    p=Path(p);scope=Path(scope)
    need(p.is_absolute() and p.resolve()==p and p.is_relative_to(scope) and p.is_file() and 0<p.stat().st_size<=8*1024*1024,"exact prior artifact path")
    b=p.read_bytes();need(h is None or sha(b)==h,"prior physical artifact hash changed");return b
def verify(root,record,job_sha):
    root=Path(root).resolve();a=record["artifact_manifest"];le=record["lease"];nonce=le["nonce"]
    need(type(nonce) is str and re.fullmatch("[0-9a-f]{32}",nonce) is not None and a["job_sha256"]==job_sha and a["schema"]=="r197-native-host-strict-guard-artifact-v1" and a["stage"]==le["stage"],"prior job/scope/stage")
    stem="r197n-"+nonce[:28];d=root/"dynamic"/stem;q=root/("run-"+stem)
    need(d.is_dir() and q.is_dir() and d.resolve()==d and q.resolve()==q,"prior isolated artifact directories")
    manifest=parse(read(d/"strict-artifact.json",root));settled=parse(read(d/"settled.json",root))
    need(manifest==a and dig(manifest)==record["artifact_sha"] and settled==record["settlement"],"prior real settlement receipt mismatch")
    callback=parse(read(d/"native-settle-callback.json",root))
    expect={"nonce":nonce,"lease_sha256":dig(le),"plan_sha256":record["plan_sha"],"artifact_sha256":record["artifact_sha"],"raw_sha256":record["raw_sha"],"native_settlement":True,"write_authorized":False,"settled_at":record["settled_at"]}
    need(canon(callback)==canon(expect),"prior native host callback changed")
    need(parse(read(d/"prepared.json",root))==record["prepared"] and read(d/"wire.json",root,a["wire_sha256"]).decode()==record["wire_json"],"prior prepared/wire bytes")
    plan=parse(read(d/"plan.json",root,a["plan_sha256"]));need(plan["schema"]=="r197-native-host-strict-wire-plan-v1" and len(plan["cases"])==1,"prior plan mode");row=plan["cases"][0]
    need(row["id"]==stem and row["lane"]==le["stage"] and row["sha256"]==a["wire_sha256"],"prior plan row")
    b=parse(read(root/row["binding"],root,row["binding_sha256"]))
    need(b["lease"]==le and b["stage"]==le["stage"] and b["source_sha256"]==record["prepared"]["source_sha256"],"prior frozen binding")
    for filename,key in (("prepared.json","prepared_sha256"),("scope-proof.json","scope_sha256"),("review-context.json","context_sha256")):read(d/filename,root,b[key])
    owned=parse(read(d/"owned-exit.json",root,a["owned_exit_sha256"]));read(d/"readiness-link.json",root,a["readiness_link_sha256"])
    index=parse(read(q/"raw-index.json",root,a["raw_index_sha256"]))
    need(index["no_retry"] is True and index["stop_reason"] is None and index["plan_sha"]==record["plan_sha"] and len(index["complete"])==1,"prior guard complete state")
    meta=parse(read(q/(stem+".meta.json"),root,a["meta_sha256"]));raw=read(q/(stem+".raw.sse"),root,a["raw_sse_sha256"])
    need(meta["content"]==record["raw"] and meta["raw_sha256"]==a["raw_sse_sha256"] and meta["status"]==200 and meta["done_count"]==1 and meta["finish"]=="stop" and meta["error"] is None,"prior transcript exact content")
    c=index["complete"][0];need(c["request_sha256"]==a["wire_sha256"] and c["raw_sha256"]==a["raw_sse_sha256"] and c["meta_sha256"]==a["meta_sha256"] and c["classification"]=="ordinary_positive_attribution_counter_window","prior guard index attribution")
    read(q/(stem+".request.json"),root,a["wire_sha256"]);tele=read(q/"telemetry.jsonl",root,a["telemetry_sha256"])
    for name,key in (("prepost-request.json","prepost_request_sha256"),("prepost-grant.json","prepost_grant_sha256"),("prepost-sent.json","prepost_sent_sha256"),("prepost-host-confirm.json","prepost_host_confirm_sha256")):read(q/name,root,a[key])
    job=parse(read(d/"job-link.json",root));need(job["nonce"]==nonce and job["stage"]==le["stage"] and job["guard_plan_sha256"]==a["plan_sha256"],"prior native job link")
    job_exact={k:job[k] for k in ("admission_sha256","batch_plan_sha256","activation_sha256")}
    job_exact["row"]={k:job[k] for k in ("run_id","arm","case_id","source_sha256")}
    need(dig(job_exact)==job_sha,"prior job digest")
    # Independently cross-bind the historical prePOST grant to the actual job,
    # plan, lease and owned worker; self-consistent detached receipts are rejected.
    guard_bytes=read(q/"guard-identity.json",root);gi=parse(guard_bytes);guard=gi["guard"]
    events=[parse(z) for z in tele.decode().splitlines()]
    starts=[z for z in events if z.get("phase")=="worker-start"];need(len(starts)==1,"prior actual worker start count")
    worker=starts[0];job_link_sha=sha(read(d/"job-link.json",root))
    binding={"job_link_sha256":job_link_sha,"admission_sha256":job["admission_sha256"],"activation_sha256":job["activation_sha256"],"activation_expires_at":b["activation_deadline"]}
    need(gi["schema"]=="r189-native-owned-guard-identity-v1" and gi["job_binding"]==binding and gi["nonce"]==nonce and gi["lease_sha256"]==a["lease_sha256"] and gi["plan_sha256"]==a["plan_sha256"] and gi["host_pid"]==b["host_pid"] and str(gi["host_start"])==b["host_start"] and guard["ppid"]==b["host_pid"] and guard["pgrp"]==guard["sid"]==guard["pid"],"prior owned guard identity")
    need(worker["guard_identity_sha256"]==sha(guard_bytes) and worker["job_link_sha256"]==job_link_sha and worker["activation_sha256"]==job["activation_sha256"] and worker["parent"]==guard["pid"] and worker["pgrp"]==worker["sid"]==worker["pid"] and worker["wire_sha"]==a["wire_sha256"],"prior worker identity")
    req=parse(read(q/"prepost-request.json",root,a["prepost_request_sha256"]))
    expected={"protocol":"r194-I-prepost-v1","nonce":nonce,"wire_sha":a["wire_sha256"],"lease_sha":a["lease_sha256"],"plan_sha":a["plan_sha256"],"activation_sha":job["activation_sha256"],"source_sha":b["source_sha256"],"guard_pid":guard["pid"],"guard_start":str(guard["start"]),"worker_pid":worker["pid"],"worker_start":str(worker["start"])}
    need(set(req)==set(expected)|{"request_ns"} and canon({k:req[k] for k in expected})==canon(expected),"prior prePOST exact job/lease/owned worker")
    topology_path=q/(stem+".meta.topology.json")
    topbytes=read(topology_path,root,meta["worker_topology_sha256"]);top=parse(topbytes)
    need(top["job_link_sha256"]==job_link_sha and top["activation_sha256"]==job["activation_sha256"] and top["nonce"]==nonce and top["wire_sha"]==a["wire_sha256"] and (top["pid"],str(top["start"]))==(worker["pid"],str(worker["start"])) and sum(z.get("phase")=="worker-prepost-topology-verified" and z.get("sha")==sha(topbytes) for z in events)==1,"prior topology receipt link")
    expected_guard={"pid":guard["pid"],"start":str(guard["start"])}
    expected_worker={"pid":worker["pid"],"start":str(worker["start"])}
    need(owned["guard_process"]==expected_guard and owned["worker_identities"]==[expected_worker] and owned["guard_exit"]==0 and owned["all_owned_groups_absent"] is True and owned["authorization"] is False and meta["exit_identity"]==expected_worker,"prior owned exit identity")
    return {"directory":str(q),"raw":raw,"meta":meta,"telemetry":tele,"owned":owned,"index":index,"row":row}
