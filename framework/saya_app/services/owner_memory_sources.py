"""Short-lived references from owner chat sources to exact V4 revisions."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS owner_source_refs (
    subject TEXT NOT NULL,
    source_id TEXT NOT NULL,
    purpose TEXT NOT NULL CHECK (purpose IN ('evidence', 'answer_context')),
    memory_id TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision > 0),
    span_start INTEGER NOT NULL,
    span_end INTEGER NOT NULL,
    expires_at REAL NOT NULL,
    PRIMARY KEY (subject, source_id, purpose, memory_id, revision, span_start, span_end)
);
CREATE INDEX IF NOT EXISTS owner_source_refs_memory
    ON owner_source_refs(subject, memory_id, revision);
CREATE INDEX IF NOT EXISTS owner_source_refs_expiry ON owner_source_refs(expires_at);
CREATE INDEX IF NOT EXISTS owner_source_refs_source ON owner_source_refs(source_id, purpose);
CREATE TABLE IF NOT EXISTS owner_reply_attestations (
    source_id TEXT NOT NULL,
    memory_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    span_start INTEGER NOT NULL,
    span_end INTEGER NOT NULL,
    expires_at REAL NOT NULL,
    PRIMARY KEY(source_id, memory_id, revision)
);
"""


def remember_source(db, *, subject, source_id, purpose, memory_id, revision, expiry, span=None):
    start, end = span if span is not None else (-1, -1)
    db.execute(
        """INSERT OR IGNORE INTO owner_source_refs
           (subject, source_id, purpose, memory_id, revision, span_start, span_end, expires_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (str(subject), source_id, purpose, memory_id, revision, start, end, expiry),
    )


def prune_sources(db, now):
    db.execute("DELETE FROM owner_source_refs WHERE expires_at <= ?", (now,))
    db.execute("DELETE FROM owner_reply_attestations WHERE expires_at <= ?", (now,))


def literal_answer_references(answer, facts):
    """Report literal matches only. Candidate exposure does not prove use."""
    verified = []
    for fact in facts:
        evidence = fact["text"].rstrip("。！？.!? ")
        if len(evidence) < 6:
            continue
        start = answer.find(evidence)
        if start >= 0 and answer.find(evidence, start+len(evidence)) >= 0:
            # An answer may first state a fact casually and then quote the same
            # words. For repeated text, attest only a unique explicit quote.
            positions = []
            while start >= 0:
                end = start + len(evidence)
                prefix = answer[start-1:start]
                suffix = answer[end:].lstrip('。！？.!? ')[:1]
                if (prefix, suffix) in {('“', '”'), ('「', '」'), ('『', '』'), ('"', '"')}:
                    positions.append(start)
                start = answer.find(evidence, end)
            start = positions[0] if len(positions) == 1 else -1
        if start >= 0:
            verified.append({"id": fact["id"], "revision": fact["revision"],
                             "start": start, "end": start+len(evidence)})
    return verified


def source_dependencies(db, source_ids, now, *, purpose):
    """Read exact dependencies without opening another store under this transaction."""
    identifiers = list(dict.fromkeys(source_ids))
    dependencies = []
    for start in range(0, len(identifiers), 400):
        batch = identifiers[start:start+400]
        variables = ",".join("?" for _ in batch)
        dependencies.extend(db.execute(
            f"""SELECT source_id, memory_id, revision, span_start, span_end FROM owner_source_refs
                WHERE source_id IN ({variables}) AND purpose=? AND expires_at>?""",
            (*batch, purpose, now),
        ))
    return dependencies
