---
name: se-cli
description: 使用 SuperEvolve 命令行查询智能体技能、预览评测需求、生成样题、复用评测集并评估执行效率。
---
按用户的语言回答。用户指定 se 路径时使用指定路径。在 Codex 中使用本技能文件向上两层的插件根目录下的 bin/se，Claude Code 使用 "${CLAUDE_PLUGIN_ROOT}/bin/se"。下文 se 和脚本的 --cli 都使用该路径。插件已包含 CLI，无需全局安装。二进制包直接执行（Windows 使用 bin/se.exe），不要安装 Python 或 uv。只有源码安装和 wheel 包首次运行由启动器准备依赖。独立安装的技能使用系统 se。
- 本人技能用 se agent skills --output FILE，按需加 --kind KIND。空列表有效。不要重复请求或擅自扩大到工作区。
- 需求预览和样题只运行一次 se benchmark author start --requirements @REQUEST_FILE --title TITLE --driver DRIVER --dry-run --output OUTPUT_JSON --sample-dir SAMPLE_DIR --json。按请求填写参数，自动判断语言和分组。回执已含语言和分组，无需重读。样题是本地格式示例，未创建云端作业。
- 仅修改被测程序或提示词时重跑已有版本。上传前先跑 `se benchmark check static DIR --json` 与 `se benchmark push DIR --version VER --dry-run --json`，检查同题、格式和切分冲突，避免重复建集。
- 单查询回归用 se eval efficiency RUN_ID --target-seconds SECONDS --json。多步骤任务按实际必需步骤分析。失败时仅查看相关子命令帮助，不要输出凭据。

## 运行和结果

拿到运行编号后立刻报告正在做什么、进度和结果链接。在 Codex 中使用 SE_CLIENT=codex 调用 se。优先用返回的 console_url，通过当前会话实际提供的内置浏览器在 Codex 侧边栏打开网站详情页，已有对应标签时复用。只在用户发起任务或要看结果时打开一次，轮询不抢焦点。不能调用内置浏览器时，给出可点击的「查看评测结果」或「查看进化结果」，提示“在 Codex 侧边栏的浏览器中打开此链接”。不要声称已经打开，不唤起系统浏览器。不要引导用户去网站的对话侧栏。核对工作区、运行或场景编号，未登录时只提示登录对应账号。缺少绝对地址时使用 console_path 并说明需配置 SE_CONSOLE，不猜域名。不把凭据放进链接。
使用 se eval coverage RUN --plan FILE --json 检查预先约定的业务能力，文件为能力名到题目编号数组的 JSON 映射，未设计的能力也写入空数组。没有计划时只报告已知分类和未分类题。区分题目出分、答案正确、覆盖业务，不能从满分推断全面。两步预览和初始化用 se eval efficiency RUN --workflow preview-init --target-seconds SECONDS，按必需步骤统计探索。

内部产品验收只在本地执行，禁止在用户工作区登记回放数据。用户要求维护评测集时，先复用原编号。新建或扩题时在根目录 benchmark.toml 设置 title_zh 或 title，按用户语言写“谁能完成什么任务”，如“客服能正确处理退款吗？”。说明写用户能看到的结果，日期、题数、批次、内部编号留给版本和日志。

使用下列命令前不需探索版本或帮助。核对账号用 se whoami --json。凭据被拒绝时保留标准错误里的 JSON 与退出码，未获授权不要登录、切换账号或重复尝试。临时网络错误由命令自动重试，只有仍然失败才重试读操作。
已有评测用 se eval status RUN --json，已有进化用 se evolve status RUN --json，禁止重复启动。复用前用 se benchmark versions NAME --json 或 se benchmark diff NAME OLD NEW --json。回退会改变活跃版本，仅在获明确授权时用 se evolve activate SCENARIO --snapshot SNAPSHOT --json。
用户指定了 se 路径时直接使用该路径，以下以 /app/se 为例，其他环境用插件内 bin/se。
本人的已连接技能用一条命令交付：/app/se agent skills --output /app/answer.json。输出路径按用户要求替换。仅查指定智能体时追加 --kind KIND，全部本人设备不加。空技能也是有效结果。不要加 --all，不要查身份、帮助或重复查询。返回 0 即文件已写入。
如果交付要求是自定义表格或数组，先将一次查询的完整结果保存到单独临时文件，再用 Python 按要求过滤、排序和转换。设备名在 machine.name，技能来源在 skills[].scope。不要把原始结果直接作为自定义交付。
筛选顺序：先按用户要求的智能体类型（查询时直接加 --kind）和设备名排除不相关的整行，再按技能范围过滤每行 skills（用户级 user、项目级 project）。仅为仍在目标范围内的设备保留空技能数组。如果只问没有技能的智能体，再排除非空行。排序按 Unicode 码点。转写完成后核对每一行的设备与 kind，不要再查 CLI。
在线、已连接、本人和全部设备都是范围说明，不是智能体类型。未点名某个智能体时省略 --kind。允许的类型为 claude-code、codex、cursor、antigravity、trae、workbuddy。
