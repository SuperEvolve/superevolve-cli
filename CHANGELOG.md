# Changelog

`se` follows [Semantic Versioning](https://semver.org). Before 1.0, a minor release (0.2 → 0.3) may
rename or remove commands, flags, error codes, exit codes and `--json` fields; each such change is
listed under **Breaking** with its old and new form. A patch release (0.3.0 → 0.3.1) only fixes and
adds, and never breaks a command line that worked.

## Unreleased

## 0.6.6

### Fixed

- `se eval run --json` names the questions an evaluation leaves out (`left_out`). A question whose criteria were changed while the
  program that grades it was not is in the evaluation, and is said to be graded as before (`graded_as_before`), not left out.
- A question taken out of a benchmark on one computer no longer comes back from another that has its table open, and is gone there too.

## 0.6.5

### Changed

What a person does to a task's table is now one group, `se table`. The old names still work, say what they are
called now and are not listed in `--help`; they go away in 0.7.0.

| Was | Is |
| --- | --- |
| `se eval table` | `se table show` |
| `se benchmark review` | `se table review` |
| `se benchmark criteria` | `se table criteria` |
| `se eval score` | `se table score` |

`se benchmark push TASK` is `se benchmark publish TASK` now: every question with criteria is in, whether its answer was rated or
not, and the service gives the version its number. `se eval run` refuses with `materials_missing`, no longer `not_saved_yet`.

In what `se table criteria --add`, `--change` and `--remove` return, each of `scores` names its `column` too, beside `side`.

Tables are not kept on this computer any more. They are in the workspace, with the files of their answers; a command or an
open page has a copy only while it works on it. Signed out, or while the workspace cannot be reached, a table stays in
`~/.config/superevolve/tables` until the next command that gets through. What earlier versions kept in
`~/.config/superevolve/comparisons` is copied to the workspace table by table as it is opened, and that directory is left
as it is.

### Added

- `se table show TASK --json` returns what the table says under `table`: every row's task, standard answer, actual answers,
  criteria and scores, with the files of an answer and how each begins. `--row ROWS` prints some rows, with their answers in full.
- `--add`, `--change` and `--remove` need no `--row`: the change is made in every row it fits. Answers the table shows are
  scored on it even when they had no score before, in a table that has been scored.
- A table is a benchmark: there is no saving it as one. `se eval run TASK` and `se evolve start --benchmark TASK` use what it
  holds now, and the service makes a version of it when something uses it. `se benchmark publish NAME` makes one on purpose.
- `se benchmark question list|add|edit|rm NAME` works on single questions, several at once with `--from FILE.json`. A question
  somebody else changed meanwhile is a conflict and stays as it is.
- `se benchmark push DIR --to NAME` adds a directory's questions to a benchmark. Without `--version`, `se benchmark push DIR`
  makes a new one, and never writes to one that has the same name.
- Evaluations of a benchmark of yours are columns of its own table, two at once as well. One that is still going, or that runs the
  reference solution, is only shown (`kept: false`): no table `NAME-v1` is made of its questions any more.
- The `superevolve-table` skill holds the rules of the table. The other skills are short enough to be read whole, and keep
  what is seldom needed in `references/`.

### Fixed

- A change made in the table on the site could be undone by the next command on a computer where an evaluation of it had been
  opened: its older copy was taken for a change. What was not changed on this computer is never sent now, and one process at a time
  brings a table together.

## 0.6.4

### Added

- `se benchmark criteria TASK --row ROWS` prints the criteria of some rows. With `--add TEXT`, `--change CRITERION --to TEXT` or
  `--remove CRITERION` it changes that one alone, and scores again only what changed, only for the answers scored before.
- `se benchmark review TASK ROWS --use approved` puts the last answer rated good back as the standard one, in one row, several or `all`.

## 0.6.3

### Added

- What a question hands in is settled by its expected answer. `se benchmark preview` returns it as `hands_in`, lists
  questions whose text and expected answer name different files as `unclear`, and `se benchmark check` warns about files
  that would not be kept after a run.
- `se benchmark push` of a table declares those files (`artifacts` and `deliverables`), so they are kept.

### Fixed

- A question that is to hand in a file shows that file. When it was not handed in, the table names the missing file
  instead of showing the last words of the agent, and a run on your own computer counts it as not answered.

## 0.6.2

### Added

- In a conversation on superevolve.ai, `--skill DIRECTORY` with `--model-source own` sends that skill along: the
  person's computer gives it to that evaluation alone and installs nothing. New error code: `skill_name_taken`.

### Fixed

- `se eval run TABLE` on your own computer answers questions that are judged by a script of their own
  (`tests/test.sh`) instead of refusing all of them with `needs_environment`. Their answers are in the table and
  `scores_reason` is `no_criteria` until the table has criteria. Questions that need their own image are still refused.
- `se eval score` of a table without criteria names the command that writes them.
- A benchmark evaluated a split at a time fills one column of its table: `se eval table RUN` used to replace the
  answers of the split before it, and those questions showed as not run.

## 0.6.1

### Added

- In a conversation on superevolve.ai, `se eval run TABLE --harness codex|claude --model-source own` is answered by
  the person's own connected computer, with their account there. They allow each computer once, in the conversation;
  `se agent disconnect` takes it back. New error codes: `permission_needed`, `permission_refused`, `computer_offline`,
  `skill_not_there`, `computer_run_failed`. Other harnesses still return `own_computer`.
- `workspace_problem` says why a table could not be kept in the workspace, beside `workspace_reached: false`.

### Fixed

- A table made in a conversation on superevolve.ai is kept in the workspace, and its link opens there: it was a
  page of the machine in the cloud, which nobody could open.
- A benchmark being written is no longer reported as lacking who answered it.

## 0.6.0

### Added

- Signed in, `se eval table --task` keeps the table in your workspace: its pages, questions, what each run left
  and its plans. Another computer opens the same table, and the side panel on superevolve.ai shows its title,
  task names, types, expected answers and component packs, and the same ratings. Only what changed is sent; a
  part changed on two computers is put together field by field. The bytes of the files a run left stay on the
  computer they are on. Signed out, everything stays local, as before.
- A rating is kept by the reply and sent alone, whatever the size of its table: the console and every computer
  see it, and of two ratings of one reply the later stands. The page takes what changed elsewhere when it opens.
- `se eval table TASK --questions` gives an agent the questions of a table without any answer, and a file of
  `run` and `answers` puts what it answered into the table as a column of its own, beside the expected answers.
- `se benchmark preview DIR` saves a benchmark being written as a table whose expected answers can be rated, and
  `se benchmark push NAME --version V` makes a benchmark of its confirmed questions and says which it left out.
- `se eval run NAME` takes what is measured in four parts: `--model-source platform` (your credits, the default)
  or `own` (the account the agent is signed in with on this computer, never the platform's instead), `-m`,
  `--harness` and `--skill` (a name or a directory). Where it runs follows from them. `workbuddy` and `dsh` take
  the platform's models only. `--harness custom --command "..."` takes any program that reads a question from
  standard input and prints the answer. A question's files are put in its session, and one that needs an
  environment of its own to be judged is refused before anything starts.
- `se evolve start` takes the same four parts, `--skill` among them, and `--name` may be left out. Each version an
  evolution keeps is a column of its table; `se eval table SCENARIO` opens it. Held-out questions stay out of it.
- A cell with points and no answer is told under `must_fix` as `answer`, and the table is not handed over.
- A finished run becomes a column of its table, headed by the skill, the model and the agent, and scored on the
  same criteria as the others; the table opens with it. `se eval score` scores every column.
  `SE_CODEX_PROGRAM` or `SE_CLAUDE_CODE_PROGRAM` names the program to start.
- With a model of the platform, a local run first asks it one short question the way the agent will, and ends at
  once with the reason (`model_unavailable`) when the model takes no such calls.
- A question without a standard answer shows the answer you call good as its expected answer, in whichever table of
  the task you open. The last one called good stands; taking the rating back takes it away.
- A cell plays the audio a run left (mp3, wav, m4a, aac, ogg, opus, flac), as it shows an image or a video.
- A large table opens at once and is sent by the page's own process afterwards; a rating does not wait for it.

### Breaking

- `se evolve start --driver` is now `--harness`, and `--model bridge/<model>` is `--model-source own --model <model>`.
- A new table of a task is refused, and nothing is saved, unless each of its `runs` says what produced it:
  `"make": {"prompt": ..., "model": ..., "harness": ...}`. Before, it was saved and only told as missing.
- `se eval run --driver` is now `--harness`, and `-m bridge/<model>` is `--model-source own -m <model>` with
  `--agent`. A run that is waited for also fills its table.
- A table of a task is sent to your workspace when you are signed in. Before, only one with a rated cell was.

- One table per task, whatever fills it: `se eval table` takes one or two evaluation runs, a saved task, a
  JSON file or two sets of answers, and takes the place of `se compare`. What a file adds to a saved table
  is told by its own keys, so `--runs`, `--files` and `--workflow` are gone.
- `se benchmark review`, `se benchmark criteria` and `se eval score` go over a row, have the criteria
  written and have the answers scored, in place of `se compare --row`, `--rubrics` and `--scores`.

- Pairs of local works read without their names (`se compare --benchmark`). What was saved stays on disk and
  is no longer listed.

## 0.5.1

### Added

- In Codex, a text selected on the page of an evaluation's result or of a benchmark being written goes
  into the conversation's box with where it is from, as on the page of the skills. Nothing is sent.
- `se compare` shows two versions of the same rows side by side, with the original: from a JSON file,
  from stdin, or from two sets of saved answers. The page and the data stay on this computer, and every
  version is kept in `~/.config/superevolve/comparisons`. `--skill NAME` links a comparison to a skill,
  and `se compare --skill NAME` opens that skill's history.
- The page of the skills works offline, puts SuperEvolve first and lists the skills that have saved
  comparisons.
- The plugin has an icon in Codex.

### Fixed

- The SuperEvolve skills are reported as the plugin `se` in every agent. They were left out for agents
  that take no plugin, and a skill linked from a plugin's directory was reported without its plugin.

## 0.5.0

### Breaking

- `se eval run --ak tools=true` lets the evaluated agent find and call all of the workspace's tools, on
  any split. It replaces `--ak trial_tool=<JSON>`, one named tool on `train` with a cap, which is gone.
- `se tool search` and `se tool read` call `bocha.search-web` and `web.fetch`, the names `se tool list`
  shows. `web-search` and `web-read` are no longer tools: `se tool recover` takes the new names.
- `se tool list` and `se tool show` no longer print `category`, `tags` and `related`, which were the same
  for every tool.

### Added

- `se tool search --site www.gov.cn` searches one site alone. Give its full host: `www.gov.cn`, not
  `gov.cn`.

## 0.4.10

### Added

- An evaluation run started or read by an agent on your computer comes with `open`: the page of its
  result, to be shown beside the conversation with nobody signing in, and the tool that shows it
  (`open_in_codex` in Codex, `preview_start` in the Claude desktop app, the built-in browser elsewhere).
  `se` serves that page on 127.0.0.1, read-only, and stops after two hours without use.
- `se benchmark preview DIR` reads a benchmark being written on this computer: each task's question,
  reference answer and grading, and what is not written yet. For an agent it comes with `open`, a page
  that follows every change to the files; `se benchmark init` gives the same page. Nothing is uploaded.
- `se agent skills` run by an agent on your computer comes with `open`: a page of the skills its agents
  read, each with its SKILL.md, read on this computer and sent nowhere.
- `se` updates itself in the background, at most once in six hours, when it was installed as the binary
  release or with uv tool or pipx. `se update --auto off` or `SE_AUTO_UPDATE=0` stops it.
- A plugin for DeepSeek Harness (`runtime/dsh`) opens the result page beside its conversation.

### Fixed

- `se update` of an se installed with uv tool, pipx or pip has the new se take over the background process
  of `se agent connect`, which went on running the old one.
- A config file the agent's sandbox does not let `se` read is reported as `config_invalid`, not as a bug.
- `se benchmark check` passes a task whose reference solution scores above 0, where it asked for 0.2; a
  score under 0.2 comes with a warning. An open-ended task may leave out `solution/solve.sh`, and files
  nested under `tests/reference/` are no longer taken for a leaked answer.
- `se benchmark check` accepts Harbor's `public`, `no-network` and `allowlist` modes. It
  reports invalid network declarations before uploading tasks for sandbox or agent checks.

## 0.4.9

### Fixed

- `se tool show <name>` works again on a service that no longer answers `output_fields`; the field is gone
  from its `--json` too. Earlier versions fail there.
- `se benchmark list`, `show`, `pull` and `rm` name a version as its publisher wrote it (`0.2.0`),
  no longer by the service's own number (`v2`). `--json` is unchanged.

## 0.4.8

### Added

- `se` reports the commands it runs: the name, how it ended, how long it took and the services it called,
  never arguments, paths, files, output or conversations. It says so once first. `se telemetry off`,
  `SE_TELEMETRY=0` or `DO_NOT_TRACK=1` stops it; `se telemetry status` shows whether it is on.

### Fixed

- `se update` also moves `~/.local/bin/se` when the home directory is itself behind a symbolic link.

## 0.4.7

This release removes commands although it is a patch release: almost nobody used them outside.

### Breaking

- `se skill install`, `update`, `list` and `uninstall` are gone. The binary release holds the skills:
  `se agent setup` puts it into the agents on the computer, and `se update` keeps it current, from
  GitHub or a copy of the release in China, whichever answers sooner. Skills an
  older `se` installed beside the plugin are removed by their install record.
- `se benchmark push` and `se benchmark check` name things anew: `push` requires `--version VERSION`
  (it no longer counts versions up by itself), and `check` has three stages, `static`, `sandbox` and
  `agent`; `se benchmark check DIR` still means `sandbox`.
- `se eval run BENCHMARK` with nothing that says what works the tasks (`--agent`, `--driver`, `-m`,
  `--entrypoint`, `--ak`) is a usage error; it used to be a nop run, whose 0 reads like an agent's. Write
  `-t nop` for one. `--dry-run` names the type of run.
- `se benchmark pull` without `--version` takes the benchmark's default version, not the latest; ask for
  the latest with `--version latest`.
- `se benchmark author answer` and `author feedback` are one command, `author send JOB TEXT`.
- `se benchmark author review`, `push`, `restore` and `publish` are gone. Pull the finished tasks with
  `se benchmark author pull JOB`, edit them, and publish with `se benchmark push DIR --version VERSION`.
- `--max-target-score` defaults to 0.9 (was 0.8).

### Changed

- `se agent setup` run by an `se` installed from source says how to add the plugin.
- `se eval efficiency`, which scores benchmarks of `se` itself, is left out of the help; it still works.
- Installing and updating show where they are: a bar while `se update` downloads, the agents one to a line
  with how many skills each has, and the sign-in code on a line of its own above the link.

### Added

- A command under an earlier name (`se dataset`, `se run`, `se skill install`) is answered with the one that
  does its work now.
- `se agent setup` installs `se` and its skills in Claude Code, Codex, Cursor, Antigravity, Trae,
  WorkBuddy and DeepSeek Harness, whichever are on the computer.
- `se update` works for the binary release: it downloads the platform's version, checks its SHA-256,
  puts it into the agents that have `se`, and has it take over the background process.
- `se benchmark default NAME VERSION` sets the version served when none is named; `push --default` does
  the same for the version pushed.
- `se benchmark author pull` takes `--task` more than once, and `--passed`.
- The skill `superevolve-starter-benchmark` makes a first benchmark in minutes.

## 0.4.6

- `se agent connect` also finds DeepSeek Harness: `~/.dsh` (or `$DSH_HOME`) or its app, with the skills in
  `~/.dsh/skills` and `~/.agents/skills`. A service that does not take it yet still gets the other agents.

## 0.4.5

- `se agent connect` also reports where each skill was installed from: the plugin that brings it, or the
  GitHub repository (`owner/repo`) recorded in `~/.agents/.skill-lock.json`. Any other origin, such as a
  path on this computer, is not sent. `se agent skills --json` lists it as `source`.
- It sends the icon a plugin or skill declares (SVG or PNG inside its own directory, at most 64 KB), so
  the console shows it. A service that does not take icons yet is connected to as before.
- Opening one of your skills in the console shows its SKILL.md: the background process sends that one
  file when you open it, to you only, and the service deletes it after ten minutes. A SKILL.md that is a
  link to a file outside the skill's folder is not sent.
- Connecting again after an update replaces the background process an older `se` left running.

## 0.4.4

- Ship the SE entry skill and the benchmark, evaluation and evolution skills in both plugin formats.
- Build Linux releases on Debian 12 for compatibility with hosted sandboxes.

## 0.4.3

- Package native SE plugins with a private runtime, sign-in and bridge workers, and a checksum for each archive.

- Install the repository as `se@superevolve` in Codex or Claude Code. The skill and executable ship together and reuse a private environment.
- `se benchmark author start --dry-run --sample-dir DIR` creates a localized example alongside the preview. This does not submit a job.
- Material uploads run in groups of four, preserving input order and retry identity.

## 0.4.2

- `se connect --site URL --workspace ID` signs in when needed, registers the local agents,
  and returns skill counts. A verified connection on the same computer can be reused.
  Existing `se login` and `se agent connect` commands remain available.

## 0.4.1

### Added

- `se login --site URL` signs in at the site a console page belongs to. The sign-in page opens on that
  site, and `se` saves every service address the site gives with the key. A key saved from the same
  site is kept while it works; one saved from another site is never sent there, and it and that
  site's addresses are replaced. It refuses `--key`, `--api` and the `SE_KEY` and `SE_*API` variables
  (`usage`, exit 2), which would point `se` elsewhere.

## 0.4.0

### Breaking

- `se eval run --verifier-env KEY=VALUE` now returns `usage` (exit 2), including in dry runs.
  Use `--judge-model PROVIDER/MODEL` for the judge. Package other grading settings with the benchmark.

### Added

- Choose a platform judge from `se models` with `se eval run --judge-model` or when creating a
  scenario with `se evolve start --judge-model`. A scenario keeps the same selection through
  acceptance. Receipts show the selected judge. If the service accepts a request but does not
  confirm the requested judge, `judge_model_mismatch` (exit 4) identifies the submitted evaluation
  or the newly created scenario. In the latter case no evolution run is started.

## 0.3.1

### Added

- `se update`: installs the `se` the platform runs. `GET /v1/cli` (no key needed) names the version
  and the commit it was built at — the same build a member sandbox holds — and `se` installs
  `git+https://github.com/SuperEvolve/superevolve-cli@<commit>`: its own repository, at the commit
  the platform names — the answer chooses a commit, never a repository. The commit still decides the
  code, and GitHub serves any commit in this repository's fork network by its id, so `se` is as
  trustworthy as the platform it asks and the address it asks over. It installs the way this `se` was installed: `uv tool` (its path holds
  `/uv/tools/`), `pipx` (`/pipx/venvs/`), else `pip` of the running interpreter, which has to have
  pip in it (`installer_missing`). It then checks that the `se` on `PATH` says the new version, and
  fails with `update_unverified` when it does not. Already at the platform's version, or newer (it
  never goes back to an older se): it says so and exits 0. A member sandbox's own copy (`/opt/superevolve/`) is refused with `update_in_sandbox`
  (exit 4) — the platform hands out a sandbox with the `se` it runs — as is an install this user
  cannot write to (`update_unwritable`). A platform with no `/v1/cli` fails with
  `cli_version_unknown` (exit 5). It asks the platform `se` already uses (`se login`, or `SE_API`)
  and sends no API key: a key that stopped working is a reason to update, not a reason to be turned
  away.
- A once-a-day version check. `se` is on no package index, so the platform's answer is the only way
  an installed `se` learns it is behind. After a command has printed its own result, at most once a
  day, `se` asks `GET /v1/cli` and says one line on stderr when the platform's `se` is newer:
  `se 0.3.0 is older than the se the platform runs (0.4.0): run se update`. It asks nothing with
  `--json` or `-q`, nothing after `se update` (which has just asked), nothing when no address is
  set, and nothing in a member sandbox, whose `se` comes from the image the platform replaces. The
  day is kept in `~/.config/superevolve/version-note.json` (when it last asked and what it saw),
  beside the config file and never inside it; a note it cannot write is said
  (`version_note_unwritable`) and changes nothing else. A check that fails says so in one line with
  its error code, counts as the day's check, and leaves the command's own result and exit code
  alone.
- `se agent connect`, `se agent status`, `se agent disconnect`: show the agents on this computer
  (Claude Code, Codex, Cursor, Antigravity, Trae) and the name and description of each skill they
  read in the web console, kept online in the background. Needs a service that has
  `/v1/local-agents`.

## 0.3.0

One name per concept, singular command groups, `se login` in the browser, and a first task that runs
on the default runtime.

### Breaking

Every old command and flag below is gone; there are no aliases. Write the new form.

| 0.2 | 0.3 |
| --- | --- |
| `se dataset push DIR` | `se benchmark push DIR` |
| `se dataset pull NAME --to DIR` | `se benchmark pull NAME -o DIR` |
| `se dataset import SOURCE` | `se benchmark import SOURCE` |
| `se dataset sync NAME` | `se benchmark sync NAME` |
| `se dataset list` | `se benchmark versions` (no name: every version of each benchmark you uploaded) |
| `se dataset show NAME` | `se benchmark versions NAME`; the archive sha256 and split source of uploaded versions are in `se benchmark versions --json` |
| `se dataset rm NAME` (deleted every version) | `se benchmark rm NAME --all` |
| `se dataset rm NAME --version V --yes` | `se benchmark rm NAME --version V` (`--yes` is gone) |
| `se bench` | `se benchmark list` |
| `se bench NAME` · `se bench NAME --tasks` · `--metadata` | `se benchmark tasks NAME` · `se benchmark tasks NAME --metadata` |
| `se bench NAME --task TASK` | `se benchmark show NAME TASK` |
| `se init DIR` | `se benchmark init DIR` |
| `se check DIR` | `se benchmark check DIR` |
| `se benchmark start` · `status` · `list` · `answer` · `feedback` · `comments` · `tasks` · `show` · `pull` · `restore` · `publish` · `cancel` · `review` | `se benchmark author start` · … (the same actions, under `author`) |
| `se benchmark push TASK_DIR` (a draft) | `se benchmark author push TASK_DIR` |
| `se benchmark push DIR --name NAME` (a benchmark directory) | `se benchmark push DIR --name NAME` |
| `se benchmark pull JOB --to DIR` | `se benchmark author pull JOB -o DIR` |
| `se benchmark start --target-agent D --target-harness A` | `se benchmark author start --target-driver D --target-agent A` |
| `se benchmark review waive` | removed: `se benchmark author review show` prints the console page where a member waives a defect |
| `se run` | `se eval run` |
| `se status` · `se trials` · `se cancel` · `se artifacts` | `se eval status` · `se eval trials` · `se eval cancel` · `se eval artifacts` |
| `se tasks` (the runs you started) | `se eval list` |
| `se download RUN --out DIR` | `se eval download RUN -o DIR` |
| `se run --agent DRIVER` | `se eval run --driver DRIVER` |
| `se run --harness AGENT` | `se eval run --agent AGENT` |
| `se harness …` | `se agent …` (list, versions, show, pull, push, candidate, import, sync) |
| `se harness push|import|sync --agent DRIVER` | `se agent push|import|sync --driver DRIVER` |
| `se harness pull REF --to DIR` | `se agent pull REF -o DIR` |
| `se agents list|show|clone|pull` | `se plaza list|show|clone|pull` |
| `se agents clone NAME --agent DRIVER` | `se plaza clone NAME --driver DRIVER` |
| `se agents pull REF --to DIR` | `se plaza pull REF -o DIR` |
| `se evolve start --harness A --agent D --harness-dir DIR` | `se evolve start --agent A --driver D --agent-dir DIR` |
| `se evolve guidance SCENARIO` | `se evolve comments SCENARIO` (sent with `se evolve feedback`, as in `se benchmark author`) |
| `se evolve accept show ID --wait` | `se evolve accept show ID --watch` |
| `se evolve accept download ID --out FILE` | `se evolve accept download ID -o FILE` |
| `se skills …` | `se skill …` |
| `se tools …` | `se tool …` |
| `se trajectories import PATH --into DIR` | `se trajectory import PATH -o DIR` |

Behaviour that changed:

- `se eval run`: `--driver`, `-m`, `--agent`, `--entrypoint` or `--ak` make an agent run. Before,
  only `-t agent` did, and `se run bench --harness my-agent` went out as a nop run that never ran the
  agent. With `-t nop` or `-t oracle` such an option is now a usage error (exit 2).
- `se login` never asks for a key at the terminal. Without `--key`, `SE_KEY` or a saved key it signs
  in through the browser and creates a personal API key for this computer (see Added); it waits for
  the approval until the code expires, so an agent or CI job gives it a key instead.
- `se login` and `se whoami` show the account's name only; the type, slug and id stay in `--json`.
- Error lines start with `Error:` (`错误：` in Chinese) instead of `se:`; in Chinese that also ends
  the doubled `se: se 没有…`. `--json` errors are unchanged.
- Notices go to stderr before the result or error: a text line `Notice: …`, or with `--json` a line
  `{"notice": {"code": ..., "message": ...}}`. With `--json`, the error is the last line of stderr.
- A key the service no longer accepts (`invalid_api_key`) is reported in the system language with
  what to do: run `se login`, or, when `SE_KEY` is set, give it a working key. The code, request id
  and exit code (3) are unchanged; the service's own sentence is no longer shown.
- Every request names `se`: `User-Agent: se/<version> (<system> <machine>)`, so the sign-in page
  shows which program asks. `X-SE-Client` is unchanged.
- `trajectory_converter_missing` exits 2 instead of 70: converting Claude Code, Codex, DSH and ATIF
  sessions is only available in the cloud, where `supereval-to-atif` is preinstalled.
- `se benchmark init` writes a different example task (see Added).

### Added

- `se login` in the browser: the OAuth device authorization grant (RFC 8628). `se` prints the link
  with the code in it and the code to compare with the page, opens the link when there is a screen,
  polls at the interval the service asks for (5 seconds more after each `slow_down`), and then
  creates a personal API key named after this computer. It then says who approved the sign-in:
  `Signed in as ada@example.com (account Acme)` (`user.email` in `--json`), so a code someone else
  approved shows an email that is not yours. A denied or expired sign-in fails with `login_denied`
  or `login_expired`, and any other refusal of the sign-in service with `login_failed` and its own
  description (exit 3). `SE_KEY`, `--key KEY` and `--key -` work as before, and a key already saved
  is checked as before; only a saved key the service no longer accepts makes `se login` sign in
  again, and it says so.
- `se logout`: the saved key revokes itself at the address it was saved with, then `se` removes it
  from the config file. A key the service no longer accepts is removed too, and the result says so.
  A key only in `SE_KEY` is not `se`'s to revoke: `se logout` says it is still set.
- `se credits`: the account's credit balance.
- `se doctor`: config, address, key, the key's validity, each service, the workspace, git and the
  version, each passing or failing (exit 1 when any fails).
- `se completion bash|zsh|fish`: shell completion, answered from the live command tree.
- `se skill list` and `se skill uninstall`.
- `se evolve accept install --target opencode`: OpenCode's user directory
  (`$XDG_CONFIG_HOME/opencode`) or a project's (`AGENTS.md`, `.opencode/`, `opencode.json`), placed
  the way SuperEval's OpenCode driver places a bundle in an evaluation.
- `--wait` on every long job's start (`se benchmark author start`, `se evolve start`,
  `se evolve accept submit`; `se eval run` waits by default) and `--watch` on every status
  (`se eval status`, `se benchmark author status`, `se evolve status`, `se evolve accept show`).
  A watched job that fails or is cancelled exits 1.
- `se benchmark init --environment REF` writes `environment/se-environment.json` naming a prepared
  environment (`se environments` lists them). Without it, the example task has no Dockerfile, runs
  on the default runtime with its input in `/app`, and grades with a model judge through
  SuperEval's managed judge (`OPENAI_API_KEY`, `OPENAI_BASE_URL`, `JUDGE_MODEL` in `[verifier.env]`).
- `se benchmark push` and `se benchmark import` without `splits.json` or `--auto-split` say, before
  uploading, that the service splits 60/20/20 with test held out, that a task keeps its split once
  pushed, and how to choose (`--auto-split train=1`, or `splits.json`).
- `se eval run --agent NAME` says when a directory named NAME is here: NAME still means the
  workspace's agent, and `./NAME` uploads the directory.

### Fixed

- `se eval run --agent AGENT` alone (0.2: `--harness`) ran a nop run.
- `se whoami` lines up its values in Chinese as in English.
- The Chinese error line no longer reads `se: se 没有…`.
- The README no longer says help is in Chinese only: help and messages follow the system language,
  English or Chinese, as they already did.
- The driver help no longer says claude and codex need a Dockerfile: dsh runs on the default
  runtime, and the other drivers need every task to name a prepared environment that lists them.
  A task image of your own needs custom task images, which neither hosted site has enabled yet.

### Removed

- The aliases and names listed under Breaking.
- `se benchmark review waive`: waiving a defect is a member's decision in the console.
- From `--help` (they still work): `se conversations`, `se skill sync --package-dir`,
  `se login --service` and `se login --console`.
