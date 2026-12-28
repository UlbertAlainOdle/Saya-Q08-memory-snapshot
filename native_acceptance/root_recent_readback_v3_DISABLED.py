"""Read-only exact recent native outcome verifier; prospective root integration.
No actual host, permit or DB write; root physical receipt adapter required.
"""
from native_recent_authority_v3_DISABLED import STATUS,build_projection,dig,need,sha,TTL
from zero_terminal_v4 import validate_source
import re

def verify_host(out,job,result,case,row_permission,verify_physical,*,verify_scope):
 need(row_permission is True and result.get('status')==STATUS and result.get('actual_model_native_nine') is True and result.get('foreground_stub') is True and result.get('actual_asgi_response_status')==200 and result.get('actual_answer_complete') is True and result.get('job')==job['row'] and result.get('admission_sha256')==job['admission_sha256'],'actual recent host identity')
 delivery,_=validate_source(out,case,job['row'],result);n=result['recent_native'];b=n['binding'];p=n['receipt']['projection'];records=result['settled_records'];scope=n['scope'];candidate=n['candidate'];rows=n['source_evidence'];state=result['terminal_state']
 need(b['subject']==delivery['subject'] and b['session']==delivery['session'] and b['message']==delivery['message'] and b['received']==delivery['source_at'] and b['digest']==delivery['source_sha256'] and b['delivery_sha']==delivery['pair_sha256'] and b['source_version']==delivery['pair_sha256'] and b['admitted_window']==delivery['window_sha256'],'exact original delivered source')
 need(callable(verify_scope),'root independent scope verifier required')
 rooted=verify_scope(delivery);need(rooted['binding']==b and rooted['records']==records and rooted['scope']==scope and rooted['candidate']==candidate and rooted['rows']==rows,'root independent exact source/scope')
 candidate=rooted['candidate'];scope=rooted['scope'];rows=rooted['rows'];b=rooted['binding']
 need(n['receipt']['status']==STATUS and n['receipt']['permit_consumed'] is True and n['receipt']['recent_commit_count']==1 and n['receipt']['durable_write_authorized'] is False and n['receipt']['no_retry'] is True and type(n['receipt']['permit_nonce']) is str and re.fullmatch('[a-f0-9]{32}',n['receipt']['permit_nonce']) is not None,'single recent permit consumed')
 need(len(records)==9 and result['proof_records']==[] and result['failures']==[] and result['denials']==[] and state['permit_attempts']==state['commit_attempts']==0 and state['recent_commit_attempts']==1 and state['recent_permit_absent'] is True and all(state[k] is True for k in ('lease_empty','guarded_runs_empty','permit_absent','active_absent','worker_absent','queue_empty')),'recent no durable authority, closed native worker')
 need(result['policy_results']==[[result['source_id'],n['receipt']]] and result['outcome']==n['receipt'],'real recent policy result')
 need(n['committed_at']>=records[-1]['settled_at'] and n['committed_at']<job['activation_expires_at'],'current activation horizon')
 actual=build_projection(source=case['text'],binding=b,candidate=candidate,rows=rows,records=records,verify_artifact=verify_physical,now=n['committed_at'])
 need(actual==p and p['source_id']==result['source_id'],'exact guarded recent projection');return p

def verify_recent_disk(conn,scope,ctx,result,case):
 n=result['recent_native'];p=n['receipt']['projection'];key=p['source_id'];source=case['text'];need(p['source_sha256']==case['source_sha256']==sha(source) and key==result['source_id'] and p['expires_at']==p['source_at']+TTL and p['session']==result['session'] and p['request']==result['message'] and p['source_at']==result['source_at'],'exact recent disk binding')
 a,z=p['excerpt_start'],p['excerpt_end'];need(type(a) is int and type(z) is int and 0<=a<z<=len(source) and sha(source[a:z])==p['excerpt_sha256'],'exact source excerpt')
 with conn(scope,ctx) as c:
  past=[tuple(x) for x in c.execute('SELECT id,channel,at,excerpt FROM past')];links=[tuple(x) for x in c.execute('SELECT id,session_id,request_id FROM past_web_sources')];decisions=[tuple(x) for x in c.execute('SELECT id,at,tier FROM owner_retention_decisions')]
  need(past==[(key,'web',p['source_at'],source[a:z])] and links==[(key,p['session'],p['request'])] and decisions==[(key,p['source_at'],'recent')],'exact disk recent three rows, no extras')
 return {'schema':'r206-root-recent-disk-readback-v1','source_id':key,'past_count':1,'source_link_count':1,'retention_decision_count':1,'expires_at':p['expires_at'],'projection_sha256':dig(p),'durable_write_authorized':False}
