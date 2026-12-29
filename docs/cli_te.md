# pyVideoTrans కమాండ్ లైన్ (CLI) వినియోగ గైడ్

pyVideoTrans కమాండ్ లైన్ ద్వారా ఇంటర్‌ఫేస్-తక్కువ ఆపరేషన్‌లకు మద్దతు ఇస్తుంది మరియు సర్వర్ డిప్లాయ్‌మెంట్, బ్యాచ్ ప్రాసెసింగ్ మరియు ఆటోమేటెడ్ పైప్‌లైన్‌ల వంటి దృశ్యాలకు అనుకూలంగా ఉంటుంది.

---

## డైరెక్టరీ

- [పర్యావరణ అవసరాలు](#环境要求)
- [ప్రాథమిక వినియోగం](#基本用法)
- [గ్లోబల్ ఎంపికలు](#全局选项)
- [టాస్క్ రకాల యొక్క అవలోకనం](#任务类型总览)
- [STT — స్పీచ్ ట్రాన్స్‌క్రిప్షన్](#stt--语音转录)
- [TTS — టెక్స్ట్ డబ్బింగ్](#tts--文字配音)
- [STS — ఉపశీర్షిక అనువాదం](#sts--字幕翻译)
- [VTV — వీడియో అనువాదం](#vtv--视频翻译)
- [ప్రశ్న సాధనం](#查询工具)
- [పూర్తి ఉదాహరణ](#完整示例)
- [FAQ](#常见问题)

---

```bash
# 源码部署
uv run cli.py [参数...]

# Windows 打包版
cli.exe [参数...]
```
## పర్యావరణ అవసరాలు

| ప్రాజెక్టులు | అవసరాలు |
|------|------|
| కొండచిలువ | 3.10 |
| ప్యాకేజీ నిర్వహణ | [uv](https://docs.astral.sh/uv/) |
| FFmpeg | తప్పనిసరిగా ఎన్విరాన్మెంట్ వేరియబుల్స్‌ని ఇన్‌స్టాల్ చేసి కాన్ఫిగర్ చేయాలి (Windows ప్యాకేజ్డ్ వెర్షన్ అంతర్నిర్మితమైంది) |
| GPU త్వరణం (ఐచ్ఛికం) | NVIDIA గ్రాఫిక్స్ కార్డ్ + CUDA 12.8 + cuDNN 9.11 |

### ప్రారంభ పద్ధతి
```bash
uv run cli.py --task <任务类型> --name "<文件路径>" [其他参数]
```


> **గమనిక**: విండోస్ ప్యాకేజ్డ్ వెర్షన్ (`cli.exe`) పైథాన్‌ని ఇన్‌స్టాల్ చేయాల్సిన అవసరం లేదు, దాన్ని నేరుగా రన్ చేయండి.

---

## ప్రాథమిక వినియోగం


**నాలుగు మిషన్ రకాలు:**

| టాస్క్ | వివరణ | పైప్లైన్ |
|------|------|--------|
| `stt` | స్పీచ్ ట్రాన్స్‌క్రిప్షన్ - ఆడియో/వీడియోలో మానవ స్వరాలను SRT ఉపశీర్షికలుగా మార్చండి | ప్రీప్రాసెసింగ్ → స్పీచ్ రికగ్నిషన్ → స్పీకర్ వేరు → అవుట్‌పుట్ ఉపశీర్షికలు |
| `tts` | టెక్స్ట్ డబ్బింగ్ - SRT ఉపశీర్షికలను లేదా వచనాన్ని స్పీచ్ ఆడియోగా మార్చండి | ప్రీప్రాసెసింగ్ → డబ్బింగ్ → సౌండ్ మరియు పిక్చర్ అలైన్‌మెంట్ → అవుట్‌పుట్ ఆడియో |
| `sts` | ఉపశీర్షిక అనువాదం — SRT ఉపశీర్షికలను లక్ష్య భాషలోకి అనువదించండి | ప్రీప్రాసెసింగ్ → అనువాదం → అవుట్‌పుట్ ఉపశీర్షికలు |
| `vtv` | వీడియో అనువాదం - మొత్తం ప్రక్రియ: గుర్తింపు → అనువాదం → డబ్బింగ్ → సింథసైజ్ చేసిన వీడియో | ప్రీప్రాసెసింగ్ → గుర్తింపు → స్పీకర్ వేరు → అనువాదం → డబ్బింగ్ → సమలేఖనం → ద్వితీయ గుర్తింపు → సంశ్లేషణ వీడియో |

---

## గ్లోబల్ ఎంపికలు

| ఎంపికలు | వివరణ | డిఫాల్ట్ |
|------|------|--------|
| `--task {stt,tts,sts,vtv}` | **అవసరం** — విధి రకం | — |
| `--name FILE` | **అవసరం** — ఫైల్ యొక్క సంపూర్ణ మార్గాన్ని ఇన్‌పుట్ చేయండి | — |
| `--output-dir DIR` | అవుట్పుట్ డైరెక్టరీ; `vtv` దానిలోని ప్రతి వీడియో కోసం కొత్త `<文件名>/` ఉప డైరెక్టరీని సృష్టిస్తుంది | `<软件目录>/output/<文件名>/` |
| `--list {providers,languages,models}` | అందుబాటులో ఉన్న ఛానెల్‌లు/భాషలు/నమూనాల జాబితాను ప్రశ్నించండి | — |
| `--log-level {DEBUG,INFO,WARNING,ERROR}` | లాగ్ స్థాయి | `WARNING` |
| `-v, --verbose` | వెర్బోస్ అవుట్‌పుట్ (`--log-level INFO`కి సమానం) | కాదు |
| `-q, --quiet` | సైలెంట్ మోడ్, అవుట్‌పుట్ లోపాలు మాత్రమే | కాదు |
| `--version` | ప్రదర్శన సంఖ్య | — |
| `-h, --help` | సహాయ సమాచారాన్ని ప్రదర్శించు | — |

---

## టాస్క్ రకాల యొక్క అవలోకనం

### ప్రతి పనికి అవసరమైన పారామితులు

| టాస్క్ | `--name` | `--voice_role` | `--source_language_code` | `--target_language_code` |
|------|:---:|:---:|:---:|:---:|
| `stt` | ✅ | — | — | — || `tts` | ✅ | ✅ | — | — |
| `sts` | ✅ | — | ఐచ్ఛికం (డిఫాల్ట్ ఆటో) | ✅ |
| `vtv` | ✅ | ఐచ్ఛికం (డిఫాల్ట్ సంఖ్య) | ✅ | ✅ |

### ప్రతి పని యొక్క పారామీటర్ పరిధి

| పారామితులు | stt | tts | sts | vtv |
|------|:---:|:---:|:---:|:---:|
| `--recogn_type` | ✅ | — | — | ✅ |
| `--detect_language` | ✅ | — | — | ✅ |
| `--model_name` | ✅ | — | — | ✅ |
| `--cuda` | ✅ | — | — | ✅ |
| `--remove_noise` | ✅ | — | — | ✅ |
| `--enable_diariz` | ✅ | — | — | ✅ |
| `--nums_diariz` | ✅ | — | — | ✅ |
| `--rephrase` | ✅ | — | — | ✅ |
| `--fix_punc` | ✅ | — | — | ✅ |
| `--tts_type` | — | ✅ | — | ✅ |
| `--voice_role` | — | ✅ | — | ✅ |
| `--voice_rate` | — | ✅ | — | ✅ |
| `--volume` | — | ✅ | — | ✅ |
| `--pitch` | — | ✅ | — | ✅ |
| `--voice_autorate` | — | ✅ | — | ✅ |
| `--align_sub_audio` | — | ✅ | — | ✅ |
| `--translate_type` | — | — | ✅ | ✅ |
```bash
hf download oruk/oruk-fourier-2b --revision 8c2a8871f1304aa2f634da4fb95e24438c4945b9 --local-dir ./models/oruk-fourier-2b
uv run cli.py --task stt --name sample.wav --recogn_type 2 --model_name ./models/oruk-fourier-2b --detect_language en --cuda
```
| `--source_language_code` | — | — | ✅ | ✅ |
| `--target_language_code` | — | — | ✅ | ✅ |
| `--video_autorate` | — | — | — | ✅ |
| `--is_separate` | — | — | — | ✅ |
| `--recogn2pass` | — | — | — | ✅ |
| `--subtitle_type` | — | — | — | ✅ |
| `--clear_cache` | — | — | — | ✅ |

```bash
uv run cli.py --task stt --name "60.mp4"
```
---

## STT — స్పీచ్ ట్రాన్స్‌క్రిప్షన్

టైమ్‌లైన్‌తో SRT ఉపశీర్షిక ఫైల్‌లకు ఆడియో లేదా వీడియోలోని గాత్రాన్ని లిప్యంతరీకరించండి.
```bash
uv run cli.py --task stt --name "60.mp4" --recogn_type 0 --model_name large-v3 --cuda
```

### పారామీటర్ వివరణ

| పారామితులు | రకం | డిఫాల్ట్ విలువ | వివరణ |
```bash
uv run cli.py --task stt --name "60.mp4" --detect_language zh-cn --remove_noise --cuda
```
|------|------|--------|------|
| `--recogn_type` | int | `0` | స్పీచ్ రికగ్నిషన్ ఛానెల్ నంబర్ (0=వేగంగా-విస్పర్, 1=ఓపెనై-విష్పర్, ...) |
| `--detect_language` | str | `auto` | ఆడియో ఉచ్చారణ భాష (auto=ఆటోమేటిక్ డిటెక్షన్, zh-cn, en, ja, ...) |
| `--model_name` | str | `tiny` | మోడల్ పేరు; స్థానిక Qwen3-ASR కూడా స్థానిక ట్రాన్స్‌ఫార్మర్స్ మోడల్ డైరెక్టరీ |
```bash
uv run cli.py --task stt --name "60.mp4" --recogn_type 1 --model_name large-v3 --cuda
```
| `--cuda` | జెండా | లేదు | CUDA GPU త్వరణాన్ని ప్రారంభించు |
| `--remove_noise` | జెండా | లేదు | శబ్దం తగ్గింపును ప్రారంభించు |
| `--enable_diariz` | జెండా | లేదు | స్పీకర్ గుర్తింపును ప్రారంభించు |
| `--nums_diariz` | int | `0` | స్పీకర్ల సంఖ్య, కనీసం 2 (0=పరిమితి లేదు) |
```bash
uv run cli.py --task stt --name "60.mp4" --enable_diariz --nums_diariz 2 --cuda
```
| `--rephrase` | int | `0` | రీ-సెగ్మెంట్ (0=డిఫాల్ట్, 1=LLM సెగ్మెంటేషన్) || `--fix_punc` | జెండా | లేదు | విరామ చిహ్నాన్ని పునరుద్ధరించు |

### స్థానిక Qwen3-ASR తనిఖీ కేంద్రాలను ఉపయోగించడం

```bash
uv run cli.py --task stt --name "60.mp4" --rephrase 1 --fix_punc --cuda
```
స్థానిక Qwen3-ASR ఛానెల్ (`--recogn_type 2`) `0.6B`, `1.7B` లేదా స్థానిక ట్రాన్స్‌ఫార్మర్‌లకు మద్దతు ఇస్తుంది
తనిఖీ కేంద్రాల డైరెక్టరీ. డైరెక్టరీ పూర్తి మోడల్, ప్రాసెసర్ మరియు టోకెనైజర్ ఫైల్‌లను కలిగి ఉండాలి. ఇప్పటికే ఉన్న మోడల్ డైరెక్టరీలు మాత్రమే చదవబడతాయి మరియు భర్తీ చేయబడవు.
ఆంగ్ల పరిశోధన ఉదాహరణ ([Oruk Fourier 2B](https://huggingface.co/oruk/oruk-fourier-2b):

```bash
uv run cli.py --task stt --name "60.mp4" --output-dir "D:/my_output" --cuda
```

ఈ మోడల్ బరువు CC BY-NC 4.0 కింద లైసెన్స్ పొందింది. వాణిజ్య మరియు హోస్టింగ్/API సేవలకు Oruk నుండి ప్రత్యేక లైసెన్స్ అవసరం.
మొదటి సారి ఇంగ్లీష్ టైమ్‌స్టాంప్ ఉపయోగించినప్పుడు, ప్రోగ్రామ్ అసలైన ప్రక్రియ ప్రకారం స్వతంత్ర Qwen అమరిక నమూనాను కూడా డౌన్‌లోడ్ చేస్తుంది.

### ఉదాహరణ

**దీన్ని ఉపయోగించడానికి సులభమైన మార్గం—చైనీస్ వీడియోలను లిప్యంతరీకరించడానికి వేగవంతమైన-విష్పర్‌ని ఉపయోగించండి:**


> వేగవంతమైన-విష్పర్ + చిన్న మోడల్ డిఫాల్ట్‌గా ఉపయోగించబడుతుంది మరియు SRT ఉపశీర్షికలు `output/60-mp4/` డైరెక్టరీకి అవుట్‌పుట్ చేయబడతాయి.

** పెద్ద-v3 మోడల్ + GPU త్వరణాన్ని పేర్కొనండి:**


** మూల భాషను చైనీస్ + శబ్దం తగ్గింపుగా పేర్కొనండి: **


**ఓపెనై-విష్పర్ ఛానెల్‌ని ఉపయోగించడం:**
```bash
uv run cli.py --task tts --name "zw.srt" --voice_role "zh-CN-YunyangNeural"
```


** స్పీకర్ గుర్తింపును ప్రారంభించండి (2 వ్యక్తులను పేర్కొనండి):**


```bash
uv run cli.py --task tts --name "zw.srt" --voice_role "en-US-GuyNeural" --target_language_code en
```
** వాక్యాలను మళ్లీ విభజించడానికి LLMని ప్రారంభించండి + విరామ చిహ్నాలను పునరుద్ధరించండి: **


**అనుకూలీకరించిన అవుట్‌పుట్ డైరెక్టరీ:**
```bash
uv run cli.py --task tts --name "zw.srt" --voice_role "zh-CN-YunyangNeural" --voice_rate=+20% --volume=+10%
```


---
```bash
uv run cli.py --task tts --name "zw.srt" --voice_role "zh-CN-YunyangNeural" --pitch=-5Hz
```

## TTS — టెక్స్ట్ డబ్బింగ్

SRT ఉపశీర్షిక ఫైల్‌లు లేదా సాదా టెక్స్ట్ ఫైల్‌లను స్పీచ్ ఆడియోకి మార్చండి.
```bash
uv run cli.py --task tts --name "zw.srt" --voice_role "zh-CN-YunyangNeural" --voice_autorate
```

### పారామీటర్ వివరణ

| పారామితులు | రకం | డిఫాల్ట్ విలువ | వివరణ |
```bash
uv run cli.py --task tts --name "zw.srt" --tts_type <渠道编号> --voice_role "alloy"
```
|------|------|--------|------|
| `--tts_type` | int | `0` | డబ్బింగ్ ఛానెల్ నంబర్ (0=Edge-TTS, ...) |
| `--voice_role` | str | **అవసరం** | టోన్ పేరు |
| `--voice_rate` | str | `+0%` | ప్రసంగం వేగం (వేగాన్ని పెంచడానికి `+20%`, నెమ్మదించడానికి `-10%` వంటివి) |
| `--volume` | str | `+0%` | వాల్యూమ్ (`+50%` పెరుగుతుంది, `-30%` తగ్గుతుంది వంటివి) |
| `--pitch` | str | `+0Hz` | పిచ్ (`+10Hz` పదునుగా మారుతుంది, `-5Hz` లోతుగా మారుతుంది) |
| `--voice_autorate` | జెండా | లేదు | ఉపశీర్షిక కాలక్రమం | సమలేఖనం చేయడానికి ఆడియోను స్వయంచాలకంగా వేగవంతం చేయండి |
| `--align_sub_audio` | జెండా | లేదు | ఆడియోను సమలేఖనం చేయడానికి ఉపశీర్షిక కాలక్రమాన్ని బలవంతంగా సవరించండి |
| `--target_language_code` | str | `None` | లక్ష్య భాష కోడ్ |

### ఉదాహరణ

** దీన్ని ఉపయోగించడానికి సులభమైన మార్గం—చైనీస్ ఉపశీర్షికలను డబ్ చేయడానికి Edge-TTSని ఉపయోగించండి:**


> Microsoft యొక్క ఉచిత ఎడ్జ్-TTS నుండి యున్ యాంగ్ (పురుష వాయిస్) ఉపయోగించి చైనీస్ ఉపశీర్షికల కోసం డబ్బింగ్ ఆడియోను రూపొందించండి.

**ఇంగ్లీష్ డబ్బింగ్ (చైనీస్ నుండి అనువాదం తర్వాత డబ్ చేయబడింది):**


** మాట్లాడే వేగం మరియు వాల్యూమ్‌ను సర్దుబాటు చేయండి:**


** పిచ్‌ని సర్దుబాటు చేయండి (దీన్ని లోతుగా చేయండి):**
```bash
uv run cli.py --task sts --name "zw.srt" --target_language_code en
```


** ఆటోమేటిక్ యాక్సిలరేటెడ్ అలైన్‌మెంట్‌ని ప్రారంభించండి:**


```bash
uv run cli.py --task sts --name "zw.srt" --source_language_code zh-cn --target_language_code en
```
** ఇతర TTS ఛానెల్‌లను ఉపయోగించండి (OpenAI TTS వంటివి, ఛానెల్ నంబర్‌ను `--list providers` ద్వారా చూడాలి): **


### సాధారణంగా ఉపయోగించే ఎడ్జ్-TTS శబ్దాలు
```bash
uv run cli.py --task sts --name "zw.srt" --translate_type <渠道编号> --target_language_code en
```

| టోన్ పేరు | లింగం | భాష | వివరణ ||----------|------|------|------|
| `zh-CN-YunyangNeural` | మగ | చైనీస్ | యున్ యాంగ్ — వార్తా ప్రసార శైలి |
```bash
uv run cli.py --task sts --name "zw.srt" --target_language_code ja
```
| `zh-CN-XiaoxiaoNeural` | స్త్రీ | చైనీస్ | Xiaoxiao — సహజ సంభాషణ |
| `zh-CN-YunxiNeural` | మగ | చైనీస్ | Yun Xi — యువ మరియు ఉల్లాసమైన |
| `en-US-GuyNeural` | మగ | ఇంగ్లీష్ | గై — సహజ పురుష స్వరం |
| `en-US-JennyNeural` | స్త్రీ | ఇంగ్లీష్ | జెన్నీ — సహజమైన స్త్రీ స్వరం |
```bash
uv run cli.py --task sts --name "zw.srt" --target_language_code ko
```
| `en-US-AriaNeural` | స్త్రీ | ఇంగ్లీష్ | అరియా — ప్రొఫెషనల్ ఫిమేల్ వాయిస్ |
| `en-US-EmmaNeural` | స్త్రీ | ఇంగ్లీష్ | ఎమ్మా — వెచ్చని స్త్రీ స్వరం |
| `en-US-BrianNeural` | మగ | ఇంగ్లీష్ | బ్రియాన్ — ప్రశాంతమైన పురుష స్వరం |

> పూర్తి ప్యాచ్ జాబితా కోసం, దయచేసి `uv run cli.py --list providers`ని అమలు చేయండి లేదా సాఫ్ట్‌వేర్ GUI యొక్క TTS సెట్టింగ్‌లలో దీన్ని వీక్షించండి.

---

## STS — ఉపశీర్షిక అనువాదం

SRT ఉపశీర్షిక ఫైళ్లను ఒక భాష నుండి మరొక భాషకు అనువదించండి.

### పారామీటర్ వివరణ

| పారామితులు | రకం | డిఫాల్ట్ విలువ | వివరణ |
|------|------|--------|------|
| `--translate_type` | int | `0` | అనువాద ఛానెల్ సంఖ్య (0=Google, ...) |
| `--source_language_code` | str | `auto` | సోర్స్ లాంగ్వేజ్ కోడ్ (ఆటో=ఆటోమేటిక్ డిటెక్షన్) |
| `--target_language_code` | str | **అవసరం** | లక్ష్య భాష కోడ్ |

```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en
```
### ఉదాహరణ

** దీన్ని ఉపయోగించడానికి సులభమైన మార్గం — చైనీస్ ఉపశీర్షికలను ఆంగ్లంలోకి అనువదించండి:**

```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural"
```

> Google అనువాదం డిఫాల్ట్‌గా ఉపయోగించబడుతుంది మరియు మూల భాష స్వయంచాలకంగా గుర్తించబడుతుంది.

**మూల భాషను చైనీస్‌గా పేర్కొనండి:**

```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --cuda --recogn_type 0 --model_name large-v3
```

** ఇతర అనువాద ఛానెల్‌లను ఉపయోగించండి (డీప్‌సీక్ వంటివి, ఛానెల్ నంబర్‌ను `--list providers` ద్వారా తనిఖీ చేయాలి): **


```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --is_separate --cuda
```
**జపనీస్‌లోకి అనువదించబడింది:**


```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --subtitle_type 3 --recogn2pass --cuda
```
**కొరియన్‌లోకి అనువదించబడింది:**


```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --subtitle_type 2 --voice_autorate --cuda
```
---

## VTV — వీడియో అనువాదం

```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --video_autorate --cuda
```
పూర్తి-ప్రాసెస్ వీడియో అనువాదం: స్పీచ్ రికగ్నిషన్ → ఉపశీర్షిక అనువాదం → డబ్బింగ్ → ఆడియో-విజువల్ సింథసిస్. ఇది అత్యంత సాధారణ మరియు అత్యంత క్లిష్టమైన పని రకం.

### పారామీటర్ వివరణ
```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --output-dir "D:/translated" --no-clear-cache
```

VTV మోడ్ STT + TTS + STS యొక్క అన్ని పారామీటర్‌లను కలిగి ఉంది, అలాగే కింది అదనపు పారామితులను కలిగి ఉంటుంది:

| పారామితులు | రకం | డిఫాల్ట్ విలువ | వివరణ |
|------|------|--------|------|
```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code ja --voice_role "ja-JP-KeitaNeural" --cuda
```
| `--source_language_code` | str | **అవసరం** | మూల భాష కోడ్ (స్వయం కాదు) |
| `--target_language_code` | str | **అవసరం** | లక్ష్య భాష కోడ్ |
| `--voice_role` | str | `No` | గాత్రదానం చేసిన పాత్ర (`No`=గాత్రదానం చేయలేదు) |
```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code ko --voice_role "ko-KR-InJoonNeural" --cuda
```
| `--video_autorate` | జెండా | లేదు | డబ్బింగ్‌ని సమలేఖనం చేయడానికి వీడియోని స్వయంచాలకంగా నెమ్మదిస్తుంది |
| `--is_separate` | జెండా | కాదు | ప్రత్యేక స్వర నేపథ్య ధ్వని |
| `--recogn2pass` | జెండా | లేదు | సెకండరీ స్పీచ్ రికగ్నిషన్ (మరింత ఖచ్చితమైన ఉపశీర్షికలను రూపొందిస్తుంది) |
| `--subtitle_type` | int | `1` | ఉపశీర్షిక రకం (0=ఏదీ కాదు, 1=కఠినమైన ఉపశీర్షిక, 2=మృదువైన ఉపశీర్షిక, 3=కఠినమైన ఉపశీర్షిక ద్విభాషా, 4=మృదువైన ఉపశీర్షిక ద్విభాషా) |
```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" -q
```
| `--clear_cache` | జెండా | అవును | ప్రారంభించడానికి ముందు ఈ వీడియో కోసం ఇప్పటికే ఉన్న ఫలితాలను తొలగించండి |
| `--no-clear-cache` | జెండా | — | ఈ వీడియో యొక్క ప్రస్తుత ఫలితాలను అలాగే ఉంచండి మరియు ఉపశీర్షికలను మళ్లీ ఉపయోగించండి |

```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" -v
```
### ఉదాహరణ

** సులభమైన వినియోగం - చైనీస్ వీడియోలను ఆంగ్లంలోకి అనువదించండి (డబ్బింగ్ లేదు, ఉపశీర్షిక భర్తీ మాత్రమే): **


** పూర్తి ప్రక్రియ - చైనీస్ వీడియో ఆంగ్లంలోకి అనువదించబడింది మరియు డబ్ చేయబడింది:**
```bash
uv run cli.py --list providers
```


> అనువదించబడిన ఆంగ్ల ఉపశీర్షికలు ఎడ్జ్-TTS నుండి గై యొక్క పురుష స్వరాన్ని ఉపయోగించి డబ్ చేయబడ్డాయి.
```
=== Available Providers ===

--- Speech Recognition (STT) ---
  0 = faster-whisper(本地)
  1 = openai-whisper(本地)
  2 = 字节语音识别大模型极速版
  ...

--- Translation ---
  0 = Google翻译
  1 = 微软翻译
  2 = 百度翻译
  ...

--- Text-to-Speech (TTS) ---
  0 = Edge-TTS
  1 = Azure TTS
  2 = OpenAI TTS
  ...
```

** GPU త్వరణం + అధిక-ఖచ్చితమైన మోడల్:**


** ప్రత్యేక స్వర నేపథ్య శబ్దాలు (గుర్తింపు మరియు డబ్బింగ్ నాణ్యతను మెరుగుపరచండి):**


** ద్విభాషా హార్డ్ ఉపశీర్షికలు + ద్వితీయ గుర్తింపు:**


** సాఫ్ట్ ఉపశీర్షికలు (ప్లేయర్ మారవచ్చు) + ఆడియో ఆటోమేటిక్ యాక్సిలరేషన్: **


**వీడియో స్లో అలైన్‌మెంట్ (వీడియో కంటే డబ్బింగ్ ఎక్కువైనప్పుడు వీడియోను నెమ్మదిస్తుంది):**

```bash
uv run cli.py --list languages
```

**కస్టమ్ అవుట్‌పుట్ డైరెక్టరీ + కాష్ ఉంచండి:**

```
=== Available Language Codes ===
  en         English
  zh-cn      简体中文
  zh-tw      繁體中文
  ja         日本語
  ko         한국어
  fr         Français
  de         Deutsch
  es         Español
  ...
```

> ఫలితాలు `D:/translated/60-mp4/` డైరెక్టరీలో సేవ్ చేయబడ్డాయి.

**జపనీస్‌లోకి అనువదించబడింది మరియు డబ్ చేయబడింది:**


**కొరియన్‌లోకి అనువదించబడింది మరియు డబ్బింగ్ చేయబడింది:**


```bash
uv run cli.py --list models
```
** సైలెంట్ మోడ్‌లో రన్ చేయండి (అవుట్‌పుట్ లోపాలు మాత్రమే):**


```
=== faster-whisper Models ===
  tiny                      Systran/faster-whisper-tiny
  base                      Systran/faster-whisper-base
  small                     Systran/faster-whisper-small
  medium                    Systran/faster-whisper-medium
  large-v3                  Systran/faster-whisper-large-v3
  large-v3-turbo            mobiuslabsgmbh/faster-whisper-large-v3-turbo
  ...
```
** వివరణాత్మక లాగ్ మోడ్ (డీబగ్గింగ్ కోసం):**


---

## ప్రశ్న సాధనం

### అందుబాటులో ఉన్న అన్ని ఛానెల్‌లను జాబితా చేయండి


అవుట్‌పుట్ ఉదాహరణ:


### మద్దతు ఉన్న అన్ని భాషలను జాబితా చేయండి

```bash
uv run cli.py --task stt --name "60.mp4" --detect_language zh-cn --cuda
```

అవుట్‌పుట్ ఉదాహరణ:


```bash
uv run cli.py --task sts --name "zw.srt" --source_language_code zh-cn --target_language_code en
```
### వేగంగా-విష్పర్ అందుబాటులో ఉన్న మోడల్‌లను జాబితా చేయండి


అవుట్‌పుట్ ఉదాహరణ:

```bash
uv run cli.py --task tts --name "zw.srt" --voice_role "en-US-GuyNeural" --target_language_code en
```

---

## పూర్తి ఉదాహరణ
```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --cuda
```

కింది ఉదాహరణలు ఊహిస్తాయి:
- అసలు చైనీస్ వీడియో ఫైల్ `60.mp4`
- చైనీస్ ఉపశీర్షిక ఫైల్ `zw.srt`
- అనువాద లక్ష్య భాష ఆంగ్లం
- డబ్బింగ్ ఎడ్జ్-TTS `en-US-GuyNeural` శబ్దాలను ఉపయోగిస్తుంది
-ఇతర అనవసరమైన పారామితులు డిఫాల్ట్‌గా ఉంటాయి

```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --cuda --is_separate --recogn2pass --model_name large-v3
```
### దృశ్యం 1: ప్రసంగం మాత్రమే లిప్యంతరీకరణ (చైనీస్ ఉపశీర్షిక తరం)


**సూచనలు**: `60.mp4`లోని చైనీస్ వాయిస్‌లను `zh-cn.srt` సబ్‌టైటిల్ ఫైల్‌లలోకి లిప్యంతరీకరించండి మరియు వాటిని `output/60-mp4/`కి అవుట్‌పుట్ చేయండి.

### దృశ్యం 2: ఉపశీర్షిక అనువాదం మాత్రమే (చైనీస్ ఉపశీర్షికలు → ఆంగ్ల ఉపశీర్షికలు)

```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --subtitle_type 3 --cuda
```

**సూచనలు**: `zw.srt`ని `en.srt`కి అనువదించండి మరియు `output/zw-srt/`కి అవుట్‌పుట్ చేయండి.

### దృశ్యం 3: టెక్స్ట్ డబ్బింగ్ మాత్రమే (చైనీస్ ఉపశీర్షికలకు ఇంగ్లీష్ డబ్బింగ్‌ని రూపొందించడం)
```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code ja --voice_role "ja-JP-KeitaNeural" --cuda
```


**సూచనలు**: `zw.srt`లోని టెక్స్ట్ కోసం ఇంగ్లీష్ డబ్బింగ్ WAV ఫైల్‌ను రూపొందించండి మరియు దానిని `output/zw-srt/`కి అవుట్‌పుట్ చేయండి.
```bash
# Bash / Git Bash
for f in *.mp4; do
  uv run cli.py --task vtv --name "$f" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --cuda
done
```

### దృశ్యం 4: పూర్తి వీడియో అనువాదం (చైనీస్ → ఇంగ్లీష్, డబ్బింగ్‌తో)


```powershell
# PowerShell
Get-ChildItem *.mp4 | ForEach-Object {
  uv run cli.py --task vtv --name $_.FullName --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --cuda
}
```
**వివరణ**: పూర్తి ప్రక్రియ ప్రాసెసింగ్:
1. `60.mp4`లో చైనీస్ వాయిస్‌లను గుర్తించండి → చైనీస్ ఉపశీర్షికలను రూపొందించండి
2. చైనీస్ ఉపశీర్షికలను ఆంగ్ల ఉపశీర్షికలలోకి అనువదించండి
3. ఇంగ్లీష్ డబ్బింగ్‌ని రూపొందించడానికి ఎడ్జ్-TTS గై మగ వాయిస్‌ని ఉపయోగించండి
4. వీడియోలో ఆంగ్ల ఉపశీర్షికలను మరియు డబ్బింగ్‌ను సింథసైజ్ చేయండి

అవుట్‌పుట్: `output/60-mp4/60.mp4` (అనువదించబడిన వీడియో)
```bash
uv run cli.py --list providers
```

### దృశ్యం 5: అధిక-నాణ్యత వీడియో అనువాదం (వాయిస్ సెపరేషన్ + GPU యాక్సిలరేషన్ + సెకండరీ రికగ్నిషన్)


```bash
uv run cli.py --list languages
```
**వివరణ**:
- `--is_separate`: గుర్తింపు మరియు డబ్బింగ్ నాణ్యతను మెరుగుపరచడానికి ప్రత్యేక గాత్రాలు మరియు నేపథ్య శబ్దాలు
- `--recogn2pass`: మరింత ఖచ్చితమైన ఉపశీర్షిక కాలక్రమాన్ని రూపొందించడానికి డబ్బింగ్ పూర్తయిన తర్వాత గుర్తించండి
- `--model_name large-v3`: అత్యధిక ఖచ్చితత్వ గుర్తింపు మోడల్‌ని ఉపయోగించండి
```bash
uv run cli.py --task vtv --name "D:/my videos/60.mp4" --source_language_code zh-cn --target_language_code en
```
- `--cuda`: GPU త్వరణం

### దృశ్యం 6: ద్విభాషా ఉపశీర్షిక వీడియో

```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --cuda
```

**వివరణ**: `--subtitle_type 3` ద్విభాషా హార్డ్ ఉపశీర్షికలను రూపొందిస్తుంది (చైనీస్ మరియు ఆంగ్లం ఏకకాలంలో ప్రదర్శించబడతాయి).

### దృశ్యం 7: వీడియో జపనీస్‌లోకి అనువదించబడింది```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code ja --voice_role "ja-JP-KeitaNeural" --cuda
# Bash / Git Bash
```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --translate_type <兼容AI渠道编号> --cuda
```
for f in *.mp4; do
  uv run cli.py --task vtv --name "$f" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --cuda
done
# PowerShell
Get-ChildItem *.mp4 | ForEach-Object {
  uv run cli.py --task vtv --name $_.FullName --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --cuda
}
uv run cli.py --list providers
uv run cli.py --list languages
```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --voice_autorate --cuda
```
uv run cli.py --task vtv --name "D:/my videos/60.mp4" --source_language_code zh-cn --target_language_code en
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --cuda
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --translate_type <兼容AI渠道编号> --cuda
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --voice_autorate --cuda
```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en
```
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" -v
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --log-level DEBUG
```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" -v
```
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --subtitle_type 2 --cuda
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --no-clear-cache
```
```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --log-level DEBUG
```

---

```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --subtitle_type 2 --cuda
```
## నిష్క్రమించు కోడ్

| నిష్క్రమించు కోడ్ | అర్థం |
|--------|------|
```bash
uv run cli.py --task vtv --name "60.mp4" --source_language_code zh-cn --target_language_code en --voice_role "en-US-GuyNeural" --no-clear-cache
```
| `0` | పని విజయవంతంగా పూర్తి |
| `1` | విధి నిర్వహణ లోపం |
| `130` | వినియోగదారు అంతరాయం (Ctrl+C) |
| `2` | పారామీటర్ లోపం (argparse స్వయంచాలకంగా నిష్క్రమిస్తుంది) |

---

## సంబంధిత పత్రాలు

- [ప్రారంభించడం](https://pyvideotrans.com/getstart)
- [CLI కమాండ్ లైన్ మోడ్ డాక్యుమెంటేషన్](https://pyvideotrans.com/cli)
- [స్పీచ్ రికగ్నిషన్ ఛానెల్ వివరణ](https://pyvideotrans.com/yuyinshibiequdao)
- [అనువాద ఛానెల్ వివరణ](https://pyvideotrans.com/fanyiqudao)
- [డబ్బింగ్ ఛానెల్ వివరణ](https://pyvideotrans.com/peiyinqudao)
- [FAQ](https://pyvideotrans.com/faq)
- [టెక్నికల్ ఆర్కిటెక్చర్](https://pyvideotrans.com/yuanli)