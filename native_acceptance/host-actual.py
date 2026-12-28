"""r194 actual one I-only native ASGI source delivery; HARD DISABLED.
Foreground reply is mock, I real only if separate exact runtime activation reviewed.
No native settlement/permit/write; no direct model network in this parent.
"""
import asyncio,hashlib,importlib,importlib.util,json,os,pathlib,shutil,sys,time,uuid,re,ctypes,signal,subprocess
A=pathlib.Path(__file__).resolve().parent;ROOT=A.parent;S=A
REAL_ENABLED=False
GATE=S/'native-job-gate-disabled-v1.py';GATE_SHA='0000000000000000000000000000000000000000000000000000000000000000'
def need(v,m):
 if not v:raise RuntimeError(m)
def h(b):return hashlib.sha256(b).hexdigest()
def put(p,x):
 with p.open('x',encoding='utf8') as f:json.dump(x,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
need(REAL_ENABLED is True and pathlib.Path(sys.argv[0]).resolve()==A/'host-actual.py' and pathlib.Path(__file__).resolve()==A/'host-actual.py','actual I host hard disabled')
need(h(GATE.read_bytes())==GATE_SHA,'gate pin')
spec=importlib.util.spec_from_file_location('r194_gate',GATE);gate=importlib.util.module_from_spec(spec);sys.modules[spec.name]=gate;spec.loader.exec_module(gate)
job=gate.validate_current_job(expected_arm='nine',require_isolated=False);record=gate.load_activation(job['activation_sha256'])
parent=job['admission']['parent_pid'];pstart=job['admission']['parent_start'];need(os.getppid()==parent and gate.check_batch_parent(parent,pstart,job['activation_sha256'])['start']==pstart,'exact parent')
need(ctypes.CDLL(None,use_errno=True).prctl(1,int(signal.SIGKILL),0,0,0)==0 and os.getppid()==parent and gate.validate_current_job(expected_arm='nine',require_isolated=False)==job,'parent death fence')
out=pathlib.Path(job['out']);home=out/'fixture';src=home/'app/source';need(out.is_dir() and not home.exists(),'exclusive actual fixture')
CAND=A/'candidate-enabled';MANIFEST=A/'candidate-manifest.json';need(h(MANIFEST.read_bytes())==record['artifacts']['candidate_manifest']['sha256'],'candidate pin')
manifest=json.loads(MANIFEST.read_bytes());seen={}
for p in CAND.rglob('*'):
 need(not p.is_symlink() and (p.is_file() or p.is_dir()),'candidate regular exact member')
 if p.is_file():seen[p.relative_to(CAND).as_posix()]=h(p.read_bytes())
need(seen==manifest,'candidate manifest full membership')
def listeners():return sorted(x for x in subprocess.check_output(['ss','-Hltnp'],text=True,timeout=5).splitlines() if re.search(r':(?:18082|18105)\b',x))
formal=listeners();need(formal and all(re.search(r':18082\b',x) and not re.search(r':18105\b',x) for x in formal),'voice remains paused')
os.nice(15);os.umask(0o077);src.mkdir(parents=True);(home/'MMD').mkdir()
for n in ('static','knowledge_base','scripts'):(src/n).mkdir()
for name,hs in manifest.items():
 if not name.startswith('web/') or not name.endswith('.py'):continue
 p=CAND/name;d=src/p.relative_to(CAND/'web');d.parent.mkdir(parents=True,exist_ok=True);raw=p.read_bytes();need(h(raw)==hs,'candidate overlay pin');d.write_bytes(raw)
# Parent has no network; only exact reviewed readiness/guard scripts and read-only listener query as children.
denials=[]
from zero_probe_bootstrap import Bootstrap
bootstrap=Bootstrap()
def audit(event,args):
 if event=='socket.bind':
  try:bootstrap.deny_exact(event,args,sys._getframe(1))
  except bootstrap.probe.DeniedIPv6Probe:raise
  except BaseException as exc:
   denials.append({'event':event,'detail':'probe attribution unavailable','type':type(exc).__name__});raise PermissionError('unverified bind denied') from exc
 if event in ('socket.connect','socket.bind','socket.getaddrinfo','os.system'):
  denials.append({'event':event,'detail':str(args[1])[:120] if len(args)>1 and event.startswith('socket.') else 'blocked'})
  raise PermissionError('parent no network')
 if event=='subprocess.Popen':
  exe,argv=args[0],args[1]
  allowed=set([record['artifacts']['guard']['path'],record['artifacts']['readiness_child']['path']])
  ok=type(argv) in (list,tuple) and ((len(argv)>=3 and argv[0]==sys.executable and argv[1]=='-B' and argv[2] in allowed) or list(argv)==['ss','-Hltnp'])
  if not ok:denials.append({'event':event,'detail':'non-allowlisted child'});raise PermissionError('parent child command forbidden')
sys.addaudithook(audit)
nonce=os.environ[gate.NONCE_ENV];activation=os.environ[gate.ACTIVATION_ENV]
os.chdir(src);os.environ.clear()
os.environ.update(HOME=str(home),PROJECT_ROOT=str(src),DEAR_ROOT=str(home),SAYA_STARTUP_MODEL='api',SAYA_PIN_LOCAL_CHAT='1',API_URL='http://127.0.0.1:1/v1',API_MODEL='stub',API_KEY="REDACTED_DISABLED",PATH='/usr/bin:/bin',SAYA_LAB_DIR=str(home),LAB_ROOT=str(home),LAB_QUALITY_MEMORY_SCHEDULE='after_delivery',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',TZ='Asia/Shanghai',SAYA_TYPED_REVIEW_LAB=str(home),PYTHONDONTWRITEBYTECODE='1',**{gate.NONCE_ENV:nonce,gate.ACTIVATION_ENV:activation})
time.tzset();need(gate.validate_current_job(expected_arm='nine',require_isolated=True)==job,'exact isolated host')
sys.path[:0]=[str(src),str(CAND/'host'),'/nonexistent/local-user/Dear/.saya-tools/qq-spark-live/deps']
try:
 bootstrap_proof=bootstrap.prebootstrap(denials)
 put(out/'bootstrap-proof.json',bootstrap_proof)
 server=importlib.import_module("server5-22B----")
 from legacy_owner_memory import mount_owner_memory,OWNER
 from saya_app.services.web_window import WebWindowManager
 from saya_app.services import owner_memory_today_plan as tp,owner_memory_groups as G,owner_memory_automatic_evidence as E
 from typed_native_nine_host_DISABLED import mount as mount_observer,MODE,CONDUCTOR_PATH,CONDUCTOR_SHA
 import httpx
 need(pathlib.Path(server.__file__).is_relative_to(src),"not isolated server")
 row_memory_write_enabled=gate.row_permission(job["row"]);need(type(row_memory_write_enabled) is bool,"exact frozen row permission")
 server.kb_system.settings.update(memory_v4_read_enabled=True,memory_v4_write_enabled=True,auto_save_memories=True,mood_continuity_enabled=False)
 server.kb_system.save_settings();server.kb_system.initialize_memory_v4_store()
 if row_memory_write_enabled is False:
  server.kb_system.settings.update(memory_v4_write_enabled=False,auto_save_memories=False);server.kb_system.save_settings()
 mount_owner_memory(server,src/"owner","b"*64,"http://127.0.0.1:1/v1","stub",default_observe_mode="auto")
 app=server.app;owner=app.state.owner_memory;kb=server.kb_system
 need(kb.memory_use.ensure_explicit_task_journal(),"journal")
 window=WebWindowManager();app.state.web_window=window;token=window.claim();need(bool(token),"window")
 classifications=[];calls=[];native_turns=[];latest=[None]
 async def classify(combined):
  classifications.append(h(combined.encode()));con=tp.spoken.TASK.get()
  if con in (tp.CONTEXTUAL,tp.SPLIT_SCHEMA):
   row=dict(relation=tp.IRRELEVANT,status=tp.KEEP,evidence="",goal="",progress_only=False,preference_related=False,depends_on_prior=False,request="ordinary fixture")
   return {k:v for k,v in row.items() if k in con["required"]}
  if combined.startswith("当前文本是对话证据"):
   return {"kind":"unrelated","quote":json.loads(combined.rsplit("\n",1)[1])["current"]}
  return {"action":"none","public_lookup":False,"read_memories":[],"stop_write":False,"stop_read":False,"automatic":None}
 owner.classify=classify
 class Stub:
  status_code=200
  async def __aenter__(self):return self
  async def __aexit__(self,*a):pass
  def stream(self,*a,**kw):calls.append("synthetic_foreground_reply");return self
  async def aiter_bytes(self):
   async for z in self.aiter_lines():yield (z+"\n\n").encode()
  async def aiter_lines(self):
   yield "data: "+json.dumps({"choices":[{"delta":{"content":"好，我明白你的意思了。"},"finish_reason":None}]},ensure_ascii=False)
   yield "data: "+json.dumps({"choices":[{"delta":{},"finish_reason":"stop"}]})
   yield "data: [DONE]"
 stub=Stub();server._get_api_httpx_client=lambda:stub
 async def noop(*a,**kw):pass
 server._record_api_turn_usage=noop
 owner.quality_retention=True;owner.quality_retention_atomic=True;owner.quality_recent_check=True
 casefile=A/"native-writer-inputs.json";need(h(casefile.read_bytes())==gate.INPUT_SHA,"fresh frozen source pin")
 case=json.loads(casefile.read_bytes())["cases"][0];need(case["case_id"]==job["row"]["case_id"] and case["source_sha256"]==job["row"]["source_sha256"],"case")
 cp=pathlib.Path(CONDUCTOR_PATH);need(str(cp)==record["artifacts"]["conductor"]["path"] and h(cp.read_bytes())==CONDUCTOR_SHA==record["artifacts"]["conductor"]["sha256"],"exact actual conductor")
 spec=importlib.util.spec_from_file_location("r194_actual_conductor",cp);mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
 need(mod.runtime_authorized() is True,"conductor root gate")
 ex=mod.NativeGuardExecutor();base="http://127.0.0.1:18794"
 need(mount_observer(server,home,ex,trusted_origin=base) is None,"default off")
 bg=mount_observer(server,home,ex,trusted_origin=base,explicit_auto_opt_in=True,policy_version=E.sha("r197 exact actual nine-stage native"),review_seconds=900,stage_timeout=60);policy=bg["policy"]
 oldturn=app.state.owner_memory_web_turn
 async def observe_turn(req,request):
  res=await oldturn(req,request);latest[0]=res;native_turns.append({"request_id":req.request_id,"session_id":req.session_id,"result":res});return res
 app.state.owner_memory_web_turn=observe_turn
 def store():
  st=kb._open_memory_v4_store_for_read();need(st is not None and pathlib.Path(st.path).resolve().is_relative_to(home),"isolated store");return st
 def tables():
  with store()._connection() as db:
   result={}
   for tab in ("memory_items","memory_evidence","memory_versions","memory_meta"):
    rows=[list(x) for x in db.execute("SELECT * FROM "+tab).fetchall()];result[tab]={"count":len(rows),"sha":h(json.dumps(sorted(rows,key=lambda x:json.dumps(x,sort_keys=True,ensure_ascii=False)),ensure_ascii=False,sort_keys=True,separators=(",",":")).encode())}
   return result
 with store()._connection() as db:paths=[x[2] for x in db.execute("PRAGMA database_list") if x[2]]
 with owner.db() as db:paths += [x[2] for x in db.execute("PRAGMA database_list") if x[2]]
 need(paths and all(pathlib.Path(p).resolve().is_relative_to(home) for p in paths),"DB isolation")
 from zero_terminal_v4 import validate_zero,ZERO_SETTINGS,ZERO_SCOPE,RECENT,BLOCKERS
 from legacy_owner_memory import previous_verified_web_user
 from saya_app.services.owner_memory import read_owner_state
 def auth_snapshot():
  window.require(token);need(gate.validate_current_job(require_isolated=True,expected_arm="nine")==job,"source authorization current")
  ep,fl,hfl=read_owner_state(owner.state_path);st=owner.empty();diskpath=pathlib.Path(kb.settings_path);raw=diskpath.read_bytes();disk=json.loads(raw)
  perm=kb.settings.get('_explicit_task_permission_version');need(disk.get('_explicit_task_permission_version')==perm and disk.get('memory_v4_read_enabled') is True and disk.get('memory_v4_write_enabled') is row_memory_write_enabled and disk.get('auto_save_memories') is row_memory_write_enabled and st['epoch']==ep and st['read_enabled'] is True and st['write_enabled'] is row_memory_write_enabled and not owner.restore_pending(),"actual persisted settings/owner authorization")
  return {"epoch":ep,"floor":fl,"history_floor":hfl,"permission_version":perm,"window_sha256":h(token.encode()),"read_enabled":True,"write_enabled":row_memory_write_enabled,"auto_save_memories":row_memory_write_enabled,"settings_sha256":h(raw),"memory_use_epoch":kb.memory_use.snapshot(),"verified_current":True,"activation_sha256":job['activation_sha256'],"deadline":record['expires_at']}
 def recent_counts():
  with owner.db() as db:return {k:db.execute("SELECT count(*) FROM "+k).fetchone()[0] for k in RECENT}
 def delivered_source(sid,rid):
  path=pathlib.Path(server.memory_manager._safe_session_path(sid));need(path.is_file() and path.resolve()==path and path.is_relative_to(home),"isolated actual source session")
  raw=path.read_bytes();rows=[json.loads(l) for l in raw.splitlines()];need(len(rows)==2,"exact one delivered pair")
  mid,text,received=previous_verified_web_user(rows,sid,kb.memory_use);need(mid==rid and text==case['text'] and path.read_bytes()==raw,"actual verified source pair")
  window.require(token);need(gate.validate_current_job(require_isolated=True,expected_arm="nine")==job,"source deliver authority")
  return {"subject":OWNER,"session":sid,"message":rid,"source_at":received,"file_sha256":h(raw),"pair_sha256":E.dig(rows),"window_sha256":h(token.encode()),"source_sha256":case['source_sha256'],"origin_verified":True,"owner_authorized":True,"context_unrestricted":True}
 async def main():
  initial=tables();need(initial["memory_items"]["count"]==0,"empty synthetic DB")
  async with httpx.AsyncClient(base_url=base,headers={"X-Saya-Web-Window":token,"Origin":base},transport=httpx.ASGITransport(app=app),trust_env=False,timeout=30) as cl:
   session=await cl.post("/api/sessions/new",json={});need(session.status_code==200,"session")
   sid=session.json()["session_id"];rid=uuid.uuid4().hex;auth_before=auth_snapshot();recent_before=recent_counts()
   resp=await cl.post("/chat_stream",json={"session_id":sid,"request_id":rid,"user_input":case["text"],"context":{},"web_search_mode":"off","model":"api","memory_write_enabled":row_memory_write_enabled})
   need(resp.status_code==200 and resp.text.count("event: answer_complete")==1 and "event: stream_error" not in resp.text and not any("event: assistant_status" in frame and '"failed"' in frame for frame in resp.text.split("\n\n")),"actual normal delivery")
   source_id=G.source_id("web",OWNER,sid,rid)
   end=time.monotonic()+850
   if row_memory_write_enabled is True:
    while policy.worker is not None or not any(k==source_id for k,x in policy.results):
     need(time.monotonic()<end and time.time()<record["expires_at"],"native full worker timeout no retry");await asyncio.sleep(.05)
   state=bg["terminal_state"]();after=tables();source_delivery=delivered_source(sid,rid)
   outcome=next((z for k,z in policy.results if k==source_id),None)
   data={"job":job["row"],"admission_sha256":job["admission_sha256"],"actual_model_native_nine":True,"foreground_stub":True,"actual_asgi_response_status":resp.status_code,"actual_answer_complete":True,"response_sha256":h(resp.content),"source_id":source_id,"native_initial":initial,"native_after_review":after,"trace":bg["trace"],"failures":bg["failures"],"terminal_records":bg["terminal_records"],"proof_records":bg["proof_records"],"terminal_state":state,"policy_results":policy.results,"outcome":outcome,"denials":denials,"formal_before":formal,"formal_after":listeners()}
   data.update(session=sid,message=rid,source_at=source_delivery['source_at'],source_delivery=source_delivery,bootstrap_proof=bootstrap.terminal(denials),recent_records=bg['recent_records'])
   if not (type(outcome) is dict and outcome.get('status')=='recent_committed_exact_native_readback'):
    need(state['recent_commit_attempts']==0 and state['recent_permit_absent'] is True and bg['recent_records']==[],'nonrecent terminal cannot hide recent attempt/write')
   zero_scope=any(t.get('event')=='native_scope_unsupported_pending' for t in bg['trace'])
   if row_memory_write_enabled is False or zero_scope:
    need(not ex._records and not ex._entries and not bg['failures'] and not denials and not bg['proof_records'] and all(state[k] is True for k in ('lease_empty','guarded_runs_empty','permit_absent','active_absent','worker_absent','queue_empty')) and state['permit_attempts']==state['commit_attempts']==0,'zero request terminal incomplete')
    need(after==initial and store().get_meta('owner_group:'+G.digest(['owner_group_v1',source_id])) is None,'zero request V4 changed')
    with owner.db() as db:need(db.execute('SELECT count(*) FROM owner_source_refs').fetchone()[0]==0,'zero source refs')
    zero_status=ZERO_SETTINGS if row_memory_write_enabled is False else ZERO_SCOPE
    auth_after=auth_snapshot();need(auth_before==auth_after,'zero terminal authority changed')
    native=latest[0];need(type(native) is dict,'actual owner result absent')
    data.update(status=zero_status,actual_model_native_nine=False,model_request_count=0,settled_records=[],native_final=tables(),zero_terminal={'authorization':False,'source_id':source_id,'source_sha256':case['source_sha256'],'case_id':case['case_id'],'admission_sha256':job['admission_sha256'],'reason':'actual_settings_no_save' if row_memory_write_enabled is False else 'actual_native_scope_unsupported','authority_before':auth_before,'authority_after':auth_after,'terminal_at':owner.clock(),'request_memory_write_enabled':row_memory_write_enabled,'native_turn':{'write_enabled':native.get('write_enabled'),**{k:bool(native.get(k)) for k in BLOCKERS}},'recent_before':recent_before,'recent_after':recent_counts()})
    put(out/'partial-review-proof.json',dict(data,status='partial_actual_host_evidence'));validate_zero(out,job,E.parse(E.canon(data)),case,row_memory_write_enabled)
    need(gate.validate_current_job(require_isolated=True,expected_arm='nine')==job and data['formal_before']==data['formal_after'],'job or formal listeners changed')
    put(out/'review-proof.json',data);put(out/'result.json',data);return
   need(any(t.get("event")=="native_defer_handoff" and t.get("claimed") is True for t in bg["trace"]) and any(t.get("event")=="auto_server_delivered_enqueued" and t.get("source_id")==source_id for t in bg["trace"]),"actual ordinary native defer/delivery")
   # Persist as partial/unavailable BEFORE strict terminal classification.
   # No evidence promotion. No raw or true source other than synthetic fixture.
   partial=dict(data)
   partial.update(status="partial_actual_host_evidence",settled_records=[dict(x) for x in ex._records])
   put(out/"partial-review-proof.json",partial)
   issued=[x for x in bg["trace"] if x.get("event")=="issued"];running=[x for x in bg["trace"] if x.get("event")=="running"];settled=[x for x in bg["trace"] if x.get("event")=="settled"]
   from saya_app.services import owner_memory_native_host_strict_v1 as NS
   need([x["stage"] for x in issued]==list(NS.STAGES[:len(issued)]) and [x["nonce"] for x in issued]==[x["nonce"] for x in running]==[x["nonce"] for x in settled] and len({x["nonce"] for x in issued})==len(issued),"actual ordered native stage traces")
   need(all(state[k] is True for k in ("lease_empty","guarded_runs_empty","permit_absent","active_absent","worker_absent","queue_empty")) and not bg["failures"],"terminal worker/authority unknown")
   if type(outcome) is dict and outcome.get('status')=='recent_committed_exact_native_readback':
    need(len(issued)==len(NS.STAGES) and state['permit_attempts']==state['commit_attempts']==0 and state['recent_commit_attempts']==1 and state['recent_permit_absent'] is True and after==initial and not bg['proof_records'],'exact recent terminal no durable write')
    recent,=bg['recent_records'];need(recent['receipt']==outcome and outcome['projection']['source_id']==source_id,'actual recent receipt')
    with owner.db() as db:need(db.execute('SELECT count(*) FROM owner_source_refs').fetchone()[0]==0,'no durable source refs')
    actual=[dict(x) for x in ex._records]
    for z in actual:
     entry=ex._entries[z['lease']['nonce']];need(E.dig(ex.assert_artifact(entry['prepared_obj'],z['lease'],z['raw'],z['plan_sha'],z['artifact_sha'],z['raw_sha'],require_settled=True))==z['artifact_sha'],'recent actual artifact changed')
    data.update(status='recent_committed_exact_native_readback',settled_records=actual,recent_native=recent)
   elif type(outcome) is dict and outcome.get("status")=="committed_synthetic_real_host_strict_native_split_v1":
    need(len(issued)==len(NS.STAGES) and state["permit_attempts"]==state["commit_attempts"]==1,"actual full native permit/commit count")
    item,=[x for x in store().list_memories(lifecycle="active") if x.scope_id==G.SCOPE]
    ev=store().list_evidence(item.id);ver=store().list_versions(item.id)
    with owner.db() as db:refs=[list(z) for z in db.execute("SELECT source_id,memory_id,revision,span_start,span_end,expires_at FROM owner_source_refs WHERE memory_id=? ORDER BY span_start",(item.id,))]
    rec=E.parse(store().get_meta("owner_group:"+G.digest(["owner_group_v1",source_id])));proof_record,=bg["proof_records"];proof=E.AutomaticEvidence(**proof_record["proof"]);actual=E.parse(proof.settlements_json)
    need([z["lease"]["stage"] for z in actual]==list(NS.STAGES) and len({z["lease"]["nonce"] for z in actual})==len(NS.STAGES) and all(E.dig(z["artifact_manifest"])==z["artifact_sha"] for z in actual),"full actual guarded artifacts")
    need(item.kind=="knowledge" and item.authority=="observed" and item.revision==1 and item.metadata["owner_automatic"] is True and item.metadata["owner_group"]["typed_auto_v1"]["execution_mode"]==MODE and len(ev)==2 and len(ver)==1 and len(refs)==2 and item.canonical_text==proof.body and rec["items"]==[[item.id,item.revision]] and rec["automatic_record"]["body_sha"]==E.sha(proof.body),"actual guarded record")
    cat=await cl.get("/api/workspace/owner-memory");prof=await cl.get("/api/workspace/owner-memory/profile")
    need(cat.status_code==200 and item.id in cat.text and item.canonical_text in cat.text,"catalog_missing")
    need(prof.status_code==200 and any(g["kind"]=="knowledge" and any(z["id"]==item.id and z["revision"]==item.revision and z["text_kind"]=="third_person" and z["text"]==item.canonical_text for z in g["items"]) for g in prof.json()["dimensions"]),"profile_missing")
    data.update(status="committed_exact_native_readback",native={"item":item.to_dict(),"evidence":[z.to_dict() for z in ev],"versions":[z.to_dict() for z in ver],"refs":refs,"receipt":rec},catalog=cat.json(),profile=prof.json(),settled_records=actual)
   else:
    need(outcome=="pending" and after==initial and not bg["proof_records"] and state["permit_attempts"]==state["commit_attempts"]==0,"unknown commit or partial data")
    with owner.db() as db:need(db.execute("SELECT count(*) FROM owner_source_refs").fetchone()[0]==0,"unexpected source index")
    need(store().get_meta("owner_group:"+G.digest(["owner_group_v1",source_id])) is None,"unexpected commit receipt")
    term=list(bg["terminal_records"]);need(term or any(z.get("event")=="review_complete_no_auto_authority" for z in bg["trace"]),"pending without semantic reason")
    # Native transport records are private to the pinned conductor; pending semantic
    # rejection can have a complete verified prefix, but never grants authority.
    # Invalid semantic output retains actual receipts, not auto eligibility.
    actual=[dict(x) for x in ex._records]
    for z in actual:
     entry=ex._entries[z["lease"]["nonce"]];need(E.dig(ex.assert_artifact(entry["prepared_obj"],z["lease"],z["raw"],z["plan_sha"],z["artifact_sha"],z["raw_sha"],require_settled=True))==z["artifact_sha"],"pending actual artifact changed")
    need(len(actual)==len(issued),"pending stage receipts missing")
    data.update(status="valid_pending_no_write",settled_records=actual)
   final=tables();need(final==after,"core readback V4 mutation")
   data["native_final"]=final;data["model_request_count"]=len(data["settled_records"]);need(bootstrap.terminal(denials)==data["bootstrap_proof"],"bootstrap changed after final readback")
   need(gate.validate_current_job(require_isolated=True,expected_arm="nine")==job and data["formal_before"]==data["formal_after"],"job or formal listeners changed")
   put(out/"review-proof.json",data);put(out/"result.json",data)
   print("NATIVE_NINE_TERMINAL",data["status"],h((out/"result.json").read_bytes()))
 asyncio.run(main());bootstrap.terminal(denials)
except BaseException as e:
 failed={"actual_native_nine_unknown":True,"reason":repr(e),"denials":denials,"no_retry":True}
 if "bg" in globals():
  failed.update(trace=bg["trace"],failures=bg["failures"],terminal_records=bg["terminal_records"],terminal_state=bg["terminal_state"],proof_records=bg["proof_records"])
 put(out/"failure.json",failed);raise

