# Aider Debug Lab - 异常、边界与故障注入

工作目录：`C:\Code\AI\aider_study`

本文件只记录异常和边界实验的操作；正常流程见 [DEBUG_SCENARIO.md](DEBUG_SCENARIO.md)，每个小节后的“CS”链接打开 `callstack` 目录中的对应 txt。

## 开始前

- 先跑通 `DEBUG_SCENARIO.md` 第 1～4 节。
- 执行 `git status`，确认工作区已有修改属于你本人。
- 建议创建独立分支：`git switch -c debug-fault-lab`。
- 假响应和临时调试改动不要提交。
- 下列需要注入的响应由调试器、mock 或测试替身提供，不依赖真实 provider 恰好出错。
- 使用 `--dry-run` 只观察解析和计划修改；需要验证真实创建、写入或提交时，去掉该参数重启。

## 1. 先分清故障发生在哪一层

按下面顺序判断：

1. 模型调用是否失败：认证、网络、超时、限流、空响应、流中断。
2. 模型是否返回了不合法的 edit format。
3. 编辑是否在 `allowed_to_edit` 或 `write_text` 阶段被拒绝、过滤或写盘失败。
4. 文件修改成功后，lint 或 test 是否失败并进入 `reflected_message`。

## 2. 固定假响应：编辑协议和解析边界

启动：

```powershell
python -m aider --dry-run --no-restore-chat-history --verbose
```

输入：

```text
/add study\aider_lab\calculator.py study\aider_lab\test_calculator.py
```

在 `aider/coders/base_coder.py` 的 `apply_updates` 设置断点，停在 `get_edits` 调用前。用一次真实请求命中断点，然后在调试器 Locals/Watch 中替换 `self.partial_response_content`。`--dry-run` 会阻止真实写盘和提交。

<a id="exp-edge-2-1"></a>
### 2.1 标准 whole 响应 [CS](callstack/edge_2.1_标准whole响应.txt) [BP](breakpoint/callstack-edge-2.1.manifest)

把 `partial_response_content` 设为：

````text
study\aider_lab\calculator.py
```
def add(a, b):
    return a + b
```
````

预期：生成一个 `calculator.py` 的 edit，内容是这个完整文件块，不写入磁盘。

<a id="exp-edge-2-2"></a>
### 2.2 同名代码块出现两次 [CS](callstack/edge_2.2_同名代码块重复.txt)

在假响应中放两个相同文件名的完整文件块，并给不同内容。

预期：按 `block`、`saw`、`chat` 的来源优先级去重；来源相同时保留先出现的一条。检查最终的 `edits`。

<a id="exp-edge-2-3"></a>
### 2.3 没有文件名 [CS](callstack/edge_2.3_没有文件名.txt)

1. 只保留一个聊天文件，注入只有代码围栏、没有上一行文件名的响应。
2. 预期：Aider 回退到唯一的聊天文件。
3. 再加入第二个聊天文件，重复实验。
4. 预期：Aider 抛出 `ValueError`，提示缺少文件名。

<a id="exp-edge-2-4"></a>
### 2.4 只有开头围栏，没有结尾围栏 [CS](callstack/edge_2.4_没有结尾围栏.txt)

注入只有开头 ```` ``` ````、没有结尾围栏的响应。

预期：记录解析器是否仍把已收集的行追加到 `edits`，不要只按直觉判断结果。

<a id="exp-edge-2-5"></a>
### 2.5 代码块里只写半个文件并带 "..." [CS](callstack/edge_2.5_半个文件.txt)

注入让 `calculator.py` 只剩一个函数并带 `...` 的完整文件块。

预期：观察 `--dry-run` 是否把它当成完整新文件；`WholeFileCoder` 不检查语法，也不会证明原文件内容完整。

<a id="exp-edge-2-6"></a>
### 2.6 diff 格式错误 [CS](callstack/edge_2.6_diff格式错误.txt) [BP](breakpoint/callstack-edge-2.6.manifest)

1. 输入 `/chat-mode diff`。
2. 在 `apply_updates` 前注入缺失上下文或无法匹配的 `SEARCH/REPLACE` 块。
3. 继续运行，记录是否设置 `reflected_message` 并发起下一次 LLM 请求。
4. 完成后输入 `/code`。

## 3. 模型调用故障

建议用单元测试式 mock 或临时调试启动器注入，不要用真实账单制造限流。项目已有示例：

```text
tests/basic/test_sendchat.py
tests/basic/test_history.py
```

<a id="exp-edge-3-1"></a>
### 3.1 认证失败 [CS](callstack/edge_3.1_认证失败.txt)

在 `Model.send_completion` 前注入不可重试的 `AuthenticationError`。

预期：显示认证错误并返回，不进行重试。

<a id="exp-edge-3-2"></a>
### 3.2 超时和限流 [CS](callstack/edge_3.2_超时和限流.txt) [BP](breakpoint/callstack-edge-3.2.manifest)

依次注入 `Timeout` 和 `RateLimitError`。

预期：按指数退避重试，记录 `retry_delay`、重试次数和最终退出结果。

<a id="exp-edge-3-3"></a>
### 3.3 空响应 [CS](callstack/edge_3.3_空响应.txt)

让 `completion.choices` 为空，或让 `message.content` 为空。

预期：记录是否进入 `show_send_output` 的错误分支、`partial_response_content` 是否为空，以及是否产生 edits。

<a id="exp-edge-3-4"></a>
### 3.4 流式响应中途中断 [CS](callstack/edge_3.4_流式中断.txt)

让流先返回部分内容，再抛出异常。

预期：检查 `partial_response_content` 保留了多少、日志响应状态是什么，以及半截内容是否会被错误应用。

<a id="exp-edge-3-5"></a>
### 3.5 提交说明或摘要模型失败 [CS](callstack/edge_3.5_提交说明或摘要失败.txt)

分别让提交说明模型和摘要模型返回错误。

预期：记录 weak model 到 main model 的 fallback 顺序、最终提示和主编辑任务是否继续。

## 4. 文件可见性和编辑边界

先用 `--dry-run` 观察；需要验证新文件创建、写入和提交时去掉该参数重启。

<a id="exp-edge-4-1"></a>
### 4.1 修改未加入聊天的已有文件 [CS](callstack/edge_4.1_修改未加入文件.txt) [BP](breakpoint/callstack-edge-4.1.manifest)

1. 只执行 `/add study\aider_lab\calculator.py`。
2. 注入提出修改 `study\aider_lab\test_calculator.py` 的假响应。
3. 分别选择 `No` 和 `Yes`。

预期：出现 `Allow edits to file that has not been added to the chat?`；`No` 会过滤该 edit，`Yes` 会把文件加入 `abs_fnames`。

<a id="exp-edge-4-2"></a>
### 4.2 修改 gitignore 文件 [CS](callstack/edge_4.2_修改gitignore文件.txt)

注入提出修改 `build/aider_debug_ignored.py` 的假响应。

预期：命中 `.gitignore`，显示跳过警告，不进入写入。

<a id="exp-edge-4-3"></a>
### 4.3 创建不存在的新文件 [CS](callstack/edge_4.3_创建新文件.txt)

1. 注入提出创建仓库内新文件的假响应。
2. 分别选择 `No` 和 `Yes`。

预期：出现 `Create new file?`；选 `Yes` 且非 `--dry-run` 时，文件被创建、加入 `abs_fnames`，必要时进入 `git add` 和自动提交。

<a id="exp-edge-4-4"></a>
### 4.4 一次响应提出多个文件 [CS](callstack/edge_4.4_多文件响应.txt)

在假响应中放入两个文件名和代码块，对一个允许、一个拒绝。

预期：观察 `edits` 是否拆分、是否逐文件确认，以及被拒绝的路径是否只过滤自身。

<a id="exp-edge-4-5"></a>
### 4.5 写入失败 [CS](callstack/edge_4.5_写入失败.txt)

移除非 dry-run 进程，在 `apply_edits` 调用 `io.write_text` 前注入只读路径或无效路径。

预期：记录异常在哪一层捕获、`edited` 集合和 `reflected_message` 的内容，以及是否发生部分提交。

## 5. 上下文压力和 ChatSummary

<a id="exp-edge-5-1"></a>
### 5.1 低阈值触发摘要 [CS](callstack/edge_5.1_低阈值触发摘要.txt) [BP](breakpoint/callstack-edge-5.1.manifest)

启动：

```powershell
python -m aider --max-chat-history-tokens 50 --no-restore-chat-history --auto-test --test-cmd "python -m unittest discover -s study\aider_lab -p test_*.py -v" --verbose
```

加入 `calculator.py`、`test_calculator.py`，完成一次简单修改，然后检查：

- `summarizer.too_big` 的返回值。
- `summarizer_thread` 是否创建。
- 最新 `llm_exchanges` 中是否出现以聊天摘要为 system prompt 的请求。

<a id="exp-edge-5-2"></a>
### 5.2 旧内容压缩、新内容保留 [CS](callstack/edge_5.2_旧内容压缩.txt)

1. 在 `aider/history.py` 的 `summarize_real` 和 `summarize_all` 设置断点。
2. 准备超过 4 条且总 Token 超过阈值的 `done_messages`，触发摘要。
3. 观察 `split_index`、`tail`、`keep`、`depth` 和递归调用。

预期：旧 head 被摘要，recent tail 尽量保留；消息太少或 `depth > 3` 时走 `summarize_all`。

<a id="exp-edge-5-3"></a>
### 5.3 /clear 与后台线程竞态 [CS](callstack/edge_5.3_clear与后台线程竞态.txt)

1. 在 `summarize_worker` 设置断点或人为暂停线程。
2. 主线程输入 `/clear`。
3. 继续线程，再发一个新问题。
4. 检查 `done_messages`、`summarizing_messages` 和新请求是否带入旧摘要。

预期：记录 `/clear` 是否影响了运行中的摘要线程，以及线程结束时摘要能否写回。

## 6. Token 上限和 RepoMap 压力

<a id="exp-edge-6-1"></a>
### 6.1 check_tokens 边界 [CS](callstack/edge_6.1_check_tokens边界.txt) [BP](breakpoint/callstack-edge-6.1.manifest)

1. 在 `send_message` 调用 `check_tokens` 前暂停。
2. 临时把 `main_model.info["max_input_tokens"]` 调小，使估算 Token 超限。
3. 继续运行，分别选择 `Try to proceed anyway?` 的 `No` 和 `Yes`。

预期：选 `No` 不调用模型；选 `Yes` 继续请求，并观察 provider 的上下文超限响应。

<a id="exp-edge-6-2"></a>
### 6.2 RepoMap 开关与刷新 [CS](callstack/edge_6.2_RepoMap开关与刷新.txt)

分别用以下参数启动，比较最新 `*_req.txt` 的 `chunks.repo`：

```text
--map-tokens 0
--map-tokens 256
--map-refresh manual
--map-refresh always
```

预期：`--map-tokens 0` 不发送 RepoMap，但不会关闭 `/add` 的完整文件；其他参数影响 RepoMap 的大小和刷新时机。

<a id="exp-edge-6-3"></a>
### 6.3 .aiderignore [CS](callstack/edge_6.3_aiderignore.txt)

1. 打开 `/map` 和最新 `*_req.txt`。
2. 确认 `tests/fixtures/` 不进入 RepoMap，因为项目根 `.aiderignore` 已排除该目录。
3. 如临时修改 `.aiderignore`，重启或触发刷新后再次比较 `/map`。
4. 实验完成后手工恢复 `.aiderignore`，并检查 `git diff`。

## 7. 每组实验后的检查

1. 输入 `/diff` 检查误改。
2. 执行 `git status --short` 检查临时文件。
3. 查看最新 `llm_exchanges`，确认请求类型是主对话、提交说明、摘要还是反射修复。
4. 确认调试器中临时替换的变量或代码没有留在源码里。
5. 需要恢复基线时，执行 `DEBUG_SCENARIO.md` 第 6.5 节。
