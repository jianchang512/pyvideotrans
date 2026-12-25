import json
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List, Union
from videotrans.configure.config import ROOT_DIR, logger, settings,tr
from videotrans.configure.excepts import SpeechToTextError
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem
from videotrans.util.gpus import transformers_device
from videotrans.util.help_down import check_and_down_hf


@dataclass(repr=False)
class HuggingfaceRecogn(BaseRecogn):

    def __post_init__(self):
        super().__post_init__()
        self.local_dir = f'{ROOT_DIR}/models/models--' + self.model_name.replace('/', '--')
        self.signal(text=f"use {self.model_name}")

    def _download(self):
        check_and_down_hf(self.model_name,self.model_name,self.local_dir,callback=self._process_callback)

    def _exec(self) -> Union[List[SrtItem], None]:
        if self._exit(): return
        self.signal(text=f"loading {self.model_name}")
        logger.debug(f'[HuggingfaceRecogn]_exec:{self.model_name=}')

        result = self._pipe_asr()
        if result:
            return result
        raise SpeechToTextError(f'No recognition results found:{self.model_name}')

    def _pipe_asr(self)->Union[List[SrtItem], None]:
        # 1. 准备数据
        title=f"load {self.model_name}"
        self.signal(text=title)
        logs_file = f'{self.cache_folder}/huggingface-pipeasr-{self.detect_language}-{time.time()}.log'
        out_json = f'{self.cache_folder}/stt-{time.time()}.json'
        cut_audio_list_file = f'{self.cache_folder}/cut_audio_list_{time.time()}.json'
        Path(cut_audio_list_file).write_text(json.dumps([ asdict(item) for item in self.cut_audio()]),encoding='utf-8')
        device=transformers_device(is_cuda=self.is_cuda)
        kwargs = {
            "cut_audio_list": cut_audio_list_file,
            "prompt": settings.get(
                f'initial_prompt_{self.detect_language.replace("-","_")}') if self.detect_language and self.detect_language != 'auto' else None,
            "detect_language": self.detect_language,
            "model_name": self.model_name,
            "logs_file": logs_file,
            "is_cuda": self.is_cuda,
            "audio_file": None,
            "local_dir": self.local_dir,
            "cache_folder":self.cache_folder,
            "device_name":device,
            "is_for_clone":self.is_for_clone,
            "out_json":out_json
        }
        from videotrans.process.stt_pipe import  pipe_asr
        from videotrans.process.stt_glmasr import glmasr_asr
        from videotrans.process.stt_arkasr import ark_asr
        from videotrans.process.stt_granite import granite_asr
        from videotrans.process.stt_nemotron import nemotron_asr
        func_dict={
            "zai-org/GLM-ASR-Nano-2512":glmasr_asr,
            "Audio8/ARK-ASR-0.6B":ark_asr,
            "Audio8/ARK-ASR-3B":ark_asr,
            "ibm-granite/granite-speech-4.1-2b":granite_asr,
            "nvidia/nemotron-3.5-asr-streaming-0.6b":nemotron_asr
        }

        
        self._new_process(callback=func_dict.get(self.model_name,pipe_asr),title=title,kwargs=kwargs)
        if not Path(out_json).exists():
            raise RuntimeError(tr('recogn result is empty'))
        return json.loads(Path(out_json).read_text(encoding="utf-8"))

  