import json
import logging,time
import platform
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Union, Dict, Any

import requests
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_not_exception_type, before_log, after_log

from videotrans.configure import config
from videotrans.configure._i18n import tr
from videotrans.configure._paths import ROOT_DIR
from videotrans.configure.config import params,settings,logger
from videotrans.configure.constants import AUDIOCPP_ASR_MODELS,AUDIOCPP_VAD_URL,AUDIOCPP_RETURN_TIMESTAMP,IS_MAC_INTEL
from videotrans.configure.excepts import SpeechToTextError
from videotrans.process._stt_utils import resegment,resegment_for_clone
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem
from videotrans.util.gpus import cpp_device
from videotrans.util.help_audiocpp import activate_audiocpp_server, exec_audiocpp
from videotrans.util.help_down import down_file_from_hf
from videotrans.util.help_audiocpp import download_audiocpp_check


@dataclass(repr=False)
class AudiocppRecogn(BaseRecogn):
    gguf_obj: Dict[str, Any] = field(default_factory=dict, repr=False)
    def __post_init__(self):
        super().__post_init__()
        self.gguf_obj = AUDIOCPP_ASR_MODELS.get(self.model_name)


    def _download(self):
        self.signal(text=f'Checking audio.cpp cli exists ')
        download_audiocpp_check(callback=self._process_callback)

        if not self.gguf_obj or not self.gguf_obj.get('file') or not self.gguf_obj.get('url'):
            raise RuntimeError(f'No {self.model_name} in Audio.cpp\n{self.gguf_obj}')


        gguf_file = f"{ROOT_DIR}/models/{self.gguf_obj.get('file')}"

        if Path(gguf_file).exists(): return True
        model_url = self.gguf_obj.get('url', '')
        down_file_from_hf(
            Path(gguf_file).parent.as_posix(),
            [model_url],
            self._process_callback)
        return True

    def _exec(self) -> Union[List[SrtItem], None]:
        if self._exit(): return
        self.signal(text=f"start speech to srt:{self.model_name}")
        langcode=None
        if self.detect_language !='auto' and self.gguf_obj.get('allow_language_tag'):
            langcode = self.detect_language.split('-')[0].lower()
        # 原生返回字级时间戳的直接 cli 执行
        if self.model_name in AUDIOCPP_RETURN_TIMESTAMP:
            return self._words_timestamp(langcode)

        raws = self.cut_audio()

        activate_audiocpp_server(self)
        err=''
        ok_nums=0
        for i, it in enumerate(raws):
            payload={
                "model":self.model_name,
                "audio":it['filename']
            }
            if langcode:
                payload['language']=langcode
            try:
                self.signal(text=f"starting {i+1}/{len(raws)}...")
                text=self._api(payload)
                if self.model_name=='moss_transcribe_diarize':
                    text=re.sub(r'\[[a-zA-Z0-9_.-]+?]','',text,flags=re.I)
            except Exception as e:
                err=str(e)
                continue

            raws[i]['text'] =text
            self.signal(text=f"{text}\n", type='subtitle')
            ok_nums+=1
        if ok_nums<1:
            raise SpeechToTextError(err)
        return raws

    def _api(self,payload):
        response = requests.post(f'{config.AUDIO_SERVER_CFG.api_endpoint}/v1/audio/transcriptions', headers={
            "content-type": "application/json",
        }, json=payload)
        if response.status_code!=200:
            try:
                msg=response.json().get("error",{}).get("message",response.text)
                raise RuntimeError(f'{msg}\n' + (tr('Insufficient permissions') if "Access is denied" in msg else ""))
            except json.JSONDecodeError:
                raise RuntimeError(response.text)
        return response.json()['text']


    def _words_timestamp(self,langcode):
        all_logs = []
        log_file_path = f"{self.cache_folder}/audiocpp-words-timestamp.log"
        _sub=f'{self.cache_folder}/audiocpp_timestamp.json'
        device_name= 'cpu' if IS_MAC_INTEL else cpp_device(is_cuda=self.is_cuda)
        if ":" in device_name:
            name,dev_index=device_name.split(":",1)
            device_list=["--backend",name,"--device",str(dev_index)]
        else:
            device_list=["--backend",device_name]
        model_file=f'{ROOT_DIR}/models/{AUDIOCPP_ASR_MODELS.get(self.model_name).get("file")}'
        family=self.model_name.split(':')[0]
        cmd=[
            "audiocpp_cli",
            "--task",
            "asr",
            "--family",
            family,
            "--model",
            model_file]
        cmd.extend(device_list)
        if langcode:
            cmd.extend(['--language',langcode])

        cmd.extend([
            "--audio",
            self.audio_file,
            "--words-out",
            _sub,
            "--log",
            "--request-option",
            "max_tokens=1024"
        ])
        # AUDIOCPP_RETURN_TIMESTAMP=['cohere_asr2','cohere_asr2:nano','nemotron_asr','parakeet_tdt']
        # 除 nemotron_asr 外其他支持传入 vad 路径，实际可能用不到, 防止超长音频可能使用
        if not self.model_name.startswith('nemotron_asr'):
            cmd.extend([
                "return_timestamps=true",
                "audio_chunk_mode=auto",
                "--session-option",
                f"{family}.vad_model_path='{ROOT_DIR}/models/silero_vad_16k.safetensors'",            
            ])
            if not Path(f'{ROOT_DIR}/models/silero_vad_16k.safetensors').is_file():
                down_file_from_hf(
                    f'{ROOT_DIR}/models',
                    [AUDIOCPP_VAD_URL],
                self._process_callback)
        logger.debug(f'audio.cpp {family}:{cmd=}')
        exec_audiocpp(cmd)

        # 实时流模式
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,  # 将 stderr 合并到 stdout，统一读取进度和日志
            text=True,
            encoding='utf-8',
            errors='replace',
            creationflags=subprocess.CREATE_NO_WINDOW if platform.system() == 'Windows' else 0,
            cwd=f'{self.cache_folder}',
            bufsize=1  # 开启行缓冲，确保逐行实时输出
        )

        # 一边写日志，一边解析进度
        with open(log_file_path, "w", encoding="utf-8") as log_file:
            for line in process.stdout:
                if not line.strip():
                    continue
                log_file.write(line)
                log_file.flush()
                all_logs.append(line)
                res=re.search(r'index=(\d+)\s+count=(\d+)',line,flags=re.I)
                if res and len(res.groups())>=2:
                    self.signal(text=f"{tr('Transcription in progress, please wait')}: {res.group(1)}/{res.group(2)}")
                else:
                    self.signal(text=f"{tr('Transcription in progress, please wait')}: {line[20:80]}")

        #等待进程结束并获取状态码
        return_code = process.wait()
        if return_code!=0 or not Path(_sub).is_file():
            raise SpeechToTextError("".join(all_logs))

        d=json.loads(Path(_sub).read_text(encoding="utf-8",errors="ignore"))
        texts=[{
            "text": "",
            "start": d[0]["start_sample"]/16000,
            "end": d[-1]["end_sample"]/1000,
            "words": []
        }]

        for it in d:
            texts[0]['words'].append({"word":it['word'],"start":it['start_sample']/16000,"end":it['end_sample']/16000})
            # print(f'{d=}')

        if not texts[0]["words"]:
            raise RuntimeError(f'result is empty: {self.detect_language=},{self.model_name=}')
        min_speech = max(int(float(settings.get('min_speech_duration_ms', 1000))), 200)
        # 最长片段不得大于25s,并且不得小于 _min_speech
        max_speech = min(int(float(settings.get('max_speech_duration_s', 6)) * 1000), 25000)
        if max_speech<=min_speech:
            max_speech=min_speech+1000

        reseg_fun=resegment_for_clone if self.is_for_clone else resegment
        return reseg_fun(texts=texts, language=langcode or "en", max_speech_ms=max_speech, min_speech_ms=min_speech, words_file=f'{self.cache_folder}/words_timestamp.json')