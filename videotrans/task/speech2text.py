import json
import os
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from videotrans.configure import constants
from videotrans.configure.config import ROOT_DIR, tr, settings, logger
from videotrans.configure import config
from videotrans.configure.constants import PUNC_RESTORE_HF
from videotrans.recognition import run
from videotrans.task._base import BaseTask
from videotrans.task.taskcfg import TaskCfgSTT
from videotrans.translator import LLM_CONCERT_DICT
from videotrans.util._srt_parse import get_subtitle_from_srt
from videotrans.util.gpus import whisper_device
from videotrans.util.help_misc import is_ac1_16k_wav

"""
对应 语音转录 面板
"""


@dataclass
class SpeechToText(BaseTask):
    cfg: TaskCfgSTT = field(default_factory=TaskCfgSTT, repr=False)
    # 识别后输出的字幕格式，srt txt 等
    out_format: str = field(init=True, default='srt')
    # 在这个子类中，should_recogn 总是 True。
    should_recogn: bool = True
    # 存放原始语言字幕
    source_srt_list: List = field(default_factory=list)


    def __post_init__(self):
        super().__post_init__()
        # -1=不启用说话人，0=启用并且不限制说话人数量，>0+1是最大说话人数量
        self.max_speakers = max(self.cfg.nums_diariz, 0) if self.cfg.enable_diariz else -1
        if self.max_speakers > 0:
            self.max_speakers += 1
        # 存放目标文件夹
        if not self.cfg.target_dir:
            self.cfg.target_dir = f"{ROOT_DIR}/output"
        # 转录后的目标字幕文件，先统一转为srt，然后再使用ffmpeg转为其他格式字幕
        self.cfg.target_sub = self.cfg.target_dir + '/' + self.cfg.noextname + '.srt'
        # 临时文件夹
        self.cfg.cache_folder = config.TEMP_DIR + f'/{self.uuid}'
        # 处理为 16k 的wav单通道音频，供模型识别用
        self.cfg.shibie_audio = self.cfg.cache_folder + f'/{time.time()}.wav'
        self.signal(text=tr("Speech Recognition to Word Processing"))
        logger.debug(f'{self}')

    def __repr__(self):
        from videotrans.recognition import ALLOW_CHANGE_MODEL
        from videotrans.util.tools import get_recogn_type
        isTrue = {True: tr("Selected"), False: tr("Not-Selected")}

        _msg = [
            tr('Speech Recognition Text'), f'{self.cfg.name=}, \n{self.cfg.target_dir=},\n{self.cfg.cache_folder=}',
            f'{self.cfg.is_cuda=}'
        ]

        if self.cfg.remove_noise:
            _msg.append(f'{isTrue[True]} {tr("Noise reduction")},{tr("noise_model_title")}:{self.cfg.noise_model}')

        if self.cfg.fix_punc > 0:
            _msg.append(
                f'{isTrue[True]} {tr("Restore punctuation") if self.cfg.fix_punc == 1 else tr("Delete punctuation")}')
        if self.cfg.enable_diariz:
            _msg.append(
                f'{isTrue[True]} {tr("Speaker classification")}: {tr("No limit") if self.cfg.nums_diariz < 1 else self.cfg.nums_diariz + 1}, {tr("speaker_model")}:{self.cfg.speaker_model}')
        if self.cfg.rephrase:
            ai_dict=LLM_CONCERT_DICT[settings.get('llm_ai_type', 1)]
            _msg.append(f'{isTrue[True]} {tr("LLM Rephrase")},{tr("llm_chunk_size_title")}:{settings.get("llm_chunk_size")}, {tr("llm_ai_type_title")}: {ai_dict["name"]}')
            if settings.get('llm_resegment_title'):
                _msg.append(f'{isTrue[True]} {tr("llm_resegment_title")}')

        _msg.append(
            f"{tr('Speech Recognit')}:{get_recogn_type(self.cfg.recogn_type)}, {self.cfg.model_name if self.cfg.recogn_type in ALLOW_CHANGE_MODEL else ''}, {tr('Speech language')}: {self.cfg.detect_language}")
        _msg.extend([
            f'{tr("max_speech_duration_s_title")}: {settings.get("max_speech_duration_s")}s',
            f'{tr("min_speech_duration_ms_title")}: {settings.get("min_speech_duration_ms")}ms',
            f'{tr("min_silence_duration_ms_title")}: {settings.get("min_silence_duration_ms")}ms',
            f'{tr("threshold_title")}: {settings.get("threshold")}',
            f'{tr("vad_type_title")}: {settings.get("vad_type")}',
        ])


        if self.cfg.recogn_type==0:
            _msg.extend([
                f'{tr("cuda_com_type_title")}:{settings.get("cuda_com_type")}',
                f'{tr("beam_size_title")}:{settings.get("beam_size")}',
                f'{tr("best_of_title")}:{settings.get("best_of")}',
                f'{tr("condition_on_previous_text_title")}:{settings.get("condition_on_previous_text")}',
                f'{tr("repetition_penalty_title")}:{settings.get("repetition_penalty")}',
                f'{tr("compression_ratio_threshold_title")}:{settings.get("compression_ratio_threshold")}',
            ])

        _msg.extend([
            f'{tr("Out format")}: {self.out_format}',
            f'{tr("cjk_len_title")}:{settings.get("cjk_len")}, {tr("other_len_title")}:{settings.get("other_len")}',
            f'{self.cfg=}'
        ])
        return "\n".join(_msg)

    # 预先处理
    def prepare(self):
        if self._exit(): return
        Path(self.cfg.target_dir).mkdir(parents=True, exist_ok=True)
        Path(self.cfg.cache_folder).mkdir(parents=True, exist_ok=True)
        if is_ac1_16k_wav(self.cfg.name):
            logger.debug(f'输入是 标准16k/ac1/pcm_s16le 的wav文件，直接可转录')
            shutil.copy2(self.cfg.name,self.cfg.shibie_audio)
        else:
            from videotrans.util.help_ffmpeg import conver_to_16k
            conver_to_16k(self.cfg.name, self.cfg.shibie_audio)

    def recogn(self):
        while 1:
            if self._exit(): return
            # 尚未生成
            if Path(self.cfg.shibie_audio).exists():
                break
            time.sleep(0.5)

        from videotrans.util.help_down import down_file_from_hf
        from videotrans.configure.excepts import SpeechToTextError

        # 需要降噪
        if self.cfg.remove_noise:
            logger.debug('开始降噪')
            try:
                from videotrans.process.prepare_audio import remove_noise
                title = tr('Starting to process speech noise reduction, which may take a long time, please be patient')
                _noise_wav = f"{config.TEMP_DIR}/{self.cfg.noextname}-{os.path.getsize(self.cfg.name)}-removed_noise.wav"
                kw = {
                    "input_file": self.cfg.shibie_audio,
                    "output_file": _noise_wav,
                    "is_cuda": self.cfg.is_cuda,
                    "model_name": self.cfg.noise_model
                }
                if kw.get('model_name')=='zipenhancer':
                    from videotrans.util.help_audiocpp import download_audiocpp_check
                    from videotrans.util.gpus import cpp_device
                    from videotrans.configure.constants import IS_MAC_INTEL
                    download_audiocpp_check(callback=self._process_callback)
                    kw['device_name']='cpu' if IS_MAC_INTEL else cpp_device(is_cuda=self.cfg.is_cuda)
                _rs = self._new_process(callback=remove_noise, title=title,  kwargs=kw)
                if _rs:
                    self.cfg.shibie_audio = _noise_wav
                self.signal(text='remove noise end')
            except Exception as e:
                logger.exception(f'降噪失败，跳过 {e}', exc_info=True)

        if self._exit(): return
        raw_subtitles = run(
            recogn_type=self.cfg.recogn_type,
            uuid=self.uuid,
            model_name=self.cfg.model_name,
            audio_file=self.cfg.shibie_audio,
            detect_language=self.cfg.detect_language,
            cache_folder=self.cfg.cache_folder,
            is_cuda=self.cfg.is_cuda,
            subtitle_type=0,
            max_speakers=self.max_speakers,
            trk=self,
            is_for_clone=False
        )
        if not raw_subtitles or len(raw_subtitles) < 1:
            raise SpeechToTextError(self.cfg.basename + tr('recogn result is empty'))
        self.source_srt_list = raw_subtitles
        self._save_srt_target(self.source_srt_list, self.cfg.target_sub)

        # 中英恢复标点符号,启用说话人时不恢复，因再次重新断句会丢失已恢复的标点
        if self.cfg.enable_diariz:
            logger.warning(f'需要说话人分离操作，跳过标点恢复操作')
        if self.cfg.fix_punc == 1 and not self.cfg.enable_diariz:
            try:
                from videotrans.process.prepare_audio import fix_punc
                down_file_from_hf(f'{ROOT_DIR}/models/puntc',PUNC_RESTORE_HF,callback=self._process_callback)
                text_dict = {f'{it["line"]}': re.sub(r'[,.?!，。？！]', ' ', it["text"]) for it in self.source_srt_list}
                # 序列化后传递文件路径
                text_dict_file = f'{self.cfg.cache_folder}/text_dict_file_{time.time()}.json'
                Path(text_dict_file).write_text(json.dumps(text_dict), encoding="utf-8")
                kw = {"text_dict_file": text_dict_file, "is_cuda": self.cfg.is_cuda}
                kw['device_name']=whisper_device(is_cuda=self.cfg.is_cuda)
                _rs = self._new_process(callback=fix_punc, title=tr("Restoring punct"), kwargs=kw)
                if _rs:
                    text_dict_obj = json.loads(Path(text_dict_file).read_text(encoding='utf-8',errors="ignore"))
                    _lang = self.cfg.detect_language.split('-')[0]
                    for it in self.source_srt_list:
                        it['text'] = text_dict_obj.get(f'{it["line"]}', it['text'])
                        if _lang == 'en':
                            it['text'] = it['text'].replace('，', ',').replace('。', '. ').replace('？', '?').replace(
                                '！', '!')
                    self._save_srt_target(self.source_srt_list, self.cfg.target_sub)
                else:
                    logger.error('标点恢复出错')
            except Exception as e:
                logger.exception(f'恢复标点出错，跳过{e}', exc_info=True)

        self.signal(text=Path(self.cfg.target_sub).read_text(encoding='utf-8'), type='replace_subtitle')

        # LLM纠错，启用说话人分离时不纠错，因需要再次断句，纠错丢失
        if self.cfg.enable_diariz:
            logger.warning(f'需要说话人分离操作，跳过LLM纠错操作')
        if self.cfg.rephrase and not self.cfg.enable_diariz:
            self.source_srt_list = self._llmpost(self.source_srt_list)

    def diariz(self):
        if self._exit() or not self.cfg.enable_diariz or Path(self.cfg.cache_folder + "/speaker.json").exists():
            return
        self._diariz_common(self.cfg.shibie_audio)
        words_file=self.cfg.cache_folder+"/words_timestamp.json"# 字级时间戳数据，若存在则重新断句，以便分离更准确
        if Path(words_file).exists() and not Path(self.cfg.cache_folder + "/speaker.json").exists():
            all_words=json.loads(Path(words_file).read_text(encoding="utf-8"))
            if not all_words or not all(
                    isinstance(it, dict) and it.get("speaker") for it in all_words):
                logger.warning('字级时间戳中没有说话人标记，说话人分离可能失败，跳过重新断句')
                return
            logger.debug(f'说话人分离完成后填充到字级时间戳数据，需要再次重新断句')
            # 说话人插入字级时间戳数据后，需要重新断句
            min_speech = max(int(float(settings.get('min_speech_duration_ms', 1000))), 200)
            # 最长片段不得大于25s,并且不得小于 _min_speech
            max_speech = min(int(float(settings.get('max_speech_duration_s', 6)) * 1000), 25000)
            if max_speech<=min_speech:
                max_speech=min_speech+1000
            from videotrans.process._stt_utils import resegment_for_spk
            resegment_for_spk(
                all_words=all_words,
                language=self.cfg.detect_language.split("-")[0],
                max_speech_ms=max_speech,
                min_speech_ms=min_speech,
                subtitle_file=self.cfg.target_sub,
                speaker_file=self.cfg.cache_folder + "/speaker.json"
            )
            self.source_srt_list = get_subtitle_from_srt(self.cfg.target_sub, is_file=True)

    def task_done(self):
        if self._exit(): return
        from videotrans.util.help_srt import simple_wrap
        if self.cfg.detect_language and self.cfg.detect_language != 'auto':
            # 处理换行
            maxlen = int(
                settings.get('cjk_len', 15) if self.cfg.detect_language.split('-')[0] in constants.CJK_LANG else
                settings.get('other_len', 60))
            for i, it in enumerate(self.source_srt_list):
                it['text'] = simple_wrap(it['text'], maxlen, self.cfg.detect_language)

        # 移除标点符号
        if self.cfg.fix_punc == 2:
            from videotrans.util.help_srt import delete_punc
            for i, it in enumerate(self.source_srt_list):
                it['text'] = delete_punc(it['text'])

        if self.cfg.enable_diariz and Path(
                self.cfg.cache_folder + "/speaker.json").exists():
            speakers = json.loads(Path(self.cfg.cache_folder + "/speaker.json").read_text(encoding='utf-8',errors="ignore"))
            if speakers:
                speakers_len = len(speakers)
                for i, it in enumerate(self.source_srt_list):
                    if i < speakers_len and speakers[i]:
                        it['text'] = f'[{speakers[i]}]{it["text"]}'

        self._save_srt_target(self.source_srt_list, self.cfg.target_sub)
        if self.out_format == 'txt':
            self.cfg.target_sub = self.cfg.target_sub[:-3] + 'txt'
            Path(self.cfg.target_sub).write_text("\r\n".join([it["text"] for it in self.source_srt_list]),
                                                 encoding='utf-8')
        elif self.out_format != 'srt':
            from videotrans.util.help_ffmpeg import runffmpeg
            runffmpeg(['-y', '-i', self.cfg.target_sub, self.cfg.target_sub[:-3] + self.out_format])
            Path(self.cfg.target_sub).unlink(missing_ok=True)
            self.cfg.target_sub = self.cfg.target_sub[:-3] + self.out_format

        self.set_end(True)
