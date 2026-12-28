"""Prospective root terminal audit components; never launches, signals or writes DB.
Caller must capture before any child starts and preserve all exact owned identities.
DB evidence independent even if process proof fails. No retroactive pass."""
import hashlib,json,os,sqlite3,pathlib
import process_attribution_v2 as P
TABLES=("memory_items","memory_evidence","memory_versions","memory_meta")
def h(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
def put(p,obj):
    p=pathlib.Path(p)
    with p.open("x",encoding="utf8") as f:
        f.write(canon(obj));f.flush();os.fsync(f.fileno())
def database(scope,path):
    scope=pathlib.Path(scope).resolve();path=pathlib.Path(path)
    if not path.is_absolute() or path.is_symlink() or not path.resolve().is_relative_to(scope) or not path.is_file():raise ValueError("isolated DB path")
    if any(pathlib.Path(str(path)+s).exists() for s in ("-wal","-shm","-journal")):raise ValueError("DB sidecar active or unknown")
    before=h(path.read_bytes())
    with sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1",uri=True) as c:
        check=[row[0] for row in c.execute("PRAGMA quick_check")]
        if check!=["ok"]:raise ValueError("DB integrity")
        tables={}
        for tab in TABLES:
            rows=[list(x) for x in c.execute("SELECT * FROM "+tab).fetchall()]
            tables[tab]={"count":len(rows),"sha":h(canon(sorted(rows,key=lambda x:json.dumps(x,sort_keys=True,ensure_ascii=False))).encode())}
    after=h(path.read_bytes())
    if before!=after or any(pathlib.Path(str(path)+s).exists() for s in ("-wal","-shm","-journal")):raise ValueError("DB changed during read")
    return {"sha256":before,"quick_check":"ok","tables":tables,"read_only":True}
def terminal(before,after,owned,scope,path,expected_tables):
    proc=None;db=None;errors={}
    try:proc=P.evaluate(before,after,owned)
    except (ValueError,TypeError,KeyError,OSError) as e:errors["process"]={"type":type(e).__name__,"reason":str(e)[:160]}
    # No early exception or return can skip independent DB read.
    try:db=database(scope,path)
    except (ValueError,TypeError,KeyError,OSError,sqlite3.Error) as e:errors["database"]={"type":type(e).__name__,"reason":str(e)[:160]}
    db_exact=type(db) is dict and db["tables"]==expected_tables
    return {"process":proc,"database":db,"errors":errors,"process_pass":type(proc) is dict and proc["pass"] is True,"db_exact":db_exact,"pass":type(proc) is dict and proc["pass"] is True and db_exact and not errors,"authorization":False,"historical_credit":False}
def capture_before(scope,host_path,receipt_path):
    snap=P.snapshot(scope,host_path);put(receipt_path,snap)
    if snap["unknown"]:raise ValueError("unknown prelaunch snapshot; do not launch")
    return snap
def capture_after(scope,host_path,receipt_path):
    snap=P.snapshot(scope,host_path);put(receipt_path,snap);return snap
