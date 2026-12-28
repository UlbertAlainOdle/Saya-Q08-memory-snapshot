# r206 pure versioned ACTUALITY evidence-role contract, no semantic authority.
CONTRACT='r206-actuality-anchor-v2'
TRACE='native-source-scope-host-strict-split-actuality-anchor-v2'
REFS=('c1','c2')
ACTUALITY=('standing','actual','planned','reported','hypothetical','unknown')
FIELDS=('id','actuality','actuality_anchor','context_refs')
CONFIRM=('confirmed','conflict','unknown')
def scalar(x):return type(x) is str and x in (*REFS,'')
def shape(anchor,context):
 return scalar(anchor) and type(context) is list and len(context)<=1 and all(type(x) is str and x in REFS and x!=anchor for x in context)
def check(d,cid):
 if type(d) is not dict or set(d)!=set(FIELDS) or d.get('id')!=cid or type(d.get('actuality')) is not str or d['actuality'] not in ACTUALITY or not shape(d.get('actuality_anchor'),d.get('context_refs')):raise ValueError('actuality_role_shape')
 return d['actuality']=='standing' and d['actuality_anchor']=='c1'
def support_roles(d,prior,cid):
 # Independently selected anchor, explicit confirmation that the anchor ALONE
 # entails standing; context cannot promote it. Exact context agreement is
 # conservative. No model claim alone grants authority.
 return check(prior,cid) and d.get('actuality')=='standing' and d.get('actuality_anchor')==prior['actuality_anchor'] and d.get('context_refs')==prior['context_refs'] and d.get('actuality_anchor_confirmation')=='confirmed'
def schema(cid):
 enum=lambda xs:{'type':'string','enum':list(xs)}
 props={'id':enum([cid]),'actuality':enum(ACTUALITY),'actuality_anchor':enum((*REFS,'')),'context_refs':{'type':'array','maxItems':1,'items':enum(REFS)}}
 return {'type':'object','properties':props,'required':list(props),'additionalProperties':False}
def roles_metadata(prior,support,cid):
 if not support_roles(support,prior,cid):raise ValueError('actuality_support_disagreement')
 return {'schema':CONTRACT,'actuality':'standing','actuality_anchor':prior['actuality_anchor'],'context_refs':list(prior['context_refs']),'independent_anchor_confirmation':'confirmed'}
