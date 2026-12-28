"""Independent exact native disk readback for a new isolated candidate.
No model, DB mutation, or process action. Does not infer commit success from
host table counts or caller-supplied expected tables."""
import pathlib,sqlite3,json,hashlib
import root_terminal_offline_v1 as A
from zero_terminal_v4 import ZERO_STATUSES,ZERO_SETTINGS,RECENT
from root_recent_readback_v3_DISABLED import STATUS as RECENT_STATUS,verify_recent_disk
def need(v,m):
 if v is not True:raise ValueError(m)
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def conn(scope,p):
 p=pathlib.Path(p);scope=pathlib.Path(scope).resolve()
 need(p.is_file() and p.resolve()==p and p.is_relative_to(scope) and not any(pathlib.Path(str(p)+s).exists() for s in ("-journal","-wal","-shm")),"DB isolation/sidecar")
 c=sqlite3.connect(p.as_uri()+"?mode=ro&immutable=1",uri=True);c.row_factory=sqlite3.Row
 need(c.execute("PRAGMA quick_check").fetchone()[0]=="ok","DB integrity")
 return c
def independent(scope,host_result,case):
 scope=pathlib.Path(scope).resolve();v4=scope/"fixture/app/source/knowledge_base/memory4.sqlite3";ctx=scope/"fixture/app/source/owner/context.sqlite3"
 # First independently read even if host result absent/unknown; preserve this partial data.
 report={"v4":None,"context":None,"semantic_disk_exact":False,"errors":{}}
 try:
  report["v4"]=A.database(scope,v4)
 except Exception as e:report["errors"]["v4"]={"type":type(e).__name__,"reason":str(e)[:160]}
 try:
  with conn(scope,ctx) as c:
   refs=[dict(x) for x in c.execute("SELECT * FROM owner_source_refs ORDER BY span_start,span_end")]
  report["context"]={"source_refs_count":len(refs),"source_refs_sha256":sha(A.canon(refs)),"db_sha256":hashlib.sha256(ctx.read_bytes()).hexdigest(),"quick_check":"ok"}
 except Exception as e:report["errors"]["context"]={"type":type(e).__name__,"reason":str(e)[:160]}
 if report["errors"] or type(host_result) is not dict:return report
 try:
  need(case["source_sha256"]==sha(case["text"]),"source-only case changed")
  counts=report["v4"]["tables"]
  needs_pending=host_result.get("status") in ("valid_pending_no_write",RECENT_STATUS)+ZERO_STATUSES
  if host_result.get("status")!=RECENT_STATUS:
   with conn(scope,ctx) as db:
    recent_counts={k:db.execute("SELECT count(*) FROM "+k).fetchone()[0] for k in RECENT}
   need(all(type(v) is int and v==0 for v in recent_counts.values()),"nonrecent terminal changed actual recent context")
   report["recent_nonexistent"]=recent_counts
  with conn(scope,v4) as c:
   meta={x["key"]:x["value"] for x in c.execute("SELECT * FROM memory_meta")}
   extra={t:c.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("memory_candidates","memory_usage_events","memory_tombstones")}
   need(all(v==0 for v in extra.values()),"unexpected memory writes outside original four tables")
   need("schema_version" in meta,"missing native schema metadata")
   initial_expected={k:{"count":0,"sha":sha(A.canon([]))} for k in ("memory_items","memory_evidence","memory_versions")}
   initial_expected["memory_meta"]={"count":1,"sha":sha(A.canon([["schema_version",meta["schema_version"]]]))}
   need(host_result["native_initial"]==initial_expected,"initial empty native ledger mismatch")
   if needs_pending:
    need([counts[k]["count"] for k in A.TABLES]==[0,0,0,1] and set(meta)=={"schema_version"} and not refs,"pending changed native state")
    need(host_result["native_initial"]==host_result["native_after_review"]==host_result["native_final"]==counts,"pending DB differs from actual host snapshot")
    if host_result.get("status")==RECENT_STATUS:
     report["recent"]=verify_recent_disk(conn,scope,ctx,host_result,case)
    if host_result.get("status")==ZERO_SETTINGS:
     with conn(scope,ctx) as c:need(all(c.execute("SELECT count(*) FROM "+t).fetchone()[0]==0 for t in RECENT),"settings no-save actual recent context not empty")
   elif host_result.get("status")=="committed_exact_native_readback":
    # Source ID from exact authority and original algorithm, not host count/label.
    pr,=host_result["proof_records"];proof=pr["proof"];binding=json.loads(proof["binding_json"]);au=json.loads(proof["authority_json"])
    source_id=sha(json.dumps(["web",binding["subject"],binding["session"],binding["message"]]))
    need(source_id==host_result["source_id"] and binding["digest"]==case["source_sha256"]==au["source_sha256"],"actual source binding")
    key="owner_group:"+sha(json.dumps(["owner_group_v1",source_id],ensure_ascii=False,separators=(",",":")))
    need(set(meta)=={"schema_version",key} and [counts[k]["count"] for k in A.TABLES]==[1,2,1,2],"native transaction table cardinality")
    rec=json.loads(meta[key]);item,=list(c.execute("SELECT * FROM memory_items"));item=dict(item);evidence=[dict(x) for x in c.execute("SELECT * FROM memory_evidence ORDER BY quote_start,quote_end")];version,=list(c.execute("SELECT * FROM memory_versions"));version=dict(version)
    need(rec==host_result["native"]["receipt"] and rec["complete"] is True and rec["items"]==[[item["id"],1]],"exact commit record")
    md=json.loads(item["metadata_json"]);typed=md["owner_group"]["typed_auto_v1"]
    need(typed==rec["automatic_evidence"] and typed["execution_mode"]=="synthetic_real_model_guarded_host_strict_split_v1" and typed["source_sha"]==case["source_sha256"] and typed["source_id"]==source_id and typed["decision_sha"]==sha(A.canon(proof)),"exact native evidence metadata")
    need(item["kind"]=="knowledge" and item["authority"]=="observed" and item["lifecycle"]=="active" and item["revision"]==1 and md["owner_automatic"] is True and item["canonical_text"]==proof["body"] and sha(item["canonical_text"])==typed["body_sha"]==rec["automatic_record"]["body_sha"],"exact committed body")
    env=json.loads(proof["review_json"]);spans=typed["evidence_spans"];need(len(spans)==len(evidence)==len(refs)==2,"native evidence/index cardinality")
    for a,b,e,x in zip(spans,env["evidence"],evidence,refs):
     lo,hi=a["start"],a["end"];quote=case["text"][lo:hi]
     need(type(lo) is int and type(hi) is int and 0<=lo<hi<=len(case["text"]) and quote==b["quote"]==e["quote"] and sha(quote)==a["quote_sha"] and (e["quote_start"],e["quote_end"],e["source_type"],e["source_id"],e["role"],e["memory_id"])==(lo,hi,"user_message","web:"+source_id,"assertion",item["id"]),"exact source quote evidence")
     need((x["subject"],x["source_id"],x["purpose"],x["memory_id"],x["revision"],x["span_start"],x["span_end"],x["expires_at"])==(binding["subject"],source_id,"evidence",item["id"],1,lo,hi,typed["reference_until"]),"exact source reference")
    snapshot=json.loads(version["snapshot_json"])
    need(version["memory_id"]==item["id"] and version["revision"]==1 and version["operation"]=="owner_group_create" and snapshot["id"]==item["id"] and snapshot["canonical_text"]==item["canonical_text"] and snapshot["metadata"]["owner_group"]["typed_auto_v1"]==typed and rec["refs"]=={source_id:typed["reference_until"]},"exact native version")
    # The independent DB table hash must also agree with host readback, but
    # only after independently verifying receipt, source and actual body.
    need(counts==host_result["native_final"]==host_result["native_after_review"],"host/native DB discrepancy")
   else:raise ValueError("unknown actual host status")
  need(hashlib.sha256(v4.read_bytes()).hexdigest()==report["v4"]["sha256"] and hashlib.sha256(ctx.read_bytes()).hexdigest()==report["context"]["db_sha256"],"DB changed during independent audit")
  report["semantic_disk_exact"]=True
 except Exception as e:report["errors"]["semantic"]={"type":type(e).__name__,"reason":str(e)[:180]}
 return report
