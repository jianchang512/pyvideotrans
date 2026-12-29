#pyVideoTrans సాంకేతిక నిర్మాణం మరియు అమలు సూత్రాలు

`pyvideotrans` అనేది శక్తివంతమైన ఓపెన్ సోర్స్ వీడియో అనువాదం మరియు డబ్బింగ్ సాధనం (v4.13), ఇది స్వయంచాలకంగా వీడియోలను అనువదించగలదు మరియు లక్ష్య భాషలో వాయిస్‌ని జోడించగలదు. దీని కోర్ డిజైన్ కాన్సెప్ట్ మాడ్యులర్, మల్టీ-థ్రెడ్ పైప్‌లైన్, ఇది ఫ్లెక్సిబుల్ ఫ్లాగ్ బిట్ కాంబినేషన్‌ల ద్వారా బహుళ వర్కింగ్ మోడ్‌లకు మద్దతు ఇస్తుంది.

![](https://pvtr2.pyvideotrans.com/1760167240539_image.png)

---

## 1. కోర్ ప్రాసెసింగ్ ఫ్లో

![](https://pvtr2.pyvideotrans.com/1760165489380_image.png)

సాఫ్ట్‌వేర్ వీడియో అనువాదం మరియు డబ్బింగ్ ప్రక్రియను **9 స్వతంత్ర దశలుగా విడదీస్తుంది**, ఆటోమేటెడ్ ప్రాసెసింగ్ పైప్‌లైన్‌ను ఏర్పరుస్తుంది. విభిన్న వర్కింగ్ మోడ్‌లకు మద్దతు ఇవ్వడానికి 5 బూలియన్ ఫ్లాగ్ బిట్‌ల (`should_recogn`, `should_trans`, `should_dubbing`, `should_hebing`, `should_separate`) ద్వారా ఏ దశలు దాటవేయబడతాయో ప్రతి పని నియంత్రిస్తుంది.

### 1.1 తొమ్మిది ప్రాసెసింగ్ దశలు

| దశలు | పద్ధతులు | బాధ్యతలు |
|------|------|------|
```python
should_recogn: bool    # 是否需要语音识别（无已有字幕则为 True）
should_trans: bool     # 是否需要翻译（源语言 ≠ 目标语言则为 True）
should_dubbing: bool   # 是否需要配音（选择了配音角色且非 'No' 则为 True）
should_hebing: bool    # 是否需要嵌入合并（非 'tiqu' 模式且有配音或字幕嵌入则为 True）
should_separate: bool  # 是否需要人声背景分离
```
| **① ప్రీప్రాసెసింగ్** | `prepare()` | వీడియో నుండి నిశ్శబ్ద వీడియో స్ట్రీమ్ మరియు అసలైన ఆడియో స్ట్రీమ్‌ను వేరు చేయండి మరియు వివిధ ప్రిపరేషన్ డేటాను ప్రీ-ప్రాసెస్ చేయండి: ఆడియోను మోనో 16k/wav ఆకృతికి మార్చండి; ఐచ్ఛిక స్వర/నేపథ్య విభజన (UVR/Spleeter); ఐచ్ఛిక శబ్దం తగ్గింపు (onnx మోడల్); కాష్ డైరెక్టరీ మరియు అవుట్పుట్ డైరెక్టరీని సృష్టించండి; కాష్‌ని క్లియర్ చేయాలని లేదా కాష్‌ని ఉపయోగించాలని నిర్ణయించుకోండి |
| **② ప్రసంగ గుర్తింపు** | `recogn()` | టైమ్‌స్టాంప్‌లతో ఆడియోను SRT ఉపశీర్షికల్లోకి లిప్యంతరీకరించడానికి ASR ఇంజిన్‌కు (డిఫాల్ట్ ఫాస్టర్-విస్పర్+లార్జ్-v3-టర్బో, మద్దతు 20+) కాల్ చేయండి; ఐచ్ఛిక విరామ చిహ్న పునరుద్ధరణ/తొలగింపు, LLM లోపం దిద్దుబాటు |
| **③ స్పీకర్ వేరు** | `diariz()` | స్పీకర్ సెపరేషన్ ఎంపిక చేయబడితే, స్పీకర్‌ల ప్రకారం ఉపశీర్షికలను వర్గీకరించడానికి మరియు ఉల్లేఖించడానికి స్పీకర్ సెపరేషన్ మోడల్‌కు (అంతర్నిర్మిత (onnx మోడల్), ali_CAM, pyannote మరియు ఇతర బ్యాకెండ్‌లు) కాల్ చేయండి (బ్యాచ్ వీడియో అనువాదం సమయంలో విభజన నిలిపివేయబడుతుంది) |
| **④ ఉపశీర్షిక అనువాదం** | `trans()` | అసలు భాష మరియు లక్ష్య భాష వేర్వేరుగా ఉంటే, అసలు భాష SRT ఉపశీర్షికలు అనువాద మార్గాల ద్వారా లక్ష్య భాష ఉపశీర్షికలలోకి అనువదించబడతాయి (20+); ద్విభాషా ఉపశీర్షిక అవుట్‌పుట్‌కి మద్దతు ఉంది |
| **⑤ TTS డబ్బింగ్** | `dubbing()` | డబ్బింగ్ క్యారెక్టర్‌ని ఎంచుకున్నట్లయితే, TTS ఇంజిన్ (34+)ని టార్గెట్ లాంగ్వేజ్ సబ్‌టైటిల్ కంటెంట్ మరియు టైమ్‌స్టాంప్ ప్రకారం డబ్బింగ్ ఆడియోను ఒక్కొక్కటిగా రూపొందించడానికి పిలుస్తారు; సౌండ్ క్లోనింగ్‌కు మద్దతు ఇస్తుంది (అసలు ఆడియో నుండి రిఫరెన్స్ క్లిప్‌లు అడ్డగించబడ్డాయి) |
| **⑥ ఆడియో మరియు వీడియో అమరిక** | `align()` | `SpeedRate` తరగతి ద్వారా ప్రాసెస్ చేయబడింది: డబ్బింగ్ యాక్సిలరేషన్, వీడియో స్లో ప్లేబ్యాక్, సబ్‌టైటిల్ గ్యాప్ మ్యూట్ రిమూవల్, సబ్‌టైటిల్ ఆడియో ఫోర్స్డ్ అలైన్‌మెంట్; పూర్తయిన తర్వాత ఐచ్ఛిక వాల్యూమ్ సర్దుబాటు |
| **⑦ సెకండరీ రికగ్నిషన్** | `recogn2pass()` | సెకండరీ రికగ్నిషన్ ఎంపిక చేయబడితే, టైమ్‌లైన్‌లో ఖచ్చితమైన మరియు చిన్న ఉపశీర్షికలను రూపొందించడానికి (డబ్బింగ్ ప్రారంభించబడినప్పుడు మాత్రమే అమలు చేయబడుతుంది మరియు ద్వంద్వ ఉపశీర్షిక పొందుపరచడం కాదు) డబ్బింగ్ ఆడియోపై ASRని మళ్లీ (ఫిక్స్డ్ ఫాస్టర్-విస్పర్ ఛానెల్ + లార్జ్-v3-టురో మోడల్ (డిఫాల్ట్, మారవచ్చు)) చేయండి |
| **⑧ తుది సంశ్లేషణ** | `assembling()` | నిశ్శబ్ద వీడియో స్ట్రీమ్, డబ్బింగ్ ఆడియో, నేపథ్య సంగీతం మరియు లక్ష్య భాష ఉపశీర్షికలను తుది వీడియో ఫైల్ (ffmpeg)లో విలీనం చేయండి |
| **⑨ ముగింపు** | `task_done()` | అవుట్‌పుట్ ఫైల్‌లను తాత్కాలిక డైరెక్టరీ నుండి పేర్కొన్న అవుట్‌పుట్ డైరెక్టరీకి తరలించండి, తాత్కాలిక ఫైల్‌లను శుభ్రం చేయండి మరియు పూర్తి నోటిఫికేషన్‌ను పంపండి |


### 1.2 ప్రాసెస్ కంట్రోల్ ఫ్లాగ్ బిట్

`videotrans/task/_base.py:20-29`లో నిర్వచించబడింది, `TransCreate.__post_init__()`లోని కాన్ఫిగరేషన్ ప్రకారం ఐదు ఫ్లాగ్ బిట్‌లు స్వయంచాలకంగా లెక్కించబడతాయి:


### 1.3 మోడ్ మారే ఉదాహరణ

ఫ్లాగ్ బిట్ కలయికల ద్వారా వివిధ విధులు అమలు చేయబడతాయి:

```
@dataclass TaskCfgBase              ← 通用字段（路径、语言代码、缓存目录等）
    ├── @dataclass TaskCfgSTT       ← 语音识别相关字段（recogn_type, model_name, rephrase 等）
    ├── @dataclass TaskCfgTTS       ← 配音相关字段（tts_type, voice_role, voice_autorate 等）
    ├── @dataclass TaskCfgSTS       ← 翻译相关字段（translate_type）
    └── @dataclass TaskCfgVTT       ← 视频翻译全量字段（继承 STT + TTS + STS，新增视频特有字段）
```
| ఫంక్షన్ | తప్పక_గుర్తించాలి | చేయాలి_ట్రాన్స్ | డబ్బింగ్_చేయాలి | ఉండాలి_హెబింగ్ |
|------|:---:|:---:|:---:|:---:|
| వీడియో అనువాదం | ✓ | ✓ | ✓ | ✓ |
| లిప్యంతరీకరణ మరియు అనువాదం (టిక్యు) | ✓ | ఐచ్ఛికం | ✗ | ✗ || స్పీచ్ ట్రాన్స్క్రిప్షన్ | ✓ | ✗ | ✗ | ✗ |
| టెక్స్ట్ డబ్బింగ్ | ✗ | ✗ | ✓ | ✓ |
| అనువదించబడిన ఉపశీర్షికలు | ✗ | ✓ | ✗ | ✗ |

### 1.4 టాస్క్ ఉపవర్గ వ్యవస్థ

`BaseTask` నాలుగు నిర్దిష్ట ఉపవర్గాలను కలిగి ఉంది, ప్రతి ఒక్కటి విభిన్న వినియోగ దృశ్యాలకు అనుగుణంగా ఉంటాయి:

| ఉపవర్గం | ఫైల్ | వారసత్వంగా వచ్చిన TaskCfg | వినియోగ దృశ్యాలు |
|------|------|----------------|---------|
| `TransCreate` | `task/trans_create.py` | `TaskCfgVTT` | పూర్తి వీడియో అనువాదం మరియు డబ్బింగ్ (ప్రామాణిక మోడ్ / టిక్యు ట్రాన్స్‌క్రిప్షన్ మరియు ఉపశీర్షికల మోడ్ యొక్క ఏకకాల అనువాదం) |
```
                     MultVideo (生产者)
                           │
                    app_cfg.prepare_queue
                           ▼
                   WorkerPrepare (×N)
                    ┌────────┼────────┐
                    │ should_recogn ?  │
                    ▼        ▼        ▼
           regcon_queue  trans_queue  dubb_queue / assemb_queue / taskdone_queue
                │
                ▼
          WorkerRegcon (×N)
                │
         diariz_queue
                │
                ▼
          WorkerDiariz (×N)
           ┌────┼────┐
           ▼    ▼    ▼
      trans_queue  dubb_queue  assemb_queue / taskdone_queue
           │
           ▼
     WorkerTrans (×1)
      ┌────┼────┐
      ▼    ▼    ▼
 dubb_queue  assemb_queue  taskdone_queue
      │
      ▼
WorkerDubb (×1)
      │
 align_queue
      │
      ▼
WorkerAlign (×1)
 ┌────┼────┐
 ▼    ▼    ▼
regcon2_queue  assemb_queue  taskdone_queue
 │
 ▼
WorkerRegcon2Pass (×1)
 ┌────┼────┐
 ▼    ▼
assemb_queue  taskdone_queue
 │
 ▼
WorkerAssemb (×N)
 │
taskdone_queue
 │
 ▼
WorkerTaskDone (×1)
 │
(end)
```
| `SpeechToText` | `task/speech2text.py` | `TaskCfgSTT` | వాయిస్ ట్రాన్స్క్రిప్షన్ ఇండిపెండెంట్ ఫంక్షన్ |
| `DubbingSrt` | `task/dubbing.py` | `TaskCfgTTS` | టెక్స్ట్ డబ్బింగ్ ఇండిపెండెంట్ ఫంక్షన్ |
| `TranslateSrt` | `task/translate_srt.py` | `TaskCfgSTS` | అనువాద ఉపశీర్షికలు స్వతంత్ర ఫంక్షన్ |

---

## 2. టాస్క్ కాన్ఫిగరేషన్ డేటా సిస్టమ్

టాస్క్ కాన్ఫిగరేషన్ `@dataclass` సిస్టమ్ (`videotrans/task/taskcfg.py`) క్రమానుగత వారసత్వం:


సహాయక డేటా తరగతులు:

| డేటా క్లాస్ | ఫైల్ | ప్రయోజనం |
|--------|------|------|
| `InputFile` | `task/taskcfg.py` | ఇన్‌పుట్ ఫైల్ మెటా సమాచారం (పేరు, పేరు, నోఎక్స్‌ట్‌నేమ్, బేస్‌నేమ్, ext, uuid, target_dir), మద్దతు డిక్ట్ యాక్సెస్ |
| `SignMsg` | `task/taskcfg.py` | సిగ్నల్ మెసేజ్ బాడీ (రకం, uuid, టెక్స్ట్), స్థితిని గుర్తించడానికి `is_stop()` మరియు `is_error()` పద్ధతులను అందిస్తుంది, వర్కర్ థ్రెడ్ మరియు మెయిన్ థ్రెడ్ మధ్య పంపబడింది |
| `SrtItem` | `task/taskcfg.py` | ఒకే ఉపశీర్షిక డేటా (టెక్స్ట్, స్టార్ట్_టైమ్, ఎండ్_టైమ్, స్టార్ట్‌ట్రా, ఎండ్రా, లైన్, టైమ్, ఎస్‌పికె, ఫైల్ పేరు) |

`SrtItem` అట్రిబ్యూట్ యాక్సెస్ (`item.text`) మరియు డిక్షనరీ యాక్సెస్ (`item['text']`) రెండింటికి మద్దతు ఇస్తుంది మరియు `items()` ద్వారా పునరావృతం చేయవచ్చు.

---

## 3. మల్టీ-థ్రెడ్ అసమకాలిక టాస్క్ ప్రాసెసింగ్ ఆర్కిటెక్చర్

సాఫ్ట్‌వేర్ **"నిర్మాత-వినియోగదారు" మోడల్** ఆధారంగా బహుళ-థ్రెడ్ మరియు బహుళ-క్యూ నిర్మాణాన్ని అవలంబిస్తుంది. `MultVideo` థ్రెడ్ ప్రొడ్యూసర్‌గా పనిచేస్తుంది, టాస్క్ ఆబ్జెక్ట్‌లను పైప్‌లైన్ మొదటి క్యూలోకి నెట్టివేస్తుంది; 9 ప్రత్యేక `BaseWorker` సబ్‌క్లాస్‌లు వినియోగదారులుగా పనిచేస్తాయి, ప్రతి ఒక్కటి దాని స్వంత క్యూను వింటాయి.

### 3.1 క్యూ పైప్‌లైన్


### 3.2 వర్కర్ బేస్ క్లాస్ డిజైన్

```python
class BaseWorker(QThread):
    def __init__(self, name, queue):
        self.name = name
        self.queue = queue

    def run(self):
        while True:
            if app_cfg.exit_soft:          # 全局软退出标志
                return
            try:
                trk = self.queue.get(timeout=1)  # 阻塞1秒取任务
            except Empty:
                continue
            if trk.uuid in app_cfg.stoped_uuid_set:  # 任务已停止
                continue
            try:
                self.process_task(trk)       # 子类实现具体逻辑
            except Exception as e:
                self.handle_error(e, trk)    # 统一错误处理
```
`BaseWorker(QThread)` (`videotrans/task/job.py:13-66`) నుండి అన్ని వర్కర్ థ్రెడ్‌లు వారసత్వంగా పొందుతాయి:


ప్రతి ఉపవర్గం క్రింది పద్ధతులను భర్తీ చేస్తుంది:

| పద్ధతి | వివరణ |
|------|------|
| `process_task(trk)` | **అవసరం** — స్టేజ్ లాజిక్ మరియు రూట్ ట్రక్‌ని తదుపరి క్యూలో అమలు చేయండి |
| `get_error_prefix(trk)` | ఐచ్ఛికం - రిటర్న్ ఎర్రర్ ప్రిఫిక్స్ స్ట్రింగ్ (`"识别出错[Faster-Whisper]"` వంటివి) |
| `cleanup_on_error(trk)` | ఐచ్ఛికం — లోపం విషయంలో క్లీనప్ లాజిక్ |

`handle_error()` మినహాయింపును వినియోగదారు చదవగలిగే సమాచారంగా అన్వయించడానికి `get_msg_from_except()`కి ఏకరీతిగా కాల్ చేస్తుంది, ఆపై `trk.signal()` ద్వారా దోష సందేశాన్ని పంపుతుంది.

### 3.3 వర్కర్ రూటింగ్ నిర్ణయం తర్కం

ప్రతి వర్కర్ `process_task(trk)`ని అమలు చేయడం పూర్తి చేసిన తర్వాత, ఇది `trk` యొక్క ఫ్లాగ్ బిట్ ఆధారంగా తదుపరి హాప్ క్యూను నిర్ణయిస్తుంది:


### 3.4 థ్రెడ్‌లు/ప్రక్రియల సంఖ్య యొక్క డైనమిక్ లెక్కింపు

```
WorkerPrepare    →  regcon_queue | trans_queue | dubb_queue | assemb_queue | taskdone_queue
WorkerRegcon     →  diariz_queue  (无条件)
WorkerDiariz     →  trans_queue | dubb_queue | assemb_queue | taskdone_queue  (diariz 异常不阻断流程)
WorkerTrans      →  dubb_queue | assemb_queue | taskdone_queue
WorkerDubb       →  align_queue  (无条件)
WorkerAlign      →  regcon2_queue | assemb_queue | taskdone_queue  (regcon2 仅当有 recogn2pass 属性时)
WorkerRegcon2Pass → assemb_queue | taskdone_queue
WorkerAssemb     →  taskdone_queue  (无条件)
WorkerTaskDone   →  (终止)
```
- GPU లేనప్పుడు, GPU ప్రక్రియ 1కి నిర్ణయించబడుతుంది- అందుబాటులో ఉన్న గ్రాఫిక్స్ కార్డ్ ఉన్నప్పుడు, అధునాతన ఎంపికలు, 1->నిమి (CPU కోర్ల సంఖ్య, 8)లోని మాన్యువల్ సెట్టింగ్‌ల ఆధారంగా ఎన్ని GPU ప్రాసెస్‌లను ప్రారంభించాలో మరింత నిర్ణయించండి.
- CPU ప్రాసెస్‌ల సంఖ్య 1 -> నిమి (8, CPU కోర్ల సంఖ్య, మెమరీ/1G, అధునాతన ఎంపికలలో మాన్యువల్ సెట్టింగ్ సంఖ్య)
`start_thread()` (`videotrans/task/job.py`)


### 3.5 బ్యాచ్ టాస్క్ సమర్పణ: MultVideo

`MultVideo(QThread)` (`videotrans/task/mult_video.py`) వినియోగదారు ఎంచుకున్న బహుళ వీడియో ఫైల్‌ల నుండి `TransCreate` ఆబ్జెక్ట్‌లను ఒక్కొక్కటిగా సృష్టించి వాటిని `prepare_queue`లోకి నెట్టడానికి బాధ్యత వహిస్తుంది. `batch_nums` పారామితుల ద్వారా ఏకకాల బ్యాచ్‌ల సంఖ్యను నియంత్రించడంలో మద్దతు ఇస్తుంది:

- `batch_nums == 0`: అన్ని టాస్క్‌లు ఒకేసారి క్యూలోకి నెట్టబడతాయి (గరిష్ట సమ్మతి)
- `batch_nums == 1`: ప్రతి పనిని ఒక్కొక్కటిగా నెట్టండి, ఆపై ప్రతి పని పూర్తయిన తర్వాత తదుపరి దాన్ని నెట్టండి.
- `batch_nums > 1`: ప్రతి బ్యాచ్‌లో N ముక్కలను పుష్ చేయండి, తదుపరి బ్యాచ్‌ని నెట్టడానికి ముందు బ్యాచ్ పూర్తయ్యే వరకు వేచి ఉండండి

### 3.6 సాఫ్ట్ ఎగ్జిట్ మెకానిజం

గ్లోబల్ ఫ్లాగ్ `app_cfg.exit_soft` `True`కి సెట్ చేయబడినప్పుడు, కార్మికులందరూ గుర్తించబడతారు మరియు తదుపరి చక్రంలో సురక్షితంగా నిష్క్రమిస్తారు. మాన్యువల్‌గా ఆపివేయబడిన నిర్దిష్ట టాస్క్ UUIDలను గుర్తించడానికి `app_cfg.stoped_uuid_set` ఉపయోగించబడుతుంది మరియు వాటిని తీసివేసిన తర్వాత వర్కర్ ఈ పనులను దాటవేసారు.

---

## 4. కోర్ తరగతుల రూపకల్పన మరియు వారసత్వ సంబంధం
```
@dataclass BaseCon                    ← videotrans/configure/base.py
    │                                  基础属性和工具方法
    ├── @dataclass BaseTask           ← videotrans/task/_base.py
    │       │                          定义 8 个阶段空方法和 5 个标志位
    │       ├── @dataclass TransCreate ← videotrans/task/trans_create.py (~1678 行核心)
    │       ├── @dataclass SpeechToText ← videotrans/task/speech2text.py (批量语音识别)
    │       ├── @dataclass DubbingSrt  ← videotrans/task/dubbing.py (批量字幕配音)
    │       └── @dataclass TranslateSrt ← videotrans/task/translate_srt.py (批量字幕翻译)
    │
    ├── @dataclass BaseRecogn         ← videotrans/recognition/_base.py
    │       │                          VAD 音频切分、字幕合并、CJK 处理
    │       └── 子类（懒加载）    各 ASR 渠道具体实现
    │
    ├── @dataclass BaseTrans          ← videotrans/translator/_base.py
    │       │                          MD5 缓存、逐行/全文翻译调度
    │       └── 子类（懒加载）    各翻译渠道具体实现
    │
    └── @dataclass BaseTTS            ← videotrans/tts/_base.py
            │                          异步/多线程并发调度
            └── 子类（懒加载）    各 TTS 渠道具体实现
```

### 4.1 తరగతి వారసత్వ వ్యవస్థ


అన్ని ఛానెల్ తరగతులు `@dataclass`, సాంప్రదాయక కన్స్ట్రక్టర్ `__init__`కి బదులుగా `__post_init__`తో ప్రారంభించబడ్డాయి.

### 4.2 బేస్‌కాన్——అత్యున్నత స్థాయి బేస్ క్లాస్

`videotrans/configure/base.py` (లైన్ 296) అన్ని తరగతులకు సాధారణమైన ప్రధాన సామర్థ్యాలను నిర్వచిస్తుంది:

| పద్ధతులు | బాధ్యతలు |
|------|------|
| `_exit()` | ఇది ఆగిపోతుందో లేదో తనిఖీ చేయండి (`exit_soft` లేదా UUID `stoped_uuid_set`లో) |
| `signal(**kwargs)` | UIకి సందేశాన్ని పంపండి (`push_queue()` → `SignalHub` ద్వారా. నేరుగా CLI మోడ్‌లో ముద్రించండి) |
| `_set_proxy(type)` | HTTP ప్రాక్సీని సెట్ చేయండి/క్లియర్ చేయండి (యాక్షన్ `app_cfg.proxy` మరియు ఎన్విరాన్‌మెంట్ వేరియబుల్స్) |
| `_new_process(callback, title, is_cuda, kwargs)` | ** చైల్డ్ ప్రాసెస్‌లలో సమయం తీసుకునే పనులను నిర్వహించండి** (రిటర్న్ `(data, error)` టుపుల్) |
| `_signal_of_process(logs_file)` | JSON లాగ్ ఫైల్ యొక్క mtimeని పోలింగ్ చేయడం ద్వారా నిజ సమయంలో పిల్లల ప్రక్రియ పురోగతిని చదవండి |
| `convert_to_wav()` | ఆడియోను 48kHz స్టీరియో WAVకి మార్చండి (మ్యూట్ చేయడానికి ఐచ్ఛికం) |
| `_base64_to_audio()` / `_audio_to_base64()` | Base64 ఆడియో కోడెక్ |
| `_process_callback(data)` | డౌన్‌లోడ్ ప్రోగ్రెస్ కాల్‌బ్యాక్ (`signal()`కి ఫార్వార్డ్ చేయబడింది) |

ప్రారంభ సమయంలో ప్రాక్సీ కాన్ఫిగరేషన్‌ను పొందడానికి `BaseCon.__post_init__()` స్వయంచాలకంగా `_set_proxy(type='set')`కి కాల్ చేస్తుంది.

### 4.3 బేస్ టాస్క్——టాస్క్ బేస్ క్లాస్

`videotrans/task/_base.py:10-167` అన్ని టాస్క్ సబ్‌క్లాస్‌ల కోసం దశ ఖాళీ పద్ధతులు మరియు భాగస్వామ్య సాధనాలను నిర్వచిస్తుంది:

**దశ పద్ధతులు** (అన్ని ఖాళీ అమలులు, ఉపవర్గాల ద్వారా భర్తీ చేయబడ్డాయి):
`prepare()`, `recogn()`, `diariz()`, `trans()`, `dubbing()`, `align()`, `assembling()`, `task_done()`

> గమనిక: `recogn2pass()` పద్ధతి `TransCreate`లో నిర్వచించబడింది, `BaseTask` బేస్ క్లాస్‌లో కాదు.

**భాగస్వామ్య పద్ధతి**:
| పద్ధతులు | బాధ్యతలు |
|------|------|
| `_unlink_size0(file)` | 0 | పరిమాణంతో చెల్లని ఫైల్‌లను తొలగించండి
| `_save_srt_target(srtstr, file)` | SrtItem జాబితాను SRT స్ట్రింగ్‌గా ఫార్మాట్ చేయండి మరియు దానిని ఫైల్‌కి వ్రాయండి, `replace_subtitle` సిగ్నల్‌ను పంపుతుంది || `check_target_sub(source, target)` | అనువాదానికి ముందు మరియు తరువాత ఉపశీర్షిక పంక్తుల సంఖ్య యొక్క స్థిరత్వాన్ని ధృవీకరించండి; అవి అస్థిరంగా ఉంటే, వాటిని కాలక్రమం ప్రకారం సమలేఖనం చేయండి |
| `set_end(succeed=False)` | పని ముగింపుని గుర్తించండి, విజయవంతమైనప్పుడు నోటిఫికేషన్ పంపండి మరియు తాత్కాలిక ఫోల్డర్‌ను క్లీన్ చేయండి |
| `_edgetts_single(target_audio, kwargs)` | ఎడ్జ్-TTS వన్-టైమ్ అసమకాలిక డబ్బింగ్ (ఏజెంట్ ఫాల్‌బ్యాక్‌తో) |

### 4.4 TransCreate——వీడియో అనువాదం యొక్క ప్రధాన అమలు

`videotrans/task/trans_create.py` (సుమారు 1678 లైన్లు) అనేది పూర్తి 9-దశల ప్రాసెసింగ్ లాజిక్ యొక్క అమలు తరగతి. ప్రధాన అంతర్గత పద్ధతులు:

| పద్ధతులు | బాధ్యతలు |
|------|------|
| `__post_init__()` | అన్ని ఫైల్ పాత్‌లను ప్రారంభించండి, ఫ్లాగ్ బిట్‌లను లెక్కించండి మరియు ప్రోగ్రెస్ టైమింగ్ థ్రెడ్ |
| `_split_novoice_byraw()` | అసలు వీడియో నుండి నిశ్శబ్ద వీడియోను వేరు చేయండి (హార్డ్‌వేర్ డీకోడింగ్ h264_cuvid మొదటి, ఫాల్‌బ్యాక్ libx264) |
| `_split_audio_byraw()` | రా వీడియో నుండి 16kHz మోనో PCM ఆడియోను సంగ్రహించండి + ఐచ్ఛిక స్వర/నేపథ్య విభజన |
| `_tts()` | `queue_tts` జాబితాను రూపొందించండి (క్లోన్ రిఫరెన్స్ ఆడియో క్లిప్‌లతో సహా) మరియు `tts.run()`కి కాల్ చేయండి |
| `_create_ref_from_vocal()` | మల్టీ-థ్రెడింగ్ (ThreadPoolExecutor) సౌండ్ క్లోనింగ్ కోసం సూచనగా అసలైన ఆడియో సంబంధిత విభాగాలను కట్ చేస్తుంది |
| `_recogn_succeed()` | గుర్తింపు పూర్తయిన తర్వాత ప్రాసెసింగ్ (టిక్యు మోడ్‌లో ఫైల్‌లను కాపీ చేయడం) |
```python
app_cfg: AppCfg = AppCfg()        # 运行时状态（含 9 个 Queue 实例）
settings: AppSettings = AppSettings()  # 从 cfg.json 加载
params: AppParams = AppParams()    # 从 params.json 加载
```
| `_back_music()` | వినియోగదారు అప్‌లోడ్ చేసిన నేపథ్య సంగీతాన్ని డబ్బింగ్ ఆడియోతో కలపండి |
| `_separate()` | డబ్బింగ్ ఆడియోలో వేరు చేయబడిన నేపథ్య సంగీతాన్ని మళ్లీ పొందుపరచండి |
| `_process_subtitles()` | సాఫ్ట్/హార్డ్ సబ్‌టైటిల్ ఎంబెడ్డింగ్ లాజిక్ (సింగిల్/డబుల్ సబ్‌టైటిల్‌లు, స్టైల్ సెట్టింగ్‌లు) ప్రాసెసింగ్ |

### 4.5 సబ్‌ప్రాసెస్ ఛానెల్

`faster-whisper` క్రాష్ అవ్వకుండా మరియు మొత్తం సాఫ్ట్‌వేర్ నిష్క్రమించకుండా నిరోధించడానికి, `Faster-Whisper、OpenAI-whisper、Qwen3-ASR、HuggingFace_ASR` మరియు `Qwen3-TTS、OmniVoice、F5-TTS、Confucius-TTS` వంటి కొన్ని హెవీ-డ్యూటీ ఛానెల్‌లు స్వతంత్ర చైల్డ్ ప్రాసెస్‌లో అమలు చేయడం కోసం `GlobalProcessManager` ద్వారా `BaseCon._new_process()`కి అప్పగించబడ్డాయి.

చైల్డ్ ప్రాసెస్‌లు JSON లాగ్ ఫైల్‌కు వ్రాయడం ద్వారా పురోగతిని నివేదిస్తాయి. `BaseCon._signal_of_process()` డెమోన్ థ్రెడ్‌లోని లాగ్ ఫైల్‌ను పోల్ చేస్తుంది మరియు mtime మార్పులు గుర్తించబడినప్పుడు, JSON అన్వయించబడుతుంది మరియు `signal()` ద్వారా నివేదించబడుతుంది.

---

## 5. సిస్టమ్‌ను కాన్ఫిగర్ చేయండి

సాఫ్ట్‌వేర్ కాన్ఫిగరేషన్‌ను మూడు స్థాయిలుగా విభజిస్తుంది (`videotrans/configure/config.py`, లైన్ 902), ఇవన్నీ `@dataclass`:

| కాన్ఫిగరేషన్ క్లాస్ | పట్టుదల | ప్రయోజనం | ఉదాహరణ ఫీల్డ్స్ |
|--------|--------|------|---------|
| `AppCfg` | స్వచ్ఛమైన జ్ఞాపకం | క్యూ, స్థితి, థ్రెడ్ నియంత్రణ, రన్‌టైమ్ సందర్భం, CPU సంఖ్య, GPU ప్రక్రియలు | `proxy`, `SUPPORT_LANG` |
| `AppSettings` | `videotrans/cfg.json` | అధునాతన ఎంపికలు సెట్టింగ్‌లు, మోడల్ జాబితా | `homedir`, `model_list`, `vad_type`, `cuda_com_type` |
| `AppParams` | `videotrans/params.json` | API కీ, వివిధ ఇంటర్‌ఫేస్ సెట్టింగ్‌లు | `source_language`, `recogn_type`, `chatgpt_key`, `voice_role`, `app_mode` |

మాడ్యూల్ లోడ్ అయినప్పుడు కీ సింగిల్టన్ వేరియబుల్స్ స్వయంచాలకంగా ప్రారంభించబడతాయి:

```
GlobalProcessManager (类级别单例)
    ├── _executor_cpu: multiprocessing.Pool
    │       workers = app_cfg.MAX_CPU_PROCESS 
    │       maxtasksperchild = 1  ← 每个子进程执行一个任务后重启，防内存泄漏
    │
    └── _executor_gpu: multiprocessing.Pool
            workers = app_cfg.MAX_GPU_PROCESS
            maxtasksperchild = 1
```

### 5.1 AppSettings ఫీచర్‌లు

- `settings['key']` నిఘంటువు యాక్సెస్ మరియు `settings.get('key', default)` పద్ధతులకు మద్దతు
- `get()` సంఖ్యా రకం ఫీల్డ్‌ల కోసం ఆటోమేటిక్ రకం కాస్టింగ్ (`int_type` మరియు `float_type` వైట్‌లిస్ట్)- `_get_defaults()` ~100 కాన్ఫిగరేషన్ అంశాల కోసం డిఫాల్ట్ విలువలను నిర్వచిస్తుంది
- మద్దతు హైఫన్ ఫీల్డ్ నేమ్ మ్యాపింగ్ (`"initial_prompt_zh-cn"` → `"initial_prompt_zh_cn"` వంటివి)

### 5.2 AppParams ఫీచర్లు
```python
GlobalProcessManager.submit_task_cpu(func, **kwargs)   → AsyncResultFutureWrapper
GlobalProcessManager.submit_task_gpu(func, **kwargs)   → AsyncResultFutureWrapper
```

- `_get_defaults()` ~100 వినియోగదారు పారామీటర్ డిఫాల్ట్‌లను నిర్వచిస్తుంది
- `getset_params(update_data)` బ్యాచ్ నవీకరణకు మద్దతు ఇస్తుంది (`check_start()`లో అన్ని UI నియంత్రణ విలువలను సేకరించడం వంటివి)
- `is_input_api()` ద్వారా ధృవీకరణ కోసం API కీ ఫీల్డ్‌లు ఇక్కడ నిర్వహించబడతాయి

### 5.3 AppCfg రన్‌టైమ్ స్థితి

- 9 `Queue(maxsize=0)` (అపరిమిత సామర్థ్యం): `prepare_queue` ~ `taskdone_queue`
- `queue_novice: Dict` — నిశ్శబ్ద వీడియో విభజన పురోగతిని ట్రాక్ చేయండి (key=uuid, value='ing'|'end')
```python
class SignalHub(QObject):
    _instance = None
    new_message = Signal(str, object)  # (uuid, SignMsg)

    @classmethod
    def instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @Slot(str, object)
    def post(self, uuid=None, data=None):
        self.new_message.emit(uuid, data)  # 跨线程自动使用 QueuedConnection
```
- `line_roles: Dict` — వినియోగదారు కేటాయించిన ఉపశీర్షిక పాత్రలను లైన్-బై-లైన్ సింగిల్ వీడియో మోడ్‌లో నిల్వ చేస్తుంది
- `child_forms: Dict` — డూప్లికేట్ క్రియేషన్‌ను నివారించడానికి కాష్ ఓపెన్ విండో ఉదంతాలు
- `exec_mode` - ఎగ్జిక్యూషన్ మోడ్ ('gui' లేదా 'cli')
- `video_codec`/`codec_cache` — వీడియో కోడెక్ కాష్
- `onlyone_source_sub` / `onlyone_target_sub` / `onlyone_trans` — సింగిల్ వీడియో మోడ్ ఉపశీర్షిక స్థితి
- `SUPPORT_LANG` — మద్దతు ఉన్న భాషల జాబితా

### 5.4 ఎన్విరాన్‌మెంట్ వేరియబుల్ ఇనిషియలైజేషన్

```
BaseCon.signal(**kwargs)
    → push_queue(uuid, SignMsg(**kwargs))     [configure/config.py]
        → SignalHub.instance().post(uuid, data)
            → new_message Signal (QueuedConnection)
                → WinAction.update_data(uuid, data)   [mainwin/_actions.py]
                    → 按 type 分发:
                        'logs'|'error'|'succeed'|'set_precent' → set_process_btn_text()
                        'edit_subtitle_source' → 弹出 EditRecognResultDialog
                        'edit_subtitle_target' → 弹出 SpeakerAssignmentDialog
                        'edit_dubbing' → 弹出 EditDubbingResultDialog
                        'replace_subtitle' → 更新字幕编辑区
                        'end' → update_status('end')
```
మాడ్యూల్ లోడ్ అయినప్పుడు `_set_env()` స్వయంచాలకంగా అమలు చేయబడుతుంది (`videotrans/configure/config.py:44-72`), సెట్:
- `MODELSCOPE_CACHE` / `HF_HOME` / `HF_HUB_CACHE` → `ROOT_DIR/models`
-`QT_API = 'pyside6'`
- `PATH` ffmpeg/sox డైరెక్టరీని జోడించారు
-`OMP_NUM_THREADS = 1`
-`HF_HUB_DOWNLOAD_TIMEOUT = 3600`
-`HF_HUB_DISABLE_XET = 1`

---

## 6. GlobalProcessManager - చైల్డ్ ప్రాసెస్ పూల్ మేనేజ్‌మెంట్

`videotrans/process/signelobj.py` (లైన్ 167) తరగతి-స్థాయి సింగిల్‌టన్ `GlobalProcessManager`ని అమలు చేస్తుంది:




### 6.3 టాస్క్ సమర్పణ ఇంటర్‌ఫేస్


`AsyncResultFutureWrapper` ప్యాకేజీలు `Pool.apply_async` యొక్క `Future` అనుకూల ఇంటర్‌ఫేస్‌లుగా (`.result()`, `.done()`).
```python
@dataclass
class ChannelProvider:
    name: str           # 界面显示名称
    imp: str            # 模块导入后缀（如 "._whisper" → "videotrans.recognition._whisper"）
    key_name: str|None  # 对应 params.json 中的 API key 字段（用于 is_input_api 校验）
    win: str|None       # 对应 winform 中的设置窗口名称

def get_class(channel_id=0, provider_type=None, _ID_NAME_DICT=None):
    _key = f'{provider_type}-{channel_id}'
    if _key in _loaded_modules:
        return _loaded_modules[_key]
    module = importlib.import_module(f'videotrans.{provider_type}{_module_map.imp}')
    for _, obj in inspect.getmembers(module, inspect.isclass):
        if obj.__module__ == module.__name__:
            _loaded_modules[_key] = obj
            return obj
```

### 6.4 వినియోగ దృశ్యాలు

`BaseCon._new_process()` ద్వారా ఏకరీతిగా పిలుస్తారు, అమలు చేయడానికి ఉపయోగిస్తారు: ASR అనుమితి, TTS సంశ్లేషణ, నాయిస్ రిమూవల్, వోకల్ సెపరేషన్, స్పీకర్ సెపరేషన్, విరామ చిహ్న పునరుద్ధరణ (అన్నీ స్వతంత్ర ఉప-ప్రక్రియలలో అమలు చేయబడతాయి, క్రాష్‌లు ప్రధాన ప్రక్రియను ప్రభావితం చేయవు).

---

## 7. సిగ్నల్‌హబ్ - క్రాస్-థ్రెడ్ మెసేజ్ సెంటర్

`videotrans/configure/signal_hub.py` (లైన్ 33) Qt సిగ్నల్స్ ఆధారంగా సింగిల్టన్ సందేశాన్ని అమలు చేస్తుంది:


### సందేశ ప్రవాహం


### సందేశ రకం గణన
```python
# recognition/__init__.py
def run(*, recogn_type, detect_language, audio_file, ...) -> List[SrtItem]:
    _cls = get_class(recogn_type, "recognition", _ID_NAME_DICT)
    return _cls(**kwargs).run()

# translator/__init__.py
def run(*, translate_type, text_list, source_code, target_code, ...) -> List[SrtItem]:
    _cls = get_class(translate_type, "translator", _ID_NAME_DICT)
    return _cls(**kwargs).run()

# tts/__init__.py
def run(*, queue_tts, language, tts_type, ...) -> None:
    _cls = get_class(tts_type, "tts", _ID_NAME_DICT)
    return _cls(**kwargs).run()
```

| రకం | అర్థం | ప్రాసెసింగ్ లాజిక్ |
|------|------|---------|
| `logs` | సాధారణ లాగ్ | అప్‌డేట్ ప్రోగ్రెస్ బార్ టెక్స్ట్ |
| `error` | లోపం | ప్రోగ్రెస్ బార్ ఎరుపు రంగులోకి మారి మళ్లీ ప్రయత్నించే క్యూలో చేరుతుంది |
| `succeed` | విజయం | ప్రోగ్రెస్ బార్ ఆకుపచ్చగా మారుతుంది మరియు మార్క్ పూర్తయింది |
| `set_precent` | పురోగతి శాతం | `text="耗时???百分比"` ఫార్మాట్ |
| `edit_subtitle_source` | అసలు ఉపశీర్షిక సవరణ పెట్టె పాప్ అప్ | సింగిల్ వీడియో మోడ్ పాజ్ పాయింట్ ① |
| `edit_subtitle_target` | పాప్-అప్ ఉపశీర్షిక సవరణ పెట్టె | సింగిల్ వీడియో మోడ్ పాజ్ పాయింట్ ② |
| `edit_dubbing` | పాప్-అప్ డబ్బింగ్ రిజల్ట్ ఎడిటింగ్ బాక్స్ | సింగిల్ వీడియో మోడ్ పాజ్ పాయింట్ ③ |
| `replace_subtitle` | ఉపశీర్షిక ప్రాంతం కంటెంట్ | బ్యాచ్/సింగిల్ వీడియో షేరింగ్ || `subtitle` | ఉపశీర్షిక పంక్తులను జోడించు | లైన్ ద్వారా ఎడిటర్‌కి అవుట్‌పుట్ |
| `end` | పని పూర్తయింది | ట్రిగ్గర్ update_status('end') |
| `disabled_edit` | ఉపశీర్షికల సవరణను నిలిపివేయి | బ్యాచ్ మోడ్‌లో ఎడిటర్‌ను లాక్ చేయండి |
| `refreshtts` | TTS ఎంపికను రిఫ్రెష్ చేయండి | TTS డ్రాప్-డౌన్ బాక్స్ రీసెట్ |
| `shitingerror` | ఆడిషన్ లోపం | పాప్-అప్ దోష సందేశం |
| `ffmpeg` | ffmpeg స్థితి | ప్రారంభ బటన్ వచనాన్ని నవీకరించండి |

---

## 8. డైనమిక్ ఛానెల్ లోడింగ్

`videotrans/__init__.py` (లైన్ 35) సాధారణ లేజీ లోడింగ్ మెకానిజంను అందిస్తుంది:


ప్రతి మూడు మాడ్యూల్‌లకు `_ID_NAME_DICT`:

| మాడ్యూల్ | ఛానెల్‌ల సంఖ్య | స్థానాన్ని నిర్వచించండి |
|------|--------|---------|
| స్పీచ్ రికగ్నిషన్ (గుర్తింపు) | 20+ | `videotrans/recognition/__init__.py:48-79` |
| ఉపశీర్షిక అనువాదం (అనువాదకుడు) | 20+ | `videotrans/translator/__init__.py:60-90` |
| టెక్స్ట్ డబ్బింగ్ (tts) | **30+** | `videotrans/tts/__init__.py:75-116` |

### 8.1 యూనిఫైడ్ ఎంట్రీ ఫంక్షన్

```
Worker.run()
    ├── trk = TransCreate(cfg=TaskCfgVTT(**self.cfg | obj))
    ├── trk.prepare()
    ├── trk.recogn()
    ├── trk.diariz()
    ├── [暂停点 ①] → _post(type='edit_subtitle_source')
    │    用户校对原始字幕 → 点击"确定"或等待倒计时
    ├── trk.trans() (if should_trans)
    ├── [暂停点 ②] → _post(type='edit_subtitle_target')
    │    用户校对翻译字幕 + 分配说话人角色 → 点击"确定"
    ├── trk.dubbing() (if should_dubbing)
    ├── [暂停点 ③] → _post(type='edit_dubbing')
    │    用户修改配音结果 → 点击"确定"
    ├── trk.align()
    ├── trk.recogn2pass() 暂停点，修改二次识别后的结果	
    ├── trk.assembling()
    └── trk.task_done()
```
ప్రతి మాడ్యూల్ `run()` యొక్క ఏకీకృత ప్రవేశాన్ని అందిస్తుంది మరియు అంతర్గతంగా `get_class()` ద్వారా సంబంధిత ఛానెల్ క్లాస్‌ను పొందుతుంది మరియు కాల్‌ను తక్షణమే చేస్తుంది:


### 8.2 API కీ ధృవీకరణ

సంబంధిత ఛానెల్ యొక్క `key_name` `params`లో పూరించబడిందో లేదో తనిఖీ చేయడానికి ప్రతి మాడ్యూల్ `is_input_api(recogn_type/translate_type/tts_type)` ఫంక్షన్‌ను అందిస్తుంది. పూరించకపోతే, సంబంధిత విన్‌ఫార్మ్ సెట్టింగ్ విండో స్వయంచాలకంగా పాపప్ అవుతుంది.

### 8.3 అనువాద కాష్

`BaseTrans` (`videotrans/translator/_base.py`) MD5-ఆధారిత అనువాద కాషింగ్‌ని అమలు చేస్తుంది:
- కాష్ కీ = `md5(channel_name + api_url + model + source_lang + target_lang + text)`
- కాష్ ఫైల్‌లు `{TEMP_ROOT}/translate_cache/`లో నిల్వ చేయబడతాయి
- రైటింగ్ ఇంటర్‌ఫేస్ `_set_cache()`, రీడింగ్ ఇంటర్‌ఫేస్ `_get_cache()`

### 8.4 CJK ప్రత్యేక ప్రాసెసింగ్

`BaseRecogn` (`videotrans/recognition/_base.py:58-80`) `__post_init__`లో చైనీస్, జపనీస్, కొరియన్ మరియు ఇతర భాషల కోసం ప్రత్యేక ప్రాసెసింగ్‌ను నిర్వహిస్తుంది:
- `join_word_flag`: CJK భాష (zh, ja, ko, yue, th, km) ఉపశీర్షికలు పదాల మధ్య ఖాళీలను జోడించవు (ఇతర భాషలు ఖాళీలను జోడిస్తాయి)
- `maxlen`: CJK భాషలకు `settings.cjk_len` (డిఫాల్ట్ 15) మరియు ఇతర భాషల కోసం `settings.other_len` (డిఫాల్ట్ 40) ఒక పంక్తికి గరిష్ట సంఖ్యలో అక్షరాలు
- `jianfan`: చైనీస్ భాష `settings.zh_hant_s=True` అయినప్పుడు సాంప్రదాయ మరియు సరళీకృత మార్పిడి ప్రారంభించబడుతుంది

### 8.5 అనువాద షెడ్యూలింగ్ వ్యూహం

`BaseTrans.run()` `aisendsrt` ఫ్లాగ్ ఆధారంగా విభిన్న వ్యూహాలను ఎంచుకోండి:

| నమూనా | పరిస్థితి | పద్ధతి | కరెన్సీ కౌంట్ |
|------|------|------|--------|
| లైన్-బై-లైన్ అనువాదం | నాన్-AI ఛానెల్‌లు | `_run_text()` → `_item_task()` | `settings.trans_thread` (డిఫాల్ట్ 10) |
| పూర్తి వచన అనువాదం | AI ఛానెల్ + `aisendsrt=True` | `_run_srt()` | `settings.aitrans_thread` (డిఫాల్ట్ 50) |

### 8.6 TTS షెడ్యూలింగ్ వ్యూహం

`BaseTTS.run()` ఛానెల్ రకం ప్రకారం అమలు పద్ధతిని ఎంచుకోండి:

| ఛానెల్ రకం | షెడ్యూల్ పద్ధతి | వివరణ |
|---------|---------|------|
| ఎడ్జ్-TTS | `asyncio` అసమకాలిక | ఒకే థ్రెడ్‌లో సమకాలీకరణ సమ్మతి |
| ఇతర ఛానెల్‌లు | `ThreadPoolExecutor` | కాన్కరెన్సీల సంఖ్య `dubbing_thread` (డిఫాల్ట్ 1) ద్వారా నియంత్రించబడుతుంది |

అనుకూల షెడ్యూలింగ్‌ని అమలు చేయడానికి ఛానెల్ సబ్‌క్లాస్‌లు `_exec()` పద్ధతిని భర్తీ చేయగలవు. `BaseTTS` డిఫాల్ట్‌గా `__local_mul_thread()` → `_item_task()` కాల్‌లు.

---## 9. ఇంటరాక్టివ్ సింగిల్ వీడియో ప్రాసెసింగ్ మోడ్

```
sp.py (if __name__ == "__main__")
  │
  ├── 1. multiprocessing.freeze_support() / set_start_method('spawn')
  ├── 2. qInstallMessageHandler() 抑制 Qt 警告
  ├── 3. atexit.register(cleanup) 注册退出清理
  ├── 4. QApplication.setHighDpiScaleFactorRoundingPolicy(PassThrough)
  ├── 5. 创建 QApplication
  ├── 6. 检测是否在压缩包内运行（PyInstaller 打包版）
  ├── 7. 创建 StartWindow (splash screen, 无边框半透明)
  │       └── QTimer.singleShot(100ms) → initialize_full_app()
  │           ├── 重定向 sys.stdout/stderr 到日志文件
  │           ├── 设置全局异常钩子 show_global_error_dialog
  │           ├── 解析 --lang CLI 参数
  │           ├── 导入 darkstyle_rc（编译后的 QRC 资源）
  │           ├── 加载 QSS 样式表 (videotrans/styles/style.qss)
  │           ├── 恢复上次窗口大小 (QSettings)
  │           └── 实例化 MainWindow → uito 连接 splash.update_lable
  │               └── MainWindow.__init__()
  │                   ├── setupUi() → 填充下拉列表（翻译/识别/TTS 渠道、语言列表）
  │                   ├── AiLoaderThread 启动 → 检测 GPU → 回调 _start_workers()
  │                   ├── _start_workers() → start_thread() 启动 9 种 Worker 线程
  │                   ├── _set_default() → 恢复上次用户选择
  │                   ├── _bind_signal() → 绑定 ~60 个控件事件
  │                   ├── SignalHub.new_message.connect(win_action.update_data)
  │                   └── uito.emit('end') → splash 关闭
  └── 8. app.exec() → Qt 事件循环
```
వినియోగదారు **1 వీడియో**ని ఎంచుకున్నప్పుడు మరియు **ప్రామాణిక మోడ్**లో ఉన్నప్పుడు, ప్రోగ్రామ్ బ్యాచ్ పైప్‌లైన్ కంటే భిన్నమైన ప్రాసెసింగ్ మోడల్‌ని ఉపయోగిస్తుంది.

### 9.1 అమలు: వర్కర్(QThread)

`videotrans/task/only_one.py` (లైన్ 148)లోని `Worker` క్లాస్ మొత్తం 9 దశలను ఒకే QThreadలో సీరియల్‌గా అమలు చేస్తుంది, `uito = Signal(str, SignMsg)` ద్వారా ప్రధాన థ్రెడ్‌తో కమ్యూనికేట్ చేస్తుంది:


### 9.2 బ్యాచ్ మోడ్ నుండి కీలక తేడాలు

| కొలతలు | సింగిల్ వీడియో మోడ్ | బ్యాచ్ మోడ్ |
|------|-----------|---------|
| ఎగ్జిక్యూషన్ థ్రెడ్ | `Worker(QThread)` క్యూ పైప్‌లైన్ ఉపయోగించకుండా నేరుగా అమలు చేయబడుతుంది | `TransCreate` `prepare_queue`లోకి నెట్టబడింది మరియు 9 వర్కర్ క్యూల ద్వారా ప్రవహిస్తుంది |
| సందేశ ఛానెల్ | `uito` సిగ్నల్ నేరుగా `WinAction.update_data()` |కి కనెక్ట్ చేయబడింది `BaseCon.signal()` → `push_queue()` → `SignalHub` |
| పాజ్ మెకానిజం | మూడు పాజ్ పాయింట్లు, వినియోగదారులు మధ్యలో సవరించగలరు | పాజ్ సవరణకు మద్దతు లేదు |
| పురోగతి ప్రదర్శన | ఉపశీర్షిక సవరణ ప్రాంతం యొక్క నిజ-సమయ ప్రదర్శన | ప్రోగ్రెస్ బార్ + బటన్ టెక్స్ట్ |

### 9.3 కౌంట్‌డౌన్ మరియు పాజ్ మెకానిజం

1. **ఆటో కౌంట్‌డౌన్**: `app_cfg.set_countdown(86400)` ప్రారంభ విలువను సెట్ చేయండి. ప్రతి `sleep(1)`కి వర్కర్ థ్రెడ్‌లు తగ్గుతాయి. డిఫాల్ట్ కౌంట్‌డౌన్ `settings.countdown_sec` ద్వారా నియంత్రించబడుతుంది.
2. **నిరవధిక పాజ్**: `app_cfg.current_status`ని `'stop'`కి సెట్ చేయడానికి వినియోగదారు "ఆపు" బటన్‌ను క్లిక్ చేస్తారు మరియు `_exit()`ని గుర్తించిన తర్వాత వర్కర్ నిష్క్రమిస్తారు; లేదా `set_countdown(-1)` కౌంట్‌డౌన్ అదృశ్యమయ్యేలా చేస్తుంది.
3. **మాన్యువల్‌గా కొనసాగించు**: ప్రూఫింగ్ డైలాగ్ బాక్స్‌లో వినియోగదారు "సరే" క్లిక్ చేసిన తర్వాత, కౌంట్‌డౌన్‌ను వెంటనే సున్నాకి రీసెట్ చేయడానికి `WinAction.set_djs_timeout()` `app_cfg.set_countdown(-1)`కి కాల్ చేస్తుంది.

```
UI 定义层         videotrans/ui/         ← PySide6 UI 布局文件，dark/ 资源文件
    ↓
    ↓
窗口管理层        videotrans/winform/     ← 懒加载的设置/功能窗口模块
    ↓
主窗口层          videotrans/mainwin/
    ├── main_win.py                      ← MainWindow(QMainWindow): UI 初始化、信号绑定、Worker 启动、窗口生命周期
    ├── _actions.py                       ← WinAction: 核心业务逻辑 → 参数收集 → 任务启动 → 状态分发
    └── _actions_base.py                 ← WinActionBase: 代理管理、模式切换、文件选择、CUDA 检测、试听
    ↓
任务层            videotrans/task/        ← TransCreate、SpeechToText、DubbingSrt、TranslateSrt、Worker 线程、SpeedRate
```
### 9.4 ప్రూఫింగ్ డైలాగ్ బాక్స్

| డైలాగ్ | ఫైల్ | ఫంక్షన్ |
|--------|------|------|
| `EditRecognResultDialog` | `component/onlyone_set_recogn.py` | అసలు ఉపశీర్షిక సవరణ (టెక్స్ట్ + టైమ్‌లైన్) |
| `SpeakerAssignmentDialog` | `component/onlyone_set_role.py` | అనువాద ఉపశీర్షిక సవరణ + డబ్బింగ్ పాత్రల యొక్క లైన్-బై-లైన్ కేటాయింపు |
| `EditDubbingResultDialog` | `component/onlyone_set_editdubb.py` | డబ్బింగ్ ఫలితాల ఆడిషన్ + వ్యక్తిగత రీ-డబ్బింగ్ |
| `EditRecognResultDialog2` | `component/onlyone_set_recogn2.py` | సెకండరీ రికగ్నిషన్ సబ్‌టైటిల్ ఎడిటింగ్ (టెక్స్ట్ + టైమ్‌లైన్) |

![](https://pvtr2.pyvideotrans.com/1760192881455_image.png)
![](https://pvtr2.pyvideotrans.com/1760192930833_image.png)


---

## 10. ఆడియో మరియు వీడియో అమరిక ఇంజిన్ (స్పీడ్‌రేట్)

`videotrans/task/_rate.py` (లైన్ 877) `SpeedRate` మరియు `TtsSpeedRate` అనే రెండు అమరిక ఇంజిన్‌లను అమలు చేస్తుంది:

### 10.1 స్పీడ్ రేట్ (వీడియో అనువాద దృశ్యం)

ప్రాసెసింగ్ వ్యూహాలు (ప్రాధాన్యత ప్రకారం):

| షరతులు | వ్యూహం |
|------|------|
| ఆడియో త్వరణాన్ని మాత్రమే ప్రారంభించు | ఉపశీర్షిక వ్యవధిని సరిపోల్చడానికి డబ్బింగ్‌ని వేగవంతం చేయండి (`max_audio_speed_rate` వరకు) |
| ఆడియో త్వరణం + వీడియో స్లోడౌన్ | ప్రతి ఒక్కటి సగం సమయ వ్యత్యాసాన్ని కలిగి ఉంటుంది (మాగ్నిఫికేషన్ పరిమితిని విస్మరిస్తూ) |
| వీడియో స్లో స్పీడ్‌ని మాత్రమే ప్రారంభించు | డబ్బింగ్ వ్యవధికి సరిపోయేలా వీడియో క్లిప్‌లను నెమ్మదిగా ప్లే చేయండి (గరిష్టంగా `max_video_pts_rate` మించకూడదు) |
```
VideoTransError (基类)
    ├── TranslateSrtError       # 翻译相关错误
    ├── DubbingSrtError         # 配音相关错误
    ├── SpeechToTextError       # 语音识别相关错误
    ├── LLMSegmentError         # LLM 重新断句错误
    ├── FFmpegError             # FFmpeg 操作错误
    ├── DownloadModelsError     # 模型下载错误
    ├── SttTimeoutError         # STT 子进程超时
    ├── StopTask                # 需立即停止的任务异常
    └── StopRetry               # 不可重试的错误
```
| ఏదీ ప్రారంభించబడలేదు | ఉపశీర్షిక కాలక్రమం ప్రకారం ఆడియో క్లిప్‌లను విభజించడం, నిశ్శబ్దం/ఫ్రీజ్ ప్రాసెసింగ్ వ్యవధిలో వ్యత్యాసాన్ని పూరించడం |

అదనపు ప్రాసెసింగ్:
- `remove_silent_mid`: ఉపశీర్షికల మధ్య నిశ్శబ్ద విరామాన్ని తీసివేయండి
- `align_sub_audio`: ఉపశీర్షిక కాలక్రమాన్ని వాస్తవ డబ్బింగ్ స్థానానికి బలవంతంగా సమలేఖనం చేయండి
- చివర్లో నిశ్శబ్దం తొలగిపోయింది

### 10.2 TtsSpeedRate (పూర్తిగా డబ్బింగ్ సన్నివేశం)

వీడియో స్లో ప్లేబ్యాక్ లాజిక్ లేకుండా ఆడియో స్ప్లికింగ్ మరియు యాక్సిలరేషన్‌కు మాత్రమే బాధ్యత వహించే అమరిక ఇంజిన్ యొక్క సరళీకృత వెర్షన్.
```
/
├── sp.py                       # ★ 主程序入口
├── cli.py                      # ★ CLI 命令行入口
├── models/                     # 存放本地 AI 模型文件（ONNX 等）
├── logs/                       # 日志文件目录（YYYYMMDD.log）
├── ffmpeg/                     # ffmpeg 及 sox 二进制文件
├── f5-tts/                     # 声音克隆参考音频存放目录
├── docs/                       # 文档
├── tmp/                        # 临时文件根目录
│   ├── dubbing_cache/          # 配音缓存
│   └── translate_cache/        # 翻译 MD5 缓存目录
│
└── videotrans/                 # 核心业务逻辑代码
    │   __init__.py             # ★ VERSION, ChannelProvider 定义, get_class() 懒加载
    │   cfg.json                # settings 持久化文件
    │   params.json             # params 持久化文件
    │   codec.json              # 视频编解码器缓存
    │
    ├── codes/
    │   └── model.py            # 第三方模型相关定义
    │
    ├── configure/              # 全局配置、队列定义、顶层基类
    │   ├── config.py           # ★ AppCfg / AppSettings / AppParams / logger / 队列定义 / tr() / push_queue()
    │   ├── base.py             # ★ BaseCon 基类（_new_process, signal, _exit, convert_to_wav 等）
    │   ├── contants.py         # ★ 全局常量（模型列表、语言测试文本、标点符号、代理白名单等）
    │   ├── excepts.py          # ★ 异常体系 + get_msg_from_except()
    │   ├── signal_hub.py       # ★ SignalHub 单例（跨线程 Qt 信号）
    │   └── whispernet_config.py # Whisper.NET 配置
    │
    ├── task/                   # 任务处理逻辑与后台线程
    │   ├── _base.py            # ★ BaseTask 基类
    │   ├── taskcfg.py          # ★ TaskCfgBase/VTT/STT/TTS/STS + InputFile + SignMsg + SrtItem
    │   ├── trans_create.py     # ★ TransCreate 完整实现（视频翻译核心）
    │   ├── speech2text.py      # ★ SpeechToText（语音转录独立功能）
    │   ├── dubbing.py          # ★ DubbingSrt（文字配音独立功能配音）
    │   ├── translate_srt.py    # ★ TranslateSrt（翻译字幕独立功能）
    │   ├── job.py              # ★ 9 种 BaseWorker 子类 + start_thread() 入口
    │   ├── only_one.py         # ★ 单视频交互式 Worker(QThread) + uito 信号
    │   ├── mult_video.py       # ★ 多视频批量提交 MultVideo(QThread)
    │   ├── _rate.py            # SpeedRate / TtsSpeedRate 音画对齐引擎
    │   ├── separate_worker.py  # SeparateWorker 独立人声分离 QThread
    │   ├── simple_runnable_qt.py # QRunnable 线程池工具
    │   ├── child_win_sign.py   # 子窗口信号处理
    │   └── update_ffmpeg.py    # ffmpeg 更新脚本
    │
    ├── recognition/            # 语音识别 (ASR) 渠道包
    │   ├── _constants.py       # ★ 渠道常量 名称等定义
    │   ├── _base.py            # ★ BaseRecogn（语音识别基类）
    │   └── _*.py               # 渠道实现代码
    │
    ├── translator/             # 字幕翻译渠道包
    │   ├── _constants.py         # ★ 渠道常量 名称等定义
    │   ├── _base.py            # ★ BaseTrans（字幕翻译渠道基类）
    │   └── _*.py               # 渠道实现代码
    │
    ├── tts/                    # 文字配音 (TTS) 包
    │   ├── _constants.py         # ★ 渠道常量 名称等定义
    │   ├── _base.py            # ★ BaseTTS（文字配音基类）
    │   └── _*.py               # 渠道实现代码
    │
    ├── process/                # 独立子进程实现：主要用于重型任务，例如语音识别、语音合成大模型等
    │   ├── __init__.py         # 子进程函数导出
    │   ├── signelobj.py        # ★ GlobalProcessManager（CPU/GPU 双进程池）
    │   ├── prepare_audio.py    # 人声分离、降噪、标点恢复、说话人分离
    │   ├── stt_fun.py          # ASR 子进程入口（openai_whisper, faster_whisper, paraformer, funasr_mlt, qwen3asr_fun 等）
    │   ├── tts_fun.py          # TTS 子进程入口（qwen3tts_fun）
    │   └── vad.py              # VAD 语音活动检测（已改为主进程中实现）
    │
    ├── mainwin/                # 主窗口界面与业务逻辑
    │   ├── main_win.py         # ★ MainWindow(QMainWindow) 初始化、信号绑定、线程启动
    │   ├── _actions.py         # ★ WinAction 核心控制器（检查、启动、状态更新）
    │   └── _actions_base.py    # ★ WinActionBase 基类
    │
    ├── component/              # UI 通用组件
    │   ├── progressbar.py      # 可点击进度条
    │   ├── onlyone_set_recogn.py    # 单视频模式：原始字幕编辑对话框
    │   ├── onlyone_set_recogn2.py    # 单视频模式：二次识别后的字幕编辑对话框
    │   ├── onlyone_set_role.py      # 单视频模式：说话人角色分配对话框
    │   ├── onlyone_set_editdubb.py  # 单视频模式：配音结果编辑对话框
    │   ├── clip_video.py       # 按字幕裁剪视频功能
    │   ├── realtime_stt.py     # 实时语音识别功能
    │   ├── textmatching.py     # 文本匹配与打轴功能
    │   ├── set_ass.py          # 硬字幕样式设置
    │   ├── set_cpp.py          # Whisper.cpp 路径设置
    │   ├── set_xxl.py          # Faster-Whisper-XXL 路径设置
    │   └── controlobj.py       # 控件对象管理
    │
    ├── ui/                     # PySide6 UI 定义文件
    │   ├── en.py               # ★ 主窗口 UI 布局定义
    │   ├── chatgpt.py, deepseek.py, gemini.py, ...    # 各渠道设置对话框布局
    │   ├── menu_list.py 		# 菜单定义配置文件
    │   └── dark/               # 暗色主题资源（darkstyle_rc.py, palette.py）
    │
    ├── winform/                # 各渠道设置窗口
    │   ├── __init__.py         # ★ get_win() 懒加载入口 
    │   ├── chatgpt.py, azure.py, baidu.py, ...  # 渠道设置窗口
    │
    ├── styles/                 # UI 样式与媒体资源
    │   ├── style.qss           # Qt 样式表
    │   ├── logo.png            # 启动画面 logo
    │   ├── icon.ico            # 应用图标
    │   ├── simhei.ttf          # 黑体中文字体
    │   ├── preview.png         # 设置硬字幕样式用预览图
    │   ├── no-remove.mp4       # 测试硬编码支持用轻量占位视频
    │   └── no-remove.wav       # 测试硬编码支持用轻量占位视频
    │
    ├── util/                   # 通用工具函数（18 个文件）
    │   ├── tools.py            # ★ 核心工具函数（ffmpeg 封装、字幕解析/格式化、文件操作、系统通知、模型下载）
    │   ├── gpus.py             # GPU 检测与分配
    │   ├── checkgpu.py         # GPU 检测线程（AiLoaderThread）
    │   ├── ListenVoice.py      # 声音试听功能（ListenVioce QThread）
    │   ├── req_fac.py          # HuggingFace 自定义 session 工厂
    │   ├── cn_tn.py            # 中文文本规范化
    │   ├── en_tn.py            # 英文文本规范化
    │   ├── help_down.py        # 下载工具函数
    │   ├── help_ffmpeg.py      # ffmpeg 视频编解码器检测
    │   ├── help_misc.py        # 杂项工具
    │   ├── help_role.py        # 配音角色工具
    │   ├── help_srt.py         # 字幕文件工具
    │   ├── helper_supertonic.py # Supertonic TTS 辅助
    │   ├── TestSrtTrans.py     # 翻译测试工具
    │   └── TestSTT.py          # STT 测试工具
    │
    ├── language/               # 界面多语言 JSON 文件
    │   ├── en_US.json
    │   ├── zh_CN.json
    │
    ├── prompts/                # AI 翻译提示词模板
    │   ├── srt/                # SRT 格式翻译 prompt（chatgpt.txt, deepseek.txt 等 13 个）
    │   ├── language_prompts/   # 针对各个目标语言动态插入的 语言要求提示词片段
    │   ├── text/               # 纯文本翻译 prompt
    │   └── recharge/           # LLM纠错 prompt（llm.txt）
    │
    └── voicejson/              # TTS 音色配置文件（14 个 JSON）
        ├── edge_tts.json       # Edge-TTS 各语言音色列表
        ├── azure_voice_list.json # Azure TTS 音色列表
        ├── qwen3tts.json       # Qwen3-TTS 音色
        └── ...                 # 其他渠道音色配置
```

---

## 11. సాఫ్ట్‌వేర్ స్టార్టప్ మరియు UI అమలు

### 11.1 ప్రారంభ ప్రక్రియ`sp.py` మాత్రమే ప్రవేశం. ప్రారంభ ప్రక్రియ క్రింది విధంగా ఉంది:


### 11.2 ఎగ్జిట్ మెకానిజం

వినియోగదారు మూసివేయి బటన్‌ను క్లిక్ చేసినప్పుడు:
1. సెటప్ `app_cfg.exit_soft = True`, `app_cfg.current_status = 'stop'`
2. ప్రధాన విండో వెంటనే దాచబడుతుంది (`hide()`)
3. విండో పరిమాణాన్ని `QSettings`కి సేవ్ చేయండి
4. అన్ని చైల్డ్ విండోలను దాచండి/మూసివేయండి
5. కార్మికులందరూ తమ ప్రస్తుత పనిని పూర్తి చేసి సురక్షితంగా నిష్క్రమించడానికి ~4 సెకన్లు వేచి ఉండండి
6. తాత్కాలిక డైరెక్టరీ `TEMP_ROOT`ని క్లీన్ అప్ చేయండి
7. `atexit` క్లీనప్ కాల్‌బ్యాక్ ఎగ్జిక్యూషన్ → ప్రోగ్రామ్ ముగింపు
8. ఇది రీస్టార్ట్ మోడ్‌లో ఉంటే, కొత్త ప్రాసెస్‌ని ప్రారంభించిన తర్వాత `os._exit(0)`

### 11.3 UI ఆర్కిటెక్చర్ లేయరింగ్


### 11.4 MainWindow——ప్రధాన విండో

`videotrans/mainwin/main_win.py` బాధ్యతలు:
- `setupUi()`: UI లేఅవుట్ లోడ్ చేయండి, డ్రాప్-డౌన్ జాబితాను నింపండి (అనువాద ఛానెల్, గుర్తింపు ఛానెల్, TTS ఛానెల్, భాష, ఉపశీర్షిక రకం)
- `_bind_signal()`: దాదాపు 60 నియంత్రణ ఈవెంట్‌లను `WinAction` పద్ధతికి బంధించండి
- `_start_workers(status)`: GPU గుర్తింపు పూర్తయిన తర్వాత 9 రకాల వర్కర్ బ్యాక్‌గ్రౌండ్ థ్రెడ్‌లను ప్రారంభించండి
- `open_winform(name)`: ఏకీకృత విండో ప్రారంభ ప్రవేశ ద్వారం (మొదట కాష్ చేసిన `app_cfg.child_forms`ని మళ్లీ ఉపయోగించుకోండి, లేకుంటే `winform.get_win(name).openwin()`కి కాల్ చేయండి)
- `closeEvent()`: ప్రక్రియను సురక్షితంగా మూసివేయండి (మార్క్ నిష్క్రమణ → విండోను దాచు → స్టాప్ థ్రెడ్ → తాత్కాలిక ఫైల్‌లను శుభ్రం చేయండి)
- `restart_app()`: నిర్ధారణ కోసం అడిగిన తర్వాత `closeEvent()`ని ట్రిగ్గర్ చేసి, కొత్త ప్రక్రియను ప్రారంభించండి

### 11.5 WinAction——కోర్ కంట్రోలర్

`WinAction` `WinActionBase` (రెండూ `@dataclass`) నుండి వారసత్వంగా పొందుతుంది మరియు UI మరియు బ్యాక్‌గ్రౌండ్ టాస్క్‌లను కనెక్ట్ చేసే కీ హబ్:

**WinActionBase** (`mainwin/_actions_base.py`, లైన్ 590) అందిస్తుంది:
- ఫైల్ ఎంపిక (`get_mp4()`) - సింగిల్ ఫైల్/ఫోల్డర్ మోడ్
- అవుట్‌పుట్ డైరెక్టరీ సెట్టింగ్‌లు (`get_save_dir()`)
- ఏజెంట్ కాన్ఫిగరేషన్ (`change_proxy()`, `check_proxy()`, `proxy_alert()`)
- మోడ్ స్విచింగ్ (`set_biaozhun()`, `set_tiquzimu()`) - UI మూలకాల దృశ్యమానతను నియంత్రించండి
- CUDA గుర్తింపు (`check_cuda()`, `cuda_isok()`)
- ఆడిషన్ ఫంక్షన్ (`listen_voice_fun()`) - `ListenVoice` థ్రెడ్‌ని సృష్టించండి
- అక్షర జాబితా నవీకరణ (`tts_type_change()`, `set_voice_role()`)
- మరిన్ని సెట్టింగ్‌ల ఎంపికలు కుదించబడ్డాయి (`toggle_adv()`)
- UI నియంత్రణను ప్రారంభించు/నిలిపివేయి (`disabled_widget()`, `_disabled_button()`)

**WinAction** (`mainwin/_actions.py`, లైన్ 798) అందిస్తుంది:
- `check_start()`: అన్ని UI నియంత్రణ విలువలను సేకరించండి → `cfg` నిఘంటువును రూపొందించండి → పారామీటర్ ధృవీకరణ → `create_btns()`కి కాల్ చేయండి
- `create_btns()`: ఫార్మాట్ ఇన్‌పుట్ ఫైల్ పాత్ → ప్రోగ్రెస్ బార్‌ని సృష్టించండి → సింగిల్ వీడియో స్టార్టప్ `Worker`, బ్యాచ్ స్టార్టప్ `MultVideo`
- `update_data(uuid, SignMsg)`: `SignalHub.new_message` సిగ్నల్‌ని కనెక్ట్ చేయండి → సందేశ రకం ద్వారా పంపిణీ చేయండి
- `update_status(type)`: మారండి `ing`/`stop`/`end` స్థితి, నియంత్రణ బటన్లు మరియు ప్రోగ్రెస్ బార్
- `set_process_btn_text(d)`: ప్రోగ్రెస్ బార్ టెక్స్ట్/శాతం/రంగును అప్‌డేట్ చేయండి
- `retry()`: విఫలమైన టాస్క్‌లను రీప్రాసెస్ చేయండి
- `_check_all_done()`: అన్ని పనులు పూర్తయ్యాయో లేదో తనిఖీ చేయండి

---

## 12. అసాధారణ వ్యవస్థ

`videotrans/configure/excepts.py` (లైన్ 376) లేయర్డ్ మినహాయింపులను నిర్వచిస్తుంది:


`NO_RETRY_EXCEPT` టుపుల్ తిరిగి పొందలేని మినహాయింపు రకాలను నిర్వచిస్తుంది. రీట్రీ లూప్‌లో ఈ మినహాయింపులను ఎదుర్కొన్నప్పుడు అనువాదం/డబ్బింగ్ మాడ్యూల్ వదులుతుంది.

---

## 13. కోడ్ నిర్మాణం యొక్క అవలోకనం


---


---

> **వెర్షన్**: v4.13
> **హోమ్**: https://github.com/jianchang512/pyvideotrans
> **డాక్యుమెంటేషన్**: https://pyvideotrans.com
> **BBS**: https://bbs.pyvideotrans.com