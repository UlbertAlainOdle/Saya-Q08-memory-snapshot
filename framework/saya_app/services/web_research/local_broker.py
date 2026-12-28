"""Loopback client and URL provenance guard for the Spark Local Web Search & Reader Broker."""

from __future__ import annotations

import os
from pathlib import Path
import re
import stat
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

from .models import PageDocument, SearchResult

DEFAULT_BROKER_URL = "http://127.0.0.1:18890"
_URL_SCAN_RE = re.compile(r"https?://[^\s<>\"'「」“”‘’（）()\[\]，。！？；、]+", re.I)
_BARE_DOI_RE = re.compile(r"(?:(?<=^)|(?<=[\s:：(\[「“]))(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)")
_BARE_ARXIV_RE = re.compile(r"\barxiv\s*[:：]\s*(\d{4}\.\d{4,5}(?:v\d+)?)\b", re.I)
_BARE_PMID_RE = re.compile(r"\bpmid\s*[:：]?\s*(\d{6,10})\b", re.I)
_BARE_BVID_RE = re.compile(r"\b(BV[A-Za-z0-9]{10})\b")
_NO_WEB_RE = re.compile(
    r"(?:别|不要|不用|无需|先不|禁止).{0,4}(?:联网|搜索|上网|查网|打开链接|访问链接|读取网页|点开)",
    re.I,
)
_TRACKING_PARAMS = frozenset({
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "spm", "vd_source", "from_spmid", "share_source", "share_medium",
    "fbclid", "gclid", "msclkid", "ref_src", "ref_url",
})


def blocks_web_access(text: str) -> bool:
    return bool(_NO_WEB_RE.search(text or ""))


_WEB_CAPABILITY = re.compile(
    r'^(?:请问[，, ]*)?(?:[你妳]|Saya)?(?:现在|目前|这边|这里|本地|到底|还|真的|自己|在QQ上|在网页上|[，, ])*'
    r'(?:能不能|能否|能|可以|会不会|会|有没有|有|是否(?:能|可以|支持)|支持|接了|用的是|接入了)'
    r'(?:自己|自主|自动|直接|帮我|独立|真正|额外|本地|部署的|的|浏览器|网页|网络|在线|实时|主动|上网)*'
    r'(?:联网|上网|查网|查资料|检索|搜索|搜网页|读网页|打开网页|打开链接)'
    r'(?:查资料|查东西|查信息|找资料|搜索|搜东西|查网页|网页|工具|功能|能力|权限|服务|入口)*'
    r'(?:了吗|了没|吗|么|呢|呀|啊|没|不)?[。！？!? ]*$',re.I)
_WEB_CAPABILITY_DETAILS = re.compile(
    r'^(?:你|Saya)?(?:现在|这边|目前)?(?:的)?(?:联网|网页搜索|网络搜索|本地搜索)'
    r'(?:工具|功能|能力|服务)?(?:[，, ]*)(?:是怎么(?:用|工作)的|怎么(?:用|工作)|用的是什么|靠什么|有哪些)[。！？!? ]*$',re.I)


def web_capability_question(text: str) -> bool:
    text = text.strip()
    return bool(_WEB_CAPABILITY.fullmatch(text) or _WEB_CAPABILITY_DETAILS.fullmatch(text))


def local_web_capability_reply(enabled: bool, *, configured: bool) -> str:
    if configured and enabled:
        return ('可以。我在这里接了本地运行的网页检索服务，能搜索公开网页，也能打开公开链接读正文。'
                '需要核实时我可以自己查，查到后再说明来源。')
    if configured:
        return '这里接了本地网页检索服务，当前搜索是关闭的。'
    return '我在当前会话里没有可用的本地网页检索入口。'


def extract_public_urls(text: str) -> list[str]:
    if not isinstance(text, str) or not text.strip():
        return []
    found: list[str] = []

    def _add(u: str) -> None:
        if u and u not in found:
            found.append(u)

    if "http" in text.lower():
        for match in _URL_SCAN_RE.finditer(text):
            cleaned = match.group(0).rstrip(".,!?;:)]}>。，！？；：）】》")
            _add(cleaned)

    # Allow bare academic / Bilibili identifiers typed directly by the user to map ONLY to fixed canonical hosts.
    text_without_urls = _URL_SCAN_RE.sub(" ", text)
    for m in _BARE_DOI_RE.finditer(text_without_urls):
        doi = m.group(1).rstrip(".,!?;:)]}>。，！？；：）】》")
        _add(f"https://doi.org/{doi}")
    for m in _BARE_ARXIV_RE.finditer(text_without_urls):
        aid = m.group(1)
        _add(f"https://arxiv.org/abs/{aid}")
        _add(f"https://arxiv.org/pdf/{aid}")
        _add(f"https://arxiv.org/html/{aid}")
    for m in _BARE_PMID_RE.finditer(text_without_urls):
        pmid = m.group(1)
        _add(f"https://pubmed.ncbi.nlm.nih.gov/{pmid}")
    for m in _BARE_BVID_RE.finditer(text_without_urls):
        bvid = m.group(1)
        _add(f"https://www.bilibili.com/video/{bvid}")
    return found


def provenance_key(url: str) -> str | None:
    """Return a strict host+path+query key for provenance matching, or None if malformed."""
    if not isinstance(url, str):
        return None
    raw = url.strip()
    if not raw or len(raw) > 2048:
        return None
    try:
        parts = urlsplit(raw)
        port = parts.port
    except ValueError:
        return None
    scheme = (parts.scheme or "").lower()
    host = (parts.hostname or "").lower().rstrip(".")
    if scheme not in {"http", "https"} or not host or "@" in (parts.netloc or "") or port not in {None, 80, 443}:
        return None
    path = (parts.path or "/").rstrip("/") or "/"
    kept_q = sorted(
        (k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() not in _TRACKING_PARAMS
    )
    # Normalize http/https on same host+path+query so upgrading scheme doesn't falsely reject,
    # while ANY altered path or extra query parameter (?leak=...) fails provenance immediately.
    return urlunsplit(("https", host, path, urlencode(kept_q, doseq=True), ""))


class TurnUrlProvenance:
    """Allow reading ONLY URLs pasted by the user in-session or returned by search_web this turn."""

    def __init__(self, *, user_text: str = "", quoted_text: str = "", history_lines: list[str] | tuple[str, ...] = ()):
        self._allowed: set[str] = set()
        self.allow_from_text(user_text)
        if quoted_text:
            self.allow_from_text(quoted_text)
        # Include recent authenticated user messages (Doctor: lines ONLY, never assistant/external text)
        user_turns = [
            line.removeprefix("Doctor: ")
            for line in history_lines[-10:]
            if isinstance(line, str) and line.startswith("Doctor: ")
        ]
        for turn_text in user_turns[-3:]:
            self.allow_from_text(turn_text)

    def allow_url(self, url: str) -> None:
        key = provenance_key(url)
        if key:
            self._allowed.add(key)

    def allow_from_text(self, text: str) -> None:
        for url in extract_public_urls(text):
            self.allow_url(url)

    def is_allowed(self, url: str) -> bool:
        key = provenance_key(url)
        return bool(key and key in self._allowed)


def _read_broker_config() -> tuple[str, str] | None:
    token_file = os.getenv("SAYA_LOCAL_WEB_BROKER_TOKEN_FILE", "").strip()
    if not token_file:
        return None
    base_url = os.getenv("SAYA_LOCAL_WEB_BROKER_URL", DEFAULT_BROKER_URL).strip().rstrip("/")
    parsed = urlsplit(base_url)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port or parsed.path:
        return None
    try:
        path = Path(token_file)
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or stat.S_IMODE(st.st_mode) != 0o600 or st.st_uid != os.geteuid():
            return None
        token = path.read_text(encoding="utf-8").strip()
        if len(token) < 32:
            return None
        return base_url, token
    except OSError:
        return None


def local_broker_configured() -> bool:
    return _read_broker_config() is not None


class LocalBrokerClient:
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url
        self.headers = {"Authorization": f"Bearer {token}"}

    @classmethod
    def from_env(cls) -> LocalBrokerClient | None:
        cfg = _read_broker_config()
        return cls(*cfg) if cfg else None

    async def search_async(self, query: str, *, count: int = 8, time_range: str = "", caller: str = "pi") -> dict:
        async with httpx.AsyncClient(base_url=self.base_url, headers=self.headers, timeout=10.0, trust_env=False) as client:
            resp = await client.post(
                "/v1/search",
                json={"query": str(query)[:600], "count": max(1, min(int(count), 15)), "time_range": time_range, "caller": caller},
            )
            resp.raise_for_status()
            return resp.json()

    async def read_async(self, url: str, *, focus_query: str = "", max_chars: int = 4400, caller: str = "pi") -> dict:
        async with httpx.AsyncClient(base_url=self.base_url, headers=self.headers, timeout=16.0, trust_env=False) as client:
            resp = await client.post(
                "/v1/read",
                json={"url": str(url)[:2048], "focus_query": str(focus_query)[:300], "max_chars": max_chars, "caller": caller},
            )
            resp.raise_for_status()
            return resp.json()

    def search_sync(self, query: str, *, count: int = 8, time_range: str = "", caller: str = "modern") -> dict:
        with httpx.Client(base_url=self.base_url, headers=self.headers, timeout=10.0, trust_env=False) as client:
            resp = client.post(
                "/v1/search",
                json={"query": str(query)[:600], "count": max(1, min(int(count), 15)), "time_range": time_range, "caller": caller},
            )
            resp.raise_for_status()
            return resp.json()

    def read_sync(self, url: str, *, focus_query: str = "", max_chars: int = 4600, caller: str = "modern") -> dict:
        with httpx.Client(base_url=self.base_url, headers=self.headers, timeout=16.0, trust_env=False) as client:
            resp = client.post(
                "/v1/read",
                json={"url": str(url)[:2048], "focus_query": str(focus_query)[:300], "max_chars": max_chars, "caller": caller},
            )
            resp.raise_for_status()
            return resp.json()


def make_pi_web_handlers(
    broker: LocalBrokerClient,
    provenance: TurnUrlProvenance,
    *,
    caller: str = "qq-pi",
    default_focus: str = "",
):
    """Build per-turn ``(web_search, web_read)`` async handlers for PiTurn."""
    search_calls = 0
    read_calls = 0

    async def web_search(args: dict | None = None) -> dict:
        nonlocal search_calls
        if search_calls >= 2 or not isinstance(args, dict):
            return {"status": "unavailable", "reason": "search_budget_exhausted"}
        query = str(args.get("query") or "").strip()
        time_range = str(args.get("time_range") or "").strip()
        if not query or time_range not in {"", "day", "week", "month", "year"}:
            return {"status": "unavailable", "reason": "invalid_search_args"}
        search_calls += 1
        try:
            data = await broker.search_async(query, count=8, time_range=time_range, caller=caller)
        except (httpx.HTTPError, OSError, ValueError):
            return {"status": "unavailable", "reason": "broker_unreachable"}
        if not data.get("ok"):
            return {"status": "unavailable", "reason": str(data.get("error") or "search_failed")}
        results = []
        for row in data.get("results") or []:
            url = str(row.get("url") or "").strip()
            if not url:
                continue
            provenance.allow_url(url)
            results.append({
                "title": str(row.get("title") or "")[:240],
                "url": url,
                "snippet": str(row.get("snippet") or "")[:500],
                "published_at": str(row.get("published_at") or "")[:64],
                "source_type": str(row.get("source_type") or "general_web"),
                "authority": str(row.get("authority") or "standard"),
            })
        return {"status": "ready", "query": query, "results": results}

    async def web_read(args: dict | None = None) -> dict:
        nonlocal read_calls
        if read_calls >= 3 or not isinstance(args, dict):
            return {"status": "unavailable", "reason": "read_budget_exhausted"}
        url = str(args.get("url") or "").strip()
        focus = str(args.get("focus") or default_focus or "").strip()[:240]
        if not url:
            return {"status": "unavailable", "reason": "missing_url"}
        if not provenance.is_allowed(url):
            return {"status": "provenance_denied", "reason": "url_not_in_turn_provenance"}
        read_calls += 1
        try:
            data = await broker.read_async(url, focus_query=focus, max_chars=4400, caller=caller)
        except (httpx.HTTPError, OSError, ValueError):
            return {"status": "unavailable", "reason": "broker_unreachable"}
        st = data.get("status")
        if not data.get("ok") or st != "ok":
            if st in {"blocked_by_challenge", "login_required"}:
                return {"status": st, "reason": st, "title": str(data.get("title") or "")[:200]}
            return {"status": "unavailable", "reason": str(data.get("error") or st or "read_failed")}
        return {
            "status": "ready",
            "title": str(data.get("title") or "")[:240],
            "url": str(data.get("final_url") or url),
            "source_type": str(data.get("source_type") or "general_web"),
            "authority": str(data.get("authority") or "standard"),
            "chunked": bool(data.get("chunked")),
            "content": str(data.get("content") or "")[:4000],
        }

    return web_search, web_read


class LocalBrokerSearchService:
    """Drop-in synchronous SearchService adapter for WebResearchOrchestrator & WebToolsV2."""

    supports_pagination = False
    requires_api_key = False
    provider = "local_broker"

    def __init__(self, broker: LocalBrokerClient, provenance: TurnUrlProvenance | None = None):
        self.broker = broker
        self.provenance = provenance

    def search(
        self, query, api_key="", count=None, max_results=None, search_lang="", country="",
        ui_lang="", freshness="", safesearch="moderate", goggles=None, offset=0,
    ):
        q = str(query or "").strip()
        if not q:
            return [], "empty_query"
        tr = {"pd": "day", "pw": "week", "pm": "month", "py": "year", "day": "day", "week": "week", "month": "month", "year": "year"}.get(str(freshness or "").lower(), "")
        cap = max(1, min(int(max_results or count or 8), 15))
        try:
            data = self.broker.search_sync(q, count=cap, time_range=tr, caller="modern")
        except (httpx.HTTPError, OSError, ValueError):
            return [], "network_error"
        if not data.get("ok"):
            return [], str(data.get("error") or "search_failed")
        out = []
        for idx, item in enumerate((data.get("results") or [])[:cap], start=1):
            url = str(item.get("url") or "").strip()
            if not url:
                continue
            if self.provenance is not None:
                self.provenance.allow_url(url)
            out.append(
                SearchResult(
                    title=str(item.get("title") or "")[:500],
                    url=url,
                    snippet=str(item.get("snippet") or "")[:2000],
                    published_at=str(item.get("published_at") or "")[:80],
                    rank=idx,
                )
            )
        return out, ""


class LocalBrokerReader:
    """Drop-in synchronous WebReader adapter for WebResearchOrchestrator & WebToolsV2."""

    delegates_url_validation = True

    def __init__(self, broker: LocalBrokerClient, provenance: TurnUrlProvenance | None = None, focus_query: str = ""):
        self.broker = broker
        self.provenance = provenance
        self.focus_query = focus_query

    def fetch(self, url: str, fallback_title: str = "", check_robots: bool = True) -> PageDocument:
        doc = PageDocument(requested_url=url, final_url=url, title=fallback_title)
        if self.provenance is not None and not self.provenance.is_allowed(url):
            doc.status = "blocked"
            doc.error_code = "url_not_in_turn_provenance"
            return doc
        try:
            data = self.broker.read_sync(url, focus_query=self.focus_query, max_chars=4600, caller="modern")
        except (httpx.HTTPError, OSError, ValueError):
            doc.status = "failed"
            doc.error_code = "network_error"
            return doc
        st = data.get("status")
        if data.get("ok") and st == "ok":
            doc.final_url = str(data.get("final_url") or url)
            doc.title = str(data.get("title") or fallback_title)[:500]
            doc.text = str(data.get("content") or "")
            doc.content_type = str(data.get("content_type") or "text/html")
            doc.status = "ok" if doc.text else "failed"
            doc.error_code = "" if doc.text else "empty_content"
            return doc
        doc.status = "blocked" if st in {"blocked", "blocked_by_challenge"} else "failed"
        doc.error_code = str(data.get("error") or st or "read_failed")
        return doc
