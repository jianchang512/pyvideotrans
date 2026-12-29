#pyvideotrans ఛానెల్ విస్తరణ ద్వితీయ అభివృద్ధి గైడ్

> ఈ గైడ్ `pyvideotrans` యొక్క పునర్నిర్మించిన ప్లగ్-ఇన్ ఛానెల్ ఆర్కిటెక్చర్‌కు వర్తిస్తుంది. డెవలపర్‌లు బేస్ క్లాస్‌ను వారసత్వంగా పొందడం మరియు సంబంధిత రిజిస్ట్రేషన్‌ను పూర్తి చేయడం ద్వారా సాఫ్ట్‌వేర్ కోసం అనుకూలీకరించిన **స్పీచ్ రికగ్నిషన్ (STT)**, **సబ్‌టైటిల్ ట్రాన్స్‌లేషన్ (ట్రాన్స్)** లేదా **టెక్స్ట్ డబ్బింగ్ (TTS)** ఛానెల్‌లను త్వరగా యాక్సెస్ చేయవచ్చు.

**STT మరియు TTS ఛానెల్‌లను జోడించమని సిఫార్సు చేయబడింది, చాలా ఎక్కువ ఉపశీర్షిక అనువాద ఛానెల్‌లు ఉన్నాయి**

---

## డైరెక్టరీ
1. [పనోరమా డెవలప్‌మెంట్ ప్రాసెస్](#一全景开发流程)
```text
[1. 常量定义与注册] 
    videotrans/{module}/_constants.py  --> 分配 ID、声明 ChannelProvider
              ↓
[2. UI 与参数配置 (需配置项时)]
    videotrans/ui/{name}.py             --> 界面布局 (UI)
    videotrans/winform/{name}.py        --> 业务交互控制 (WinForm)
    videotrans/configure/_default_params.py --> 注入默认参数
    videotrans/ui/menu_list.py          --> 挂载到顶部设置菜单
              ↓
[3. 核心业务实现]
    videotrans/{module}/_{name}.py      --> 继承 Base 类，实现对应抽象方法
              ↓
[4. 角色配置 (仅 TTS 需要)]
    videotrans/configure/constant.py 或 videotrans/voicejson/{name}.json

[5. 默认可用模型列表 (如果多个文本生成模型、ASR模型等)]
	videotrans/configure/constant.py 中，定义常量，以英文逗号分隔，如
	DEEPSEEK_MODELS = "deepseek-flash,deepseek-v4-pro,deepseek-v4-flash"
```
2. [దశ 1: ఛానెల్ స్థిరాంకాలను నిర్వచించండి మరియు నమోదు చేయండి](#步骤一定义与注册渠道常量)
3. [దశ 2: కాన్ఫిగరేషన్ విండో మరియు మెను ఇంటిగ్రేషన్ (ఐచ్ఛికం)](#步骤二配置窗口与菜单集成可选)
4. [స్టెప్ 3: ఛానెల్ యొక్క కోర్ లాజిక్‌ను అమలు చేయండి](#步骤三实现渠道核心逻辑)
   - [3.1 ఉపశీర్షిక అనువాద ఛానెల్ (అనువాదకుడు)](#31-字幕翻译渠道-videotranstranslator)
   - [3.2 స్పీచ్ రికగ్నిషన్ ఛానల్ (STT/రికగ్నిషన్)](#32-语音识别渠道-videotransrecognition)
   - [3.3 టెక్స్ట్ డబ్బింగ్ ఛానల్ (TTS)](#33-文字配音渠道-videotranstts)
5. [TTS రోల్ లిస్ట్ ఎక్స్‌టెన్షన్ స్పెసిఫికేషన్](#五tts-角色清单扩展规范)
6. [అభివృద్ధి ఎగవేత ఆపదలు మరియు ఉత్తమ పద్ధతులు] (#六开发避坑与最佳实践)
7. [అనుబంధం: సంస్కరణ నవీకరణ సూచన](#附录版本更新参考)

---

## 1. పనోరమిక్ అభివృద్ధి ప్రక్రియ

కొత్త ఛానెల్‌ని యాక్సెస్ చేయడానికి ప్రామాణిక క్లోజ్డ్ లూప్ (`newai` వంటి అంతర్గత గుర్తింపు పేరు `{name}`ని ఉదాహరణగా తీసుకుంటే) క్రింది విధంగా ఉంది:


```python
# videotrans/{module}/_constants.py

# 1. 新增递增常量
NEWAI_API = 32

# 2. 在 ID_NAME_DICT 字典末尾注册
ID_NAME_DICT[NEWAI_API] = ChannelProvider(
    name="NewAI 渠道",         # 界面下拉列表显示的名称
    key_name="newai_key",       # 关键必填校验参数（用于校验是否已填写配置）
    win="newai",                # 对应的配置窗口名（与 winform/{name}.py 对应）
    imp="._newai"               # 动态导入的实现文件路径（相对于当前包）
)
```
---

## దశ 1: ఛానెల్ స్థిరాంకాలను నిర్వచించండి మరియు నమోదు చేయండి

సంబంధిత మాడ్యూల్ డైరెక్టరీ:
- వాయిస్ గుర్తింపు: `videotrans/recognition/`
- ఉపశీర్షిక అనువాదం: `videotrans/translator/`
- టెక్స్ట్ డబ్బింగ్: `videotrans/tts/`

సంబంధిత డైరెక్టరీలో **`_constants.py`**ని తెరవండి:

```python
# videotrans/configure/_default_params.py
    "deepseek": {
        "deepseek_key": "", 
        "deepseek_thinking": False, 
        "deepseek_model": DEEPSEEK_MODELS.split(',')[0],
        "deepseek_max_token": 16384
    },
	# videotrans/configure/constant.py 
	# DEEPSEEK_MODELS = "deepseek-flash,deepseek-v4-pro,deepseek-v4-flash"
```
### 1. నియమ పరిమితులు
- **ప్రత్యేక ID**: పెరుగుతున్న విలువతో స్థిరమైన జాబితా చివరిలో కొత్త స్థిరాంకాన్ని జోడించండి (ఉదా. `NEWAI_API = 32`).
- **మాడ్యూల్ కోడ్ `{name}`**: తప్పనిసరిగా **ఇంగ్లీష్ అక్షరాలు**తో ప్రారంభం కావాలి మరియు **చిన్న ఆంగ్ల అక్షరాలు, సంఖ్యలు మరియు అండర్‌స్కోర్‌లను మాత్రమే కలిగి ఉంటుంది** (ఉదాహరణకు, `newai`).
- **ఇంప్లిమెంటేషన్ ఫైల్**: అదే స్థాయి డైరెక్టరీలో కొత్త `_{name}.py` (ఉదాహరణకు, `_newai.py`)ని సృష్టించండి.

### 2. `ID_NAME_DICT`కి నమోదు చేయండి


```python
# videotrans/ui/menu_list.py
MENU_CFG_TRANS = [
    # ...
    ("newai", "NewAI 设置", None),
]
```
> **`key_name` గమనిక**: ఈ ఛానెల్ API కీ, టోకెన్ లేదా బేస్ URL మొదలైనవాటిని కాన్ఫిగర్ చేయాలంటే, కోర్ అవసరమైన అంశాల పేరును పూరించండి. వినియోగదారు ఇంటర్‌ఫేస్‌లో ఐటెమ్‌ను పూరించకుండా నేరుగా కాల్ చేసినప్పుడు, సిస్టమ్ దానిని అడ్డగిస్తుంది మరియు స్వయంచాలకంగా హెచ్చరికను పాప్ అప్ చేస్తుంది.

---

## దశ 2: కాన్ఫిగరేషన్ విండో మరియు మెనుని ఏకీకృతం చేయండి (ఐచ్ఛికం)

కొత్త ఛానెల్‌కు వినియోగదారులు API/మోడల్ పారామితులను (జీరో-కాన్ఫిగరేషన్ లోకల్ మోడల్‌లు వంటివి) కాన్ఫిగర్ చేయాల్సిన అవసరం లేకుంటే, ఈ దశను నేరుగా దాటవేయవచ్చు.
```python
from dataclasses import dataclass
from typing import Union
from videotrans.configure.config import ROOT_DIR, params
from videotrans.translator._base import BaseTrans

@dataclass
class NewAITrans(BaseTrans):
    """
    NewAI 翻译渠道实现
    """

    def _item_task(self, data: str) -> str:
        """
        核心翻译执行函数（必须实现）
        
        :param data: 待翻译文本内容
                     - 若勾选"发送完整字幕(Send full SRT)"：data 为标准 SRT 格式的多行纯文本字符串
                     - 若未勾选/传统渠道：data 为以换行分隔的多行文本字符串
        :return: 翻译后的文本字符串（格式需与输入保持严格对齐）
        """
        api_key = params.get("newai_key")
        
        # 退出信号检测
        if self._exit():
            return ""
        
        # TODO: 发起 HTTP 请求进行翻译
        translated_text = self._request_translate(api_key, data)
        return translated_text

    def _download(self):
        """
        模型下载函数（本地模型渠道必选，API 渠道可 pass）
        模型统一存放路径规范：f"{ROOT_DIR}/models/{model_name}"
        """
        pass
```

### 1. UI లేఅవుట్ మరియు కంట్రోలర్‌ను జోడించండి
- **UI ఇంటర్‌ఫేస్**: కొత్త `videotrans/ui/{name}.py`ని సృష్టించండి (ఇన్‌పుట్ బాక్స్‌లను నిర్వచించండి, బటన్‌లు మరియు ఇతర భాగాలను సేవ్ చేయండి, కాపీ చేయడానికి మరియు సవరించడానికి `deepseek.py` వంటి అదే డైరెక్టరీలో ఇప్పటికే ఉన్న ఫైల్‌లను సూచించమని సిఫార్సు చేయబడింది).
- **విండో కంట్రోలర్**: కొత్త `videotrans/winform/{name}.py` (ప్రాసెసింగ్ పారామితి ఎకో, డేటా సేవింగ్, కనెక్షన్ టెస్ట్ మరియు ఇతర లాజిక్) సృష్టించండి.

### 2. డిఫాల్ట్ కాన్ఫిగరేషన్ పారామితులను ఇంజెక్ట్ చేయండి (ఐచ్ఛికం)
`videotrans/configure/_default_params.py` యొక్క `_default` నిఘంటువులో డిఫాల్ట్ పారామితులను జోడించు:

### 3. సాఫ్ట్‌వేర్ మెను బార్‌కు మౌంట్ చేయండి
`videotrans/ui/menu_list.py`ని తెరిచి, మాడ్యూల్ రకం ప్రకారం సంబంధిత జాబితాకు జోడించు:
- అనువాద ఛానెల్: `MENU_CFG_TRANS`కి జోడించబడింది
- డబ్బింగ్ ఛానెల్: `MENU_CFG_TTS`కి జోడించబడింది
- గుర్తింపు ఛానెల్: `MENU_CFG_STT`కి జోడించబడింది

మెను నిర్మాణం మూడు రెట్లు: `("{name}", "菜单显示文本", None)` (మూడవ పరామితి `None` అయినప్పుడు, సిస్టమ్ స్వయంచాలకంగా పరిష్కరించబడుతుంది మరియు `videotrans/winform/{name}.py`ని తెరుస్తుంది):


---## దశ 3: ఛానెల్ యొక్క ప్రధాన లాజిక్‌ను అమలు చేయండి
```python
from dataclasses import dataclass
from typing import List, Union
from videotrans.configure.config import ROOT_DIR, params
from videotrans.recognition._base import BaseRecogn
from videotrans.util.tools import SrtItem

@dataclass
class NewAIRecogn(BaseRecogn):
    """
    NewAI 语音识别渠道实现
    """

    def _exec(self) -> Union[List[SrtItem], None]:
        """
        核心识别逻辑（必须实现）
        :return: 填充好识别文本的 SrtItem 列表，或者在异常/退出时返回 None
        """
        if self._exit():
            return None

        # self.cut_audio() 会基于 VAD 算法自动完成音频切片
        # raws: List[SrtItem]，每个元素包含 'filename'(切片音频绝对路径)、'start_time'、'end_time' 等字段
        raws: List[SrtItem] = self.cut_audio()
        
        for it in raws:
            if self._exit():
                return None
            
            # 调用识别逻辑填充文本
            audio_file = it["filename"]
            it["text"] = self._transcribe_file(audio_file)

        return raws

    def _download(self):
        """若需要本地模型，下载至 {ROOT_DIR}/models 目录"""
        pass

    def _transcribe_file(self, audio_path: str) -> str:
        # TODO: 实际单段音频识别逻辑
        return ""
```

### 3.1 ఉపశీర్షిక అనువాద ఛానెల్ (`videotrans/translator/`)

కొత్త ఫైల్: `videotrans/translator/_{name}.py`.
- సూచన ఉదాహరణలు: OpenAI-అనుకూల ఫార్మాట్‌ల కోసం, దయచేసి `_deepseek.py`ని చూడండి; స్వీయ-నిర్మిత APIలు లేదా సాంప్రదాయ HTTP కోసం, దయచేసి `_google.py`ని చూడండి; స్థానిక నమూనాల కోసం, దయచేసి `_hymt2.py`ని చూడండి.


---

### 3.2 స్పీచ్ రికగ్నిషన్ ఛానల్ (`videotrans/recognition/`)

కొత్త ఫైల్: `videotrans/recognition/_{name}.py`.
- సూచన ఉదాహరణలు: API గుర్తింపు సూచన `_openrouter.py`; తేలికైన స్థానిక మోడల్ సూచన `_fireredasr.py`; బహుళ-ప్రక్రియ/వీడియో మెమరీ హెవీవెయిట్ మోడల్ సూచన `_whisper.py`.


---

### 3.3 టెక్స్ట్ డబ్బింగ్ ఛానెల్ (`videotrans/tts/`)

> ప్రతి ఉపశీర్షిక డబ్బింగ్ పూర్తయిన తర్వాత, డబ్బింగ్ ఆడియో ఫైల్ తప్పనిసరిగా 48000 నమూనా రేటు, డ్యూయల్ ఛానెల్, pcm_s16le ఫార్మాట్‌లోకి రీఫార్మాట్ చేయబడాలి, తదుపరి అమరిక మరియు కనెక్షన్ ప్రాసెసింగ్‌ను సులభతరం చేయడానికి మరియు అస్థిరమైన డేటా ఫార్మాట్‌ల వల్ల కలిగే వివిధ లోపాలను నివారించడానికి.
>
> ఈ పద్ధతిని నేరుగా `self.convert_to_wav(配音后的音频文件, data_item['filename'])` అని పిలవవచ్చు


```python
from dataclasses import dataclass
from typing import Dict, List, Union
from videotrans.configure.config import ROOT_DIR, params
from videotrans.tts._base import BaseTTS

@dataclass
class NewAITTS(BaseTTS):

    def __post_init__(self):
        super().__post_init__()
        self.api_key = params.get("newai_key")
        self.speed = self.get_speed()  # 获取用户在界面设定的语速

    def _run(self, data_item: Union[Dict, List, None], idx: int = -1) -> Union[str, None]:
        """
        单条字幕配音处理
        
        :param data_item: 单条字幕元数据字典
                          {
                              "filename": "/path/to/target.wav",  # 输出音频的目标绝对路径
                              "role": "RoleName",                 # 界面选中的声音角色
                              "text": "待合成的文本内容"            # 配音文字
                          }
        :param idx: 当前字幕下标索引
        :return: 成功返回生成文件绝对路径，失败返回 None
        """
        if self._exit():
            return None

        out_path = data_item["filename"]
        role = data_item["role"]
        text = data_item["text"]

        # TODO: 发送 TTS 请求并写入 out_path
        self._generate_voice(text, role, out_path)
        return out_path

    def _download(self):
        pass
```

కొత్త ఫైల్: `videotrans/tts/_{name}.py`.
ఆపరేటింగ్ మెకానిజం ప్రకారం డబ్బింగ్ రెండు వర్గాలుగా విభజించబడింది మరియు వివిధ ప్రధాన విధులను అమలు చేస్తుంది:

#### మెకానిజం A: API-ఆధారిత నెట్‌వర్క్ స్ట్రీమింగ్/ఏకకాలిక అభ్యర్థనలు (తప్పక `_run` అమలు చేయాలి)
సూచన ఉదాహరణలు: `_openrouter.py`, `_xiaomi.py`.


#### మెకానిజం B: స్థానిక బరువుల ఆధారంగా స్థానిక నమూనా (తప్పక `_exec` అమలు చేయాలి)
సూచన ఉదాహరణలు: `_omnivoice.py`, `_zipvoice.py`.


---

## 5. TTS పాత్ర జాబితా విస్తరణ లక్షణాలు

సాఫ్ట్‌వేర్ డ్రాప్-డౌన్ బాక్స్‌లోని పాత్ర జాబితా క్రింది రెండు డైమెన్షన్ కాన్ఫిగరేషన్‌లకు మద్దతు ఇస్తుంది:
```python
from dataclasses import dataclass
from videotrans.configure.config import ROOT_DIR
from videotrans.tts._base import BaseTTS

@dataclass
class NewAILocalTTS(BaseTTS):

    def _exec(self):
        """
        批量/队列式本地推理任务
        所有待配音的任务队列统一存储在 self.queue_tts 中
        """
        for item in self.queue_tts:
            if self._exit():
                break
            
            out_path = item["filename"]
            role = item["role"]
            text = item["text"]
            
            # TODO: 模型批处理推理
            self.model_infer(text, role, out_path)

    def _download(self):
        # 下载权重到 {ROOT_DIR}/models
        pass
```

### 1. గ్లోబల్ పాత్ర (మూల భాష/లక్ష్య భాషతో పాత్ర మారదు)
`videotrans/configure/constant.py`లో కామాతో వేరు చేయబడిన రోల్ స్ట్రింగ్‌ను ప్రకటించి, దానిని `videotrans/util/help_role.py` యొక్క `role_menu()` ఫంక్షన్‌లో తిరిగి ఇవ్వండి:


> **డిజైన్ ప్రిన్సిపల్**: పాత్ర పేరు నేరుగా ఛానెల్ ఇంటర్‌ఫేస్ (`zh-CN-YunxiNeural` వంటివి) ద్వారా స్వీకరించబడిన **వాయిస్ ID**ని ఉపయోగించాలని సిఫార్సు చేయబడింది. ఇంటర్‌ఫేస్‌లో సహజ భాషా మారుపేర్లను ప్రదర్శించడం మానుకోండి మరియు నిర్వహణ సంక్లిష్టతను తగ్గించడానికి వాటిని మళ్లీ మ్యాపింగ్ చేయండి.

### 2. బహుళ భాషా అక్షరాలు (అక్షరాల జాబితా భాష మారడంపై ఆధారపడి ఉంటుంది)
వివిధ భాషల టింబ్రేలు ఒకదానికొకటి అనుకూలంగా లేని పరిస్థితులకు అనుకూలం:
1. `videotrans/voicejson/` డైరెక్టరీలో కొత్త `{name}.json` (ఉదాహరణకు, `newai.json`)ని సృష్టించండి.
2. `videotrans/configure/_languages_dict.py`లో `EDGE_LANGUANGES_CODE` అంతర్జాతీయ ప్రామాణిక భాషా కోడ్‌ని చూడండి:


---
```python
# videotrans/configure/constant.py
NEWAITTS_ROLES = "voice_a,voice_b,voice_c"
```

## 6. డెవలప్‌మెంట్ పిట్‌ఫాల్ ఎగవేత మరియు ఉత్తమ పద్ధతులు

1. ** ప్రతిస్పందన నుండి నిష్క్రమించు**:
```json
{
  "zh-cn": ["xiaoxiao", "yunxi"],
  "en": ["jenny", "guy"],
  "ja": ["nanami", "keita"]
}
```
   దీర్ఘకాలం నడుస్తున్న లూప్‌లు లేదా నెట్‌వర్క్ అభ్యర్థనలలో, `if self._exit(): return` తనిఖీలు తరచుగా విడదీయబడాలి, లేకుంటే వినియోగదారు ప్రధాన ఇంటర్‌ఫేస్‌పై "ఆపు" క్లిక్ చేసినప్పుడు పనిని ముగించడం సాధ్యం కాదు.
2. **భారీ స్థానిక మోడల్ ఐసోలేషన్**:
   పెద్ద గ్రాఫిక్స్ మెమరీ ఓవర్‌హెడ్ లేదా PyTorch/C++ బైండింగ్‌లను కలిగి ఉన్న స్థానిక నమూనాలు (Qwen3-TTS, F5-TTS, OmniVoice వంటివి) ప్రధాన ప్రక్రియలో నేరుగా లోడ్ చేయకుండా ఖచ్చితంగా నిషేధించబడ్డాయి. దయచేసి ప్రధాన ఇంటర్‌ఫేస్ వెనుకబడి లేదా వీడియో మెమరీ లీకేజీని నిరోధించడానికి స్వతంత్ర ఉప-ప్రాసెస్ (`multiprocessing` / `subprocess`)ని ఉపయోగించడానికి `_whisper.py`ని చూడండి.
3. **స్థానిక మోడల్ పాత్ స్పెసిఫికేషన్**:
   డౌన్‌లోడ్ బరువు తప్పనిసరిగా `{ROOT_DIR}/models/{model_name}` డైరెక్టరీకి పరిమితం చేయబడాలి మరియు ప్రస్తుత వర్కింగ్ డైరెక్టరీలో నేరుగా సంబంధిత మార్గాన్ని సృష్టించడం నిషేధించబడింది.
4. ** డౌన్‌లోడ్ ఆటోమేటిక్ రీట్రీ మెకానిజం**:
   బలహీనమైన నెట్‌వర్క్ పరిసరాలలో అప్పుడప్పుడు నెట్‌వర్క్ గడువు ముగియడం వల్ల ఏర్పడే ప్రాసెస్ అంతరాయాన్ని నివారించడానికి మోడల్ డౌన్‌లోడ్‌ల కోసం పునఃప్రయత్నం మరియు బ్రేక్‌పాయింట్ రెస్యూమింగ్ లాజిక్‌ను అమలు చేయాలని సిఫార్సు చేయబడింది.
5. **SRT నిర్మాణం మరియు అమరిక ప్రమాదాలు**:అనువాద ఛానెల్‌లో "పూర్తి ఉపశీర్షికలను పంపు" మోడ్‌ని తనిఖీ చేసినప్పుడు, LLM అప్పుడప్పుడు లైన్ బ్రేక్‌లను నాశనం చేస్తుంది లేదా టైమ్‌స్టాంప్ గుర్తులను కోల్పోతుంది. వ్రాయడానికి ముందు తిరిగి వచ్చిన పంక్తుల సంఖ్య చట్టబద్ధత కోసం తనిఖీ చేయాలి. ఫార్మాట్ దెబ్బతిన్నప్పుడు, అది అధోకరణం చెందాలి లేదా దోష సందేశం నివేదించబడుతుంది.

---