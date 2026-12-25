import json
from dataclasses import dataclass, asdict
from typing import List,  Union
from pathlib import Path
import  time
from videotrans.configure.config import ROOT_DIR, settings,tr
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem
from videotrans.util.gpus import transformers_device
from videotrans.util.help_down import check_and_down_hf


@dataclass(repr=False)
class VibeasrRecogn(BaseRecogn):

    def __post_init__(self):
        super().__post_init__()
        self.model_name='microsoft/VibeVoice-ASR-HF'
        self.local_dir=f'{ROOT_DIR}/models/models--microsoft--VibeVoice-ASR-HF'

    def _download(self):
        _repid=f'microsoft/VibeVoice-ASR-HF'
        check_and_down_hf(model_id=_repid,
                                    repo_id=_repid,
                                    local_dir=self.local_dir,
                                    callback=self._process_callback)

    def _exec(self) -> Union[List[SrtItem], None]:
        if self._exit(): return

        logs_file = f'{self.cache_folder}/vibeasr-{time.time()}.log'
        out_json = f'{self.cache_folder}/stt-{time.time()}.json'
        title = f"VibeVoice-ASR {self.model_name}"

        # 不使用 VibeVoice-ASR 内部自动断句，因中文下会生成十几秒到几十秒的超长断句
        cut_audio_list_file = f'{self.cache_folder}/cut_audio_list_{time.time()}.json'
        Path(cut_audio_list_file).write_text(json.dumps([ asdict(item) for item in self.cut_audio()]),encoding='utf-8')
        device=transformers_device(is_cuda=self.is_cuda)
        kwargs = {
            "device_name":device,
            "cut_audio_list": cut_audio_list_file,
            "logs_file": logs_file,
            "model_name": self.model_name,
            "local_dir":self.local_dir,
            "hotword":settings.get('hotwords'),
            "detect_language":self.detect_language,
            "cache_folder":self.cache_folder,
            "is_for_clone":self.is_for_clone,
            "out_json":out_json
        }
        from videotrans.process.stt_vibeasr import videasr_fun
        self._new_process(callback=videasr_fun, title=title,  kwargs=kwargs)
        if not Path(out_json).exists():
            raise RuntimeError(tr('recogn result is empty'))
        return json.loads(Path(out_json).read_text(encoding="utf-8"))


