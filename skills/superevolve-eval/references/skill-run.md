# 测自己的技能

**用户说「测一下我的某某技能现在的表现」。** 不要自己在当前对话里答题，用 `se eval run` 另起智能体，每题一个全新会话：
  1. 找到对应的表。没有就先按用户的真实任务出题，请用户审过期望答案，再生成评分标准。
  2. 和用户确认四件事：谁的模型、哪个模型、哪个智能体、哪个技能。运行 `se eval run 任务ID --harness codex -m 模型 --model-source own --skill 技能名 --json`：
     - `--model-source`：`platform`（默认）用平台模型，扣 SuperEvolve 积分，模型名见 `se models`；`own` 用智能体在用户电脑上登录的账号，花用户自己的额度，失败了也不会改用平台模型。
     - `--harness`：`codex`、`claude`、`opencode`、`custom` 两种来源都行；`dsh`（默认）和 `workbuddy` 只能用平台模型。
     - `-m` 只写模型名，不加前缀。自己的 `claude` 可以不写，其余都要写。
     - `--skill` 写技能名或 `SKILL.md` 所在目录，省略就是不装技能。需要时 `se` 会自动上传。
     - `custom` 接用户自己的智能体：`--command "启动命令"`，题目从标准输入传入，答案打印到标准输出，`{model}` 会换成模型名。选平台模型时，地址和口令在 `OPENAI_BASE_URL`、`OPENAI_API_KEY` 和对应的 `ANTHROPIC_*` 变量里。要在主目录存状态时用 `--state-dir 目录` 放行。
     在哪里跑由 `se` 决定，不用向用户解释。先加 `--dry-run`，把题数、组合和花谁的钱告诉用户，同意后再跑。提示不要关机时照实转告。先用 `--tasks 题号` 试一题。
  3. 跑完自动成为这张表的一列，有评分标准就按同一套标准评好分，不用另外导入。`failed` 和 `table_error` 如实转告，不替它补答。返回 `needs_environment` 表示这些题要在专门的环境里才能做，改用平台模型，或请用户选别的题。返回 `scores_reason: no_criteria` 表示答案已在表里、还没有评分标准（题目自带的判分脚本只在平台环境里运行）：接着运行 `se table criteria 任务ID` 和 `se table score 任务ID`。
     返回 `materials_missing` 表示题目的材料只在这台电脑上，先运行提示里的 `se benchmark push`，再重新评测。
     **在云端对话里用用户电脑上的 Codex 或 Claude Code**（`--model-source own`）：同一条命令，`se` 会请用户已连接的电脑来跑，用他自己的账号额度，答完写回这张表。第一次要用户在对话里点「允许」，命令会等着，先告诉用户去点。返回 `permission_needed` 表示还没点，点了再运行同一条命令；`permission_refused` 是用户不允许，不要再请求；`computer_offline` 请用户先连接或打开那台电脑；`skill_not_there` 用 `se agent skills --json` 核对技能名；`skill_name_taken` 表示新版技能和电脑上装的同名，在新版 `SKILL.md` 里换个名字再跑；`local_agent_outdated` 请用户在那台电脑上运行 `se update`；`computer_run_failed` 照原因转告。改过的新版技能写在对话目录里，`--skill` 写它的目录，会随请求送到那台电脑，只给这次评测用。命令在前台等到结束，一次等不完就再运行同一条，会接着等同一次；没有等到结果不说已经跑完。返回 `own_computer` 表示这种智能体还不能从云端请求，请用户在自己电脑上运行同一条命令。
     返回里的 `url` 是 superevolve.ai 侧边栏里的这张表，发给用户。
     在沙箱里提示命令没有运行时，请用户放行到沙箱外。用户平时经自己的脚本启动智能体时，用 `SE_CODEX_PROGRAM` 或 `SE_CLAUDE_CODE_PROGRAM` 指定。技能依赖桌面版独有的连接器、记忆或电脑操作时，先说明测不到这些。

## 智能体自己答题

**智能体自己答题，把答案写进表里。** 用户让你（或别的智能体）来答这张表的题时：
  1. `se table show 任务ID --questions --json` 只返回题号 `case` 和完整题面 `task`，不含期望答案、评分标准和得分。作答前不要用别的命令看这张表。
  2. 每题单独作答，写成 `{"run":{"id":"这次运行的编号","model":"模型","harness":"智能体","prompt":"组件包，没装就写不装技能"},"answers":[{"case":"题号","reply":"回答","description":"一句说明，可省略","files":["产物路径，可省略"]}]}`。四样运行信息都要如实写，重答一遍用新编号。没答的题不写，表里显示待运行，不要编。
  3. `se table show answers.json --task 任务ID --json` 写成新的一列实际回答，左列期望答案沿用表里的。已登录时同时存到工作区，原来的列和评价都保留。
     返回 `view_id` 就是写成功了；`"page": "unavailable"` 只表示沙箱里打不开本机页面。`workspace_reached: false` 表示没传到工作区，原因在 `workspace_problem`。在用户电脑上多半是沙箱没放行网络，放行后运行 `se table show 任务ID --json` 补传。
  4. 从外面启动 Codex 时，要放行网络和存档目录：`codex exec -m 模型 -s workspace-write -c sandbox_workspace_write.network_access=true --add-dir ~/.config/superevolve`，提示词里用 `$技能名` 点名要用的技能。
