"""The page of one evaluation's result, of a benchmark being written here or of the skills on this computer, served here
for the side panel of the agent that ran `se` (Codex, Claude Code, Antigravity, WorkBuddy), so that
nobody has to sign in there.

The page is the console's own (`/console/panel.html`, the component its conversations show), passed on
from the site; what it reads is asked of the eval service with the key `se login` saved. The process
listens on 127.0.0.1 only and passes on nothing but reads of evaluation runs. The key comes on its
standard input and never reaches the page. A page needs the secret of its link, kept as a cookie from
then on, and a request must name this very address, so other sites open in a browser get nothing. A
benchmark's directory and the skills are read here and sent nowhere; a benchmark's link is signed, so a page
reads that one only, and a skill is named by its agent and its name, never by a path.

Local comparisons use the packaged standalone console; a table its member rates there, and no other, is
sent to the member's workspace (comparison_sync.py).
One process serves every run of a key and a site; it leaves after two hours without a request."""

from __future__ import annotations

import asyncio
import contextlib
import getpass
import hashlib
import hmac
import json
import os
import re
import secrets
import stat
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from collections.abc import Mapping
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx

from . import __version__
from .config import Settings
from .draft import read_draft
from .icons import icons_of
from .local_agents import installed, skill_text, skills_of
from .workers import worker_command

BUNDLE = Path(__file__).with_name("panel.zip")
MEDIA = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml",
         ".woff2": "font/woff2", ".png": "image/png"}
COMPARISON = "/api/comparison"
RATINGS = COMPARISON + "/ratings"
SYNC = RATINGS + "/sync"
RUBRICS = COMPARISON + "/rubrics"
SCORES = COMPARISON + "/scores"
ANSWERS = COMPARISON + "/answers"
PAGE = "/console/panel.html"
MARK = 'name="superevolve-panel"'
API = "/api/eval"
DRAFT = "/api/draft"
SKILLS = "/api/skills"
READS = re.compile(r"/v1/eval-runs(?:/[^/?]+(?:/notes|/trials(?:/[^/?]+/artifacts(?:/[^?]+)?)?)?)?")
FILES = re.compile(r"/console/(?:assets/[A-Za-z0-9._-]+|favicon-[0-9]+\.png)")
IDLE_SECONDS = 2 * 60 * 60
KEPT = {"PATH", "HOME", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "SSL_CERT_FILE", "SSL_CERT_DIR", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
        "CODEX_HOME", "DSH_HOME", "DSH_AGENTS_HOME"}


def signed(secret: str, directory: str) -> str:
    return hmac.new(secret.encode(), directory.encode(), hashlib.sha256).hexdigest()


class Panel(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, config: Mapping[str, Any], transport: httpx.BaseTransport | None = None) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.secret: str = config["secret"]
        self.comparison = config.get("comparison")
        self.archive = Path(config["archive"]) if config.get("archive") else None
        self.assets: dict[str, bytes] = {}
        if self.comparison is not None:
            with zipfile.ZipFile(BUNDLE) as archive:
                self.assets = {"/" + name: archive.read(name) for name in archive.namelist()}
        self.site: str = config.get("console", "")
        self.eval: str = config.get("eval", "")
        self.key: str = config.get("key", "")
        self.seen = time.monotonic()
        self.place = {k: config[k] for k in ("eval", "key", "workspace")} if self.comparison is not None and config.get("key") else {}
        self.syncing = threading.Lock()
        self.writing = threading.Lock()
        self.upstream = httpx.Client(timeout=60, transport=transport, trust_env=self.comparison is None or bool(self.place))

    def ready(self) -> bool:
        """Whether the site has this page: an older one answers its address with the console."""
        if self.assets:
            return MARK.encode() in self.assets.get(PAGE, b"")
        with contextlib.suppress(httpx.HTTPError):
            answer = self.upstream.get(self.site + PAGE)
            return answer.status_code == 200 and MARK in answer.text
        return False


class Handler(BaseHTTPRequestHandler):
    server: Panel

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _answer(self, status: int, body: bytes = b"", **headers: str) -> None:
        self.send_response(status)
        for name, value in {"content-length": str(len(body)), "cache-control": "no-store", "x-content-type-options": "nosniff", "referrer-policy": "no-referrer", **{k.replace("_", "-"): v for k, v in headers.items()}}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, value: Any) -> None:
        self._answer(200, json.dumps(value, ensure_ascii=False).encode(), content_type="application/json; charset=utf-8")

    def _known(self, given: str) -> bool:
        return hmac.compare_digest(given.encode(), self.server.secret.encode())

    def _asset(self, path: str, **headers: str) -> None:
        body = self.server.assets.get(path)
        if body is None:
            return self._answer(404)
        if path == PAGE and self.server.comparison is not None:
            headers["content_security_policy"] = (
                "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; "
                "img-src 'self' data:; font-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
            )
        self._answer(200, body, content_type=MEDIA[Path(path).suffix], **headers)

    def do_GET(self) -> None:
        server = self.server
        if self.headers.get("host") != server.host:
            return self._answer(403)
        url = urlsplit(self.path)
        cookie = f"se_panel_{server.server_port}"
        if url.path == PAGE and self._known(parse_qs(url.query).get("key", [""])[0]):
            server.seen = time.monotonic()
            session = f"{cookie}={server.secret}; Path=/; HttpOnly; SameSite=Strict"
            if server.comparison is not None:
                query = parse_qs(url.query)
                params = {"compare": "1", **{name: query[name][0] for name in ("thread", "skills", "skill") if name in query}}
                return self._answer(303, location=f"{PAGE}?{urlencode(params)}", set_cookie=session)
            return self._pass(server.site + PAGE, set_cookie=session)
        jar: SimpleCookie = SimpleCookie()
        with contextlib.suppress(CookieError):
            jar.load(self.headers.get("cookie", ""))
        if cookie not in jar or not self._known(jar[cookie].value):
            return self._answer(403)
        server.seen = time.monotonic()
        if server.assets and (url.path == PAGE or FILES.fullmatch(url.path)):
            return self._asset(url.path)
        if url.path == SKILLS:
            home = Path.home()
            return self._json({"agents": [{"kind": agent.kind, "skills": skills_of(agent, home, None, os.environ)} for agent in installed(home, os.environ)],
                               "icons": icons_of(home, os.environ)})
        if url.path == f"{SKILLS}/text":
            asked = parse_qs(url.query)
            found = skill_text(asked.get("kind", [""])[0], asked.get("name", [""])[0], Path.home(), None, os.environ)
            return self._answer(404) if found is None else self._json({"text": found[0], "truncated": found[1]})
        if server.comparison is not None:
            from .comparison import identity, read, versions, with_artifacts
            if url.path == COMPARISON + "/history" and server.archive:
                from .comparison_workflow import workflow
                views = versions(server.archive)
                for task in {v["task_id"] for v in views if v.get("task_id")}:
                    if plan := workflow(server.archive, task, views):
                        for view in views:
                            if view.get("task_id") == task:
                                view.update(workflow=plan["revision"], home=plan["source"])
                return self._json({"selected": identity(server.comparison), "versions": views})
            if url.path == COMPARISON + "/workflow" and server.archive:
                from .comparison_workflow import workflow
                params = parse_qs(url.query)
                views = versions(server.archive)
                task = params.get("task", [""])[0]
                if not any(v.get("task_id") == task for v in views):
                    return self._answer(404)
                plan = workflow(server.archive, task, views, params.get("revision", [None])[0])
                return self._json(plan) if plan else self._answer(404)
            if url.path == RATINGS and server.archive:
                from .comparison_ratings import ratings
                return self._json(ratings(server.archive, parse_qs(url.query).get("id", [""])[0]))
            if url.path == RUBRICS and server.archive:
                from .comparison_rubrics import rubrics
                task = parse_qs(url.query).get("task", [""])[0]
                try:
                    return self._json(rubrics(server.place, task, server.upstream) if server.place else {})
                except (httpx.HTTPError, ValueError, KeyError, TypeError):
                    return self._answer(502)
            if url.path == SCORES and server.archive:
                from .comparison_scores import answers, history, scores
                task, key, side = (parse_qs(url.query).get(name, [""])[0] for name in ("task", "id", "side"))
                judged = answers(server.archive, task, key, side) if server.place else None
                try:
                    if side == "history":
                        return self._json(history(server.place, task, server.upstream) if server.place else {})
                    return self._json(scores(server.place, task, judged, server.upstream) if judged else {})
                except (httpx.HTTPError, ValueError, KeyError, TypeError):
                    return self._answer(502)
            if url.path == ANSWERS and server.archive:
                from .comparison_answers import Answers, sync
                query = parse_qs(url.query)
                task = query.get("task", [""])[0]
                if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", task):
                    return self._answer(400)
                if query.get("fresh") == ["1"]:  # The page shows what is here first.
                    sync(server.archive, task, server.place, server.upstream)
                return self._json(Answers(server.archive, task).shown())
            if url.path == COMPARISON:
                key = parse_qs(url.query, keep_blank_values=True).get("id")
                page = server.comparison
                if not key and not page:
                    return self._answer(404)
                if key:
                    page = read(server.archive, key[0]) if server.archive else None
                    if page is None:
                        return self._answer(404)
                if server.archive:
                    if parse_qs(url.query).get("identified") == ["1"]:
                        from .review_index import identified
                        page = identified(server.archive, page)
                        if page is None:
                            return self._answer(404)
                    else:
                        page = with_artifacts(server.archive, page)
                return self._answer(200, page.encode(), content_type="application/json; charset=utf-8")
            return self._answer(404)
        if url.path.startswith("/console/evaluations/"):  # The page's link to the full one, on the site.
            return self._answer(302, location=server.site + self.path)
        if FILES.fullmatch(url.path):
            return self._pass(server.site + url.path)
        if url.path == DRAFT:
            asked = parse_qs(url.query)
            directory = asked.get("dir", [""])[0]
            if not hmac.compare_digest(asked.get("sign", [""])[0].encode(), signed(server.secret, directory).encode()):
                return self._answer(403)
            try:
                draft = read_draft(Path(directory))
            except OSError:
                return self._answer(404)
            return self._json(draft)
        path = url.path.removeprefix(API)
        if url.path.startswith(API) and READS.fullmatch(path) and ".." not in path and "%2e" not in path.lower():
            headers = {"authorization": f"Bearer {server.key}"}
            if workspace := self.headers.get("x-workspace-id"):
                headers["x-workspace-id"] = workspace
            return self._pass(server.eval + path + (f"?{url.query}" if url.query else ""), headers)
        self._answer(404)

    def do_POST(self) -> None:
        """What a page may ask for: to keep what the person thinks of a reply, or to have the criteria of a saved table written."""
        server = self.server
        if server.comparison is None:  # Every other page only reads.
            return self._answer(501)
        jar: SimpleCookie = SimpleCookie()
        with contextlib.suppress(CookieError):
            jar.load(self.headers.get("cookie", ""))
        cookie = f"se_panel_{server.server_port}"
        if (self.headers.get("host") != server.host or self.headers.get("origin") != f"http://{server.host}"
                or cookie not in jar or not self._known(jar[cookie].value)):
            return self._answer(403)
        if self.path not in (RATINGS, SYNC, RUBRICS, SCORES, ANSWERS) or server.archive is None:
            return self._answer(404)
        server.seen = time.monotonic()
        try:
            size = int(self.headers.get("content-length", ""))
            if not 0 < size <= 4096:
                return self._answer(400)
            asked = json.loads(self.rfile.read(size))
        except ValueError:
            return self._answer(400)
        if self.path in (RUBRICS, SCORES):
            return self._write(asked if isinstance(asked, dict) else {})
        if self.path == ANSWERS:
            return self._answers(asked if isinstance(asked, dict) else {})
        from .comparison_ratings import rate
        from .comparison_sync import rated_here, send
        if not isinstance(asked, dict) or not isinstance(asked.get("id"), str):
            return self._answer(400)
        if self.path == SYNC:
            with server.syncing:
                return self._json({"synced": send(server.archive, asked["id"], server.place, server.upstream)})
        found = rate(server.archive, asked["id"], asked.get("row"), asked.get("side"), asked.get("value"), asked.get("reason"))
        if found is None:
            return self._answer(400)
        rated_here(server.archive, asked["id"], server.place)
        self._json(found)

    def _answers(self, wanted: dict) -> None:
        """Rate an answer of a question, put one back from its history, or have the bad one that stands replaced."""
        from .comparison_answers import Answers, mark, replace, send_tables, sync
        server, root = self.server, self.server.archive
        task, key, answer, action = (wanted.get(name) for name in ("task", "question", "answer", "action"))
        if (root is None or not isinstance(task, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", task)
                or not isinstance(key, str) or action not in ("rate", "choose", "replace")):
            return self._answer(400)
        if action == "replace":
            if not server.place:
                return self._answer(401)
            done, code = replace(root, task, key, server.place, server.upstream)
            if code == "not_found":
                return self._answer(404)
            return self._json({"done": done, **({"code": code} if code else {})})
        if not mark(root, task, key, answer, server.place, value=wanted.get("value"), reason=wanted.get("reason"), choose=action == "choose"):
            return self._answer(400)
        self._json(Answers(root, task).shown())

        def later() -> None:  # What the workspace does not take now is sent the next time.
            with server.syncing:
                sync(root, task, server.place, server.upstream)
                send_tables(root, task, key, str(answer), server.place, server.upstream)
        if server.place:
            threading.Thread(target=later, daemon=True).start()

    def _write(self, wanted: dict) -> None:
        """Answers when every question has had its turn; the page reads how far it is meanwhile."""
        from .comparison_rubrics import asked, generate
        from .comparison_scores import answers, standing
        server, task = self.server, wanted.get("task")
        questions = None
        if isinstance(task, str):
            questions = asked(server.archive, task) if self.path == RUBRICS else answers(server.archive, task, wanted.get("id"), wanted.get("side"))
        if not questions:
            return self._answer(404)
        if not server.place:
            return self._answer(401)
        if not server.writing.acquire(blocking=False):  # A second click pays for nothing.
            return self._answer(409)
        try:
            count, _reason, code = asyncio.run(generate(server.place, task, questions))
            held = standing(server.archive, task) if self.path == RUBRICS and count["done"] else None
            if held:  # New criteria are held to the standard answer at once.
                asyncio.run(generate(server.place, task, held))
        finally:
            server.writing.release()
        self._json({**count, **({"code": code} if count["stalled"] and code else {})})

    def _pass(self, address: str, headers: Mapping[str, str] | None = None, **more: str) -> None:
        try:
            answer = self.server.upstream.get(address, headers=headers)
        except httpx.HTTPError:
            return self._answer(502)
        self._answer(answer.status_code, answer.content, content_type=answer.headers.get("content-type", "application/octet-stream"), **more)


def worker(config: Mapping[str, Any]) -> int:
    """Serves until nobody has asked for two hours. Says where it listens in a file only its owner reads."""
    state = Path(config["state"])
    with Panel(config) as server:
        if not server.ready():
            return 1
        part = state.with_name(f"{state.name}.{os.getpid()}.tmp")
        with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as file:
            json.dump({"port": server.server_port, "secret": server.secret}, file)
        part.replace(state)

        def leave() -> None:
            while time.monotonic() - server.seen < IDLE_SECONDS:
                time.sleep(30)
            server.shutdown()

        threading.Thread(target=leave, daemon=True).start()
        server.serve_forever()
    return 0


def main() -> int:
    return worker(json.load(sys.stdin))


def _listening(state: Path) -> str | None:
    """The address of the process that wrote the file, with its secret, if it still answers."""
    with contextlib.suppress(OSError, ValueError, KeyError, httpx.HTTPError):
        found = json.loads(state.read_text(encoding="utf-8"))
        address = f"http://127.0.0.1:{found['port']}{PAGE}?{urlencode({'key': found['secret']})}"
        with httpx.Client(trust_env=False, timeout=5) as client:
            reply = client.get(address)
            if reply.status_code == 200 or (reply.status_code == 303 and reply.headers.get("location") == PAGE + "?compare=1"):
                return address
    return None


def _writable(directory: Path) -> bool:
    """Whether the state can be kept there, in a directory that is this person's alone: another one's
    in the shared temporary directory would be told the key's secret."""
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=directory):
            pass
        about = directory.lstat()
    except OSError:
        return False
    return sys.platform == "win32" or (stat.S_ISDIR(about.st_mode) and about.st_uid == os.getuid() and not about.st_mode & 0o077)


def _query(environ: Mapping[str, str], **asked: str) -> str:
    """What the page shows. In Codex it carries the conversation's id, which is what puts a sentence
    or a selected text into that conversation's box."""
    thread = environ.get("CODEX_THREAD_ID")
    return urlencode({**asked, **({"thread": thread} if thread else {})})


def link(settings: Settings, run_id: str, workspace_id: str, environ: Mapping[str, str]) -> str | None:
    """The page of this run on this computer; None when it cannot be had."""
    address = _serve(settings, environ)
    return address and f"{address}&{_query(environ, run=run_id, workspace_id=workspace_id)}"


def draft_link(settings: Settings, directory: Path, environ: Mapping[str, str]) -> str | None:
    """The page of the benchmark being written in this directory; None when it cannot be had."""
    address = _serve(settings, environ)
    if address is None:
        return None
    secret = parse_qs(urlsplit(address).query)["key"][0]
    return f"{address}&{_query(environ, draft=str(directory), sign=signed(secret, str(directory)))}"


def _serve(settings: Settings, environ: Mapping[str, str]) -> str | None:
    """The page's address, starting the process when none runs; None without a console address, with a
    site that has no such page, or in a sandbox that refuses to listen."""
    service = settings.services.get("eval") or settings.api
    if settings.console is None or settings.key is None or service is None:
        return None
    # Another key, site, service or version of se is another process.
    whose = hashlib.sha256(f"{__version__}\n{settings.console}\n{service}\n{settings.key}".encode()).hexdigest()[:16]
    state = settings.path.parent / "panels" / f"{whose}.json"
    return _start(state, {"console": settings.console, "eval": service, "key": settings.key}, environ)


def comparison_link(home: Path, page: str, environ: Mapping[str, str], *, skill: str | None = None, place: Mapping[str, str] | None = None) -> str | None:
    from .comparison import directory
    from .comparison_sync import account
    from .config import CONFIG_FILE
    bundle = hashlib.sha256(BUNDLE.read_bytes()).hexdigest()
    digest = hashlib.sha256(f"{__version__}\n{bundle}\n{account(place) if place else ''}\n{page}".encode()).hexdigest()
    state = (home / CONFIG_FILE).parent / "panels" / f"compare-{digest}.json"
    address, thread = _start(state, {"comparison": page, "archive": str(directory(home)), **(place or {})}, environ), environ.get("CODEX_THREAD_ID")
    if address and skill is not None:
        address += "&" + urlencode({"skills": "1", **({"skill": skill} if skill else {})})
    # In Codex a selected text goes into this conversation's box.
    return f"{address}&{urlencode({'thread': thread})}" if address and thread else address


def _start(state: Path, source: Mapping[str, Any], environ: Mapping[str, str]) -> str | None:
    if not _writable(state.parent):
        # An agent's sandbox may let its commands write in the project and the temporary directory only.
        state = Path(tempfile.gettempdir()) / f"superevolve-panels-{getpass.getuser()}" / state.name
        if not _writable(state.parent):
            return None
    address = _listening(state)
    if address is None:
        try:
            state.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            state.unlink(missing_ok=True)
            config = {"state": str(state), "secret": secrets.token_urlsafe(24), **source}
            process = subprocess.Popen(worker_command("panel"), env={k: v for k, v in environ.items() if k.upper() in KEPT}, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       start_new_session=True, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0, cwd=state.parent.anchor)
            assert process.stdin is not None
            with process.stdin as pipe:
                pipe.write(json.dumps(config).encode())
        except OSError:
            return None
        for _attempt in range(100):
            if state.exists() or process.poll() is not None:
                break
            time.sleep(0.1)
        process.returncode = process.returncode or 0  # left to itself: Python would otherwise warn that it still runs
        address = _listening(state)
    return address


if __name__ == "__main__":
    sys.exit(main())
