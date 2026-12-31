"""Canonical, zero-dependency Harbor task & benchmark static validator.

Single source of truth shared by:
  - `se benchmark check static` (local offline lint, < 2s, zero cloud cost)
  - `autobench` Gate 1 static preflight (synced verbatim via `scripts/sync_static_check.py`)

Checks:
  - Harbor 0.26.0 layout & `task.toml` schema (including `metadata.reward_type`, display metadata,
    BCP 47 `metadata.language` script consistency, `environment/se-environment.json`, multi-step tasks)
  - Resource bounds (cpus, memory_mb, storage_mb) & GPU prohibition
  - Timeout warnings (agent / verifier / build_timeout_sec; non-blocking)
  - Network policy (`network_mode`, `allowed_hosts`, deprecated `allow_internet`)
  - Image & Dockerfile hygiene (Alpine ban, `# syntax=` ban, variable `FROM`, local/private registry ban,
    `:latest` / unpinned tag warning, `COPY/ADD` before heavy `RUN` cache warning, DinD ban)
  - Shell script hygiene (shebang, LF line endings, `bash -n`, no `set -x`, no `../environment`,
    executable `+x`, reward file writes across `tests/`, fractional binary reward warning)
  - Anti-leakage (`instruction.md` grading path/file leaks without false-flagging nested reference fixtures,
    `solution/solve.sh` writing `/logs/verifier`, `environment/` OOS/holdout data leakage)
  - Cross-artifact BenchGuard warnings & benchmark-level near-duplicate detection (`detect_duplicate_tasks`)
"""

from __future__ import annotations

import ast
import codecs
import ipaddress
import json
import re
import stat
import subprocess
import tomllib
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MAX_TASK_TOML_BYTES = 256 * 1024
REQUIRED_TASK_METADATA_FIELDS = ("summary", "task_description", "scoring_criteria")
TASK_TAG_METADATA_FIELDS = (
    "dimension",
    "category",
    "subject",
    "use_case",
    "type",
    "topic",
    "title",
    "tags",
)
VALID_REWARD_TYPES = frozenset({"binary", "continuous"})
MIN_CPUS, MAX_CPUS = 0.25, 32.0
MIN_MEMORY_MB, MAX_MEMORY_MB = 256, 131072
MIN_STORAGE_MB, MAX_STORAGE_MB = 512, 102400
AGENT_TIMEOUT_MIN_WARN, AGENT_TIMEOUT_MAX_WARN = 60.0, 7200.0
VERIFIER_TIMEOUT_MIN_WARN, VERIFIER_TIMEOUT_MAX_WARN = 15.0, 3600.0
BUILD_TIMEOUT_MIN_WARN, BUILD_TIMEOUT_MAX_WARN = 30.0, 3600.0
MAX_METADATA_CJK_CHARS = 200
MAX_METADATA_WORDS = 150
_CHUNK = 1024 * 1024

_GPU_KEYS = frozenset({"gpus", "gpu", "gpu_count", "gpu_type", "gpu_types"})
_MANAGED_VERIFIER_KEYS = frozenset(
    {
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENAI_BASE_URL",
        "ANTHROPIC_BASE_URL",
        "JUDGE_MODEL",
        "SE_RESPONSE_FILE",
    }
)
_LLM_JUDGE_KEYS = frozenset(
    {"OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_BASE_URL", "ANTHROPIC_BASE_URL", "JUDGE_MODEL"}
)
_COMPOSE_NAMES = frozenset(
    {"docker-compose.yaml", "docker-compose.yml", "compose.yaml", "compose.yml"}
)

_IMAGE_PART = r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*"
_IMAGE_RE = re.compile(
    rf"^(?:[a-z0-9.-]+(?::[0-9]+)?/)?{_IMAGE_PART}(?:/{_IMAGE_PART})*"
    r"(?::[A-Za-z0-9_][A-Za-z0-9_.-]{0,127})?(?:@sha256:[0-9a-f]{64})?$"
)
_PRIVATE_REGISTRY_RE = re.compile(
    r"^(?:localhost(?::\d+)?/|127\.0\.0\.1(?::\d+)?/|0\.0\.0\.0(?::\d+)?/|"
    r"10\.\d+\.\d+\.\d+(?::\d+)?/|192\.168\.\d+\.\d+(?::\d+)?/|"
    r"172\.(?:1[6-9]|2\d|3[0-1])\.\d+\.\d+(?::\d+)?/)",
    re.IGNORECASE,
)
_DIND_RE = re.compile(
    r"(?:/var/run/docker\.sock|\bdockerd\b|\bdocker-ce(?:-cli)?\b|\bdocker\.io\b|"
    r"\bdocker\s+(?:run|build|buildx|exec|compose|ps|pull|push|images|info|version|login|network|volume)\b)",
    re.IGNORECASE,
)
_REWARD_WRITE_RE = re.compile(
    r"(?:/logs/verifier/reward\.(?:txt|json)|VERIFIER_DIR[^\n]*reward\.(?:txt|json)|reward\.(?:txt|json))"
)
_FRACTIONAL_REWARD_ECHO_RE = re.compile(
    r"echo\s+['\"]?0?\.\d+['\"]?\s*>{1,2}\s*[^\n]*reward\.txt"
)
_HEAVY_RUN_RE = re.compile(
    r"^\s*RUN\s+.*(?:apt-get|apt\s+install|pip3?\s+install|uv\s+pip|npm\s+install|pnpm\s+install|yarn\s+add)",
    re.IGNORECASE,
)
_COPY_LOCAL_RE = re.compile(r"^\s*(?:COPY|ADD)\s+", re.IGNORECASE)
_XTRACE = re.compile(r"^\s*(?:set\s+-[A-Za-z]*x|set\s+-o\s+xtrace)", re.MULTILINE)
_OOS_LEAK_RE = re.compile(
    r"(?:^|[/_-])(oos|out_of_sample|holdout|future_test|test_labels|ground_truth)(?:[._/-]|$)",
    re.IGNORECASE,
)
_REAL_GRADER_LOGIC_RE = re.compile(
    r"(?:\bif\b|\btest\b|\[\s|\bcase\b|python3?|node\b|jq\b|grep\b|awk\b|pytest\b|diff\b|cmp\b|curl\b|uvx?\b)"
)
_APP_OUTPUT_REF_RE = re.compile(
    r'(?:/app|\$APP_DIR|\$\{APP_DIR\}|app_dir\s*/\s*["\'])/?([A-Za-z0-9_./-]+\.(?:json|txt|md|csv|tsv|yaml|yml|xml|sql|py|html))'
)
_LANGUAGE_TAG_RE = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")
_GRADER_NAME_KEYWORDS = (
    "test",
    "grade",
    "verify",
    "rubric",
    "judge",
    "score",
    "check",
    "expected",
    "oracle",
    "golden",
)
_SCRIPT_SUFFIXES = (".py", ".sh", ".js", ".ts", ".mjs", ".cjs", ".rb", ".pl")
_LATIN_LANGUAGES = frozenset(
    {
        "ca",
        "cs",
        "da",
        "de",
        "en",
        "es",
        "et",
        "eu",
        "fi",
        "fr",
        "gl",
        "hr",
        "hu",
        "id",
        "it",
        "lt",
        "lv",
        "ms",
        "nb",
        "nl",
        "nn",
        "no",
        "pl",
        "pt",
        "ro",
        "sk",
        "sl",
        "sv",
        "tl",
        "tr",
        "vi",
    }
)
_CYRILLIC_LANGUAGES = frozenset({"be", "bg", "kk", "mk", "mn", "ru", "sr", "uk"})
_ARABIC_LANGUAGES = frozenset({"ar", "fa", "ur"})
_DEVANAGARI_LANGUAGES = frozenset({"hi", "mr", "ne"})


@dataclass(frozen=True)
class TaskStaticReport:
    task_id: str
    passed: bool
    reward_type: str | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task_id,
            "passed": self.passed,
            "reward_type": self.reward_type,
            "errors": self.errors,
            "warnings": self.warnings,
        }


@dataclass(frozen=True)
class BenchmarkStaticReport:
    passed: bool
    tasks: list[TaskStaticReport]
    benchmark_errors: list[str] = field(default_factory=list)
    benchmark_warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": "static",
            "passed": self.passed,
            "tasks": [t.to_dict() for t in self.tasks],
            "benchmark_errors": self.benchmark_errors,
            "benchmark_warnings": self.benchmark_warnings,
            "error_count": len(self.benchmark_errors) + sum(len(t.errors) for t in self.tasks),
            "warning_count": len(self.benchmark_warnings) + sum(len(t.warnings) for t in self.tasks),
        }


def _is_han(ch: str) -> bool:
    cp = ord(ch)
    return 0x3400 <= cp <= 0x4DBF or 0x4E00 <= cp <= 0x9FFF or 0xF900 <= cp <= 0xFAFF


def _is_kana(ch: str) -> bool:
    cp = ord(ch)
    return 0x3040 <= cp <= 0x30FF


def _is_hangul(ch: str) -> bool:
    cp = ord(ch)
    return 0x1100 <= cp <= 0x11FF or 0x3130 <= cp <= 0x318F or 0xAC00 <= cp <= 0xD7AF


def _is_cjk(ch: str) -> bool:
    return _is_han(ch) or _is_kana(ch) or _is_hangul(ch)


def _is_latin(ch: str) -> bool:
    return ch.isalpha() and "LATIN" in unicodedata.name(ch, "")


def _is_cyrillic(ch: str) -> bool:
    return 0x0400 <= ord(ch) <= 0x052F


def _is_arabic(ch: str) -> bool:
    cp = ord(ch)
    return 0x0600 <= cp <= 0x06FF or 0x0750 <= cp <= 0x077F


def _is_hebrew(ch: str) -> bool:
    return 0x0590 <= ord(ch) <= 0x05FF


def _is_thai(ch: str) -> bool:
    return 0x0E00 <= ord(ch) <= 0x0E7F


def _is_devanagari(ch: str) -> bool:
    return 0x0900 <= ord(ch) <= 0x097F


def _is_greek(ch: str) -> bool:
    return 0x0370 <= ord(ch) <= 0x03FF


def _is_non_latin_script(ch: str) -> bool:
    return (
        _is_cjk(ch)
        or _is_cyrillic(ch)
        or _is_arabic(ch)
        or _is_hebrew(ch)
        or _is_thai(ch)
        or _is_devanagari(ch)
    )


def validate_metadata_language_code(value: object) -> tuple[str | None, str | None]:
    """Validate `task.toml [metadata].language`; return `(normalized_tag, error)`."""
    if not isinstance(value, str) or not _LANGUAGE_TAG_RE.fullmatch(value.strip()):
        return (
            None,
            "task.toml [metadata].language is required and must be a BCP 47 language code (e.g. 'zh', 'en', 'ja')",
        )
    return value.strip(), None


def _text_matches_language(text: str, language: str) -> bool:
    if not any(ch.isalpha() for ch in text):
        return True
    primary = language.lower().split("-", 1)[0]
    if primary == "zh":
        return any(_is_han(ch) for ch in text)
    if primary == "ja":
        return any(_is_kana(ch) or _is_han(ch) for ch in text) and not any(
            _is_hangul(ch) for ch in text
        )
    if primary == "ko":
        return any(_is_hangul(ch) for ch in text)
    if primary in _LATIN_LANGUAGES:
        return any(_is_latin(ch) for ch in text) and not any(
            _is_non_latin_script(ch) for ch in text
        )
    if primary in _CYRILLIC_LANGUAGES:
        return any(_is_cyrillic(ch) for ch in text)
    if primary in _ARABIC_LANGUAGES:
        return any(_is_arabic(ch) for ch in text)
    if primary in ("he", "iw"):
        return any(_is_hebrew(ch) for ch in text)
    if primary == "th":
        return any(_is_thai(ch) for ch in text)
    if primary in _DEVANAGARI_LANGUAGES:
        return any(_is_devanagari(ch) for ch in text)
    if primary == "el":
        return any(_is_greek(ch) for ch in text)
    return True


def validate_metadata_field_language(field: str, value: object, language: str) -> list[str]:
    """Check that a display text field matches `task.toml [metadata].language`.

    ASCII technical identifiers/tags (e.g. `tags = ["python", "sql"]`, `category = "backend"`)
    are permitted in non-English tasks; prose fields (`summary`, `task_description`,
    `scoring_criteria`, `title`) still enforce the declared language.
    """
    primary = language.split("-", 1)[0].lower()
    allow_ascii_tech = field in ("tags", "category") and primary != "en"

    def _is_ascii_tech(text: str) -> bool:
        return all(ch.isascii() for ch in text)

    if isinstance(value, str):
        text = value.strip()
        if (
            text
            and not (allow_ascii_tech and _is_ascii_tech(text))
            and not _text_matches_language(text, language)
        ):
            return [
                f"task.toml [metadata].{field} ({text!r}) does not match [metadata].language={language!r}"
            ]
        return []
    if field == "tags" and isinstance(value, list):
        errs: list[str] = []
        for idx, item in enumerate(value):
            if (
                isinstance(item, str)
                and item.strip()
                and not (allow_ascii_tech and _is_ascii_tech(item.strip()))
                and not _text_matches_language(item.strip(), language)
            ):
                errs.append(
                    f"task.toml [metadata].tags[{idx}] ({item.strip()!r}) does not match [metadata].language={language!r}"
                )
        return errs
    return []


def validate_task_metadata_text(field: str, value: object) -> str | None:
    """Validate that a required `[metadata]` frontend display field is non-empty and within <=200 CJK chars / <=150 words."""
    if not isinstance(value, str) or not value.strip():
        return f"task.toml [metadata].{field} is required and must be a non-empty string"
    text = value.strip()
    cjk_count = sum(1 for ch in text if _is_cjk(ch))
    non_cjk = "".join(" " if _is_cjk(ch) else ch for ch in text)
    word_count = len([tok for tok in non_cjk.split() if any(ch.isalnum() for ch in tok)])
    if (
        cjk_count > MAX_METADATA_CJK_CHARS
        or word_count > MAX_METADATA_WORDS
        or (cjk_count / MAX_METADATA_CJK_CHARS + word_count / MAX_METADATA_WORDS) > 1.0 + 1e-9
    ):
        return (
            f"task.toml [metadata].{field} exceeds length limit "
            f"(got {cjk_count} CJK chars and {word_count} words; max {MAX_METADATA_CJK_CHARS} Chinese chars or {MAX_METADATA_WORDS} words)"
        )
    return None


@dataclass(frozen=True)
class _FileFacts:
    blank: bool
    not_utf8: str | None
    has_cr: bool


def _read_facts(path: Path) -> _FileFacts:
    decoder = codecs.getincrementaldecoder("utf-8")()
    blank, not_utf8, has_cr, at = True, None, False, 0
    with path.open("rb") as handle:
        while chunk := handle.read(_CHUNK):
            blank = blank and not chunk.strip()
            has_cr = has_cr or b"\r" in chunk
            if not_utf8 is None:
                try:
                    decoder.decode(chunk)
                except UnicodeDecodeError as exc:
                    not_utf8 = f"{exc.reason} at byte {at + exc.start}"
            at += len(chunk)
    if not_utf8 is None:
        try:
            decoder.decode(b"", final=True)
        except UnicodeDecodeError as exc:
            not_utf8 = f"{exc.reason} at byte {at + exc.start}"
    return _FileFacts(blank=blank, not_utf8=not_utf8, has_cr=has_cr)


def _positive(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and value > 0


def _check_templates(value: object, path: str, issues: list[str]) -> None:
    if isinstance(value, dict):
        for key, entry in value.items():
            _check_templates(entry, f"{path}.{key}" if path else key, issues)
    elif isinstance(value, list):
        for index, entry in enumerate(value):
            _check_templates(entry, f"{path}[{index}]", issues)
    elif isinstance(value, str):
        match = re.fullmatch(r"(?:steps\[\d+\]\.)?verifier\.env\.([A-Z_]+)", path)
        if match and match[1] in _MANAGED_VERIFIER_KEYS:
            if value != "${" + match[1] + "}":
                issues.append(f"{path}: managed verifier fields require matching placeholders")
        elif "${" in value:
            issues.append(f"{path}: unsupported environment reference")


def reward_type_of(task_dir: Path) -> str | None:
    """Return normalized `task.toml [metadata].reward_type` ('binary' | 'continuous') or None."""
    toml_path = task_dir / "task.toml"
    if not toml_path.is_file() or toml_path.is_symlink():
        return None
    try:
        parsed = tomllib.loads(toml_path.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    meta = parsed.get("metadata")
    if not isinstance(meta, dict):
        return None
    raw = meta.get("reward_type")
    if isinstance(raw, str) and raw.strip() in VALID_REWARD_TYPES:
        return raw.strip()
    return None


def uses_judge(task_dir: Path) -> bool:
    """Return True when a task declares managed LLM/Agent judge credentials or a judge config."""
    toml_path = task_dir / "task.toml"
    if toml_path.is_file() and not toml_path.is_symlink():
        try:
            parsed = tomllib.loads(toml_path.read_bytes().decode("utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            parsed = {}
        ver_env = (parsed.get("verifier") or {}).get("env") or {}
        if isinstance(ver_env, dict) and any(k in _LLM_JUDGE_KEYS for k in ver_env):
            return True
        for step in parsed.get("steps") or []:
            if not isinstance(step, dict):
                continue
            step_env = (step.get("verifier") or {}).get("env") or {}
            if isinstance(step_env, dict) and any(k in _LLM_JUDGE_KEYS for k in step_env):
                return True
    tests_dir = task_dir / "tests"
    if tests_dir.is_dir():
        for p in tests_dir.rglob("*.toml"):
            if p.name == "judge.toml" or "[judge]" in p.read_text(encoding="utf-8", errors="ignore"):
                return True
        test_sh = tests_dir / "test.sh"
        if test_sh.is_file():
            content = test_sh.read_text(encoding="utf-8", errors="ignore")
            if "JUDGE_MODEL" in content or "chat/completions" in content:
                return True
    return False


def _validate_image_ref(image: str, source: str, issues: list[str], warnings: list[str]) -> None:
    ref = image.strip()
    if not ref or ".." in ref or not _IMAGE_RE.fullmatch(ref):
        issues.append(f"{source}: invalid OCI image reference {image!r}")
        return
    if "alpine" in ref.lower():
        issues.append(f"{source}: Alpine (musl) base; use an official Debian or Ubuntu image")
    if _PRIVATE_REGISTRY_RE.match(ref):
        issues.append(f"{source}: local/private registry image {ref!r} is unreachable from cloud builders")
    if "@sha256:" not in ref:
        last_seg = ref.rsplit("/", 1)[-1]
        if ":" not in last_seg or last_seg.endswith(":latest"):
            warnings.append(
                f"{source}: image {ref!r} uses ':latest' or omits a tag; pin a version or @sha256: digest for Volcengine CR/VCI cache reproducibility"
            )


def _valid_host(value: object) -> bool:
    if not isinstance(value, str):
        return False
    host = value.strip().lower().rstrip(".")
    try:
        ipaddress.IPv4Address(host)
        return True
    except ipaddress.AddressValueError:
        pass
    labels = host.removeprefix("*.").split(".")
    return (
        len(host) <= 253
        and len(labels) >= 2
        and labels[-1][:1].isalpha()
        and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)
    )


def _check_network(table: dict[str, Any], path: str, issues: list[str]) -> None:
    """Check declarations only. SuperEval resolves phases and enforces the effective policy."""
    if "network" in table:
        issues.append(f"task.toml {path}.network is unsupported; use network_mode")
    if "allow_internet" in table and (
        table["allow_internet"] is not True or "network_mode" in table or "allowed_hosts" in table
    ):
        issues.append(f"task.toml {path}.allow_internet is deprecated; use network_mode instead")
    mode = table.get("network_mode")
    if "network_mode" in table and mode not in ("public", "no-network", "allowlist"):
        issues.append(f"task.toml {path}.network_mode must be public, no-network or allowlist")
    if "allowed_hosts" in table:
        hosts = table["allowed_hosts"]
        if mode != "allowlist" or not isinstance(hosts, list) or not all(_valid_host(host) for host in hosts):
            issues.append(
                f"task.toml {path}.allowed_hosts requires allowlist mode and a list of hostnames or IPv4 addresses"
            )


def _harbor_config_issues(config: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Values Harbor would refuse or a trial could not run with, plus non-blocking warnings."""
    issues: list[str] = []
    warnings: list[str] = []
    steps = config.get("steps") if isinstance(config.get("steps"), list) else []
    owners = [
        ("", config),
        *((f"steps[{i}].", s) for i, s in enumerate(steps) if isinstance(s, dict)),
    ]
    for prefix, owner in owners:
        for section, lo, hi in (
            ("agent", AGENT_TIMEOUT_MIN_WARN, AGENT_TIMEOUT_MAX_WARN),
            ("verifier", VERIFIER_TIMEOUT_MIN_WARN, VERIFIER_TIMEOUT_MAX_WARN),
        ):
            table = owner.get(section)
            if not isinstance(table, dict):
                continue
            _check_network(table, prefix + section, issues)
            if section == "verifier" and isinstance(table.get("environment"), dict):
                _check_network(table["environment"], prefix + "verifier.environment", issues)
            if "timeout_sec" in table:
                val = table["timeout_sec"]
                if not _positive(val):
                    issues.append(f"task.toml {prefix}{section}.timeout_sec must be a positive number")
                elif float(val) < lo:
                    warnings.append(
                        f"task.toml {prefix}{section}.timeout_sec ({val}s) is shorter than {int(lo)}s"
                    )
                elif float(val) > hi:
                    warnings.append(
                        f"task.toml {prefix}{section}.timeout_sec ({val}s) exceeds {int(hi)}s"
                    )
    env = config.get("environment")
    if isinstance(env, dict):
        for gkey in _GPU_KEYS:
            if gkey in env:
                gval = env[gkey]
                has_gpu = (
                    (isinstance(gval, bool) and gval)
                    or (isinstance(gval, int | float) and not isinstance(gval, bool) and gval > 0)
                    or (isinstance(gval, str) and bool(gval.strip()))
                    or (isinstance(gval, list) and bool(gval))
                )
                if has_gpu:
                    issues.append(
                        f"task.toml environment.{gkey}: GPU resources are not supported on SuperEvolve sandboxes"
                    )
        for key, lo, hi in (
            ("cpus", MIN_CPUS, MAX_CPUS),
            ("memory_mb", MIN_MEMORY_MB, MAX_MEMORY_MB),
            ("storage_mb", MIN_STORAGE_MB, MAX_STORAGE_MB),
        ):
            if key in env:
                val = env[key]
                if not _positive(val):
                    issues.append(f"task.toml environment.{key} must be a positive number")
                elif float(val) < lo or float(val) > hi:
                    issues.append(f"task.toml environment.{key} ({val}) must be between {lo} and {hi}")
        if "build_timeout_sec" in env:
            val = env["build_timeout_sec"]
            if not _positive(val):
                issues.append("task.toml environment.build_timeout_sec must be a positive number")
            elif float(val) < BUILD_TIMEOUT_MIN_WARN:
                warnings.append(
                    f"task.toml environment.build_timeout_sec ({val}s) is shorter than {int(BUILD_TIMEOUT_MIN_WARN)}s"
                )
            elif float(val) > BUILD_TIMEOUT_MAX_WARN:
                warnings.append(
                    f"task.toml environment.build_timeout_sec ({val}s) exceeds {int(BUILD_TIMEOUT_MAX_WARN)}s"
                )
        _check_network(env, "environment", issues)
        if "docker_image" in env:
            image = env["docker_image"]
            if not isinstance(image, str) or not image.strip():
                issues.append("task.toml environment.docker_image must be a non-empty string")
            else:
                _validate_image_ref(image, "task.toml environment.docker_image", issues, warnings)
    return issues, warnings


ARTIFACT_TYPES = ("markdown", "text", "video", "image", "html", "pdf", "slides", "files")


def delivery_errors(meta: dict[str, Any]) -> list[str]:
    errors = []
    if meta.get("evaluation_mode", "scored") not in ("scored", "arena"):
        errors.append("metadata.evaluation_mode must be scored or arena")
    if "artifact_type" in meta and meta["artifact_type"] not in ARTIFACT_TYPES:
        errors.append("metadata.artifact_type must be one of " + ", ".join(ARTIFACT_TYPES))
    if "deliverables" not in meta:
        return errors
    paths = meta["deliverables"]
    if not isinstance(paths, list) or not 1 <= len(paths) <= 64:
        return errors + ["metadata.deliverables needs 1 to 64 relative file paths"]
    seen = set()
    for path in paths:
        if (not isinstance(path, str) or not path.strip() or path.strip() != path
                or re.search(r"[\\:\x00-\x1f]", path) or any(x in ("", ".", "..") for x in path.split("/"))
                or path.lower().startswith(("tests/", "solution/", "logs/", "agent/", "verifier/"))
                or path.split("/")[-1].lower() in ("result.json", "config.json", "trajectory.json", "reward.json", "reward.txt", "reward_detail.json")
                or path in seen):
            errors.append("metadata.deliverables needs unique, safe relative paths to final work")
            break
        seen.add(path)
    return errors


def evaluation_mode(directory: Path) -> str:
    path = directory / "task.toml"
    try:
        if not path.is_symlink() and path.stat().st_size <= MAX_TASK_TOML_BYTES:
            meta = tomllib.loads(path.read_text(encoding="utf8")).get("metadata")
            if isinstance(meta, dict) and meta.get("evaluation_mode") == "arena":
                return "arena"
    except (ValueError, OSError):
        pass
    return "scored"


def _layout(
    directory: Path,
    *,
    require_solution: bool = False,
    require_display_metadata: bool = False,
    require_environment_recipe: bool = False,
) -> tuple[list[str], list[str], list[str], str | None]:
    """Derive the expected file set & config issues from `task.toml`."""
    required = ["task.toml"]
    issues: list[str] = []
    warnings: list[str] = []
    reward_type: str | None = None
    solve_path = directory / "solution/solve.sh"
    arena = evaluation_mode(directory) == "arena"
    if require_solution or solve_path.exists() or solve_path.is_symlink():
        required.append("solution/solve.sh")
    elif not arena:
        warnings.append(
            "solution/solve.sh is omitted (allowed for open-ended discovery or subjective aesthetic/creative tasks without a deterministic reference solution; sandbox check will verify nop==0 only)"
        )

    path = directory / "task.toml"
    config: dict[str, Any] = {}
    if path.is_file() and not path.is_symlink():
        size = path.stat().st_size
        if size > MAX_TASK_TOML_BYTES:
            issues.append(
                f"task.toml: {size} bytes; SuperEval takes one of at most {MAX_TASK_TOML_BYTES}"
            )
        elif size:
            try:
                config = tomllib.loads(path.read_bytes().decode("utf-8"))
            except UnicodeDecodeError as exc:
                issues.append(f"task.toml: not UTF-8 (parse error: {exc})")
            except tomllib.TOMLDecodeError as exc:
                issues.append(f"task.toml: parse error ({exc})")
            else:
                meta = config.get("metadata")
                if not isinstance(meta, dict):
                    issues.append(
                        "task.toml [metadata] table is required with language, reward_type, summary, task_description, and scoring_criteria"
                    )
                else:
                    issues.extend(delivery_errors(meta))
                    raw_rt = meta.get("reward_type")
                    if arena and raw_rt is None:
                        pass
                    elif not isinstance(raw_rt, str) or raw_rt.strip() not in VALID_REWARD_TYPES:
                        issues.append(
                            "task.toml [metadata].reward_type is required and must be 'binary' or 'continuous'"
                        )
                    else:
                        reward_type = raw_rt.strip()
                    language, lang_err = validate_metadata_language_code(meta.get("language"))
                    display_sink = issues if require_display_metadata else warnings
                    if lang_err is not None:
                        display_sink.append(lang_err)
                    display_sink.extend(
                        err
                        for field_name in REQUIRED_TASK_METADATA_FIELDS
                        if (err := validate_task_metadata_text(field_name, meta.get(field_name))) is not None
                    )
                    if language is not None:
                        for field_name in (*REQUIRED_TASK_METADATA_FIELDS, *TASK_TAG_METADATA_FIELDS):
                            if field_name in meta:
                                display_sink.extend(
                                    validate_metadata_field_language(field_name, meta[field_name], language)
                                )
                _check_templates(config, "", issues)
                cfg_issues, cfg_warnings = _harbor_config_issues(config)
                issues.extend(cfg_issues)
                warnings.extend(cfg_warnings)

    env = config.get("environment")
    image = env.get("docker_image") if isinstance(env, dict) else None
    marker = directory / "environment/se-environment.json"
    dockerfile = directory / "environment/Dockerfile"
    if marker.is_file() and not marker.is_symlink():
        if image is not None or dockerfile.exists():
            issues.append("se-environment.json conflicts with docker_image or Dockerfile")
        try:
            value = json.loads(marker.read_bytes()) if marker.stat().st_size <= 1024 else None
        except (ValueError, UnicodeError):
            value = None
        if (
            not isinstance(value, dict)
            or set(value) != {"ref"}
            or not isinstance(value["ref"], str)
            or not re.fullmatch(r"[a-z][a-z0-9-]*@v[1-9][0-9]*", value["ref"])
        ):
            issues.append("environment/se-environment.json must contain only a versioned ref")
    elif dockerfile.is_file() and not dockerfile.is_symlink():
        if image is not None:
            issues.append("environment/Dockerfile conflicts with task.toml [environment].docker_image")
    elif require_environment_recipe and (not isinstance(image, str) or not image.strip()):
        required.append("environment/Dockerfile")

    steps = config.get("steps")
    if not steps:
        required.extend(["instruction.md", "tests/test.sh"])
    elif not isinstance(steps, list):
        issues.append("steps must be an array")
    else:
        for step in steps:
            name = step.get("name") if isinstance(step, dict) else None
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name):
                issues.append("invalid step name")
                continue
            required.append(f"steps/{name}/instruction.md")
            grader = f"steps/{name}/tests/test.sh"
            if not (directory / grader).is_file() and (directory / "tests/test.sh").is_file():
                grader = "tests/test.sh"
            if grader not in required:
                required.append(grader)
    return required, issues, warnings, reward_type


def complete_layout(task_dir: Path, *, require_environment_recipe: bool = True) -> bool:
    """Return True when every file required by `task.toml` is present on disk."""
    required, _, _, _ = _layout(task_dir, require_environment_recipe=require_environment_recipe)
    return all((task_dir / name).is_file() for name in required)


def _check_dockerfile(dockerfile: Path, issues: list[str], warnings: list[str]) -> None:
    name = "environment/Dockerfile"
    text = dockerfile.read_bytes()[:_CHUNK].decode("utf-8", errors="replace")
    saw_from = False
    saw_copy = False
    saw_copy_before_heavy = False
    for lineno, raw in enumerate(text.splitlines(), 1):
        stripped = raw.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            if re.match(r"^#\s*syntax\s*=", stripped, re.IGNORECASE):
                issues.append(
                    f"{name}:{lineno}: '# syntax=' directive is not supported by env-builder"
                )
            continue
        if stripped.upper().startswith("FROM "):
            saw_from = True
            tokens = stripped.split()
            img = next((tok for tok in tokens[1:] if not tok.startswith("--")), "")
            if "$" in img:
                issues.append(
                    f"{name}:{lineno}: variable FROM {img!r} is not supported by env-builder"
                )
            elif img.lower() != "scratch":
                _validate_image_ref(img, name, issues, warnings)
        elif _COPY_LOCAL_RE.match(stripped):
            saw_copy = True
        elif _HEAVY_RUN_RE.match(stripped) and saw_copy:
            saw_copy_before_heavy = True
        if _DIND_RE.search(stripped):
            issues.append(f"{name}:{lineno}: Docker-in-Docker is not supported")
    if not saw_from:
        issues.append(f"{name}: missing FROM instruction")
    if saw_copy_before_heavy:
        warnings.append(
            f"{name}: COPY/ADD appears before heavy RUN package install; move stable dependency layers first for VCI cache reuse"
        )


def _cross_artifact_warnings(task_dir: Path) -> list[str]:
    """Non-blocking BenchGuard static cross-artifact flags."""
    warnings: list[str] = []
    instr_path = task_dir / "instruction.md"
    test_path = task_dir / "tests/test.sh"
    if not test_path.is_file() or test_path.is_symlink():
        return warnings
    test_text = test_path.read_bytes()[:_CHUNK].decode("utf-8", errors="replace")
    if ("reward.txt" in test_text or "reward.json" in test_text) and not _REAL_GRADER_LOGIC_RE.search(
        test_text
    ):
        warnings.append(
            "false_pass:trivial_unconditional_grader (tests/test.sh writes a reward without conditional or script verification)"
        )
    if instr_path.is_file() and not instr_path.is_symlink():
        instr_lower = instr_path.read_bytes()[:_CHUNK].decode("utf-8", errors="replace").lower()
        env_dir = task_dir / "environment"
        env_names = (
            {f.name.lower() for f in env_dir.rglob("*") if f.is_file()} if env_dir.is_dir() else set()
        )
        for rel_out in sorted(set(_APP_OUTPUT_REF_RE.findall(test_text))):
            base_l = Path(rel_out).name.lower()
            if (
                base_l in env_names
                or base_l.startswith(
                    ("case", "input", "data", "config", "meta", "fixture", "sample", "se-response")
                )
                or "uploads/" in rel_out
                or "materials/" in rel_out
            ):
                continue
            if base_l not in instr_lower and rel_out.lower() not in instr_lower:
                warnings.append(
                    f"false_fail:hidden_output_path ({rel_out} checked in tests/test.sh but not named in instruction.md)"
                )
    return warnings


def _content_issues(
    task_dir: Path,
    required: list[str],
    reward_type: str | None,
    *,
    strict_exec_bit: bool = True,
) -> tuple[list[str], list[str]]:
    issues: list[str] = []
    warnings: list[str] = []
    tests_dir = task_dir / "tests"
    tests_combined_text = ""
    hidden_test_names: list[str] = []
    if tests_dir.is_dir():
        for tf in sorted(tests_dir.rglob("*")):
            if not tf.is_file() or tf.is_symlink():
                continue
            rel_t = tf.relative_to(tests_dir).as_posix()
            if rel_t != "test.sh" and not rel_t.startswith("__pycache__/"):
                hidden_test_names.append(rel_t)
            if tf.suffix in (*_SCRIPT_SUFFIXES, ""):
                txt = tf.read_bytes()[:_CHUNK].decode("utf-8", errors="replace")
                tests_combined_text += "\n" + txt
                if tf.name != "test.sh" and _DIND_RE.search(txt):
                    issues.append(f"tests/{rel_t}: Docker-in-Docker is not supported")

    env_dir = task_dir / "environment"
    env_names: set[str] = set()
    if env_dir.is_dir():
        for ef in sorted(env_dir.rglob("*")):
            if ef.is_file() and not ef.is_symlink():
                rel = ef.relative_to(env_dir).as_posix()
                env_names.add(ef.name.lower())
                if _OOS_LEAK_RE.search(rel):
                    issues.append(
                        f"environment/{rel}: oos_data_leakage (out-of-sample/holdout/ground-truth data must live in tests/, never environment/)"
                    )
                if ef.suffix in (".sh", ".py") and _DIND_RE.search(
                    ef.read_bytes()[:_CHUNK].decode("utf-8", errors="replace")
                ):
                    issues.append(f"environment/{rel}: Docker-in-Docker is not supported")

    for name in required:
        path = task_dir / name
        if not path.is_file() or path.is_symlink():
            continue
        text = path.read_bytes()[:_CHUNK].decode("utf-8", errors="replace")
        if name.endswith(".sh") and text.strip():
            if not text.startswith("#!"):
                issues.append(f"{name}: starts without a shebang (#!/usr/bin/env bash)")
            if "../environment" in text:
                issues.append(
                    f"{name}: references ../environment; files from environment/ live directly under /app"
                )
            if not (path.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)):
                (issues if strict_exec_bit else warnings).append(
                    f"{name}: missing executable permission (+x)"
                )
            if _DIND_RE.search(text):
                issues.append(f"{name}: Docker-in-Docker is not supported")
        if name.endswith("tests/test.sh"):
            if _XTRACE.search(text):
                issues.append(f"{name}: traces every command (set -x), printing what it expects")
            if evaluation_mode(task_dir) == "arena":
                if _REWARD_WRITE_RE.search(tests_combined_text or text):
                    warnings.append("Arena uses preference votes; verifier scores cannot decide the winner")
            elif not _REWARD_WRITE_RE.search(tests_combined_text or text):
                issues.append(
                    f"{name}: tests/ must write /logs/verifier/reward.txt or /logs/verifier/reward.json"
                )
            if reward_type == "binary" and _FRACTIONAL_REWARD_ECHO_RE.search(text):
                warnings.append(
                    f"{name}: metadata.reward_type is 'binary' but script writes a fractional reward"
                )
        if name == "solution/solve.sh" and "/logs/verifier" in text:
            issues.append(f"{name}: writes the verifier's output; the oracle must solve, not grade")
        if name.endswith("instruction.md"):
            leaked = [
                ref
                for ref in ("/logs/verifier", "solution/solve.sh", "tests/test.sh", "/tests/")
                if ref in text
            ]
            for hidden in hidden_test_names:
                hidden_path = Path(hidden)
                base = hidden_path.name
                is_explicit_ref = f"tests/{hidden}" in text or f"/tests/{hidden}" in text
                # Only match bare filenames for top-level grader scripts/rubrics inside tests/,
                # NOT nested reference fixtures (e.g. tests/reference/output/chapter_038.md)
                # whose basenames legitimately match required deliverable names in instruction.md.
                is_top_level_grader = len(hidden_path.parts) == 1 and (
                    hidden_path.suffix in _SCRIPT_SUFFIXES
                    or any(k in base.lower() for k in _GRADER_NAME_KEYWORDS)
                )
                if len(base) >= 5 and (
                    is_explicit_ref
                    or (
                        is_top_level_grader
                        and base.lower() not in env_names
                        and re.search(rf"(?<![A-Za-z0-9_.-]){re.escape(base)}(?![A-Za-z0-9_.-])", text)
                    )
                ):
                    leaked.append(f"tests/{hidden}")
            if leaked:
                issues.append(f"{name}: names the grading files ({', '.join(sorted(set(leaked)))})")
    dockerfile = task_dir / "environment/Dockerfile"
    if dockerfile.is_file() and not dockerfile.is_symlink():
        _check_dockerfile(dockerfile, issues, warnings)
    return issues, warnings


def check_task_static(
    task_dir: Path,
    *,
    require_solution: bool = False,
    require_display_metadata: bool = False,
    require_environment_recipe: bool = False,
    strict_exec_bit: bool = True,
) -> TaskStaticReport:
    """Run all offline static checks on a single Harbor task directory."""
    required, issues, warnings, reward_type = _layout(
        task_dir,
        require_solution=require_solution,
        require_display_metadata=require_display_metadata,
        require_environment_recipe=require_environment_recipe,
    )
    c_issues, c_warnings = _content_issues(
        task_dir, required, reward_type, strict_exec_bit=strict_exec_bit
    )
    issues.extend(c_issues)
    warnings.extend(c_warnings)
    for path in task_dir.rglob("*"):
        if path.name in _COMPOSE_NAMES:
            issues.append(f"{path.relative_to(task_dir)}: compose is not supported")
    facts = {
        name: _read_facts(task_dir / name)
        for name in required
        if (task_dir / name).is_file() and not (task_dir / name).is_symlink()
    }
    for name in required:
        if name not in facts or facts[name].blank:
            issues.append(f"Missing or empty: {name}")
        elif name.endswith("instruction.md") and facts[name].not_utf8 is not None:
            issues.append(f"{name}: not UTF-8 ({facts[name].not_utf8})")
    for name in (entry for entry in required if entry.endswith(".sh")):
        if name not in facts or facts[name].blank:
            continue
        if facts[name].has_cr:
            issues.append(
                f"{name}: contains \\r (CRLF line endings); save it with LF (Harbor runs "
                "it directly, and bash reads each \\r as part of the line)"
            )
        proc = subprocess.run(
            ["bash", "-n", name], cwd=task_dir, capture_output=True, timeout=10, check=False
        )
        if proc.returncode:
            stderr = proc.stderr.decode("utf-8", errors="replace").strip()
            issues.append(f"{name}: {stderr}")
    warnings.extend(_cross_artifact_warnings(task_dir))
    return TaskStaticReport(
        task_id=task_dir.name,
        passed=not issues,
        reward_type=reward_type,
        errors=issues,
        warnings=warnings,
    )


def _char_shingles(text: str, k: int = 4) -> set[str]:
    cleaned = re.sub(r"\s+", "", text.lower())
    cleaned = re.sub(r"[0-9]+", "#", cleaned)
    if len(cleaned) < k:
        return {cleaned} if cleaned else set()
    return {cleaned[i : i + k] for i in range(len(cleaned) - k + 1)}


def detect_duplicate_tasks(
    tasks_dir: Path,
    task_ids: list[str] | None = None,
    *,
    threshold: float = 0.80,
    min_chars: int = 80,
) -> list[dict[str, object]]:
    """Detect near-duplicate template-cloned tasks via 4-gram shingle Jaccard similarity."""
    ids = (
        sorted(task_ids)
        if task_ids is not None
        else sorted(d.name for d in tasks_dir.iterdir() if d.is_dir() and (d / "task.toml").is_file())
    )
    entries: list[tuple[str, set[str]]] = []
    for tid in ids:
        tdir = tasks_dir / tid
        if not tdir.is_dir():
            continue
        summary = ""
        toml_path = tdir / "task.toml"
        if toml_path.is_file():
            try:
                parsed = tomllib.loads(toml_path.read_bytes().decode("utf-8"))
                summary = str((parsed.get("metadata") or {}).get("summary") or "")
            except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
                summary = ""
        instr_path = tdir / "instruction.md"
        instr = instr_path.read_text(encoding="utf-8", errors="replace") if instr_path.is_file() else ""
        combined = f"{summary}\n{instr}".strip()
        if len(re.sub(r"\s+", "", combined)) < min_chars:
            continue
        entries.append((tid, _char_shingles(combined)))

    pairs: list[dict[str, object]] = []
    for i in range(len(entries)):
        tid_a, sa = entries[i]
        for j in range(i + 1, len(entries)):
            tid_b, sb = entries[j]
            union = len(sa | sb)
            if not union:
                continue
            sim = len(sa & sb) / union
            if sim >= threshold:
                pairs.append({"a": tid_a, "b": tid_b, "similarity": round(sim, 4)})
    return pairs


def check_benchmark_static(
    directory: Path,
    *,
    require_solution: bool = False,
    require_display_metadata: bool = False,
    require_environment_recipe: bool = False,
    strict_exec_bit: bool = True,
) -> BenchmarkStaticReport:
    """Run static checks on either a single Harbor task dir or a multi-task benchmark directory."""
    directory = directory.resolve()
    if (directory / "task.toml").is_file():
        report = check_task_static(
            directory,
            require_solution=require_solution,
            require_display_metadata=require_display_metadata,
            require_environment_recipe=require_environment_recipe,
            strict_exec_bit=strict_exec_bit,
        )
        return BenchmarkStaticReport(passed=report.passed, tasks=[report])

    task_dirs = sorted(
        p for p in directory.iterdir()
        if p.is_dir() and not p.name.startswith((".", "_"))
    )
    if not task_dirs:
        return BenchmarkStaticReport(
            passed=False,
            tasks=[],
            benchmark_errors=[f"{directory}: holds no tasks (no task.toml and no task subdirectories)"],
        )

    bench_errors: list[str] = []
    bench_warnings: list[str] = []
    metric_path = directory / "metric.py"
    if metric_path.is_file() and not metric_path.is_symlink():
        try:
            source = metric_path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            bench_errors.append(f"metric.py: not UTF-8 ({exc})")
        else:
            if not source.strip():
                bench_errors.append("metric.py: file is empty (omit metric.py when using default mean)")
            else:
                try:
                    ast.parse(source, filename="metric.py")
                except SyntaxError as exc:
                    bench_errors.append(f"metric.py: syntax error at line {exc.lineno}: {exc.msg}")

    reports = [
        check_task_static(
            tdir,
            require_solution=require_solution,
            require_display_metadata=require_display_metadata,
            require_environment_recipe=require_environment_recipe,
            strict_exec_bit=strict_exec_bit,
        )
        for tdir in task_dirs
    ]
    if len({evaluation_mode(task) for task in task_dirs}) > 1:
        bench_errors.append("A benchmark version cannot mix scored and arena tasks")
    if len(task_dirs) >= 2:
        dups = detect_duplicate_tasks(directory, [d.name for d in task_dirs])
        if dups:
            sample = ", ".join(f"{p['a']}~{p['b']} ({p['similarity']})" for p in dups[:6])
            bench_errors.append(f"Near-duplicate tasks detected ({len(dups)} pair(s)): {sample}")

    passed = not bench_errors and all(r.passed for r in reports)
    return BenchmarkStaticReport(
        passed=passed,
        tasks=reports,
        benchmark_errors=bench_errors,
        benchmark_warnings=bench_warnings,
    )
