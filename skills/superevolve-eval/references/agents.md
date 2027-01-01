# 保存、精修和复测智能体

在当前工作区用 `se agent list --json` 看保存的智能体和最新版本，`se agent versions <名称> --json` 看保存历史，`se agent show support@v2 --json` 核对指定版本。使用 `--workspace <编号>` 时，以下命令都要保持同一选择。

1. 要修改某一版，用 `se agent pull support@v2 -o ./edit --json`，不写版本就是最新版。进化批准的版本在批准时已存成该智能体的新版本，用 `se agent versions support --json` 找到来源为 evolve 的那一版再拉。保留目录旁边的版本和指纹文件。客户原文件只有在用户授权范围内才能修改。
2. 编辑后用 `se agent push support ./edit --json` 保存。评测本地目录时写成路径（`--agent ./edit`）；只写 `support` 指的是仓库里的最新版，不是同名的本地目录。若收到 `harness_conflict`，先保留本地修改，拉取最新版本到新目录，核对差异再提交。需要临时评测时可使用 `se agent candidate ./edit --json`。
3. 用实际返回的版本执行 `se eval run my-bench@2 --split train -t agent --agent support@v3 --no-wait --json`。比较时固定题集版本、切分和模型条件。保存配置不会自动切换在用版本。
4. 用户询问花费时，按 `usage.charged_credits` 说明实扣积分，缺失时明确尚无完整记录。整轮费用已含模型、沙盒和工具，单题均摊用实扣总额除以题数。单看模型时用 `usage.model_credits` 的总额除以有模型扣费的题数，勿重复相加。
