# pyVideoTrans ప్రాజెక్ట్ ఓవర్వ్యూ

ఈ పత్రం pyVideoTrans ప్రాజెక్ట్ నిర్మాణం, ప్రధాన ఫైళ్లు, packages, dependencies మరియు సాధారణ usage గురించి వివరిస్తుంది. వివరాలు repositoryలోని ప్రస్తుత source tree, `pyproject.toml` మరియు documentation ఆధారంగా ఉన్నాయి.

## 1. ప్రాజెక్ట్ పరిచయం

**pyVideoTrans** అనేది వీడియో/ఆడియోలోని మాటలను గుర్తించి, subtitles తయారు చేసి, వాటిని అనువదించి, అవసరమైతే AI voiceతో dubbing చేసి, కొత్త media fileగా కలిపే application.

సాధారణ pipeline:

```text
వీడియో/ఆడియో
  → audio preparation (FFmpeg)
  → speech recognition (ASR)
  → speaker diarization (ఐచ్ఛికం)
  → subtitle translation (ఐచ్ఛికం)
  → text-to-speech dubbing (ఐచ్ఛికం)
  → audio/video alignment
  → final video assembly
```

ప్రధాన లక్షణాలు:

- PySide6 desktop application
- headless/batch processing కోసం CLI
- remote లేదా containerized ఉపయోగం కోసం Gradio WebUI
- local ASR/TTS models మరియు online API providers
- subtitle editing, speaker-aware dubbing, voice cloning మరియు audio/video synchronization

## 2. ప్రాజెక్ట్ అవసరాలు

- Python: `>=3.10, <3.11` (`pyproject.toml` ప్రకారం)
- Dependency manager: `uv`
- External media tool: FFmpeg మరియు FFprobe
- ఐచ్ఛిక GPU: అనుకూల NVIDIA GPU, CUDA/cuDNN మరియు CUDA-enabled PyTorch
- License: GPL-v3 (మూడవ పక్ష code, models మరియు APIsకు వాటి స్వంత licenses వర్తిస్తాయి)

## 3. Repository యొక్క ముఖ్య నిర్మాణం

```text
pyvideotrans/
├── .github/
├── docs/
├── f5-tts/
├── ffmpeg/
├── tests/
├── videotrans/
├── cli.py
├── sp.py
├── webui.py
├── pyproject.toml
├── uv.lock
├── Dockerfile
├── flake.nix
├── flake.lock
├── README.md
├── CONTRIBUTING.md
├── LICENSE
└── update_ffmpeg.bat
```

### Top-level files

| File | ఉపయోగం |
|---|---|
| [`sp.py`](../sp.py) | Desktop app entry point. Qt application, splash screen, error handling మరియు main window ప్రారంభిస్తుంది. |
| [`cli.py`](../cli.py) | Command-line entry point. `stt`, `tts`, `sts`, `vtv` tasksను నిర్వహిస్తుంది. |
| [`webui.py`](../webui.py) | Gradio WebUI entry point. సాధారణంగా port `7860`లో సేవను ప్రారంభిస్తుంది. |
| [`pyproject.toml`](../pyproject.toml) | Project metadata, Python పరిమితి, direct dependencies, dev/lint groups మరియు uv package-source settings. |
| [`uv.lock`](../uv.lock) | Resolved dependency versionsతో lockfile. |
| [`Dockerfile`](../Dockerfile) | CPU లేదా CUDA ఆధారిత WebUI Docker image నిర్మాణం. |
| [`flake.nix`](../flake.nix) | Nix development/run environment, system libraries మరియు dependency setup. |
| [`flake.lock`](../flake.lock) | Nix inputs యొక్క pinned versions. |
| [`README.md`](../README.md) | ప్రధాన English README: features, installation, quick start మరియు supported channels. |
| [`CONTRIBUTING.md`](../CONTRIBUTING.md) | Development setup, testing మరియు contribution మార్గదర్శకాలు. |
| [`LICENSE`](../LICENSE) | Project license సమాచారం. మూడవ పక్ష assetsకు వేరు licenses ఉండవచ్చు. |
| [`update_ffmpeg.bat`](../update_ffmpeg.bat) | Windows batch wrapper; `videotrans/task/update_ffmpeg.py`ను నడుపుతుంది. |

### Top-level directories

| Folder | ఉపయోగం |
|---|---|
| [`.github/`](../.github/) | GitHub Actions workflows మరియు repository metadata. |
| [`docs/`](./) | User, developer, CLI, WebUI మరియు provider documentation. |
| [`f5-tts/`](../f5-tts/) | F5-TTS/voice సంబంధిత WAV sample assets. |
| [`ffmpeg/`](../ffmpeg/) | FFmpegకు సంబంధించిన repository directory; actual runtimeలో FFmpeg command అందుబాటులో ఉండాలి. |
| [`tests/`](../tests/) | Pytest tests, fixtures మరియు కొన్ని test notebooks/scripts. |
| [`videotrans/`](../videotrans/) | Application యొక్క ప్రధాన Python package, processing logic మరియు resources. |
| `.venv/` | Local virtual environment ఉంటే దాని contents. ఇది user/machine-specific; సాధారణంగా source filesగా పరిగణించకూడదు. |

## 4. `videotrans/` package వివరాలు

### Core code folders

| Folder | బాధ్యత |
|---|---|
| [`videotrans/configure/`](../videotrans/configure/) | Runtime configuration, app parameters/settings, paths, constants, logging, localization helpers, exceptions සහ global state. |
| [`videotrans/task/`](../videotrans/task/) | Task classes, task configuration, stage implementations, workers మరియు queue-based processing. Video translation, STT, TTS, subtitle translation flows ఇక్కడ ఉంటాయి. |
| [`videotrans/recognition/`](../videotrans/recognition/) | ASR provider adapters మరియు recognition entry point. |
| [`videotrans/translator/`](../videotrans/translator/) | Subtitle/text translation providers, language-code helpers మరియు translation runner. |
| [`videotrans/tts/`](../videotrans/tts/) | TTS provider adapters మరియు dubbing entry point. |
| [`videotrans/process/`](../videotrans/process/) | Local ASR/TTS execution, audio preparation, VAD, speaker/audio helpers మరియు model-specific processing. |
| [`videotrans/util/`](../videotrans/util/) | FFmpeg/FFprobe, SRT/ASS, GPU, downloads, text normalization, roles మరియు general utilities. |
| [`videotrans/component/`](../videotrans/component/) | Reusable desktop UI components: subtitle editing, progress, ASS style, real-time STT మరియు text/audio matching. |
| [`videotrans/mainwin/`](../videotrans/mainwin/) | Desktop main-window actions, lifecycle, configuration, signal wiring మరియు task startup. |
| [`videotrans/ui/`](../videotrans/ui/) | PySide6 UI windows, provider forms మరియు utility dialogs. |
| [`videotrans/winform/`](../videotrans/winform/) | Provider/window form modules; desktop UI configuration సంబంధిత code. |
| [`videotrans/codes/`](../videotrans/codes/) | Internal model/data definitions. |

### Resources మరియు integrated projects

| Folder | ఉపయోగం |
|---|---|
| [`videotrans/prompts/`](../videotrans/prompts/) | Translation/resegmentation prompts; భాషలు మరియు providerల వారీగా text templates. |
| [`videotrans/language/`](../videotrans/language/) | Desktop interface localization JSON files. |
| [`videotrans/webui_languages/`](../videotrans/webui_languages/) | WebUI localization catalogs. |
| [`videotrans/voicejson/`](../videotrans/voicejson/) | Voice lists, TTS model/channel settings మరియు F5-TTS language YAML configs. |
| [`videotrans/styles/`](../videotrans/styles/) | Qt stylesheet, icon, logo, preview image, font మరియు placeholder media assets. |
| [`videotrans/confuciustts/`](../videotrans/confuciustts/) | Integrated Confucius-TTS implementation; దాని README/licenseను చూడాలి. |
| [`videotrans/mosstts/`](../videotrans/mosstts/) | MOSS-TTS integration/runtime code. |
| [`videotrans/moss_transcribe_diarize/`](../videotrans/moss_transcribe_diarize/) | MOSS transcription మరియు diarization model integration. |
| [`videotrans/external/`](../videotrans/external/) | BigVGAN, CAMPPlus వంటి bundled third-party/model-support code. |

### `videotrans/`లో ముఖ్యమైన package entry points

- `videotrans/__init__.py`: version మరియు provider class lazy-loading సహాయం.
- `videotrans/recognition/__init__.py`: recognition channel/model lookup మరియు common `run()` entry point.
- `videotrans/translator/__init__.py`: language helpers మరియు common translation runner exports.
- `videotrans/tts/__init__.py`: TTS channel lookup, language validation మరియు common `run()` entry point.
- `videotrans/configure/config.py`: application configuration/stateను initialize చేసే ప్రధాన module.
- `videotrans/task/taskcfg.py`: task input, subtitle item మరియు signal message data structures.

## 5. CLI taskల వివరణ

| Task | పని | సాధారణ input/output |
|---|---|---|
| `stt` | Audio/video speechను timestampsతో subtitlesగా transcribe చేయడం. | Audio/video → SRT/TXT |
| `tts` | Subtitle లేదా textకు voice audio తయారు చేయడం. | SRT/TXT → audio |
| `sts` | Subtitle fileను target languageకు అనువదించడం. | SRT → translated SRT |
| `vtv` | Recognition, translation, dubbing మరియు video assemblyతో full workflow. | Video → translated/dubbed video |

ఉదాహరణలు:

```bash
# Source install చేసిన తర్వాత
uv run cli.py --task stt --name "./audio.wav"
uv run cli.py --task sts --name "./subs.srt" --target_language_code en
uv run cli.py --task tts --name "./subs.srt" --voice_role "zh-CN-YunyangNeural"
uv run cli.py --task vtv --name "./video.mp4" \
  --source_language_code zh-cn \
  --target_language_code en \
  --voice_role "en-US-GuyNeural"
```

అందుబాటులోని అన్ని arguments కోసం [`docs/cli.md`](./cli.md) చూడండి.

## 6. Dependency packages మరియు వాటి ఉపయోగాలు

Direct dependencyల పూర్తి జాబితా, pins మరియు markers [`pyproject.toml`](../pyproject.toml)లో ఉన్నాయి; environmentలో resolve అయిన versions [`uv.lock`](../uv.lock)లో ఉన్నాయి. కింది జాబితా ఉపయోగం ఆధారంగా ముఖ్యమైన packagesను సమూహాలుగా చూపిస్తుంది. కొన్ని integrations optional/provider-specific; అన్నీ ప్రతి taskలో ఉపయోగించబడవు.

### UI మరియు application

- `pyside6`, `pyside6-addons`, `pyside6-essentials`, `shiboken6` — Desktop Qt UI.
- `qdarkstyle` — Qt dark theme.
- `gradio`, `gradio-client` — Browser-based WebUI మరియు Gradio-hosted model integrations.
- `typer`, `rich`, `click` — CLI/console helpers.
- `plyer` — Platform notifications.

### ML, model runtime మరియు acceleration

- `torch`, `torchaudio` — Local deep-learning inference మరియు audio tensors.
- `transformers`, `transformers4576`, `diffusers`, `accelerate`, `peft` — Hugging Face model loading/inference.
- `onnxruntime`, `sherpa-onnx`, `sherpa-onnx-core` — ONNX inference/speech runtimes.
- `ctranslate2` — Faster-Whisper model inference.
- `bitsandbytes`, `safetensors` — Model weight/quantization support.
- `datasets`, `modelscope`, `huggingface-hub`, `hf-xet` — Model/data download మరియు loading.
- `pyannote-audio`, `funasr`, `omnivoice`, `f5-tts`, `qwen-tts-pvt`, `chatterbox-tts` — నిర్దిష్ట speech/voice model integrations.

### Speech recognition మరియు audio

- `faster-whisper`, `openai-whisper`, `speechrecognition`, `deepgram-sdk` — Speech recognition provider/runtime.
- `librosa`, `audioread`, `soundfile`, `pysoundfile`, `sounddevice`, `pydub`, `av` — Audio/video decode, read, write మరియు playback.
- `soxr`, `resampy`, `pyrubberband`, `pytsmod`, `rubberband` — Resampling, time-stretch మరియు speech/audio alignment.
- `ten-vad`, `kaldiio`, `norbert` — VAD, speech/audio support మరియు separation-related tasks.

### TTS మరియు online AI/API providers

- `edge-tts`, `gtts`, `piper-tts` — TTS options.
- `openai`, `google-genai`, `azure-cognitiveservices-speech`, `elevenlabs`, `deepgram-sdk` — Speech/AI provider SDKలు.
- `dashscope`, `camb-sdk`, `alibabacloud-*`, `aliyun-python-sdk-*`, `tencentcloud-sdk-python*` — Cloud provider APIs.
- `litellm`, `deepl` — LLM-compatible endpoints మరియు DeepL translation.

### Translation, text మరియు language processing

- `jieba`, `nagisa`, `soynlp`, `jamo`, `zhconv` — భాషా segmentation, normalization మరియు conversion.
- `srt`, `regex`, `editdistance`, `iso639-lang`, `unicode-rbnf`, `g2pw` — Subtitle/text/language utilities.
- `sentencepiece`, `tiktoken`, `sentence-stream`, `inflect`, `WeTextProcessing`, `pynini` — Tokenization, normalization మరియు model/text processing.

### Network, data, system మరియు media utilities

- `requests`, `httpx`, `aiohttp`, `aiofiles`, `websocket-client`, `websockets` — HTTP, asynchronous requests, downloads మరియు sockets.
- `numpy`, `scipy`, `pandas`, `scikit-learn`, `pyarrow` — Numerical/data/model helper work.
- `ffmpeg-python`, `imageio`, `imageio-ffmpeg`, `pillow` — Media command integration మరియు image operations.
- `psutil`, `nvidia-ml-py` — System/GPU status.
- `pyyaml`, `pydantic`, `protobuf`, `tenacity`, `tqdm` — Configuration, validation, serialization, retries మరియు progress.

### Development groups

- `pytest` — Test runner (`dev` dependency group).
- `ruff` — Linter (`lint` dependency group).
- `pyinstaller` — Executable packaging.

**External system requirements:** FFmpeg/FFprobe మరియు కొన్ని audio operationsకు `libsndfile`/`rubberband` వంటి operating-system libraries అవసరం కావచ్చు. Python dependency install అవడమే వీటిని install చేసినట్టుకాదు.

## 7. Install మరియు run

### Full environment

Python 3.10, `uv`, FFmpeg/FFprobe అందుబాటులో ఉన్న తర్వాత:

```bash
uv sync
uv run sp.py
```

CLI లేదా WebUI:

```bash
uv run cli.py --help
uv run webui.py
```

### API-only install

Local model packages అవసరం లేకుండా API-oriented install ఉపయోగించాలంటే READMEలో చూపిన `api` dependency groupను వాడండి:

```bash
uv sync --only-group api
uv run --no-sync sp.py
uv run --no-sync cli.py --help
uv run --no-sync webui.py
```

`--no-sync` వలన `uv run` పూర్తి dependency setను మళ్ళీ sync చేయదు.

### Docker WebUI

```bash
docker build -t pyvideotrans-webui .
docker run -d -p 7860:7860 --name pyvideotrans pyvideotrans-webui
```

WebUI deployment వివరాలు [`docs/webui.md`](./webui.md)లో ఉన్నాయి. Nix environment వివరాలకు [`flake.nix`](../flake.nix) చూడండి.

## 8. Documentation మరియు tests

### `docs/`లోని ముఖ్య పత్రాలు

| File | విషయం |
|---|---|
| [`README_CN.md`](./README_CN.md) | Chinese README. |
| [`architecture.md`](./architecture.md) | Processing pipeline, tasks, workers మరియు architecture. |
| [`cli.md`](./cli.md) | CLI arguments మరియు ఉదాహరణలు. |
| [`webui.md`](./webui.md) | WebUI, Docker మరియు deployment. |
| [`dev_extend.md`](./dev_extend.md), [`dev_extend_en.md`](./dev_extend_en.md) | Developer/provider extension మార్గదర్శకాలు. |
| [`faq.md`](./faq.md) | తరచూ అడిగే ప్రశ్నలు. |
| [`language.md`](./language.md) | Language సంబంధిత సమాచారం. |
| [`Synchronize.md`](./Synchronize.md) | Synchronization సమాచారం. |
| [`googlecloud_tts.md`](./googlecloud_tts.md) | Google Cloud TTS setup. |
| [`whisper_net_setup.md`](./whisper_net_setup.md) | Whisper.NET setup సమాచారం. |
| [`worldrouter.md`](./worldrouter.md) | WorldRouter integration. |
| [`audio.cpp.md`](./audio.cpp.md) | Audio.cpp integration. |
| [`about.md`](./about.md) | Project వివరాలు. |

### Tests

`tests/`లో unit మరియు provider-focused test files ఉన్నాయి. CLI, subtitle conversion, translation, TTS, audio alignment, FFmpeg behavior, configuration మరియు UI helper behavior వంటి భాగాలను పరీక్షిస్తాయి. కొన్ని heavy dependencies లేకున్నా imports సాధ్యమయ్యేలా [`tests/conftest.py`](../tests/conftest.py) mocks ఏర్పాటు చేస్తుంది.

```bash
pytest
pytest tests/test_cli.py
```

Tests నిజమైన external provider credentials, model downloads, GPU లేదా real UI task అన్నింటినీ స్వయంచాలకంగా పరీక్షిస్తాయని భావించకూడదు. మార్పు ప్రభావాన్ని బట్టి targeted testతో పాటు అవసరమైన manual verification చేయాలి.

## 9. ఉపయోగంలో గుర్తుంచుకోవాల్సినవి

- API provider వాడితే దాని credentials/configurationను applicationలో అమర్చాలి; provider fee/terms వేరు.
- Local models మొదటి runలో download కావచ్చు; అవసరమైన disk space మరియు model licenseలను తనిఖీ చేయండి.
- GPU mode కోసం hardware, CUDA/PyTorch versions పరస్పరం సరిపోవాలి; లేకపోతే CPU mode వాడండి.
- Input media/subtitlesను ఉపయోగించేందుకు అవసరమైన హక్కులు మీ వద్ద ఉండాలి.
- `videotrans/confuciustts/`, `videotrans/mosstts/`, `videotrans/moss_transcribe_diarize/`, `videotrans/external/` వంటి bundled third-party codeకు వాటి స్వంత licenseలు వర్తించవచ్చు.

## 10. త్వరిత సూచిక

```text
Desktop UI     → sp.py
Command line   → cli.py
Browser UI     → webui.py
Dependencies   → pyproject.toml, uv.lock
Core logic     → videotrans/task/
ASR providers  → videotrans/recognition/
Translation    → videotrans/translator/
TTS providers  → videotrans/tts/
Utilities      → videotrans/util/
Tests          → tests/
Documentation  → docs/
```
