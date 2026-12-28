"""Periodic maintenance reports with counts only and no copied conversation text."""

import json


DAY = 86400
WEEK = 7 * DAY
MONTH = 30 * DAY
SCHEDULE = {"daily": DAY, "weekly": WEEK, "monthly": MONTH}
SCHEMA = """
CREATE TABLE IF NOT EXISTS owner_maintenance_runs (
    kind TEXT PRIMARY KEY,
    at REAL NOT NULL,
    counts TEXT NOT NULL
);
"""


def due_reports(db, now):
    latest = dict(db.execute("SELECT kind, at FROM owner_maintenance_runs"))
    return [kind for kind, interval in SCHEDULE.items() if now-latest.get(kind, -interval) >= interval]


def report(db, kind, now, counts):
    db.execute(
        """INSERT INTO owner_maintenance_runs VALUES (?, ?, ?)
           ON CONFLICT(kind) DO UPDATE SET at=excluded.at, counts=excluded.counts""",
        (kind, now, json.dumps(counts, sort_keys=True)),
    )


def read_reports(db):
    return {kind: {'at': at, 'counts': json.loads(counts)}
            for kind, at, counts in db.execute('SELECT kind, at, counts FROM owner_maintenance_runs')}


def summarize_v4(db, scope_id):
    query = """FROM memory_items AS fact WHERE fact.scope_type='project' AND fact.scope_id=? AND fact.subject='user'
               AND fact.lifecycle='active'"""
    active = db.execute("SELECT COUNT(*) "+query, (scope_id,)).fetchone()[0]
    duplicates = db.execute(
        "SELECT COALESCE(SUM(n-1), 0) FROM (SELECT COUNT(*) AS n "+query+
        " GROUP BY fact.predicate HAVING COUNT(*)>1)", (scope_id,),
    ).fetchone()[0]
    missing = db.execute("SELECT COUNT(*) "+query+
                         " AND NOT EXISTS(SELECT 1 FROM memory_evidence WHERE memory_id=fact.id)",
                         (scope_id,)).fetchone()[0]
    return {"active_facts": active, "duplicate_keys": duplicates, "missing_evidence": missing}
