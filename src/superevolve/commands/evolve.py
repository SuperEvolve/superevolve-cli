"""se evolve start|status|cancel|versions|list|activate|feedback|comments: evolution on Molt.

An evolution tries changes on `train` and scores versions on `dev`; `test` is held out for
acceptance. A scenario (an "evolution project" in the console) is an agent's files plus the benchmark it
evolves on; `se evolve start` creates one the way the console does when none of that name and
benchmark exists, then starts an evolve-run on it. `se evolve activate` switches the version in use
back to one an approved acceptance names (a rollback); it takes what approving takes (se evolve accept)."""

from __future__ import annotations

import argparse
import re
import shlex
from pathlib import Path
from typing import Any

from superevolve_sdk import ApiError, Client, models
from superevolve_sdk.waiting import read_until

from .. import text
from ..context import Context
from ..errors import FAILED, REFUSED, CliError, invalid_input, usage, while_waiting
from ..i18n import _, ngettext
from ..output import Result, Table
from ..side_panel import progress_link
from . import positive
from .accept import key_refused
from .accept import register as register_acceptance
from .delegate import post_once
from .runs import DRIVERS, check_judge, driver_help, local_harness

# The splits an evolution needs, and the one it must hold out (StartEvolutionRunRequest).
EVOLVE_SPLITS = ("train", "dev", "test")
HELD_OUT = "test"
# Built-in metrics and custom reward keys share the same objective list.
OBJECTIVE_METRICS = (
    "score",
    "model_credits",
    "tool_credits",
    "total_credits",
    "total_tokens",
    "input_tokens",
    "uncached_input_tokens",
    "output_tokens",
    "duration_sec",
    "first_response_sec",
)
EFFORTS = ("fast", "balanced", "deep")
EFFORT_BUDGETS: dict[str, tuple[int, int]] = {
    "fast": (4, 50),
    "balanced": (10, 100),
    "deep": (30, 300),
}
DEFAULT_MAX_PROPOSALS = 10
DEFAULT_MAX_TRIALS = 100


def effort_labels() -> dict[str, str]:
    return {"fast": _("light tweaks"), "balanced": _("standard evolution"), "deep": _("deep exploration")}


# The console's first files of a scenario.
SEED_MANIFEST = "name: seed\ndsh_bundles: []\n"


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    evolve = subcommands.add_parser("evolve", parents=[common], help=_("evolve an agent: try changes on train, score each version on dev")).add_subparsers(dest="action", metavar=_("<action>"), required=True)
    register_acceptance(evolve, common)
    start = evolve.add_parser("start", parents=[common], help=_("start an evolve run (creating the scenario first when there is none)"))
    start.add_argument("--request-id", help=_("the id to reuse when retrying the same request, even from another device"))
    start.add_argument("--agent", help=_("an agent saved in the workspace: NAME (its latest version) or NAME@vN, e.g. support@v2 (se agent list)"))
    start.add_argument("--benchmark", help=_("the benchmark: one with train/dev/test, or one with train only"))
    start.add_argument("--driver", choices=DRIVERS, help=_("the driver of a new scenario; by default it is read from the agent itself (dsh when only a prompt is given). {drivers}").format(drivers=driver_help()))
    start.add_argument("--model", help=_("the starting model, or for an existing scenario, which of its allowed models this run starts from"))
    start.add_argument("--judge-model", metavar="PROVIDER/MODEL", help=_("platform model from se models, fixed for the new scenario including acceptance"))
    start.add_argument("--runtime", help=_("the runtime; defaults to the benchmark's or the platform catalog's"))
    start.add_argument("--allowed-models", help=_("model ids to optimize across, comma-separated; must include the starting model"))
    start.add_argument("--agent-dir", help=_("start from the UTF-8 agent files and scripts in this directory"))
    start.add_argument("--entrypoint", help=_("the path of a custom ACP adapter, relative to the starting directory"))
    start.add_argument("--name", help=_("the scenario's name; when a scenario of this name on this benchmark exists, the run starts on it"))
    start.add_argument("--prompt-file", help=_("the agent's starting prompt for a new scenario (prompts/main.md)"))
    start.add_argument("--objectives", help=_(
        "objectives in priority order, e.g. score,duration_sec. Use metrics.<key> only for custom metric.py output. "
        "the built-in metrics are {metrics}").format(metrics=", ".join(OBJECTIVE_METRICS)))
    start.add_argument("--scenario", help=_("the id of an existing scenario, in place of --benchmark and --name"))
    start.add_argument("--effort", required=False, default=None, choices=EFFORTS, help=_(
        "optional legacy preset (fast 4/50, balanced 10/100, deep 30/300); prefer explicit --max-proposals/--max-trials/--max-nodes/--max-depth/--concurrency"))
    start.add_argument("--max-proposals", type=positive, default=None, help=_("maximum candidate proposals certified on dev (default 10 when --effort is omitted)"))
    start.add_argument("--max-trials", type=positive, default=None, help=_(
        "maximum train trials sent for evaluation (cached (bundle, task) pairs cost 0; default 100 when --effort is omitted)"))
    start.add_argument("--max-nodes", type=positive, default=None, help=_("maximum search-tree nodes to explore across the run"))
    start.add_argument("--max-depth", type=positive, default=None, help=_("maximum search-tree depth from the starting snapshot"))
    start.add_argument("--concurrency", type=positive, default=None, help=_("maximum concurrent async branch executors (1–16)"))
    start.add_argument("--objective", help=_("what to improve this time; by default the evolve engine decides"))
    start.add_argument("--dry-run", action="store_true", help=_("print the resolved budget and search-tree hyperparameters without starting a paid run"))
    start.add_argument("--wait", action="store_true", help=_("wait until the evolve run ends; by default, return once it is started"))
    start.set_defaults(handler=start_command)
    download = evolve.add_parser("download", parents=[common], help=_("download a committed snapshot's component package directly (no approval gate required)"))
    download.add_argument("scenario_id")
    download.add_argument("--snapshot", required=True, help=_("the snapshot id to download (se evolve versions lists them)"))
    download.add_argument("-o", "--output", required=True, help=_("destination file path for the .tar.gz bundle"))
    download.set_defaults(handler=download_command)
    status = evolve.add_parser("status", parents=[common], help=_("show an evolve run's state and progress"))
    status.add_argument("run_id")
    status.add_argument("--watch", action="store_true", help=_("keep refreshing until it ends; exits 1 when it fails or is cancelled"))
    status.set_defaults(handler=status_command)
    cancel = evolve.add_parser("cancel", parents=[common], help=_("cancel an evolve run"))
    cancel.add_argument("run_id")
    cancel.set_defaults(handler=cancel_command)
    versions = evolve.add_parser("versions", parents=[common], help=_(
        "list a scenario's versions (the benchmark version whose dev split scored each, metrics, Pareto front, the active and the latest)"))
    versions.add_argument("scenario_id")
    versions.set_defaults(handler=versions_command)
    listing = evolve.add_parser("list", parents=[common], help=_("list the scenarios in your account"))
    listing.set_defaults(handler=list_command)
    activate = evolve.add_parser("activate", parents=[common], help=_(
        "switch back to a version (a rollback): an approved new version, or the one an approval replaced; needs permission to approve versions"))
    activate.add_argument("scenario_id")
    activate.add_argument("--snapshot", required=True, help=_("the version to switch to (se evolve versions lists them)"))
    activate.set_defaults(handler=activate_command)
    feedback = evolve.add_parser("feedback", parents=[common], help=_(
        "send feedback or guidance to a scenario while it evolves (optionally anchored on a version, or interrupting the current step); se evolve comments lists it"))
    feedback.add_argument("scenario_id")
    feedback.add_argument("message", help=_("specific guidance or a constraint for the evolution agent"))
    feedback.add_argument("--anchor", help=_("optional anchor: a snapshot or candidate change id to branch the evolution from"))
    feedback.add_argument("--persistent", action="store_true", help=_("keep it as a standing constraint for every later step (by default it applies once)"))
    feedback.add_argument("--interrupt", action="store_true", help=_("if a step is running, cancel its train evaluation now and apply this guidance in the next step"))
    feedback.set_defaults(handler=feedback_command)
    comments = evolve.add_parser("comments", parents=[common], help=_("list the feedback sent to a scenario and whether it has been applied"))
    comments.add_argument("scenario_id")
    comments.set_defaults(handler=comments_command)


def _parse_objectives(raw: str | None) -> list[str] | None:
    if raw is None:
        return None
    items = [part.strip() for part in raw.split(",") if part.strip()]
    if not items:
        raise usage(_("--objectives needs at least one metric"))
    if "cost_usd" in items:
        raise usage(_("use model_credits for each task's model credits"))
    if len(items) > 6 or len(set(items)) != len(items) or any(not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", item) for item in items):
        raise usage(_("--objectives takes 1 to 6 different metrics, each starting with a letter and at most 64 characters long"))
    return items


def _seed_files(directory: Path) -> dict[str, str]:
    if not directory.is_dir():
        raise invalid_input(_("--agent-dir needs a directory"))
    files: dict[str, str] = {}
    for path in directory.walk(on_error=_read_failed):
        root, folders, names = path
        folders[:] = sorted(set(folders) - {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".mypy_cache"})
        for name in names:
            source = root / name
            relative = source.relative_to(directory).as_posix()
            if source.is_symlink() or not source.is_file() or name == ".env" or name.startswith(".env."):
                raise invalid_input(_("remove links, files that are not regular files, and environment credential files from the starting directory ({path})").format(path=relative))
            try:
                files[relative] = source.read_bytes().decode("utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                raise invalid_input(_("cannot read {path} as UTF-8 text").format(path=relative)) from exc
    if not files:
        raise invalid_input(_("the starting directory has no agent files or scripts"))
    return files


def _read_failed(error: OSError) -> None:
    raise invalid_input(_("cannot read the starting directory")) from error


def _prompt_files(driver: str, prompt: str) -> dict[str, str]:
    content = prompt if prompt.endswith("\n") else f"{prompt}\n"
    if driver == "dsh":
        return {"manifest.yaml": SEED_MANIFEST, "prompts/main.md": content}
    if driver == "custom":
        raise usage(_("the custom driver needs --agent-dir and --entrypoint"))
    if driver == "claude":
        return {"CLAUDE.md": content}
    files = {"AGENTS.md": content}
    if driver == "opencode":
        files["opencode.json"] = "{}\n"
    return files


def _resolve_model(catalog: models.ListModelsResponse200, choice: str | None) -> str:
    if choice and choice.startswith("bridge/"):
        return choice
    if choice is None:
        selected = [m for m in catalog.models if m.is_default]
    else:
        selected = [m for m in catalog.models if m.id == choice or ("/" not in choice and m.model == choice)]
    if len(selected) != 1:
        raise CliError("model_unavailable", _("choose a model id from se models that names exactly one model"), REFUSED)
    return selected[0].id


def fit_problem(benchmark: models.Benchmark) -> CliError | None:
    """What keeps a benchmark from being evolved on, with the corresponding code."""
    counts = benchmark.splits.additional_properties
    if {s for s, item in counts.items() if item.count > 0} == {"train"} and not benchmark.holdout:
        return None
    missing = [split for split in EVOLVE_SPLITS if split not in counts or counts[split].count == 0]
    if missing:
        message = ngettext("benchmark {name} has no {splits} split, or no tasks in it; an evolution needs tasks in each of train, dev and test",
                           "benchmark {name} has no {splits} splits, or no tasks in them; an evolution needs tasks in each of train, dev and test", len(missing))
        return CliError("splits_missing", message.format(name=benchmark.name, splits=_(", ").join(missing)), REFUSED)
    if list(benchmark.holdout) != [HELD_OUT]:
        held_out = _(", ").join(benchmark.holdout) or _("no split")
        return CliError("holdout_mismatch", _("benchmark {name} holds out {splits}; an evolution needs {split} held out and nothing else").format(
            name=benchmark.name, splits=held_out, split=HELD_OUT), REFUSED)
    return None


def phases() -> dict[str, str]:
    """What molt's phases are called, word for word as the console says them."""
    return {"queued": _("waiting to start"), "certifying_baseline": _("scoring the starting version on this run's benchmark version"),
            "mutating": _("proposing changes"), "evaluating_train": _("trying changes on train"), "certifying_dev": _("validating changes")}


GOING_ON = ("pending", "running", "paused")


def run_lines(run: models.EvolutionRun) -> list[str]:
    """A run in the console's own words (the console tests the same cases): the sentence of the overview and the
    assistant's bottom line, then the line under the progress on the console's card.

    One that goes on: proposals P / M, P the proposals validated so far, what it is doing, and once a step has started
    the train trials sent so far against max_trials (those still running included). molt queues a step that
    failed to try it again with Retrying in progress.message. One that ended: the proposals it validated and the
    train trials it sent in all; a completed run that did not use all its proposals either reached its train-trial
    limit or converged early."""
    budget, spent, progress = run.budget, run.spent, run.progress
    max_proposals = budget.max_proposals
    max_trials = budget.max_trials
    error = f"  {run.error}" if isinstance(run.error, str) else ""
    if run.status not in GOING_ON:
        if run.status == "completed" and spent.proposals < max_proposals:
            if spent.trials >= max_trials:
                note = _("Sent {trials} / {limit} train trials in all; the train trial limit was reached before the proposal limit ({proposals})")
            else:
                note = _("Sent {trials} / {limit} train trials in all and converged early, below the proposal limit ({proposals})")
        else:
            note = _("Sent {trials} / {limit} train trials in all")
        header = _("Evolve run {run}  {status}  proposals validated {done} / {limit}").format(run=run.id, status=run.status, done=spent.proposals, limit=max_proposals)
        return [header + error, "  " + note.format(trials=spent.trials, limit=max_trials, proposals=max_proposals)]
    queued = progress.phase == "queued"
    retrying = queued and progress.current_step > 0 and "Retrying" in progress.message
    proposals_done = spent.proposals if queued else max(spent.proposals, progress.proposals_done)
    trials_done = max(spent.trials, progress.trials_done)
    doing = _("paused") if run.status == "paused" else _("this step failed and is queued to run again") if retrying else phases().get(progress.phase, progress.phase)
    header = _("Evolve run {run}  {status}  proposals {done} / {limit} · {doing}").format(run=run.id, status=run.status, done=proposals_done, limit=max_proposals, doing=doing)
    lines = [header + error]
    if not queued:
        lines.append(_("  Sent {done} / {limit} train trials so far (running ones included)").format(done=trials_done, limit=max_trials))
    return lines


def _format_objective_value(key: str, val: float) -> str:
    if key.endswith("_tokens"):
        return f"{round(val)}"
    if key == "model_credits":
        return text.credits(val)
    if key in ("duration_sec", "first_response_sec"):
        return f"{val:.2f}s" if key == "first_response_sec" and val < 10 else f"{val:.1f}s"
    return text.score(val)


def _continue_command(args: argparse.Namespace, scenario_id: str) -> str:
    """The `se evolve start` that starts this evolution on the scenario that exists: --scenario in
    place of what created it, with the options a start on a scenario takes."""
    words = ["se", "evolve", "start", "--scenario", scenario_id]
    for flag, value in (("--effort", args.effort), ("--model", args.model), ("--max-proposals", args.max_proposals),
                        ("--max-trials", args.max_trials), ("--max-nodes", getattr(args, "max_nodes", None)),
                        ("--max-depth", getattr(args, "max_depth", None)), ("--concurrency", getattr(args, "concurrency", None)),
                        ("--objective", args.objective), ("--request-id", args.request_id), ("--workspace", args.workspace), ("--api", args.api)):
        if value is not None:
            words += [flag, str(value)]
    return shlex.join(words)


async def _scenario(context: Context, client: Any, args: argparse.Namespace) -> tuple[models.Scenario, bool]:
    """The scenario to evolve, and whether it was created now. --name and --benchmark name it: the
    one of that name and benchmark when it exists (also after a creation whose answer was lost),
    else one created now. Options only a creation takes, or other objectives, on one that exists
    are refused with the --scenario command that starts on it."""
    objectives = _parse_objectives(args.objectives)
    creation_options = (args.judge_model, args.driver, args.runtime, args.entrypoint, args.allowed_models, args.agent_dir, args.prompt_file, args.agent)
    if sum(value is not None for value in (args.agent, args.agent_dir, args.prompt_file)) > 1:
        raise usage(_("use only one of --agent, --prompt-file and --agent-dir"))
    if args.agent is not None and local_harness(args.agent):
        raise usage(_("--agent {value} is a path: here --agent names an agent saved in the workspace; start from a directory with --agent-dir {value}").format(value=args.agent))
    if args.scenario is not None:
        if args.benchmark is not None or args.name is not None or any(v is not None for v in creation_options) or objectives is not None:
            raise usage(_("--scenario cannot be used with --benchmark, --name, --judge-model, --prompt-file or --objectives"))
        return await client.get("/v1/scenarios/{scenario_id}", engine="molt", path={"scenario_id": args.scenario}, model=models.Scenario), False
    if args.benchmark is None or args.name is None:
        raise usage(_("give --benchmark and --name (or --scenario for an existing scenario)"))
    prompt = None
    if args.prompt_file is not None:
        path = context.path(args.prompt_file)
        if not path.is_file():
            raise invalid_input(_("{path} is not a file").format(path=args.prompt_file))
        prompt = path.read_text(encoding="utf-8")
    files = _seed_files(context.path(args.agent_dir)) if args.agent_dir is not None else None
    listed = await client.get("/v1/scenarios", engine="molt", model=models.ListScenariosResponse200)
    same = [scenario for scenario in listed.scenarios if scenario.name == args.name and scenario.benchmark == args.benchmark]
    if len(same) > 1:
        raise CliError("scenario_ambiguous", _("benchmark {benchmark} has {count} scenarios named {name}; pick one with --scenario: {ids}").format(
            benchmark=args.benchmark, count=len(same), name=args.name, ids=_(", ").join(s.id for s in same)), REFUSED)
    if same:
        if any(v is not None for v in creation_options):
            message = _("benchmark {benchmark} already has a scenario named {name} ({id}). Start on it: {command}; or create a new one with another --name").format(
                benchmark=args.benchmark, name=args.name, id=same[0].id, command=_continue_command(args, same[0].id))
            raise CliError("scenario_exists", message, REFUSED, extra={"scenario_id": same[0].id})
        if objectives is not None:
            existing_objs = [str(item) for item in same[0].objectives] if isinstance(same[0].objectives, list) else None
            if existing_objs != objectives:
                message = _("scenario {name} ({id}) already exists, and its objectives were set when it was created: drop --objectives to start on it, or use another --name").format(
                    name=args.name, id=same[0].id)
                raise CliError("scenario_exists", message, REFUSED, extra={"scenario_id": same[0].id})
        return same[0], False
    catalog = await client.get("/v1/benchmarks", model=models.ListBenchmarksResponse200)
    benchmark = next((item for item in catalog.benchmarks if item.name == args.benchmark), None)
    if benchmark is None:
        raise CliError("benchmark_not_found", _("no benchmark {name} (se benchmark list lists the ones you can use)").format(name=args.benchmark), REFUSED)
    problem = fit_problem(benchmark)
    if problem is not None:
        raise problem
    # An agent says its own driver (molt reads it); only an agent made here from a prompt is DSH's.
    bridged = bool(args.model and args.model.startswith("bridge/"))
    if bridged and files:
        from .bridge import check_config
        for filename, contents in files.items():
            check_config(filename, contents.encode)
    if bridged and (args.driver not in (None, "opencode") or args.allowed_models not in (None, args.model)):
        raise usage(_("an evolution with your own model uses the OpenCode driver and that model only"))
    agent = args.driver or ("opencode" if bridged else None if args.agent is not None or files is not None else "dsh")
    if args.entrypoint is not None and agent not in (None, "custom"):
        raise usage(_("only the custom driver takes --entrypoint"))
    if agent == "custom" and args.entrypoint is None:
        raise usage(_("the custom driver needs --entrypoint"))
    gateway = await client.get("/v1/models", model=models.ListModelsResponse200)
    model = _resolve_model(gateway, args.model)
    # Without one named here or by the benchmark, molt takes the driver's default runtime.
    runtime = args.runtime or (benchmark.runtime if isinstance(benchmark.runtime, str) else None)
    body: dict[str, Any] = {"name": args.name, "benchmark": benchmark.name, "model": model, "activation_rule": {"mode": "manual_review"}}
    if args.judge_model is not None:
        check_judge(gateway, args.judge_model)
        body["judge_model"] = args.judge_model
    if agent is not None:
        body["agent"] = agent
    if runtime is not None:
        body["runtime"] = runtime
    if args.agent is not None:
        body["harness"] = args.agent
    else:
        seed_files = files if files is not None else _prompt_files(agent, prompt or "")
        if args.entrypoint is not None and args.entrypoint not in seed_files:
            raise invalid_input(_("the entrypoint is not in the starting directory"))
        body["seed_files"] = seed_files
    if args.entrypoint is not None:
        body["adapter_spec"] = {"entrypoint": args.entrypoint}
    if args.allowed_models is not None:
        choices = [_resolve_model(gateway, value.strip()) for value in args.allowed_models.split(",")]
        if len(choices) > 16 or model not in choices or len(set(choices)) != len(choices):
            raise usage(_("--allowed-models must include the starting model, with no repeats and at most 16 models"))
        body["allowed_models"] = choices
    if objectives is not None:
        body["objectives"] = objectives
    # A creation whose answer was lost shows up in the listing above when the command runs again.
    created = await client.post("/v1/scenarios", engine="molt", json=body, model=models.CreatedScenario)
    return created.scenario, True


async def start_command(context: Context, args: argparse.Namespace) -> Result:
    if args.concurrency is not None and args.concurrency > 16:
        raise usage(_("--concurrency must be between 1 and 16"))
    if args.dry_run:
        base_props, base_trials = EFFORT_BUDGETS[args.effort] if args.effort else (DEFAULT_MAX_PROPOSALS, DEFAULT_MAX_TRIALS)
        plan = {
            "dry_run": True,
            "scenario": args.scenario or args.name,
            "benchmark": args.benchmark,
            "effort": args.effort,
            "budget": {
                "max_proposals": args.max_proposals if args.max_proposals is not None else base_props,
                "max_trials": args.max_trials if args.max_trials is not None else base_trials,
                **({"max_nodes": args.max_nodes} if args.max_nodes is not None else {}),
                **({"max_depth": args.max_depth} if args.max_depth is not None else {}),
                **({"concurrency": args.concurrency} if args.concurrency is not None else {}),
            },
            "objectives": _parse_objectives(args.objectives) or ["score"],
            "model": args.model,
            "allowed_models": [v.strip() for v in args.allowed_models.split(",") if v.strip()] if args.allowed_models else None,
        }
        b = plan["budget"]
        summary = (
            f"Dry run (not submitted): proposals={b['max_proposals']}, trials={b['max_trials']}"
            + (f", max_nodes={b['max_nodes']}" if "max_nodes" in b else "")
            + (f", max_depth={b['max_depth']}" if "max_depth" in b else "")
            + (f", concurrency={b['concurrency']}" if "concurrency" in b else "")
        )
        return Result(data=plan, lines=[summary], brief="dry-run")
    if args.model and args.model.startswith("bridge/"):
        context.out.progress(_("Keep the bridge connected. Answers from your own model use no platform credits; sandboxes, platform grading and the evolution analysis are billed by usage."))
    async with context.client() as client:
        scenario, created = await _scenario(context, client, args)
        if args.judge_model is not None and scenario.judge_model != args.judge_model:
            raise CliError("judge_model_mismatch", _(
                "Scenario {scenario} did not confirm judge {judge}. No evolution run was started."
            ).format(scenario=scenario.id, judge=args.judge_model), REFUSED,
                extra={"scenario_id": scenario.id, "requested_judge_model": args.judge_model,
                       "judge_model": scenario.judge_model if isinstance(scenario.judge_model, str) else None})
        body: dict[str, Any] = {"scenario_id": scenario.id}
        if args.effort is not None:
            body["effort"] = args.effort
            preset_props, preset_trials = EFFORT_BUDGETS[args.effort]
        else:
            preset_props, preset_trials = DEFAULT_MAX_PROPOSALS, DEFAULT_MAX_TRIALS
        explicit_tree = any(v is not None for v in (args.max_nodes, args.max_depth, args.concurrency))
        if args.effort is None or args.max_proposals is not None or args.max_trials is not None or explicit_tree:
            budget_body: dict[str, Any] = {
                "max_proposals": args.max_proposals if args.max_proposals is not None else preset_props,
                "max_trials": args.max_trials if args.max_trials is not None else preset_trials,
            }
            if args.max_nodes is not None:
                budget_body["max_nodes"] = args.max_nodes
            if args.max_depth is not None:
                budget_body["max_depth"] = args.max_depth
            if args.concurrency is not None:
                budget_body["concurrency"] = args.concurrency
            body["budget"] = budget_body
        if args.objective is not None:
            body["objective"] = args.objective
        if args.model is not None:
            body["config"] = {"model": args.model}
        started = await post_once(context, client, "/v1/evolve-runs", args.request_id, json=body, model=models.StartedEvolutionRun)
        run = await _watch(context, client, started.run) if args.wait else started.run
    split_note = _("tries changes and picks the best on train only, without held-out validation") if run.mode == "train_only" else _("tries changes on train, scores each version on dev")
    made = _("Created scenario {name} ({id}) on benchmark {benchmark}") if created else _("Using the existing scenario {name} ({id}) on benchmark {benchmark}")
    mode_label = effort_labels()[args.effort] if args.effort is not None else _("tree search")
    lines = [made.format(name=scenario.name, id=scenario.id, benchmark=scenario.benchmark),
             _("Started evolve run {run} ({effort} · proposal limit {proposals}, train trial limit {trials}): {note}").format(
                 run=run.id, effort=mode_label, proposals=run.budget.max_proposals, trials=run.budget.max_trials, note=split_note),
             _("Progress: se evolve status {run}; versions: se evolve versions {scenario}").format(run=run.id, scenario=scenario.id)]
    lines.extend(text.judge_lines(scenario.judge_model))
    if scenario.model.startswith("bridge/"):
        lines.append(_("Your own model {model} answers the tasks and cannot be used for a formal acceptance; a platform model does the evolution analysis.").format(model=scenario.model))
    if args.wait:
        lines.extend(run_lines(run))
    return Result(data={"scenario": scenario.to_dict(), "scenario_created": created, "evolve_run": run.to_dict()}, lines=lines, brief=run.id,
                  exit_code=_ended_badly(run) if args.wait else 0)


async def _read_run(client: Client, run_id: str) -> models.EvolutionRun:
    return await client.get("/v1/evolve-runs/{run_id}", engine="molt", path={"run_id": run_id}, model=models.EvolutionRun)


async def _watch(context: Context, client: Client, run: models.EvolutionRun) -> models.EvolutionRun:
    """Reads the run until it ends, printing its lines whenever they change."""
    progress_link(context, "evolve_run", run.to_dict())
    if run.status not in GOING_ON:
        return run
    last: list[str] = []

    def report(reading: models.EvolutionRun) -> None:
        line = run_lines(reading)[0]
        if line not in last:
            context.out.progress(line)
            last[:] = [line]

    resume = f"se evolve status {run.id} --watch"
    hint = _("evolve run {run} goes on in the cloud; this computer stopped waiting. To wait again: {resume}").format(run=run.id, resume=resume)
    with while_waiting(hint, evolve_run_id=run.id, resume=[resume]):
        return await read_until(lambda: _read_run(client, run.id), lambda reading: reading.status not in GOING_ON,
                                interval=context.poll, patience=context.patience, on_reading=report)


def _ended_badly(run: models.EvolutionRun) -> int:
    return FAILED if run.status in ("failed", "cancelled") else 0


async def status_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        run = await _read_run(client, args.run_id)
        if args.watch:
            run = await _watch(context, client, run)
    return Result(data={"evolve_run": run.to_dict()}, lines=[*run_lines(run), *text.judge_lines(run.judge_model), _("  Scenario {scenario}, started {when}").format(scenario=run.scenario_id, when=text.when(run.created_at))],
                  brief=run.status, exit_code=_ended_badly(run) if args.watch else 0)


async def cancel_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        run = await client.post("/v1/evolve-runs/{run_id}/cancel", engine="molt", path={"run_id": args.run_id}, model=models.EvolutionRun)
    return Result(data={"evolve_run": run.to_dict()}, lines=run_lines(run), brief=run.status)


async def versions_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        lineage = await client.get("/v1/scenarios/{scenario_id}/lineage", engine="molt", path={"scenario_id": args.scenario_id}, model=models.ScenarioLineage)
    pareto_ids = set(lineage.pareto_snapshot_ids) if isinstance(lineage.pareto_snapshot_ids, list) else set()
    ordered_keys = [str(item) for item in lineage.objectives] if isinstance(lineage.objectives, list) else []
    rows = []
    for snapshot in sorted(lineage.snapshots, key=lambda item: item.commit_number if isinstance(item.commit_number, int) else -1, reverse=True):
        marks = [mark for mark, ok in ((_("active"), snapshot.id == lineage.active_snapshot_id), (_("latest"), snapshot.id == lineage.head_snapshot_id),
                                       (_("Pareto front"), snapshot.id in pareto_ids)) if ok]
        number = f"#{snapshot.commit_number}" if isinstance(snapshot.commit_number, int) else "#?"
        raw_objs = snapshot.objective_values.additional_properties if hasattr(snapshot.objective_values, "additional_properties") else {}
        numeric_objs = {k: float(v) for k, v in raw_objs.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
        objectives = ""
        if len(numeric_objs) >= 2:
            keys = [*[k for k in ordered_keys if k in numeric_objs], *[k for k in numeric_objs if k not in ordered_keys]]
            objectives = ", ".join(f"{k}={_format_objective_value(k, numeric_objs[k])}" for k in keys)
        reason = snapshot.reason if isinstance(snapshot.reason, str) else ""
        rows.append([number, snapshot.id, snapshot.benchmark, text.score(snapshot.primary_score), objectives, _(", ").join(marks), text.when(snapshot.promoted_at), reason])
    count, changes = len(lineage.snapshots), len(lineage.candidates)
    note = _("{versions}, {changes} proposed. Scores compare only within one benchmark version, and so does the Pareto front. "
             "A new version needs acceptance: se evolve accept submit {scenario}").format(
        versions=ngettext("{count} version", "{count} versions", count).format(count=count),
        changes=ngettext("{count} change", "{count} changes", changes).format(count=changes), scenario=args.scenario_id)
    table = Table(headers=["#", _("Version"), _("Benchmark"), _("Dev score"), _("Objectives"), "", _("Time"), _("Reason")], rows=rows,
                  right=frozenset({0, 3}), notes=[note])
    return Result(data=lineage.to_dict(), table=table, brief=lineage.head_snapshot_id)


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        listed = await client.get("/v1/scenarios", engine="molt", model=models.ListScenariosResponse200)
    brief = " ".join(s.id for s in listed.scenarios)
    if not listed.scenarios:
        return Result(data=listed.to_dict(), lines=[_("No scenarios yet: se evolve start --benchmark <benchmark> --name <name> --effort balanced")], brief=brief)
    rows = [[scenario.id, scenario.name, scenario.benchmark, scenario.active_snapshot_id] for scenario in listed.scenarios]
    return Result(data=listed.to_dict(), table=Table(headers=[_("Scenario"), _("Name"), _("Benchmark"), _("Active")], rows=rows), brief=brief)


async def activate_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        try:
            scenario = await client.post("/v1/scenarios/{scenario_id}/activate", engine="molt", path={"scenario_id": args.scenario_id}, json={"snapshot_id": args.snapshot}, model=models.Scenario)
        except ApiError as error:
            raise key_refused(context, error, f"/console/evolve/{args.scenario_id}", _("switch versions")) from error
    line = _("Scenario {name} ({id}) now uses {snapshot}").format(name=scenario.name, id=scenario.id, snapshot=scenario.active_snapshot_id)
    return Result(data={"scenario": scenario.to_dict()}, lines=[line], brief=scenario.active_snapshot_id)


async def feedback_command(context: Context, args: argparse.Namespace) -> Result:
    cleaned = args.message.strip()
    if not cleaned:
        raise usage(_("the guidance is empty"))
    body: dict[str, Any] = {
        "message": cleaned,
        "scope": "persistent" if args.persistent else "once",
    }
    if args.anchor is not None:
        body["anchor_node_id"] = args.anchor
    if args.interrupt:
        body["interrupt"] = True
    async with context.client() as client:
        submitted = await client.post(
            "/v1/scenarios/{scenario_id}/guidance",
            engine="molt", path={"scenario_id": args.scenario_id},
            json=body,
            model=models.SubmittedGuidance,
        )
    g = submitted.guidance
    scope_label = _("standing constraint") if g.scope == "persistent" else _("one-time guidance")
    anchor_note = _(", anchor {anchor}").format(anchor=g.anchor_node_id) if isinstance(g.anchor_node_id, str) and g.anchor_node_id else ""
    interrupted = submitted.interrupted_run_id if isinstance(submitted.interrupted_run_id, str) and submitted.interrupted_run_id else None
    int_note = _("; interrupted run {run}, so it applies at the next step").format(run=interrupted) if interrupted else ""
    lines = [_("Sent guidance {id} ({scope}{anchor}){interrupted}").format(id=g.id, scope=scope_label, anchor=anchor_note, interrupted=int_note)]
    return Result(data=submitted.to_dict(), lines=lines, brief=g.id)


async def comments_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        listed = await client.get(
            "/v1/scenarios/{scenario_id}/guidance",
            engine="molt", path={"scenario_id": args.scenario_id},
            model=models.ScenarioGuidanceList,
        )
    brief = " ".join(g.id for g in listed.guidances)
    if not listed.guidances:
        return Result(data=listed.to_dict(), lines=[_("No guidance has been sent to scenario {scenario} yet").format(scenario=args.scenario_id)], brief=brief)
    state_labels = {"queued": _("waiting to apply"), "applied": _("applied"), "archived": _("archived")}
    rows = []
    for g in listed.guidances:
        scope_label = _("standing constraint") if g.scope == "persistent" else _("one-time")
        anchor = g.anchor_node_id if isinstance(g.anchor_node_id, str) else ""
        rows.append([g.id, state_labels.get(g.state, g.state), scope_label, anchor, g.message])
    table = Table(headers=[_("Guidance"), _("State"), _("Scope"), _("Anchor"), _("Message")], rows=rows)
    return Result(data=listed.to_dict(), table=table, brief=brief)


async def download_command(context: Context, args: argparse.Namespace) -> Result:
    """Download any committed snapshot's compiled component package directly without approval."""
    import hashlib
    dest = context.path(args.output)
    async with context.client() as client:
        response = await client.send(
            "GET",
            "/v1/scenarios/{scenario_id}/snapshots/{snapshot_id}/bundle",
            engine="molt",
            path={"scenario_id": args.scenario_id, "snapshot_id": args.snapshot},
            headers={"accept": "application/gzip"},
        )
        raw = response.content
        expected = response.headers.get("x-bundle-sha256")
    digest = hashlib.sha256(raw).hexdigest()
    if expected and expected != digest:
        raise CliError("bundle_digest_mismatch", _("downloaded bundle sha256 did not match server header"), FAILED)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw)
    line = _("Downloaded snapshot {snapshot} ({size} bytes, sha256 {sha}) to {path}").format(
        snapshot=args.snapshot, size=len(raw), sha=digest[:12], path=args.output,
    )
    return Result(data={"scenario_id": args.scenario_id, "snapshot_id": args.snapshot, "path": str(dest), "sha256": digest, "bytes": len(raw)}, lines=[line], brief=str(dest))
