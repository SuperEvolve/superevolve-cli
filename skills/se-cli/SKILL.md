---
name: se-cli
description: SuperEvolve 插件入口。用户询问如何使用 SE、查询本人已连接的智能体和技能、核对身份或工作区、查看模型，或还需判断从出题、评测、进化哪一步开始时使用。已明确业务任务时可直接使用对应技能。
---

# 使用 SE

按用户的语言回答，沿用当前身份和工作区。明确目标后只读取对应的技能。用户只问用法时，解释步骤即可。

## 选择技能

| 用户目标 | 加载 |
| --- | --- |
| 1–5 分钟快速拼题或直出初版评测集 | [superevolve-starter-benchmark](../superevolve-starter-benchmark/SKILL.md) |
| 从材料出题、预览样题、三层验题、修改或版本化发布评测集 | [superevolve-benchmark](../superevolve-benchmark/SKILL.md) |
| 测模型或智能体表现、查看评测、分析质量、成本或耗时 | [superevolve-eval](../superevolve-eval/SKILL.md) |
| 改进智能体、比较候选版本、提交验收、查询或回退版本 | [superevolve-evolve](../superevolve-evolve/SKILL.md) |

先看用户给出的任务编号、题集和目标。有运行编号时直接查原任务。目标横跨多个步骤时先完成当前一步，避免顺带创建新任务。只预览需求或样题时使用出题技能的本地预览。

## 使用当前环境

- 下文的 `se` 代表当前插件提供的命令。托管会话使用平台为本轮选定的 `se`，不自行安装、登录或切换版本。独立使用时，优先采用用户明确指定的路径。Codex 可使用本技能所在目录向上两级的 `bin/se`，Claude Code 使用 `"${CLAUDE_PLUGIN_ROOT}/bin/se"`，Windows 使用 `bin/se.exe`。独立安装技能时使用已安装的 `se`。
- 需要核对身份时用 `se whoami --json`，查看工作区用 `se workspace list --json`，查可用模型用 `se models --json`。直接查询的任务无需预查版本或帮助。
- 仅查询本人已连接的技能用 `se agent skills --json`。用户要文件时改用 `se agent skills --output FILE`，一次查询即可。只有明确指定智能体类型才加 `--kind KIND`，不加 `--all`。空列表也是有效结果。
- 按要求交付表格或数组时，先将一次查询的结果保存到独立临时文件。先按类型与 `machine.name` 筛选设备，再按 `skills[].scope` 筛选用户级或项目级技能。保留范围内的空数组，按用户指定次序排序。未指定时按 Unicode 码点排序。

## 跟进任务

- 已有评测用 `se eval status RUN --json`，已有进化用 `se evolve status RUN --json`。写操作超时先查原任务状态，避免重复提交和扣费。凭据被拒绝时停止，保留退出码和脱敏错误，不索取或输出密钥。
- 返回运行编号后告知进展，优先使用同次返回的 `console_url`。本地 Codex 用 `SE_CLIENT=codex` 调用命令。用户发起任务或要看结果时，使用可用的侧边栏浏览器打开一次并复用标签。没有内置浏览器时提供结果链接。只有 `console_path` 时沿用宿主提供的站点信息，不猜域名。轮询不重复打开页面。
