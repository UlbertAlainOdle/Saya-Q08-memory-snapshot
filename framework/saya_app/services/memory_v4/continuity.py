"""Versioned object, episode and evidence keys for verified owner facts."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json
import re

from .models import ValidationError, _contains_secret
from ..memory_origin import current_origin


_ACTIVE_BINDING = ContextVar("owner_fact_binding", default=None)
_KEY = re.compile(r"[a-zA-Z0-9_-]{1,80}")
_SCOPE = ("project", "saya-owner-shared", "user")
_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS owner_objects (
        subject TEXT NOT NULL, object_id TEXT NOT NULL, scene TEXT NOT NULL, label TEXT NOT NULL,
        PRIMARY KEY(subject, object_id)
    )""",
    """CREATE TABLE IF NOT EXISTS owner_episodes (
        subject TEXT NOT NULL, episode_id TEXT NOT NULL, object_id TEXT NOT NULL,
        PRIMARY KEY(subject, episode_id),
        FOREIGN KEY(subject, object_id) REFERENCES owner_objects(subject, object_id)
    )""",
    """CREATE TABLE IF NOT EXISTS owner_fact_bindings (
        memory_id TEXT NOT NULL, revision INTEGER NOT NULL, subject TEXT NOT NULL,
        episode_id TEXT NOT NULL, property TEXT NOT NULL, effective_at TEXT, evidence_ids TEXT NOT NULL,
        PRIMARY KEY(memory_id, revision),
        FOREIGN KEY(memory_id) REFERENCES memory_items(id) ON DELETE CASCADE,
        FOREIGN KEY(subject, episode_id) REFERENCES owner_episodes(subject, episode_id)
    )""",
    """CREATE INDEX IF NOT EXISTS idx_owner_facts_episode
       ON owner_fact_bindings(subject, episode_id, property)""",
    """CREATE TABLE IF NOT EXISTS owner_relation_overrides (
        subject TEXT NOT NULL, left_id TEXT NOT NULL, right_id TEXT NOT NULL,
        source_id TEXT NOT NULL, relation TEXT NOT NULL,
        PRIMARY KEY(subject, left_id, right_id),
        FOREIGN KEY(left_id) REFERENCES memory_items(id) ON DELETE CASCADE,
        FOREIGN KEY(right_id) REFERENCES memory_items(id) ON DELETE CASCADE
    )""",
    """CREATE TABLE IF NOT EXISTS owner_episode_splits (
        memory_id TEXT NOT NULL, split_revision INTEGER NOT NULL,
        original_episode TEXT NOT NULL, split_episode TEXT NOT NULL,
        PRIMARY KEY(memory_id, split_revision),
        FOREIGN KEY(memory_id) REFERENCES memory_items(id) ON DELETE CASCADE
    )""",
)
_FORGET_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS owner_forget_meta (
        memory_id TEXT PRIMARY KEY,
        scope_type TEXT NOT NULL,
        scope_id TEXT NOT NULL,
        subject TEXT NOT NULL,
        origin_channel TEXT NOT NULL,
        forgotten_at TEXT NOT NULL,
        forgotten_revision INTEGER NOT NULL,
        had_scoped_history INTEGER NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS owner_forget_guards (
        guard_hash TEXT PRIMARY KEY,
        memory_id TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""",
    """CREATE INDEX IF NOT EXISTS idx_owner_forget_guards_memory
       ON owner_forget_guards(memory_id)""",
)


@dataclass(frozen=True)
class SourceSpan:
    """Projection of an authorized user message resolved by the host."""

    source_id: str
    subject: str
    text: str
    start: int
    end: int
    observed_at: str

    def clip(self):
        if not self.source_id or not 0 <= self.start < self.end <= len(self.text) or self.end-self.start > 320:
            raise ValidationError("invalid owner evidence span")
        fragment = self.text[self.start:self.end]
        if fragment != fragment.strip() or _contains_secret(fragment):
            raise ValidationError("invalid owner evidence text")
        when = datetime.fromisoformat(self.observed_at)
        if when.tzinfo is None:
            raise ValidationError("owner evidence requires a time zone")
        return fragment


@dataclass(frozen=True)
class OwnerFactBinding:
    subject: str
    object_id: str
    label: str
    episode_id: str
    property: str
    scene: str
    spans: tuple[SourceSpan, ...]
    effective_at: str | None = None

    @property
    def predicate(self):
        key = json.dumps([self.subject, self.scene, self.object_id, self.episode_id, self.property])
        return "owner_fact_" + sha256(key.encode()).hexdigest()[:32]

    def fingerprint(self):
        sources = [(span.source_id, span.start, span.end, span.observed_at,
                    sha256(span.clip().encode()).hexdigest()) for span in self.spans]
        body = json.dumps([self.predicate, self.label, self.effective_at, sources], ensure_ascii=False)
        return sha256(body.encode()).hexdigest()

    def evidence(self, message_id, current_text, evidence_type):
        origin = (current_origin() or {}).get("origin", {})
        if (origin.get("verification") != "verified" or origin.get("verified_subject") != self.subject
                or origin.get("visibility", {}).get("kind") != "private"):
            raise ValidationError("unverified owner continuity scope")
        current = [span for span in self.spans if span.source_id == message_id and span.text == current_text]
        if len(current) != 1:
            raise ValidationError("continuity requires one current owner attestation")
        result = []
        for span in self.spans:
            fragment = span.clip()
            matching = span is current[0]
            result.append(evidence_type(span.source_id, "user_message" if matching else "conversation_context",
                                        "assertion" if matching else "context", fragment,
                                        span.start, span.end, span.observed_at))
        return result


@contextmanager
def bind_owner_fact(binding):
    """Accept host-built bindings. Model actions cannot supply this context."""
    if (not isinstance(binding, OwnerFactBinding) or not binding.subject
            or not all(_KEY.fullmatch(value) for value in
                       (binding.object_id, binding.episode_id, binding.property, binding.scene))
            or not 1 <= len(binding.spans) <= 8 or not 1 <= len(binding.label.strip()) <= 120
            or _contains_secret(binding.label)
            or any(span.subject != binding.subject for span in binding.spans)
            or len({span.source_id for span in binding.spans}) != len(binding.spans)
            or not any(binding.label in span.clip() for span in binding.spans)):
        raise ValidationError("invalid owner continuity binding")
    if binding.effective_at and datetime.fromisoformat(binding.effective_at).tzinfo is None:
        raise ValidationError("effective time needs a time zone")
    token = _ACTIVE_BINDING.set(binding)
    try:
        yield
    finally:
        _ACTIVE_BINDING.reset(token)


def current_owner_fact():
    return _ACTIVE_BINDING.get()


def initialize(connection):
    for statement in _SCHEMA:
        connection.execute(statement)
    connection.execute("INSERT OR IGNORE INTO memory_meta(key, value) VALUES ('owner_continuity_schema', '1')")
    if connection.execute("SELECT value FROM memory_meta WHERE key='owner_continuity_schema'").fetchone()[0] != "1":
        raise ValidationError("unsupported owner continuity schema")


def save_binding(connection, binding, memory, evidence):
    if ((memory["scope_type"], memory["scope_id"], memory["subject"]) != _SCOPE
            or binding.predicate != memory["predicate"] or memory["locked"] or memory["lifecycle"] != "active"):
        raise ValidationError("invalid owner continuity write target")
    initialize(connection)
    subject, obj, episode = binding.subject, binding.object_id, binding.episode_id
    connection.execute("INSERT OR IGNORE INTO owner_objects VALUES (?, ?, ?, ?)",
                       (subject, obj, binding.scene, binding.label))
    stored = connection.execute(
        "SELECT scene, label FROM owner_objects WHERE subject=? AND object_id=?", (subject, obj)).fetchone()
    if tuple(stored) != (binding.scene, binding.label):
        raise ValidationError("owner object identity changed")
    connection.execute("INSERT OR IGNORE INTO owner_episodes VALUES (?, ?, ?)", (subject, episode, obj))
    stored = connection.execute(
        "SELECT object_id FROM owner_episodes WHERE subject=? AND episode_id=?", (subject, episode)).fetchone()
    if stored[0] != obj:
        raise ValidationError("owner episode belongs to a different object")
    original = connection.execute(
        "SELECT effective_at, evidence_ids FROM owner_fact_bindings WHERE memory_id=? AND revision=?",
        (memory["id"], memory["revision"])).fetchone()
    if original and original[0] != binding.effective_at:
        raise ValidationError("owner event time requires a new revision")
    evidence_ids = set(json.loads(original[1])) if original else set()
    evidence_ids.update(item.bind(memory["id"]).id for item in evidence)
    connection.execute(
        """INSERT INTO owner_fact_bindings VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(memory_id,revision) DO UPDATE SET evidence_ids=excluded.evidence_ids""",
        (memory["id"], memory["revision"], subject, episode, binding.property,
         binding.effective_at, json.dumps(sorted(evidence_ids))),
    )


def related_facts(connection, *, subject, memory_id, revision):
    """Use the latest episode assignment while returning current fact versions."""
    if not connection.execute(
        "SELECT 1 FROM memory_meta WHERE key='owner_continuity_schema' AND value='1'"
    ).fetchone():
        return []
    existing = connection.execute(
        """WITH focus AS (
               SELECT episode.episode_id, episode.object_id FROM owner_fact_bindings AS binding
               JOIN owner_episodes AS episode ON episode.subject=binding.subject AND episode.episode_id=binding.episode_id
               WHERE binding.subject=? AND binding.memory_id=? AND binding.revision<=?
               ORDER BY binding.revision DESC LIMIT 1
           )
           SELECT fact.id, fact.revision,
                  CASE WHEN episode.episode_id=focus.episode_id THEN 'same_episode' ELSE 'same_object' END
           FROM focus
           JOIN owner_episodes AS episode ON episode.object_id=focus.object_id AND episode.subject=?
           JOIN owner_fact_bindings AS binding ON binding.episode_id=episode.episode_id AND binding.subject=episode.subject
           JOIN memory_items AS fact ON fact.id=binding.memory_id
           WHERE binding.memory_id<>? AND fact.lifecycle='active' AND fact.scope_type='project'
             AND fact.scope_id='saya-owner-shared' AND fact.subject='user'
             AND binding.revision=(SELECT MAX(prior.revision) FROM owner_fact_bindings AS prior
                                   WHERE prior.memory_id=fact.id AND prior.revision<=fact.revision)
           ORDER BY (episode.episode_id=focus.episode_id) DESC, fact.updated_at DESC, fact.id""",
        (subject, memory_id, revision, subject, memory_id),
    ).fetchall()
    if not connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_relation_overrides'"
    ).fetchone():
        return existing
    manual = connection.execute(
        """SELECT fact.id, fact.revision, override.relation, override.source_id
           FROM owner_relation_overrides AS override
           JOIN memory_items AS fact ON fact.id=CASE WHEN override.left_id=?
                                                THEN override.right_id ELSE override.left_id END
           WHERE override.subject=? AND (override.left_id=? OR override.right_id=?)
             AND fact.lifecycle='active' AND fact.scope_type='project'
             AND fact.scope_id='saya-owner-shared' AND fact.subject='user'
           ORDER BY fact.id""",
        (memory_id, subject, memory_id, memory_id),
    ).fetchall()
    overridden = {row[0] for row in manual}
    return [row for row in existing if row[0] not in overridden] + [
        (identifier, number, relation if direction == memory_id or relation == 'related' else f"incoming:{relation}")
        for identifier, number, relation, direction in manual if relation != 'removed']


def set_relation_override(connection, subject, source, target, relation):
    from ..memory_graph import ORDERED_RELATIONS, closes_directed_cycle

    if source == target or relation not in ORDERED_RELATIONS | {'related', 'supports', 'removed', 'automatic'}:
        raise ValidationError("invalid owner memory relationship")
    initialize(connection)
    left, right = sorted((source, target))
    if relation == "automatic":
        connection.execute("DELETE FROM owner_relation_overrides WHERE subject=? AND left_id=? AND right_id=?",
                           (subject, left, right))
        return
    if relation in ORDERED_RELATIONS:
        edges = connection.execute(
            """SELECT source_id, CASE WHEN source_id=left_id THEN right_id ELSE left_id END
               FROM owner_relation_overrides
               WHERE subject=? AND relation=? AND NOT (left_id=? AND right_id=?)""",
            (subject, relation, left, right),
        )
        if closes_directed_cycle(edges, source, target):
            raise ValidationError('ordered owner relationship would form a cycle')
    connection.execute(
        """INSERT INTO owner_relation_overrides VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(subject, left_id, right_id) DO UPDATE SET source_id=excluded.source_id,
                                                                relation=excluded.relation""",
        (subject, left, right, source, relation),
    )


def known_reading_objects(connection, subject, title, *, author=None, before=None):
    if not connection.execute(
        "SELECT 1 FROM memory_meta WHERE key='owner_continuity_schema' AND value='1'"
    ).fetchone():
        return []
    rows = connection.execute(
        """SELECT DISTINCT object.object_id, fact.id, binding.evidence_ids
           FROM owner_objects AS object
           JOIN owner_episodes AS episode ON episode.subject=object.subject AND episode.object_id=object.object_id
           JOIN owner_fact_bindings AS binding ON binding.subject=episode.subject AND binding.episode_id=episode.episode_id
           JOIN memory_items AS fact ON fact.id=binding.memory_id
           WHERE object.subject=? AND object.scene='reading' AND object.label=?
             AND fact.lifecycle='active' AND fact.scope_type='project' AND fact.scope_id='saya-owner-shared'
             AND fact.subject='user'
             AND COALESCE(json_extract(fact.metadata_json, '$.owner_reading_link_disputed'), 0)=0
             AND binding.revision=(SELECT MAX(prior.revision) FROM owner_fact_bindings AS prior
                                   WHERE prior.memory_id=fact.id AND prior.revision<=fact.revision)""",
        (subject, title),
    ).fetchall()
    if author is None and before is None:
        return [(row[0],row[1]) for row in rows]
    from ..chat_time_context import parse_time
    from ..owner_memory_followups import is_reading_opening, reading_author

    matches = []
    cutoff = parse_time(before) if before else None
    for object_id, memory_id, identifiers in rows:
        quotes = connection.execute(
            """SELECT quote, observed_at FROM memory_evidence
               WHERE memory_id=? AND id IN (SELECT value FROM json_each(?))""",
            (memory_id, identifiers),
        )
        for quote, observed_at in quotes:
            if not is_reading_opening(quote) or (author is not None and reading_author(quote) != author):
                continue
            observed = parse_time(observed_at)
            if cutoff is None or observed and observed < cutoff:
                matches.append((object_id, memory_id))
                break
    return matches


def has_qq_reading_overlap(connection, binding, bot_id):
    """Recognize an export of two already-recorded messages from the same QQ conversation."""
    if (binding.scene != 'reading' or len(binding.spans) < 2
            or any(not span.source_id.startswith('qq:') for span in binding.spans)
            or not connection.execute(
                "SELECT 1 FROM memory_meta WHERE key='owner_continuity_schema' AND value='1'"
            ).fetchone()):
        return False
    source_keys = {(span.clip(), int(datetime.fromisoformat(span.observed_at).timestamp()))
                   for span in binding.spans}
    if len(source_keys) != len(binding.spans):
        return False
    rows = connection.execute(
        """SELECT binding.memory_id, binding.revision, evidence.quote, evidence.observed_at
           FROM owner_objects AS object
           JOIN owner_episodes AS episode ON episode.subject=object.subject AND episode.object_id=object.object_id
           JOIN owner_fact_bindings AS binding ON binding.subject=episode.subject AND binding.episode_id=episode.episode_id
           JOIN memory_items AS fact ON fact.id=binding.memory_id
           JOIN json_each(binding.evidence_ids) AS saved
           JOIN memory_evidence AS evidence ON evidence.id=saved.value AND evidence.memory_id=fact.id
           WHERE object.subject=? AND object.scene='reading' AND object.label=? AND binding.property=?
             AND fact.scope_type='project' AND fact.scope_id='saya-owner-shared' AND fact.subject='user'
             AND json_extract(fact.metadata_json, '$.origin.bot_id')=? AND evidence.source_id LIKE 'qq:%'""",
        (binding.subject, binding.label, binding.property, str(bot_id)),
    )
    known = {}
    for memory_id, revision, quote, reported_at in rows:
        if reported_at:
            instant = datetime.fromisoformat(reported_at)
            if instant.tzinfo is not None:
                known.setdefault((memory_id, revision), set()).add((quote, int(instant.timestamp())))
    return any(source_keys <= proof for proof in known.values())


def move_episode(store, connection, item, subject, *, undo):
    """Version an explicit split without changing the fact or its evidence."""
    initialize(connection)
    prior = connection.execute(
        """SELECT binding.*, episode.object_id FROM owner_fact_bindings AS binding
           JOIN owner_episodes AS episode ON episode.subject=binding.subject AND episode.episode_id=binding.episode_id
           WHERE binding.memory_id=? AND binding.revision<=? AND binding.subject=?
           ORDER BY binding.revision DESC LIMIT 1""",
        (item.id, item.revision, subject),
    ).fetchone()
    if not prior:
        raise ValidationError("no verified episode binding for this fact revision")
    if undo:
        move = connection.execute(
            "SELECT original_episode, split_episode FROM owner_episode_splits WHERE memory_id=? AND split_revision=?",
            (item.id, item.revision),
        ).fetchone()
        if not move or move["split_episode"] != prior["episode_id"]:
            raise ValidationError("no split can be undone at this revision")
        target = move["original_episode"]
    else:
        target = "split_" + sha256(f"{item.id}:{item.revision}".encode()).hexdigest()[:24]
        connection.execute("INSERT INTO owner_episodes VALUES (?, ?, ?)", (subject, target, prior["object_id"]))
    metadata = item.metadata | {"owner_episode_override": target}
    result = store.update_memory(item.id, {"metadata": metadata}, operation="episode_split_undo" if undo else "episode_split",
                                 reason="owner episode correction", actor="owner")
    updated = result["memory"]["revision"]
    connection.execute("INSERT INTO owner_fact_bindings VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (item.id, updated, subject, target, prior["property"], prior["effective_at"], prior["evidence_ids"]))
    if not undo:
        connection.execute("INSERT INTO owner_episode_splits VALUES (?, ?, ?, ?)",
                           (item.id, updated, prior["episode_id"], target))
    return updated


def _guard_digest(parts):
    return sha256(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def predicate_forget_guard(scope_type, scope_id, subject, predicate):
    return _guard_digest(["predicate", str(scope_type or ""), str(scope_id or ""), str(subject or ""), str(predicate or "")])


def continuity_spans_forget_guard(subject, scene, prop, bot_id, pairs):
    ordered = sorted({(int(sec), str(qhash)) for sec, qhash in pairs})
    return _guard_digest(["continuity_spans", str(subject or ""), str(scene or ""), str(prop or ""),
                          str(bot_id or ""), ordered])


def initialize_forget_guards(connection):
    for statement in _FORGET_SCHEMA:
        connection.execute(statement)
    cols = {row[1] for row in connection.execute("PRAGMA table_info(owner_forget_meta)").fetchall()}
    if "had_scoped_history" not in cols:
        connection.execute("ALTER TABLE owner_forget_meta ADD COLUMN had_scoped_history INTEGER NOT NULL DEFAULT 0")


def compute_forget_guards(connection, item, evidence_rows=()):
    """Derive content-free anti-reflow SHA-256 markers before purging a memory."""
    guards = {predicate_forget_guard(item.scope_type, item.scope_id, item.subject, item.predicate)}
    origin = (item.metadata or {}).get("origin") if isinstance(item.metadata, dict) else {}
    origin = origin if isinstance(origin, dict) else {}
    verified_subject = str(origin.get("verified_subject") or item.subject or "")
    bot_id = str(origin.get("bot_id") or "")
    source_ids = []
    evidence_map = {}
    for row in evidence_rows:
        ev_id = str(row["id"] if isinstance(row, dict) or hasattr(row, "keys") else row.id)
        src_type = str(row["source_type"] if isinstance(row, dict) or hasattr(row, "keys") else row.source_type)
        src_id = str(row["source_id"] if isinstance(row, dict) or hasattr(row, "keys") else row.source_id)
        quote = str(row["quote"] if isinstance(row, dict) or hasattr(row, "keys") else row.quote)
        obs = str(row["observed_at"] if isinstance(row, dict) or hasattr(row, "keys") else row.observed_at)
        source_ids.append(src_id)
        guards.add(_guard_digest(["evidence_source", item.scope_type, item.scope_id or "", item.subject, src_type, src_id]))
        qhash = sha256(quote.encode("utf-8")).hexdigest()
        sec = None
        if obs:
            try:
                instant = datetime.fromisoformat(obs.replace("Z", "+00:00"))
                if instant.tzinfo is not None:
                    sec = int(instant.timestamp())
            except ValueError:
                sec = None
        if sec is not None:
            guards.add(_guard_digest(["timed_quote", verified_subject, bot_id, sec, qhash]))
        evidence_map[ev_id] = (sec, qhash)

    has_schema = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_fact_bindings'"
    ).fetchone()
    if has_schema:
        rows = connection.execute(
            """SELECT binding.subject, object.scene, binding.property, binding.evidence_ids
               FROM owner_fact_bindings AS binding
               JOIN owner_episodes AS episode ON episode.subject=binding.subject AND episode.episode_id=binding.episode_id
               JOIN owner_objects AS object ON object.subject=episode.subject AND object.object_id=episode.object_id
               WHERE binding.memory_id=?""",
            (item.id,),
        ).fetchall()
        for b_subject, scene, prop, raw_ids in rows:
            try:
                ids = json.loads(raw_ids)
            except (TypeError, ValueError):
                ids = []
            pairs = [evidence_map[eid] for eid in ids if eid in evidence_map and evidence_map[eid][0] is not None]
            if pairs:
                guards.add(continuity_spans_forget_guard(b_subject, scene, prop, bot_id, pairs))
                guards.add(continuity_spans_forget_guard(b_subject, scene, prop, "", pairs))
    had_scoped = bool(
        item.scope_id == "saya-owner-shared"
        and isinstance(item.metadata, dict)
        and (isinstance(item.metadata.get("owner_scene"), str)
             or item.metadata.get("owner_mention_policy") == "direct_only")
    )
    if not had_scoped and connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='memory_versions'"
    ).fetchone():
        had_scoped = connection.execute(
            """SELECT 1 FROM memory_versions
               WHERE memory_id=?
                 AND json_extract(snapshot_json, '$.scope_id')='saya-owner-shared'
                 AND (json_type(snapshot_json, '$.metadata.owner_scene')='text'
                      OR json_extract(snapshot_json, '$.metadata.owner_mention_policy')='direct_only')
               LIMIT 1""",
            (item.id,),
        ).fetchone() is not None
    meta = {
        "memory_id": item.id,
        "scope_type": str(item.scope_type or ""),
        "scope_id": str(item.scope_id or ""),
        "subject": str(item.subject or ""),
        "origin_channel": str(origin.get("channel") or "unknown"),
        "forgotten_revision": int(item.revision),
        "had_scoped_history": int(had_scoped),
    }
    return meta, sorted(guards), list(dict.fromkeys(source_ids))


def purge_forgotten_continuity(connection, memory_id, meta, guard_hashes, forgotten_at):
    """Persist content-free anti-reflow metadata and remove managed continuity rows."""
    initialize_forget_guards(connection)
    if meta:
        connection.execute(
            """INSERT INTO owner_forget_meta(
                   memory_id, scope_type, scope_id, subject, origin_channel,
                   forgotten_at, forgotten_revision, had_scoped_history
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(memory_id) DO UPDATE SET
                   forgotten_at=excluded.forgotten_at,
                   forgotten_revision=MAX(owner_forget_meta.forgotten_revision, excluded.forgotten_revision),
                   had_scoped_history=MAX(owner_forget_meta.had_scoped_history, excluded.had_scoped_history)""",
            (
                str(memory_id),
                str(meta.get("scope_type") or ""),
                str(meta.get("scope_id") or ""),
                str(meta.get("subject") or ""),
                str(meta.get("origin_channel") or "unknown"),
                str(forgotten_at),
                int(meta.get("forgotten_revision") or 1),
                int(bool(meta.get("had_scoped_history"))),
            ),
        )
    if guard_hashes:
        connection.executemany(
            "INSERT OR IGNORE INTO owner_forget_guards(guard_hash, memory_id, created_at) VALUES (?, ?, ?)",
            [(str(digest), str(memory_id), str(forgotten_at)) for digest in guard_hashes if digest],
        )
    for table, clause, params in (
        ("owner_relation_overrides", "left_id=? OR right_id=?", (memory_id, memory_id)),
        ("owner_episode_splits", "memory_id=?", (memory_id,)),
        ("owner_fact_bindings", "memory_id=?", (memory_id,)),
    ):
        if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
            connection.execute(f"DELETE FROM {table} WHERE {clause}", params)
    if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_episodes'").fetchone():
        connection.execute(
            """DELETE FROM owner_episodes
               WHERE NOT EXISTS (
                   SELECT 1 FROM owner_fact_bindings AS b
                   WHERE b.subject=owner_episodes.subject AND b.episode_id=owner_episodes.episode_id
               )"""
        )
    if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_objects'").fetchone():
        connection.execute(
            """DELETE FROM owner_objects
               WHERE NOT EXISTS (
                   SELECT 1 FROM owner_episodes AS e
                   WHERE e.subject=owner_objects.subject AND e.object_id=owner_objects.object_id
               )"""
        )


def has_forget_guard(connection, guard_hash):
    if not guard_hash or not connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_forget_guards'"
    ).fetchone():
        return False
    return connection.execute(
        "SELECT 1 FROM owner_forget_guards WHERE guard_hash=? LIMIT 1", (str(guard_hash),)
    ).fetchone() is not None


def is_owner_forgotten_binding(connection, binding, bot_id=""):
    if not connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_forget_guards'"
    ).fetchone():
        return False
    pred_guard = predicate_forget_guard("project", "saya-owner-shared", "user", binding.predicate)
    if has_forget_guard(connection, pred_guard):
        return True
    pairs = []
    for span in binding.spans:
        instant = datetime.fromisoformat(span.observed_at)
        if instant.tzinfo is None:
            return False
        pairs.append((int(instant.timestamp()), sha256(span.clip().encode("utf-8")).hexdigest()))
    if not pairs:
        return False
    for candidate_bot in (str(bot_id or ""), ""):
        if has_forget_guard(
            connection,
            continuity_spans_forget_guard(binding.subject, binding.scene, binding.property, candidate_bot, pairs),
        ):
            return True
    return False
