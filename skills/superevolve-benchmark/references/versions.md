# 版本和精修

只改几道题、加几道题，不用下载目录：用 [`se benchmark question`](../SKILL.md#建评测集加题改题)，改完直接评测。本页说的是查版本，以及要改评分程序、运行环境时整个目录下载再推回。

## 云端题集的版本和质检

出题、改题、评测和进化默认都在平台完成。每次发布固定一个版本，查询和比较直接使用云端记录。版本查询直接用 `se benchmark versions NAME --json`，比较两个版本用 `se benchmark diff NAME OLD NEW --json`。

```bash
se benchmark versions <评测集> --json
se benchmark default <评测集> <版本号> --json
se benchmark diff <评测集> 0.1.0 0.2.0 --json
se benchmark checks <评测集>@0.2.0 --json
```

报告实际修改的题目，分开说明验题、试跑与审题结果。逐题检查和整套题的难度结论分开报告。没有当前版本的证据时，说明缺少哪项。评测前核对版本号与默认版本是否与用户选择一致。

## 下载或精修指定版本

用户请求下载时，只导出指定版本，到第 1 步结束。不要自动初始化 Git、提交用户文件或上传仓库历史。用户请求改题时，优先在原云端作业上修改。确实需要直接编辑已发布版本时，由智能体在隔离的临时目录里完成下列步骤，无需用户手动管理文件。

1. 拉到一个新目录：

   ```bash
   se benchmark pull <评测集> [--version <版本>] -o <新目录> --json
   ```

   目录里一道题一个子目录，另有 `splits.json`（每道题在哪份切分）和 `.superevolve/dataset.json`（从第几版拉的，不要手改）。目录要不存在或是空的（`directory_not_empty`）。

2. 只改用户要改的题。新加的题写进 `splits.json` 的某份切分；已有的题不换切分，服务端会拒。

3. 推回：

   ```bash
   se benchmark push <目录> --version <新版本号> [--default] --json
   ```

   - 你拉的那一版还是最新版：整个目录登记成新的一版，`.superevolve/dataset.json` 跟着更新，同一个目录可以接着改、接着推。
   - 改过和新加的题要验过才登记。没验过的，`se benchmark push` 先在云端验它们（和 `se benchmark check` 一样，用 `splits.json` 里的运行时），都通过再推，不用你先跑 `se benchmark check`。等太久被打断，重跑同一条命令，它会接着等那次验题。
   - 有题没通过（输出里 `checks` 各项的 `tasks` 有 `passed: false`）：这次没登记。结论是 `not_run` 的题没跑到，看验证任务的结束原因（比如余额用完）告诉用户；别的结论按它改那道题，再推。
   - 报 `dataset_conflict`：你拉下来之后别人已经推了新版本，这次没登记。把最新版拉到另一个目录，把你的改动搬过去，再推那个目录。不要拿旧目录硬推。
   - 拉下来的目录只能推回原来的评测集。

4. 用一两句话告诉用户：登记成了第几版，改了、加了、删了哪几道题。
