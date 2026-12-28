"""Prospective exact outside-process identity proof, not name allowlisting.
Keep v2 all failures except the *single* new-readable-identity failure where
stable unrelated pre-root parent/session/cgroup and complete ancestry prove
outside. Unknown, unreadable, reused, orphaned or potentially owned stay fail."""
import pathlib,os,time,math,copy
import process_attribution_v2 as V
identity=V.identity;ancestor=V.ancestor
def ticks():
 return math.ceil(time.clock_gettime(time.CLOCK_BOOTTIME)*os.sysconf("SC_CLK_TCK"))
def capture_ticks():return ticks()
def snapshot(scope,host_path,*,root=pathlib.Path("/proc"),uid=None,root_pid=None):
 root=pathlib.Path(root);started=ticks()
 snap=V.snapshot(scope,host_path,root=root,uid=uid,root_pid=root_pid)
 for key,row in list(snap["rows"].items()):
  if snap["uid"] not in row["uids"]:
   row["exe"]=None;continue
  pid=row["pid"];d=root/key
  try:
   row["exe"]=V.field(lambda:os.fsencode(os.readlink(d/"exe")),lambda b:pathlib.Path(os.fsdecode(b)).is_relative_to(pathlib.Path(snap["scope"])))
   check=V.stat(root,pid)
   if check is None:del snap["rows"][key];continue
   V.need(all(row[k]==check[k] for k in ("pid","start","ppid","pgrp","sid")),"identity changed while reading exe")
  except (ValueError,OSError,TypeError) as e:
   if not V.same_pid(root,pid):del snap["rows"][key];continue
   snap["unknown"].append({"pid":pid,"start":row["start"],"field":"exe","errno":getattr(e,"errno",None),"reason":str(e)[:120]})
 snap["capture_start_ticks"]=started;snap["capture_end_ticks"]=ticks()
 return snap
def readable_outside(x):
 return type(x) is dict and all(type(x.get(k)) is dict and x[k]["status"]=="read" and x[k]["scope_match"] is False and x[k]["errno"] is None for k in ("cwd","cmdline","exe"))
def full_chain(rows,pid):
 seen=set();s=[]
 while pid>0:
  if pid in seen or str(pid) not in rows:return None
  x=rows[str(pid)];seen.add(pid);s.append(x)
  if pid==1:return s if x["ppid"]==0 else None
  pid=x["ppid"]
 return None
def outside_child(before,after,a,owned):
 b=before["rows"];post=after["rows"];root=before["root_pid"];uid=before["uid"];pid=a["pid"];parent=a["ppid"]
 if str(pid) in b or not readable_outside(a) or uid not in a["uids"] or parent<=1:return None
 if not all(type(x.get("capture_end_ticks")) is int for x in (before,after)):return None
 if not before["capture_end_ticks"]<int(a["start"])<=after["capture_end_ticks"]:return None
 oldp=b.get(str(parent));newp=post.get(str(parent));br=b.get(str(root));ar=post.get(str(root))
 if not all(type(x) is dict for x in (oldp,newp,br,ar)):return None
 if not identity(oldp,newp) or not identity(br,ar) or not readable_outside(oldp) or not readable_outside(newp):return None
 if any(oldp[k]!=newp[k] for k in ("cwd","cmdline","exe")):return None
 # Restrict to a stable session leader directly descended from PID 1, not a
 # generic external subtree. Root's complete lineage cannot contain it.
 if oldp["ppid"]!=1 or oldp["pgrp"]!=parent or oldp["sid"]!=parent or int(oldp["start"])>=int(br["start"]):return None
 if a["uids"]!=oldp["uids"] or a["pgrp"]!=parent or a["sid"]!=parent or a["cgroup_sha"]!=oldp["cgroup_sha"] or a["cgroup_sha"]==br["cgroup_sha"]:return None
 ids={x["pid"] for x in owned}|{root}
 if pid in ids or parent in ids or a["pgrp"] in ids or a["sid"] in ids:return None
 bp=full_chain(b,parent);ap=full_chain(post,parent);rb=full_chain(b,root);ra=full_chain(post,root);ac=full_chain(post,pid)
 if any(x is None for x in (bp,ap,rb,ra,ac)):return None
 if [x["pid"] for x in bp]!=[x["pid"] for x in ap] or any(not identity(x,y) for x,y in zip(bp,ap)):return None
 if parent in {x["pid"] for x in rb+ra} or any(x["pid"] in ids for x in ac):return None
 return {"pid":pid,"start":a["start"],"parent_pid":parent,"parent_start":oldp["start"],"pgrp":a["pgrp"],"sid":a["sid"],"cgroup_sha":a["cgroup_sha"],"baseline_end_ticks":before["capture_end_ticks"],"parent_exe_sha":oldp["exe"]["sha"],"child_exe_sha":a["exe"]["sha"],"reason":"new readable child of exact preexisting independent PID1 session leader, no root/owned ancestry or scope match"}
def evaluate(before,after,owned):
 original=V.evaluate(before,after,owned)
 # Do not suppress any unknown field, ancestry, owned group, reused PID, or
 # any other v2 failure. Classify only independently proven external new PID.
 accepted=[];fail=[]
 for f in original["failures"]:
  a=after["rows"].get(str(f.get("pid")))
  if f["reason"]=="new or changed same-UID identity" and a is not None and V.ancestor(after["rows"],a["pid"],before["root_pid"]) is False:
   external=outside_child(before,after,a,owned)
   if external is not None:accepted.append(external);continue
  fail.append(f)
 return {**original,"verified_external_new":accepted,"failures":fail,"pass":not fail,"scope":"prospective only, outside proof not retroactive credit"}
