<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/banner-en-dark.svg">
    <img alt="SuperEvolve CLI: benchmark, evaluate and evolve your AI agents" src=".github/assets/banner-en-light.svg" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/SuperEvolve/superevolve-cli/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/SuperEvolve/superevolve-cli/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white">
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-FF5500"></a>
  <a href="https://superevolve.ai"><img alt="Website: superevolve.ai" src="https://img.shields.io/badge/web-superevolve.ai-18181B"></a>
</p>

<p align="center">
  <b>English</b> · <a href="README.zh-CN.md">简体中文</a>
</p>

`se` is the command-line client for [SuperEvolve](https://superevolve.ai). Write a benchmark for the
job your agent does, score the agent on it in cloud sandboxes, let SuperEvolve search for a better
configuration, and approve a new version only after comparing it with the current one. You can
drive all of it yourself, or let your coding agent drive it for you.

<p align="center">
  <img alt="se eval run evaluates the DSH driver on the four train tasks of a benchmark, then se eval trials shows each task's score and model credits in a table" src=".github/assets/demo.svg" width="100%">
</p>

## ✨ Highlights

- 🧪 **Benchmarks from real work.** AutoBench drafts tasks from your requirements. You review them,
  comment, and publish versions.
- ☁️ **Evaluation in cloud sandboxes.** Claude Code, Codex, OpenCode, DSH or your own ACP adapter,
  on the platform's models.
- 🧬 **Evolution you approve.** Changes are tried on train and every version is scored on dev. A new
  version goes live only when you approve it.
- 🤖 **Agent-first by design.** `--json` on every command, stable exit codes, safe retries, and
  skills for Claude Code, Codex and Cursor.
- 🔌 **Bring your own model.** Cloud OpenCode can answer with a model only your machine can reach.
- 🔒 **Private by default.** Agent sessions are redacted where `se` runs, before anything is saved.

## 🔁 How it works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/loop-en-dark.svg">
    <img alt="The SuperEvolve loop: author a benchmark, evaluate, evolve, accept on held-out tests, and repeat" src=".github/assets/loop-en-light.svg" width="100%">
  </picture>
</p>

## 📦 Install

### Prebuilt plugin (recommended)

In the console, choose to connect a local agent and run the one-line command it shows. It downloads the
release for your computer, checks its SHA-256, puts `se` and its skills into the agents it finds
(`se agent setup`), signs in and connects them. No system Python or uv is needed.

To do it by hand, take the archive for your OS and CPU and its `.sha256` file from the
[releases](https://github.com/SuperEvolve/superevolve-cli/releases), verify the checksum, unpack it to
`~/.local/share/superevolve/binary` (`%LOCALAPPDATA%\SuperEvolve\binary` on Windows) and run:

```bash
~/.local/share/superevolve/binary/se-<version>-<system>-<cpu>/bin/se agent setup
```

Claude Code and Codex get the plugin `se@superevolve`; Cursor, Antigravity, Trae, WorkBuddy and
DeepSeek Harness get the skills in their own skills directory. `~/.local/bin/se` points to this `se`
unless another one is there. Start a new session in the agent to use the skills. `se update` replaces
all of it with the version the platform runs.

<details>
<summary>Build for the current platform</summary>

```bash
uv sync --frozen --no-dev
uv pip install pyinstaller==6.22.3
uv run --no-sync python scripts/build_binary.py dist/native
uv run --no-sync python scripts/verify_binary.py dist/native
```

</details>

### Install the source plugin from Git

Choose one host. The `se@superevolve` plugin includes both the `se-cli` skill and `bin/se`. Its first run needs uv, a writable plugin directory and access to dependencies. Later calls reuse the private environment.

**Codex**

```bash
codex plugin marketplace add SuperEvolve/superevolve-cli
codex plugin add se@superevolve
```

**Claude Code**

```bash
claude plugin marketplace add SuperEvolve/superevolve-cli
claude plugin install se@superevolve
```

Start a new session and ask the agent to preview a request with SE. Installation leaves authentication and the global executable unchanged.

### Standalone CLI

Python 3.12 or newer is required.

```bash
uv tool install git+https://github.com/SuperEvolve/superevolve-cli
```

<details>
<summary>Other ways to install</summary>

```bash
pipx install git+https://github.com/SuperEvolve/superevolve-cli
pip install git+https://github.com/SuperEvolve/superevolve-cli
```

</details>

This installs the command line only, without the skills.

`se update` keeps every kind of install current: the platform says which version of `se` it runs, the
one its member sandboxes hold, and `se` installs that version **of this repository** the way you
installed it. It asks the platform you already use (from `se login`, or `SE_API`) and sends no API key,
so a key that stopped working is no reason to be turned away. Once a day, after your command has
printed its result, `se` asks and says one line on stderr if yours is older. It never asks with
`--json` or `-q`, in a member sandbox, or when no address is set, and a check that fails says so in one
line and changes nothing else.

## 🚀 Quickstart

You need a SuperEvolve account. Evaluations, authoring and evolution use your workspace's credits.

```bash
# 1. Sign in. se prints a link with a code in it, and the code, and opens the link in your browser;
#    check that the page shows the same code and approve there. se then creates a personal API key
#    for this computer, stores it in ~/.config/superevolve/config.json (mode 0600) and prints the
#    email that approved it. Then check that everything answers.
se login
se doctor

# 2. Put se and its skills into the agents on this computer (the binary release only).
se agent setup

# 3. See what you can use.
se benchmark list
se models
se credits

# 4. Evaluate an agent on three tasks of a benchmark.
se eval run my-benchmark@v1 --split train --harness dsh --limit 3

# 5. Write a task of your own, check it in the cloud, and push it as a benchmark.
se benchmark init my-bench/task-001
se benchmark check my-bench/task-001
se benchmark push my-bench --version 0.1.0 --auto-split train=1

# 6. Have AutoBench write a benchmark from your requirements, and wait until it needs you.
se benchmark author start --title "Support triage" --driver codex --count 8 --requirements @spec.md --wait

# 7. Evolve a saved agent against a benchmark.
se evolve start --name first-try --benchmark my-benchmark --agent my-agent@v1 --effort fast
```

Rerun the same version for a new prompt or agent. Version changed tasks under the same name. Preview IDs and split conflicts with `se benchmark push my-bench --version 0.1.0 --purpose regression --dry-run --json`. Explicit regression/comparison without a name stops before creating a duplicate with identical IDs. Check content before specifying `--name`.

For new benchmarks, author start infers intent from the title and requirements. Push and import use the description. Regression and comparison use one train split. Evolution reserves dev and test (60/20/20). Existing assignments and explicit ratios take priority. Unknown intent keeps the service default. Set `--purpose regression|comparison|evolution` to choose explicitly.

Task language follows the system for init and the request for author start. Override with `--language zh` or `--language en`. Preview without starting a job with `se benchmark author start --driver claude --title QA --requirements "Order regression" --dry-run --json`.

Use `se agent skills --kind codex --output skills.json` to export your connected Codex skills, or omit `--kind` for all your agents.

Replace `my-benchmark` and `my-agent` with names from your workspace.

`se login` never asks for anything in the terminal. An agent or a CI job gives it a key instead:
`SE_KEY` in the environment, `--key KEY`, or `--key -` to read the key from stdin. Create an
account API key in the console under
[设置 → 密钥与权限](https://www.superevolve.ai/console/settings?tab=keys) (Settings → Keys).
`se logout` revokes the saved key and removes it from the config file.

The task `se benchmark init` writes needs no image of its own: its input files are put in `/app`
on the default runtime, and its grader asks a model judge through SuperEval's managed judge
(`[verifier.env]` names `OPENAI_API_KEY`, `OPENAI_BASE_URL` and `JUDGE_MODEL`). With
`--environment REF` the task names a prepared environment instead, written to
`environment/se-environment.json`; `se environments` lists the refs your workspace can use.

Set `network_mode` in the `[environment]` table of `task.toml`. Use `public` for ordinary
internet access, `no-network` for offline scripts, or `allowlist` with an `allowed_hosts` list
such as `["api.example.org", "*.example.net"]`. A model agent running inside the sandbox needs
access to its inference relay. Run `se benchmark check static <dir>` to check the declarations
locally. The service enforces access when it runs the task.

For tasks that use model grading, pass `--judge-model PROVIDER/MODEL` to `se eval run` or to
`se evolve start` when creating a scenario. Use a platform ID from `se models`. Omit the flag for the
platform default or a run graded entirely by rules. A scenario keeps its judge through acceptance.
The selected model in `eval_run.manifest.judge_model_snapshot` records the configuration. Some tasks
can finish without calling it. The task script must read `JUDGE_MODEL` from its managed environment.

## 🧭 Commands at a glance

| Goal | Commands |
| --- | --- |
| Sign in and check the setup | `se login` · `logout` · `whoami` · `credits` · `doctor` |
| Keep `se` current | `se update` |
| Write and version a benchmark | `se benchmark init` · `check` · `push` · `pull` · `import` · `sync` · `versions` · `diff` · `checks` · `rm` |
| See what you can run | `se benchmark list` · `show` · `tasks` · `se models` · `se environments` · `se runtimes` |
| Have AutoBench author a benchmark | `se benchmark author start` · `status` · `answer` · `feedback` · `comments` · `publish` |
| Evaluate an agent | `se eval run` · `status` · `trials` · `list` · `artifacts` · `download` · `cancel` |
| Keep agents in the workspace | `se agent list` · `pull` · `push` · `import` · `sync` · `se plaza list` · `clone` |
| Evolve an agent | `se evolve start` · `status` · `feedback` · `comments` · `versions` · `se evolve accept` |
| Use your own model | `se bridge start` · `list` · `status` · `stop` |
| Show your local agents' skills in the console | `se agent connect` · `status` · `disconnect` |
| Teach your coding agent | `se agent setup` |
| Call workspace tools | `se tool search` · `read` · `call` |
| Keep trajectories private | `se trajectory import` |
| Complete commands in your shell | `se completion bash` · `zsh` · `fish` |

Every command explains itself with `se <command> --help`, in English or Chinese (see Language
under Configuration). Groups are singular (`se benchmark`, `se agent`); plain
listings are plural (`se models`, `se environments`, `se runtimes`, `se credits`). In
`se eval run`, `--harness` is the program that runs (dsh, claude, codex, opencode, custom) and
`--agent` is what it runs: an agent saved in the workspace, or a local directory written as a path
(`./my-agent`). Any agent option makes it an agent run. Upgrading from 0.2? See the
[changelog](CHANGELOG.md) for each old command and its new name.

**Shell completion.** bash: add `eval "$(se completion bash)"` to `~/.bashrc`. zsh: add
`eval "$(se completion zsh)"` to `~/.zshrc`. fish: `se completion fish > ~/.config/fish/completions/se.fish`.

### Compare saved outputs locally

Use the same bundled `bin/se` for the CLI, six skills and the offline panel. Use `se table show BEFORE AFTER --title TITLE --skill NAME --change CHANGE --json` to pair completed answers by filename and identical question and open them directly in the panel. Each side is a JSON file, or a directory of them: `{"question": "…", "reply": "…", "complete": true}`.

A finished evaluation becomes a table with `se table show RUN --json`, and two of them are set side by side with two ids: what each task asked, what it handed in, the standard answers, the criteria and the scores. `se table review TASK ROW` reads or rates a row, `se table criteria TASK` has the criteria written, and `se table score TASK` scores both columns on them.

A comparison file also accepts `--skill NAME` (repeatable) and `--change CHANGE`. Use `se table show --skill NAME --json` for that skill's local history. Explicit associations are saved beside the original results. They do not modify answers or prove a skill was installed or loaded.

Run `se table show FILE --json` or pipe JSON to `se table show - --json`. Use the returned `open` action to show the full rows side by side in the local panel.

```json
{"title":"Names","columns":["Original","Before","After"],"rows":[{"original":"guide","before":"User guide","after":"Deployment guide","group":"Docs","context":"Workspace A"}]}
```

Each row requires three strings, `original`, `before` and `after`. Optional `group` filters rows and `context` appears under the original. The title and column labels are optional. The command serves the table on loopback and works without login. Signed in, a table saved with `--task` is kept in your workspace with its files, where your other computers and the side panel on superevolve.ai open the same one. This computer has a copy only while a command or an open page works on it; signed out, or when the workspace cannot be reached, a table stays here until the next command that gets through. The panel closes after two idle hours. Use `se table show --json` to reopen the table changed last. Save with `se table show FILE --task chapter-titles --title Naming --json`. Reuse the task ID across runs and reopen with `se table show chapter-titles --json`. Keep business results separate from the original cases with `--scope validation`. Link preferences, questions, recorded results, candidates and acceptance evidence with `se table show FILE --task ID --json`. See the [local evidence format](skills/superevolve-table/references/format.md). Viewing history never starts training or changes the active version. Keep case IDs and original inputs stable. Each column can show per-case sources or one record with untested cases marked. Use `--scope audit` for historical grading checks only. Legacy views without IDs still group by title. Identical input reopens the saved version. Optional top-level `guidance` supplies editable improvement instructions to copy into chat. Nothing is sent automatically.

The optional `artifacts` array attaches reusable files to this version. Each entry needs a unique short `name` and inline Markdown `content`. Preview, copy or download them above the table. Adding files preserves the original version and cannot overwrite existing attachments.

## 🤖 Built for agents

- `--json` prints exactly one JSON document on stdout. On failure, stderr gets
  `{"error": {"code": ..., "message": ..., "request_id": ...}}`.
- Notices (how a push will be split, the sign-in link) go to stderr, as `{"notice": {"code": ..., "message": ...}}`
  lines with `--json`; stdout keeps only the result.
- `-q` prints only the result's ID, ready for a shell variable.
- `se` never prompts. Every long job's start takes `--wait` and its status takes `--watch`
  (`se eval run` waits by default; `--no-wait` returns once the run is accepted). A wait that loses
  the service names the command that waits again.
- When a connection drops, `se` retries reads, and creates that carry an idempotency key, with the
  same key, so a retry does not start the same work twice.

<details>
<summary>Exit codes</summary>

| Code | Meaning |
| --- | --- |
| `0` | Done. |
| `1` | Done, and the result is a failure: a job you waited for failed or was cancelled, `se benchmark check` found problems, or a `se doctor` check failed. |
| `2` | The command line or a local file is wrong. |
| `3` | No address or key, the config file cannot be read, or the service does not accept the key. |
| `4` | The request was refused and the error code says why: by the service, or by `se` where it must not act (`se update` in a member sandbox). |
| `5` | The service failed or did not answer; the same command may succeed later. |
| `6` | A download does not match its digest, or cannot be used. |
| `70` | A bug in `se`. |
| `130` | Interrupted. Work already started in the cloud goes on. |

</details>

## 🔌 Use your own model with cloud OpenCode

The platform runs its pinned OpenCode in the cloud, with your configuration, tasks and grading,
while the model answers from your machine. Start a bridge where your OpenAI-compatible endpoint
is reachable:

```bash
se bridge start --model qwen:8b --base-url http://127.0.0.1:11434/v1
se eval run my-benchmark@v1 --split train --model-source own --model qwen:8b --agent my-agent@v1
se evolve start --name local-try --benchmark my-benchmark \
  --agent my-agent@v1 --model-source own --model qwen:8b --effort fast
se bridge stop --model qwen:8b
```

- `--agent` names an OpenCode agent in your workspace. Other drivers cannot use a bridge.
- The endpoint address and any provider key stay on your machine. Use HTTPS for a remote
  endpoint; plain HTTP works only on loopback. For a provider that needs a key, add
  `--api-key-env MY_PROVIDER_KEY` and set that variable locally.
- Keep provider settings, credentials and unrelated files out of uploaded configurations.
- Only the model requests travel to your endpoint, including the task context they carry.
- Your own inference is not charged. Sandbox time, platform grading and evolution analysis are.
- Held-out splits, formal acceptance and authoring checks cannot use a bridge.
- A run waits up to five minutes for the bridge to come online. If the bridge drops during a
  request, that run fails without a score.

To reach the same bridge from the web console, start it with `--member-key-env SE_MEMBER_KEY`
and a member key from the console's keys page. That key also opens your own hosted sessions.
`se bridge list` asks the cloud which bridged models are online in your workspace, from any
computer; `se bridge status` and `se bridge stop` look only at the bridges started on this one.

## Connect the agents on your computer

```bash
se connect --site https://your-site.example --workspace WORKSPACE_ID
```

Copy the command from your workspace. It uses browser authorization only when needed and
reuses a verified online connection. Use `--no-autostart` to skip starting at sign-in.
For an older CLI that does not recognize `connect`, upgrade first. The separate
`se login` and `se agent connect` commands remain available.

`se agent connect` finds Claude Code, Codex, Cursor, Antigravity, WorkBuddy, Trae and DeepSeek Harness on this computer and the
skills each one reads (`~/.claude/skills`, `~/.agents/skills`, `~/.cursor/skills`,
`~/.gemini/config/skills`, `~/.trae/skills`, `~/.dsh/skills` and the others each agent documents), and shows them in
the web console of your workspace. Each skill's `name` and `description` from its SKILL.md
frontmatter, where it was installed from and the icon it declares leave the computer. Its SKILL.md is
sent only when you open that skill in the console, to you only, and deleted from the service after ten
minutes. Scripts and other files never leave. In a conversation in the console, SuperEvolve can ask this computer
to answer an evaluation with your own Claude Code or Codex account (`se eval run TABLE --harness codex --model-source own`).
Nothing runs until you press Allow there, once for each computer; `se agent disconnect` takes it back. The SuperEvolve
skills `se` put there are reported as its plugin's. `--project` also reports the skills of the project
in the current directory.

It leaves a process in the background that keeps the computer online: it looks at the skills
directories every five seconds and reports a change at once, and otherwise tells the service every
30 seconds that the computer is still there. The console shows a computer as offline 90 seconds
after it was last heard from, so a laptop that sleeps simply drops out and comes back. Run
`se agent status` to see what was last reported and `se agent disconnect` to take the computer
offline now.

## 🔒 Privacy

`se trajectory import` redacts an agent session where `se` runs, before saving it. In a
SuperEvolve cloud sandbox it saves to `~/files/trajectories`, where the hosted agent reads it;
`-o DIR` saves elsewhere. It removes provider API keys and tokens, passwords,
cookies, private keys, signed URLs, emails, mainland China mobile and ID card numbers, bank card
numbers, IPv4 addresses, names and postal addresses in labelled fields, home-directory user names,
embedded images, and any extra words you pass with `--words`. Numbered placeholders such as
`[已脱敏:secret#1]` keep the session readable.

Recognised formats (Claude Code, Codex, DSH and ATIF) are converted to
[Harbor](https://github.com/harbor-framework/harbor)'s ATIF by the `supereval-to-atif` converter,
which comes preinstalled in SuperEvolve's cloud sandboxes. Converting them is only available
there: on a computer without it on `PATH`, those formats stop with `trajectory_converter_missing`
(exit 2). Any other UTF-8 text is stored redacted as it is. The rules live in [`rules.json`](src/superevolve_redaction/rules.json) and run on
[RE2](https://github.com/google/re2), so matching time stays linear in the input.

**What `se` reports.** For commands that report (excluding local comparisons): the command name, whether it only showed help, the exit code and error
code, when it started and how long it took, the services it called (the route, the number of calls, the
last status and request id), the agent it ran under, a digest of that agent's conversation id, and the
version of `se`. It never reports arguments, names, paths, files, output or conversations. Reports go to
the address `se` is configured with, under your account and workspace, are kept for 180 days, and are sent
by a separate process after the command ends. `se` says so once before the first one. To stop it, run
`se telemetry off`, or set `SE_TELEMETRY=0` or `DO_NOT_TRACK=1`; `se telemetry status` shows whether it is on.

## ⚙️ Configuration

| Setting | Flag | Environment | Stored by `se login` |
| --- | --- | --- | --- |
| API address | `--api` | `SE_API` | yes |
| One service's address | | `SE_EVAL_API`, `SE_AUTOBENCH_API`, `SE_MOLT_API`, `SE_SESSIONS_API` | yes |
| API key | `se login` (browser), `se login --key` | `SE_KEY` | yes |
| Workspace | `--workspace` | `SE_WORKSPACE_ID` | no; the account's default workspace is used |

A flag wins over the environment, and the environment wins over the config file. With no address
set, `se login` signs in to the hosted SuperEvolve. For another site, `se login --site <the address of
its console>` signs in there and saves every address that site gives. Without a console to sign in
at, pass `--api` (and, where the services live elsewhere, the `SE_*_API` variables).

Beside the config file, `se` keeps `~/.config/superevolve/version-note.json`: when it last asked
the platform which `se` it runs and what the answer was, so it asks once a day and no more (a check
that failed counts as the day's). Deleting it only means the next command asks again.

**Language.** `se` speaks Chinese when your system is set to Chinese and English otherwise.
`LC_ALL` or `LC_MESSAGES` decide when set, then on macOS the system language, then `LANG`;
`LC_ALL=en_US.UTF-8 se …` forces English. Error codes, exit codes and `--json` keys are the same
in both languages. Colours and drawn tables appear only at a terminal; piped output stays plain and stable.

## 🏷 Versioning

`se` follows [Semantic Versioning](https://semver.org). Before 1.0, a minor release (0.2 → 0.3)
may rename or remove commands and flags, and the [changelog](CHANGELOG.md) lists each change under
**Breaking** with the old and new form; a patch release (0.3.0 → 0.3.1) never breaks a command
line, 0.4.7 excepted. Error codes, exit codes and `--json` fields change only in a minor release, and are listed
the same way.

`se update` installs this repository at the commit the platform names, or that version's release checked
against the SHA-256 published with it; the answer chooses a commit and nothing else, never a repository
(though the commit still decides the code, so trust it as far as you trust the platform you set). A
sandbox's own `se` is never updated from inside it (`update_in_sandbox`): the platform hands out a
sandbox with the `se` it runs. A platform too old to name its `se` is reported as
`cli_version_unknown`, not passed over.

## 🛠 Development

```bash
uv sync --group test
uv run pytest -q
uv build --wheel
```

Text for a person is written in English inside `_()` and translated in
`src/superevolve/locale/zh/LC_MESSAGES/superevolve.po`. After changing such text, run
`uv run python scripts/catalog.py` and fill in the Chinese it asks for; the tests fail while the
catalog is out of step with the source.

| Path | What it is |
| --- | --- |
| `src/superevolve/` | The `se` command and its subcommands |
| `src/superevolve_sdk/` | The API client `se` is built on, with models generated from the public API contract in `_generated/`. It is internal to `se` and may change in any release |
| `src/superevolve_redaction/` | The RE2 redaction engine and its rule set |
| `tests/` | Tests for all three, run against fakes of the API |

Files under `src/superevolve_sdk/_generated/` and `src/superevolve_sdk/_contract.py` are generated
from the public API contract, and `src/superevolve_redaction/rules.json` is shared with the web
console. The maintainers sync these files; do not edit them by hand.

## 📄 License

[Apache-2.0](LICENSE)

<br>

<p align="center">
  <sub>Made with 🔥 by the SuperEvolve team · <a href="https://superevolve.ai">superevolve.ai</a></sub>
</p>

Set `title`, `title_zh` and `description` in a local benchmark's `benchmark.toml` to describe the user task while keeping the stable identifier. Internal acceptance generators should create an empty `.se-acceptance` at the root and run locally. Cloud checks and pushes refuse this directory and its children.

### Plugin and runtime

Build the plugin with `python3 scripts/build_se_plugin.py /tmp/se`. The binary and the plugin ship all skills (`se-cli`, `superevolve-benchmark`, `superevolve-starter-benchmark`, `superevolve-eval`, `superevolve-table`, `superevolve-evolve`); the wheel holds the command line only. Linux releases target Debian 12 (glibc 2.36). In Codex, set `SE_CLIENT=codex` or inherit `CODEX_THREAD_ID` for website detail links and an `open_in=codex_browser` hint. The host handles the browser. The [static sandbox helper](runtime/README.md) builds independently of Python.
