<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/banner-zh-dark.svg">
    <img alt="SuperEvolve CLI：为 AI 智能体出题、评测和进化" src=".github/assets/banner-zh-light.svg" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/SuperEvolve/superevolve-cli/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/SuperEvolve/superevolve-cli/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white">
  <a href="LICENSE"><img alt="许可：Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-FF5500"></a>
  <a href="https://superevolve.ai"><img alt="官网：superevolve.ai" src="https://img.shields.io/badge/web-superevolve.ai-18181B"></a>
</p>

<p align="center">
  <a href="README.md">English</a> · <b>简体中文</b>
</p>

`se` 是 [SuperEvolve](https://superevolve.ai) 的命令行客户端。为智能体要做的工作出一套评测集，在云端沙盒里给它打分，让
SuperEvolve 去找更好的配置；新版本和在用版本比过分，再由你决定是否换上。这一切可以自己动手，也可以交给你的编程智能体。

<p align="center">
  <img alt="se eval run 用 DSH 驱动在一套评测集的四道 train 题上评测，se eval trials 用表格列出每道题的得分和模型积分" src=".github/assets/demo-zh.svg" width="100%">
</p>

## ✨ 亮点

- 🧪 **从真实工作出题。** AutoBench 按你的需求起草题目，你来审题、评论、发布版本。
- ☁️ **云端沙盒评测。** Claude Code、Codex、OpenCode、DSH 或你自己的 ACP 适配器，用平台提供的模型。
- 🧬 **进化由你批准。** 在 train 上试改动，在 dev 上给每一版打分；新版本只有你批准后才会换上。
- 🤖 **为智能体而生。** 每个命令都支持 `--json`，退出码固定，重试安全，并为 Claude Code、Codex、Cursor 提供技能。
- 🔌 **自带模型。** 云端的 OpenCode 可以用只有你的机器连得到的模型作答。
- 🔒 **默认保护隐私。** 会话记录在运行 `se` 的机器上先脱敏，再保存。

## 🔁 工作方式

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/loop-zh-dark.svg">
    <img alt="SuperEvolve 的闭环：出题、评测、进化、在留出的题上验收，每个新版本再走一轮" src=".github/assets/loop-zh-light.svg" width="100%">
  </picture>
</p>

## 📦 安装

### 二进制插件（推荐）

在控制台选择连接本机智能体，运行页面给出的一行命令。它会下载适合本机的版本、核对 SHA-256、把 `se` 和技能装进找到的智能体（`se agent setup`），再登录并连接。无需另装 Python 或 uv。

手动安装时，从[发布页](https://github.com/SuperEvolve/superevolve-cli/releases)取当前系统和处理器的压缩包及同名 `.sha256` 文件，核对校验和，解压到 `~/.local/share/superevolve/binary`（Windows 为 `%LOCALAPPDATA%\SuperEvolve\binary`），然后运行：

```bash
~/.local/share/superevolve/binary/se-<版本>-<系统>-<架构>/bin/se agent setup
```

Claude Code 和 Codex 装上插件 `se@superevolve`；Cursor、Antigravity、Trae、WorkBuddy 和 DeepSeek Harness 的技能放进各自的技能目录。`~/.local/bin/se` 指向这个 `se`，那里已有别的 `se` 时不改动。在智能体里新开会话即可使用技能。以后用 `se update` 整体换成平台运行的版本。

<details>
<summary>从源码构建当前平台的插件</summary>

```bash
uv sync --frozen --no-dev
uv pip install pyinstaller==6.22.3
uv run --no-sync python scripts/build_binary.py dist/native
uv run --no-sync python scripts/verify_binary.py dist/native
```

</details>

### 从 Git 安装源码版插件

选择一种方式安装 `se@superevolve`。插件同时提供 `se-cli` 技能与 `bin/se` 命令。首次运行需要 uv、可写的插件目录和依赖下载权限。之后复用插件独立的 Python 环境。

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

安装后新开会话，请智能体用 SE 预览需求。插件不会自动授权，也不会替换系统命令。

### 单独安装命令行

需要 Python 3.12 或更新版本。

```bash
uv tool install git+https://github.com/SuperEvolve/superevolve-cli
```

<details>
<summary>其他安装方式</summary>

```bash
pipx install git+https://github.com/SuperEvolve/superevolve-cli
pip install git+https://github.com/SuperEvolve/superevolve-cli
```

</details>

这样只装命令行，不含技能。

各种装法都用 `se update` 保持最新：平台会告诉 `se` 它当前运行的版本，也就是成员沙盒里的那一版，`se` 从**自己的仓库**取这一版，按你当初的安装方式装上。它问的是你已经在用的那个平台地址（来自 `se login` 或 `SE_API`），不发密钥，所以密钥失效的人照样能升级。每天一次，在你的命令打印完结果之后，`se` 去问一下，自己旧就在标准错误上说一行。`--json`、`-q`、成员沙盒里、没有配置地址时都不问；查询本身失败也只说一行，别的什么都不变。

## 🚀 快速上手

先要有 SuperEvolve 账户。评测、出题和进化消耗工作区的积分。

```bash
# 1. 登录。se 打印带验证码的链接和验证码本身，并在浏览器中打开链接；核对网页上的验证码一致后确认。
#    se 随后为这台电脑创建一把个人 API 密钥，存进 ~/.config/superevolve/config.json（只有自己能读），
#    并打印确认登录的邮箱。再检查各项是否正常。
se login
se doctor

# 2. 把 se 和技能装进这台电脑上的智能体（仅二进制版）。
se agent setup

# 3. 看看能用什么。
se benchmark list
se models
se credits

# 4. 在一套评测集的三道题上评测智能体。
se eval run my-benchmark@v1 --split train --driver dsh --limit 3

# 5. 自己写一道题，在云端检查，再推送成评测集。
se benchmark init my-bench/task-001
se benchmark check my-bench/task-001
se benchmark push my-bench --version 0.1.0 --auto-split train=1

# 6. 让 AutoBench 按你的需求出题，等到它需要你时返回。
se benchmark author start --title "客服分流" --driver codex --count 8 --requirements @spec.md --wait

# 7. 拿一套评测集进化工作区里保存的智能体。
se evolve start --name first-try --benchmark my-benchmark --agent my-agent@v1 --effort fast
```

同一个业务目标复用一套评测集。只改提示词或被测程序就重跑原版本，改题或判分器用同名新版本。上传前用 `se benchmark push my-bench --version 0.1.0 --purpose regression --dry-run --json` 核对已有题目标识和切分。显式指定 regression 或 comparison 且未写 `--name` 时，若将新建一套同题评测集，命令会停止上传。题目标识相同不保证内容相同，分组冲突时不要改写留出题。

回归、横向对比和进化使用不同切分。新建时，`benchmark author start` 从标题和需求判断，`benchmark push` 与 `import` 从说明判断。全量回归和对比只用一组 train，进化保留 train/dev/test（60/20/20）。已有分组和手动比例优先，未识别用途沿用服务默认值。可用 `--purpose regression|comparison|evolution` 明确用途。

`benchmark init` 默认跟随系统语言，`benchmark author start` 先看用户需求。两者均可用 `--language zh` 或 `--language en` 指定题目语言。出题前用 `se benchmark author start --driver claude --title QA --requirements "客服全量回归测试" --dry-run --json` 预览，不启动作业。

`se agent skills --kind codex --output skills.json` 直接把本人连接的 Codex 技能写成 JSON，省略 `--kind` 查询本人全部智能体。

把 `my-benchmark` 和 `my-agent` 换成你工作区里的名字。

`se login` 从不在终端里提问。智能体或 CI 改为直接给密钥：环境变量 `SE_KEY`、`--key 密钥`，或用 `--key -` 从标准输入读。账户 API 密钥在控制台的[设置 → 密钥与权限](https://www.superevolve.ai/console/settings?tab=keys)新建。`se logout` 作废保存的密钥，并把它从配置文件删除。

`se benchmark init` 生成的题不需要自己的镜像：输入文件在默认运行环境里放到 `/app`，判分时通过 SuperEval 托管的判分模型提问（`[verifier.env]` 写明 `OPENAI_API_KEY`、`OPENAI_BASE_URL` 和 `JUDGE_MODEL`）。加 `--environment 引用` 时改为指定一个预置环境，写入 `environment/se-environment.json`；`se environments` 列出工作区能用的引用。

题目需要模型判分时，可在 `se eval run` 或新建项目的 `se evolve start` 中加 `--judge-model 供应商/模型名`，填写 `se models` 列出的平台模型完整标识。用平台默认模型或全靠规则判分时省略这个参数。进化和验收沿用项目创建时的判分模型。评测回执中的 `eval_run.manifest.judge_model_snapshot` 记录选定的模型，部分题目可能无需调用。判分脚本从平台注入的 `JUDGE_MODEL` 读取模型名。

在 `task.toml` 的 `[environment]` 中设置 `network_mode`。`public` 使用普通联网，`no-network` 适合离线脚本，`allowlist` 配合 `allowed_hosts` 指定允许访问的主机，例如 `["api.example.org", "*.example.net"]`。在沙盒内调用模型的智能体需要访问推理中继。用 `se benchmark check static <目录>` 在本地检查配置，服务端在执行时落实网络限制。

## 接入本机智能体

从工作区复制接入指南中的命令，站点和工作区编号以指南为准。

```bash
se connect --site https://your-site.example --workspace WORKSPACE_ID
```

需要授权时在浏览器确认。命令核对在线设备归属后可复用连接，回执列出工作区和每个智能体的技能数。平时只同步技能名称、描述、范围、来源和图标；你在控制台点开一个技能时，才发送它的 `SKILL.md`。加 `--no-autostart` 可关闭登录系统后自动连接。旧版不识别命令时先升级，原来的 `se login` 和 `se agent connect` 仍可用。

## 🧭 命令一览

| 目标 | 命令 |
| --- | --- |
| 登录和检查环境 | `se login` · `logout` · `whoami` · `credits` · `doctor` |
| 保持 se 最新 | `se update` |
| 编写评测集并管理版本 | `se benchmark init` · `check` · `push` · `pull` · `import` · `sync` · `versions` · `diff` · `checks` · `rm` |
| 看看能跑什么 | `se benchmark list` · `show` · `tasks` · `se models` · `se environments` · `se runtimes` |
| 让 AutoBench 出题 | `se benchmark author start` · `status` · `answer` · `feedback` · `comments` · `publish` |
| 评测智能体 | `se eval run` · `status` · `trials` · `list` · `artifacts` · `download` · `cancel` |
| 管理工作区的智能体 | `se agent list` · `pull` · `push` · `import` · `sync` · `se plaza list` · `clone` |
| 进化智能体 | `se evolve start` · `status` · `feedback` · `comments` · `versions` · `se evolve accept` |
| 用自己的模型 | `se bridge start` · `list` · `status` · `stop` |
| 教会编程智能体 | `se agent setup` |
| 调用工作区工具 | `se tool search` · `read` · `call` |
| 轨迹不外泄 | `se trajectory import` |
| 在 shell 里补全命令 | `se completion bash` · `zsh` · `fish` |

每个命令的细节见 `se <命令> --help`，中英文都有（见“配置”中的界面语言）。命令组用单数（`se benchmark`、`se agent`），单纯的列表用复数（`se models`、`se environments`、`se runtimes`、`se credits`）。在 `se eval run` 里，`--driver` 是负责运行的程序（dsh、claude、codex、opencode、custom），`--agent` 是被运行的智能体：工作区里保存的智能体，或写成路径的本地目录（`./my-agent`）。给了任何智能体参数就是 agent 运行。从 0.2 升级？[更新日志](CHANGELOG.md)列出了每个旧命令和它的新名字。

**命令补全。** bash：在 `~/.bashrc` 加上 `eval "$(se completion bash)"`。zsh：在 `~/.zshrc` 加上 `eval "$(se completion zsh)"`。fish：`se completion fish > ~/.config/fish/completions/se.fish`。

### 在本地并排查看两版结果

一个插件包包含命令、五个 Skill 和本地面板。全程使用包内的 `bin/se`。两批回答直接用 `se compare BEFORE AFTER --title TITLE --skill NAME --change CHANGE --json`。两侧各是一个 JSON 文件或装着它们的目录，每份写 `{"question": "…", "reply": "…", "complete": true}`。按文件名和完整题面核对，未完成或题面不同会停止。无需另外生成 HTML。

已有对比文件也可带 `--skill NAME` 和 `--change CHANGE`。关联多个技能就重复指定 `--skill`。用 `se compare --skill NAME --json` 查看该技能的本机历史。只对有明确来源的记录建立关联，同名任务和回答中提到的技能不自动关联。关联说明保存在原对比旁，不改原答，不代表安装或实际加载。

运行 `se compare FILE --json`，或用 `se compare - --json` 从标准输入读取。按返回的 `open` 打开本机侧栏。每行完整显示原文和两版输出。输入示例

```json
{"title":"命名对比","columns":["原名","改前","改后"],"rows":[{"original":"guide","before":"使用指南","after":"部署指南","group":"文档","context":"工作区 A"}]}
```

每行需提供 `original`、`before` 和 `after` 三段文本。可选的 `group` 用于筛选，`context` 显示在原文下方。`title` 和 `columns` 也可省略。命令无需登录，页面和数据均由本机提供，不检查更新、不上报。页面闲置两小时后关闭，版本保存在本机 `~/.config/superevolve/comparisons/`。运行 `se compare --json` 可重新打开。首次用 `se compare FILE --task flame-naming --title 小火花命名 --json`，后续保存沿用 `--task flame-naming`，重新打开用 `se compare --task flame-naming --json`。左右列头选择同题记录。新业务题加 `--scope validation` 保留在评测结果。用 `se compare --task ID --workflow FILE --json` 关联[本机资料](skills/superevolve-eval/SKILL.md)。沿用原始对比，查看评分偏好、评测集、实际结果、进化候选及验收决定。历史能回看合并表，资料不触发云端操作。列头可以切换逐题参考、实际交付或某条记录，未覆盖的题显示「未测试」。同一题沿用 `case_ids` 和原始输入，展示来源写入 `columns`，实测交付状态写入 `context`。历史判分复核加 `--scope audit`，只进历史。未指定标识时沿用旧版按标题分组。重复打开相同内容不会新增版本。可选的顶层字段 `guidance` 用来预填「引导提升」里的改进要求。可以编辑后复制到主对话，不会自动发送。

可选的顶层字段 `artifacts` 是本版产物的数组。每项提供唯一短名称 `name` 和 Markdown 正文 `content`。可在三列对比上方预览、复制或下载。首次补充产物保留原版本，已有产物不可覆盖。

## 🤖 为智能体设计

- `--json` 在标准输出只输出一个 JSON 文档。出错时，标准错误输出 `{"error": {"code": ..., "message": ..., "request_id": ...}}`。
- 提示（推送会怎样切分、登录链接）写到标准错误；带 `--json` 时是一行 `{"notice": {"code": ..., "message": ...}}`，标准输出只放结果。
- `-q` 只输出结果的编号，方便存进 shell 变量。
- `se` 从不提问。每个长时间任务的启动命令都有 `--wait`，查看状态的命令都有 `--watch`（`se eval run` 默认就等；`--no-wait` 在评测被接受后立刻返回）。等待中连不上服务时，会给出接着等的命令。
- 连接断开时，`se` 会重试读取，以及带幂等键的创建（用同一个键），重试不会把同一件事做两遍。

<details>
<summary>退出码</summary>

| 退出码 | 含义 |
| --- | --- |
| `0` | 完成。 |
| `1` | 完成，但结果是失败：等到结束的任务失败或被取消，`se benchmark check` 查出了问题，或者 `se doctor` 有检查项未通过。 |
| `2` | 命令行或本地文件写错了。 |
| `3` | 没有接入地址或密钥，配置文件读不了，或者服务不认这把密钥。 |
| `4` | 请求被拒绝，原因看错误码：服务拒绝，或者 `se` 自己不该在那里动手（在成员沙盒里运行 `se update`）。 |
| `5` | 服务出错或没有应答，稍后重试同一命令可能成功。 |
| `6` | 下载的内容和摘要对不上，或者用不了。 |
| `70` | `se` 自身的问题。 |
| `130` | 被中断。已经在云端开始的工作会继续。 |

</details>

## 🔌 让云端 OpenCode 用你的模型

平台在云端用固定版本的 OpenCode 跑你的配置、题目和判分，模型在你这台机器上应答。在能连到 OpenAI 兼容接口的机器上启动一个连接：

```bash
se bridge start --model qwen:8b --base-url http://127.0.0.1:11434/v1
se eval run my-benchmark@v1 --split train --model bridge/qwen:8b --agent my-agent@v1
se evolve start --name local-try --benchmark my-benchmark \
  --agent my-agent@v1 --model bridge/qwen:8b --effort fast
se bridge stop --model qwen:8b
```

- `--agent` 写工作区里的 OpenCode 智能体。其他驱动用不了本机连接。
- 接口地址和供应商密钥都留在本机。远程接口要用 HTTPS，HTTP 只限本机回环地址。供应商要密钥时，加 `--api-key-env MY_PROVIDER_KEY`，并在本机设好这个变量。
- 上传的配置里不要放供应商设置、凭据和无关文件。
- 只有模型请求（包括其中的题目内容）会发到你的接口。
- 你自己的推理不收费；沙盒时长、平台判分和进化分析按实际用量计费。
- 留出切分、正式验收和出题质检不能用本机连接。
- 评测最多等连接上线五分钟。请求进行中连接断开，这次评测失败，不给分。

想让网页控制台也用上这个连接，启动时加 `--member-key-env SE_MEMBER_KEY`，用 **设置 → 密钥与权限** 里的成员密钥。这把密钥也能打开你自己的托管会话。
`se bridge list` 向云端查询当前工作区在线的自带模型（来自任意电脑）；`se bridge status` 和 `se bridge stop` 只看本机启动的连接。

## 🔒 隐私

`se trajectory import` 在运行 `se` 的机器上先脱敏，再保存智能体的会话记录。在 SuperEvolve 云端沙盒里默认存到 `~/files/trajectories`，托管的智能体从那里读；用 `-o` 可以存到别处。会去掉各家供应商的
API 密钥和令牌、密码、Cookie、私钥、签名链接、邮箱、中国大陆手机号和身份证号、银行卡号、IPv4 地址、带标签字段里的姓名和地址、家目录里的用户名、内嵌图片，以及你用
`--words` 给出的词。替换成 `[已脱敏:secret#1]`
这样带编号的占位符，会话仍然读得懂。

认得的格式（Claude Code、Codex、DSH 和 ATIF）由 `supereval-to-atif` 转换器转成
[Harbor](https://github.com/harbor-framework/harbor) 的 ATIF，这个转换器预装在 SuperEvolve 的云端沙盒里，转换只能在那里进行：`PATH`
上没有它的电脑上，这几种格式会以 `trajectory_converter_missing` 停下（退出码 2）；其他 UTF-8 文本脱敏后原样保存。规则在 [`rules.json`](src/superevolve_redaction/rules.json)，用 [RE2](https://github.com/google/re2)
执行，匹配耗时与输入长度成线性关系。

**`se` 会上报什么。** 除本地对比等不参与上报的命令外，上报内容包括：命令名、是否只看了帮助、退出码和错误码、开始时间和用时、调用过的服务（接口、次数、最后的状态码和请求编号）、
所在的智能体、该智能体对话编号的摘要，以及 `se` 的版本。参数、名称、路径、文件、输出和对话内容都不上报。记录发到 `se` 配置的接入地址，记在你的账户和工作区下，
保留 180 天，由单独的进程在命令结束后发送。第一次上报前 `se` 会说明一次。要关闭，运行 `se telemetry off`，或设置 `SE_TELEMETRY=0`、`DO_NOT_TRACK=1`；`se telemetry status` 查看是否开启。

## ⚙️ 配置

| 设置 | 参数 | 环境变量 | `se login` 是否保存 |
| --- | --- | --- | --- |
| 接入地址 | `--api` | `SE_API` | 是 |
| 单个服务的地址 | | `SE_EVAL_API`、`SE_AUTOBENCH_API`、`SE_MOLT_API`、`SE_SESSIONS_API` | 是 |
| 密钥 | `se login`（浏览器）、`se login --key` | `SE_KEY` | 是 |
| 工作区 | `--workspace` | `SE_WORKSPACE_ID` | 否，默认用账户的默认工作区 |

参数优先于环境变量，环境变量优先于配置文件。没有设置地址时，`se login` 登录 SuperEvolve 正式站；其他站点用 `se login --site <控制台网址>`，在那个站登录，并保存它给出的全部服务地址。没有控制台可登录时，用 `--api` 指定地址（服务地址不同的，再用 `SE_*_API` 环境变量指定）。

配置文件旁边还有 `~/.config/superevolve/version-note.json`：记着上次什么时候问过平台、问到的是哪一版，一天最多问一次（查询失败也算当天问过）。删掉它只会让下一条命令重新问一次。

**界面语言。** 系统设成中文时 `se` 说中文，其他情况说英文。先看 `LC_ALL`、`LC_MESSAGES`，macOS 再看系统语言，最后看 `LANG`；想强制英文就用 `LC_ALL=en_US.UTF-8 se …`。错误码、退出码和 `--json` 的字段两种语言都一样。颜色和画线表格只在终端里出现，管道和文件里的输出保持纯文本、版式不变。

## 🏷 版本规则

`se` 遵循[语义化版本](https://semver.org/lang/zh-CN/)。1.0 之前，次版本（0.2 → 0.3）可能改名或删除命令和参数，[更新日志](CHANGELOG.md)会在 **Breaking** 下逐条列出旧写法和新写法；修订版本（0.3.0 → 0.3.1）不会让已有命令行失效，0.4.7 除外。错误码、退出码和 `--json` 字段也只在次版本里变化，同样逐条列出。

`se update` 装的是本仓库在平台指定提交上的代码，二进制版则取该版本的发布包并核对随它发布的 SHA-256；平台的回答只决定装哪一版，决定不了从哪个仓库装（但提交本身决定装的是什么代码，所以这件事可信到什么程度，取决于你配置的平台地址可信到什么程度）。沙盒里的 `se` 不从里面升级（`update_in_sandbox`）：平台发的沙盒里就是它运行的那一版，版本变了平台会换一台。平台太旧、说不出自己运行哪一版时报 `cli_version_unknown`，不会当作没事发生。

## 🛠 开发

```bash
uv sync --group test
uv run pytest -q
uv build --wheel
```

给人看的文字在代码里用英文写进 `_()`，中文在 `src/superevolve/locale/zh/LC_MESSAGES/superevolve.po`。改了这类文字后运行 `uv run python scripts/catalog.py`，按它的提示补上中文；目录和代码对不上时测试会失败。

| 路径 | 内容 |
| --- | --- |
| `src/superevolve/` | `se` 命令及其子命令 |
| `src/superevolve_sdk/` | `se` 内部使用的接口客户端，`_generated/` 是按公开接口契约生成的模型。只供 `se` 内部使用，任何版本都可能变化 |
| `src/superevolve_redaction/` | RE2 脱敏引擎和规则 |
| `tests/` | 三者的测试，对着接口的仿真跑 |

`src/superevolve_sdk/_generated/` 和 `src/superevolve_sdk/_contract.py` 由公开接口契约生成，`src/superevolve_redaction/rules.json` 与网页控制台共用。这些文件由维护者同步，不要手改。

## 📄 许可

[Apache-2.0](LICENSE)

<br>

<p align="center">
  <sub>由 SuperEvolve 团队用 🔥 打造 · <a href="https://superevolve.ai">superevolve.ai</a></sub>
</p>

评测和进化提交后，打开输出里的侧边栏链接即可查看指定运行。JSON 使用 `console_url` 和 `console_path`。未配置控制台地址时只有相对路径，使用 `SE_CONSOLE` 指定站点。

`se eval coverage RUN --plan plan.json` 对比选题、已出分的不同题目和预期业务范围。例如 `{"查询":["query-1"],"断线恢复":[]}` 将标出还没设计的断线恢复测试。出分包括零分，不代表做对。未给计划时只按当前可见分组的题目元数据统计，不能据此断言业务全面。预览需求再生成样题用 `se eval efficiency RUN --workflow preview-init --target-seconds 20`，两步必需操作都不计探索。

本地目录的 `benchmark.toml` 可以设置 `title_zh`、`title` 和 `description`。标题说明要验证的用户任务，编号仍供命令和历史链接使用。内部验收的生成器应在根目录创建空文件 `.se-acceptance`，只在本机运行。当前命令行拒绝对该目录及其子目录执行云端检查和推送。

### 在 Codex 里查看结果

运行 `python3 scripts/build_se_plugin.py /tmp/se` 打包本仓库的 CLI 和全部内置技能（二进制包与插件都包含 `se-cli` 及 `superevolve-benchmark`、`superevolve-starter-benchmark`、`superevolve-eval`、`superevolve-evolve`，wheel 只有命令行）。Linux 二进制以 Debian 12（glibc 2.36）为兼容基线。插件的 `bin/se` 使用 uv 运行包含的 wheel，首次使用需要解析依赖。Codex 中用 `SE_CLIENT=codex` 或由宿主传入 `CODEX_THREAD_ID`。评测和进化返回 `open_in=codex_browser` 和网站详情链接，交给 Codex 的内置浏览器打开。没有浏览器工具时显示可点击链接，命令行本身不会启动桌面浏览器。


### 依题包审阅两组本地结果

`se compare LEFT RIGHT --benchmark DIR --json` 复用三列表格。两侧以题号为子目录。题面、材料和运行条件需在比较前核对。可提供每题的 `status.json`，含 `task`、`state`、`error_type`。不得使用留出答卷。此命令只读本机材料，不会执行题包、提交投票或更换默认配置。

- 评分题在 `tests/review.json` 按显示顺序声明 `[{ "id": "B15", "label": "flame-race-se", "expectation": "能按请求标识区分" }]`。每侧 `题号/logs/verifier/reward_detail.json` 提供 `batch` 布尔值及 `items`，每个对象编号对应 `title`、`tags` 字符串数组、`description`、`issues` 字符串数组。缺项保留原行，整组缺陷一并展示。
- 盲读题在 `task.toml` 的 `[metadata]` 声明 `evaluation_mode = "arena"`、`artifact_type = "markdown"` 或 `"text"`、`deliverables = ["正文.md"]` 和 `review_expectation`。Harbor 在判分前收集文件。可在首个表头之前声明 `artifacts = [{ source = "/app/正文.md", destination = "正文.md" }]`。只读取声明的作品，支持 `题号/logs/artifacts/`、`题号/artifacts/logs/artifacts/` 和 `题号/artifacts/`。每道题随机排序。可比较且内容不同的本地作品按快照在 `comparisons/private-slots/` 保留顺序，0 为左侧输入目录，1 为右侧输入目录。映射不进入页面。正式盲评和榜单使用平台的抽取和投票流程。

同一张表用 `se compare LEFT RIGHT --benchmark DIR --title "都市网文创作" --labels "DeepSeek V4 Pro × DSH" "Kimi K3.1 Pro × DSH"` 指定任务和两条已核实的来源。省略标题时沿用题包标题或目录名。初次打开匿名并排，点「显示来源」按真实记录对齐整列。列头可交换左右、隐藏一列或恢复双栏。「隐藏来源」恢复原始盲读顺序。未交付记录与题包检查保留在历史，不作候选作品。
