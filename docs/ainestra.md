# Ainestra Cloud 字幕翻译

Ainestra Cloud 渠道通过 OpenAI 兼容接口提供文本与 SRT 字幕翻译。
此渠道仅用于翻译；视频流程中的语音识别和配音仍在各自的渠道中配置。

## 配置

1. 在 [Ainestra Cloud](https://ainestracloud.com) 创建 API Key。
2. 打开 pyVideoTrans 顶部的「翻译设置 → 聚合平台 → Ainestra Cloud」。
3. 填入 API Key，选择模型，点击「测试」。测试会调用真实接口并消耗账户额度。
4. 测试成功后点击「保存」，在主界面或「字幕翻译」工具中选择 **Ainestra Cloud**。

接口地址固定为 `https://api.ainestracloud.com/v1`，请求发送至 `POST /chat/completions`。

沿用项目其他聚合渠道的「预设模型 + 手动编辑列表」方式，不在打开窗口时自动访问模型接口。
预设列表覆盖 2026-12-27 公开接口中支持 OpenAI Chat Completions 协议的模型（默认 `deepseek-v4-pro`，
另含 `gpt-5.6-sol`、`gpt-5.6-terra`、`gpt-5.6-luna`、`glm-5.2`、`kimi-k3`）。
可在下方模型列表中添加其他账户可用的 OpenAI 兼容模型 ID（含多分组路由形式 `<route_slug>/<model>`），
以英文逗号分隔，之后在上方下拉框中选择。实际可用模型与定价以
[Ainestra Cloud 模型目录](https://ainestracloud.com/models/) 及账户分组权限为准。

最大输出 token 默认为 `16384`。遇到输出截断时，提高此值或在高级设置中减少每批字幕行数；
模型自身的输出上限仍然适用。完整 SRT 模式会检查字幕块数量和时间戳，逐行文本模式会检查行数，
不一致时提示错误，避免把错位字幕继续用于配音。

提示词文件：

- `videotrans/prompts/srt/ainestra.txt`：发送完整字幕模式。
- `videotrans/prompts/text/ainestra.txt`：逐行文本模式。

修改时保留 `{lang}`、`{batch_input}` 等占位符。

## 本地验证

在已按项目 README 安装依赖的源码环境中，运行：

```bash
QT_QPA_PLATFORM=offscreen uv run --group dev pytest tests/test_ainestra.py tests/test_ainestra_ui.py -q
```

自动测试使用模拟 HTTP 响应与真实 OpenAI SDK、Qt 控件，不需要 API Key，不产生 API 费用。
它验证渠道注册、配置保存、请求路径与认证、文本/SRT 翻译、时间戳检查、错误处理、密钥脱敏和配置窗口。

接口文档：[Ainestra Cloud Docs](https://docs.ainestracloud.com/en/getting-started/overview/)。

## English quick start

Open **Translation settings → Aggregation platforms → Ainestra Cloud**, enter an Ainestra Cloud API key,
choose a model, and click **Test**, then **Save**. Select **Ainestra Cloud** in the translation channel list.
Both line-by-line text and full-SRT modes are supported. The endpoint is
`https://api.ainestracloud.com/v1/chat/completions`.
The Test button makes a billable API request; the automated tests above use mock responses.
Speech recognition and text-to-speech use their separately selected providers.
