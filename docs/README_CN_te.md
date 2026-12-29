# pyVideoTrans

> | Sponsors ||
> | :--- | :--- |
> | [Recall.ai Meeting Transcription API](https://www.recall.ai/product/meeting-transcription-api?utm_source=github&utm_medium=sponsorship&utm_campaign=jianchang512-pyvideotrans)   | If you’re looking for a transcription API for meetings, consider checking out **[Recall.ai](https://www.recall.ai/product/meeting-transcription-api?utm_source=github&utm_medium=sponsorship&utm_campaign=jianchang512-pyvideotrans)** , an API that works with Zoom, Google Meet, Microsoft Teams, and more |
>

---


<div align="center">

**ఒక శక్తివంతమైన ఓపెన్-సోర్స్ వీడియో అనువాదం / Speech-to-Text / AI డబ్బింగ్ / ఉపశీర్షిక అనువాద సాధనం**

[English](../README.md) | [**డాక్యుమెంటేషన్**](https://pyvideotrans.com) | [**ప్రశ్నోత్తరాలు**](https://bbs.pyvideotrans.com) | [**డాక్యుమెంటేషన్ రిపోజిటరీ**](https://github.com/jianchang512/pyvideotrans_doc_en)

[![License](https://img.shields.io/badge/License-GPL_v3-blue.svg)](../LICENSE) [![Python](https://img.shields.io/badge/Python-3.10%2B-green.svg)](https://www.python.org/) [![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)]()

</div>

**pyVideoTrans** వీడియోను ఒక భాష నుండి మరొక భాషకు అత్యంత సమర్థంగా అనువదిస్తుంది. ఇది Speech Recognition, ఉపశీర్షిక అనువాదం, బహుళ-పాత్రల డబ్బింగ్ మరియు Audio-Video Synchronizationతో పూర్తి వర్క్‌ఫ్లోను అందిస్తుంది. Local Offline Deployment మరియు ప్రధానమైన Online APIలకు కూడా మద్దతు ఉంది.

<img width="1730" height="957" alt="image" src="https://github.com/user-attachments/assets/07b9c144-6043-4780-8522-bcf0eb7ca910" />

---

## ✨ ప్రధాన లక్షణాలు

> [సాంకేతిక నిర్మాణం మరియు పని విధానం](architecture_te.md)

- **పూర్తి స్వయంచాలక వీడియో అనువాదం**: ఒకే క్లిక్లో స్పీచ్ గుర్తింపు (ASR) → ఉపశీర్షిక అనువాదం → Speech Synthesis (TTS) → వీడియో మర్జింగ్ పూర్తవుతుంది.
- **️Speech-to-Text / ఉపశీర్షిక సృష్టి**: వీడియో లేదా ఆడియోను బ్యాచ్‌గా SRT ఉపశీర్షికలుగా మారుస్తుంది; వేర్వేరు పాత్రలను గుర్తించే **Speaker Diarization**కు మద్దతు ఇస్తుంది.
- **️బహుళ-పాత్ర AI డబ్బింగ్**: వేర్వేరు Speakersకు వేర్వేరు AI డబ్బింగ్ పాత్రలను కేటాయించడానికి మద్దతు ఇస్తుంది.
- **వాయిస్ క్లోన్**: **F5-TTS, CosyVoice, GPT-SoVITS** వంటి Modelsతో కలిపి Zero-shot Voice Cloning‌ను అందిస్తుంది.
- **విస్తృత Model మద్దతు**:
  - **ASR**: Faster-Whisper (Local), OpenAI Whisper, Alibaba Qwen, ByteDance Volcano, Azure, Google మొదలైనవి.
  - **LLM అనువాదం**: DeepSeek, ChatGPT, Claude, Gemini, MiniMax, Ollama (Local), Alibaba Bailian మొదలైనవి.
  - **TTS**: Edge-TTS (ఉచితం), OpenAI, Azure, Minimaxi, ChatTTS, ChatterBox మొదలైనవి.
- **️ఇంటరాక్టివ్ ఎడిటింగ్**: గుర్తింపు, అనువాదం మరియు డబ్బింగ్ దశలలో ప్రతిఒక్క దశలోనూ విరమించి Human Review చేయవచ్చు.
- **️ఉపయోగకరమైన సాధనాలు**: Vocals Isolation, వీడియో/ఉపశీర్షిక Merge, Audio-Video Alignment మరియు Transcript Matching వంటి సహాయక సాధనాలు ఉన్నాయి.
- **Command Line Mode (CLI)**: Server Deployment లేదా Batch Processing కోసం Headless Modeలో అమలు చేయవచ్చు.
- **Web Interface (WebUI)**: Remote Access లేదా LAN Deploymentకు అనుకూలమైన బ్రౌజర్ ఆధారిత Interface.


---

## 🚀 త్వరిత ప్రారంభం (Windows వినియోగదారులు)

Windows 10/11 వినియోగదారుల కోసం ముందుగా Package చేసిన `.exe` Build అందుబాటులో ఉంది; Python Environment ఏర్పాటు చేయాల్సిన అవసరం లేదు.

1. **డౌన్‌లోడ్**: [తాజా Prebuilt వెర్షన్‌ను డౌన్‌లోడ్ చేయండి](https://github.com/jianchang512/pyvideotrans/releases)
2. **Extract చేయండి**: Compressed Archiveను **Chinese Characters లేదా Spaces లేని** పథానికి Extract చేయండి (ఉదాహరణకు `D:\pyVideoTrans`)।
3. **అమలు**: Folderలోని `sp.exe`పై డబుల్-క్లిక్ చేసి ప్రారంభించండి.

> **గమనిక**:
> * Compressed Archiveలోనే నేరుగా అమలు చేయవద్దు.
> * GPU acceleration (NVIDIA GPUs మాత్రమే) ఉపయోగించాలంటే **CUDA 12.8** మరియు **cuDNN 9.11** ఇన్‌స్టాల్ చేసి ఉండాలి.

---

## ️ సోర్స్ కోడ్ డిప్లాయ్‌మెంట్ (macOS / Linux / Windows Developerలు)

Package Management కోసం **[`uv`](https://docs.astral.sh/uv/)** ఉపయోగించడం మంచిది; ఇది వేగవంతంగా పని చేస్తుంది మరియు Environment Isolationను మెరుగుపరుస్తుంది.

### 1. ముందస్తు అవసరాలు

* **Python**: 3.10 వెర్షన్ సిఫార్సు చేయబడింది
* **FFmpeg**: తప్పనిసరిగా ఇన్‌స్టాల్ చేసి Environment Variableలో కాన్ఫిగర్ చేయాలి.
  * **macOS**: 
  ```
    brew install libsndfile  git  python@3.10
	
	brew uninstall --ignore-dependencies ffmpeg
	
	brew tap homebrew-ffmpeg/ffmpeg
	
	brew install homebrew-ffmpeg/ffmpeg/ffmpeg
  ```
  * **Linux (Ubuntu/Debian)**: `sudo apt-get install ffmpeg libsndfile1-dev`
  * **Windows**: [FFmpeg‌ను డౌన్‌లోడ్ చేయండి](https://ffmpeg.org/download.html), Pathలో కాన్ఫిగర్ చేయండి లేదా `ffmpeg.exe` మరియు `ffprobe.exe`లను నేరుగా Project Directoryలో ఉంచండి

### 2. uv ఇన్‌స్టాల్ చేయండి (ఇప్పటివరకు ఇన్‌స్టాల్ చేయకపోతే)

```bash
# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### 3. ఇన్‌స్టలేషన్ మరియు ప్రారంభం

*సోర్స్ కోడ్‌ను డౌన్‌లోడ్ చేయండి*
```bash
git clone --depth 1 https://github.com/jianchang512/pyvideotrans.git
cd pyvideotrans
```

*Dependencies ఇన్‌స్టాల్ చేసి Softwareను ప్రారంభించండి*
```bash
uv sync
uv run sp.py
```

> **Online APIలను మాత్రమే ఉపయోగిస్తున్నారా?** అప్పుడు torch మరియు స్థానిక Model సంబంధిత Dependencies ఇన్‌స్టాల్ చేయనవసరం లేదు:
> ```bash
> uv sync --only-group api
> uv run --no-sync sp.py    # cli.py 和 webui.py 同理，必须在`run`后使用`--no-sync `
> ```
> `--no-sync`ను ఉంచండి: నేరుగా `uv run` పూర్తి Dependenciesను ఇన్‌స్టాల్ చేస్తుంది. పూర్తి ఇన్‌స్టలేషన్ అవసరమైతే `uv sync` అమలు చేయండి.


**CLI Command Lineను ఉపయోగించడం**:

```bash
# 视频翻译示例
uv run cli.py --task vtv --name "./video.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural"

# 语音转字幕示例
uv run cli.py --task stt --name "./audio.wav" --model_name large-v3

# 字幕翻译示例
uv run cli.py --task sts --name "./subs.srt" --target_language_code en

# 文字配音示例
uv run cli.py --task tts --name "./subs.srt" --voice_role "zh-CN-YunyangNeural"
```

> [CLI వివరాల కోసం](cli_te.md)

**WebUI ప్రారంభం** (Remote Access లేదా LAN Deploymentకు అనుకూలం):
```bash
uv run webui.py
```


**Docker Deployment** (Containerized Deployment):
```bash
# 构建镜像
docker build -t pyvideotrans-webui .

# 运行
docker run -d -p 7860:7860 --name pyvideotrans pyvideotrans-webui

# 持久化配置和输出
docker run -d -p 7860:7860 \
  -v ./data/output:/app/output \
  -v ./data/config:/app/videotrans \
  --name pyvideotrans pyvideotrans-webui
```

> [WebUI ఉపయోగ సూచనలు](webui_te.md)


### 5. (ఐచ్ఛికం) GPU Acceleration Configuration (NVIDIA GPU మాత్రమే)

1. మీ వద్ద NVIDIA GPU ఉంటే, CUDAకు మద్దతు ఇచ్చే PyTorch వెర్షన్ ఇన్‌స్టాల్ చేయడానికి క్రింది Commands అమలు చేయండి:

```bash
# 卸载 CPU 版本
uv remove torch torchaudio

# 安装 CUDA 版本 (以 CUDA 12.x 为例)
uv add torch==2.7 torchaudio==2.7 --index-url https://download.pytorch.org/whl/cu128
uv add nvidia-cublas-cu12 nvidia-cudnn-cu12
```

2. [మీరు AMD GPU ఉపయోగిస్తుంటే, ఈ డాక్యుమెంట్‌లో Accelerationను ప్రయత్నించండి](whisper_net_setup_te.md)

---

##  మద్దతు ఉన్న Providers మరియు Models (కొన్ని)

| వర్గం | Provider/Model | వివరణ |
| :--- | :--- | :--- |
| **Speech Recognition (ASR)** | **Faster-Whisper** (Local) | సిఫార్సు; వేగవంతం మరియు అధిక Accuracy |
| | WhisperX / Parakeet | Timeline Alignment మరియు Speaker Separationకు మద్దతు |
| | Alibaba Qwen3-ASR / ByteDance Volcano | Online API; Chineseకు అత్యుత్తమ ఫలితాలు |
| **అనువాదం (LLM/MT)** | **DeepSeek** / OpenAiChatGPT | Contextను అర్థం చేసుకుంటుంది; Natural Translation ఇస్తుంది |
| | MiniMax/Zhipu/Gemini/Xiaomi | ప్రముఖ AI Models; OpenAI-Compatible API |
| | Google / Microsoft | సాంప్రదాయ Machine Translation; వేగవంతం |
| | HY-MT2 / M2M100 | పూర్తిగా స్థానిక Offline Translation |
| **Speech Synthesis (TTS)** | **Edge-TTS** | Microsoft ఉచిత API; Natural Output |
| | **F5-TTS / OmniVoice / Qwen3-TTS** | **Voice Cloning**కు మద్దతు |
| | GPT-SoVITS / ChatTTS / Index-TTS | అధిక-నాణ్యత Open-source TTS; Local Deployment అవసరం |
| | 302.AI / OpenAI / Azure / ElevenLabs | అధిక-నాణ్యత వాణిజ్య API |

---

##  డాక్యుమెంటేషన్ మరియు సహాయం

* **అధికారిక డాక్యుమెంటేషన్**: [https://pyvideotrans.com](https://pyvideotrans.com) (వివరణాత్మక Tutorials, API Configuration Guides మరియు FAQs ఉన్నాయి)
* **ఆన్‌లైన్ ప్రశ్నోత్తర కమ్యూనిటీ**: [https://bbs.pyvideotrans.com](https://bbs.pyvideotrans.com) (Error Logs సమర్పించండి; AI స్వయంచాలకంగా విశ్లేషించి సమాధానం ఇస్తుంది)
* **GitHub Wiki**: [Architecture వివరణ](architecture_te.md) | [WebUI వివరణ](webui_te.md) | [Audio-Video Alignment విధానం](Synchronize_te.md) | [తరచుగా అడిగే ప్రశ్నలు](faq_te.md)

## ️ Disclaimer

- **License పరిధి**: ఈ Project Code GPL-V3 కింద Open-sourceగా విడుదలైంది. ఈ License ఈ Project Codeకు మాత్రమే వర్తిస్తుంది; Integrated Local Models, Third-party Online APIలు లేదా వాటి Outputలకు వర్తించదు. Modified లేదా Derivative Workలను పంపిణీ చేస్తున్నప్పుడు GPL-V3 నిబంధనలను పాటించాలి.
> `videotrans` directoryలోని `moss_transcribe_diarize | mosstts |confuciustts |external ` foldersలో Third-party Code Integrated అయ్యి ఉంది. సంబంధిత Licenseల కోసం ప్రతి `README.md`ను చూడండి; అవసరం లేకపోతే తొలగించవచ్చు.
- **Local Models**: Integrated Local Models ఒక్కొక్కటి తమ స్వంత Licenseలను కలిగి ఉంటాయి. Copyright మరియు License Terms Upstream Authors లేదా Publishers‌కు సంబంధించినవి. ఉపయోగించే ముందు, ముఖ్యంగా Commercial Use విషయంలో, సంబంధిత Model Licenseను నిర్ధారించుకొని పాటించాలి.
- **Online APIలు**: Project ఉపయోగించే Online APIలకు మీరు స్వయంగా Register అయి Authorization పొందాలి మరియు Fees చెల్లించాలి. ప్రతి Provider Terms‌ను పాటించాలి. Outputను Commercially ఉపయోగించవచ్చో లేదో స్వయంగా నిర్ధారించుకోవాలి.
- **Content Copyright**: Video, Audio లేదా Subtitle వంటి Contentను Process చేయడానికి మీకు చట్టబద్ధమైన హక్కు లేదా అనుమతి ఉండాలి. Developerలు Input లేదా Outputపై హక్కులు claim చేయరు మరియు వాటివల్ల కలిగే Third-party Claimsకు బాధ్యత వహించరు.
- **బాధ్యత పరిమితి**: Software “as-is” రూపంలో అందించబడుతుంది. ఈ Softwareను ఉపయోగించడం వల్ల లేదా ఉపయోగించలేకపోవడం వల్ల ఏర్పడే ప్రత్యక్ష లేదా పరోక్ష నష్టాలకు Developerలు బాధ్యులు కాదు. Softwareను ఉపయోగించడం అంటే పై నిబంధనలను అర్థం చేసుకొని అంగీకరించినట్లే.


##  ధన్యవాదాలు

ఈ Project ప్రధానంగా క్రింది Open-source Projectsపై ఆధారపడి ఉంది (కొన్ని):

* [FFmpeg](https://github.com/FFmpeg/FFmpeg)
* [PySide6](https://pypi.org/project/PySide6/)
* [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)
* [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
* [openai-whisper](https://github.com/openai/whisper)
* [edge-tts](https://github.com/rany2/edge-tts)
* [F5-TTS](https://github.com/SWivid/F5-TTS)
* [Confucius4-TTS](https://github.com/netease-youdao/Confucius4-TTS)
* [OmniVoice](https://github.com/k2-fsa/omnivoice)
* [CosyVoice](https://github.com/FunAudioLLM/CosyVoice)
* [Gradio](https://www.gradio.app/) (WebUI)

---

*Created by [jianchang512](https://github.com/jianchang512)*


