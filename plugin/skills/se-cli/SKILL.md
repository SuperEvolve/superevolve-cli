---
name: se-cli
description: 使用 SuperEvolve 命令行查询智能体技能、预览评测需求、生成样题、复用评测集并评估执行效率。
---
在 Codex 中使用插件根目录的 bin/se，技能文件向上两层即插件根目录。优先使用用户指定的 se，插件安装时优先调用 "${CLAUDE_PLUGIN_ROOT}/bin/se"，传给脚本的 --cli 也使用这个路径。独立技能使用已安装的 se。按请求的语言回答。
- 本人技能用 se agent skills --output FILE，按需加 --kind KIND。空列表有效。不要重复请求或擅自扩大到工作区。
- 需求预览和样题使用本技能目录下的 python3 scripts/preview.py REQUEST_FILE OUTPUT_JSON SAMPLE_DIR --title TITLE --driver DRIVER --cli SE_PATH。按用户提供的标题和驱动执行。只预览，不创建云端作业。
- 仅修改被测程序或提示词时重跑已有版本。上传前 se benchmark push DIR --dry-run --json，检查同题和切分冲突，避免重复建集。
- 单查询回归用 se eval efficiency RUN_ID --target-seconds SECONDS --json。多步骤任务按实际必需步骤分析。失败时仅查看相关子命令帮助，不要输出凭据。

## 运行和结果

拿到运行编号后立刻报告正在做什么、进度和结果链接。在 Codex 中使用 SE_CLIENT=codex 调用 se。优先用返回的 console_url，通过当前会话实际提供的内置浏览器在 Codex 侧边栏打开网站详情页，已有对应标签时复用。只在用户发起任务或要看结果时打开一次，轮询不抢焦点。不能调用内置浏览器时，给出可点击的「查看评测结果」或「查看进化结果」，提示“在 Codex 侧边栏的浏览器中打开此链接”。不要声称已经打开，不唤起系统浏览器。不要引导用户去网站的对话侧栏。核对工作区、运行或场景编号，未登录时只提示登录对应账号。缺少绝对地址时使用 console_path 并说明需配置 SE_CONSOLE，不猜域名。不把凭据放进链接。
使用 se eval coverage RUN --plan FILE --json 检查预先约定的业务能力，文件为能力名到题目编号数组的 JSON 映射，未设计的能力也写入空数组。没有计划时只报告已知分类和未分类题。区分题目出分、答案正确、覆盖业务，不能从满分推断全面。两步预览和初始化用 se eval efficiency RUN --workflow preview-init --target-seconds SECONDS，按必需步骤统计探索。

内部产品验收只在本地执行，禁止在用户工作区登记回放数据。用户要求维护评测集时，先复用原编号。新建或扩题时在根目录 benchmark.toml 设置 title_zh 或 title，按用户语言写“谁能完成什么任务”，如“客服能正确处理退款吗？”。说明写用户能看到的结果，日期、题数、批次、内部编号留给版本和日志。
