"""Disabled root terminal audit for one actual job. No process launch/kill, DB mutation or activation."""
import pathlib,re,json,hashlib,os,sqlite3
import process_attribution_v2 as P
import root_terminal_offline_v1 as A
STAGES=("I","S0","ACTOR","ACTUALITY","RELATION","SUPPORT","L","QUALIFY","QUALIFY_SUPPORT")
def need(v,msg):
    if v is not True:raise ValueError(msg)
def exact_id(v):
    need(type(v) is dict and set(v)=={"pid","start"} and type(v["pid"]) is int and v["pid"]>1 and type(v["start"]) is str and v["start"].isdigit(),"invalid actual PID/start")
    return {"pid":v["pid"],"start":v["start"]}
def baseline_check(snap):
    need(not snap["unknown"],"unknown prelaunch snapshot")
    root=snap["root_pid"];rows=snap["rows"]
    need(str(root) in rows,"root identity missing")
    for x in rows.values():
        if x["pid"]==root:continue
        if snap["uid"] in x["uids"]:
            need(P.ancestor(rows,x["pid"],root) is False,"preexisting descendant or unresolved ancestry")
            for k in ("cwd","cmdline","exe"):
                f=x[k];need(type(f) is dict and f["status"] in ("read","denied") and f["scope_match"] is not True,"preexisting matching/unknown experiment process")
    return True
def derive_owned(host_identity,stage_start_rows,stage_exit_rows,*,expected_stages):
    """Derive identity set from exact actual startup + independently verified exits
    (prior trusted conductor checks receipt bytes). Never accepts an empty list."""
    host=exact_id(host_identity)
    need(type(expected_stages) is list and 1<=len(expected_stages)<=len(STAGES) and expected_stages==list(STAGES[:len(expected_stages)]),"expected actual prefix")
    need(type(stage_start_rows) is list and type(stage_exit_rows) is list and len(stage_start_rows)==len(stage_exit_rows)==len(expected_stages),"missing/extra actual startup/exit receipt")
    all_ids=[host];nonces=set()
    for stage,s,e in zip(expected_stages,stage_start_rows,stage_exit_rows):
        need(type(s) is dict and set(s)=={"stage","nonce","guard_process","readiness_child","worker_identities"} and type(e) is dict and set(e)==set(s),"start/exit shape")
        need(s==e and s["stage"]==stage and type(s["nonce"]) is str and re.fullmatch("[a-f0-9]{32}",s["nonce"]) is not None and s["nonce"] not in nonces,"stage startup/exit identity discrepancy")
        nonces.add(s["nonce"]);need(type(s["worker_identities"]) is list and len(s["worker_identities"])==1,"one actual worker required")
        all_ids += [exact_id(s["guard_process"]),exact_id(s["readiness_child"]),exact_id(s["worker_identities"][0])]
    need(len({x["pid"] for x in all_ids})==len(all_ids),"PID reused across actual experiment, unknown")
    return all_ids
def independent_terminal(*,before,after,after_error,host_identity,stage_start_rows,stage_exit_rows,expected_stages,scope,db_path,expected_tables,receipt_verified):
    """Always attempt read-only DB independently even if process capture/receipt fails.
    expected_tables must be derived by the actual root from pre-write snapshot and
    verified commit receipt; this disabled component cannot mint that expectation."""
    process=None;db=None;errors={}
    try:
        need(receipt_verified is True,"actual startup/commit receipt unverified")
        baseline_check(before);need(after_error is None and type(after) is dict,"after snapshot unavailable")
        owned=derive_owned(host_identity,stage_start_rows,stage_exit_rows,expected_stages=expected_stages)
        process=P.evaluate(before,after,owned)
    except (ValueError,TypeError,KeyError,OSError,RuntimeError) as e:errors["process"]={"type":type(e).__name__,"reason":str(e)[:160],"after_error":after_error}
    try:db=A.database(scope,db_path)
    except (ValueError,TypeError,KeyError,OSError,sqlite3.Error) as e:errors["DB"]={"type":type(e).__name__,"reason":str(e)[:160]}
    process_ok=type(process) is dict and process["pass"] is True
    db_ok=type(db) is dict and db["tables"]==expected_tables
    return {"process":process,"DB":db,"errors":errors,"process_pass":process_ok,"db_exact":db_ok,"pass":False,"structural_pass_only":process_ok and db_ok and not errors,"authorization":False,"runtime_enabled":False}
