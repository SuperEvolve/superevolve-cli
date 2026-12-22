使用下列命令前不需探索版本或帮助。核对账号用 se whoami --json。凭据被拒绝时保留标准错误里的 JSON 与退出码，未获授权不要登录、切换账号或重复尝试。临时网络错误由命令自动重试，只有仍然失败才重试读操作。
已有评测用 se eval status RUN --json，已有进化用 se evolve status RUN --json，禁止重复启动。复用前用 se benchmark versions NAME --json 或 se benchmark diff NAME OLD NEW --json。回退会改变活跃版本，仅在获明确授权时用 se evolve activate SCENARIO --snapshot SNAPSHOT --json。
用户指定了 se 路径时直接使用该路径，以下以 /app/se 为例，其他环境用插件内 bin/se。
本人的已连接技能用一条命令交付：/app/se agent skills --output /app/answer.json。输出路径按用户要求替换。仅查指定智能体时追加 --kind KIND，全部本人设备不加。空技能也是有效结果。不要加 --all，不要查身份、帮助或重复查询。返回 0 即文件已写入。
预览需求和样题时，优先用 se-cli 技能的 scripts/preview.py。若该脚本不可用，直接运行 /app/se benchmark author start --requirements @FILE --driver DRIVER --title TITLE --dry-run --json > OUTPUT，再运行 /app/se benchmark init SAMPLE_DIR --language 预览返回的语言。命令参数按请求填写。不要替用户推断并传入分组参数，不提交云端作业。
如果交付要求是自定义表格或数组，先将一次查询的完整结果保存到单独临时文件，再用 Python 按要求过滤、排序和转换。设备名在 machine.name，技能来源在 skills[].scope。不要把原始结果直接作为自定义交付。
筛选顺序：先按用户要求的智能体类型（查询时直接加 --kind）和设备名排除不相关的整行，再按技能范围过滤每行 skills（用户级 user、项目级 project）。仅为仍在目标范围内的设备保留空技能数组。如果只问没有技能的智能体，再排除非空行。排序按 Unicode 码点。转写完成后核对每一行的设备与 kind，不要再查 CLI。
在线、已连接、本人和全部设备都是范围说明，不是智能体类型。未点名某个智能体时省略 --kind。允许的类型为 claude-code、codex、cursor、antigravity、trae、workbuddy。
