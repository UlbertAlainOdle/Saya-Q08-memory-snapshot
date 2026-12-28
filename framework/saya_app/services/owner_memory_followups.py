"""A durable queue for authorized fragments of the same owner conversation."""

from dataclasses import dataclass
from hashlib import sha256
import re
from uuid import uuid4


FRAGMENT_TTL = 7 * 86400
IDLE_SECONDS = 300
BATCH_SIZE = 20
LEASE_SECONDS = 120
_START = re.compile(r"^我(?:今天|昨天|昨晚|最近|刚刚?|已经)?(?:开始读|在读|第一次读|又开始读|重读|开始看)了?《([^《》]{1,60})》")
_END = re.compile(r"^(?:我(?:今天|刚刚?|终于|已经)?|这本书我?|那本书我?|终于)?(?:读完了|看完了)(?:《([^《》]{1,60})》)?")
_REACTION = re.compile(r"(?:^|[，,。])(?:我)?(?P<text>很喜欢[^。！？!?，,]{2,50}(?:章|段|部分)|"
                       r"(?:结尾|结局)我(?:倒|其实|并)?(?:不(?:太)?|很|挺|也|特别)?喜欢)(?=[。！!，,]|$)")
_TITLES = re.compile(r"《([^《》]{1,60})》")
_CHAPTER = re.compile(r"第[一二三四五六七八九十百0-9]+章|第几章|哪(?:一)?章|那(?:一)?章|章节")
_ENDING = re.compile(r"结尾|结局")
_READING_AUTHOR = re.compile(r"^了?[，,。\s]*(?:作者(?:是|为|[：:])\s*)"
                             r"(?P<name>[\u3400-\u9fffA-Za-z· -]{2,32}?)(?=[，,。！？!?]|$)")
_READING_REFERENCE = re.compile(r"^(?:昨天|前天|上次|刚才|之前)?那本书[，,。]")
_UNSAFE = re.compile(r"假如|如果|可能|下次|假设|假装|模拟|测试|转发|引用|我朋友|我同事|听说|[?？“”]")
_PROJECT_START = re.compile(r"^我(?:刚刚?|今天|最近|目前)?(?:接手了|开始负责|正式负责)"
                            r"(?P<name>[^，。！？!?.：:]{2,36}(?:项目|计划))(?=[。！!]*$)")
_DELIVERABLE = r"初稿|终稿|样稿|第一版|成果报告|复核材料"
_PROJECT_REFERENCE = re.compile(r"^(?:我(?:已经|刚刚?|正式)?把)?我负责的[那这]个(?:项目|计划)")
_PROJECT_SUBMISSION = re.compile(
    rf"^我负责的[那这]个(?:项目|计划)[，,的](?P<part>{_DELIVERABLE})"
    r"(?:已经|刚刚?|正式)?(?:提交了|交上去了)(?=[。！!]*$)"
)
_PROJECT_DELIVERED = re.compile(
    rf"^我(?:已经|刚刚?|正式)?把我负责的[那这]个(?:项目|计划)的(?P<part>{_DELIVERABLE})"
    r"(?:提交了|交上去了)(?=[。！!]*$)"
)
_NAMED_PROJECT_SUBMISSION = re.compile(
    rf"^我负责的(?P<name>[^，。！？!?.：:]{{2,36}}(?:项目|计划))[，,的](?P<part>{_DELIVERABLE})"
    r"(?:已经|刚刚?|正式)?(?:提交了|交上去了)(?=[。！!]*$)"
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS owner_followup_fragments (
    id TEXT PRIMARY KEY,
    subject TEXT NOT NULL,
    channel TEXT NOT NULL,
    session TEXT NOT NULL,
    bot_id TEXT NOT NULL DEFAULT '',
    at REAL NOT NULL,
    excerpt TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'waiting',
    lease TEXT,
    lease_until REAL
);
CREATE INDEX IF NOT EXISTS owner_followup_scope
    ON owner_followup_fragments(state, subject, channel, session, bot_id, at);
CREATE INDEX IF NOT EXISTS owner_followup_expiry ON owner_followup_fragments(at);
"""


@dataclass(frozen=True)
class Fragment:
    id: str
    at: float
    excerpt: str
    channel: str
    session: str
    bot_id: str


@dataclass(frozen=True)
class FragmentBatch:
    lease: str
    subject: str
    channel: str
    session: str
    bot_id: str
    fragments: tuple[Fragment, ...]
    blocked_projects: frozenset[str] = frozenset()
    ambiguous_titles: frozenset[str] = frozenset()


def is_reading_fragment(text):
    return not _UNSAFE.search(text) and bool(_START.match(text) or _END.match(text) or _REACTION.search(text))


def needs_reading_context(text):
    return not _TITLES.search(text) and is_reading_fragment(text)


def is_reading_opening(text):
    return bool(_START.match(text) and not _UNSAFE.search(text))


def reading_author(text):
    report = _START.match(text) or _END.match(text)
    match = _READING_AUTHOR.match(text[report.end():]) if report else None
    return match['name'].strip() if match else None


def requested_readings(items, query):
    titles = set(_TITLES.findall(query))
    requested = {}
    for item in items:
        if item.metadata.get('owner_reading_link_disputed'):
            continue
        title = item.metadata.get('owner_reading_title')
        author = item.metadata.get('owner_reading_author')
        if title in titles and isinstance(author, str) and author and author in query:
            requested.setdefault(title, set()).add(author)
    return requested


def reading_facets(text):
    text = _TITLES.sub('', text)
    return {facet for facet, marker in (('chapter', _CHAPTER), ('ending', _ENDING)) if marker.search(text)}


def mentions_reading_facet(query, fact):
    titles = set(_TITLES.findall(query)) & set(_TITLES.findall(fact))
    return bool(titles and reading_facets(query) & reading_facets(fact))


def disambiguate_readings(items, query):
    requested = requested_readings(items.values(), query)
    titles = set(_TITLES.findall(query))
    facets = reading_facets(query)
    visible = {}
    for identifier, item in items.items():
        if (item.kind == 'event' and facets and titles.intersection(_TITLES.findall(item.canonical_text))
                and not facets & reading_facets(item.canonical_text)):
            continue
        title = item.metadata.get('owner_reading_title')
        authors = requested.get(title)
        if not authors:
            visible[identifier] = item
        elif item.metadata.get('owner_reading_link_disputed'):
            if any(confirms_reading_name(item.canonical_text, title, author) for author in authors):
                visible[identifier] = item
        elif item.metadata.get('owner_reading_author') in authors:
            visible[identifier] = item
    return visible


def confirms_reading_name(text, title, author):
    name = f'《{title}》'
    named = f'{author}写的{name}' in text or (name in text and reading_author(text) == author)
    return bool(named and not re.search(rf'(?:不是|并非|弄错了)\s*{re.escape(author)}', text))


def corrected_reading_identity(previous, text):
    title = previous.get('owner_reading_title')
    author = previous.get('owner_reading_author')
    if not isinstance(title, str) or not title or not isinstance(author, str) or not author:
        return {}
    return {'owner_reading_title': title, 'owner_reading_author': author,
            'owner_reading_link_disputed': not confirms_reading_name(text, title, author)}


def is_project_fragment(text):
    return is_project_opening(text) or bool(project_report(text))


def is_project_opening(text):
    return bool(_PROJECT_START.match(text) and not _UNSAFE.search(text))


def project_report(text):
    if not _UNSAFE.search(text):
        return (_PROJECT_SUBMISSION.match(text) or _PROJECT_DELIVERED.match(text)
                or _NAMED_PROJECT_SUBMISSION.match(text))
    return None


def needs_project_context(text):
    return bool(_PROJECT_REFERENCE.match(text))


def named_project(text):
    report = project_report(text)
    return report.groupdict().get('name') if report else None


def project_openings(db, subject, names, first, last):
    if not names:
        return []
    rows = db.execute(
        """SELECT id, at, excerpt, channel, session, bot_id, state FROM owner_followup_fragments
           WHERE subject=? AND at>? AND at<? AND state IN ('waiting','parked','leased') ORDER BY at,id""",
        (str(subject), first, last),
    )
    return [row for row in rows if is_project_opening(row[2]) and _PROJECT_START.match(row[2])['name'] in names]


def named_reading_report(text):
    """A named completion with a review can provide evidence in one utterance."""
    finish = _END.match(text)
    if not finish or not finish[1] or _UNSAFE.search(text):
        return None
    reactions = list(_REACTION.finditer(text, finish.end()))
    if not reactions:
        return None
    cursor = finish.end()
    for match in reactions:
        if text[cursor:match.start()].strip('，,。！! '):
            return None
        cursor = match.end()
    if text[cursor:].strip('，,。！! '):
        return None
    return finish, reactions


def has_pending_reading_opening(db, subject, text, earliest):
    finish = _END.match(text)
    if not finish or not finish[1] or _UNSAFE.search(text):
        return False
    title = finish[1]
    rows = db.execute('''SELECT excerpt FROM owner_followup_fragments WHERE subject=? AND at>?
        AND state IN ('waiting','parked','leased') AND instr(excerpt,?)>0''', (str(subject), earliest, f'《{title}》'))
    return any((match := _START.match(row[0])) and match[1] == title for row in rows)


def project_submission(batch):
    """Require one earlier project opening and a literal name to cross dialogue boundaries."""
    from .chat_time_context import parse_time
    from .memory_v4.continuity import OwnerFactBinding, SourceSpan

    openings = [(row, match) for row in batch.fragments if (match := _PROJECT_START.match(row.excerpt))]
    lane = (batch.channel, batch.session, batch.bot_id)
    candidates = []
    for row in batch.fragments:
        if (row.channel, row.session, row.bot_id) != lane:
            continue
        submitted = project_report(row.excerpt)
        if not submitted:
            continue
        name = submitted.groupdict().get('name')
        if name in batch.blocked_projects:
            continue
        matches = [(opening, start) for opening, start in openings if opening.at < row.at and
                   (start['name'] == name if name else (opening.channel, opening.session, opening.bot_id) == lane)]
        if len(matches) != 1:
            continue
        (opening, start), = matches
        if not name and parse_time(row.at).date() <= parse_time(opening.at).date():
            continue
        name, part = start['name'], submitted['part']
        key = sha256(opening.id.encode()).hexdigest()[:24]
        spans = tuple(SourceSpan(f'{fragment.channel}:{fragment.id}', batch.subject, fragment.excerpt,
                                 0, end, parse_time(fragment.at).isoformat())
                      for fragment, end in ((opening, start.end()), (row, submitted.end())))
        property_id = 'submitted_' + sha256(part.encode()).hexdigest()[:12]
        binding = OwnerFactBinding(batch.subject, 'project_'+key, name, 'submission_'+key,
                                   property_id, 'project', spans)
        candidates.append((binding, f'我负责的{name}已提交{part}。'))
    return candidates


def named_reading_lane(fragments, ambiguous_titles=()):
    """In mixed dialogue, keep only explicitly linked evidence for one completion."""
    from .chat_time_context import parse_time

    openings = [(index, match[1], reading_author(fragment.excerpt)) for index, fragment in enumerate(fragments)
                if is_reading_fragment(fragment.excerpt) and (match := _START.match(fragment.excerpt))]
    if len(openings) <= 1:
        return fragments
    for index, fragment in enumerate(fragments):
        finish = _END.match(fragment.excerpt)
        if not finish or not finish[1] or not is_reading_fragment(fragment.excerpt):
            continue
        title = finish[1]
        author = reading_author(fragment.excerpt)
        if not author and title in ambiguous_titles:
            continue
        same_title = [(position, creator) for position, name, creator in openings if position < index and name == title]
        starts = [position for position, creator in same_title if not author or creator == author]
        if len(starts) == 1:
            start, = starts
            if parse_time(fragment.at).date() > parse_time(fragments[start].at).date():
                return (fragments[start], *(row for row in fragments[start+1:index]
                                             if set(_TITLES.findall(row.excerpt)) == {title}
                                             and (len(same_title) == 1 or reading_author(row.excerpt) == author)),
                        fragment)
    return ()


def ambiguous_named_completions(fragments, titles):
    return {row.id for row in fragments if (finish := _END.match(row.excerpt))
            and finish[1] in titles and not reading_author(row.excerpt)}


def ambiguous_export_titles(fragments):
    """A transcript holds only a local window, with no persisted lease state."""
    authors = {}
    ambiguous = set()
    for row in fragments:
        if start := _START.match(row.excerpt):
            if author := reading_author(row.excerpt):
                authors.setdefault(start[1], set()).add(author)
        elif (finish := _END.match(row.excerpt)) and not reading_author(row.excerpt):
            if len(authors.get(finish[1], ())) > 1:
                ambiguous.add(finish[1])
    return frozenset(ambiguous)


def ambiguous_reading_ids(fragments):
    if sum(bool(_START.match(row.excerpt)) for row in fragments) < 2:
        return set()
    return {row.id for row in fragments if not _TITLES.search(row.excerpt) and
            (_END.match(row.excerpt) or _REACTION.search(row.excerpt))}


def bind_reading_facts(batch, title, opening, finished, end, reactions):
    from .chat_time_context import parse_time
    from .memory_v4.continuity import OwnerFactBinding, SourceSpan

    key = sha256(opening.id.encode()).hexdigest()[:24]
    object_id, episode = 'book_'+key, 'read_'+key
    author = reading_author(opening.excerpt) or reading_author(finished.excerpt)
    title_with_author = f'{author}写的《{title}》' if author else f'《{title}》'
    if creator_span := _READING_AUTHOR.match(finished.excerpt[end:]):
        end += creator_span.end()

    def span(row, start=0, end=None):
        return SourceSpan(f'{row.channel}:{row.id}',batch.subject,row.excerpt,start,
                          len(row.excerpt) if end is None else end,parse_time(row.at).isoformat())

    def binding(property_name, row, left, right):
        spans = (span(opening,0,right),) if opening.id == row.id else (span(opening),span(row,left,right))
        return OwnerFactBinding(batch.subject,object_id,title,episode,property_name,'reading',spans)

    results = [(binding('completed',finished,0,end),f'我读完了{title_with_author}。')]
    for property_name,(row,left,right) in reactions.items():
        part = row.excerpt[left:right]
        value = (f'我很喜欢{title_with_author}中{part[3:]}。' if property_name == 'liked_part'
                 else f'{title_with_author}的{part}。')
        results.append((binding(property_name,row,left,right),value))
    return results


def reading_reaction(row, match):
    name = 'ending' if match['text'].startswith(('结尾','结局')) else 'liked_part'
    return name,(row,*match.span('text'))


def reading_completion(batch):
    """Prefer a verified multi-turn reading; otherwise use a complete named report."""
    from .chat_time_context import parse_time

    opening, title = None, None
    reactions = {}
    for fragment in named_reading_lane(batch.fragments, batch.ambiguous_titles):
        if not is_reading_fragment(fragment.excerpt):
            continue
        if start := _START.match(fragment.excerpt):
            title, opening = start[1], fragment
            continue
        finish = _END.match(fragment.excerpt)
        if not title or any(name != title for name in _TITLES.findall(fragment.excerpt)):
            continue
        author = reading_author(fragment.excerpt) if finish else None
        if finish and not author and title in batch.ambiguous_titles:
            continue
        if author and author != reading_author(opening.excerpt):
            continue
        reactions.update(reading_reaction(fragment,match) for match in _REACTION.finditer(fragment.excerpt))
        if not finish or (parse_time(fragment.at).date() <= parse_time(opening.at).date() and not reactions):
            continue
        # The same title in two independent encounters is insufficient evidence
        # that the owner meant the same book.
        return bind_reading_facts(batch,title,opening,fragment,finish.end(),reactions)
    for fragment in batch.fragments:
        report = named_reading_report(fragment.excerpt)
        if report:
            finish, matches = report
            if finish[1] in batch.ambiguous_titles and not reading_author(fragment.excerpt):
                continue
            earlier_openings = [row for row in batch.fragments if row.at < fragment.at and
                                (start := _START.match(row.excerpt)) and start[1] == finish[1]]
            if earlier_openings:
                continue
            reactions = dict(reading_reaction(fragment,match) for match in matches)
            return bind_reading_facts(batch,finish[1],fragment,fragment,finish.end(),reactions)
    return []


def enqueue(db, source, subject, channel, session, at, excerpt, *, bot_id=None):
    if channel not in {"web", "qq"} or not source or not subject or not session or not 3 <= len(excerpt) <= 320:
        return False
    changed = db.execute(
        """INSERT OR IGNORE INTO owner_followup_fragments(id, subject, channel, session, bot_id, at, excerpt)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (source, str(subject), channel, session, str(bot_id or ''), at, excerpt),
    )
    if changed.rowcount:
        db.execute(
            """UPDATE owner_followup_fragments SET state='waiting'
               WHERE subject=? AND channel=? AND session=? AND bot_id=? AND state='parked'""",
            (str(subject), channel, session, str(bot_id or '')),
        )
    return changed.rowcount == 1


def prune(db, now, cutoff=0):
    db.execute("DELETE FROM owner_followup_fragments WHERE at<=?", (max(now-FRAGMENT_TTL, cutoff),))


def claim(db, now, cutoff=0):
    db.execute("BEGIN IMMEDIATE")
    prune(db, now, cutoff)
    db.execute(
        """UPDATE owner_followup_fragments SET state='waiting', lease=NULL, lease_until=NULL
           WHERE state='leased' AND lease_until<=?""", (now,),
    )
    lane = db.execute(
        """SELECT subject, channel, session, bot_id FROM owner_followup_fragments
           GROUP BY subject, channel, session, bot_id
           HAVING sum(state='leased')=0 AND sum(state='waiting')>0
             AND (sum(state='waiting')>=? OR max(at)<=?)
           ORDER BY min(at), subject, channel, session, bot_id LIMIT 1""",
        (BATCH_SIZE, now-IDLE_SECONDS),
    ).fetchone()
    if not lane:
        return None
    rows = db.execute(
        """SELECT id, at, excerpt, channel, session, bot_id FROM owner_followup_fragments
           WHERE state='waiting' AND subject=? AND channel=? AND session=? AND bot_id=?
           ORDER BY at,id LIMIT ?""", (*lane, BATCH_SIZE),
    ).fetchall()
    names = set()
    reading_slot = int(any(is_reading_fragment(row[2]) for row in rows))
    for index, row in enumerate(rows):
        if name := named_project(row[2]):
            names.add(name)
        # Leave room for earlier messages from other dialogues while keeping
        # the same cap on the total number of fragments handed to a worker.
        if names and index + 1 + len(names) + reading_slot > BATCH_SIZE:
            rows = rows[:index]
            break
    token = uuid4().hex
    db.executemany(
        """UPDATE owner_followup_fragments SET state='leased', lease=?, lease_until=?
           WHERE id=? AND state='waiting'""", [(token, now+LEASE_SECONDS, row[0]) for row in rows],
    )
    reading_rows = [row for row in rows if is_reading_fragment(row[2])]
    finishing = [(row, match) for row in reading_rows if (match := _END.match(row[2]))]
    named = {match[1] for _, match in finishing if match[1]}
    named_authors = {author for row, _ in finishing if (author := reading_author(row[2]))}
    ambiguous_titles = set()
    for title in {match[1] for row, match in finishing if match[1] and not reading_author(row[2])}:
        previous = db.execute(
            """SELECT excerpt FROM owner_followup_fragments
               WHERE subject=? AND state IN ('waiting','parked','leased') AND instr(excerpt,?)>0""",
            (lane[0], f'《{title}》'),
        )
        authors = {name for (excerpt,) in previous
                   if (opening := _START.match(excerpt)) and opening[1] == title
                   and (name := reading_author(excerpt))}
        if len(authors) > 1:
            ambiguous_titles.add(title)
    selected_starts = [row for row in reading_rows if (start := _START.match(row[2]))
                       and (not named or named == {start[1]})
                       and (not named_authors or named_authors == {reading_author(row[2])})]
    anchor = selected_starts[0] if len(selected_starts) == 1 else None
    extra = []
    if reading_rows and not selected_starts:
        # A prior opening from another conversation is eligible only when its
        # identity and the owner's reference are both unambiguous.
        named = named or {title for row in reading_rows for title in _TITLES.findall(row[2])}
        anchor_before = min((row[1] for row, _ in finishing), default=rows[0][1])
        anchors = []
        for previous in db.execute(
            """SELECT id, at, excerpt, channel, session, bot_id, state FROM owner_followup_fragments
               WHERE subject=? AND state IN ('parked', 'waiting', 'leased') AND at<? ORDER BY at,id""",
            (lane[0], anchor_before),
        ):
            opening = _START.match(previous[2])
            if (opening and (not named or named == {opening[1]})
                    and (not named_authors or named_authors == {reading_author(previous[2])})):
                anchors.append(previous)
                if len(anchors) > 1:
                    break
        if len(anchors) == 1 and anchors[0][6] != 'leased':
            anchor = anchors[0][:6]
            extra.append(anchor)
    projects = {}
    for row in rows:
        if name := named_project(row[2]):
            projects[name] = max(projects.get(name, row[1]), row[1])
    matches = project_openings(db, lane[0], projects, max(cutoff, now-FRAGMENT_TTL),
                               max(projects.values()) if projects else now)
    anchors = {}
    for opening in matches:
        name = _PROJECT_START.match(opening[2])['name']
        if opening[1] < projects[name]:
            anchors.setdefault(name, []).append(opening)
    blocked_projects = set()
    for name, openings in anchors.items():
        if len(openings) != 1:
            blocked_projects.add(name)
            continue
        opening, = openings
        if opening[:6] in rows or opening[:6] in extra:
            continue
        if opening[6] == 'leased' or len(rows) + len(extra) >= BATCH_SIZE:
            blocked_projects.add(name)
        else:
            extra.append(opening[:6])
    if anchor and any(_END.match(row[2]) for row in rows) and len(rows) + len(extra) < BATCH_SIZE:
        title = _START.match(anchor[2])[1]
        parked = list(db.execute(
            """SELECT id, at, excerpt, channel, session, bot_id FROM owner_followup_fragments
               WHERE subject=? AND state='parked' AND at>? AND at<? ORDER BY at,id""",
            (lane[0], anchor[1], rows[-1][1]),
        ))
        has_interleaved_opening = any(_START.match(note[2]) for note in parked)
        for note in parked:
            note_titles = set(_TITLES.findall(note[2]))
            if (_REACTION.search(note[2]) and
                    (note_titles == {title} or (not has_interleaved_opening and not note_titles
                                               and _READING_REFERENCE.match(note[2])))):
                extra.append(note)
                if len(extra) + len(rows) >= BATCH_SIZE:
                    break
    if extra:
        db.executemany("""UPDATE owner_followup_fragments SET state='leased', lease=?, lease_until=?
                          WHERE id=? AND state IN ('waiting','parked')""",
                       [(token, now+LEASE_SECONDS, row[0]) for row in extra])
        rows = sorted([*extra, *rows], key=lambda row: (row[1], row[0]))
    return FragmentBatch(token, *lane, tuple(Fragment(*row) for row in rows),
                         frozenset(blocked_projects), frozenset(ambiguous_titles))


def settle(db, batch, now, *, outcome="complete"):
    """Settle only the active lease. A stale worker cannot release a newer one."""
    if outcome not in {"complete", "waiting", "parked", "ambiguous"}:
        raise ValueError("invalid follow-up batch outcome")
    if not batch.fragments:
        return 0
    identifiers = tuple(row.id for row in batch.fragments)
    marks = ",".join("?" for _ in identifiers)
    return db.execute(
        f"""UPDATE owner_followup_fragments SET state=?, lease=NULL, lease_until=NULL,
                  excerpt=CASE WHEN ? THEN excerpt ELSE '' END
           WHERE lease=? AND state='leased' AND lease_until>? AND id IN ({marks})""",
        (outcome, int(outcome != "complete"), batch.lease, now, *identifiers),
    ).rowcount


def owns_batch(db, batch, now, cutoff):
    """Require every source to remain within the current lease and retention window."""
    count, = db.execute(
        """SELECT COUNT(*) FROM owner_followup_fragments
           WHERE lease=? AND state='leased' AND lease_until>? AND at>?""",
        (batch.lease, now, max(now-FRAGMENT_TTL, cutoff)),
    ).fetchone()
    return count == len(batch.fragments)
