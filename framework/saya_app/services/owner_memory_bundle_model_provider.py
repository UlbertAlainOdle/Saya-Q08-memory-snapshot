"""Isolated r170 source-addressed opaque bundles, not asserted facts.
A retains one or two original proposals verbatim. The full source frame
is exact host source, not a merged semantic claim. No write or network.
"""
from dataclasses import asdict
from . import owner_memory_opaque_model_provider as O
V=O.V
G=V.G
B=V.B
INPUT_SOURCE_IDS={}  # private source allowlist removed
FRAME_SCOPE='candidate.claim是宿主逐字完整原文框架，并非已成立的合并命题；atoms是未验证的原始候选。不得仅凭相邻、共同来源或refs覆盖推断同一主体、因果、目的、时间或关系；必须保留每项原意，关系不成立或不明应保守返回不支持或不确定。'
def _source(current,binding):
    V.require(type(current) is G.VerifiedSource and type(binding) is B.BackgroundBinding,'native_binding_type')
    V.require(binding.channel=='web' and binding.subject and binding.session and binding.message==current.message and binding.digest==V.digest(current.text) and current.observed_at==binding.received and current.prior_user is False,'native_source_mismatch')
    V.require(binding.digest in INPUT_SOURCE_IDS,'not_frozen_bundle_synthetic_source')
    rows=V.R.source_evidence(current)
    V.require([r['id'] for r in rows]==['c1','c2'],'narrow_native_two_addresses_required')
    return rows

def _candidate(current,binding,atoms):
    """Structural source coverage only; disjoint atoms may be unrelated."""
    _source(current,binding)
    V.require(type(atoms) is list and 1<=len(atoms)<=2,'A_bundle_empty_or_unsupported_count')
    seen=set();claims=set()
    for a in atoms:
        V.strict(a,('claim','refs'))
        claim=a['claim'];refs=a['refs']
        V.require(type(claim) is str and 1<=len(claim)<=240 and claim.strip()==claim and claim not in claims,'invalid_bundle_atom_claim')
        V.require(type(refs) is list and refs in (['c1'],['c2'],['c1','c2']) and not seen.intersection(refs),'invalid_bundle_atom_refs')
        claims.add(claim);seen.update(refs)
    V.require(seen=={'c1','c2'},'A_bundle_partial_source')
    V.require(type(current.text) is str and 1<=len(current.text)<=480,'invalid_source_frame')
    # Canonical round-trip only copies immutable JSON values; no rewriting.
    frozen_atoms=V.parse(V.canonical(atoms))
    base={'claim':current.text,'source_sha256':binding.digest,'version':'native-bundle-A-v1','refs':['c1','c2'],'atoms':frozen_atoms}
    return {'id':'b-'+V.objhash(base)[:16],**base}

def _request(stage,rows,candidate=None):
    # Keep the frozen type-free A wire unchanged. In downstream stages only
    # add original atoms and distinguish source frame from verified assertion.
    r=O._request(stage,rows,candidate)
    if stage!='A':
        r['messages'][0]['content']+='\n'+FRAME_SCOPE
    return r

class BundleProvider(V.NativeProvider):
    def prepare(self,stage,current,binding,payload,candidate_sha,trace_sha):
        rows=_source(current,binding)
        V.require(V._hex(trace_sha),'trace_sha')
        if stage=='A':
            V.require(payload=={} and candidate_sha=='pre-candidate' and trace_sha==V.objhash([]),'A_binding')
            candidate=None
        else:
            V.strict(payload,('source_role','speaker','source_evidence','candidate'))
            V.require(payload['source_role']=='user' and payload['speaker']=='authenticated_current_owner' and V.canonical(payload['source_evidence'])==V.canonical(rows),'native_source_rows_mismatch')
            visible=payload['candidate'];V.strict(visible,('id','claim','refs','atoms'))
            full=_candidate(current,binding,visible['atoms'])
            V.require(V.canonical(visible)==V.canonical({k:full[k] for k in ('id','claim','refs','atoms')}) and V._hex(candidate_sha) and candidate_sha==V.objhash(full),'candidate_sha_mismatch')
            candidate=visible
        template=_request(stage,rows,candidate)
        wire={'model':V.MODEL,'temperature':0,'top_p':1,'max_tokens':3072,'stream':True,'stream_options':{'include_usage':True},
              'chat_template_kwargs':{'enable_thinking':True,'reasoning_effort':'xhigh'},'thinking_token_budget':1536,**template}
        wire_json=V.canonical(wire)
        metadata=V.canonical({'case_id':INPUT_SOURCE_IDS[binding.digest],'allowed_ids':['c1','c2'],'candidate_ids':[] if candidate is None else [candidate['id']]})
        return V.Prepared(stage,wire_json,V.digest(wire_json),V.objhash(template),binding.digest,V.objhash(asdict(binding)),candidate_sha,trace_sha,metadata)

    def build_case(self,*args,**kwargs):
        raise ValueError('bundle_requires_late_qualification')

    def build_bundle_case(self,current,binding,raw):
        """Host after actual settled A. No authority, relation or type."""
        _source(current,binding);d=V.parse(raw);V.strict(d,('atoms',))
        c=_candidate(current,binding,d['atoms'])
        # Fixed narrow review-role requirements, not labels sent to model.
        # Even if S fulfills these refs, independent support must establish
        # original atom fidelity + actual relationship (not mere adjacency).
        required={'context_refs':['c1'],'event_refs':[],'action_refs':['c1'],'relation_refs':['c2']}
        return {'candidate':c,'required_refs':required,'allow_actor_recheck':True}

    def build_typed_proposal(self,current,binding,candidate,raw):
        """Host after actual settled Q, not semantic proof. Independent exact
        qualification support and live host review compiler remain mandatory."""
        rows=_source(current,binding)
        V.strict(candidate,('id','claim','source_sha256','version','refs','atoms'))
        full=_candidate(current,binding,candidate['atoms'])
        V.require(V.canonical(candidate)==V.canonical(full),'candidate_sha_mismatch')
        d=V.parse(raw);V.strict(d,('id','kind','qualifier','refs'))
        V.require(d['id']==full['id'] and d['refs']==full['refs'],'qualification_candidate_binding')
        V.require(d['kind'] in ('standing_statement','standing_policy') and d['qualifier'] in ('purpose','restriction'),'unsupported_typed_shape')
        q=d['qualifier']
        return {'kind':d['kind'],'addresses':[{'at':1,'quote':rows[0]['text'],'role':'primary'},{'at':2,'quote':rows[1]['text'],'role':q}],
                'links':[{'from':2,'to':1,'kind':q+'_of'}]}
def make_factory(executor):
    def factory():return BundleProvider(executor)
    return factory
