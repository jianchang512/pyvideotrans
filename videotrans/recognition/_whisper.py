import platform
import time, json,datetime
from uuid import uuid4
from pathlib import Path
from dataclasses import dataclass
from typing import Union, List

from videotrans.configure._paths import TEMP_ROOT
from videotrans.configure.config import settings, ROOT_DIR, logger, app_cfg
from videotrans.configure import config
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem
from videotrans.util.gpus import whisper_device

from videotrans.util.help_down import check_and_down_hf,down_file_from_hf
from videotrans.util.help_srt import get_subtitle_from_srt
from pydub import AudioSegment


from videotrans.configure.constants import FASTER_MODELS_DICT
from videotrans.configure.excepts import SttTimeoutError

@dataclass(repr=False)
class FasterAll(BaseRecogn):
    def __post_init__(self):
        super().__post_init__()
        local_dir = f'{ROOT_DIR}/models/models--'
        if self.model_name in FASTER_MODELS_DICT:
            local_dir += FASTER_MODELS_DICT[self.model_name].replace('/', '--')
        else:
            local_dir += self.model_name.replace('/', '--')
        self.local_dir = local_dir

    def _exec(self)->Union[List[SrtItem], None]:
        if self._exit(): return
        self.error = ''
        self.signal(text="STT starting, hold on...")
        audio_duration=len(AudioSegment.from_wav(self.audio_file))
        if self.recogn_type == 1:  # openai-whisper
            raws = self._openai(audio_duration)
        else:
            raws = self._faster(audio_duration)
        return raws

    def _download(self):
        if self.recogn_type == 0 and not Path(f'{self.local_dir}/model.bin').exists():
            repo_id = FASTER_MODELS_DICT[self.model_name] if self.model_name in FASTER_MODELS_DICT else self.model_name
            check_and_down_hf(self.model_name,repo_id,self.local_dir,callback=self._process_callback)
        elif self.recogn_type==1 and not Path(f'{ROOT_DIR}/models/{self.model_name}.pt').exists():
            import whisper            
            down_file_from_hf(f'{ROOT_DIR}/models',[whisper._MODELS[self.model_name]],callback=self._process_callback)
            

    def _openai(self,audio_duration)->Union[List[SrtItem], None]:
        title=f'Model: {self.model_name}'
        self.signal(text=title)
        # 起一个进程
        logs_file = f'{self.cache_folder}/openai-{self.detect_language}-{time.time()}.log'

        _min_speech = max(int(float(settings.get('min_speech_duration_ms', 1000))), 200)
        # 最长片段不得大于25s,并且不得小于 _min_speech
        _max_speech = min(int(float(settings.get('max_speech_duration_s', 6)) * 1000), 25000)
        if _max_speech<=_min_speech:
            _max_speech=_min_speech+1000
        device=whisper_device(is_cuda=self.is_cuda)
        kwargs = {
            "prompt": settings.get(f'initial_prompt_{self.detect_language.replace("-","_")}'),
            "detect_language": self.detect_language,
            "model_name": self.model_name,
            "logs_file": logs_file,
            "is_cuda": self.is_cuda,
            "no_speech_threshold": float(settings.get('no_speech_threshold', 0.6)),
            "condition_on_previous_text": settings.get('condition_on_previous_text', False),
            "audio_file": self.audio_file,
            "jianfan": self.jianfan,
            "uuid":self.uuid,
            "device_name":device,
            "audio_duration":audio_duration,
            "temperature":settings.get('temperature'),
            "compression_ratio_threshold":float(settings.get('compression_ratio_threshold',2.4)),
            "max_speech_ms":_max_speech,
            "min_speech_ms":_min_speech,
            "cache_folder":self.cache_folder,
            "is_for_clone":self.is_for_clone
        }
        from videotrans.process.stt_openai import openai_whisper
        raws=self._new_process(callback=openai_whisper,title=title,kwargs=kwargs)
        return raws


    def _faster(self,audio_duration)->Union[List[SrtItem], None]:
        title=f"Model: {self.model_name}"
        self.signal(text=title)
        logs_file = f'{self.cache_folder}/faster-{self.detect_language}-{time.time()}.log'

        _min_speech = max(int(float(settings.get('min_speech_duration_ms', 1000))), 200)
        # 最长片段不得大于25s,并且不得小于 _min_speech
        _max_speech = min(int(float(settings.get('max_speech_duration_s', 6)) * 1000), 25000)
        if _max_speech<=_min_speech:
            _max_speech=_min_speech+1000

        
        task_uuid = self.uuid or 'task'
        subtitle_srt=f'{TEMP_ROOT}/faster-{task_uuid}-{datetime.datetime.now().strftime("%Y%m%d-%H_%M_%S")}-{uuid4().hex}.srt'
        device=whisper_device(is_cuda=self.is_cuda)
        kwargs = {
            "detect_language": self.detect_language,
            "model_name": self.model_name,
            "logs_file": logs_file,
            "is_cuda": self.is_cuda,
            "no_speech_threshold": float(settings.get('no_speech_threshold', 0.6)),
            "threshold":float(settings.get('threshold', 0.45)),
            "condition_on_previous_text": settings.get('condition_on_previous_text', False),
            "audio_file": self.audio_file,
            "local_dir": self.local_dir,
            "compute_type": settings.get('cuda_com_type', 'int8'),
            "jianfan": self.jianfan,
            "audio_duration":audio_duration,
            "hotwords":settings.get('hotwords'),
            "prompt": settings.get(f'initial_prompt_{self.detect_language.replace("-","_")}'),
            "beam_size": int(settings.get('beam_size', 5)),
            "best_of": int(settings.get('best_of', 5)),
            "temperature":settings.get('temperature'),
            "repetition_penalty":float(settings.get('repetition_penalty',1.0)),
            "compression_ratio_threshold":float(settings.get('compression_ratio_threshold',2.2)),
            "max_speech_ms":_max_speech,
            "min_speech_ms":_min_speech,
            "min_silence_duration_ms":max(int(settings.get('min_silence_duration_ms', 600)), 100),
            "uuid":self.uuid,
            "device_name":device,
            "subtitle_srt":subtitle_srt,
            "cache_folder":self.cache_folder,
            "is_for_clone":self.is_for_clone
        }
        if self.recogn2pass:
            kwargs["is_for_clone"]=False
            # 2次识别， 生成简短的字幕
            kwargs['recogn2_max_speech'] = max(int(float(settings.get('max_speech_duration_s2', 1)) * 1000),500)
            kwargs['recogn2_min_speech'] = max(int(float(settings.get('min_speech_duration_ms2',200))),200)
            if kwargs['recogn2_min_speech']>=kwargs['recogn2_max_speech']:
                kwargs['recogn2_max_speech']+=200
        try:
            from videotrans.process.stt_faster import  faster_whisper
            raws=self._new_process(callback=faster_whisper,title=title,kwargs=kwargs)
            return raws
        except SttTimeoutError:
            if not Path(subtitle_srt).exists():
                raise
            logger.debug(f'捕获到强制抛出的 SttTimeoutError, 使用已识别的文件 {subtitle_srt}')
            return get_subtitle_from_srt(subtitle_srt, is_file=True)
        finally:
            try:
                Path(subtitle_srt).unlink(missing_ok=True)
            except OSError:
                pass
