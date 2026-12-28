"""Prospective root process attribution: immutable before/after identity baseline.
No process signal, network, model or writes. Cwd/cmdline never retained, only readability,
hash and job-path match. Unknown new/suspicious same-UID processes hard-stop.
"""
import pathlib,os,hashlib,errno,math,json
def h(x):return hashlib.sha256(x).hexdigest()
def need(ok,msg):
 if not ok:raise ValueError(msg)
def digest(x):return h(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
def same_pid(root,pid):
 p=root/str(pid)
 try:p.stat()
 except FileNotFoundError:return False
 return True
def stat(root,pid):
 p=root/str(pid)
 try:
  left,right=(p/"stat").read_bytes().rsplit(b")",1);z=right.split()
 except FileNotFoundError:
  if not same_pid(root,pid):return None
  raise ValueError("stat missing for existing PID")
 need(left.startswith(str(pid).encode()+b" (") and right.startswith(b" ") and len(z)>=20 and all(z[k].isdigit() for k in (1,2,3,19)),"malformed stat")
 return {"pid":pid,"start":z[19].decode(),"ppid":int(z[1]),"pgrp":int(z[2]),"sid":int(z[3]),"state":z[0].decode()}
def status_uid(p):
 lines=(p/"status").read_bytes().splitlines()
 a=[x for x in lines if x.startswith(b"Uid:")];need(len(a)==1,"UID row missing")
 parts=a[0].split()[1:];need(len(parts)==4 and all(x.isdigit() for x in parts),"UID malformed")
 return [int(x) for x in parts]
def field(fn,matcher):
 try:
  data=fn();need(type(data) is bytes,"invalid field bytes")
  return {"status":"read","sha":h(data),"scope_match":bool(matcher(data)),"errno":None}
 except PermissionError as e:
  need(e.errno in (errno.EACCES,errno.EPERM),"unknown PermissionError errno")
  return {"status":"denied","sha":None,"scope_match":None,"errno":e.errno}
def snapshot(scope,host_path,*,root=pathlib.Path("/proc"),uid=None,root_pid=None):
 root=pathlib.Path(root);uid=os.getuid() if uid is None else uid;root_pid=os.getpid() if root_pid is None else root_pid
 scope=pathlib.Path(scope).resolve();host_path=pathlib.Path(host_path).resolve()
 need(scope.is_absolute() and host_path.is_absolute(),"exact scope")
 rows={};unknown=[]
 boot=(root/"sys/kernel/random/boot_id").read_text().strip()
 for d in root.iterdir():
  if not d.name.isdigit():continue
  pid=int(d.name);a=None;which='stat'
  try:
   a=stat(root,pid)
   if a is None:continue
   which="uid";a["uids"]=status_uid(d);which="cgroup";a["cgroup_sha"]=h((d/"cgroup").read_bytes())
   if uid in a["uids"]:
    which="cwd";a["cwd"]=field(lambda:os.fsencode(os.readlink(d/"cwd")),lambda x:pathlib.Path(os.fsdecode(x)).is_relative_to(scope))
    which="cmdline";a["cmdline"]=field(lambda:(d/"cmdline").read_bytes(),lambda x:any(os.fsencode(scope) in z or z==os.fsencode(host_path) for z in x.split(b"\0")))
   else:a["cwd"]=a["cmdline"]=None
   which="stat_recheck";b=stat(root,pid)
   if b is None:continue
   need(all(a[k]==b[k] for k in ("pid","start","ppid","pgrp","sid")),"identity changed during scan")
   rows[str(pid)]=a
  except (FileNotFoundError,ProcessLookupError,PermissionError,ValueError,OSError) as e:
   if not same_pid(root,pid):continue
   unknown.append({"pid":pid,"start":a.get("start") if type(a) is dict and a.get("pid")==pid else None,"field":which,"errno":getattr(e,"errno",None),"reason":str(e)[:120]})
 return {"boot_id":boot,"uid":uid,"root_pid":root_pid,"scope":str(scope),"host_path":str(host_path),"rows":rows,"unknown":unknown}
def identity(a,b):
 return all(a.get(k)==b.get(k) for k in ("pid","start","ppid","pgrp","sid","uids","cgroup_sha"))
def ancestor(rows,pid,ancestor_pid):
 seen=set()
 while pid>0:
  if pid==ancestor_pid:return True
  if pid in seen:return None
  seen.add(pid);a=rows.get(str(pid))
  if a is None:return None
  if a["ppid"]==pid:return None
  pid=a["ppid"]
 return False
def evaluate(before,after,owned):
 failures=[];expected_denials=[]
 def fail(pid,start,field,err,reason):failures.append({"pid":pid,"start":start,"field":field,"errno":err,"reason":reason})
 if any(before[k]!=after[k] for k in ("boot_id","uid","root_pid","scope","host_path")):fail(None,None,"snapshot",None,"scope/boot/UID/root changed")
 for x in before["unknown"]+after["unknown"]:failures.append(x)
 br=before["rows"];ar=after["rows"];uid=before["uid"];root=before["root_pid"];root_start=br.get(str(root),{}).get("start")
 if root_start is None or not identity(br[str(root)],ar.get(str(root),{})):fail(root,root_start,"root",None,"root process identity changed")
 ids={x["pid"]:x["start"] for x in owned};need(len(ids)==len(owned),"owned identity duplicate")
 for p,st in ids.items():
  if str(p) in ar:fail(p,st,"owned_pid",None,"owned PID still present or reused")
 for key,a in ar.items():
  pid=a["pid"];st=a["start"]
  if a["pgrp"] in ids or a["sid"] in ids:fail(pid,st,"owned_group/session",None,"owned group/session still present")
  if pid==root:continue
  own=uid in a["uids"]
  if not own:continue
  old=br.get(key);desc=ancestor(ar,pid,root)
  if desc is not False:fail(pid,st,"ancestry",None,"experimental descendant or unknown ancestry")
  for f in ("cwd","cmdline"):
   fld=a[f]
   if fld is None:fail(pid,st,f,None,"same-UID field absent");continue
   if fld["scope_match"] is True:fail(pid,st,f,None,"experimental scope match")
   if fld["status"]=="denied":
    oldf=old.get(f) if old else None
    if old is not None and identity(old,a) and ancestor(br,pid,root) is False and oldf is not None and oldf["status"]=="denied" and oldf["errno"]==fld["errno"] and all(a[x]["scope_match"] is not True for x in ("cwd","cmdline")):
     expected_denials.append({"pid":pid,"start":st,"field":f,"errno":fld["errno"],"reason":"same exact preexisting identity, same cgroup/ancestry, independently outside root tree"})
    else:fail(pid,st,f,fld["errno"],"unreadable identity not proven preexisting outside experiment")
   elif fld["status"]!="read":fail(pid,st,f,fld.get("errno"),"unknown field status")
  # For a single controlled experiment, any new same-UID live process is unknown
  # until independently proven outside scope. A readable unrelated cmdline alone
  # cannot prove an orphan with altered cwd/argv was never an experiment child.
  if old is None or not identity(old,a):fail(pid,st,"identity",None,"new or changed same-UID identity")
 return {"before_sha256":digest(before),"after_sha256":digest(after),"expected_preexisting_denials":expected_denials,"failures":failures,"pass":not failures,"scope":"prospective only, never retroactive credit","authorization":False}

