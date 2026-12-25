import json
from dataclasses import dataclass, asdict
from typing import List,  Union

from pathlib import Path
import  time

from pydub import AudioSegment

from videotrans.configure.config import ROOT_DIR, settings,tr
from videotrans.configure import config
from videotrans.process.vad import get_speech_timestamp_silero

from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem
from videotrans.util._srt_parse import ms_to_time_string
from videotrans.util.gpus import transformers_device
from videotrans.util.help_down import check_and_down_hf


@dataclass(repr=False)
class QwenasrlocalRecogn(BaseRecogn):


    def __post_init__(self):
        super().__post_init__()
        model_path = Path(self.model_name).expanduser() if self.model_name else None
        self.asr_repo = None
        local_path_requested = model_path and (
            model_path.is_absolute() or model_path.parent != Path(".")
            or self.model_name.startswith(".") or model_path.is_dir()
        )
        if self.model_name not in ("1.7B", "0.6B") and local_path_requested:
            if not (model_path / "config.json").is_file():
                raise ValueError(f"Missing config.json in local Qwen3-ASR checkpoint: {model_path}")
            self.local_dir = str(model_path.resolve())
        else:
            if self.model_name not in ["1.7B", "0.6B"]:
                self.model_name = "0.6B"
            self.asr_repo = f"Qwen/Qwen3-ASR-{self.model_name}-hf"
            self.local_dir = f"{ROOT_DIR}/models/models--Qwen--Qwen3-ASR-{self.model_name}-hf"

        self.aligner_dir = f"{ROOT_DIR}/models/models--Qwen--Qwen3-ForcedAligner-0.6B-hf"

    def _download(self):
        models = [("Qwen/Qwen3-ForcedAligner-0.6B-hf", self.aligner_dir)]
        if self.asr_repo:
            models.insert(0, (self.asr_repo, self.local_dir))
        missing = [(repo, path) for repo, path in models if not (Path(path) / "model.safetensors").is_file()]
        if not missing:
            return
        for repo, path in missing:
            check_and_down_hf(model_id=repo, repo_id=repo, callback=self._process_callback, local_dir=path)

    def _exec(self) -> Union[List[SrtItem], None]:
        if self._exit(): return
        align_language=("zh","zh-cn","zh-tw","en","ja",'ko','yue','fr','es','es-419','it','de','pt','pt-br','pt-pt','ru')

        logs_file = f'{self.cache_folder}/qwen3asrlocal-{time.time()}.log'
        out_json = f'{self.cache_folder}/stt-{time.time()}.json'
        title = f"Qwen3-ASR {self.model_name}"
        cut_audio_list_file = f'{self.cache_folder}/cut_audio_list_{time.time()}.json'

        if self.detect_language not in align_language:
            # 不支持对齐时间戳 需切片
            Path(cut_audio_list_file).write_text(json.dumps([ asdict(item) for item in self.cut_audio()]), encoding='utf-8')
        else:
            self._cut(cut_audio_list_file)

        _min_speech = max(int(float(settings.get('min_speech_duration_ms', 1000))), 1000)
        # 最长片段不得大于25s,并且不得小于 _min_speech
        _max_speech = max(min(int(float(settings.get('max_speech_duration_s', 6)) * 1000), 25000), _min_speech + 1000)
        device=transformers_device(is_cuda=self.is_cuda)
        kwargs = {
            "cut_audio_list": cut_audio_list_file,
            "logs_file": logs_file,
            "model_name": self.model_name,
            "local_dir":self.local_dir,
            "local_dir_align":self.aligner_dir,
            "hotword":settings.get('hotwords'),
            "min_speech_ms":_min_speech,
            "max_speech_ms":_max_speech,
            "device_name":device,
            "force_align":self.detect_language in align_language,
            "cache_folder":self.cache_folder,
            "is_for_clone":self.is_for_clone,
            "out_json":out_json,
            "detect_language":self.detect_language.split('-')[0] if self.detect_language not in ['auto',"",None] else None
        }
        from videotrans.process.stt_qwen import qwen3asr_fun
        self._new_process(callback=qwen3asr_fun, title=title,  kwargs=kwargs)
        if not Path(out_json).exists():
            raise RuntimeError(tr('recogn result is empty'))
        return json.loads(Path(out_json).read_text(encoding="utf-8"))

    def _cut(self,cut_audio_list_file):
        audio = AudioSegment.from_wav(self.audio_file)
        _len=len(audio)
        _min_segments=10000#最小10s
        _max_segments=25000#最大25s，减少显存占用
        if _len<=_max_segments:
            _endraw=ms_to_time_string(ms=_len)
            Path(cut_audio_list_file).write_text(json.dumps([
            {
                "line":1,
                "text":"",
                "start_time":0,
                "end_time":_len,
                "startraw":'00:00:00,000',
                "endraw":_endraw,
                "time":f'00:00:00,000 --> {_endraw}',
                "filename":self.audio_file
            }
            ]), encoding='utf-8')
            return

        # 针对大于10分钟的视频，重新进行切割
        dir_name = f"{config.TEMP_DIR}/clip_{time.time()}"
        Path(dir_name).mkdir(parents=True, exist_ok=True)
        kw = {
            "input_wav": self.audio_file,
            "threshold": float(settings.get('threshold', 0.45)),
            "min_speech_duration_ms": _min_segments,
            "max_speech_duration_ms": _max_segments,
            "min_silent_duration_ms": 2000
        }
        self.speech_timestamps=get_speech_timestamp_silero(**kw)

        data = []
        for i, (start_ms, end_ms) in enumerate(self.speech_timestamps):
            startraw = ms_to_time_string(ms=start_ms)
            endraw = ms_to_time_string(ms=end_ms)
            file_name = f"{dir_name}/audio_{i}.wav"
            chunk = audio[start_ms:end_ms]
            chunk.export(file_name, format="wav")
            data.append({
                "line":i + 1,
                "text":"",
                "start_time":start_ms,
                "end_time":end_ms,
                "startraw":startraw,
                "endraw":endraw,
                "time":f'{startraw} --> {endraw}',
                "filename":file_name
            })
        Path(cut_audio_list_file).write_text(json.dumps(data),encoding='utf-8')