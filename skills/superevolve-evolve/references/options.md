# 启动参数

  - **标准泛化模式**：`train`、`dev`、`test` 三份都有题，且只留出 `test`（在 `train` 试改、`dev` 选优、`test` 留出验收）。
  - **纯训练模式**要求只有 `train` 有题且没有留出集。进化和选优均使用训练题。验收时双方都重跑同一版全部训练题，结果只代表这些已知题的表现。
  - 若切分不满足要求，用 `superevolve-benchmark` 调整题集。已冻结的题不能在下一版转移到另一切分。
- 项目可以使用 1 到 6 个互异指标，首项为主目标。优先使用用户明确要求的指标。直接用 `accuracy` 等键读取 `reward.json` 的数值，用 `metrics.speedup` 等带前缀的键读取整套题的 `metric.py` 输出。用户要保持得分并降低模型费用时用 `score,model_credits`。单题模型积分越低越好，含作答、判分和重试，不含沙盒或工具。
- 进化的是用户自己的配置：本机的一个技能用 `--skill <技能名或目录>`；整套配置用 `--agent <名称@vN>`（工作区里保存的智能体）或 `--agent-dir <原生目录>`（本地目录，Claude Code、Codex、OpenCode、dsh 的原样目录都行）传入，**不要写 `--harness`**，服务按配置本身识别驱动，可以修改配置包内的用户文件。平台保留运行时、路由和凭据。按实际驱动确认哪些设置已加载，不能以文件存在推断功能已经生效。只有返回 `agent_required`（认不出驱动）或用户明确指定时才加 `--harness`。驱动和题目环境的要求与评测相同：dsh 在默认运行环境上跑，claude、codex、opencode、custom 要求评测集的每道题指定 `drivers` 列有该驱动的预置环境（见 `superevolve-benchmark` 的“题目的运行环境”）。只给 `--prompt-file` 时新建的是 dsh 配置。自定义智能体需有实现 ACP 的 Python 或 JavaScript 入口，加 `--entrypoint <相对路径>`。提交前排除凭据和未获授权的文件。
- 自带模型沿用 `superevolve-eval` 的连接方式。用 `se bridge list --json` 核对当前工作区的在线连接，选择工作区题集，固定 `--harness opencode --model-source own -m <模型ID>` 和 OpenCode 配置，省略 `--allowed-models`。让用户在整个进化期间保持连接。平台只把作答请求交给它，进化分析与判分仍用平台模型。沙盒及平台模型按用量收费。
- 新建项目时，`se evolve start --judge-model <provider/model>` 选择判分模型，用 `se models --json` 返回的平台模型完整 `id`。从已有评测继续优化时沿用 `eval_run.manifest.judge_model_snapshot`。未指定则采用创建时的平台默认值。指定的模型不可用或命令不支持时说明原因，未经同意不要换模型。已有项目、各轮试跑、选优和验收沿用 `scenario.judge_model`，续跑和验收不再传这个参数。更换判分模型要新建项目、重测基线。
- 使用平台模型作答时，用 `se models --json` 查询当前可用模型。只指定 `--model` 时固定模型。需要联合比较模型和配置时，用 `--allowed-models` 指定包含起始模型的候选列表。
