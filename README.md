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
  <img alt="se run evaluates the DSH agent on the four train tasks of a benchmark, then se trials shows each task's score and model credits in a table" src=".github/assets/demo.svg" width="100%">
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

## 🚀 Quickstart

You need a SuperEvolve account. Create an account API key in the console under
[设置 → 密钥与权限](https://www.superevolve.ai/console/settings?tab=keys) (Settings → Keys).
Evaluations, authoring and evolution use your workspace's credits.

```bash
# 1. Sign in. se asks for the key without echoing it, checks it with the service,
#    then stores it in ~/.config/superevolve/config.json (mode 0600).
se login
se whoami

# 2. Give your coding agent the SuperEvolve skills (Claude Code, Codex and Cursor).
se skills install

# 3. See what you can use.
se bench
se models

# 4. Evaluate an agent on three tasks of a benchmark.
se run my-benchmark@v1 --split train --type agent --agent opencode --limit 3

# 5. Have AutoBench write a benchmark from your requirements.
se benchmark start --title "Support triage" --driver codex --count 8 --requirements @spec.md
se benchmark status <job-id>

# 6. Evolve a saved agent configuration against a benchmark.
se evolve start --name first-try --benchmark my-benchmark --harness my-agent@v1 --effort fast
```

Replace `my-benchmark`, `my-agent` and `<job-id>` with names and IDs from your workspace.

## 🧭 Commands at a glance

| Goal | Commands |
| --- | --- |
| Build a benchmark | `se benchmark start` · `feedback` · `publish` · `se init` · `se check` |
| Evaluate an agent | `se run` · `se status` · `se trials` · `se artifacts` · `se download` |
| Evolve an agent | `se harness` · `se evolve start` · `se evolve versions` · `se evolve accept` |
| Use your own model | `se bridge start` · `status` · `list` · `stop` |
| Teach your coding agent | `se skills install` · `update` |
| Call workspace tools | `se tools search` · `read` · `call` |
| Keep trajectories private | `se trajectories import` |

Every command explains itself with `se <command> --help`. Help and messages are in Chinese.

## 🤖 Built for agents

- `--json` prints exactly one JSON document on stdout. On failure, stderr gets
  `{"error": {"code": ..., "message": ..., "request_id": ...}}`.
- `-q` prints only the result's ID, ready for a shell variable.
- `--no-wait` returns as soon as a run is accepted. Follow it later with `se status`.
- When a connection drops, `se` retries reads, and creates that carry an idempotency key, with the
  same key, so a retry does not start the same work twice.

<details>
<summary>Exit codes</summary>

| Code | Meaning |
| --- | --- |
| `0` | Done. |
| `1` | Done, and the result is a failure: a run you waited for failed or was cancelled, or `se check` found problems. |
| `2` | The command line or a local file is wrong. |
| `3` | No address or key, the config file cannot be read, or the service does not accept the key. |
| `4` | The service refused the request; the error code says why. |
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
se run my-benchmark@v1 --split train --model bridge/qwen:8b --harness my-agent@v1
se evolve start --name local-try --benchmark my-benchmark \
  --harness my-agent@v1 --model bridge/qwen:8b --effort fast
se bridge stop --model qwen:8b
```

- `--harness` names an OpenCode configuration in your workspace. Other agents cannot use a bridge.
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
`se bridge status` shows the bridges on this machine; `se bridge list` shows the models online
for your workspace.

## 🔒 Privacy

`se trajectories import` redacts an agent session where `se` runs, before saving it. In a
SuperEvolve cloud sandbox it saves to `~/files/trajectories`, where the hosted agent reads it;
`--into DIR` saves elsewhere. It removes provider API keys and tokens, passwords,
cookies, private keys, signed URLs, emails, mainland China mobile and ID card numbers, bank card
numbers, IPv4 addresses, names and postal addresses in labelled fields, home-directory user names,
embedded images, and any extra words you pass with `--words`. Numbered placeholders such as
`[已脱敏:secret#1]` keep the session readable.

Recognised formats (Claude Code, Codex, DSH and ATIF) are converted to
[Harbor](https://github.com/harbor-framework/harbor)'s ATIF by the `supereval-to-atif` converter,
which comes preinstalled in SuperEvolve's cloud sandboxes. Without it on your `PATH`, those formats
stop with `trajectory_converter_missing`. Any other UTF-8 text is stored redacted as it is. The rules live in [`rules.json`](src/superevolve_redaction/rules.json) and run on
[RE2](https://github.com/google/re2), so matching time stays linear in the input.

## ⚙️ Configuration

| Setting | Flag | Environment | Stored by `se login` |
| --- | --- | --- | --- |
| API address | `--api` | `SE_API` | yes |
| One service's address | `se login --service NAME=URL` | `SE_EVAL_API`, `SE_AUTOBENCH_API`, `SE_MOLT_API`, `SE_SESSIONS_API` | yes |
| API key | `se login --key` | `SE_KEY` | yes |
| Workspace | `--workspace` | `SE_WORKSPACE_ID` | no; the account's default workspace is used |

A flag wins over the environment, and the environment wins over the config file. The first
`se login` signs in to the hosted SuperEvolve. For another installation, pass `--api` and its
services with `--service`.

**Language.** `se` speaks Chinese when your system is set to Chinese and English otherwise.
`LC_ALL` or `LC_MESSAGES` decide when set, then on macOS the system language, then `LANG`;
`LC_ALL=en_US.UTF-8 se …` forces English. Error codes, exit codes and `--json` keys are the same
in both languages. Colours, aligned tables and questions appear only at a terminal; piped output
stays plain and stable.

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
