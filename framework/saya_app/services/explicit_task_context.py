"""Explicit, owner-authorized task operations on the existing TodayPlans lane.
No persistent task store; no classifier; no cross-session fallback.
"""
from dataclasses import asdict, replace
import hashlib
import threading
import re
from typing import Literal
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictBool
from .chat_time_context import parse_time
from . import owner_memory as om
from .owner_memory_a_routes import _NEGATIVE, _MEMORY
from .owner_memory_control import control_intent
from .owner_memory_today_plan import (Snapshot, STATES, evolve_task, literal_progress,
    asserted_source, explicit_task_switch, nonactual_progress, _RESUMED, task_aliases)


class Selection(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    task_id: str=Field(pattern=r'^[a-f0-9]{32}$')
    task_version: StrictInt=Field(ge=1)
    lane_revision: StrictInt|None=Field(default=None,ge=0)
    durable_scope: str|None=Field(default=None,pattern=r'^[a-f0-9]{64}$')


class RecentTaskSuggestion:
    """One process-local hint of a genuinely applied durable owner command.

    No identity is inferred, no text/status is retained, and no receipt is an
    authorization source. Never hold this small lock while reading durable DB.
    """
    TTL = 600
    KINDS = frozenset({'create','checkpoint','resume'})

    def __init__(self,service,durable):
        self.service=service
        self.durable=durable
        self._lock=threading.RLock()
        self._serial=0
        self._session=None
        self._receipt=None

    def invalidate(self,session=None):
        with self._lock:
            if session is None or self._session!=session:
                self._serial+=1
                self._session=None
                self._receipt=None

    def begin(self,session):
        with self._lock:
            self._serial+=1
            self._session=session
            self._receipt=None
            return self._serial

    @staticmethod
    def window(request):
        token=request.headers.get('X-Saya-Web-Window','')
        return hashlib.sha256(token.encode()).hexdigest() if token else None

    def remember(self,ticket,session,window,operation,task,anchor,authorize):
        if operation not in self.KINDS or not window or not anchor or not task.get('persistent'):
            return
        try:
            sel=Selection.model_validate({k:task[k] for k in
                       ('task_id','task_version','lane_revision','durable_scope')})
            current=self.durable.selection(session,sel,authorize)
            if (self.durable.proof(session,None)!=anchor or not current.get('active') or current.get('paused')
                    or not authorize()):
                return
            receipt=(session,window,sel,operation,self.service.clock(),anchor)
        except Exception:
            # The hint is optional; an unverified read never changes the
            # result of the already committed owner task command.
            return
        with self._lock:
            if self._serial==ticket and self._session==session:
                self._receipt=receipt

    def _discard(self,serial,receipt):
        with self._lock:
            if self._serial==serial and self._receipt is receipt:
                self._serial+=1
                self._session=None
                self._receipt=None

    def suggestion(self,session,window,visible,authorize):
        with self._lock:
            serial,receipt=self._serial,self._receipt
        if not receipt:
            return None
        old_session,old_window,sel,operation,at,anchor=receipt
        try:
            if (session!=old_session or not window or window!=old_window
                    or not 0<=self.service.clock()-at<self.TTL
                    or visible.get('durable_ready') is not True
                    or visible.get('durable_lane_revision')!=sel.lane_revision
                    or visible.get('durable_scope')!=sel.durable_scope
                    or self.durable.proof(session,None)!=anchor):
                self._discard(serial,receipt)
                return None
            current=self.durable.selection(session,sel,authorize)
            if (not current.get('active') or current.get('paused')
                    or self.durable.proof(session,None)!=anchor
                    or not authorize() or not 0<=self.service.clock()-at<self.TTL):
                self._discard(serial,receipt)
                return None
        except Exception:
            self._discard(serial,receipt)
            return None
        with self._lock:
            if self._serial!=serial or self._receipt is not receipt:
                return None
            return {'task_id':sel.task_id,'task_version':sel.task_version,'source':'owner_'+operation}


class Command(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    session_id: str=Field(min_length=1,max_length=180)
    operation: Literal['create','checkpoint','pause','resume','view']
    task_id: str|None=Field(default=None,pattern=r'^[a-f0-9]{32}$')
    task_version: StrictInt|None=Field(default=None,ge=1)
    goal: str|None=Field(default=None,min_length=2,max_length=96)
    text: str|None=Field(default=None,min_length=2,max_length=160)
    persist_same_day: bool=False
    lane_revision: StrictInt|None=Field(default=None,ge=0)
    durable_scope: str|None=Field(default=None,pattern=r'^[a-f0-9]{64}$')
    operation_id: str|None=Field(default=None,pattern=r'^[a-f0-9]{32}$')


class ClearDurableRequest(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    confirm_clear: StrictBool
    clear_token: str=Field(pattern=r'^[a-f0-9]{64}$')


def deny(status=409):
    raise HTTPException(status,'当前任务不可用或已变化，请刷新任务列表。')


def _safe_text(service,text):
    # Conservative opt-out fence; never call a model to grant authority.
    return (om.eligible_text(text) and om.value_source_allowed(text)
        and not om._QUOTED.search(text) and not om._NON_PERSONAL.search(text)
        and not service.stop_read(text) and not control_intent(text)
        and not om._TURN_OPT_OUT.search(text)
        and not (_NEGATIVE.search(text) and _MEMORY.search(text))
        and not om.declared_long_term_query(text))


def _scope(service,subject,session,authorize):
    if not authorize() or not subject or not session:
        deny(403)
    state=service.empty()
    if (not state.get('epoch') or not state.get('read_enabled') or not state.get('write_enabled')
            or service.restore_pending()):
        deny(403)
    floor=state.get('context_floor')
    if type(floor) not in (float,int) or type(state.get('floor')) not in (float,int):
        deny(403)
    day=parse_time(service.clock()).date().isoformat()
    return state,day,(str(subject),'web',session),max(floor,state['floor'])


def _valid_snapshot(snap,state,day,source_floor):
    return bool(snap and (snap.day,snap.epoch,snap.floor,snap.source_floor)
                        ==(day,state['epoch'],state['context_floor'],source_floor)
        and all(not v or om.value_source_allowed(v) for v in (snap.goal,snap.evidence,*[c.evidence for c in snap.checkpoints])))


def _snapshots(plans,state,day,key,source_floor):
    active=plans.current(key,day,state['context_floor'])
    if active and active.epoch!=state['epoch']:
        plans.lanes.pop(key,None)
        plans.archives.pop(key,None)
        active=None
    rows=[]
    if _valid_snapshot(active,state,day,source_floor):rows.append((active,True))
    rows.extend((s,False) for s in reversed(plans.archives.get(key,())) if _valid_snapshot(s,state,day,source_floor))
    return rows


def _view(snap,active):
    return {'task_id':snap.task_id,'task_version':snap.task_version,'active':active,
            'paused':snap.paused,'goal':snap.goal,'status':snap.status,'evidence':snap.evidence,
            'checkpoints':[asdict(c) for c in snap.checkpoints]}


def _locate(rows,selection):
    matches=[(s,a) for s,a in rows if s.task_id==selection.task_id and s.task_version==selection.task_version]
    if len(matches)!=1:deny()
    return matches[0]


def _guard_state(service,subject,session,authorize):
    plans=getattr(service,'_today_plans',None)
    if not plans:deny(404)
    state,day,key,source_floor=_scope(service,subject,session,authorize)
    return plans,state,day,key,source_floor


def _store(plans,key,new):
    plans.lanes[key]=new
    plans.lanes.move_to_end(key)
    if len(plans.lanes)>64:
        gone,_=plans.lanes.popitem(last=False)
        plans.archives.pop(gone,None)


async def list_tasks(service,subject,session,authorize):
    plans,state,day,key,source_floor=_guard_state(service,subject,session,authorize)
    async with plans.lane_guard(key):
        plans,state,day,key,source_floor=_guard_state(service,subject,session,authorize)
        return {'scope':'session-day','tasks':[_view(s,a) for s,a in _snapshots(plans,state,day,key,source_floor)]}


async def command(service,subject,body,authorize,*,operation_outcome=None):
    if body.persist_same_day or body.durable_scope is not None or body.lane_revision is not None:
        durable=getattr(service,'_durable_tasks',None)
        if not durable:deny(503)
        if body.lane_revision is None or body.durable_scope is None:deny(400)
        return durable.command(body,authorize,operation_outcome=operation_outcome)
    if body.operation_id is not None:deny(400)
    plans,state,day,key,source_floor=_guard_state(service,subject,body.session_id,authorize)
    async with plans.lane_guard(key):
        plans,state,day,key,source_floor=_guard_state(service,subject,body.session_id,authorize)
        rows=_snapshots(plans,state,day,key,source_floor)
        op=body.operation
        now=service.clock()
        if op=='create':
            if (body.task_id is not None or body.task_version is not None or body.text is not None
                    or not body.goal or not _safe_text(service,body.goal) or 'https://' in body.goal or 'http://' in body.goal):
                deny(400)
            goal=body.goal.strip()
            if len(goal)<2:deny(400)
            new=Snapshot(day,state['context_floor'],'',0,STATES[0],'',goal,epoch=state['epoch'])
            new=evolve_task(None,new,now=now,source_floor=source_floor,kind='owner_create')
            # Only retain previously authorized genuine same-scope objects.
            old=[s for s,a in rows if not a]
            old.reverse()
            old.extend(s for s,a in rows if a)
            plans.archives[key]=tuple(old[-4:])
        else:
            if body.goal is not None or not body.task_id or body.task_version is None:deny(400)
            snap,active=_locate(rows,body)
            if op=='view':
                if body.text is not None:deny(400)
                return _view(snap,active)
            if not active:deny()
            if op in ('pause','resume'):
                if body.text is not None:deny(400)
                paused=op=='pause'
                if snap.paused==paused:return _view(snap,True)
                new=replace(snap,paused=paused,turn='')
            elif op=='checkpoint':
                text=body.text
                if snap.paused or not text or not _safe_text(service,text) or explicit_task_switch(text) or nonactual_progress(text):
                    deny(400)
                progress=literal_progress(text,om.value_source_allowed)
                if (not progress or not asserted_source(text,progress[1])
                        or progress[1]!=text.strip(' 。！!')):
                    deny(400)
                state_value,evidence=progress
                # Explicit selection establishes target via owner form, not model;
                # a positively named other archived task is still rejected.
                # Explicitly naming an incompatible task cannot complete the selected one.
                named=re.search(r'(?:我的|我(?:今天|现在|目前|刚刚)的)?([^，。！？；,;]{2,32}?)(任务|事项|工作|项目)',evidence)
                if named and not any(alias in named.group() for alias in task_aliases(snap)):
                    generic={'这个任务','这项任务','该任务','本任务','当前任务','这个事项','当前事项','这件工作','这项工作','当前工作','这个项目','当前项目'}
                    if not any(named.group().endswith(v) for v in generic):deny(400)
                if any(any(alias in evidence for alias in task_aliases(old)) for old,a in rows if not a):
                    deny(400)
                if snap.status==STATES[3] and state_value==STATES[1] and not _RESUMED.search(text):deny(400)
                new=replace(snap,status=state_value,evidence=evidence,turn='')
            else:deny(400)
            new=evolve_task(snap,new,now=now,source_floor=source_floor,kind='owner_'+op)
        _store(plans,key,new)
        return _view(new,True)


def mount_task_context(app, service, web_authorized, require_origin, valid_session, subject, session_proof=None):
    if session_proof is not None:
        from .durable_task_context import DurableTasks
        service._durable_tasks=DurableTasks(service,subject,session_proof)
        service._durable_tasks.install_privacy_hooks()
        service._durable_tasks.ensure_initial_use_journal()
        recent=RecentTaskSuggestion(service,service._durable_tasks)
        app.state.owner_task_suggestion_invalidate=recent.invalidate
    else:
        recent=None
    def valid(session):
        if not valid_session(session):deny(400)
    def allowed(request):
        def check():
            try:web_authorized(request)
            except HTTPException:return False
            return True
        return check
    @app.get('/api/workspace/today-plans')
    async def task_list(request:Request,session_id:str):
        web_authorized(request);valid(session_id)
        if request.headers.get('Origin'):require_origin(request)
        if recent:recent.invalidate(session_id)
        payload=await list_tasks(service,subject,session_id,allowed(request))
        durable=getattr(service,'_durable_tasks',None)
        if durable:
            try:
                saved=durable.list(session_id,allowed(request))
                payload.update({k:v for k,v in saved.items() if k!='tasks'})
                payload['tasks'].extend(saved['tasks'])
                if recent and (hint:=recent.suggestion(session_id,recent.window(request),saved,allowed(request))):
                    payload['recent_suggestion']=hint
            except HTTPException as exc:
                if exc.status_code==403:raise
                payload['durable_ready']=False
        return JSONResponse(payload,headers={'Cache-Control':'no-store'})
    @app.post('/api/workspace/today-plans/clear-preview')
    async def durable_clear_preview(request:Request):
        web_authorized(request);require_origin(request)
        durable=getattr(service,'_durable_tasks',None)
        if not durable:deny(404)
        return JSONResponse(durable.clear_preview(allowed(request)),headers={'Cache-Control':'no-store'})
    @app.post('/api/workspace/today-plans/clear')
    async def durable_clear(body:ClearDurableRequest,request:Request):
        web_authorized(request);require_origin(request)
        durable=getattr(service,'_durable_tasks',None)
        if not durable:deny(404)
        if body.confirm_clear is not True:deny(400)
        result=durable.clear_confirm(body.clear_token,allowed(request))
        if recent:recent.invalidate()
        return JSONResponse(result,headers={'Cache-Control':'no-store'})
    @app.post('/api/workspace/today-plans/command')
    async def task_command(body:Command,request:Request):
        web_authorized(request);require_origin(request);valid(body.session_id)
        ticket=recent.begin(body.session_id) if recent and body.operation!='view' else None
        anchor=None
        if recent and ticket is not None and body.operation in recent.KINDS and body.durable_scope is not None:
            try:anchor=recent.durable.proof(body.session_id,None)
            except Exception:pass
        outcome={}
        result=await command(service,subject,body,allowed(request),operation_outcome=outcome)
        if recent and ticket is not None and outcome.get('applied') is True:
            recent.remember(ticket,body.session_id,recent.window(request),body.operation,result,anchor,allowed(request))
        return JSONResponse(result,headers={'Cache-Control':'no-store'})


async def explicit_chat(service,request,req,*,subject,web_authorized,require_origin,valid_session):
    web_authorized(request);require_origin(request)
    def allowed():
        try:web_authorized(request)
        except HTTPException:return False
        return True
    ctx=req.context
    if (not valid_session(req.session_id) or not re.fullmatch(r'[a-f0-9]{32}',req.request_id or '')
            or req.temporary_chat or req.agent_ids or req.agent_mode or req.attachments
            or req.recall_mode=='off' or not req.memory_write_enabled
            or getattr(req,'web_search_mode','off')!='off'
            or any(ctx.get(k) for k in ('role_mode','project_id','persona_id','saya_memory_reference','saya_research_reference'))
            or (req.display_input and req.display_input.strip()!=req.user_input.strip())
            or re.search(r'https?://',req.user_input,re.I) or not _safe_text(service,req.user_input)):
        deny(400)
    try:sel=Selection.model_validate(ctx['saya_task_selection'])
    except (KeyError,ValueError):deny(400)
    plans,state,day,key,source_floor=_guard_state(service,subject,req.session_id,allowed)
    async with plans.lane_guard(key):
        plans,state,day,key,source_floor=_guard_state(service,subject,req.session_id,allowed)
        if sel.lane_revision is not None or sel.durable_scope is not None:
            durable=getattr(service,'_durable_tasks',None)
            if not durable or sel.lane_revision is None or not sel.durable_scope:deny(400)
            task=durable.selection(req.session_id,sel,allowed)
            return {**state,'stop_write':True,'public_lookup':False,'lookup_disabled':True,
                'explicit_task_context':sel.model_dump(exclude_none=True),
                'today_plan':{'事项':task['goal'],'进度状态':task['status'],'用户说明':task['evidence'],
                              '仅本轮指定':True,'已归档':not task['active'],'已暂停':task['paused']}}
        snap,active=_locate(_snapshots(plans,state,day,key,source_floor),sel)
        return {**state,'stop_write':True,'public_lookup':False,'lookup_disabled':True,
            'explicit_task_context':{'task_id':snap.task_id,'task_version':snap.task_version},
            'today_plan':{'事项':snap.goal,'进度状态':snap.status,'用户说明':snap.evidence,
                          '仅本轮指定':True,'已归档':not active,'已暂停':snap.paused}}


def explicit_current(service,result,*,subject,session,authorize):
    """Re-check at host delivery boundaries; not an authorization source."""
    try:
        plans,state,day,key,source_floor=_guard_state(service,subject,session,authorize)
        if any(state[k]!=result.get(k) for k in ('epoch','floor','context_floor')):return False
        sel=Selection.model_validate(result.get('explicit_task_context'))
        plan=result.get('today_plan') or {}
        if sel.lane_revision is not None or sel.durable_scope is not None:
            durable=getattr(service,'_durable_tasks',None)
            if not durable:return False
            task=durable.selection(session,sel,authorize)
            return (task['status'],task['evidence'],task['goal'],not task['active'],task['paused'])==(
                plan.get('进度状态'),plan.get('用户说明'),plan.get('事项'),plan.get('已归档'),plan.get('已暂停'))
        snap,active=_locate(_snapshots(plans,state,day,key,source_floor),sel)
        return (snap.status,snap.evidence,snap.goal,not active,snap.paused)==(
            plan.get('进度状态'),plan.get('用户说明'),plan.get('事项'),plan.get('已归档'),plan.get('已暂停'))
    except (HTTPException,ValueError):return False
