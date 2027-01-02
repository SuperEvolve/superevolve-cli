# 后台出题

## 创建作业

小火花和本地智能体都运行同一套命令。选择平台已安装的 ACP 驱动。默认使用平台模型目录中标为默认的出题模型。用户指定其他平台模型时先通过 `se models --json` 核对完整路由。不要把凭据写进需求或材料。仅在参数不被识别时查看 `se benchmark author start --help`。缺少目标试跑参数时明确告知缺失能力，不省略用户指定的目标继续付费出题。

```bash
se benchmark author start --title "CSV 加法" --name csv-add --count 8 \
  --driver codex --model <平台出题模型> --requirements @requirements.md \
  --target-driver claude --target-model <provider/model> --target-agent support@v2 \
  --file example.csv --json
```

- **这套题要评谁**：先从当前会话和已有配置确认要评测的智能体，仍有歧义才询问，也就是用户自己的配置 × 模型，用 `--target-driver`、`--target-model`（同时给出）和可选的 `--target-agent <名称@vN>` 传入。`--driver`/`--model` 只是写题用的代理，和目标智能体是两回事。用户未指定被测智能体时不传。强模型得分只用来判断题目难度，不能报成用户智能体的实测成绩。
- 出题方案包含自动质检和返工，默认最多 5 轮，`--quality-rounds 0` 关闭自动循环。用户同意开始出题前说明费用，执行中无需逐轮询问。基础验题通过后按平台已配置的模型策略试跑和独立审题。服务没配置深度质检或调用失败时，如实标明缺少的结论。
- 试跑比较强弱模型，指定了被测智能体时再加一次目标试跑。单题层面关注有方差与梯度（避免必过 `all_one` 或必挂 `all_zero` 死题，不强求每道单题偏序防过拟合）；Benchmark 整体强模型均分须明显高于弱模型（默认差值至少 0.10），上限按 `task.toml [metadata].reward_type`（必填 `"binary"` 或 `"continuous"`）分流：`continuous` 默认 `0.15–0.90`，`binary` 未指定目标时强模型允许到 `1.0`（强模型低于 0.50 但保持有效方差属于健康难度余量，不是缺陷）。使用小火花/本地 Agent 自建题时，可独立运行三层验题命令：`se benchmark check static <目录>`（本地秒级静态检查：评分题必填 `reward_type`、禁 GPU、禁 DinD、脚本 `+x`、超时预警、火山 CR/VCI 镜像规范与防静态泄露）、`se benchmark check sandbox <目录>`（云端双次 `nop×2` + `oracle×2` 波动 `<= 0.05` 且 `oracle > 0`，`0 < oracle < 0.2` 给带开放/主观任务豁免条件的 warning，允许开放/主观题省略 `solve.sh`、容器 `/tests` 不可见探针）和 `se benchmark check agent <目录>`（强弱模型完整 rollout + 独立审题与轨迹防作弊审计，支持 `--no-wait` / `--check-id` 异步不阻塞）。只有题目、检查条件和目标配置都一致才能复用结论。报告按实际轮次、模型和费用回执说明。
- **基于初版升级**：如果工作区已有快速拼出的初版评测集（例如 `v1`），想在其上扩充定制题或做深度 Evolve，传入 `--name <原初版名> --base-version <版本号>` 延续同一评测集的版本序列。

- 需求可以是文字或 `@文件`。材料可用多个 `--file`，仅上传经授权的文件。写题沙盒读不到成员的个人目录。
- 题目需要指定环境时，先用 `se environments --json` 查看当前工作区的目录。把匹配的完整引用（例如 `python-312@v1`）写进出题需求，要求每题的 `environment/se-environment.json` 只含 `{"ref":"python-312@v1"}`。按目录核对版本和依赖，不猜引用。被测智能体用 claude、codex、opencode 或 custom 驱动时必须这样做，且所选环境的 `drivers` 要列出该驱动（见[题目的运行环境](task-format.md#题目的运行环境)）。
- 默认省略 `--runtime`。只有用户指定了 `se runtimes --json` 中的沙盒运行时才传该参数，不能填带 `@` 的题目环境引用。写题用的 `--driver` 单独选择。
- 创建时设定发布名称与切分。未识别用途时默认比例是 train 60%、dev 20%、test 20%。需要三份且只有三道题时用 `--auto-split train=0.34,dev=0.33,test=0.33`。用户要固定题目做训练时可用 `--auto-split train=1`，结果只能说明这些题的表现。进化前另核对当前服务要求的切分。
- 拿到 `job.job_id` 后把作业编号留在对话，按返回的作业状态答复。已失败就说明失败阶段。仅收到提交回执时只说明已提交，不推断已开始写题。未收到回执时，原样重试会沿用消息编号。换设备时带上错误返回的 `--message-id <编号>`。`--file` 的文件名和内容保持不变。需求或材料有改动时，用新消息提交。
- 用户询问进度时运行 `se benchmark author status <job> --json`。`reviewing` 表示在量这一轮的质量关。同时留意返回的 `passed_tasks`（当前已通过质检、可立即拉取交付的题号）、`reworking_tasks`（正在自动返工的题号、原因、标记与轮次）、`first_pass_stats`（首轮一次通过率）、`shortfall_count`（还差几道）和 `estimated_remaining_sec`（预计剩余秒数）。若 `job.state` 为 `input_required`，核对 `lead_feedback.questions`、`lead_feedback.blocked_reasons` 和已有材料，只向用户询问缺失的业务决定，确认后用 `se benchmark author send <job> "<回复>" --json` 交回；若因超时或题数未齐暂停（`task_count_incomplete` / `evolve_timed_out`），先告诉用户已通过几道（可先拉取交付使用）、还差几道、预计继续还需多久，用户确认继续后用 `se benchmark author send <job> "继续" --json` 接着补齐。若为 `ready`，查看题目和检查结果，并读 `job.quality` 的最后一轮：`passed` 为真就说明本轮整套题通过，附上强、弱模型均分（指定了被测智能体才报告 `target_mean`）与首轮一次通过率；否则逐项说明哪道关没过（`repeatability` 看模型判分复测波动，`rollout` 看均分区间与强弱区分度，`agent` 看被拒原因与整套语义覆盖度），`code` 有值表示这轮没能下结论（如检查出错），照原样报告。轮数用完仍没过时，由用户决定是否用 `se benchmark author send <job> "<修改意见>" --immediate --json` 继续改。收到停止要求时用 `se benchmark author cancel <job> --json`。

## 返工与超时期间先交付已过关题（灵活部分推版）

AutoBench 只负责云端出题与四关质检，不直接发版；所有正式发版都由外层 Agent 统一通过 `se benchmark push --version <版本号>` 完成。在自动返工（最多 5 轮）或触达单轮时间上限暂停时，已经通过检查的题都完整保存在云端草稿中，不必等整套全部修完才让用户开测：

1. **查看可交付清单与返工明细**：运行 `se benchmark author status <job> --json`，读取 `passed_tasks`、`reworking_tasks`、`shortfall_count` 与 `estimated_remaining_sec`。
2. **向用户透明同步**：用白话说明——目前已通过几道题（可以立刻拉出来推一个可用初版先跑摸底）、哪几道题正在返工以及返工原因、如果未满目标题数还差几道以及预计继续还要多久。
3. **导出并通过 `se benchmark push --version` 统一发版**：用户同意先用已过关题，或整套出题结束后要发版时，直接用 `se benchmark author pull --passed` 导出干净的 Harbor 目录，再由外层 Agent 指定版本号推送并设置默认版本，绝不影响原 AutoBench 作业继续返工或后续回复「继续」补齐：

   ```bash
   se benchmark author pull <job> --passed -o /tmp/export-<job> --json
   # 按需要补充 splits.json 后，指定软件式版本号发版（首个版本自动为默认版本，后续可加 --default）
   se benchmark push /tmp/export-<job> --name <评测集名> --version 0.1.0 --default --json
   rm -rf /tmp/export-<job>
   ```

   - 推完后告诉用户这一版的版本号、是否为当前默认版本以及包含哪些已过关题；原作业里剩余返工或未齐的题补好后，拉取更新再推新版本号（如 `0.2.0`），并按需用 `--default` 或 `se benchmark default <评测集名> 0.2.0` 切换默认版本。

## 针对草稿提意见与导出精修

先确定用户指的是哪个评测集、哪一版。使用稳定题号，不把列表顺序当成题号。可以从 `se benchmark author list --json` 找作业，用 `se benchmark author tasks <job> --json` 对照标题和题号。已发布的评测集还可用 `se benchmark versions <名称> --json` 核对版本与当前默认版本。

1. 想给 AutoBench 作业发回复或单题修改意见时，统一使用 `se benchmark author send`：
   - 回答澄清问题：`se benchmark author send <job> "退款超过 500 元转人工审核" --json`
   - 针对单题提意见并立即触发返工：`se benchmark author send <job> "空值按零处理，保留行顺序" --task csv-5 --severity blocker --immediate --json`
   - 用 `se benchmark author comments <job> --json` 查看出题智能体对每条评论的处理回复。
2. 需要精确手工修改文件时，先用 `se benchmark author pull <job> -o /tmp/edit-<job> --json` 导出干净目录，直接在本地改好并通过 `se benchmark check` 验题，再由 `se benchmark push /tmp/edit-<job> --name <评测集名> --version <新版本号> [--default] --json` 发版。
3. 查 `se benchmark author tasks <job> --json`，核对 `checks` 里的状态。写好、校验通过、发版成功分开报告。空跑应得零分；有参考解时得分须大于 0（`0 < score < 0.2` 会给带豁免说明的 warning，开放发现/主观审美题可免高分参考解或省略 `solve.sh`）。失败的题可继续通过 `author send` 让 AutoBench 返工或导出后本地精修。
