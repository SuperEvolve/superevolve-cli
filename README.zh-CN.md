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
  <img alt="se run 在一套评测集的四道 train 题上评测 DSH 智能体，se trials 用表格列出每道题的得分和模型积分" src=".github/assets/demo-zh.svg" width="100%">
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

## 🚀 快速上手

先要有 SuperEvolve 账户，在控制台的[设置 → 密钥与权限](https://www.superevolve.ai/console/settings?tab=keys)新建一把账户 API 密钥。评测、出题和进化消耗工作区的积分。

```bash
# 1. 登录。se 会请你输入密钥（不回显），向服务核对后存进 ~/.config/superevolve/config.json（只有自己能读）。
se login
se whoami

# 2. 把 SuperEvolve 技能装进编程智能体（Claude Code、Codex、Cursor）。
se skills install

# 3. 看看能用什么。
se bench
se models

# 4. 在一套评测集的三道题上评测智能体。
se run my-benchmark@v1 --split train --type agent --agent opencode --limit 3

# 5. 让 AutoBench 按你的需求出题。
se benchmark start --title "客服分流" --driver codex --count 8 --requirements @spec.md
se benchmark status <作业编号>

# 6. 拿一套评测集进化工作区里保存的智能体配置。
se evolve start --name first-try --benchmark my-benchmark --harness my-agent@v1 --effort fast
```

把 `my-benchmark`、`my-agent` 和 `<作业编号>` 换成你工作区里的名字和编号。

## 🧭 命令一览

| 目标 | 命令 |
| --- | --- |
| 出一套评测集 | `se benchmark start` · `feedback` · `publish` · `se init` · `se check` |
| 评测智能体 | `se run` · `se status` · `se trials` · `se artifacts` · `se download` |
| 进化智能体 | `se harness` · `se evolve start` · `se evolve versions` · `se evolve accept` |
| 用自己的模型 | `se bridge start` · `status` · `list` · `stop` |
| 教会编程智能体 | `se skills install` · `update` |
| 调用工作区工具 | `se tools search` · `read` · `call` |
| 轨迹不外泄 | `se trajectories import` |

每个命令的细节见 `se <命令> --help`。

## 🤖 为智能体设计

- `--json` 在标准输出只输出一个 JSON 文档。出错时，标准错误输出 `{"error": {"code": ..., "message": ..., "request_id": ...}}`。
- `-q` 只输出结果的编号，方便存进 shell 变量。
- `--no-wait` 在评测被接受后立刻返回，之后用 `se status` 跟进。
- 连接断开时，`se` 会重试读取，以及带幂等键的创建（用同一个键），重试不会把同一件事做两遍。

<details>
<summary>退出码</summary>

| 退出码 | 含义 |
| --- | --- |
| `0` | 完成。 |
| `1` | 完成，但结果是失败：等到结束的评测失败或被取消，或者 `se check` 查出了问题。 |
| `2` | 命令行或本地文件写错了。 |
| `3` | 没有接入地址或密钥，配置文件读不了，或者服务不认这把密钥。 |
| `4` | 服务拒绝了请求，原因看错误码。 |
| `5` | 服务出错或没有应答，稍后重试同一命令可能成功。 |
| `6` | 下载的内容和摘要对不上，或者用不了。 |
| `70` | `se` 自身的问题。 |
| `130` | 被中断。已经在云端开始的工作会继续。 |

</details>

## 🔌 让云端 OpenCode 用你的模型

平台在云端用固定版本的 OpenCode 跑你的配置、题目和判分，模型在你这台机器上应答。在能连到 OpenAI 兼容接口的机器上启动一个连接：

```bash
se bridge start --model qwen:8b --base-url http://127.0.0.1:11434/v1
se run my-benchmark@v1 --split train --model bridge/qwen:8b --harness my-agent@v1
se evolve start --name local-try --benchmark my-benchmark \
  --harness my-agent@v1 --model bridge/qwen:8b --effort fast
se bridge stop --model qwen:8b
```

- `--harness` 写工作区里的 OpenCode 配置。其他智能体用不了本机连接。
- 接口地址和供应商密钥都留在本机。远程接口要用 HTTPS，HTTP 只限本机回环地址。供应商要密钥时，加 `--api-key-env MY_PROVIDER_KEY`，并在本机设好这个变量。
- 上传的配置里不要放供应商设置、凭据和无关文件。
- 只有模型请求（包括其中的题目内容）会发到你的接口。
- 你自己的推理不收费；沙盒时长、平台判分和进化分析按实际用量计费。
- 留出切分、正式验收和出题质检不能用本机连接。
- 评测最多等连接上线五分钟。请求进行中连接断开，这次评测失败，不给分。

想让网页控制台也用上这个连接，启动时加 `--member-key-env SE_MEMBER_KEY`，用 **设置 → 密钥与权限** 里的成员密钥。这把密钥也能打开你自己的托管会话。
`se bridge status` 看本机的连接，`se bridge list` 看当前工作区在线的模型。

## 🔒 隐私

`se trajectories import` 在运行 `se` 的机器上先脱敏，再保存智能体的会话记录。在 SuperEvolve 云端沙盒里默认存到 `~/files/trajectories`，托管的智能体从那里读；用 `--into` 可以存到别处。会去掉各家供应商的
API 密钥和令牌、密码、Cookie、私钥、签名链接、邮箱、中国大陆手机号和身份证号、银行卡号、IPv4 地址、带标签字段里的姓名和地址、家目录里的用户名、内嵌图片，以及你用
`--words` 给出的词。替换成 `[已脱敏:secret#1]`
这样带编号的占位符，会话仍然读得懂。

认得的格式（Claude Code、Codex、DSH 和 ATIF）由 `supereval-to-atif` 转换器转成
[Harbor](https://github.com/harbor-framework/harbor) 的 ATIF，这个转换器预装在 SuperEvolve 的云端沙盒里。`PATH`
上没有它时，这几种格式会以 `trajectory_converter_missing` 停下；其他 UTF-8 文本脱敏后原样保存。规则在 [`rules.json`](src/superevolve_redaction/rules.json)，用 [RE2](https://github.com/google/re2)
执行，匹配耗时与输入长度成线性关系。

## ⚙️ 配置

| 设置 | 参数 | 环境变量 | `se login` 是否保存 |
| --- | --- | --- | --- |
| 接入地址 | `--api` | `SE_API` | 是 |
| 单个服务的地址 | `se login --service 名字=地址` | `SE_EVAL_API`、`SE_AUTOBENCH_API`、`SE_MOLT_API`、`SE_SESSIONS_API` | 是 |
| 密钥 | `se login --key` | `SE_KEY` | 是 |
| 工作区 | `--workspace` | `SE_WORKSPACE_ID` | 否，默认用账户的默认工作区 |

参数优先于环境变量，环境变量优先于配置文件。第一次 `se login` 登录的是 SuperEvolve 正式站；其他站点用 `--api` 指定地址，用 `--service` 指定各服务的地址。

**界面语言。** 系统设成中文时 `se` 说中文，其他情况说英文。先看 `LC_ALL`、`LC_MESSAGES`，macOS 再看系统语言，最后看 `LANG`；想强制英文就用 `LC_ALL=en_US.UTF-8 se …`。错误码、退出码和 `--json` 的字段两种语言都一样。颜色、对齐的表格和交互提问只在终端里出现，管道和文件里的输出保持纯文本、版式不变。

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
