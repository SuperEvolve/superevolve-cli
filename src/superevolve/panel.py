"""The table of a task, served here for the side panel of the agent that ran `se` (Codex, Claude Code, Antigravity,
WorkBuddy), so that nobody has to sign in there.

There is one page for every stage: a benchmark being written here, an evaluation from its first trial to the last, and
saved comparisons; the list of the skills on this computer leads to them. The page is packaged with `se`. The process
listens on 127.0.0.1 only. The key `se login` saved comes on its standard input and never reaches the page. A page needs
the secret of its link, kept as a cookie from then on, and a request must name this very address, so other sites open in
a browser get nothing. A benchmark's directory and the skills are read here and sent nowhere, and a page names neither a
directory nor a path. What the person thinks of a reply is sent to their workspace with the table (comparison_store.py).
The process leaves after two hours without a request. The tables themselves go back to the workspace ten minutes after
the last one, and are read again when the page asks (comparison_work.py)."""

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
from collections.abc import Callable, Mapping, Sequence
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx

from . import __version__
from .i18n import activate, spoken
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
OUTPUTS = COMPARISON + "/files/"
TRANSLATE = COMPARISON + "/translate"
PAGE = "/console/panel.html"
FILL_SECONDS = 10.0  # Between two looks at an evaluation that goes on.
MARK = 'name="superevolve-panel"'
SKILLS = "/api/skills"
FILES = re.compile(r"/console/(?:assets/[A-Za-z0-9._-]+|favicon-[0-9]+\.png)")
IDLE_SECONDS = 2 * 60 * 60
REST_SECONDS = 10 * 60
NAMES_SECONDS = 30.0
KEPT = {"PATH", "HOME", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "SSL_CERT_FILE", "SSL_CERT_DIR", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
        "CODEX_HOME", "DSH_HOME", "DSH_AGENTS_HOME"}


class Panel(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, config: Mapping[str, Any], transport: httpx.BaseTransport | None = None) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.secret: str = config["secret"]
        self.comparison: str = config.get("comparison", "")
        self.archive = Path(config["archive"]) if config.get("archive") else None
        with zipfile.ZipFile(BUNDLE) as archive:
            self.assets = {"/" + name: archive.read(name) for name in archive.namelist()}
        self.eval: str = config.get("eval", "")
        self.key: str = config.get("key", "")
        self.seen = time.monotonic()
        self.place = {k: config[k] for k in ("eval", "key", "workspace", "session") if k in config} if config.get("key") else {}
        self.runs: list[str] = config.get("runs", [])  # Evaluations whose table is filled here, from their first trial to the last.
        self.selected: str | None = None
        self.draft = Path(config["draft"]) if config.get("draft") else None  # A benchmark being written: its table follows the directory.
        self.filling = bool(self.runs)
        self.problem: str | None = None
        self.syncing = threading.Lock()
        self.writing = threading.Lock()
        self.use: Any = None  # The tables are here while this process uses them.
        self.away: list[str] = []  # Those that went back to the workspace meanwhile.
        self.resting = threading.Lock()
        self.named: tuple[float, list[dict[str, str]]] = (0.0, [])
        self.upstream = httpx.Client(timeout=60, transport=transport, trust_env=bool(self.place))

    def rest(self) -> None:
        """Give the tables back while nobody looks. A comparison of no task is nowhere else, so it stays as long as its page."""
        from .comparison import identity, versions
        from .comparison_tasks import task_info
        if not self.use or self.away or self.filling or self.writing.locked() or not self.place or self.archive is None:
            return
        if self.comparison and not task_info(self.archive, identity(self.comparison)):
            return
        with self.resting:
            if time.monotonic() - self.seen < REST_SECONDS:  # Somebody came back.
                return
            tasks = sorted({view["task_id"] for view in versions(self.archive) if view.get("task_id")})
            if not self.use.leave(lambda: self.place, self.upstream):
                self.away = tasks

    def wake(self) -> None:
        """Have the tables here again before the page reads them."""
        from .comparison_store import bring_together
        with self.resting:
            if not self.away or self.archive is None:
                return
            self.use.hold()
            for task in self.away:
                bring_together(self.archive, task, self.place, client=self.upstream)
            self.away = []

    def others(self, here: set[str]) -> list[dict[str, str]]:
        """The tables of the workspace that are not here."""
        from .comparison_files import names
        if self.place and time.monotonic() - self.named[0] > NAMES_SECONDS:
            self.named = (time.monotonic(), names(self.place, self.upstream))
        return [{"task_id": one["task_id"], "title": one["title"]} for one in self.named[1] if one["task_id"] not in here]

    def open(self, wanted: str) -> None:
        """Have one more table here, or every one."""
        from .comparison import versions
        from .comparison_store import bring_together
        from .comparison_tasks import TASK
        if self.archive is None or not self.place:
            return
        here = {view["task_id"] for view in versions(self.archive) if view.get("task_id")}
        for task in [one["task_id"] for one in self.others(here)] if wanted == "all" else [wanted]:
            if TASK.fullmatch(task) and task not in here:
                bring_together(self.archive, task, self.place, client=self.upstream)

    def ready(self) -> bool:
        return MARK.encode() in self.assets.get(PAGE, b"")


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
        if path == PAGE:
            headers["content_security_policy"] = (
                "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; "
                "img-src 'self' data:; media-src 'self'; frame-src 'self'; font-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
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
            query = parse_qs(url.query)
            params = {"compare": "1", **{name: query[name][0] for name in ("thread", "skills", "skill") if name in query}}
            return self._answer(303, location=f"{PAGE}?{urlencode(params)}", set_cookie=session)
        jar: SimpleCookie = SimpleCookie()
        with contextlib.suppress(CookieError):
            jar.load(self.headers.get("cookie", ""))
        if cookie not in jar or not self._known(jar[cookie].value):
            return self._answer(403)
        server.seen = time.monotonic()
        if url.path == PAGE or FILES.fullmatch(url.path):
            return self._asset(url.path)
        if url.path == SKILLS:
            home = Path.home()
            return self._json({"agents": [{"kind": agent.kind, "skills": skills_of(agent, home, None, os.environ)} for agent in installed(home, os.environ)],
                               "icons": icons_of(home, os.environ)})
        if url.path == f"{SKILLS}/text":
            asked = parse_qs(url.query)
            found = skill_text(asked.get("kind", [""])[0], asked.get("name", [""])[0], Path.home(), None, os.environ)
            return self._answer(404) if found is None else self._json({"text": found[0], "truncated": found[1]})
        if url.path == COMPARISON or url.path.startswith(COMPARISON + "/"):
            from .comparison import identity, read, versions, with_artifacts
            from .comparison_expected import with_expected
            server.wake()
            if server.draft and (found := self._drafted(server.draft, url.path, parse_qs(url.query))):
                return found()
            if url.path.startswith(OUTPUTS) and server.archive:
                return self._output(server.archive, url.path.removeprefix(OUTPUTS))
            if url.path == COMPARISON + "/history" and server.archive:
                from .comparison_workflow import workflow
                if wanted := parse_qs(url.query).get("open", [""])[0]:
                    server.open(wanted)
                views = versions(server.archive)
                for task in {v["task_id"] for v in views if v.get("task_id")}:
                    if plan := workflow(server.archive, task, views):
                        for view in views:
                            if view.get("task_id") == task:
                                view.update(workflow=plan["revision"], home=plan["source"])
                return self._json({"selected": server.selected or identity(server.comparison), "versions": views,
                                   **({"tables": others} if (others := server.others({v["task_id"] for v in views if v.get("task_id")})) else {}),
                                   **({"filling": True} if server.filling else {}), **({"problem": server.problem} if server.problem else {})})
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
                from .comparison_store import bring_together
                query = parse_qs(url.query)
                task = query.get("task", [""])[0]
                if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", task):
                    return self._answer(400)
                if query.get("fresh") == ["1"]:  # The page shows what is here first.
                    with server.syncing:
                        bring_together(server.archive, task, server.place, client=server.upstream)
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
                    page = with_artifacts(server.archive, page)
                    if key:
                        page = with_expected(server.archive, key[0], page)
                return self._answer(200, page.encode(), content_type="application/json; charset=utf-8")
            return self._answer(404)
        self._answer(404)

    def _drafted(self, directory: Path, path: str, query: dict[str, list[str]]) -> Callable[[], None] | None:
        """How to answer for the table of a benchmark being written; None for what every table is asked."""
        from .comparison_draft import FILES as DRAFT_FILES
        from .comparison_draft import VIEW, drafted, file_of
        from .comparison_outputs import APART, media_of
        try:
            if path == COMPARISON + "/history":
                view, _page = drafted(directory)
                return lambda: self._json({"selected": VIEW, "versions": [view], "filling": True})
            if path == COMPARISON and query.get("id") == [VIEW]:
                _view, page = drafted(directory)
                return lambda: self._json(page)
            if path.startswith(OUTPUTS + DRAFT_FILES):
                file = file_of(directory, path.removeprefix(OUTPUTS))
                return (lambda: self._answer(200, file[0], content_type=media_of(file[1], file[2]), content_security_policy=APART)) if file else lambda: self._answer(404)
        except OSError:  # The directory is gone.
            return lambda: self._json({"selected": VIEW, "versions": [], "problem": "draft_gone"}) if path.endswith("/history") else self._answer(404)
        return None

    def _output(self, root: Path, path: str) -> None:
        """A file a run left, set apart from the page that shows it."""
        from .comparison_files import fetch_file
        from .comparison_outputs import APART, find, media_of, page_of, part_of, pour
        from .comparison_tasks import task_info
        server, view = self.server, path.partition("/")[0]
        task = task_info(root, view).get("task_id") if re.fullmatch("[a-f0-9]{64}", view) else None
        found = find(root, path, lambda sha: bool(task) and fetch_file(root, sha, str(task), server.place, server.upstream))
        if found is None:
            return self._answer(404)
        place, file, files = found
        apart = {"content_type": media_of(file["name"], file["kind"]), "content_security_policy": APART}
        if file["kind"] == "html":
            return self._answer(200, page_of(root, file, files), **apart)
        size = place.stat().st_size
        part = part_of(self.headers.get("range"), size)
        first, last = part or (0, size - 1)
        self.send_response(206 if part else 200)
        for name, value in {"content-length": str(last - first + 1), "accept-ranges": "bytes", "cache-control": "private, max-age=3600", "x-content-type-options": "nosniff",
                            "referrer-policy": "no-referrer", **({"content-range": f"bytes {first}-{last}/{size}"} if part else {}), **{k.replace("_", "-"): v for k, v in apart.items()}}.items():
            self.send_header(name, value)
        self.end_headers()
        with contextlib.suppress(BrokenPipeError, ConnectionResetError):  # A player leaves when it has enough.
            pour(place, self.wfile, first, last)

    def do_POST(self) -> None:
        """What a page may ask for: to keep what the person thinks of a reply, or to have the criteria of a saved table written."""
        server = self.server
        jar: SimpleCookie = SimpleCookie()
        with contextlib.suppress(CookieError):
            jar.load(self.headers.get("cookie", ""))
        cookie = f"se_panel_{server.server_port}"
        if (self.headers.get("host") != server.host or self.headers.get("origin") != f"http://{server.host}"
                or cookie not in jar or not self._known(jar[cookie].value)):
            return self._answer(403)
        if self.path not in (RATINGS, SYNC, RUBRICS, SCORES, ANSWERS, TRANSLATE) or server.archive is None:
            return self._answer(404)
        server.seen = time.monotonic()
        server.wake()
        try:
            size = int(self.headers.get("content-length", ""))
            if not 0 < size <= (1 << 20 if self.path == TRANSLATE else 4096):
                return self._answer(400)
            asked = json.loads(self.rfile.read(size))
        except ValueError:
            return self._answer(400)
        if self.path == TRANSLATE:
            from .comparison_translate import CHINESE, LANGUAGES, translate
            text, to = (asked.get("text"), asked.get("to", CHINESE)) if isinstance(asked, dict) else (None, None)
            return self._json(translate(server.archive, text, server.place, to)) if isinstance(text, str) and text.strip() and to in LANGUAGES else self._answer(400)
        if self.path in (RUBRICS, SCORES):
            return self._write(asked if isinstance(asked, dict) else {})
        if self.path == ANSWERS:
            return self._answers(asked if isinstance(asked, dict) else {})
        from .comparison_ratings import rate
        from .comparison_store import bring_together, send_opinions
        from .comparison_tasks import task_info
        if not isinstance(asked, dict) or not isinstance(asked.get("id"), str):
            return self._answer(400)
        if self.path == SYNC:
            task = task_info(server.archive, asked["id"]).get("task_id") if re.fullmatch("[a-f0-9]{64}", asked["id"]) else None
            if task and asked.get("all") is True:
                with server.syncing:
                    return self._json({"synced": bool(bring_together(server.archive, task, server.place, client=server.upstream))})
            # A rating does not wait for a table on its way: of two, the later stands.
            return self._json({"synced": bool(task and send_opinions(server.archive, task, server.place, server.upstream))})
        found = rate(server.archive, asked["id"], asked.get("row"), asked.get("side"), asked.get("value"), asked.get("reason"))
        if found is None:
            return self._answer(400)
        self._json(found)

    def _answers(self, wanted: dict) -> None:
        """Rate an answer of a question, put one back from its history, or have the bad one that stands replaced."""
        from .comparison_answers import Answers, mark, replace
        from .comparison_store import send_opinions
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
        if not mark(root, task, key, answer, value=wanted.get("value"), reason=wanted.get("reason"), choose=action == "choose"):
            return self._answer(400)
        self._json(Answers(root, task).shown())

        def later() -> None:  # What the workspace does not take now is sent the next time.
            with server.syncing:
                send_opinions(root, task, server.place, server.upstream)
        if server.place:
            threading.Thread(target=later, daemon=True).start()

    def _write(self, wanted: dict) -> None:
        """Answers when every question has had its turn; the page reads how far it is meanwhile."""
        from .comparison_answers import confirmed
        from .comparison_rubrics import asked, generate
        from .comparison_scores import answers, standing
        server, task = self.server, wanted.get("task")
        questions = None
        if isinstance(task, str):
            questions = asked(server.archive, task) if self.path == RUBRICS else answers(server.archive, task, wanted.get("id"), wanted.get("side"))
        if not questions:
            return self._answer(404)
        if self.path == RUBRICS:
            questions = confirmed(server.archive, task, questions)
            if not questions:  # The standard answers come first.
                return self._answer(409)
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


def follow(server: Panel) -> None:
    """Fills the table of the evaluations until they are over. A read that fails is tried again; one that is refused is not."""
    from superevolve_sdk import ApiError, Client

    from . import CLIENT
    from .commands.table_runs import Seen, fill
    from .errors import CliError

    async def go(into: Path) -> None:
        seen = Seen(into)
        async with Client(base_url=server.eval, services={"eval": server.eval}, api_key=server.key, workspace_id=server.place["workspace"] or None, session_id=server.place.get("session"), client=CLIENT) as client:
            while True:
                try:
                    done = await fill(client, Path(str(server.archive)), server.runs, seen, place=server.place)
                    server.selected, server.problem = done.view, None
                    if done.ended:
                        return
                except CliError as error:
                    server.problem = error.code
                    return
                except (ApiError, httpx.HTTPError, OSError) as error:
                    server.problem = getattr(error, "code", None) or "unavailable"
                    if isinstance(error, ApiError) and error.code in ("unauthorized", "forbidden", "forbidden_workspace", "not_found", "run_not_found"):
                        return
                await asyncio.sleep(FILL_SECONDS)

    try:
        with tempfile.TemporaryDirectory(prefix="se-runs-") as scratch:
            asyncio.run(go(Path(scratch)))
        if server.use:
            from .comparison_work import unsent
            server.use.send(unsent(server.use.root), server.place, server.upstream)
    finally:
        server.filling = False


def send(config: Mapping[str, Any], environ: Mapping[str, str]) -> bool:
    """Have a process of its own send what is left of the tables (comparison_work.py). Says whether it does."""
    try:
        process = subprocess.Popen(worker_command("panel"), env={k: v for k, v in environ.items() if k.upper() in KEPT}, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   start_new_session=True, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0, cwd=Path(config["send"]).anchor)
        assert process.stdin is not None
        with process.stdin as pipe:
            pipe.write(json.dumps(config).encode())
        process.returncode = 0  # Left to itself.
        return True
    except OSError:
        return False


def worker(config: Mapping[str, Any]) -> int:
    """Serves until nobody has asked for two hours. Says where it listens in a file only its owner reads."""
    if config.get("send"):
        from .comparison_work import deliver
        deliver(Path(config["send"]), {k: config[k] for k in ("eval", "key", "workspace", "session") if k in config})
        return 0
    state = Path(config["state"])
    activate(config.get("language", "en"))
    with Panel(config) as server:
        if not server.ready():
            return 1
        if server.archive:  # Before the command that started it is over, so that the tables stay.
            from .comparison_work import Use
            server.use = Use(server.archive)
        part = state.with_name(f"{state.name}.{os.getpid()}.tmp")
        with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as file:
            json.dump({"port": server.server_port, "secret": server.secret}, file)
        part.replace(state)

        def leave() -> None:
            while (idle := time.monotonic() - server.seen) < IDLE_SECONDS:
                if idle > REST_SECONDS:
                    server.rest()
                time.sleep(30)
            server.away = []
            server.shutdown()

        threading.Thread(target=leave, daemon=True).start()
        if server.runs and server.place and server.archive:
            threading.Thread(target=follow, args=(server,), daemon=True).start()
        server.serve_forever()
        if server.use:
            server.use.leave(lambda: server.place, server.upstream)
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
            if reply.status_code == 303 and reply.headers.get("location") == PAGE + "?compare=1":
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


def comparison_link(home: Path, page: str, environ: Mapping[str, str], *, skill: str | None = None, place: Mapping[str, str] | None = None, runs: Sequence[str] = (), draft: Path | None = None) -> str | None:
    from .comparison import directory
    from .comparison_sync import account
    from .config import CONFIG_FILE
    bundle = hashlib.sha256(BUNDLE.read_bytes()).hexdigest()
    digest = hashlib.sha256(f"{__version__}\n{bundle}\n{account(place) if place else ''}\n{page}{' '.join(runs)}{draft or ''}\n{spoken()}".encode()).hexdigest()
    state = (home / CONFIG_FILE).parent / "panels" / f"compare-{digest}.json"
    address, thread = _start(state, {"comparison": page, "archive": str(directory(home)), **(place or {}), **({"runs": list(runs)} if runs else {}), **({"draft": str(draft)} if draft else {}), "language": spoken()}, environ), environ.get("CODEX_THREAD_ID")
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
