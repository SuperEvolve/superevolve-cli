---
name: superevolve-starter-benchmark
description: Quickly triage a user's evaluation need by discovering existing plaza or workspace benchmarks, selecting a compact subset of tasks across one or more benchmarks, composing and pushing a starter benchmark without waiting for AutoBench, and upgrading to AutoBench heavy authoring/evolve via --base-version when custom tasks are needed. Use for 快速组题、初版评测集、先测再定制、基于现有题组合 benchmark、评测需求分流.
---

# 快速分流与现成组题（初版 Benchmark）

成员提出一个评测需求时，优先做一层快速分流：先从已有评测集（广场公开集 + 当前工作区已有集）里找最贴合的题目，在 1–5 分钟内直接推现成集或快速拼出一套轻量**初版 Benchmark**，让成员立刻看到可测的交付物；需要私有场景、高难度定制或按真实轨迹深度扩题时，再交给 AutoBench 走重版本构建与 Evolve。

只想预览题稿或比较已有回答时，不启动组题。预览或修改本机题稿，按[出题技能](../superevolve-benchmark/SKILL.md)的「把正在写的题放在侧边栏」操作。比较已有答卷按[表格技能](../superevolve-table/SKILL.md)处理。

## 什么时候走快速组题，什么时候走 AutoBench

选题前先按[出题技能的六个问题](../superevolve-benchmark/SKILL.md#创建评测集之前小火花应该先回答六个问题)明确用户要做的决定，用下方盘点结果判断能否复用。组题前检查候选题能否区分表现、高分是否有实际收益、低分能否定位问题，以及有没有题能检验关键业务假设。按同节的表达顺序向用户讲方案。现有题已经够用就直接复用，缺什么补什么，不为凑题数混入无关场景。

先用命令盘点当前可见的全部评测集：

```bash
se benchmark list --jsonl
```

用 `jq` 或 Python 按 `display_metadata.domain`、`display_metadata.tags`、`display_metadata.title_zh` 和 `description` 快速筛出最相关的 1–3 套候选，再用下列命令看候选里的题目列表与元数据：

```bash
se benchmark tasks <评测集名> --metadata --jsonl
```

根据匹配度与成员偏好，自由选择最合适的起步方式：

1. **单套高匹配（已覆盖核心场景）**：不需要重建，直接推荐这套现成评测集；如果原题集很大，可以先拉下来抽一个小样本初版，或直接说明建议先测这套。
2. **跨套互补（拼 1–3 套里的题更贴近需求）**：拉取来源评测集，挑出 **6–10 道**最贴合的题（一般不超过 12 道，避免首轮试跑太慢、太贵），组合成一套新的工作区初版评测集并立即推上去。
3. **小火花 / 本地 Agent 现场直出初版（无现成匹配但只需少量快速验证题）**：直接按[题目格式](../superevolve-benchmark/references/task-format.md)，用 `se benchmark init` 起步现场编写少量 Harbor 题目（每题 `task.toml [metadata]` 必填 `reward_type = "binary" | "continuous"`），先跑 `se benchmark check static <目录>`（本地秒级），再跑 `se benchmark check sandbox <目录>`（或按需加 `se benchmark check agent <目录>` 做强弱试跑与独立审题），过关后用 `se benchmark push --version 0.1.0 --default` 直接上传登记为平台 Benchmark，几分钟内即可开测。
4. **后台 AutoBench 深度定制与自动 Evolve（大批量、高难度、强弱区分度自动闭环）**：转去 `superevolve-benchmark` 请成员确认后启动 `se benchmark author start` 走后台重版本构建与多轮自动质检返工（也可在方式 2/3 推出 `v1` 之后再带 `--base-version 1` 升级）。

## 如何用现有命令组合初版 Benchmark

不需要新命令，直接复用 `se benchmark pull` + 目录整理 + `se benchmark push --version`：

1. **拉取候选评测集到临时目录**（支持工作区自建集，也支持广场公开预置集，含 `train`、`dev`、`test`）：

   ```bash
   se benchmark pull <来源评测集1> -o /tmp/starter-src-1 --json
   se benchmark pull <来源评测集2> -o /tmp/starter-src-2 --json
   ```

2. **挑选 6–10 道最贴合的题，装进一个新的干净目录**（比如 `/tmp/starter-composed`）：
   - 保持每道题完整的 Harbor 子目录结构（`task.toml`、`instruction.md`、`environment/`、`tests/`、`solution/`）。
   - **不要**复制来源目录里的 `.superevolve/dataset.json`（保留它会尝试推回原集并被拒绝）。
   - 跨来源组题时，如果两套来源里有同名题号，给目录改一个不冲突的题号（同时核对 `task.toml` 中若有 `[task].name` 也保持唯一）。
   - 优先保持原题不改动，这样来源预置题可以直接复用平台已验证指纹；只有必要时才做轻量文字微调（改过的题在推回时会自动走云端验题）。
   - 写一份干净的 `splits.json`，合理分配 `train` / `dev` / `test`（例如 8 题按 `train: 4, dev: 2, test: 2`，`holdout: ["test"]`；也可按 `splits.json` 保留原切分，写清 `description` 和 `runtime`）。

3. **推送为当前工作区的初版 Benchmark**：

   ```bash
   se benchmark push /tmp/starter-composed --name <简短易懂的初版英文名> --version 0.1.0 --default --json
   ```

   - 初版命名避开已有预置集名字（如 `xhs-ops-starter`、`b2b-sdr-starter`）。
   - 推完清理 `/tmp/starter-*` 临时目录。

## 从初版无缝升级到 AutoBench 重版本（深度定制 / Evolve）

当成员跑完初版基准分后，希望补充公司私有场景、提高难度上限，或基于真实业务材料与失败轨迹深度扩题时，直接在原初版名称上发起 AutoBench 重版本作业，保留版本脉络：

```bash
se benchmark author start \
  --title "<评测集标题>" --name <初版英文名> --base-version 1 \
  --count <目标题数> --driver codex --requirements @requirements.md \
  [--file <业务材料或轨迹要点>] --json
```

- 启动前按 `superevolve-benchmark` 惯例用两三句白话摆清方案并请成员点头。
- 若成员上传了 `.srt` 字幕、会议纪要或 PDF 作为领域参考资料，在 `requirements.md` 中明确写清「这些材料仅作业务背景与领域判据，严禁出成 ASR/OCR/字面提取题」。

## 交付给成员后的收口方式

初版 Benchmark 登记完成后，按以下节奏回复成员（在托管对话里用白话，不贴命令和内部编号）：

1. **用两三句话讲清这份初版评测集**：一共多少道题（以及 `train`/`dev`/`test` 切分）、分别覆盖哪几个业务考察点、题源来自哪些已有方向，让成员一眼知道「能测什么」。
2. **自然引导下一步**：直接问成员——要不要先拿这套初版题给智能体做一次摸底测试，看看真实得分和短板在哪？
3. **留好定制入口**：说明这套初版已经落到当前工作区，测完以后如果想改某些题、补充公司私有场景或用真实轨迹定制，随时可以基于这一版直接交给 AutoBench 升级扩展。
