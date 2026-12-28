"""Offline r197 evidence consumer. No import of a runner or a writer.

rebuild() inspects even completely fabricated records; its return type is not
an authorization. Only validate() may return metadata to the commit path.
The trusted conductor port is deliberately unimplemented and closed.
"""
from dataclasses import asdict, dataclass
import math
import re
from typing import Protocol
from . import owner_memory_automatic_evidence as E
from . import owner_memory_native_settled_prefix_v1 as L
from . import owner_memory_native_host_strict_v1 as P
from . import owner_memory_actuality_anchor_v2 as AR
from . import owner_memory_scalar_reference_free_review_v3 as SRR2

MODE = E.HOST_STRICT_MODE
REVIEW_SHA = '0000000000000000000000000000000000000000000000000000000000000000'
REVIEWS = ("SUPPORT", "QUALIFY_SUPPORT")
need = E.need


@dataclass(frozen=True)
class Inspection:
    metadata_json: str
    head_sha256: str
    write_authorized: bool = False
    real_artifacts_verified: bool = False


def _canonical(raw):
    value = E.parse(raw)
    need(E.canon(value) == raw, "r197_noncanonical")
    return value


def _ingress(proof, current, channel, subject, session, now, deadline):
    need(type(proof) is E.AutomaticEvidence and type(proof.execution_mode) is str
         and proof.execution_mode == MODE == P.MODE == L.MODE
         and P.TRACE == "native-source-scope-host-strict-split-conditional-v3"
         and P.STAGES == E.STAGES == L.STAGES, "r197_protocol")
    need(type(current) is E.G.VerifiedSource and current.prior_user is False, "r197_source")
    a = E.IngressAuthority(**_canonical(proof.authority_json))
    b = E.B.BackgroundBinding(**_canonical(proof.binding_json))
    need(all(type(v) is str and bool(v) for v in
             (subject, session, current.message, b.epoch, b.memory_use_epoch,
              b.permission_version, b.opt_in_nonce)), "r197_source_fields")
    need(channel == b.channel == a.channel == "web" and b.subject == subject == a.subject
         and b.session == session == a.session and b.message == current.message == a.message
         and b.digest == E.sha(current.text) == a.source_sha256
         and b.received == current.observed_at, "r197_source_binding")
    need(a.writer == "ordinary_background_auto_v1" and type(a.policy_nonce) is str
         and re.fullmatch("[a-f0-9]{32}", a.policy_nonce) is not None
         and all(E.hx(v) for v in (a.policy_version, a.window, b.source_version, b.delivery_sha))
         and (a.window, a.epoch, a.memory_use_epoch, a.permission_version, a.floor, a.history_floor)
         == (b.admitted_window, b.epoch, b.memory_use_epoch, b.permission_version, b.floor, b.history_floor),
         "r197_authority")
    need(all(E.finite(z) for z in
             (now, deadline, a.admitted_at, a.absolute_deadline, a.floor, a.history_floor,
              b.floor, b.history_floor, b.received, b.review_deadline, b.retention_deadline,
              current.observed_at, current.usable_until, current.reference_until))
         and max(a.floor, a.history_floor) < min(a.admitted_at, b.received)
         and math.floor(a.admitted_at) <= b.received <= now < deadline
         and deadline <= min(a.absolute_deadline, b.review_deadline, b.retention_deadline,
                             current.usable_until, current.reference_until)
         and a.absolute_deadline <= a.admitted_at + 900 and b.received < a.admitted_at + 120
         and b.review_deadline <= b.received + 900, "r197_ingress_deadline")
    return a, b


def _review_record(stage, record, evaluated, source_sha, candidate_sha):
    need(evaluated["accepted_review_evidence"] is True
         and evaluated["mode"] == "same_model_reference_free_recheck"
         and evaluated["write_authorized"] is False and evaluated["semantic_truth_proven"] is False,
         "r197_audit_rejected")
    wire_sha = E.sha(record["wire_json"])
    raw_sha = E.sha(record["raw"])
    audit = dict(schema="same-model-reference-free-split-contract-review-v1", stage=stage,
                 source_sha256=source_sha, candidate_sha256=candidate_sha,
                 input_sha256=wire_sha, output_sha256=raw_sha, review=evaluated)
    return dict(stage=stage, verifier_sha256=REVIEW_SHA, mode=evaluated["mode"],
                input_sha256=wire_sha, output_sha256=raw_sha, verdict="SUPPORTED",
                audit_json=E.canon(audit), audit_sha256=E.dig(audit))


def _relation(conditions):
    need(conditions in ("preserved", "not_applicable"), "r197_conditions")
    return dict(schema="r181-scalar-relationship-v1", action_ref="c1", qualifier_ref="c2",
                joint_refs=["c1","c2"], direction="qualifier_to_action", polarity="affirmed",
                relation="purpose", conditions=conditions)


def rebuild(proof, current, channel, subject, session, now, *, job_sha256, deadline):
    """Untrusted shape only. No externally supplied prior, verdict or typed graph."""
    a, b = _ingress(proof, current, channel, subject, session, now, deadline)
    ident = L.identity(current, b, job_sha256, deadline)
    candidate, scope = E.native_scope(current, b)
    need(proof.candidate_json == E.canon(candidate) and proof.scope_json == E.canon(scope),
         "r197_scope")
    records = _canonical(proof.settlements_json)
    need(type(records) is list and len(records) == len(E.STAGES), "r197_nine_records")
    # Rebuild every prior in order from exact raw, with both original request
    # builders, host schema checks, stage semantics and historical lease times.
    state = L.replay_shape_only(records, current, b, ident, now=now)
    need(state["eligible_shape_only"] is True and state["pending"] is None
         and state["real_artifacts_verified"] is False and state["write_authorized"] is False
         and proof.trace_json == E.canon(state["trace"]), "r197_ineligible_chain")
    prior = state["prior"]
    need(prior["I"]["c1"]["v"] == "USEFUL" and prior["I"]["c2"]["v"] in ("USEFUL","UNCERTAIN")
         and prior["L"]["lane"] == "KEEP_DURABLE" and prior["L"]["evidence"] == list(E.BOTH),
         "r197_review_only")
    provider = P.SP.SourceScopeScalarAutoProvider(P.denied)
    rows = E.L.source_evidence(current)
    reviewers, packet, raw_prior = {}, None, {}
    prev = L.seed(ident)
    for stage, record in zip(E.STAGES, records):
        raw = record["raw"]
        # Canonical equality is type-sensitive even for bool vs int. Never
        # compare the digest of a re-serialized object with the raw digest.
        need(E.canon(record["settlement"]) == E.canon(L.expected_settlement(ident, record, prev))
             and E.canon(E.parse(raw)) == E.canon(prior[stage]), "r197_exact_settlement")
        prev = E.dig(record["settlement"])
        if stage == "QUALIFY":
            packet = provider.build_typed_proposal(current, b, candidate, raw)
        if stage in REVIEWS:
            reviewed = SRR2.validate_review_output(stage, raw, current.text, rows, candidate,
                                                     raw_prior, scope, ident.binding_sha256, packet)
            reviewers[stage] = _review_record(stage, record, reviewed, b.digest, ident.candidate_sha256)
        raw_prior[stage] = prior[stage]
    need(prev == state["last_settlement_sha256"] and E.canon(reviewers) == proof.reviewers_json,
         "r197_reviewers")
    for k in ("plan_sha256","raw_sse_sha256","owned_exit_sha256","readiness_link_sha256",
              "prepost_request_sha256","prepost_grant_sha256","prepost_sent_sha256",
              "prepost_host_confirm_sha256"):
        need(len({r["artifact_manifest"][k] for r in records}) == len(records), "r197_reused_artifact")
    # This guard is only for deterministic compiler replay. The live binding
    # is independently required before and after verification by validate().
    review = E.B.compile_background(current=current, binding=b, guard=lambda:(current,b,now),
                                    typed_proposal=P.SP.CR.base_packet(packet))
    need(review.get("structural_shape_valid") is True and review["semantic_relation_verified"] is False
         and review["write_authorized"] is False and review["review_envelope_json"] == proof.review_json
         and review["review_envelope_sha256"] == E.sha(proof.review_json)
         and review["packet_sha256"] == E.dig(P.SP.CR.base_packet(packet)), "r197_typed_review")
    env = _canonical(proof.review_json)
    exact = [dict(start=r["start"],end=r["end"],quote=r["text"],role="assertion") for r in rows]
    need(env["evidence"] == exact and env["source_span"] == [rows[0]["start"],rows[1]["end"]]
         and env["relation_state"] == "UNVERIFIED" and env["confirmation_supported"] is False
         and env["write_authorized"] is False, "r197_evidence")
    conditional=P.SP.CR.render_verified(current.text,rows,prior["RELATION"],prior["SUPPORT"],prior["QUALIFY"],prior["QUALIFY_SUPPORT"])
    body=conditional["body"]
    need(0<len(body)<=480 and E.O.value_source_allowed(body),"r206_conditional_render_unsafe")
    need(type(proof.body) is str and proof.body == body, "r197_body")
    meta = dict(version=1, non_executable=True, approval_kind="ordinary_automatic_background_policy",
                execution_mode=MODE, source_sha=b.digest, scope=E.G.SCOPE,
                source_id=E.G.source_id(channel,subject,session,current.message),
                source_version=b.source_version, delivery_sha=b.delivery_sha, decision_sha=E.dig(asdict(proof)),
                authority_sha=E.sha(proof.authority_json), binding_sha=ident.binding_sha256,
                scope_sha=ident.scope_sha256, candidate_sha=ident.candidate_sha256,
                review_sha=E.sha(proof.review_json), trace_sha=E.sha(proof.trace_json),
                settlements_sha=E.sha(proof.settlements_json), reviewers_sha=E.sha(proof.reviewers_json),
                body_sha=E.sha(body), reference_until=current.reference_until, write_deadline=a.absolute_deadline,
                evidence_spans=[dict(start=r["start"],end=r["end"],quote_sha=E.sha(r["text"])) for r in rows],
                semantic_contract=_relation(prior["RELATION"]["conditions"]),
                conditional_contract=conditional["contract"],
                actuality_contract=AR.roles_metadata(prior["ACTUALITY"],prior["SUPPORT"],candidate["id"]),
                job_sha256=job_sha256, settlement_head_sha256=prev)
    return Inspection(E.canon(meta), prev)

def check_meaning(meaning, current, inspection):
    """Exact structural comparison. The caller must independently obtain trust."""
    need(type(inspection) is Inspection and type(meaning) is E.G.GroupMeaning
         and type(current) is E.G.VerifiedSource and current.prior_user is False
         and meaning.typed_auto_v1 == inspection.metadata_json, "r197_metadata")
    meta = _canonical(inspection.metadata_json)
    rows = E.L.source_evidence(current)
    spans = tuple(E.G.EvidenceSpan(current,r["start"],r["end"],"assertion") for r in rows)
    need(len(rows) == 2 and type(meaning.evidence) is tuple
         and all(type(e) is E.G.EvidenceSpan and type(e.start) is type(e.end) is int
                 and type(e.source) is E.G.VerifiedSource for e in meaning.evidence)
         and meaning == E.G.GroupMeaning("knowledge","assertion",meaning.statement,
                                         meaning.statement[:80],spans,typed_auto_v1=inspection.metadata_json)
         and meta["body_sha"] == E.sha(meaning.statement) and meta["source_sha"] == E.sha(current.text)
         and meta["non_executable"] is True and meta["execution_mode"] == MODE
         and meta["settlement_head_sha256"] == inspection.head_sha256, "r197_meaning")
    return meta


@dataclass(frozen=True)
class LiveRun:
    """Produced by the future pinned conductor under host ownership only."""
    job_sha256: str
    deadline: float
    current: E.G.VerifiedSource
    authority_json: str
    binding_json: str
    decision_sha256: str
    head_sha256: str


class Conductor(Protocol):
    # Implementation must check the exact loaded host, active root, original
    # delivery, permissions, floor/epoch, fresh grant and minimum deadline.
    def check_mount(self, fixture_root, policy_version, guard_callback) -> None: ...
    def active(self) -> LiveRun: ...
    def verified_record_json(self, stage: str) -> str:
        """Re-read exact settled native files including raw SSE, exit,
        readiness, counters and prePOST. Never echo a supplied record."""
        ...
    def active_proof(self) -> E.AutomaticEvidence: ...
    def clock(self) -> float: ...
    async def issue_locked(self, policy, ref, proof, live): ...


TRUSTED_NATIVE_PORT_ENABLED=False
TRUSTED_HOST_SHA='0000000000000000000000000000000000000000000000000000000000000000'
def _trusted_conductor() -> Conductor:
    # Hard-disabled ahead of any imports, host state or disk access.
    if TRUSTED_NATIVE_PORT_ENABLED is not True:raise RuntimeError("r197_trusted_native_conductor_disabled")
    import sys,inspect,hashlib
    from pathlib import Path
    module=sys.modules.get("typed_native_nine_host_DISABLED")
    expected=Path('/nonexistent/local-user/Dear/.saya-tools/q08-owner-review-2026-12-22/independent-96/r206-precold-scheduling-offline-v1/disabled-corpus-v4/02-nine-OFFLINE-REDACTED/candidate-enabled/host/typed_native_nine_host_DISABLED.py')
    need(module is not None and Path(module.__file__).resolve()==expected and expected.resolve()==expected and hashlib.sha256(expected.read_bytes()).hexdigest()==TRUSTED_HOST_SHA,"r197 trusted host pin")
    port=module.get_native_port()
    need(type(port) is module.NativeEvidencePort and Path(inspect.getfile(type(port))).resolve()==expected,"r197 exact trusted host port")
    return port


def _same_run(run, proof, current, now):
    need(type(run) is LiveRun and type(current) is E.G.VerifiedSource
         and type(run.current) is E.G.VerifiedSource and type(proof) is E.AutomaticEvidence
         and proof.execution_mode == MODE and run.decision_sha256 == E.dig(asdict(proof))
         and run.authority_json == proof.authority_json and run.binding_json == proof.binding_json
         and E.canon(asdict(run.current)) == E.canon(asdict(current))
         and E.hx(run.job_sha256) and E.hx(run.head_sha256)
         and E.finite(now) and E.finite(run.deadline) and now < run.deadline, "r197_active_run")


def _verified(proof, current, channel, subject, session, now):
    port = _trusted_conductor()
    run = port.active()
    _same_run(run, proof, current, now)
    result = rebuild(proof, current, channel, subject, session, now,
                     job_sha256=run.job_sha256, deadline=run.deadline)
    need(result.head_sha256 == run.head_sha256, "r197_live_head")
    # Record retrieval accepts a stage name only. Content, job, nonce, raw
    # and the native settlement event must come from independent trusted state.
    for stage, row in zip(E.STAGES, _canonical(proof.settlements_json)):
        actual = port.verified_record_json(stage)
        need(type(actual) is str and actual == E.canon(row), "r197_unverified_artifact")
    end = port.active()
    at = port.clock()
    _same_run(end, proof, current, at)
    need(now <= at and E.canon(asdict(run)) == E.canon(asdict(end)), "r197_run_changed")
    return result


def validate(proof, current, channel, subject, session, now):
    return _canonical(_verified(proof,current,channel,subject,session,now).metadata_json)


def meaning_metadata(meaning, current):
    port = _trusted_conductor()
    proof = port.active_proof()
    need(type(proof) is E.AutomaticEvidence and proof.execution_mode == MODE, "r197_active_proof")
    b = E.B.BackgroundBinding(**_canonical(proof.binding_json))
    result = _verified(proof,current,b.channel,b.subject,b.session,port.clock())
    return check_meaning(meaning,current,result)


def require_mount(root, policy_version, reviewers, guard_callback):
    need(E.hx(policy_version) and type(reviewers) is dict
         and reviewers == {s:REVIEW_SHA for s in REVIEWS} and callable(guard_callback),
         "r197_mount_pins")
    need(_trusted_conductor().check_mount(root,policy_version,guard_callback) is None,
         "r197_untrusted_mount")


def require_issue(policy, ref, proof, live):
    # The existing host-owned live guard callback is an additional veto.
    # Neither its True return nor a structurally consistent proof suffices.
    from .owner_memory_automatic_policy import OrdinaryPolicy, Ref
    need(type(policy) is OrdinaryPolicy and type(ref) is Ref and policy.active is ref
         and type(ref.authority) is E.IngressAuthority and policy.execution_mode == MODE
         and policy.enabled is True and ref.source_id in policy.used
         and policy.nonce == ref.authority.policy_nonce and policy.version == ref.authority.policy_version
         and ref.source_id not in policy._native_issued, "r197_issue_identity")
    require_mount(policy._native_root, policy.version, policy.reviewers, policy.real_guard_check)
    port = _trusted_conductor()
    a = ref.authority
    meta = validate(proof, port.active().current, a.channel, a.subject, a.session, port.clock())
    need(meta["source_id"] == ref.source_id and policy.real_guard_check(ref,proof) is True
         and policy.active is ref and policy.permit is None and live() is True
         and ref.source_id not in policy._native_issued, "r197_permit_denied")
    policy._native_issued.add(ref.source_id)


class Attempt:
    """One create attempt, then only confirmed receipt reconciliation."""
    def __init__(self):
        self.created_attempted = False
        self.receipt_seen = False
        self.repair_attempted = False

    def begin(self, repair_only):
        need(type(repair_only) is bool, "r197_repair_flag")
        if repair_only:
            need(self.created_attempted and self.receipt_seen and not self.repair_attempted,
                 "r197_unconfirmed_repair")
            self.repair_attempted = True
        else:
            need(not self.created_attempted, "r197_create_replay")
            self.created_attempted = True

    def readback(self):
        need(self.created_attempted, "r197_receipt_before_create")
        self.receipt_seen = True
