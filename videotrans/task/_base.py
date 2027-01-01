import copy
import json
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Union
from videotrans.task.cli_vtv_output import check_task_output, record_task_output
from videotrans.configure.config import tr, app_cfg, logger, ROOT_DIR, settings
from videotrans.configure.base import BaseCon
from videotrans.configure.constants import BUILTINT_URL_HF, NEMOTRON_3_DIARIZATION_URL
from videotrans.task.taskcfg import TaskCfgBase, SrtItem
from videotrans.translator import LLM_CONCERT_DICT
from videotrans.translator._runner import get_model_transobj
from videotrans.util._srt_parse import get_subtitle_from_srt
from videotrans.util.gpus import whisper_device


@dataclass(repr=False)
class BaseTask(BaseCon):
    # 各项配置信息，例如 翻译、配音、识别渠道等
    cfg: TaskCfgBase = field(default_factory=TaskCfgBase, repr=False)
    # 进度记录
    precent: int = 1
    # 需要配音的原始字幕信息 List[dict]
    queue_tts: List = field(default_factory=list, repr=False)
    # 是否已结束
    hasend: bool = False
    # 是否需要语音识别
    should_recogn: bool = False
    # 是否需要字幕翻译
    should_trans: bool = False
    # 是否需要配音
    should_dubbing: bool = False
    # 是否需要嵌入配音或字幕
    should_hebing: bool = False

    def __post_init__(self):
        super().__post_init__()
        if self.cfg.uuid:
            self.uuid = self.cfg.uuid


    # 预先处理，例如从视频中拆分音频、人声背景分离、转码等
    def prepare(self):
        pass

    # 语音识别创建原始语言字幕
    def recogn(self):
        pass

    # 说话人识别，Funasr/豆包语音识别大模型 /Deepgram 除外，再判断是否已有说话人，Gemini/openai gpt4-dia 会生成说话人
    def diariz(self):
        pass

    # 将原始语言字幕翻译到目标语言字幕
    def trans(self):
        pass

    # 根据 queue_tts 进行配音
    def dubbing(self):
        pass

    # 配音加速、视频慢速对齐
    def align(self):
        pass

    # 视频、音频、字幕合并生成结果文件
    def assembling(self):
        pass

    # 删除临时文件，移动或复制，发送成功消息
    def task_done(self):
        pass

    # 删掉尺寸为0的无效文件
    @staticmethod
    def _unlink_size0(file: Union[str, List[str]]):
        if not file: return
        files = [file] if isinstance(file, str) else file
        for f in files:
            p = Path(f)
            if p.exists() and p.stat().st_size == 0:
                p.unlink(missing_ok=True)

    # 保存字幕文件 到目标文件夹
    def _save_srt_target(self, srt_list: List[SrtItem], file: str):
        from videotrans.util.help_srt import get_srt_from_list
        try:
            txt = get_srt_from_list(srt_list)
            Path(file).parent.mkdir(exist_ok=True, parents=True)
            check_task_output(self, file)
            with open(file, "w", encoding="utf-8", errors="ignore") as f:
                f.write(txt)
            record_task_output(self, file)
        except Exception as e:
            from videotrans.configure.excepts import VideoTransError
            raise VideoTransError(f'保存字幕前格式化srt失败:{file=}') from e

        self.signal(text=Path(file).read_text(encoding='utf-8', errors="ignore"), type='replace_subtitle')
        return True

    def _llmpost(self,raw_subtitles,step=''):
        try:
            ai_type = settings.get('llm_ai_type', 1)
            ai_dict=LLM_CONCERT_DICT[ai_type]
            logger.debug(f'LLM纠错:{ai_type=},{ai_dict=}')
            ob = get_model_transobj(translate_type=ai_dict['id'],uuid=self.uuid)

            self.signal(text=tr("Re-segmenting..."))
            srt_list = ob.llm_segment(raw_subtitles,step=step)
            if srt_list and len(srt_list) > len(raw_subtitles) / 2:
                logger.debug(f'LLM纠错完成:{len(raw_subtitles)=}, {len(srt_list)=}')
                return srt_list
            logger.error(f'LLM纠错失败:{len(raw_subtitles)=}, {len(srt_list)=}\noutput:\n{srt_list=}')
        except Exception as e:
            self.signal(text=str(e))
            logger.exception(f"LLM纠错失败 {e}", exc_info=True)
        return raw_subtitles

    # 如果启用了 LLM重新断句，则跳过该步骤，LLM断句后时间轴发生变更，无法和原始字幕对齐
    @staticmethod
    def check_target_sub(source_srt_list: List[SrtItem], target_srt_list: List[SrtItem]) -> List[SrtItem]:
        source_len = len(source_srt_list)
        target_len = len(target_srt_list)
        if source_len == target_len:
            logger.debug(f'原始语言字幕和目标语言字幕行数一致，均为 {source_len=}')
            return target_srt_list

        logger.warning(f'翻译结果行数{target_len}，原始字幕行数{source_len}，不一致,根据原始字幕时间轴获取对应目标字幕文本')
        # 根据原始字幕的时间轴，到目标字幕内寻找同样时间轴的字幕文本，更准确
        _time2srt = {}
        for it in target_srt_list:
            _time2srt[it['time']] = it['text']

        logger.debug(f'翻译结果行数{target_len} > 原始字幕行{source_len}，根据原始字幕的时间轴，到目标字幕内寻找同样时间轴的字幕文本')
        _source = copy.deepcopy(source_srt_list)
        for it in _source:
            it['text'] = _time2srt.get(it['time'], '')
        return _source

    # 查找每行目标字幕对应的原始字幕，返回其在原始字幕中的索引，没有对应的行则为 None
    # 在校对面板中清空文本会删除该行，其后各行的行号与原始字幕不再一致，此时根据时间轴查找
    @staticmethod
    def match_source_sub(source_srt_list: List[SrtItem], target_srt_list: List[SrtItem]) -> List[Optional[int]]:
        if len(source_srt_list) == len(target_srt_list):
            return list(range(len(target_srt_list)))

        times = [(it['start_time'], it['end_time']) for it in source_srt_list]
        matched = []
        last = -1
        for it in target_srt_list:
            start, end = it['start_time'], it['end_time']
            overlapped = [i for i, (s, e) in enumerate(times) if s < end and e > start]
            # 取起止时间最接近的原始字幕，时间相同的多行字幕则依次对应
            best = min(
                overlapped,
                key=lambda i: (abs(times[i][0] - start) + abs(times[i][1] - end), i <= last),
                default=None
            )
            if best is not None:
                last = best
            matched.append(best)
        return matched

    # 手动调用设为结束，成功完成或出错时
    def set_end(self, succeed=False):
        self.hasend = True
        self.precent = 100
        self.signal(text=f"{self.cfg.name}", type='succeed')
        if succeed:
            if self.uuid in app_cfg.stoped_uuid_set:
                return
            if app_cfg.exec_mode == "cli":
                print(f'Save to:[ {self.cfg.target_dir} ]')
            else:
                from videotrans.util.help_ffmpeg import send_notification
                send_notification(tr('Succeed'), f"{self.cfg.basename}")
            # 清理临时文件
            try:
                if self.cfg.cache_folder:
                    shutil.rmtree(self.cfg.cache_folder, ignore_errors=True)
            except Exception as e:
                logger.exception(f'任务结束后清理临时文件失败，跳过,{e}:{self.cfg.cache_folder=}', exc_info=True)
        app_cfg.stoped_uuid_set.add(self.uuid)



    def _diariz_common(self,shibieaudio=None,subtitle_sub=None):
        if not self.cfg.speaker_model: return
        speaker_type = self.cfg.speaker_model
        hf_token = settings.get('hf_token')

        if speaker_type in ['pyannote', 'reverb'] and not hf_token:
            logger.error(f'当前选择 pyannote 说话人分离模型，但未设置 huggingface.co 的token: {self.cfg.detect_language}')
            return
        from videotrans.util.help_down import down_file_from_hf, check_and_down_ms
        try:
            self.precent += 3
            title = tr('Speaker classification') + speaker_type
            subtitles_file=f'{self.cfg.cache_folder}/diariz-{time.time()}.json'
            Path(subtitles_file).write_text(json.dumps([[it['start_time'], it['end_time']] for it in self.source_srt_list]),encoding='utf-8')
            device=whisper_device(is_cuda=self.cfg.is_cuda)

            # 字级时间戳数据，若存在则重新断句，以便分离更准确
            words_file=self.cfg.cache_folder+"/words_timestamp.json"
            kw = {
                "device_name":device,
                "input_file": self.cfg.source_wav if not shibieaudio else shibieaudio,
                "subtitles_file": subtitles_file,
                "speak_file":self.cfg.cache_folder + "/speaker.json",
                "num_speakers": self.max_speakers,
                "is_cuda": self.cfg.is_cuda,
                "words_file":words_file
            }
            if speaker_type == 'built':
                down_file_from_hf(f'{ROOT_DIR}/models/onnx', BUILTINT_URL_HF, callback=self._process_callback)
                from videotrans.process.prepare_audio import built_speakers as _run_speakers
                del kw['is_cuda']
                kw['num_speakers'] = -1 if self.max_speakers < 1 else self.max_speakers
                kw['language'] = self.cfg.detect_language
            elif speaker_type == 'nemotron-3-diarization':
                from videotrans.util.help_audiocpp import activate_audiocpp_server,download_audiocpp_check
                from videotrans.configure import config
                down_file_from_hf(
                    f'{ROOT_DIR}/models',
                    [NEMOTRON_3_DIARIZATION_URL],
                    self._process_callback
                )
                download_audiocpp_check(callback=self._process_callback)
                activate_audiocpp_server(self)
                kw['audiocpp_api_endpoint']=config.AUDIO_SERVER_CFG.api_endpoint
                from videotrans.process.prepare_audio import nemo3diar_speakers as _run_speakers
            elif speaker_type == 'ali_CAM':
                check_and_down_ms(model_id='iic/speech_campplus_speaker-diarization_common',
                    local_dir=f"{ROOT_DIR}/models/speech_campplus_speaker-diarization_common",
                    callback=self._process_callback)
                from videotrans.process.prepare_audio import cam_speakers as _run_speakers
            elif speaker_type in ['pyannote','reverb']:
                from videotrans.process.prepare_audio import pyannote_speakers as _run_speakers
            else:
                logger.error(f'当前所选说话人分离模型不支持:{speaker_type=}')
                return
            if speaker_type in ['pyannote', 'reverb']:
                from videotrans.util.help_down import check_and_down_hf
                check_and_down_hf(
                    speaker_type,
                    "pyannote/speaker-diarization-3.1",
                    f'{ROOT_DIR}/models/models--pyannote--speaker-diarization-3.1',
                    self._process_callback,
                    None,
                    hf_token)
                check_and_down_hf(
                    speaker_type,
                    "pyannote/segmentation-3.0",
                    f'{ROOT_DIR}/models/models--pyannote--segmentation-3.0',
                    self._process_callback,
                    None,
                    hf_token)
                check_and_down_hf(
                    speaker_type,
                    "pyannote/wespeaker-voxceleb-resnet34-LM",
                    f'{ROOT_DIR}/models/models--pyannote--wespeaker-voxceleb-resnet34-LM',
                    self._process_callback,
                    None,
                    hf_token)
            if self._new_process(callback=_run_speakers, title=title, kwargs=kw):
                logger.debug(f'分离说话人成功完成')
                if Path(words_file).exists():
                    logger.debug('存在字级时间戳数据，需继续重新断句')
                    self._resegment_byspeaker(subtitle_sub)
            else:
                logger.error(f'分离说话人失败')
            self.signal(text=tr('separating speakers end'))
        except Exception as e:
            logger.exception(f'说话人分离失败，跳过 {e}', exc_info=True)

    def _resegment_byspeaker(self,subtitle_sub=None):
        # 字级时间戳数据，若存在则重新断句，以便分离更准确
        words_file=self.cfg.cache_folder+"/words_timestamp.json"
        if not Path(words_file).exists() or Path(self.cfg.cache_folder + "/speaker.json").exists():
            return
        all_words=json.loads(Path(words_file).read_text(encoding="utf-8"))
        if not all_words or not all(
                isinstance(it, dict) and it.get("speaker") for it in all_words):
            logger.warning('字级时间戳中没有说话人标记，说话人分离可能失败，跳过重新断句')
            return

        # 说话人插入字级时间戳数据后，需要重新断句
        min_speech = max(int(float(settings.get('min_speech_duration_ms', 1000))), 200)
        # 最长片段不得大于25s,并且不得小于 _min_speech
        max_speech = min(int(float(settings.get('max_speech_duration_s', 6)) * 1000), 25000)
        if max_speech<=min_speech:
            max_speech=min_speech+1000
        from videotrans.process._stt_utils import resegment_for_spk
        kw={
            "language":self.cfg.detect_language.split("-")[0],
            "max_speech_ms":max_speech,
            "min_speech_ms":min_speech,
            "subtitle_file":subtitle_sub,
            "speaker_file":self.cfg.cache_folder + "/speaker.json"
        }
        logger.debug(f'插入说话人到字级时间戳数据后，重新断句参数:{kw}')
        check_task_output(self, subtitle_sub)
        resegment_for_spk(all_words=all_words,**kw)
        record_task_output(self, subtitle_sub)
        self.source_srt_list = get_subtitle_from_srt(subtitle_sub, is_file=True)

    async def _edgetts_single(self, target_audio, kwargs):
        from edge_tts import Communicate
        from io import BytesIO
        from videotrans.configure.excepts import DubbingSrtError

        useproxy_initial = None if not self.proxy_str or Path(
            f'{ROOT_DIR}/edgetts-noproxy.txt').exists() else self.proxy_str
        proxies_to_try = [useproxy_initial]
        if useproxy_initial is not None:
            proxies_to_try.append(None)

        for proxy in proxies_to_try:
            try:
                audio_buffer = BytesIO()
                communicate_task = Communicate(
                    text=kwargs['text'],
                    voice=kwargs['voice'],
                    rate=kwargs['rate'],
                    volume=kwargs['volume'],
                    proxy=proxy,
                    pitch=kwargs['pitch']
                )
                idx = 0
                async for chunk in communicate_task.stream():
                    if chunk["type"] == "audio":
                        audio_buffer.write(chunk["data"])
                        self.signal(text=f'{idx} segment')
                        idx += 1
                audio_buffer.seek(0)
                from pydub import AudioSegment
                au = AudioSegment.from_file(audio_buffer, format="mp3")
                au.export(target_audio, format='mp3')
                return
            except Exception as e:
                raise DubbingSrtError(f'edge-tts error:{target_audio=}') from e
        raise DubbingSrtError(f'Dubbing error')
