# 用户导入的智能体轨迹

用户导入的轨迹（智能体真实干活的记录）在 `~/files/trajectories/` 下，一次导入一个目录，目录名是"导入时间-来源-文件名"。它们是出题的好材料：智能体在哪里真的做错了，就照着那里出题。

- **先看 `import.json`**：`jq '{status, source, name, conversion, error}' import.json`。
  - `status` 是 `written`：转成了 ATIF，在 `trajectory.json`。
  - `status` 是 `degraded`：也转成了，但有记录没转进去，`conversion.bad_lines` 和 `conversion.left_out` 写着少了什么。
  - `status` 是 `unconverted`：没转换，存的是脱敏后的原文 `original.redacted`（原文件有普通扩展名时带着它，比如 `original.redacted.jsonl`；`import.json` 的 `files` 写着它的名字），用 `grep -n`、`sed -n` 按行读。
- **用 `jq` 找真实的失败，不要从头读到尾**（轨迹可能有几万步）：

  ```bash
  # 失败的工具调用：Claude Code 和 dsh 标了失败，Codex 看命令的退出码
  jq -c '.steps[] | select(any(.observation.results[]?; .extra.tool_result_is_error == true or .extra.is_error == true or (.content | tostring | test("(exited with code|Exit code:) [1-9]")))) | {step_id, calls: [.tool_calls[]? | {function_name, arguments}], results: [.observation.results[].content | tostring | .[0:500]]}' trajectory.json
  # 用户说的话：要求，以及"不对""还是不行"这样的纠正，往往指着真正的失败
  jq -r '.steps[] | select(.source == "user") | "\(.step_id): \(.message | tostring | .[0:300])"' trajectory.json
  # 某一处前后几步
  jq '.steps[] | select(.step_id >= 40 and .step_id <= 45)' trajectory.json
  ```

  报错之后智能体自己改好了的，不算失败。要找的是做错了没发现、反复试不通、被用户纠正的地方。
- **写一份短说明，用 `--file` 传给出题**：存在当前目录（比如 `轨迹要点.md`），写清这份轨迹里智能体在做什么任务、在什么环境里（语言、工具、目录）、哪几处失败了（步号，摘几行关键的报错或对话）、怎样才算做对。一两页就够。然后 `se benchmark author start ... --file 轨迹要点.md`。
- **不传整份轨迹**：不把 `trajectory.json`、`original.redacted`（或带扩展名的它）或整个导入目录传给 `--file`。整份又大又杂，出题要的只是失败在哪、怎样算对；而且脱敏只去掉认得出形状的值和用户给的词，对话、代码和文件内容都原样在里面，只摘需要的几行。
- **脱敏留下的占位符不是数据**：`[已脱敏:<类>#<号>]`（比如 `[已脱敏:email#1]`、`[已脱敏:secret#3]`）是导入时去掉的值，用户目录换成了 `~`。同一份轨迹里号相同就是同一个值。不要把占位符当成真实的输入、配置或期望输出写进说明和出题要求，也不要问用户原值是什么。题目需要这样的值，就在说明里写"这里要一个编造的邮箱"这类话，让出题服务自己造。
- 用户给的是一份还没导入的轨迹文件（Claude Code、Codex 的会话记录等），先运行 `se trajectory import <文件> --json` 导入，它会脱敏、转换，存进 `~/files/trajectories/`；再读导入后的那份，不读原文件。
