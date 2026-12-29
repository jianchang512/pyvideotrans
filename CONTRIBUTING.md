# Contributing Guide

Thank you for your willingness to contribute to pyvideotrans. This is a video translation tool aimed at **non-technical users**, covering speech recognition, translation, TTS, audio-video alignment, UI interaction, and other areas. The project is maintained by hobbyists; its code style and quality are not held to strict standards, and the focus is on **solving practical engineering problems**.

---

## 1. Development Environment

The project is currently developed and tested mainly on **Python 3.10**. `pyproject.toml` restricts it to `>=3.10, <3.11`. **Versions above 3.10 have not been fully tested or verified for dependency compatibility**.

The project uses `uv` for dependency management. The UI is built on **PySide6**, and video processing relies on FFmpeg.

```bash
git clone https://github.com/jianchang512/pyvideotrans.git
cd pyvideotrans
uv sync
```

If you don't use `uv`, you can also install manually according to `requirements.txt`, but using `uv` is recommended to stay consistent with CI and the documentation.

---

## 2. Core PR Principles

### 1. Prefer lightweight PRs and avoid large-scale refactoring

This is the most important PR principle for this project.

A PR should do one thing if possible. If you're fixing a bug, cleaning up a module, or improving one type of logging, do just that. Large-scale refactoring makes review nearly impossible and makes it hard to tell whether behavior changes come from the feature itself or from the refactor.

### 2. AI-assisted code is acceptable, but code must be human-readable and understandable

**Avoid generating a large batch of code with AI in one go and submitting it directly**. Typical warning signs include a PR that modifies dozens of files or adds hundreds of lines of logic without corresponding tests or manual verification. Such PRs are hard to trust and hard to merge.

Comments can be in Chinese or English; prefer matching the language of existing comments in the file. The project's code is currently messy and lacks type hints. You aren't required to fill in all type hints in your changes, but for new or modified key functions, if parameter and return value meanings aren't obvious, consider adding simple type annotations or brief comments.

### 3. Must be compatible with Windows / macOS / Linux

pyvideotrans's core users are spread across all three platforms, and source deployment on macOS/Linux is clearly documented. Your changes must not introduce missing dependencies, path-handling errors, or behavioral differences on any platform.

Specific points to watch:

- **Path handling**: use `pathlib` or `os.path.join`; don't hardcode `/` or `\`.
- **Subprocess calls**: pay attention to behavioral differences of `shell=True` on Windows and Unix; prefer list-form arguments.
- **Dependency imports**: if a change introduces a package available only on one platform, you must use conditional imports and provide fallback behavior or a clear error message.
- **Encoding and newlines**: explicitly specify `encoding="utf-8"` for file reads/writes to avoid garbled text caused by Windows default encoding.

### 4. UI changes: you must actually launch the UI and run a task once

**Automated tests alone cannot prove a UI change is problem-free.**

pyvideotrans's UI layer is tightly coupled with task configuration, window state, signal delivery, and background threads. Changing a button's text or adjusting a layout can cause widget lookup failures, broken signal bindings, or a parameter not being collected correctly when a task starts. These issues are easily masked by mocks in pure unit tests but surface immediately when you launch the real UI and run a task.

Therefore, any change involving `videotrans/ui/` or `videotrans/winform/` must explicitly state in the PR description:

- You actually launched the UI, rather than only running offscreen tests;
- You ran at least one complete task in the UI, such as translating, transcribing, or dubbing a short video, and confirmed there were no errors or hangs;
- If the change involves a specific channel or mode, state which one you tested.

Without this verification, maintainers cannot judge a UI PR's usability from code review alone.

### 5. Avoid introducing new dependency modules when possible

The project already has quite a few dependencies. **Try not to introduce new dependency modules**. If you really need to, prefer:

- functionality that can be achieved with the Python standard library;
- pure-Python, zero-dependency, or minimally dependent modules;
- avoiding heavy frameworks, packages that require compilation, or packages with uncertain cross-platform compatibility.

---

## 3. Code and Commit Conventions

### 1. Code Style

The project does not currently enforce a single linter configuration, nor does it pursue strict standards and quality requirements; **the focus is on solving practical engineering problems**. But please at least maintain the following baseline:

- Follow the existing style of the file, including indentation, quotes, and naming conventions.
- Don't reformat an entire file as a side effect in a PR.
- For new or modified functions, add type annotations or brief comments when parameter and return value meanings aren't obvious.
- Messy code and missing type hints are the current state of the project. You can clean them up gradually, but you aren't required to make a big change all at once. When cleaning up code, prioritize low-risk changes with clear readability benefits.

### 2. Logging

The project is currently cleaning up log output, with the goal of letting users locate roughly where a problem occurred using logs alone. When adding or modifying logs, please follow these principles:

- **Traceable context**: include the task UUID, channel name, filename, or key parameters in logs where possible, and avoid isolated outputs like `"start"` or `"done"` that can't be associated with a specific task.
- **Sensitive information redaction**: don't let API keys, usernames in paths, full request bodies, or similar content appear in plaintext in logs at `info` level or above.
- **Don't silently swallow exceptions**: exceptions caught by `except` should at least be recorded at `error` or `exception` level; otherwise users will have no clues in the logs when problems occur.

### 3. Testing

- New logic should include tests where possible, especially pure functions, parsing logic, and boundary conditions.
- If the change involves interaction between UI and task configuration, prefer verifying with a real UI launch plus a minimal task.
- This is a hobbyist project; not every PR is required to have full test coverage, but **changes involving core flows and UI need actual runtime verification**.

---

## 4. Outstanding Tasks

The following are directions where maintainers explicitly hope the community can help. These tasks should be split into lightweight PRs; don't make a big change all at once.

### 1. Dictionary Data Cleanup

The dictionary code under `videotrans/language/` may contain many entries that are no longer used. These leftovers can cause redundancy or ambiguity in language lists, UI dropdown options, and parameter validation.

When cleaning up, note:

- **Don't delete based on intuition**. First use a global search to confirm that a language code or dictionary key is truly unreferenced in the current codebase, then remove it.
- After cleanup, confirm that the language dropdown in the UI, the CLI's `--list languages` output, and related tests still work normally.
- Clean up in batches by language or dictionary file; handle only a small portion per PR to make review and rollback easier.

### 2. Log Output Cleanup

The project has many `logger.debug` and other log outputs, but they are scattered and vary in granularity. The goal is for a failed task to leave a traceable end-to-end chain in the logs, rather than key information being drowned in noise.

You can start from the following angles:

- Review entry/exit logs for each stage of the core pipeline, ensuring each stage has clear start and end markers, including the task UUID where possible.
- Check `except` blocks: swallowed exceptions that are only logged at `debug` level or not logged at all are a major cause of difficult troubleshooting. At minimum, ensure exceptions are recorded at `error` or `exception` level.
- Reduce duplicate output and overly frequent in-loop `debug` logs. If a loop prints at every step, consider changing to periodic summaries or toggleable verbose logging.
- Log cleanup should be submitted in batches by module; avoid modifying many files at once.

### 3. Core Base Class Cleanup

The following four files are the project's core abstraction layer and have a large impact; cleanup must be restrained:

- `videotrans/tts/_base.py`
- `videotrans/translator/_base.py`
- `videotrans/recognition/_base.py`
- `videotrans/configure/base.py`

`BaseCon` in `configure/base.py` handles cross-cutting capabilities such as audio conversion, Base64 encoding/decoding, and subprocess management.

The three base classes, including `tts/_base.py`, are contracts that each channel implementation must inherit.

When cleaning up these files, prioritize low-risk changes and avoid behavior changes.

### 4. Code Cleanup and Type Hints

The project's code is currently messy and lacks type hints. Code cleanup itself is an outstanding task, but please follow these boundaries:

- Prioritize cleaning up the module you're already modifying; don't make large-scale changes to unrelated files just to "unify style."
- Type hints can be added incrementally, prioritizing core base classes, common utility functions, and error-prone parameter boundaries.
- Don't change runtime behavior just to add type hints, unless the change itself is a bug fix.
- Keep PRs lightweight during cleanup; handle only one module or one type of issue per PR.

---

## Finally

This is a hobbyist project, and PRs are relatively easy to get merged. We welcome any pragmatic improvements, but remember: **lightweight, focused, human-understandable PRs that have been verified by actual runtime** are the easiest to merge.

Thank you for your patience and for respecting the project.


----
----

# 贡献指南

感谢你愿意为 pyvideotrans 做出贡献。这是一个面向**非技术用户**的视频翻译工具，覆盖语音识别、翻译、TTS、音画对齐和 UI 交互等多个环节。项目由爱好者维护，代码风格和质量并不追求严格规范，**重在解决工程实际问题**。

---

## 一、开发环境

当前项目主要在 **Python 3.10** 中开发和测试。`pyproject.toml` 中限定为 `>=3.10, <3.11`。**大于 3.10 的版本尚未做完整测试和依赖兼容验证**。

项目使用 `uv` 管理依赖，UI 基于 **PySide6**，视频处理依赖 FFmpeg。

```bash
git clone https://github.com/jianchang512/pyvideotrans.git
cd pyvideotrans
uv sync
```

如果你不使用 `uv`，也可以按 `requirements.txt` 手动安装，但推荐优先使用 `uv`，以保持与 CI 和文档一致。


---

## 二、PR 的核心原则

### 1. 建议提交轻量级 PR，避免大规模重构

这是本项目最重要的 PR 原则。

一个 PR 尽量只做一件事。修复一个 bug、清理一个模块、优化一类日志，就只做这些。
大规模重构会让 review 几乎无法进行，也无法判断行为变化是功能本身引起的，还是重构引入的。


### 2. 接受 AI 辅助代码，但代码必须人类可读、可理解

**避免使用 AI 一次性生成大批量代码然后直接提交**。典型的失控信号包括：一次 PR 修改几十个文件、新增数百行逻辑却没有对应的测试或手动验证。这样的 PR 很难被信任，也很难被合并。

注释可以使用中文或英文，优先与所在文件已有注释的语言保持一致。
项目目前代码较乱，也缺乏类型提示，**不要求你在改动中补齐所有类型提示**，但新增或修改的关键函数，如果参数和返回值含义不直观，建议补充简单类型标注或简短注释。

### 3. 必须兼容 Windows / macOS / Linux

pyvideotrans 的核心用户分布在三个平台上，源码部署方式在 macOS/Linux 上也有明确文档。你的改动不能在某个平台上引入依赖缺失、路径处理错误或行为差异。

具体注意点：

- **路径处理**：使用 `pathlib` 或 `os.path.join`，不要硬编码 `/` 或 `\`。
- **子进程调用**：注意 `shell=True` 在 Windows 和 Unix 上的行为差异，尽量使用列表形式的参数。
- **依赖导入**：如果改动引入了仅在某个平台可用的包，必须用条件导入并给出降级行为或清晰的错误提示。
- **编码与换行**：文件读写显式指定 `encoding="utf-8"`，避免 Windows 默认编码导致的乱码。


### 4. UI 变更：必须实际启动 UI 并运行一次任务

**仅仅通过自动化测试，不能证明 UI 变更没有问题。**

pyvideotrans 的 UI 层与任务配置、窗口状态、信号传递和后台线程高度耦合。一个按钮的文字改了、一个布局调整了，可能导致控件查找失败、信号绑定断裂，或者任务启动时某个参数没有被正确收集。这些在纯单元测试中很容易被 mock 掩盖，但在真实启动 UI 后跑一次任务就会立刻暴露。

因此，任何涉及 `videotrans/ui/` 或 `videotrans/winform/` 的改动，必须在 PR 描述中**明确说明**：

- 你实际启动过 UI，而不是只跑 offscreen 测试；
- 你在 UI 中执行了至少一次完整任务，例如一个短视频的翻译、转录或配音流程，并确认没有报错或卡死；
- 如果改动涉及某个特定渠道或模式，请说明你测试的是哪一个。

没有这一验证的 UI PR，维护者无法仅凭代码审查判断其可用性。

### 5. 尽量不引入新的依赖模块

当前项目依赖已经较多。**尽量不要引入新的依赖模块**。如果确实需要引入，请优先考虑：

- 使用 Python 标准库能完成的功能；
- 引入纯 Python、零依赖或依赖极少的模块；
- 避免引入重型框架、需要编译的包或跨平台兼容性不确定的包。


---

## 三、代码与提交规范

### 1. 代码风格

项目目前没有强制使用单一 linter 配置，代码也不追求严格规范和质量要求，**重在解决工程实际问题**。但请至少保持以下基线：

- 遵循所在文件已有的风格，包括缩进、引号、命名约定。
- 不要在一个 PR 中顺带格式化整个文件。
- 新增或修改的函数，参数和返回值含义不直观时，补充类型标注或简短注释。
- 代码较乱、缺乏类型提示是项目现状，可以逐步整理，但不要求一次性大改。整理代码时优先做低风险、可读性收益明显的改动。

### 2. 日志

项目目前正在整理日志输出，目标是让用户在遇到问题时**尽量仅通过日志就能定位到大致环节**。新增或修改日志时，请遵循以下原则：

- **上下文可追踪**：日志中尽量包含任务 UUID、渠道名、文件名或关键参数，避免出现孤立的 `"start"`、`"done"` 这类无法关联到具体任务的输出。
- **敏感信息脱敏**：API key、路径中的用户名、完整请求体等内容不要以明文出现在 `info` 及以上级别的日志中。
- **异常不要静默吞掉**：被 `except` 捕获的异常至少应在 `error` 或 `exception` 级别有记录，否则用户遇到问题时日志中没有任何线索。

### 3. 测试

- 新增逻辑应尽量附带测试，尤其是纯函数、解析逻辑和边界条件。
- 如果改动的是 UI 与任务配置的交互，优先考虑用真实启动 UI + 最小任务来验证。
- 项目是爱好者项目，不要求每个 PR 都有完整测试覆盖，但**涉及核心流程和 UI 的改动需要实际运行验证**。

---

## 四、当前待完成任务

以下是维护者明确希望社区协助的方向。这些任务都建议拆成轻量 PR，不要一次性大改。

### 1. 字典数据清理

`videotrans/language/` 下的字典代码中可能存在很多已不再使用的条目。这些残留会让语言列表、UI 下拉选项和参数校验出现冗余或歧义。

清理时请注意：

- **不要凭感觉删除**。先用全局搜索确认某个语言代码或字典键在当前代码库中确实没有引用，再移除。
- 清理后确认 UI 中的语言下拉列表、CLI 的 `--list languages` 输出以及相关测试仍然正常。
- 建议按语言或字典文件分批清理，每个 PR 只处理一小部分，便于 review 和回滚。

### 2. 日志输出整理

项目中 `logger.debug` 和其他级别的日志输出较多，但分布零散、粒度不一。目标是让一次失败的任务在日志中留下**可追溯的完整链条**，而不是关键信息被淹没在噪声中。

可以从以下角度入手：

- 梳理核心流水线各阶段的进入/退出日志，确保每个阶段都有明确的开始和结束标记，尽量包含任务 UUID。
- 检查 `except` 块：被吞掉的异常只打了 `debug` 或干脆没打，是排查困难的主要原因之一。至少确保异常在 `error` 或 `exception` 级别有记录。
- 减少重复输出和过于频繁的循环内 `debug` 日志。如果某个循环每一步都打印，考虑改为阶段性汇总或可开关的详细日志。
- 日志整理建议按模块分批提交，避免一次修改大量文件。

### 3. 核心基类整理

以下四个文件是项目的核心抽象层，影响面大，整理时必须克制：

- `videotrans/tts/_base.py`
- `videotrans/translator/_base.py`
- `videotrans/recognition/_base.py`
- `videotrans/configure/base.py`

`configure/base.py` 中的 `BaseCon` 承担音频转换、Base64 编解码、子进程管理等跨领域能力。
`tts/_base.py` 等三个基类则是各渠道实现必须继承的契约。


整理这些文件时，优先做低风险改动，避免行为变更。

### 4. 代码整理与类型提示

项目目前代码较乱，也缺乏类型提示。代码整理本身是一项待完成任务，但请遵循以下边界：

- 优先整理你正在修改的模块，不要为了“统一风格”大面积改动无关文件。
- 类型提示可以增量补充，优先覆盖核心基类、公共工具函数和容易出错的参数边界。
- 不要为了补类型提示而改变运行时行为，除非该改动本身是 bug 修复。
- 整理时保持 PR 轻量，一个 PR 只处理一个模块或一类问题。

---

## 最后

这是一个爱好者项目，PR 通过较为容易。我们欢迎任何务实的改进，但请记住：**轻量、聚焦、人类可理解、经过实际运行验证**的 PR，最容易被合并。

感谢你的耐心和对项目的尊重。