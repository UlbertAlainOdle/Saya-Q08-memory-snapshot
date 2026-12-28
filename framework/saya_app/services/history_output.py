"""Hide prompt-only history labels; preserve literal examples and timestamps."""
import json
import re

_MARKER = '[History sent_at='
_LABEL = re.compile(
    r'\[History sent_at=(?:unknown|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}'
    r'(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})); timezone=Asia/Shanghai\]'
)
_TAILS = ['unknown; timezone=Asia/Shanghai]'] + [
    '####-##-##T##:##:##' + fraction + offset + '; timezone=Asia/Shanghai]'
    for fraction in [''] + ['.' + '#' * n for n in range(1, 7)]
    for offset in ['Z', '+##:##', '-##:##']
]


def _possible_owned_label(value):
    if not value.startswith(_MARKER):
        return False
    tail = value[len(_MARKER):]
    return any(len(tail) <= len(pattern) and all(
        char in '0123456789' if expected == '#' else char == expected
        for char, expected in zip(tail, pattern)) for pattern in _TAILS)


class HistoryLabelStream:
    """Bounded prefix buffer; ordinary prose does not wait for a whole line."""
    def __init__(self):
        self.pending = ''
        self.probe = ''
        self.candidate = True
        self.fence = None
        self.math = False

    def _newline(self):
        value = self.probe.rstrip('\r\n')
        opening = re.match(r'^ {0,3}(`{3,}|~{3,})', value)
        if self.fence:
            marker, width = self.fence
            if re.fullmatch(r' {0,3}' + re.escape(marker) + '{' + str(width) + r',}[ \t]*', value):
                self.fence = None
        elif not self.math and opening:
            run = opening.group(1)
            self.fence = (run[0], len(run))
        elif value.strip() == '$$':
            self.math = not self.math
        self.probe = ''
        self.candidate = self.fence is None and not self.math

    def feed(self, text):
        output = []
        for char in str(text or ''):
            if len(self.probe) < 256:
                self.probe += char
            if self.candidate:
                self.pending += char
                value = self.pending.lstrip(' \t\r')
                if self.pending.startswith(('    ', '\t')):
                    output.append(self.pending)
                    self.pending = ''
                    self.candidate = False
                elif char == '\n':
                    output.append('\n' if _possible_owned_label(value.rstrip('\r\n')) else self.pending)
                    self.pending = ''
                elif value.endswith(']') and _LABEL.fullmatch(value):
                    self.pending = ''
                    self.probe = ''
                elif len(self.pending) <= 256 and (_MARKER.startswith(value) or _possible_owned_label(value)):
                    continue
                else:
                    output.append(self.pending)
                    self.pending = ''
                    self.candidate = False
            else:
                output.append(char)
            if char == '\n':
                self._newline()
        return ''.join(output)

    def finish(self):
        pending, self.pending = self.pending, ''
        return '' if _possible_owned_label(pending.lstrip(' \t\r')) else pending


def strip_history_labels(text):
    stream = HistoryLabelStream()
    return stream.feed(text) + stream.finish()


class PublicWorkTrace:
    """Keep display positions and public step codes without storing event payloads."""

    _PHASES = ('searching', 'reading', 'agent_failed', 'agent_unavailable')
    _TOOL_STATES = {'tool.call.started': 'started', 'tool.call.completed': 'completed', 'tool.call.failed': 'failed'}

    @staticmethod
    def web_step(payload):
        phase, count = payload.get('phase'), payload.get('count')
        if phase not in ('discovery','source_read','read_limited') or type(count) is not int or not 0 <= count <= 40:
            return None
        step = {'phase':phase,'count':count}
        if phase == 'source_read' and count:
            from .memory_v4.models import _contains_secret
            for key, limit in (('title',100),('domain',96),('excerpt',96)):
                value = payload.get(key)
                if isinstance(value,str) and not _contains_secret(value):
                    value = ' '.join(re.sub(r'[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]', ' ', value).split())
                    if value:
                        step[key] = value[:limit]
        return step

    def __init__(self):
        self.text = ''
        self.preview = ''
        self.steps = []
        self.tool_keys = {}

    def observe(self, event):
        name, _, data = event.partition('\n')
        if not data.startswith('data: ') or name not in {
                'event: text', 'event: answer_preview', 'event: assistant_status',
                'event: web_status', 'event: agent_event', 'event: memory_usage', 'event: work_update'}:
            return
        try:
            payload = json.loads(data[6:])
        except (ValueError, TypeError):
            return
        if not isinstance(payload, dict):
            return
        if name == 'event: text':
            self.text = (self.text + str(payload.get('text') or ''))[:48000]
            if not self.preview.startswith(self.text):
                self.preview = ''
            return
        if name == 'event: answer_preview':
            self.preview = str(payload.get('text') or '')[:48000]
            return
        phase = payload.get('phase')
        step = None
        if name == 'event: work_update':
            step = self.web_step(payload)
        elif name in {'event: assistant_status', 'event: web_status'} and phase in self._PHASES:
            step = {'phase': phase}
        elif name == 'event: memory_usage':
            step = {'phase': 'memory_used'}
        elif name == 'event: agent_event':
            kind = str(payload.get('type') or '')
            if kind == 'approval.required':
                step = {'phase': 'approval'}
            elif kind in self._TOOL_STATES:
                info = payload.get('public_payload')
                info = info if isinstance(info, dict) else {}
                tool = str(info.get('name') or '')
                category = next((code for code, pattern in (
                    ('search', r'search'), ('read', r'read|fetch|browse'),
                    ('memory', r'memory|recall'), ('weather', r'weather')
                ) if re.search(pattern, tool, re.I)), 'other')
                state = self._TOOL_STATES[kind]
                if info.get('status') in ('failed', 'unconfigured', 'blocked', 'denied', 'approval_required'):
                    state = 'failed'
                step = {'phase': 'tool', 'category': category, 'state': state}
                key = info.get('step_id')
                if isinstance(key,str) and len(key) <= 120 and len(self.tool_keys) < 96:
                    step['key'] = self.tool_keys.setdefault(key, f'tool:{len(self.tool_keys)}')
        if step and len(self.steps) < 96:
            step['at'] = len(self.preview or self.text)
            if not self.steps or self.steps[-1] != step:
                self.steps.append(step)


async def history_safe_events(original):
    """Project application SSE text frames and always close the source.

    Other events remain unchanged. Cancellation/failure never flushes held text.
    """
    stream = HistoryLabelStream()
    failed = False
    try:
        async for chunk in original:
            if not isinstance(chunk, str):
                yield chunk
                continue
            event, _, rest = chunk.partition('\n')
            if event not in {'event: text', 'event: assistant_status'} or not rest.startswith('data: '):
                yield chunk
                continue
            try:
                data = json.loads(rest[6:].strip())
            except (ValueError, TypeError):
                yield chunk
                continue
            if not isinstance(data, dict):
                yield chunk
                continue
            if event == 'event: assistant_status':
                failed = failed or data.get('phase') == 'failed'
                if failed:
                    stream.finish()
                elif data.get('phase') == 'completed':
                    tail = stream.finish()
                    if tail:
                        yield 'event: text\ndata: ' + json.dumps({'text': tail}, ensure_ascii=False) + '\n\n'
                yield chunk
            elif isinstance(data.get('text'), str):
                visible = stream.feed(data['text'])
                if visible:
                    yield 'event: text\ndata: ' + json.dumps(data | {'text': visible}, ensure_ascii=False) + '\n\n'
            else:
                yield chunk
        tail = stream.finish()
        if tail and not failed:
            yield 'event: text\ndata: ' + json.dumps({'text': tail}, ensure_ascii=False) + '\n\n'
    finally:
        await original.aclose()
