# Aider Debug Lab

工作目录：`C:\Code\AI\aider_study`

本文件只记录实验操作；每个小节后的“CS”链接打开 `callstack` 目录中的对应 txt；Coder 类型见 [coder_types.txt](callstack/coder_types.txt)。异常与边界实验见 [DEBUG_SCENARIO_EDGE.md](DEBUG_SCENARIO_EDGE.md)。

## 开始前

- Python 版本：`>=3.10,<3.15`。
- 首次安装依赖：`python -m pip install -e .`
- 创建 `.env`，配置 `AIDER_MODEL`、所选 provider 的 API Key，以及 `AIDER_CHAT_LANGUAGE=zh`。
- `.env` 不提交，必须由每个使用者自行配置。
- Visual Studio F5 首次使用时，可能需要右键 `aider_debug_launcher.py`，选择 `Set as Startup Item`。
- F5 默认配置没有 `--auto-test`；完整实验使用下面的终端启动命令。

在项目根目录启动：

```powershell
python -m aider --auto-test --test-cmd "python -m unittest discover -s study\aider_lab -p test_*.py -v" --verbose
```

模式：

- `ask>`：只问答，不修改文件。
- `>`：默认 code 模式，可编辑文件。
- `/ask` 切到只读模式，`/code` 切回可编辑模式。

实验输入规则：

- 除非以 `!` 开头，下面的输入都发给 Aider。
- 一次只做一个步骤。
- 修改文件前先 `/add` 加入聊天。

## 1. 查看配置和上下文

依次输入：

```text
/settings
/tokens
/map
/add study\aider_lab\calculator.py study\aider_lab\test_calculator.py
!grep-ast --no-color -n "def " study/aider_lab/calculator.py
```

预期：能看到当前模型设置、Token 估算、RepoMap 输出、两个文件加入提示，以及 `calculator.py` 的函数结构。

<a id="exp-core-1-1"></a>
### 1.1 恢复历史记录（F5） [CS](callstack/core_1.1_恢复历史记录.txt) [BP](breakpoint/callstack-1.1.manifest)

1. 在 `aider_debug_launcher.py` 中确认 `DEBUG_ARGS` 使用 `--no-restore-chat-history`，按 F5，输入 `历史测试标记 alpha-123`，然后按 Shift+F5 停止。
2. 保持配置再按 F5，输入 `请复述历史测试标记 alpha-123`。
3. 预期：模型无法回忆该标记。
4. 把 `DEBUG_ARGS` 改为 `--restore-chat-history`，保存后按 F5，再输入同一句。
5. 预期：模型能回忆该标记。

## 2. 用 /ask 只回答，不修改文件

输入：

```text
/ask
```

再输入：

```text
只根据当前上下文解释 study/aider_lab/calculator.py 中 add 和 divide 的行为，以及测试覆盖了哪些情况。不要修改任何文件。
```

预期：

- 模型解释 `add`、`divide` 和现有测试。
- 不产生文件修改，不执行自动提交。
- `calculator.py` 仍由 `add`、`divide` 组成，测试覆盖正常加法、除法及除零异常。

完成后输入：

```text
/code
```

<a id="exp-core-2-1"></a>
### 2.1 RepoMap 随请求发送及关闭对比 [CS](callstack/core_2.1_RepoMap.txt) [BP](breakpoint/callstack-2.1.manifest)

1. 打开最新的 `llm_exchanges\*\*_req.txt`，确认请求里包含 `Here are summaries of some files` 的 RepoMap 摘要。
2. 输入 `/exit`。
3. 关闭 RepoMap 后重新启动：

```powershell
python -m aider --map-tokens 0 --auto-test --test-cmd "python -m unittest discover -s study\aider_lab -p test_*.py -v" --verbose
```

4. 依次输入：

```text
/add study\aider_lab\calculator.py study\aider_lab\test_calculator.py
/tokens
/ask
只根据当前上下文解释 study/aider_lab/calculator.py 中 add 和 divide 的行为，以及测试覆盖了哪些情况。不要修改任何文件。
```

预期：

- `/tokens` 显示 `Repo-map: disabled because map_tokens == 0`。
- 新的 `*_req.txt` 不再包含仓库摘要。
- 已 `/add` 的完整文件仍在请求中。

## 3. 修改、lint、测试和自动提交

确认当前为 code 模式，并确认文件已加入聊天：

```text
/code
/add study\aider_lab\calculator.py
```

输入：

```text
只修改 study/aider_lab/calculator.py：为 add 和 divide 添加类型检查，非 int/float 参数抛出 TypeError；保持现有测试行为不变，不要修改测试文件。
```

如果 Aider 询问是否允许修改，输入 `y`。修改完成后输入：

```text
/diff
/test
```

预期：显示 `calculator.py` 的修改，3 个测试通过，Aider 创建自动提交。

<a id="exp-core-3-1"></a>
### 3.1 编辑格式与返回内容 [CS](callstack/core_3.1_编辑格式与返回内容.txt) [BP](breakpoint/callstack-3.1.manifest)

1. 输入 `/exit`，启动一个 dry-run 进程：

```powershell
python -m aider --dry-run --no-restore-chat-history --verbose
```

2. 输入 `/add study\aider_lab\calculator.py`，切换到 `whole`：

```text
/chat-mode whole
只修改 study/aider_lab/calculator.py，在文件开头添加注释 # format probe。不要修改测试文件。
```

3. 打开最新的 `*_req.txt` 和 `*_res.txt`，确认请求要求返回完整文件，响应包含 `calculator.py` 的完整文件块。
4. 切换格式并重复同一请求：

```text
/chat-mode diff
只修改 study/aider_lab/calculator.py，在文件开头添加注释 # format probe。不要修改测试文件。
```

5. 检查新的 `*_res.txt`，应出现 `<<<<<<< SEARCH`、`=======`、`>>>>>>> REPLACE` 块；由于使用 `--dry-run`，磁盘文件不会被修改。
6. 输入 `/code`，再输入 `/exit`。

<a id="exp-core-3-2"></a>
### 3.2 稳定触发提交说明和摘要请求 [CS](callstack/core_3.2_修改后的辅助请求.txt) [BP](breakpoint/callstack-3.2.manifest)

1. 启动一个低摘要阈值的新进程：

```powershell
python -m aider --no-restore-chat-history --max-chat-history-tokens 50 --auto-test --test-cmd "python -m unittest discover -s study\aider_lab -p test_*.py -v" --verbose
```

2. 输入：

```text
/add study\aider_lab\calculator.py
只修改 study/aider_lab/calculator.py，在文件开头添加注释 # summary probe。不要修改测试文件。
```

3. 如果询问是否允许修改，输入 `y`；等待自动提交和测试完成。
4. 打开 `llm_exchanges\` 中最新的会话目录，依次确认新增请求：

- 提交说明请求：system prompt 要求生成 commit message，`stream` 为 `false`。
- 摘要请求：system prompt 要求 summarize this partial conversation。
5. 输入 `/undo` 撤销刚才的注释提交，再输入 `/exit`。

预期：两个辅助请求都不携带完整聊天历史，并与主修改请求分别记录为不同的请求文件。

<a id="exp-core-3-3"></a>
### 3.3 上下文可见性与编辑边界 [CS](callstack/core_3.3_上下文可见性与编辑边界.txt) [BP](breakpoint/callstack-3.3.manifest)

1. 启动一个 dry-run 进程：

```powershell
python -m aider --dry-run --no-restore-chat-history --verbose
```

2. 只加入 `calculator.py`：

```text
/add study\aider_lab\calculator.py
```

3. 在 `aider/coders/base_coder.py` 的 `apply_updates`（`get_edits` 调用前）设置断点。输入任意修改请求，命中后把 `self.partial_response_content` 临时替换为：

````text
study\aider_lab\test_calculator.py
```
# boundary test
```
````

4. 继续运行，出现 `Allow edits to file that has not been added to the chat?` 时先选 `No`。预期：显示 `Skipping edits...`，`test_calculator.py` 不在 `abs_fnames` 中。
5. 重复第 3～4 步，这次选 `Yes`。预期：`test_calculator.py` 加入 `abs_fnames`，`--dry-run` 显示计划修改但不会写盘。
6. 输入 `/exit`。

## 4. 测试失败和反射修复

输入：

```text
只修改 study/aider_lab/calculator.py，把 add 暂时改成 return a - b，用于验证自动测试失败链路。不要修改测试文件。
```

如果 Aider 询问是否修复测试错误，输入 `y`。

预期：

- 第一次修改导致测试失败。
- Aider 把测试错误作为 `reflected_message`。
- 同一用户提问下再次请求 LLM，模型随后修复 `add`，测试重新通过。
- `llm_exchanges` 中出现同一用户轮次的两组请求/响应。

## 5. Undo、模式切换和 Shell 命令

依次输入：

```text
/diff
/undo
/undo
```

预期：撤销测试失败和修复产生的两次提交。

切换只读模式并提问：

```text
/ask
如果以后要增加 multiply 函数，需要修改哪些文件？说明测试边界，不要改代码。
```

切回 code 模式并本地执行测试：

```text
/code
!python -m unittest discover -s study\aider_lab -p test_*.py -v
```

如果询问是否把命令输出加入聊天，按需要选 `y` 或 `n`。预期：`!` 命令在当前机器本地执行。

## 6. 清理聊天上下文

先移除测试文件：

```text
/drop study\aider_lab\test_calculator.py
```

<a id="exp-core-6-1"></a>
### 6.1 当前进程内清空 [CS](callstack/core_6.1_当前进程内清空.txt) [BP](breakpoint/callstack-6.1.manifest)

输入：

```text
/clear
请复述我们之前讨论过的修改内容。
```

预期：

- 当前消息列表清空，新问题不再引用刚才的会话。
- 不删除磁盘文件或 Git 提交。
- 若后台摘要仍在运行，新回答仍可能带入旧摘要。

<a id="exp-core-6-2"></a>
### 6.2 强制验证干净会话 [CS](callstack/core_6.2_强制验证干净会话.txt) [BP](breakpoint/callstack-6.2.manifest)

输入 `/exit`，然后启动不恢复历史的新进程：

```powershell
python -m aider --no-restore-chat-history --auto-test --test-cmd "python -m unittest discover -s study\aider_lab -p test_*.py -v" --verbose
```

依次输入：

```text
/add study\aider_lab\calculator.py study\aider_lab\test_calculator.py
/ask
请复述我们之前讨论过的修改内容。
```

预期：

- 不提及旧的 `show_greeting.py`。
- 只描述当前加入的 `calculator.py` 和 `test_calculator.py`。

<a id="exp-core-6-3"></a>
### 6.3 会话清理结论 [CS](callstack/core_6.3_会话清理结论.txt) [BP](breakpoint/callstack-6.3.manifest)

- `/clear`：清空当前 Coder 的消息列表，保留文件上下文。
- `/reset`：清空消息列表并移除文件上下文。
- `/exit` + 新进程：建立最可靠的会话边界。

<a id="exp-core-6-4"></a>
### 6.4 状态分层和后台摘要 [CS](callstack/core_6.4_状态分层和后台摘要.txt) [BP](breakpoint/callstack-6.4.manifest)

1. 在 `format_chat_chunks()` 返回前设置断点，重复一次只读提问。
2. 观察 `cur_messages`、`done_messages`、`chunks` 和 `messages`。
3. 如果 `done_messages` 超过阈值，确认出现聊天摘要的后台请求。
4. 输入 `/exit` 后，摘要可能已经发起但不会再被后续请求使用。

<a id="exp-core-6-5"></a>
### 6.5 下次获得干净环境（命令） [CS](callstack/core_6.5_下次获得干净环境.txt) [BP](breakpoint/callstack-6.5.manifest)

在 PowerShell 中依次执行：

```powershell
Set-Location C:\Code\AI\aider_study
Copy-Item -LiteralPath 'study\aider_lab\baseline\calculator.py.baseline' -Destination 'study\aider_lab\calculator.py' -Force
Copy-Item -LiteralPath 'study\aider_lab\baseline\test_calculator.py.baseline' -Destination 'study\aider_lab\test_calculator.py' -Force
Remove-Item -LiteralPath 'study\aider_lab\.aider.chat.history.md' -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath 'study\aider_lab\.aider.input.history' -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath 'C:\Code\AI\aider_study\study\aider_lab\__pycache__' -Recurse -Force -ErrorAction SilentlyContinue
python -m unittest discover -s study\aider_lab -p test_*.py -v
```

可选清空交互日志：

```powershell
Remove-Item -LiteralPath 'C:\Code\AI\aider_study\llm_exchanges' -Recurse -Force -ErrorAction SilentlyContinue
```

验证基线应为 `Ran 3 tests`、`OK`。然后启动全新 Aider：

```powershell
python -m aider --no-restore-chat-history --auto-test --test-cmd "python -m unittest discover -s study\aider_lab -p test_*.py -v" --input-history-file "study\aider_lab\.aider.input.history" --chat-history-file "study\aider_lab\.aider.chat.history.md" --verbose
```

进入后执行：

```text
/add study\aider_lab\calculator.py study\aider_lab\test_calculator.py
/ask
```

如需隔离自动提交，可在启动前执行：

```powershell
git switch -c debug-lab-run
```
