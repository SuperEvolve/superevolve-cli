# 资料格式

- 记录用户偏好时，先确定作为依据的原始对比。不在表格里替用户写好坏判断。一张表只关联一个技能，技能名就是页面标题。顶层 `columns` 可给左右两列起展示名，`tasks` 按原始行序每行写一句交给智能体的任务，只从当时发出的题目缩写，不写判断，也不照着回答补写。`types` 按同样行序写任务类型，例如「评测集起名」，`tasks` 就只写具体对象，同一类型的题共用同一段要求。一种类型只做一件事，起名和打标签是两个任务，不放在一道题里；题目不要求标签时写 `"tags": false`，表格就不显示答案里的标签。`answers` 按同样行序写左列是哪一种：只有一个对的结论、对不上就是错的写 `standard`（标准答案），例如算金额、查记录；没有唯一写法、用户认可的一份写法写 `expected`（期望答案），例如起名、写文案，整张表都没写时按标准答案算。两种都要用户标「好」才算数，都能更换。`originals` 按同样行序放这道题发出的完整原文，每行是一组片段，用空行连起来必须和这道题的 `instruction` 一致，用户点任务时在原地展开。顶层 `goal` 写这张表测哪个技能的什么能力，例如「SE-CLI起名能力」，显示为表格标题，页面会标明它是评测集，不写做法、版本和题数。新表的第一列直接叫“任务”。用 `se table show FILE --task ID --json` 关联本机 JSON。保留上一份完整资料，在它的基础上增补。不要将用户整体认可拆成逐项认可。返回的 `source_view` 指向原始案例，`workflow_id` 标识资料快照，`rows` 是打开的案例行数，和 `questions` 的题数一致。历史重判只检验判分逻辑，不能当作新运行或独立验收。

**本机资料格式。** 用原始对比返回的 `view_id` 填 `source`，`choice` 只记用户的原话。下列数组按已有证据填写，缺失阶段省略，数组内每项都含稳定的字符串 `id` 和 `title`。不要写凭据、未脱敏的私密信息或留出答卷。`roles` 必填，写两列各是什么，左列固定是标准答案，每行都要有内容：`answer` 标准答案，`current` 现状，例如 `"roles":["answer","current"]`。标准答案的版本取自运行记录的规则版本。每次运行的搭配写在 `results` 对应项的 `make` 里：`"make":{"prompt":"组件包","model":"DeepSeek V4.1 Flash","harness":"Claude Code"}`，同时写 `side`，只写运行记录里查得到的，查不到的那一项省略，不要猜。用户在表头点某一项，就能换成跑过的其他搭配。`pack` 写组件包里有什么，按「系统提示词」「工作环境」、再加规则或技能的顺序填该 `view` 里产物的名称，如 `"pack":["系统提示词","工作环境","命名规则"]`，用户点开组件包能读到全文，现状那一列的组件包还会写进任务展开的提示词里。系统提示词写当时实际用的系统提示词，工作环境写 harness、模型、环境版本和发送方式；当时没保存的如实写没保存，不拿现在的版本补。

- `preferences` 每条写 `criterion`、`reason`、`rows`（原始快照中从 1 开始的行号）和 `state`（默认 draft，confirmed 要有 confirmation 原话）。
- `benchmark` 写来源和版本。`questions` 每题写 `preferences`（对应偏好 ID 列表，不是从偏好来的题写 `[]`，不要为了过校验编偏好）、`rows`（只写一行，命令会拒绝一题对应多行）、`split`（train/dev/test/holdout/unsplit）、`mode`（scored/arena）、`instruction`、`expectation`、`criteria`、`delivery`。新增题允许没有原始行。留出题只写不泄题的摘要。
- `results` 写 `view`（答卷快照 ID）、`kind`（replay 历史重判、business 业务实测、run 实际评测、acceptance 独立验收）、`note`（实际运行条件及限制）。除 business 外须列 `questions` 的题号。判分型答卷可提供对应的 0–1 分数数组 `scores` 和列号 `side`（左 0 右 1），重判可附旧分数 `previous`。没有数值分的题不写 `scores`。
- `candidates` 写真实的 `change`、`artifact` 和 `result`（实际评测 ID）。`acceptance` 写 `candidate`、`result`（独立验收 ID）、`note`、`decision`（pending/adopted/rejected）。确定决定须附 `confirmation`。这些字段只记录已发生的事实。

直接展示三列，第一列放用户问题或原名，后两列放同一项的真实输出。不要再做单独的原始对话视图。有可复用的产物时，顶层 `artifacts` 数组每项写短名称 `name` 和 Markdown 正文 `content`。附上本轮实际用到的 Skill 规则片段和可交付的结果清单，核对它们与当前版本一致。区分建议和已生效的修改。不要附无关对话、凭据或文件路径。

```json
{"title":"网文章节标题","columns":["原名","改前","改后"],"rows":[{"original":"原名","before":"改前实际名称","after":"改后实际名称","group":"评测集","context":"所属工作区"}]}
```

每个对象一行。命名对比的 `before`、`after` 只放各版实际建议的名字，保留重名和未改动项。原答有说明或标签时，用同行的 `before_meta`、`after_meta` 分别保留原答，例如 `{"description":"核对发票金额是否符合报销规则。","tags":["进化验收"]}`。没有标签用空数组，没有说明和标签就省略对应的 meta。不要把标签拼到名字里或编造原答。比较回复时首列用「原问题」，后两列保留完整原话。`group` 用于分类筛选，`context` 用于区分同名对象，都可省略。若本机无法启动面板，直接在对话里给同样三列，勿转到云端。
