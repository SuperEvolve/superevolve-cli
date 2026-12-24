"""Local Harbor benchmark static checker (`se benchmark check static`).

Runs offline in < 2 seconds with zero cloud cost, aligned 1:1 with AutoBench's Gate 1 static checks:
- Harbor task layout, UTF-8, task.toml schema, and required `[metadata].reward_type` ("binary" | "continuous")
- Resource limits (cpus / memory_mb / storage_mb bounds; GPU explicitly refused as unsupported)
- Timeout sanity (non-positive -> error; too short or > 7200s agent / > 3600s verifier -> warning only)
- Reward output conventions (`/logs/verifier/reward.txt` or `reward.json`, consistent with reward_type & metric.py)
- Image & environment hygiene (Volcengine CR/VCI + env-builder best practices: se-environment.json, OCI format,
  no Alpine/private registries/`# syntax=`/variable FROM; warnings for `:latest` and layer cache ordering)
- Harbor network declarations for the environment, agent, verifier and individual steps
- Shell script hygiene & permissions (shebang, LF, `bash -n`, no `set -x`, executable `+x` on test.sh / solve.sh)
- No Docker-in-Docker (forbids docker-compose, docker CLI/dockerd/docker.sock)
- Anti-leakage (tests/ hidden files & grading refs must not appear in instruction.md; no OOS/holdout in environment/)
- Benchmark-level near-duplicate detection and `metric.py` syntax validation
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
_CHUNK = 1024 * 1024

VALID_REWARD_TYPES = frozenset({"binary", "continuous"})
MIN_CPUS, MAX_CPUS = 0.25, 32.0
MIN_MEMORY_MB, MAX_MEMORY_MB = 256, 131072
MIN_STORAGE_MB, MAX_STORAGE_MB = 512, 102400

AGENT_TIMEOUT_MIN_WARN = 60.0
AGENT_TIMEOUT_MAX_WARN = 7200.0
VERIFIER_TIMEOUT_MIN_WARN = 15.0
VERIFIER_TIMEOUT_MAX_WARN = 3600.0
BUILD_TIMEOUT_MIN_WARN = 30.0
BUILD_TIMEOUT_MAX_WARN = 3600.0

_LANGUAGE_TAG_RE = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")
_ENV_REF_RE = re.compile(r"^[a-z][a-z0-9-]*@v[1-9][0-9]*$")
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
_COMPOSE_NAMES = frozenset({"docker-compose.yaml", "docker-compose.yml", "compose.yaml", "compose.yml"})
_XTRACE_RE = re.compile(r"^\s*(?:set\s+-[A-Za-z]*x|set\s+-o\s+xtrace)", re.MULTILINE)
_OOS_LEAK_RE = re.compile(
    r"(?:^|[/_-])(oos|out_of_sample|holdout|future_test|test_labels|ground_truth)(?:[._/-]|$)",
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
_REAL_GRADER_LOGIC_RE = re.compile(
    r"(?:\bif\b|\btest\b|\[\s|\bcase\b|python3?|node\b|jq\b|grep\b|awk\b|pytest\b|diff\b|cmp\b|curl\b|uvx?\b)"
)
_APP_OUTPUT_REF_RE = re.compile(
    r'(?:/app|\$APP_DIR|\$\{APP_DIR\}|app_dir\s*/\s*["\'])/?([A-Za-z0-9_./-]+\.(?:json|txt|md|csv|tsv|yaml|yml|xml|sql|py|html))'
)
_HEAVY_RUN_RE = re.compile(r"^\s*RUN\s+.*(?:apt-get|apt\s+install|pip3?\s+install|uv\s+pip|npm\s+install|pnpm\s+install|yarn\s+add)", re.IGNORECASE)
_COPY_LOCAL_RE = re.compile(r"^\s*(?:COPY|ADD)\s+", re.IGNORECASE)
_GPU_KEYS = frozenset({"gpus", "gpu", "gpu_count", "gpu_type", "gpu_types"})

MAX_METADATA_CJK_CHARS = 200
MAX_METADATA_WORDS = 150
_LATIN_LANGUAGES = frozenset(
    {"ca", "cs", "da", "de", "en", "es", "et", "eu", "fi", "fr", "gl", "hr", "hu", "id", "it",
     "lt", "lv", "ms", "nb", "nl", "nn", "no", "pl", "pt", "ro", "sk", "sl", "sv", "tl", "tr", "vi"}
)


def _is_cjk(ch: str) -> bool:
    cp = ord(ch)
    return (0x3400 <= cp <= 0x4DBF or 0x4E00 <= cp <= 0x9FFF or 0xF900 <= cp <= 0xFAFF
            or 0x3040 <= cp <= 0x30FF or 0x1100 <= cp <= 0x11FF or 0x3130 <= cp <= 0x318F
            or 0xAC00 <= cp <= 0xD7AF)


def _is_han(ch: str) -> bool:
    cp = ord(ch)
    return 0x3400 <= cp <= 0x4DBF or 0x4E00 <= cp <= 0x9FFF or 0xF900 <= cp <= 0xFAFF


def _is_latin(ch: str) -> bool:
    return ch.isalpha() and "LATIN" in unicodedata.name(ch, "")


def _text_matches_language(text: str, language: str) -> bool:
    if not any(ch.isalpha() for ch in text):
        return True
    primary = language.lower().split("-", 1)[0]
    if primary == "zh":
        return any(_is_han(ch) for ch in text)
    if primary in _LATIN_LANGUAGES:
        return any(_is_latin(ch) for ch in text) and not any(_is_cjk(ch) for ch in text)
    return True


def _positive(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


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


def _check_templates(value: object, path: str, errors: list[str]) -> None:
    if isinstance(value, dict):
        for key, entry in value.items():
            _check_templates(entry, f"{path}.{key}" if path else key, errors)
    elif isinstance(value, list):
        for idx, entry in enumerate(value):
            _check_templates(entry, f"{path}[{idx}]", errors)
    elif isinstance(value, str):
        match = re.fullmatch(r"(?:steps\[\d+\]\.)?verifier\.env\.([A-Z_]+)", path)
        if match and match[1] in _MANAGED_VERIFIER_KEYS:
            if value != "${" + match[1] + "}":
                errors.append(f"{path}: managed verifier fields require matching placeholders")
        elif "${" in value:
            errors.append(f"{path}: unsupported environment reference")


def _validate_image_ref(image: str, source: str, errors: list[str], warnings: list[str]) -> None:
    ref = image.strip()
    if not ref or ".." in ref or not _IMAGE_RE.fullmatch(ref):
        errors.append(f"{source}: invalid OCI image reference {image!r}")
        return
    if "alpine" in ref.lower():
        errors.append(f"{source}: Alpine (musl) base image {ref!r} is not supported; use Debian or Ubuntu")
    if _PRIVATE_REGISTRY_RE.match(ref):
        errors.append(f"{source}: local/private registry image {ref!r} is unreachable from cloud builders")
    # Warn on mutable :latest or missing tag/digest
    if "@sha256:" not in ref:
        last_segment = ref.rsplit("/", 1)[-1]
        if ":" not in last_segment or last_segment.endswith(":latest"):
            warnings.append(
                f"{source}: image {ref!r} uses ':latest' or omits a tag; pin a specific version or @sha256: digest for Volcengine CR/VCI cache reproducibility"
            )


def _check_dockerfile(dockerfile: Path, errors: list[str], warnings: list[str]) -> None:
    text = dockerfile.read_bytes()[:_CHUNK].decode("utf-8", errors="replace")
    lines = text.splitlines()
    saw_from = False
    saw_copy_before_heavy_run = False
    saw_copy = False
    for lineno, raw in enumerate(lines, 1):
        stripped = raw.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            if re.match(r"^#\s*syntax\s*=", stripped, re.IGNORECASE):
                errors.append(
                    f"environment/Dockerfile:{lineno}: '# syntax=' directive is not supported by env-builder"
                )
            continue
        upper = stripped.upper()
        if upper.startswith("FROM "):
            saw_from = True
            tokens = stripped.split()
            # Handle optional flags like --platform=...
            img = next((tok for tok in tokens[1:] if not tok.startswith("--")), "")
            if "$" in img:
                errors.append(
                    f"environment/Dockerfile:{lineno}: variable FROM {img!r} is not supported by env-builder"
                )
            elif img.lower() != "scratch":
                _validate_image_ref(img, f"environment/Dockerfile:{lineno}", errors, warnings)
        elif _COPY_LOCAL_RE.match(stripped):
            saw_copy = True
        elif _HEAVY_RUN_RE.match(stripped) and saw_copy:
            saw_copy_before_heavy_run = True
        if _DIND_RE.search(stripped):
            errors.append(
                f"environment/Dockerfile:{lineno}: Docker-in-Docker (docker CLI/dockerd/docker.sock) is not supported"
            )
    if not saw_from:
        errors.append("environment/Dockerfile: missing FROM instruction")
    if saw_copy_before_heavy_run:
        warnings.append(
            "environment/Dockerfile: COPY/ADD appears before heavy RUN package install; move stable RUN dependency layers first to maximize env-builder/VCI cache reuse"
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


def _check_network(table: dict[str, Any], path: str, errors: list[str]) -> None:
    """Validate syntax offline. The service resolves phase permissions and relay access."""
    if "network" in table:
        errors.append(f"task.toml {path}.network is unsupported. Use network_mode instead.")
    if "allow_internet" in table and (
        table["allow_internet"] is not True or "network_mode" in table or "allowed_hosts" in table
    ):
        errors.append(f"task.toml {path}.allow_internet is deprecated. Use network_mode instead.")
    mode = table.get("network_mode")
    if "network_mode" in table and mode not in ("public", "no-network", "allowlist"):
        errors.append(f"task.toml {path}.network_mode must be 'public', 'no-network' or 'allowlist'")
    if "allowed_hosts" in table:
        hosts = table["allowed_hosts"]
        if mode != "allowlist":
            errors.append(f"task.toml {path}.allowed_hosts requires network_mode = 'allowlist'")
        elif not isinstance(hosts, list) or not all(_valid_host(host) for host in hosts):
            errors.append(f"task.toml {path}.allowed_hosts must be a list of hostnames or IPv4 addresses")


def _check_config(config: dict[str, Any], errors: list[str], warnings: list[str]) -> str | None:
    meta = config.get("metadata")
    reward_type: str | None = None
    if not isinstance(meta, dict):
        errors.append("task.toml [metadata] table is required (must include reward_type = 'binary' | 'continuous')")
    else:
        raw_rt = meta.get("reward_type")
        if not isinstance(raw_rt, str) or raw_rt.strip() not in VALID_REWARD_TYPES:
            errors.append(
                "task.toml [metadata].reward_type is required and must be 'binary' or 'continuous'"
            )
        else:
            reward_type = raw_rt.strip()
        lang_raw = meta.get("language")
        language: str | None = None
        if lang_raw is not None:
            if not isinstance(lang_raw, str) or not _LANGUAGE_TAG_RE.fullmatch(lang_raw.strip()):
                errors.append("task.toml [metadata].language must be a valid BCP 47 tag (e.g. 'zh', 'en')")
            else:
                language = lang_raw.strip()
        for field_name in ("summary", "task_description", "scoring_criteria"):
            val = meta.get(field_name)
            if isinstance(val, str) and val.strip():
                t = val.strip()
                cjk = sum(1 for ch in t if _is_cjk(ch))
                non_cjk = "".join(" " if _is_cjk(ch) else ch for ch in t)
                words = len([tok for tok in non_cjk.split() if any(ch.isalnum() for ch in tok)])
                if cjk > MAX_METADATA_CJK_CHARS or words > MAX_METADATA_WORDS:
                    errors.append(
                        f"task.toml [metadata].{field_name} exceeds display length limit (max {MAX_METADATA_CJK_CHARS} CJK chars or {MAX_METADATA_WORDS} words)"
                    )
                if language and not _text_matches_language(t, language):
                    errors.append(
                        f"task.toml [metadata].{field_name} does not match [metadata].language={language!r}"
                    )

    _check_templates(config, "", errors)

    # Phase declarations occur both at the top level and inside steps.
    steps = config.get("steps") if isinstance(config.get("steps"), list) else []
    owners = [("", config), *((f"steps[{i}].", s) for i, s in enumerate(steps) if isinstance(s, dict))]
    for prefix, owner in owners:
        for section, lo, hi in (
            ("agent", AGENT_TIMEOUT_MIN_WARN, AGENT_TIMEOUT_MAX_WARN),
            ("verifier", VERIFIER_TIMEOUT_MIN_WARN, VERIFIER_TIMEOUT_MAX_WARN),
        ):
            table = owner.get(section)
            if not isinstance(table, dict):
                continue
            _check_network(table, prefix + section, errors)
            if section == "verifier" and isinstance(table.get("environment"), dict):
                _check_network(table["environment"], prefix + "verifier.environment", errors)
            if "timeout_sec" in table:
                val = table["timeout_sec"]
                if not _positive(val):
                    errors.append(f"task.toml {prefix}{section}.timeout_sec must be a positive number")
                else:
                    if float(val) < lo:
                        warnings.append(
                            f"task.toml {prefix}{section}.timeout_sec ({val}s) is shorter than {int(lo)}s and may cause premature timeouts"
                        )
                    elif float(val) > hi:
                        warnings.append(
                            f"task.toml {prefix}{section}.timeout_sec ({val}s) exceeds {int(hi)}s; confirm this long timeout is intentional"
                        )

    # Resources, GPU, network, docker_image
    env = config.get("environment")
    if isinstance(env, dict):
        for gkey in _GPU_KEYS:
            if gkey in env:
                gval = env[gkey]
                has_gpu = (isinstance(gval, bool) and gval) or (
                    isinstance(gval, (int, float)) and not isinstance(gval, bool) and gval > 0
                ) or (isinstance(gval, str) and bool(gval.strip())) or (isinstance(gval, list) and bool(gval))
                if has_gpu:
                    errors.append(
                        f"task.toml environment.{gkey}: GPU resources are not supported on SuperEvolve sandboxes"
                    )
        if "cpus" in env:
            v = env["cpus"]
            if not _positive(v):
                errors.append("task.toml environment.cpus must be a positive number")
            elif float(v) < MIN_CPUS or float(v) > MAX_CPUS:
                errors.append(f"task.toml environment.cpus ({v}) must be between {MIN_CPUS} and {MAX_CPUS}")
        if "memory_mb" in env:
            v = env["memory_mb"]
            if not _positive(v):
                errors.append("task.toml environment.memory_mb must be a positive number")
            elif float(v) < MIN_MEMORY_MB or float(v) > MAX_MEMORY_MB:
                errors.append(
                    f"task.toml environment.memory_mb ({v}) must be between {MIN_MEMORY_MB} and {MAX_MEMORY_MB}"
                )
        if "storage_mb" in env:
            v = env["storage_mb"]
            if not _positive(v):
                errors.append("task.toml environment.storage_mb must be a positive number")
            elif float(v) < MIN_STORAGE_MB or float(v) > MAX_STORAGE_MB:
                errors.append(
                    f"task.toml environment.storage_mb ({v}) must be between {MIN_STORAGE_MB} and {MAX_STORAGE_MB}"
                )
        if "build_timeout_sec" in env:
            v = env["build_timeout_sec"]
            if not _positive(v):
                errors.append("task.toml environment.build_timeout_sec must be a positive number")
            elif float(v) < BUILD_TIMEOUT_MIN_WARN:
                warnings.append(
                    f"task.toml environment.build_timeout_sec ({v}s) is shorter than {int(BUILD_TIMEOUT_MIN_WARN)}s"
                )
            elif float(v) > BUILD_TIMEOUT_MAX_WARN:
                warnings.append(
                    f"task.toml environment.build_timeout_sec ({v}s) exceeds {int(BUILD_TIMEOUT_MAX_WARN)}s"
                )
        _check_network(env, "environment", errors)

        image = env.get("docker_image")
        if image is not None:
            if not isinstance(image, str):
                errors.append("task.toml environment.docker_image must be a string")
            else:
                _validate_image_ref(image, "task.toml environment.docker_image", errors, warnings)

    return reward_type


def check_task_static(task_dir: Path, *, require_solution: bool = False) -> TaskStaticReport:
    """Run all local static checks on a single Harbor task directory."""
    errors: list[str] = []
    warnings: list[str] = []
    reward_type: str | None = None
    config: dict[str, Any] = {}

    toml_path = task_dir / "task.toml"
    if not toml_path.is_file() or toml_path.is_symlink():
        errors.append("Missing required file: task.toml")
    else:
        size = toml_path.stat().st_size
        if size == 0:
            errors.append("task.toml is empty")
        elif size > MAX_TASK_TOML_BYTES:
            errors.append(f"task.toml exceeds {MAX_TASK_TOML_BYTES} bytes ({size} bytes)")
        else:
            try:
                config = tomllib.loads(toml_path.read_bytes().decode("utf-8"))
            except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
                errors.append(f"task.toml parse error: {exc}")
            else:
                reward_type = _check_config(config, errors, warnings)

    # Required files & step layout
    required = ["task.toml"]
    if require_solution:
        required.append("solution/solve.sh")
    steps = config.get("steps")
    if not steps:
        required.extend(["instruction.md", "tests/test.sh"])
    elif not isinstance(steps, list):
        errors.append("task.toml steps must be an array")
    else:
        for step in steps:
            name = step.get("name") if isinstance(step, dict) else None
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name):
                errors.append("task.toml contains invalid step name")
                continue
            required.append(f"steps/{name}/instruction.md")
            grader = f"steps/{name}/tests/test.sh"
            if not (task_dir / grader).is_file() and (task_dir / "tests/test.sh").is_file():
                grader = "tests/test.sh"
            if grader not in required:
                required.append(grader)

    # Environment image / se-environment.json / Dockerfile checks
    env_cfg = config.get("environment") if isinstance(config.get("environment"), dict) else {}
    docker_image = env_cfg.get("docker_image") if isinstance(env_cfg, dict) else None
    env_marker = task_dir / "environment/se-environment.json"
    dockerfile = task_dir / "environment/Dockerfile"
    if env_marker.is_file() and not env_marker.is_symlink():
        if docker_image is not None or dockerfile.exists():
            errors.append("environment/se-environment.json conflicts with docker_image or environment/Dockerfile")
        try:
            marker_val = json.loads(env_marker.read_bytes()) if env_marker.stat().st_size <= 1024 else None
        except (ValueError, UnicodeError):
            marker_val = None
        if (
            not isinstance(marker_val, dict)
            or set(marker_val) != {"ref"}
            or not isinstance(marker_val["ref"], str)
            or not _ENV_REF_RE.fullmatch(marker_val["ref"])
        ):
            errors.append("environment/se-environment.json must contain only {'ref': '<name>@v<N>'}")
    elif dockerfile.is_file() and not dockerfile.is_symlink():
        if docker_image is not None:
            errors.append("environment/Dockerfile conflicts with task.toml [environment].docker_image")
        _check_dockerfile(dockerfile, errors, warnings)

    # Compose files forbidden anywhere in task
    for path in sorted(task_dir.rglob("*")):
        if path.name in _COMPOSE_NAMES:
            errors.append(f"{path.relative_to(task_dir).as_posix()}: docker-compose is not supported")

    # Check required files presence, encoding, shell syntax, permissions
    solve_sh = task_dir / "solution/solve.sh"
    if not require_solution and not solve_sh.exists():
        warnings.append("solution/solve.sh is missing: only NOP will run during sandbox check (oracle skipped)")

    scripts_to_check = [name for name in required if name.endswith(".sh")]
    if solve_sh.is_file() and not solve_sh.is_symlink() and "solution/solve.sh" not in scripts_to_check:
        scripts_to_check.append("solution/solve.sh")

    for name in required:
        if name == "task.toml":
            continue
        p = task_dir / name
        if not p.is_file() or p.is_symlink():
            errors.append(f"Missing required file: {name}")
            continue
        facts = _read_facts(p)
        if facts.blank:
            errors.append(f"Empty required file: {name}")
        elif name.endswith("instruction.md") and facts.not_utf8 is not None:
            errors.append(f"{name}: not valid UTF-8 ({facts.not_utf8})")

    for name in scripts_to_check:
        p = task_dir / name
        if not p.is_file() or p.is_symlink():
            continue
        facts = _read_facts(p)
        if facts.blank:
            continue
        text = p.read_bytes()[:_CHUNK].decode("utf-8", errors="replace")
        if not text.startswith("#!"):
            errors.append(f"{name}: missing shebang (e.g. #!/usr/bin/env bash)")
        if facts.has_cr:
            errors.append(f"{name}: contains CRLF (\\r\\n); save with LF line endings")
        if "../environment" in text:
            errors.append(f"{name}: references ../environment; environment/ files are delivered under /app")
        mode = p.stat().st_mode
        if not (mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)):
            errors.append(f"{name}: missing executable permission (+x); run chmod +x {name}")
        if name.endswith("tests/test.sh") and _XTRACE_RE.search(text):
            errors.append(f"{name}: uses set -x / xtrace which leaks grading expectations")
        if name == "solution/solve.sh" and "/logs/verifier" in text:
            errors.append(f"{name}: references /logs/verifier; oracle must solve, never write rewards")
        if _DIND_RE.search(text):
            errors.append(f"{name}: Docker-in-Docker (docker CLI/dockerd/docker.sock) is not supported")
        proc = subprocess.run(["bash", "-n", name], cwd=task_dir, capture_output=True, timeout=10, check=False)
        if proc.returncode:
            stderr = proc.stderr.decode("utf-8", errors="replace").strip()
            errors.append(f"{name}: bash syntax error: {stderr}")

    # Reward convention & DinD scan across tests/ and environment/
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
            if tf.suffix in (".sh", ".py", ".js", ".ts", ".rb", ".pl", ""):
                txt = tf.read_bytes()[:_CHUNK].decode("utf-8", errors="replace")
                tests_combined_text += "\n" + txt
                if tf.name != "test.sh" and _DIND_RE.search(txt):
                    errors.append(f"tests/{rel_t}: Docker-in-Docker is not supported")

    test_sh = task_dir / "tests/test.sh"
    if test_sh.is_file() and not test_sh.is_symlink():
        test_sh_text = test_sh.read_bytes()[:_CHUNK].decode("utf-8", errors="replace")
        if not _REWARD_WRITE_RE.search(tests_combined_text):
            errors.append("tests/test.sh (and tests/ scripts) must write /logs/verifier/reward.txt or /logs/verifier/reward.json")
        if "/logs/verifier" in test_sh_text and "mkdir" not in tests_combined_text and "makedirs" not in tests_combined_text:
            warnings.append("tests/test.sh writes under /logs/verifier without creating the directory (add mkdir -p /logs/verifier)")
        if reward_type == "binary" and _FRACTIONAL_REWARD_ECHO_RE.search(test_sh_text):
            warnings.append("task.toml [metadata].reward_type is 'binary', but tests/test.sh writes a fractional reward to reward.txt")
        if ("reward.txt" in test_sh_text or "reward.json" in test_sh_text) and not _REAL_GRADER_LOGIC_RE.search(test_sh_text):
            warnings.append("false_pass:trivial_unconditional_grader (tests/test.sh writes a reward without verification logic)")

    # Environment OOS leakage & DinD scan
    env_dir = task_dir / "environment"
    env_names: set[str] = set()
    if env_dir.is_dir():
        for ef in sorted(env_dir.rglob("*")):
            if not ef.is_file() or ef.is_symlink():
                continue
            rel_e = ef.relative_to(env_dir).as_posix()
            env_names.add(ef.name.lower())
            if _OOS_LEAK_RE.search(rel_e):
                errors.append(
                    f"environment/{rel_e}: oos_data_leakage (out-of-sample/holdout/ground-truth data must live in tests/, never environment/)"
                )
            if ef.suffix in (".sh", ".py") and _DIND_RE.search(ef.read_bytes()[:_CHUNK].decode("utf-8", errors="replace")):
                errors.append(f"environment/{rel_e}: Docker-in-Docker is not supported")

    # Instruction anti-leakage (tests/ hidden paths/files & grading refs) + hidden output warning
    instr_paths = [task_dir / name for name in required if name.endswith("instruction.md")]
    for instr_path in instr_paths:
        if not instr_path.is_file() or instr_path.is_symlink():
            continue
        rel_instr = instr_path.relative_to(task_dir).as_posix()
        instr_text = instr_path.read_bytes()[:_CHUNK].decode("utf-8", errors="replace")
        leaked = [ref for ref in ("/logs/verifier", "solution/solve.sh", "tests/test.sh", "/tests/") if ref in instr_text]
        for hidden in hidden_test_names:
            base = Path(hidden).name
            # Flag explicit reference to hidden test files inside tests/ (ignore very short generic names)
            if len(base) >= 5 and (f"tests/{hidden}" in instr_text or f"/tests/{hidden}" in instr_text or (base not in env_names and re.search(rf"(?<![A-Za-z0-9_.-]){re.escape(base)}(?![A-Za-z0-9_.-])", instr_text))):
                leaked.append(f"tests/{hidden}")
        if leaked:
            errors.append(f"{rel_instr}: leaks test/grading files ({', '.join(sorted(set(leaked)))})")
        if test_sh.is_file() and not test_sh.is_symlink():
            instr_lower = instr_text.lower()
            test_sh_text = test_sh.read_bytes()[:_CHUNK].decode("utf-8", errors="replace")
            for rel_out in sorted(set(_APP_OUTPUT_REF_RE.findall(test_sh_text))):
                base_l = Path(rel_out).name.lower()
                if (
                    base_l in env_names
                    or base_l.startswith(("case", "input", "data", "config", "meta", "fixture", "sample", "se-response"))
                    or "uploads/" in rel_out
                    or "materials/" in rel_out
                ):
                    continue
                if base_l not in instr_lower and rel_out.lower() not in instr_lower:
                    warnings.append(
                        f"false_fail:hidden_output_path ({rel_out} checked in tests/test.sh but not named in {rel_instr})"
                    )

    return TaskStaticReport(
        task_id=task_dir.name,
        passed=not errors,
        reward_type=reward_type,
        errors=errors,
        warnings=warnings,
    )


def _char_shingles(text: str, k: int = 4) -> set[str]:
    cleaned = re.sub(r"\s+", "", text.lower())
    cleaned = re.sub(r"[0-9]+", "#", cleaned)
    if len(cleaned) < k:
        return {cleaned} if cleaned else set()
    return {cleaned[i : i + k] for i in range(len(cleaned) - k + 1)}


def _detect_duplicates(task_dirs: list[Path], threshold: float = 0.80, min_chars: int = 80) -> list[dict[str, Any]]:
    entries: list[tuple[str, set[str]]] = []
    for tdir in sorted(task_dirs, key=lambda p: p.name):
        summary = ""
        tp = tdir / "task.toml"
        if tp.is_file():
            try:
                metadata = tomllib.loads(tp.read_bytes().decode("utf-8")).get("metadata")
            except (UnicodeDecodeError, tomllib.TOMLDecodeError):
                # check_task_static already reports the parse error on this task.
                metadata = None
            if isinstance(metadata, dict):
                summary = str(metadata.get("summary") or "")
        ip = tdir / "instruction.md"
        instr = ip.read_text(encoding="utf-8", errors="replace") if ip.is_file() else ""
        combined = f"{summary}\n{instr}".strip()
        if len(re.sub(r"\s+", "", combined)) < min_chars:
            continue
        entries.append((tdir.name, _char_shingles(combined)))
    pairs: list[dict[str, Any]] = []
    for i in range(len(entries)):
        ta, sa = entries[i]
        for j in range(i + 1, len(entries)):
            tb, sb = entries[j]
            union = len(sa | sb)
            if union and (sim := len(sa & sb) / union) >= threshold:
                pairs.append({"a": ta, "b": tb, "similarity": round(sim, 4)})
    return pairs


def check_benchmark_static(directory: Path, *, require_solution: bool = False) -> BenchmarkStaticReport:
    """Run local static checks on a single task dir or a multi-task benchmark directory."""
    if (directory / "task.toml").is_file():
        task_dirs = [directory]
        bench_root = directory.parent
    else:
        task_dirs = sorted(
            p for p in directory.iterdir()
            if p.is_dir() and not p.name.startswith((".", "_"))
        )
        bench_root = directory

    task_reports = [check_task_static(tdir, require_solution=require_solution) for tdir in task_dirs]
    bench_errors: list[str] = []
    bench_warnings: list[str] = []

    if not task_dirs:
        bench_errors.append(f"{directory}: holds no tasks (no task.toml and no task subdirectories)")

    metric_path = bench_root / "metric.py"
    if task_dirs != [directory] and metric_path.is_file() and not metric_path.is_symlink():
        try:
            src = metric_path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            bench_errors.append(f"metric.py: not valid UTF-8 ({exc})")
        else:
            if not src.strip():
                bench_errors.append("metric.py: file is empty")
            else:
                try:
                    ast.parse(src, filename="metric.py")
                except SyntaxError as exc:
                    bench_errors.append(f"metric.py: syntax error at line {exc.lineno}: {exc.msg}")

    if len(task_dirs) >= 2:
        dups = _detect_duplicates(task_dirs)
        if dups:
            sample = ", ".join(f"{p['a']}~{p['b']} ({p['similarity']})" for p in dups[:6])
            bench_errors.append(
                f"Near-duplicate tasks detected ({len(dups)} pair(s)): {sample}"
            )

    passed = not bench_errors and all(r.passed for r in task_reports)
    return BenchmarkStaticReport(
        passed=passed,
        tasks=task_reports,
        benchmark_errors=bench_errors,
        benchmark_warnings=bench_warnings,
    )
