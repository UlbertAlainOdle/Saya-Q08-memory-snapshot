"""Pure prospective batch state machine. No launch, HTTP, activation or IO.
Caller must verify root terminal evidence independently before constructing receipt.
"""
from dataclasses import dataclass, replace
import math
def need(v,m):
    if not v:raise ValueError(m)
@dataclass(frozen=True)
class State:
    started:float
    approved_manifest_sha:str
    next_index:int=0
    active_index:int|None=None
    reserved:int=0
    observed:int=0
    closed:bool=False
def initial(approved_sha,verified_sha,now):
    need(type(now) in (float,int) and math.isfinite(now),'monotonic start')
    need(type(approved_sha) is str and len(approved_sha)==64 and all(c in '0123456789abcdef' for c in approved_sha) and approved_sha==verified_sha,'exact approved manifest')
    return State(now,approved_sha)
def admit(state,plan,index,now,verified_sha):
    need(not state.closed and state.active_index is None and state.next_index==index and type(index) is int and 0<=index<5,'one serial row, no retry')
    need(verified_sha==state.approved_manifest_sha and 0<=now-state.started and now-state.started+900<=3600,'exact pin and enough global horizon')
    entry=plan['rows'][index];cap=entry['max_model_requests']
    need(type(cap) is int and cap==(9 if entry['memory_write_enabled'] is True else 0) and state.reserved+cap<=36,'worst-case nonrefundable reservation')
    return replace(state,active_index=index,reserved=state.reserved+cap)
def settle(state,plan,index,receipt,now):
    need(not state.closed and state.active_index==index,'exact active row')
    entry=plan['rows'][index];cap=entry['max_model_requests']
    keys={'row','status','process_pass','db_exact','model_request_count','settled_count','native_write_count','technical_unknown','verified_receipts'}
    recent=type(receipt) is dict and receipt.get('status')=='recent_committed_exact_native_readback'
    need(type(receipt) is dict and set(receipt)==(keys|{'recent_root_exact','recent_write_count'} if recent else keys) and receipt['row']==entry['row'],'exact independent root receipt')
    counts=[receipt[k] for k in ('model_request_count','settled_count','native_write_count')]
    if any(type(x) is not int for x in counts):return replace(state,closed=True)
    req,native,writes=counts
    ok=receipt['process_pass'] is True and receipt['db_exact'] is True and receipt['verified_receipts'] is True and receipt['technical_unknown'] is False and 0<=now-state.started<=3600 and 0<=native<=req<=cap and state.observed+req<=36
    status=receipt['status']
    if entry['memory_write_enabled'] is True:
        ok=ok and ((status=='committed_exact_native_readback' and req==native==9 and writes==1) or (status=='recent_committed_exact_native_readback' and req==native==9 and writes==0 and receipt['recent_root_exact'] is True and type(receipt['recent_write_count']) is int and receipt['recent_write_count']==1) or (status=='valid_pending_no_write' and req==native and req>0 and writes==0) or (status=='valid_zero_request_scope_unsupported' and req==native==writes==0))
    else:
        ok=ok and status=='valid_zero_request_settings_no_save' and req==native==writes==0
    if not ok:return replace(state,closed=True)
    return replace(state,next_index=index+1,active_index=None,observed=state.observed+req,closed=index==4)
