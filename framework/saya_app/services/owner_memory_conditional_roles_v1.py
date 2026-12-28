"""Disabled actual-native packet adapter. Exact raw quote roles, no model hashes."""
from . import owner_memory_conditional_render as C
SCHEMA='r206-conditional-native-role-map-v1'
FIELDS=('actor_quote','action_quote','condition_presence','condition_semantics','condition_quote','purpose_quote','direction')
PROMPT='完整保留原文条件。conditional_roles从c1动作与c2目的中分别逐字引用，actor_quote仅明确说话者自身的单独原文主语，action_quote覆盖完整动作（包括内嵌条件）；condition_presence为present/none/unknown，present时独立判断necessary（仅在…才）、sufficient（只要…就）或exception（除非…），不能互换；condition_quote逐字引用完整条件，none时not_applicable和空字符串；purpose_quote逐字引用完整目的；direction为purpose_to_action或unknown。存在多义、他人主语、否定主动作、计划、遗漏限制或不完整证据时按该阶段职责选unknown或PENDING。不得创造新事实，不得复制前序票来强求一致。'
def schema():
    q={'type':'string','maxLength':480}
    en=lambda *v:{'type':'string','enum':list(v)}
    return {'type':'object','properties':dict(actor_quote=q,action_quote=q,condition_presence=en('present','none','unknown'),condition_semantics=en('necessary','sufficient','exception','not_applicable','unknown'),condition_quote=q,purpose_quote=q,direction=en('purpose_to_action','unknown')),'required':list(FIELDS),'additionalProperties':False}
def _quote(source,row,quote):
    C.need(type(quote) is str and bool(quote) and row['text'].count(quote)==1,'conditional_quote_not_unique')
    a=row['start']+row['text'].index(quote)
    sp=dict(start=a,end=a+len(quote),quote=quote);C.span(source,sp);return sp
def native_rows(rows):
    C.need(type(rows) is list and all(type(r) is dict and set(r)=={'id','role','start','end','text'} and r['role']=='user' for r in rows),'conditional_native_user_rows')
    return [{k:r[k] for k in ('id','start','end','text')} for r in rows]
def proposal(source,rows,roles):
    clean=native_rows(rows)
    C.need(type(roles) is dict and set(roles)==set(FIELDS) and all(type(v) is str for v in roles.values()),'conditional_roles_shape')
    C.need(type(rows) is list and [r['id'] for r in rows]==['c1','c2'],'conditional_native_two_rows')
    a,act,pur=(_quote(source,rows[i],roles[k]) for i,k in ((0,'actor_quote'),(0,'action_quote'),(1,'purpose_quote')))
    present=roles['condition_presence']
    cond={'presence':present,'semantics':roles['condition_semantics'],'scope':'action' if present=='present' else 'none','span':_quote(source,rows[0],roles['condition_quote']) if present=='present' else None}
    C.need(present=='present' or roles['condition_quote']=='','condition_empty_quote')
    p=dict(schema=C.SCHEMA,source_sha256=C.text_digest(source),actor='owner',actor_span=a,action=act,condition=cond,purpose=pur,direction=roles['direction'],actuality='standing',polarity='affirmed')
    C.validate_roles(source,clean,p)
    return p
def same(source,rows,left,right):
    return C.canonical(proposal(source,rows,left))==C.canonical(proposal(source,rows,right))
def typed(source,rows,q):
    roles=q['conditional_roles'];p=proposal(source,rows,roles)
    base={'kind':q['kind'],'addresses':[{'at':1,'quote':rows[0]['text'],'role':'primary'},{'at':2,'quote':rows[1]['text'],'role':q['qualifier']}],'links':[{'from':2,'to':1,'kind':q['qualifier']+'_of'}]}
    return {**base,'conditional_extension':{'schema':SCHEMA,'source_sha256':C.text_digest(source),'roles':p,'non_executable':True}}
def base_packet(packet):
    C.need(type(packet) is dict and set(packet)=={'kind','addresses','links','conditional_extension'},'conditional_packet_shape')
    return {k:packet[k] for k in ('kind','addresses','links')}
def render_verified(source,rows,relation,support,q,qsupport):
    # Called only AFTER strict existing stage validators and actual settle replay.
    # No bool or synthetic authority accepted from callers; still offline-only.
    p=proposal(source,rows,relation['conditional_roles'])
    C.need(support['verdict']=='SUPPORTED' and support['actor']=='owner' and support['actuality']=='standing' and support['polarity']=='affirmed' and support['conditional_confirmation']=='confirmed' and qsupport['verdict']=='SUPPORTED' and qsupport['conditional_confirmation']=='confirmed' and qsupport['condition_actor']=='owner' and qsupport['condition_actuality']=='standing' and qsupport['condition_polarity']=='affirmed','conditional_independent_verdict')
    C.need(all(same(source,rows,relation['conditional_roles'],v['conditional_roles']) for v in (support,q,qsupport)),'conditional_exact_disagreement')
    C.need(relation['conditions']==('preserved' if p['condition']['presence']=='present' else 'not_applicable'),'condition_presence_status_conflict')
    sup=dict(schema=C.SCHEMA+'-support',source_sha256=C.text_digest(source),proposal_sha256=C.digest(p),verdict='supported',actor_unique=True,actuality='standing',polarity='affirmed',condition_preserved=True,purpose_supported=True,exact_roles=p,no_unrepresented_constraint=True)
    # Confirmation enum explicitly attests independently all role and condition
    # preservation, including unique actor/no omitted constraint, as prompted.
    ext=C.conditional_extension(source,native_rows(rows),p,sup)
    qual=dict(schema=C.SCHEMA+'-qualification-support',source_sha256=C.text_digest(source),typed_extension_sha256=C.digest(ext),verdict='supported',actor_unique=True,actuality='standing',polarity='affirmed',exact_roles=p,condition_preserved=True,purpose_supported=True,no_unrepresented_constraint=True)
    result=C.qualify_review(source,native_rows(rows),p,sup,ext,qual);review=C.compile_review(source,native_rows(rows),p,sup)
    return {'body':__import__('json').loads(review['packet_json'])['rendered_preview'],'contract':{'schema':SCHEMA,'typed_extension':typed(source,rows,q)['conditional_extension'],'qualified_review_sha256':result['packet_sha256'],'review_packet_sha256':review['packet_sha256'],'actual_role_raw_digests':{k:C.digest(v) for k,v in (('RELATION',relation),('SUPPORT',support),('QUALIFY',q),('QUALIFY_SUPPORT',qsupport))}}}
