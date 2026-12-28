"""Offline-only conditional representation. Never grants a native permit."""
import hashlib,json,unicodedata

SCHEMA='native-conditional-render-review-v1'
RUNTIME_ENABLED=False
def canonical(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def text_digest(x):return hashlib.sha256(x.encode()).hexdigest()
def need(ok,code):
    if not ok:raise ValueError(code)
def exact(x,keys):
    return type(x) is dict and set(x)==set(keys.split())
def delim(ch):return ch.isspace() or unicodedata.category(ch).startswith('P')
def span(src,x):
    need(exact(x,'start end quote') and type(x['start']) is int and type(x['end']) is int,'span_shape')
    a,b=x['start'],x['end']
    need(0<=a<b<=len(src) and src[a:b]==x['quote'] and any(not delim(ch) for ch in x['quote']),'span_quote')
    return a,b
def covered(src,spans):
    return all(delim(ch) or any(a<=i<b for a,b in spans) for i,ch in enumerate(src))
def contains(outer,inner):return outer[0]<=inner[0]<inner[1]<=outer[1]
def validate_roles(source,source_rows,proposal):
    """Inputs are host source rows and separately produced semantic attestations.
    Structural checks are not a truth oracle; output is never writable."""
    need(RUNTIME_ENABLED is False,'offline_only')
    need(type(source) is str and 1<=len(source)<=480 and not any(unicodedata.category(ch).startswith('C') for ch in source),'source_bound')
    need(type(source_rows) is list and 1<=len(source_rows)<=3,'coverage_count')
    rowsp=[]
    for i,row in enumerate(source_rows,1):
        need(exact(row,'id start end text') and row['id']=='c'+str(i),'native_row')
        rowsp.append(span(source,dict(start=row['start'],end=row['end'],quote=row['text'])))
    need(all(rowsp[i][1]<=rowsp[i+1][0] for i in range(len(rowsp)-1)) and covered(source,rowsp),'coverage_gap_or_overlap')
    need(exact(proposal,'schema source_sha256 actor actor_span action condition purpose direction actuality polarity'),'proposal_shape')
    need(proposal['schema']==SCHEMA and proposal['source_sha256']==text_digest(source),'source_binding')
    need(proposal['actor']=='owner' and proposal['actuality']=='standing' and proposal['polarity']=='affirmed','actor_actuality_polarity_pending')
    a=span(source,proposal['actor_span']);act=span(source,proposal['action']);pur=span(source,proposal['purpose'])
    need(proposal['actor_span']['quote']=='我' and source.count('我')==1 and contains(act,a),'actor_anchor')
    # These are rejection-only fences, not recognition of owner or condition.
    need(not any(c in source for c in ('“','”','‘','’','「','」','『','』','"','\n','他','她','你','我们','咱','别人','某人')),'ambiguous_or_reported_source')
    need(not any(q in source for q in ('不再','从不','拒绝','不会','计划','打算','可能','也许','据说','听说','没有','不能')),'negative_or_nonasserted_source_pending')
    need(act[1]<=pur[0] and proposal['direction']=='purpose_to_action','purpose_direction')
    cond=proposal['condition'];need(exact(cond,'presence semantics scope span'),'condition_shape')
    scope=[act,pur]
    if cond['presence']=='none':
        need(cond=={'presence':'none','semantics':'not_applicable','scope':'none','span':None},'condition_none_shape')
    elif cond['presence']=='present':
        need(cond['semantics'] in ('necessary','sufficient','exception') and cond['scope']=='action','condition_semantics_pending')
        c=span(source,cond['span'])
        need((contains(act,c) and c!=act and not (c[0]<a[1] and a[0]<c[1])) or c[1]<=act[0],'condition_scope_pending')
        scope.append(c)
    else:raise ValueError('condition_presence_pending')
    need(covered(source,scope),'role_coverage_gap')
    return a

def compile_review(source,source_rows,proposal,independent_support):
    a=validate_roles(source,source_rows,proposal)
    # Independent report must bind source and ALL semantic roles, not merely a bool.
    need(exact(independent_support,'schema source_sha256 proposal_sha256 verdict actor_unique actuality polarity condition_preserved purpose_supported exact_roles no_unrepresented_constraint'), 'support_shape')
    expected={'schema':SCHEMA+'-support','source_sha256':text_digest(source),'proposal_sha256':digest(proposal),'verdict':'supported','actor_unique':True,'actuality':'standing','polarity':'affirmed','condition_preserved':True,'purpose_supported':True,'exact_roles':proposal,'no_unrepresented_constraint':True}
    need(canonical(independent_support)==canonical(expected),'independent_support_conflict')
    # Exact original order, whitespace, punctuation and ALL conditions preserved.
    # No invented connective, verb, actor, or normalization.
    rendered=source[:a[0]]+'用户'+source[a[1]:]
    need(len(rendered)<=481,'render_bound')
    packet={'schema':SCHEMA,'source':source,'source_sha256':text_digest(source),'source_rows':source_rows,'proposal':proposal,'support':independent_support,'rendered_preview':rendered,'semantic_truth_proven':False,'write_authorized':False,'execution_authorized':False,'runtime_enabled':False,'permit':None}
    body=canonical(packet)
    return {'status':'REVIEW_ONLY','packet_json':body,'packet_sha256':hashlib.sha256(body.encode()).hexdigest()}
def review_or_pending(*args):
    try:return compile_review(*args)
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError):return {'status':'PENDING','write_authorized':False,'execution_authorized':False,'permit':None}


def conditional_extension(source,source_rows,proposal,independent_support):
    result=compile_review(source,source_rows,proposal,independent_support)
    return {'schema':SCHEMA+'-typed-extension','source_sha256':text_digest(source),
            'review_packet_sha256':result['packet_sha256'],'roles':json.loads(canonical(proposal)),
            'non_executable':True}

def qualify_review(source,source_rows,proposal,independent_support,extension,qualification_support):
    """Additional independently settled QSUP role check; offline only.
    Caller must separately verify stage raw, trace, lease, actor and utility."""
    exp=conditional_extension(source,source_rows,proposal,independent_support)
    need(canonical(extension)==canonical(exp),'conditional_extension_changed')
    expected={'schema':SCHEMA+'-qualification-support','source_sha256':text_digest(source),
              'typed_extension_sha256':digest(exp),'verdict':'supported',
              'actor_unique':True,'actuality':'standing','polarity':'affirmed',
              'exact_roles':proposal,'condition_preserved':True,'purpose_supported':True,
              'no_unrepresented_constraint':True}
    need(canonical(qualification_support)==canonical(expected),'qualification_support_conflict')
    result=compile_review(source,source_rows,proposal,independent_support)
    body=canonical({'schema':SCHEMA+'-qualified-review','review_packet_sha256':result['packet_sha256'],
                    'typed_extension':exp,'qualification_support':qualification_support,
                    'semantic_truth_proven':False,'write_authorized':False,'execution_authorized':False,'permit':None})
    return {'status':'REVIEW_ONLY','packet_json':body,'packet_sha256':hashlib.sha256(body.encode()).hexdigest()}
