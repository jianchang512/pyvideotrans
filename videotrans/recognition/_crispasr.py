# ToDo 将 whisper.cpp 移动到此
import codecs
import json
import re
import shutil
import subprocess,platform
from dataclasses import dataclass
from pathlib import Path

from videotrans.configure._paths import ROOT_DIR
from videotrans.configure.config import tr, settings, logger,  app_cfg
from videotrans.configure.constants import CRISPASR_URL_HF, CRISPASR_LINUX_URL_HF, CRISPASR_MODEL_URL_HF,  CRISPASR_VULKAN_URL_HF, CRISPASR_DARWIN_URL_HF, CRISPASR_MODEL_MAP, CRISPASR_VAD,IS_MAC_INTEL
from videotrans.configure.excepts import SpeechToTextError, FallbackError
from videotrans.process._stt_utils import resegment
from videotrans.recognition._base import BaseRecogn
from videotrans.util import help_down
from videotrans.util.gpus import whisper_device
from videotrans.util.help_down import down_zip
from videotrans.util.help_misc import make_executable

_os=platform.system()
_escaped_byte = re.compile(r"[\udc80-\udcff]")


def _offsets_in_seconds(item):
    offsets = item.get("offsets")
    if not isinstance(offsets, dict):
        return None
    try:
        return float(offsets["from"]) / 1000, float(offsets["to"]) / 1000
    except (KeyError, TypeError, ValueError):
        return None


def _join_split_utf8(words):
    """Keep the time range of all tokens contributing to a split character."""
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    joined = []
    parts = []
    for index, word in enumerate(words):
        if not parts:
            start = word["start"]
        raw = word["word"].encode("utf-8", errors="surrogateescape")
        parts.append(decoder.decode(raw, final=index == len(words) - 1))
        if decoder.getstate()[0]:  # Incomplete UTF-8 sequence, wait for the next token.
            continue
        joined.append({"word": "".join(parts), "start": start, "end": word["end"]})
        parts.clear()
    return joined


def _parse_transcription_segment(segment):
    """Normalize CrispASR word, legacy token, and text-only segments."""
    raw_words = segment.get("words")
    if not raw_words:
        raw_words = segment.get("tokens") or []

    words = []
    for item in raw_words:
        text = item.get("text", "")
        offsets = _offsets_in_seconds(item)
        if not text or offsets is None:
            continue
        if text.startswith("[") and text.endswith("]"):
            continue
        words.append({"word": text, "start": offsets[0], "end": offsets[1]})

    segment_offsets = _offsets_in_seconds(segment)
    if segment_offsets is None and words:
        segment_offsets = (words[0]["start"], words[-1]["end"])
    if segment_offsets is None:
        return None

    text = segment.get("text", "")
    if text and _escaped_byte.search(text):
        text = text.encode("utf-8", errors="surrogateescape").decode("utf-8", errors="replace")
    if any(_escaped_byte.search(w["word"]) for w in words):
        words = _join_split_utf8(words)
        if text and "\ufffd" not in text and any("\ufffd" in w["word"] for w in words):
            # Unrecoverable token bytes: let resegment use the intact segment.
            words = []
    if not text and words:
        text = " ".join(word["word"].strip() for word in words).strip()
    if not text and not words:
        return None

    return {
        "text": text,
        "start": segment_offsets[0],
        "end": segment_offsets[1],
        "words": words,
    }




@dataclass(repr=False)
class CPPRecogn(BaseRecogn):

    def _download_cli(self,device=None):
        self.signal(text=f'Download crispasr')
        if _os in ['Linux','Darwin']:
            down_zip(f'{ROOT_DIR}/crispasr', CRISPASR_LINUX_URL_HF if _os=='Linux' else CRISPASR_DARWIN_URL_HF, callback=self._process_callback)
            make_executable(f'{ROOT_DIR}/crispasr/crispasr')
            return
        # windows 上
        return  down_zip(f'{ROOT_DIR}/crispasr', CRISPASR_VULKAN_URL_HF if device=='vulkan' else CRISPASR_URL_HF, callback=self._process_callback)

    def _run(self,device,_sub,cpp_path,_lang):
        Path_cpp=Path(cpp_path)

        if not Path_cpp.is_file():
            if shutil.which("crispasr"):
                cpp_path="crispasr"
            else:
                self._download_cli(device)

        _model_name=f'{ROOT_DIR}/models/{self.model_name if self.model_name not in CRISPASR_MODEL_MAP else CRISPASR_MODEL_MAP.get(self.model_name).get("file")}'
        if not Path(_model_name).is_file():
            url=CRISPASR_MODEL_URL_HF.replace('{}',self.model_name) if self.model_name not in CRISPASR_MODEL_MAP else CRISPASR_MODEL_MAP.get(self.model_name).get("url")
            help_down.down_file_from_hf(
                str(Path(_model_name).parent),
                [url],
                self._process_callback
            )
        # 个别模型可能需要vad，不到1MB，预先下载
        if not Path(f'{ROOT_DIR}/models/ggml-silero-v6.3.0.bin').is_file():
            help_down.down_file_from_hf(
                f'{ROOT_DIR}/models',
                [CRISPASR_VAD],
                self._process_callback
            )
        txt_file = ROOT_DIR + '/pyvideotrans_cpp.txt'
        cmd = [
            cpp_path,
            "--cache-dir",f'{ROOT_DIR}/models',
            "-f",
            self.audio_file,
            "-ojf",
            "-nth",str(float(settings.get('no_speech_threshold', 0.6))),
            "-np","-pp"
        ]
        # 热词
        hotwords=settings.get('hotwords')
        if hotwords:
            cmd.extend(["--hotwords" if not self.model_name.startswith("ggml-") else "--prompt",hotwords])
        if device.startswith("cpu"):
            cmd.append("--no-gpu")

        cmd += ["-l", _lang]

        if txt_file and Path(txt_file).exists():
            cmd.extend(Path(txt_file).read_text(encoding='utf-8').strip().split(' '))

        cmd.extend(['-m',  _model_name ,'-of', _sub])
        logger.debug(f'crispasr: {cmd=}')
        self.signal(text=tr("Transcription in progress, please wait"))
        log_file_path = f"{self.cache_folder}/crispasr.log"

        all_logs = []

        # 实时流模式
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,  # 将 stderr 合并到 stdout，统一读取进度和日志
            text=True,
            encoding='utf-8',
            errors='replace',
            creationflags=subprocess.CREATE_NO_WINDOW if _os == 'Windows' else 0,
            cwd=f'{self.cache_folder}',
            bufsize=1  # 开启行缓冲，确保逐行实时输出
        )

        # 一边写日志，一边解析进度
        with open(log_file_path, "w", encoding="utf-8") as log_file:
            for line in process.stdout:
                log_file.write(line)
                log_file.flush()
                all_logs.append(line)
                self.signal(text=f"{tr('Transcription in progress, please wait')}: {line[:60]}")

        #等待进程结束并获取状态码
        return_code = process.wait()

        # # WINDOWS 可能vulkan加速失败，而cpu也无法正常运行，需重新下载 cuda+cpu版
        _p=Path(f'{ROOT_DIR}/crispasr/ggml-vulkan.dll')
        if return_code != 0 and not all_logs and device=='vulkan' and _os=='Windows' and _p.exists():
            try:
             _p.unlink(missing_ok=True)
            except Exception:
                pass
            raise FallbackError(tr("Vulkan acceleration failed. Please try deleting all files into that folder before re-executing",f"{ROOT_DIR}/crispasr",CRISPASR_URL_HF))

        if not Path(f'{_sub}.json').exists():
            raise SpeechToTextError("".join(all_logs))


    def _exec(self):
        cpp_path=f'{ROOT_DIR}/crispasr/crispasr'
        if _os=='Windows':
            cpp_path+='.exe'

        # window上只要没有cuda，始终尝试 vulkan
        device="vulkan" if _os=='Windows' and self.is_cuda and app_cfg.NVIDIA_CUDA_NUMS<1 and app_cfg.VULKAN_LIST else whisper_device(is_cuda=self.is_cuda,allow_mps=True)

        _sub=f'{self.cache_folder}/crispasr_srt'
        _lang=self.detect_language.split('-')[0]

        try:
            self._run(device,_sub,cpp_path,_lang)
        except FallbackError:
            logger.error(f'Windows上使用vulkan加速失败，回退cpu')
            shutil.rmtree(f'{ROOT_DIR}/crispasr',ignore_errors=True)
            self._run("cpu",_sub,cpp_path,_lang)

        try:
            texts=[]
            # CrispASR may split one UTF-8 character across adjacent token strings.
            d = json.loads(Path(_sub + ".json").read_text(encoding="utf-8", errors="surrogateescape"))
            for segment in d['transcription']:
                parsed = _parse_transcription_segment(segment)
                if parsed:
                    texts.append(parsed)
            if not texts:
                raise RuntimeError(f'result is empty: {self.detect_language=},{self.model_name=}')
            min_speech = max(int(float(settings.get('min_speech_duration_ms', 1000))), 200)
            # 最长片段不得大于25s,并且不得小于 _min_speech
            max_speech = min(int(float(settings.get('max_speech_duration_s', 6)) * 1000), 25000)
            if max_speech<=min_speech:
                max_speech=min_speech+1000

            if _lang == 'auto':
                _lang=d.get('result', {}).get('language', d.get("crispasr",{}).get("language","auto"))
            return resegment(texts=texts, language=_lang, max_speech_ms=max_speech, min_speech_ms=min_speech, words_file=f'{self.cache_folder}/words_timestamp.json')
        except Exception as e:
            raise SpeechToTextError(str(e))
