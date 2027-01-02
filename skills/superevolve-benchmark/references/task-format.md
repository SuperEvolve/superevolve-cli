# 题目格式

## 现场生成题目并上传平台（小火花 / 本地 Agent 直出路径）

除了交给后台 AutoBench，小火花和本地 Agent 也可以直接在本地临时目录生成 Harbor 题目、云端验题并推送成为正式的平台 Benchmark（同样适用于已有的本地题目目录）：

一道题是一个目录，目录名就是题号（只能用字母、数字、点、下划线和连字符）。用 `se benchmark init <评测集目录>/<题号>` 生成示例题模板。模板没有 Dockerfile，跑在默认运行环境上，原样就能通过 `se benchmark check`：

```text
my-benchmark/
├── splits.json            可选：自己指定切分
└── task-001/
    ├── task.toml          超时、资源、模型判分用的 [verifier.env]，以及前端渲染必填的 [metadata] 简介字段
    ├── instruction.md     给智能体的题目说明（只写目标和输入输出绝对路径，不写解题步骤）
    ├── environment/       输入文件，放进 /app；要预置环境时另有 se-environment.json（见下文"题目的运行环境"）
    ├── solution/solve.sh  参考解（开放发现/主观审美题可选或写轻量基线，有则需得分 > 0）
    └── tests/test.sh      交付脚本，评分题写 /logs/verifier/reward.txt（0 到 1）或 reward.json，并逐项打印检查结果（模板另有 tests/judge.py 调判分模型）
```

题目配置、运行环境与校验规则：

1. **`task.toml` 前端渲染必填字段（`[metadata]`）**：
   每道题的 `task.toml` 在 `[metadata]` 下除了 `category`、`difficulty` 外，必须写清以下三个简短展示字段，**使用的语言与用户的语言一致**，且每个字段长度都在 **200 字中文以内 / 或 150 words 英文以内**（或其他语言等价长度）：
   - `summary`：总体简介（一句话讲清这道题考什么场景与核心问题）。
   - `task_description`：任务描述（简述给智能体什么输入、要求产出什么结果）。
   - `scoring_criteria`：评分标准，每行一条，一条只写一件要做到的事。由判分脚本评的，照它实际检查的每一项写。这些会直接成为表格里的标准。
2. **运行环境**：按下面"题目的运行环境"选，不写 Dockerfile，也不写 `docker_image`。绝不能把 `solution/` 或 `tests/` 拷进 `environment/`。
3. **评分题判分明细**：`tests/test.sh` 除了写分数，还要往标准输出逐项打印检查结果，最后一行打印分数。控制台的判分明细显示的就是这段输出（评测结果里的 `verifier/test-stdout.txt`）。每项检查一行：先写 `PASS` 或 `FAIL`，再写查了什么；没通过的项再简短写期望什么、实际是什么。例如：
   ```text
   PASS 输出文件存在
   FAIL 第 3 行金额：期望 12.50，实际 12.5
   FAIL 第 5 行金额与订单数据不符，实际 30.00
   score 0.5
   ```
   - `PASS`、`FAIL`、`score` 原样保留，其余用和用户一致的语言写，和 `[metadata]` 一样。
   - 不打印参考解，也不打印超出失败项所需、会让人猜出答案的内容：元智能体能看训练材料和训练轨迹，开发集由云端选优，留出集只用于验收。期望值只在不替智能体算出答案时才写，比如格式、路径、题目里点名的字段（例子第 2 行，金额本身已经对了）；否则只说哪里不对（例子第 3 行）。
   - 标准错误也会显示出来：不要用 `set -x`；pytest、diff、pip 等工具的输出丢到 `/dev/null` 或 `/tmp`，不要写进 `/logs/verifier`，只让检查行和分数行打出来。
   - 这些输出不改变写进 `reward.txt` 或 `reward.json` 的分数。
   - 判分时测了耗时、大小这类数值的，把决定好坏的两三项写进 `/logs/verifier/measurements.json`：`[{"name":"查询耗时","was":42.1,"value":0.35,"unit":"毫秒"}]`。`was` 是比较对象在同一次测量里的值。运行后表格自动把它们显示在产物上方，不影响得分。
4. **判分门槛**：`se benchmark check` 在云端各跑两遍 NOP（什么都不做）和参考解（波动均需 `<= 0.05`），NOP 必须 0 分、有参考解时得分必须 `> 0` 才算通过（`oracle <= 0` 判 `oracle_too_low`；`0 < oracle < 0.2` 通过并给出带条件 warning：开放发现、主观审美/设计或创意类无确定性高分参考解任务可豁免，封闭确定性任务建议核查对齐性）；没有 `solution/solve.sh` 的题只验 NOP（结论 `no_solution`，也算通过）。结论由服务端判。云端出题作业的校验门槛相同，另外还要求参考解那次的判分脚本有输出。
5. 云端验证与登记：`se benchmark check <评测集目录> --json`，通过后 `se benchmark push <评测集目录> --name <名字> [--auto-split train=0.6,dev=0.2,test=0.2 [--stratify <字段>]] --json`。要用这个目录替换同名评测集的全部题目时，加 `--version <版本号>`（如 `0.1.0`、`0.12`、`1.0`）；首个版本自动成为默认版本，后续可加 `--default` 或随时运行 `se benchmark default <评测集名> <版本号>` 切换默认版本。未声明用途、说明中也没有回归或对比目标，且不写 `--auto-split`、目录里也没有 `splits.json` 时，默认按训练集、开发集和留出集切分（60%/20%/20%，留出 `test`）。

### 题目的运行环境

两个托管站点都不运行题目自带的镜像。题目里有 `environment/Dockerfile`，或 `task.toml` 里写了 `docker_image`（单独的判分环境也算），验题和评测在开跑前就被拒（`invalid_run`，报错里列出这些题）。每道题从下面两种里选一种，别的都不用试：

1. **默认运行环境（推荐，`se benchmark init` 的模板就是这种）**：不写 Dockerfile 和 `docker_image`。`environment/` 里的文件放进 `[environment] workdir`（模板写的是 `/app`），题目的命令都在那里跑。运行环境带 `python3`，`se runtimes --json` 列出有哪些运行时、各自带什么。这种题只有 dsh 驱动能答。
2. **预置环境**：题目要额外的软件包，或要用 claude、codex、opencode、custom 驱动答题时，在 `environment/se-environment.json` 里只写一项引用，例如 `{"ref": "python-312@v1"}`。
   - 引用从 `se environments --json` 取：每项有 `ref`、`description`、`python`、`packages` 和 `drivers`。照抄列出的完整 `ref`（`<名称>@v<版本>`），按 `packages` 核对依赖，不猜也不自己编。
   - `drivers` 是能在这个环境里答题的驱动。评测用的驱动要在所选每道题环境的 `drivers` 里，dsh 也一样；没写预置环境的题只能用 dsh。不满足时评测被拒（`agent_unavailable`）。
   - 写了引用就不能再有 Dockerfile、`docker-compose.yaml` 或 `docker_image`，`[environment] workdir` 只能是 `/app` 或不写。文件里只有 `ref` 这一项，不超过 1 KB。`environment/` 里的其他文件照样放进 `/app`。
   - 登记版本时，引用锁定到当时的环境镜像，这一版以后都按锁定的跑。引用不在当前工作区的列表里，登记就被拒（`invalid_benchmark`，`environment <ref> is not available in this workspace`）；环境后来下架了，新的评测被拒（`invalid_run`）。
   - `se benchmark init <评测集目录>/<题号> --environment <ref>` 生成的示例题直接带上这个文件。

`se benchmark check` 里有题的结论是 `error` 时，用 `se eval status <nop_run> --json` 看 `error_code` 和 `invalid_tasks`，按报错改题，不要换着写法一个个试。

### 首轮对话的答卷

在 `task.toml` 的 `[verifier.env]` 中加入 `SE_RESPONSE_FILE = "${SE_RESPONSE_FILE}"`。判分脚本按这个变量给出的路径读 JSON。需要模型判分时，把下一节的三个变量也写在同一个表里，调用时用 `JUDGE_MODEL`。

- `agent` 作答后，平台从 ATIF 轨迹生成答卷。`response` 是成员可见的回复字符串，`tools` 是调用过的工具名称组成的字符串数组，不含参数、工具输出和思考内容。只有工具调用时也要读 `tools`。不要查找驱动自己的会话日志，也不要要求智能体另写文件。
- `oracle` 验题时，`solution/solve.sh` 在 `/app/se-response.json` 写入同格式的参考答卷，例如 `{"response":"示例回复","tools":[]}`。
- `nop` 空跑故意不提供答卷，按零分处理。缺文件时在 `/logs/verifier/results.json` 写明 `{"status":"no_response"}`，平台会把非空跑的缺卷识别为判分失败。读取或解析出错、判分模型调用失败时，脚本以非零状态退出，不写兜底分数。
- 旧站点若拒绝该占位符，报告验题错误，保留原题。不要改成猜测日志路径。

### 模型判分

判分脚本要调用模型时，用平台托管的判分模型。在 `task.toml` 的 `[verifier.env]` 里写这三项，每项的值都是引用它自己的占位符，原样照抄：

```toml
[verifier.env]
OPENAI_API_KEY = "${OPENAI_API_KEY}"
OPENAI_BASE_URL = "${OPENAI_BASE_URL}"
JUDGE_MODEL = "${JUDGE_MODEL}"
```

- 每次试跑到判分时由平台填入：`OPENAI_BASE_URL` 是平台模型网关上这次试跑专用的地址，`OPENAI_API_KEY` 是只在这次判分时限内有效的临时密钥，`JUDGE_MODEL` 是本次运行选定的判分模型。用 Anthropic 接口时同样写 `ANTHROPIC_API_KEY = "${ANTHROPIC_API_KEY}"`、`ANTHROPIC_BASE_URL = "${ANTHROPIC_BASE_URL}"`。
- OpenAI 写法请求 `$OPENAI_BASE_URL/chat/completions`（或 `/responses`），Anthropic 写法请求 `$ANTHROPIC_BASE_URL/v1/messages`。
- 用 `se models --json` 查平台目录。要指定判分模型，在提交评测或新建进化项目时加 `--judge-model <provider/model>`，别改题目或传 `--verifier-env`。
- 一次运行中，请求里的 `model` 必须就是 `JUDGE_MODEL` 的值，换别的模型，或在请求体里带 `api_key`、`base_url`、`provider` 这类字段，都会被拒。题目不能自带地址、密钥或模型：这几项写成别的值，或在 `[environment]`、`[verifier]`、`[solution]`、`[agent]` 这些设置里用别的 `${…}`，验题时就被拒。
- 判分脚本发 HTTP 请求时显式设置 `User-Agent`（例如 `se-task-judge/1`）：Python `urllib` 默认的 User-Agent 目前会被我们接口前面的 CDN 拦下。`se benchmark init` 模板里的 `tests/judge.py` 只用标准库、带着显式的 User-Agent，可以照着写。
- 已有答卷却读不到、判分请求失败或返回的判定无法解析时，让脚本报错退出，不写分数。区分读取故障、正常空跑和确实答错。
