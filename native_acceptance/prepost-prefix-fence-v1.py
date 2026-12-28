"""PrePOST file identity fence for an already independently verified prefix.
No model/transport or authority. Capture before AND after full semantic/artifact
verification. During bounded send grant, recheck exact inode/device/type/size/
mtime/ctime of every frozen file and parent directory. No name exemptions."""
from pathlib import Path
import os,stat
def need(v,m):
 if v is not True:raise ValueError(m)
def fields(p,*,directory=False):
 s=p.lstat();need(stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode),"prepost fence file type")
 return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def capture(paths,root):
 root=Path(root).resolve();res={};parents=set()
 for path in paths:
  p=Path(path);need(p.is_absolute() and p.resolve()==p and p.is_relative_to(root),"prepost fence exact path")
  need(str(p) not in res,"duplicate prepost file")
  res[str(p)]=(False,fields(p))
  # Check every ancestor inside root, not just the leaf. A path may otherwise
  # be resolved through an ancestor symlink swapped during the send window.
  q=p.parent
  while q.is_relative_to(root):
   parents.add(q)
   if q==root:break
   q=q.parent
 for q in sorted(parents):
  need(q.resolve()==q,"prepost fence ancestor path")
  res[str(q)]=(True,fields(q,directory=True))
 return res
def recheck(snapshot):
 need(type(snapshot) is dict and bool(snapshot),"missing prepost fence")
 for name,(directory,expected) in snapshot.items():
  p=Path(name)
  need(fields(p,directory=directory)==expected,"prepost frozen artifact identity changed")
 return True
def paths_for(root,row,context,job_root):
 root=Path(root).resolve();job_root=Path(job_root).resolve();d=(root/row["binding"]).parent
 names=("binding.json","prepared.json","scope-proof.json","review-context.json","wire.json","plan.json","job-link.json","host-start.json")
 paths=[d/n for n in names]
 for rec in context["records"]:
  stem="r197n-"+rec["lease"]["nonce"][:28];d0=root/"dynamic"/stem;q=root/("run-"+stem)
  paths.extend(d0/n for n in names+("strict-artifact.json","settled.json","native-settle-callback.json","owned-exit.json","readiness-link.json"))
  paths.extend(q/n for n in ("raw-index.json",stem+".raw.sse",stem+".meta.json",stem+".request.json",stem+".meta.topology.json","telemetry.jsonl","prepost-request.json","prepost-grant.json","prepost-sent.json","prepost-host-confirm.json","guard-identity.json"))
  # Readiness link itself is included and checked by full original verification.
  import json,hashlib
  link_bytes=(d0/"readiness-link.json").read_bytes()
  need(hashlib.sha256(link_bytes).hexdigest()==rec["artifact_manifest"]["readiness_link_sha256"],"prepost readiness link pin changed")
  link=json.loads(link_bytes);ready=link["readiness"]
  for k in ("child_path","parent_path"):
   p=Path(ready[k]);need(p.parent==job_root,"prepost readiness path changed");paths.append(p)
 # Exact current root admission and activation files. Root gate separately
 # validates byte hashes and live parent identity each call.
 paths.extend((job_root/"job-admission.json",root/"root-activation.json",root/"batch-plan.json"))
 return paths
