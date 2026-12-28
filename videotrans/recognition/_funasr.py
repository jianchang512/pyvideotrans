import json
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List,  Union
from videotrans.configure.config import settings,ROOT_DIR,tr
from videotrans.configure.constants import PUNC_TORCH_MODEL_URL
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem
from videotrans.util.gpus import whisper_device
from videotrans.util.help_down import check_and_down_ms,check_and_down_hf,down_zip



@dataclass(repr=False)
class FunasrRecogn(BaseRecogn):

    def _exec(self) -> Union[List[SrtItem], None]:
        if self._exit():
            return
        from videotrans.process.stt_paraformer import paraformer
        from videotrans.process.stt_funasr import funasr_mlt

        _lang=self.detect_language.split('-')[0]
        if self.model_name == 'paraformer-zh' and _lang !='zh':
            self.model_name = 'Fun-ASR-MLT-Nano-2512' if _lang not in ['en','ja','yue'] else 'Fun-ASR-Nano-2512'
        elif self.model_name == 'Fun-ASR-Nano-2512' and _lang not in ['zh', 'en', 'ja', 'yue']:
            self.model_name = f'Fun-ASR-MLT-Nano-2512'
        
        #check_and_down_ms(model_id='iic/punc_ct-transformer_zh-cn-common-vocab272727-pytorch',callback=self._process_callback,local_dir=f'{ROOT_DIR}/models/punc_ct-transformer_zh-cn-common-vocab272727-pytorch')
        down_zip(f'{ROOT_DIR}/models/punc_ct-transformer_zh-cn-common-vocab272727-pytorch', PUNC_TORCH_MODEL_URL, callback=self._process_callback)
        # 固定从 modelscope.cn 下载
        if self.model_name == 'paraformer-zh':
            check_and_down_ms(model_id='iic/speech_fsmn_vad_zh-cn-16k-common-pytorch',callback=self._process_callback,local_dir=f'{ROOT_DIR}/models/speech_fsmn_vad_zh-cn-16k-common-pytorch')
            check_and_down_ms(model_id='iic/speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch',callback=self._process_callback,local_dir=f'{ROOT_DIR}/models/speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch')
            check_and_down_ms(model_id='damo/speech_campplus_sv_zh-cn_16k-common',callback=self._process_callback,local_dir=f'{ROOT_DIR}/models/speech_campplus_sv_zh-cn_16k-common')
        else:
            # 其他模型均从hf下载
            check_and_down_hf(model_id=f'FunAudioLLM/{self.model_name}',repo_id=f'FunAudioLLM/{self.model_name}',callback=self._process_callback,local_dir=f'{ROOT_DIR}/models/'+self.model_name)

        self.signal(text=f"load {self.model_name}")
        logs_file = f'{self.cache_folder}/funasr-{self.detect_language}-{time.time()}.log'
        out_json = f'{self.cache_folder}/stt-{time.time()}.json'
        if self.model_name != 'paraformer-zh':
            cut_audio_list_file = f'{self.cache_folder}/cut_audio_list_{time.time()}.json'
            Path(cut_audio_list_file).write_text( json.dumps( [ asdict(item) for item in self.cut_audio() ] ),encoding='utf-8')
        else:
            cut_audio_list_file=None
        device=whisper_device(is_cuda=self.is_cuda)
        kwars = {
            "cut_audio_list":   cut_audio_list_file,
            "detect_language": self.detect_language,
            "model_name": self.model_name,
            "logs_file": logs_file,
            "is_cuda": self.is_cuda,
            "device_name":device,
            "audio_file": self.audio_file,
            "max_speakers": self.max_speakers,
            "cache_folder": self.cache_folder,
            "hotword":settings.get('hotwords'),
            "is_for_clone":self.is_for_clone,
            "out_json":out_json
        }
        self._new_process(callback=paraformer if self.model_name == 'paraformer-zh' else funasr_mlt,title=f'STT use {self.model_name}',kwargs=kwars)
        if not Path(out_json).exists():
            raise RuntimeError(tr('recogn result is empty'))
        return json.loads(Path(out_json).read_text(encoding="utf-8"))
