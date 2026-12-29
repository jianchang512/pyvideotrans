# డెవలపర్ గైడ్: `pyvideotrans`కి అనుకూల ఛానెల్‌లను జోడిస్తోంది

> ఈ గైడ్ **స్పీచ్-టు-టెక్స్ట్ (STT)**, **సబ్‌టైటిల్ ట్రాన్స్‌లేషన్ (ట్రాన్స్)** మరియు **టెక్స్ట్-టు-స్పీచ్ (TTS)** కోసం కస్టమ్ ప్రొవైడర్‌లతో **pyvideotrans**ని విస్తరించడానికి దశల వారీ సూచనలను అందిస్తుంది.

** STT మరియు TTS ఛానెల్‌లను జోడించమని సూచించండి; ఇప్పటికే చాలా ఉపశీర్షిక అనువాద ఛానెల్‌లు ఉన్నాయి.**

---

## విషయ సూచిక
1. [ఆర్కిటెక్చర్ ఓవర్‌వ్యూ & వర్క్‌ఫ్లో](#1-architecture-overview--workflow)
```text
[1. Register Constant & ChannelProvider]
    videotrans/{module}/_constants.py  --> Assign integer ID & declare ChannelProvider
              ↓
[2. UI & Param Configuration (if credentials needed)]
    videotrans/ui/{name}.py             --> UI widget layout
    videotrans/winform/{name}.py        --> Window controller & event handlers
    videotrans/configure/_default_params.py --> Default parameters
    videotrans/ui/menu_list.py          --> Register menu entry
              ↓
[3. Core Provider Implementation]
    videotrans/{module}/_{name}.py      --> Inherit base class and implement abstract methods
              ↓
[4. Voice Roles Definition (TTS Only)]
    videotrans/configure/constant.py OR videotrans/voicejson/{name}.json
[5. Models list ]
	videotrans/configure/constant.py 
	for example:
	DEEPSEEK_MODELS = "deepseek-flash,deepseek-v4-pro,deepseek-v4-flash"
```
2. [దశ 1: ఛానెల్ నమోదు & స్థిరాంకాలు](#2-step-1-channel-registration--constants)
3. [దశ 2: సెట్టింగ్‌ల UI & మెనూ ఇంటిగ్రేషన్ (ఐచ్ఛికం)](#3-step-2-settings-ui--menu-integration-optional)
4. [స్టెప్ 3: కోర్ ప్రొవైడర్ ఇంప్లిమెంటేషన్](#4-step-3-core-provider-implementation)
   - [3.1 ఉపశీర్షిక అనువాదం (`videotrans/translator`)](#31-subtitle-translation-videotranstranslator)
   - [3.2 స్పీచ్ రికగ్నిషన్ (`videotrans/recognition`)](#32-speech-recognition-videotransrecognition)
   - [3.3 టెక్స్ట్-టు-స్పీచ్ (`videotrans/tts`)](#33-text-to-speech-videotranstts)
5. [వాయిస్ & రోల్ మేనేజ్‌మెంట్ (TTS మాత్రమే)](#5-voice--role-management-tts-only)
6. [ఉత్తమ పద్ధతులు & హెచ్చరికలు](#6-best-practices--caveats)

---

## 1. ఆర్కిటెక్చర్ ఓవర్‌వ్యూ & వర్క్‌ఫ్లో

`pyvideotrans` మాడ్యులర్ ప్లగ్ఇన్ ఆర్కిటెక్చర్‌ని ఉపయోగిస్తుంది. ఏదైనా ఇంజిన్‌ని పొడిగించడం ప్రామాణిక 4-దశల వర్క్‌ఫ్లోను అనుసరిస్తుంది:


```python
# videotrans/{module}/_constants.py

# 1. Define incremental ID
NEWAI_API = 32

# 2. Append to ID_NAME_DICT
ID_NAME_DICT[NEWAI_API] = ChannelProvider(
    name="NewAI Channel",     # Display name in the UI dropdown
    key_name="newai_key",     # Critical required param (used for pre-execution validation)
    win="newai",              # Window name (mapped to winform/{name}.py)
    imp="._newai"             # Relative import path for the provider class
)
```
ఈ గైడ్ అంతటా, `{name}` మీ అంతర్గత ఛానెల్ ఐడెంటిఫైయర్‌ని సూచిస్తుంది (ఉదా., `newai`).

---

## 2. దశ 1: ఛానెల్ నమోదు & స్థిరాంకాలు

మాడ్యూల్ డైరెక్టరీలు:
- **స్పీచ్ రికగ్నిషన్ (STT)**: `videotrans/recognition/`
- **ఉపశీర్షిక అనువాదం**: `videotrans/translator/`
- **టెక్స్ట్-టు-స్పీచ్ (TTS)**: `videotrans/tts/`

సంబంధిత మాడ్యూల్ డైరెక్టరీ లోపల `_constants.py`ని తెరవండి:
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

### నామకరణం & నియమాలు
- **స్థిరమైన ID**: తప్పనిసరిగా పెరిగిన ప్రత్యేక పూర్ణాంకం అయి ఉండాలి (ఉదా., `NEWAI_API = 32`).- **అంతర్గత ఐడెంటిఫైయర్ (`{name}`)**: చిన్న అక్షరాలు అక్షరాలు మరియు అండర్‌స్కోర్‌లు మాత్రమే, ఆంగ్ల అక్షరంతో ప్రారంభమవుతాయి (ఉదా., `newai`).
- **ఇంప్లిమెంటేషన్ ఫైల్**: తప్పనిసరిగా అదే ఫోల్డర్‌లో ఉంచాలి మరియు `_{name}.py` (ఉదా., `_newai.py`) అని పేరు పెట్టాలి.

### `ID_NAME_DICT`తో నమోదు చేస్తోంది


> **`key_name`పై గమనిక**: ప్రాథమిక క్రెడెన్షియల్ పేరు (ఉదా., API కీ లేదా బేస్ URL) పేర్కొనండి. వినియోగదారు ఈ పరామితిని కాన్ఫిగర్ చేయకుండా ఒక పనిని అమలు చేయడానికి ప్రయత్నిస్తే, యాప్ కాల్‌ను అడ్డగించి, దాన్ని పూరించమని వినియోగదారుని ప్రాంప్ట్ చేస్తుంది.
```python
# videotrans/ui/menu_list.py
MENU_CFG_TRANS = [
    # ...
    ("newai", "NewAI Settings", None),
]
```

---

## 3. దశ 2: సెట్టింగ్‌ల UI & మెనూ ఇంటిగ్రేషన్ (ఐచ్ఛికం)

మీ ఛానెల్‌కి వినియోగదారు ఆధారాలు లేదా కాన్ఫిగరేషన్ అవసరం లేకపోతే (ఉదా., జీరో-కాన్ఫిగరేషన్ లోకల్ మోడల్), మీరు ఈ దశను దాటవేయవచ్చు.
```python
from dataclasses import dataclass
from typing import Union
from videotrans.configure.config import ROOT_DIR, params
from videotrans.translator._base import BaseTrans

@dataclass
class NewAITrans(BaseTrans):
    """
    Custom Translation Provider implementation.
    """

    def _item_task(self, data: str) -> str:
        """
        Core translation task (MUST implement).

        :param data: Input text to translate.
                     - If 'Send full SRT' is checked: `data` is a full SRT-formatted string.
                     - If unchecked / traditional mode: `data` is a multiline plain text string.
        :return: Translated text strictly matching the input structure.
        """
        api_key = params.get("newai_key")

        # Always check for cancellation/exit signals
        if self._exit():
            return ""

        # TODO: Implement your network call or inference logic
        translated_text = self._request_translate(api_key, data)
        return translated_text

    def _download(self):
        """
        Optional: Download local model weights to:
        f"{ROOT_DIR}/models/{model_name}"
        """
        pass
```

### 1. UI లేఅవుట్ మరియు ఫారమ్ కంట్రోలర్‌ను సృష్టించండి
- **UI ఫైల్**: `videotrans/ui/{name}.py`ని సృష్టించండి (QLineEdit, QPushButton వంటి UI భాగాలను నిర్వచిస్తుంది; సూచన కోసం `deepseek.py` వంటి ఇప్పటికే ఉన్న ఫైల్‌లను తనిఖీ చేయండి).
- **ఫారమ్ కంట్రోలర్**: `videotrans/winform/{name}.py`ని సృష్టించండి (కాన్ఫిగరేషన్ లోడింగ్, సేవింగ్ మరియు కనెక్టివిటీ పరీక్షలను నిర్వహిస్తుంది).

### 2. డిఫాల్ట్ పారామితులను నిర్వచించండి (ఐచ్ఛికం)
`videotrans/configure/_default_params.py`లో, `_default` లోపల డిఫాల్ట్‌లను జోడించండి:


### 3. టాప్ మెనూ బార్‌కి జోడించండి
తగిన మెను జాబితా క్రింద మీ ఛానెల్‌ని `videotrans/ui/menu_list.py`కి జోడించండి:
- అనువాదం: `MENU_CFG_TRANS`
- TTS: `MENU_CFG_TTS`
- STT: `MENU_CFG_STT`

ప్రతి మెను ఐటెమ్ 3-ఎలిమెంట్ టుపుల్: `("{name}", "Display Title", None)` (`None`ని 3వ మూలకం వలె దాటడం క్లిక్‌లను స్వయంచాలకంగా `videotrans/winform/{name}.py`కి రూట్ చేస్తుంది):


```python
from dataclasses import dataclass
from typing import List, Union
from videotrans.configure.config import ROOT_DIR, params
from videotrans.recognition._base import BaseRecogn
from videotrans.util.tools import SrtItem

@dataclass
class NewAIRecogn(BaseRecogn):
    """
    Custom STT Provider implementation.
    """

    def _exec(self) -> Union[List[SrtItem], None]:
        """
        Core transcription logic (MUST implement).
        :return: List of SrtItem containing transcribed text, or None if aborted/failed.
        """
        if self._exit():
            return None

        # self.cut_audio() splits audio using VAD (Voice Activity Detection)
        # raws: List[SrtItem], each item contains 'filename' (path to chunk), 'start_time', 'end_time', etc.
        raws: List[SrtItem] = self.cut_audio()

        for it in raws:
            if self._exit():
                return None

            audio_file = it["filename"]
            it["text"] = self._transcribe_audio_chunk(audio_file)

        return raws

    def _download(self):
        """Download model files to {ROOT_DIR}/models if applicable."""
        pass

    def _transcribe_audio_chunk(self, audio_path: str) -> str:
        # TODO: Implement chunk transcription
        return ""
```
---

## 4. దశ 3: కోర్ ప్రొవైడర్ అమలు### 3.1 ఉపశీర్షిక అనువాదం (`videotrans/translator`)

ఫైల్‌ని సృష్టించండి: `videotrans/translator/_{name}.py`.
- **ప్రస్తావనలు**: OpenAI-అనుకూల APIలు `_deepseek.py`ని ప్రతిబింబించగలవు; ప్రామాణిక REST APIలు `_google.py`ని ప్రతిబింబించగలవు; స్థానిక ఆఫ్‌లైన్ మోడల్‌లు `_hymt2.py`ని ప్రతిబింబిస్తాయి.


---

### 3.2 స్పీచ్ రికగ్నిషన్ (`videotrans/recognition`)

ఫైల్‌ని సృష్టించండి: `videotrans/recognition/_{name}.py`.
- **సూచనలు**: క్లౌడ్ API గుర్తింపు `_openrouter.py`ని ప్రతిబింబిస్తుంది; తేలికపాటి స్థానిక నమూనాలు `_fireredasr.py` ప్రతిబింబించగలవు; రిసోర్స్-ఇంటెన్సివ్/పైటార్చ్ మోడల్‌లు `_whisper.py`ని ప్రతిబింబిస్తాయి.


---

### 3.3 టెక్స్ట్-టు-స్పీచ్ (`videotrans/tts`)

> **కీలకమైన ఆడియో స్టాండర్డైజేషన్ అవసరం**:
> ప్రతి ఆడియో భాగాన్ని సింథసైజ్ చేసిన తర్వాత, **మీరు తప్పనిసరిగా రూపొందించిన ఆడియోను `48000 Hz, Stereo (2 channels), pcm_s16le` ఫార్మాట్‌లోకి మార్చాలి**. ఇది సరైన ఆడియో అమరిక మరియు వీడియో కుట్టుకు హామీ ఇస్తుంది.
> 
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
        self.speed = self.get_speed()  # Retrieves speed multiplier set in UI

    def _run(self, data_item: Union[Dict, List, None], idx: int = -1) -> Union[str, None]:
        """
        Synthesizes a single subtitle segment.

        :param data_item: Dictionary containing:
                          {
                              "filename": "/path/to/target.wav",  # Expected output path
                              "role": "voice_role_id",            # Voice identity selected in UI
                              "text": "Text to synthesize"        # Text content
                          }
        :param idx: Segment index.
        :return: Absolute path to the generated .wav file, or None on failure.
        """
        if self._exit():
            return None

        target_file = data_item["filename"]
        role = data_item["role"]
        text = data_item["text"]

        # 1. Synthesize audio to a temporary file
        temp_audio = self._call_tts_api(text=text, role=role)

        # 2. Standardize audio to 48kHz / 16-bit / 2ch PCM WAV
        self.convert_to_wav(temp_audio, target_file)

        return target_file

    def _download(self):
        pass
```
> అంతర్నిర్మిత సహాయక పద్ధతిని నేరుగా ఉపయోగించండి:
> ```పైథాన్
> self.convert_to_wav(raw_synthesized_file, data_item["filename"])
> ```

ఫైల్‌ని సృష్టించండి: `videotrans/tts/_{name}.py`. **నమూనా A** (API) లేదా **నమూనా B** (లోకల్ ఇంజిన్):

#### నమూనా A: క్లౌడ్ API / స్ట్రీమింగ్ ఏకకాల అభ్యర్థనలు (`_run` అమలు చేయండి)
ప్రస్తావనలు: `_openrouter.py`, `_xiaomi.py`.


#### నమూనా B: స్థానిక బ్యాచ్ అనుమితి నమూనాలు (`_exec` అమలు)
ప్రస్తావనలు: `_omnivoice.py`, `_zipvoice.py`.


---

## 5. వాయిస్ & రోల్ మేనేజ్‌మెంట్ (TTS మాత్రమే)
```python
from dataclasses import dataclass
from videotrans.configure.config import ROOT_DIR
from videotrans.tts._base import BaseTTS

@dataclass
class NewAILocalTTS(BaseTTS):

    def _exec(self):
        """
        Batch processing method for local models.
        The queue of items to synthesize is available in `self.queue_tts`.
        """
        for item in self.queue_tts:
            if self._exit():
                break

            target_file = item["filename"]
            role = item["role"]
            text = item["text"]

            # Perform model inference
            raw_output = self.infer_audio(text, role)
            
            # Standardize output
            self.convert_to_wav(raw_output, target_file)

    def _download(self):
        # Download model weights to {ROOT_DIR}/models
        pass
```

`pyvideotrans` వాయిస్ రోల్ డ్రాప్‌డౌన్ మెనులను నింపడానికి రెండు వ్యూహాలకు మద్దతు ఇస్తుంది:

### వ్యూహం 1: సార్వత్రిక పాత్రలు (భాష-స్వతంత్రం)
లక్ష్య భాష ద్వారా వాయిస్ పాత్రలు మారకపోతే:1. `videotrans/configure/constant.py`లో కామాతో వేరు చేయబడిన పాత్ర IDలను నిర్వచించండి:
2. `role_menu()` లోపల `videotrans/util/help_role.py`లో ఈ జాబితాను తిరిగి ఇవ్వండి.

> **ఉత్తమ అభ్యాసం**: అనవసరమైన శోధన పట్టికలను నివారించడానికి వివరణాత్మక సహజ భాషా మారుపేర్లకు బదులుగా బ్యాకెండ్ ఇంజిన్ (ఉదా. `en-US-JennyNeural`) ఆశించిన ** ఖచ్చితమైన సౌండ్ ID**ని ఉపయోగించండి.

### వ్యూహం 2: భాషపై ఆధారపడిన పాత్రలు
ప్రతి భాషలో అందుబాటులో ఉన్న నిర్దిష్ట స్వరాలను కలిగి ఉంటే:
1. JSON ఫైల్‌ను సృష్టించండి: `videotrans/voicejson/{name}.json`.
2. వాయిస్ IDల జాబితాలకు ప్రామాణిక భాషా కోడ్‌లను (`EDGE_LANGUANGES_CODE`లో `videotrans/configure/_languages_dict.py`లో నిర్వచించబడింది) మ్యాప్ చేయండి:


   ```python
   # videotrans/configure/constant.py
   NEWAITTS_ROLES = "alloy,ash,echo,fable,onyx,nova"
   ```
---

## 6. ఉత్తమ పద్ధతులు & హెచ్చరికలు

```json
{
  "zh-cn": ["voice_zh_1", "voice_zh_2"],
  "en": ["voice_en_1", "voice_en_2"],
  "ja": ["voice_ja_1"]
}
```
1. **ఎగ్జిట్ సిగ్నల్స్ కోసం తరచుగా తనిఖీ చేయండి**:
   లూప్‌లు మరియు దీర్ఘకాలిక HTTP/అనుమితి చక్రాలలో, క్రమానుగతంగా `if self._exit(): return`ని మూల్యాంకనం చేయండి. వినియోగదారు UIలో **ఆపు** బటన్‌ను క్లిక్ చేసినప్పుడు ఇది ప్రతిస్పందనను నిర్ధారిస్తుంది.
2. **హెవీ వెయిట్ స్థానిక నమూనాలు**:
   ప్రధాన GUI థ్రెడ్/ప్రాసెస్‌లో నేరుగా **వద్దు** పెద్ద PyTorch మోడల్‌లను (ఉదా., విస్పర్ లార్జ్, F5-TTS, OmniVoice) లోడ్ చేయవద్దు. UI ఫ్రీజింగ్ మరియు CUDA మెమరీ లీక్‌లను నిరోధించడానికి `multiprocessing` లేదా `subprocess`ని ఉపయోగించి `_whisper.py`లోని నమూనాను అనుసరించండి.
3. **మోడల్ నిల్వ స్థానం**:
   ఎల్లప్పుడూ డౌన్‌లోడ్ చేయబడిన చెక్‌పోస్టులను `f"{ROOT_DIR}/models/{model_name}"` లోపల ఉంచండి. ప్రస్తుత వర్కింగ్ డైరెక్టరీకి సంబంధించి ఎప్పుడూ ఏకపక్ష మార్గాలను సృష్టించవద్దు.
4. ** స్థితిస్థాపక డౌన్‌లోడ్‌లు**:
   `_download()`లో, అస్థిరమైన నెట్‌వర్క్ పరిసరాలను సునాయాసంగా నిర్వహించడానికి సమయం ముగిసే సమయాలతో పునఃప్రయత్న లాజిక్‌ను అమలు చేయండి మరియు సామర్థ్యాలను పునఃప్రారంభించండి.
5. ** LLM అనువాదాలలో ఉపశీర్షిక సమగ్రత**:"పూర్తి SRTని పంపు" ప్రారంభించబడి అనువాదాలను అన్వయించేటప్పుడు, కొనసాగే ముందు లైన్ కౌంట్ మరియు SRT నిర్మాణం అసలైన ఇన్‌పుట్‌తో సరిపోలుతున్నాయని ధృవీకరించండి. తప్పుగా ఉన్న ప్రతిస్పందనలను రక్షణాత్మకంగా నిర్వహించండి.