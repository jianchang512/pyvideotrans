import tempfile,os
import codecs
import datetime
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List
from videotrans import tts
from videotrans.configure._paths import ROOT_DIR
from videotrans.configure.config import tr, settings, app_cfg, logger, params
from videotrans.configure.excepts import StopTask
from videotrans.task._base import BaseTask
from videotrans.task.taskcfg import TaskCfgTTS, SrtItem
import asyncio

from videotrans.tts import SUPPORT_VOLUME
from videotrans.tts._index_emotion import emotion_cache_suffix, version_cache_suffix
from videotrans.util.help_misc import vail_file

"""
仅配音任务：对应 文字配音 面板
"""


@dataclass
class DubbingSrt(BaseTask):
    cfg: TaskCfgTTS = field(default_factory=TaskCfgTTS, repr=False)
    out_ext: str = "wav"
    # 是否是 字幕多角色配音 功能
    is_multi_role: bool = field(init=True, default=False)
    # 固定为True
    should_dubbing: bool = True
    ignore_align: bool = False
    # 多角色配音时直接使用该字幕信息
    subs: List = field(default_factory=list, repr=False)

    def __post_init__(self):
        super().__post_init__()
        # 输出目标位置
        if not self.cfg.target_dir:
            self.cfg.target_dir = f"{ROOT_DIR}/output"
        # 需要配音的字幕文件
        self.cfg.target_sub = self.cfg.name
        # 配音后音频文件保存为
        self.cfg.target_wav = f'{self.cfg.target_dir}/{self.cfg.noextname}.wav'
        self.signal(text=tr("Dubbing from subtitles"))

        Path(self.cfg.target_dir).mkdir(parents=True, exist_ok=True)
        Path(self.cfg.cache_folder).mkdir(parents=True, exist_ok=True)
        logger.debug(f'{self}')

    def __repr__(self):
        _msg = []
        from videotrans.util.tools import get_tts_type
        isTrue = {True: tr("Selected"), False: tr("Not-Selected")}

        _msg.append(tr('From  Text  Into  Speech') + f' {tr("Multi voice dubbing for SRT") if self.is_multi_role else ""}')
        _msg.append(f'{self.cfg.name=}, \n{tr("Output directory")}: {self.cfg.target_dir},\n{self.cfg.cache_folder=}')
        _msg.append(f'{self.cfg.is_cuda=}')
        _msg.append(
            f"{tr('Dubbing channel')}:{get_tts_type(self.cfg.tts_type)}, {tr('Dubbing role')}:{self.cfg.voice_role}, {tr('Target lang')}:{self.cfg.target_language_code}")
        _msg.append(
            f'Volume:{self.cfg.volume}, Speed:{self.cfg.voice_rate}, {isTrue[self.cfg.voice_autorate]} {tr("Dubbing acceler")}')
        _msg.append(f'{tr("Out format")}: {self.out_ext}')

        if not self.cfg.voice_autorate and not self.cfg.video_autorate and not self.cfg.video_speedup:
            _msg.append(
                f'{isTrue[self.cfg.remove_silent_mid]} {tr("Del inline mute?")},  {isTrue[self.cfg.align_sub_audio]} {tr("Align subtitles and audio")}')

        _se, _all = settings.get('remove_dubb_silence', True), settings.get('remove_dubb_all_silence', True)
        if _se:
            _msg.append(f'{isTrue[True]}  {tr("remove_dubb_silence_title")}')
        if _all:
            _msg.append(f'{isTrue[True]}  {tr("remove_dubb_all_silence_title")}')
        if _se or _all:
            _msg.append(
                f"{tr('remove_dubb_silence_level_title')}: {settings.get('remove_dubb_silence_level', 'default')}")
        _msg.append(f'{self.cfg=}')
        return "\n".join(_msg)


    def dubbing(self):
        from videotrans.util.help_srt import read_srt_text
        # 多角色配音直接使用 subs，无需读取导入的字幕文件，它可能不是 UTF-8 编码
        if not self.subs:
            self.signal(text=read_srt_text(self.cfg.target_sub), type="replace")
        self._tts()

    # 字幕可能是gbk gb2312 等编码，需转为 utf-8
    @staticmethod
    def _convert_to_utf8_if_needed(file_path: str) -> str:
        try:
            # 1. 尝试以 UTF-8 编码打开并完全读取文件，检查其有效性
            # 'strict' 是默认错误处理方式，遇到无法解码的字节会抛出 UnicodeDecodeError
            with open(file_path, 'r', encoding='utf-8', errors='strict') as f:
                f.read()
            return file_path
        except UnicodeDecodeError:

            # 2. 如果 UTF-8 解码失败，尝试使用其他常见编码
            #    你可以根据你的实际情况调整这个列表的顺序或内容
            fallback_encodings = ['gbk', 'gb2312', 'big5', 'latin-1']
            original_content = None
            # 以二进制模式读取一次文件内容，避免重复IO
            try:
                with open(file_path, 'rb') as f:
                    raw_data = f.read()
            except FileNotFoundError:
                raise
            # 带 BOM 的 UTF-16、UTF-32 文件无需转换，之后 read_srt_text 或 get_subtitle_from_srt 会按其编码读取，按 latin-1 解码则是乱码
            if raw_data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE, codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
                return file_path
            for encoding in fallback_encodings:
                try:
                    original_content = raw_data.decode(encoding)
                    break  # 只要有一个成功就跳出循环
                except UnicodeDecodeError:
                    continue  # 如果此编码也失败，则尝试下一个

            # 3. 如果所有备选编码都失败了，则无法处理
            if original_content is None:
                return file_path

            # 4. 创建一个带名字的临时文件来保存转换后的内容
            #    - mode='w'：以文本模式写入
            #    - encoding='utf-8'：指定写入编码为 UTF-8
            #    - suffix：保持原文件的扩展名，srt 文件转换后仍按字幕解析，不会被当作 txt 文本整体配音
            #    - delete=False：保证在 with 语句块结束后，文件不会被自动删除
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', suffix=Path(file_path).suffix, delete=False) as temp_file:
                temp_file.write(original_content)
                temp_file_path = temp_file.name
            return temp_file_path
        except FileNotFoundError:
            raise

    # 如果文件夹内存在同名，则添加时间后缀，以免覆盖，例如保存到原位置时，字幕旁同名的原音频
    @staticmethod
    def _free_name(file: str) -> str:
        p = Path(file)
        if p.is_file() and p.stat().st_size > 0:
            return p.with_stem(f'{p.stem}-{datetime.datetime.now().strftime("%Y%m%d-%H%M%S")}').as_posix()
        return file

    def _tts(self) -> None:
        from videotrans.util.help_srt import get_subtitle_from_srt, read_srt_text
        from videotrans.util.help_ffmpeg import runffmpeg
        queue_tts = []
        is_txt = str(self.cfg.target_sub).lower().endswith('.txt')
        # 获取字幕
        try:
            rate = int(str(self.cfg.voice_rate).replace('%', ''))
        except (TypeError,ValueError):
            rate = 0

        rate = f"+{rate}%" if rate >= 0 else f"{rate}%"

        # 如果渠道是 edge-tts,并且非多角色配音
        _enter_edgetts_single = self.cfg.tts_type == tts.EDGE_TTS and not self.is_multi_role
        if _enter_edgetts_single:
            # 配音文件是txt,一次性配音  or  (或者未自动加速 and 移除了字幕间静音)
            _enter_edgetts_single = is_txt or (
                        not self.cfg.voice_autorate and self.cfg.remove_silent_mid)

        # edge-tts一次性配音
        if _enter_edgetts_single:
            # 忽略对齐
            self.ignore_align = True
            # align() 不会执行，需在此避免覆盖同名文件
            self.cfg.target_wav = self._free_name(self.cfg.target_wav)
            self.cfg.target_sub = self._convert_to_utf8_if_needed(self.cfg.target_sub)

            tmp_name = self.cfg.target_wav if self.cfg.target_wav.endswith(
                '.mp3') else f"{self.cfg.cache_folder}/{self.cfg.noextname}-edgetts-txt-{time.time()}.mp3"
            if is_txt:
                text = read_srt_text(self.cfg.target_sub)
            else:
                text = ""
                self.queue_tts = get_subtitle_from_srt(self.cfg.target_sub)
                for it in self.queue_tts:
                    text += it["text"] + "\n"
                self.queue_tts = self.queue_tts[:1]
            from videotrans.util.help_role import get_edge_rolelist
            asyncio.run(self._edgetts_single(
                tmp_name,
                dict(text=text,
                     voice=get_edge_rolelist(self.cfg.voice_role, locale=self.cfg.target_language_code),
                     rate=rate,
                     volume=self.cfg.volume,
                     pitch=self.cfg.pitch
                     )
            ))
            logger.debug(f'edge-tts配音，未音频加速，未视频慢速，未强制对齐，已删字幕间静音，使用单独文本配音')
            if not self.cfg.target_wav.endswith('.mp3'):
                runffmpeg(['-y', '-i', tmp_name, '-b:a', '128k', self.cfg.target_wav])
                Path(tmp_name).unlink(missing_ok=True)
            return

        # 如果配音文件是txt，则转为单条字幕形式，以便统一处理
        if is_txt:
            text = read_srt_text(self.cfg.target_sub).strip()
            text = re.sub(r"(\s*?\r?\n\s*?){2,}", "\n", text, flags=re.I | re.S)
            text = re.sub(r"(\s*?\r?\n\s*?)", "\n", text, flags=re.I | re.S)

            text_list = re.split(r'(\r?\n)+?', text)
            subs = []
            for i, it in enumerate(text_list):
                if not it.strip():
                    continue
                subs.append(SrtItem(
                    line=i + 1,
                    start_time=i * 1000,
                    end_time=i * 1000 + 1000,
                    startraw=f"00:00:00,000",
                    endraw="00:00:01,000",
                    text=it
                ))
        elif self.subs:
            subs = self.subs
        else:
            subs = get_subtitle_from_srt(self.cfg.target_sub)

        # 取出每一条字幕，行号\n开始时间 --> 结束时间\n内容
        for i, it in enumerate(subs):
            if it['end_time'] < it['start_time'] or not it['text'].strip():
                continue
            try:
                spec_role = app_cfg.dubbing_role.get(int(it.get('line', 1))) if self.is_multi_role else None
            except Exception as e:
                # 每条字幕的单独角色，错误可忽略
                logger.exception(f'每条字幕的单独角色:{e}',exc_info=True)
                spec_role = None
            voice_role = spec_role if spec_role else self.cfg.voice_role
            from videotrans.util.help_misc import get_md5
            index_suffix = ""
            if self.cfg.tts_type == tts.INDEX_TTS:
                # 不同版本是不同的模型，非默认版本（V1、V2.5）加入缓存键，默认 V2 的缓存键不变
                try:
                    index_suffix = version_cache_suffix(params)
                    index_suffix += emotion_cache_suffix(params, voice_role)
                except ValueError as e:
                    raise StopTask(str(e)) from e
            _key = get_md5(
                f"{self.cfg.target_language_code}-{it['text']}-{voice_role}-{rate}-{self.cfg.volume}-{self.cfg.pitch}-{self.cfg.tts_type}{index_suffix}")
            tmp_dict = {
                "line": it['line'],
                "text": it['text'],
                "role": voice_role,
                "start_time": it['start_time'],
                "end_time": it['end_time'],
                "rate": rate,
                "volume": self.cfg.volume,
                "pitch": self.cfg.pitch,
                "tts_type": int(self.cfg.tts_type),
                "filename": f"{self.cfg.cache_folder}/dubb-{i}-{_key}.wav"}
            queue_tts.append(tmp_dict)

        if not queue_tts or len(queue_tts) < 1:
            from videotrans.configure.excepts import DubbingSrtError
            raise DubbingSrtError(tr('No subtitles required'))
        self.queue_tts = queue_tts

        # 调用配音渠道操作
        tts.run(
            queue_tts=self.queue_tts,
            language=self.cfg.target_language_code,
            uuid=self.uuid,
            tts_type=self.cfg.tts_type,
            is_cuda=self.cfg.is_cuda,
            model_name=self.cfg.tts_model_name
        )
        # 如果需要单独保存每条字幕的配音
        if settings.get('save_segment_audio', False):
            outname = self.cfg.target_dir + f'/segment_audio_{self.cfg.noextname}'
            Path(outname).mkdir(parents=True, exist_ok=True)
            for it in self.queue_tts:
                if Path(it['filename']).exists():
                    text = re.sub(r'["\'*?\\/|:<>\r\n\t]+', '', it['text'], flags=re.I | re.S)
                    name = f'{outname}/{it["start_time"]}-{text[:60]}.wav'
                    try:
                        shutil.copy2(it['filename'], os.path.normpath(name))
                    except shutil.SameFileError:
                        # 忽略同文件错误
                        pass

    # 音频加速对齐字幕
    def align(self) -> None:
        # txt配音并且是 edgetts，已结束
        if self.ignore_align: return
        from videotrans.util.help_ffmpeg import runffmpeg
        is_txt = str(self.cfg.target_sub).lower().endswith('.txt')
        # 如果文件夹内存在同名，则添加时间后缀
        self.cfg.target_wav = self._free_name(self.cfg.target_wav)
        # 只有一条字幕时同样对齐：Edge-TTS 逐条配音的结果在此保存，开始时间、自动加速和音量也与多条字幕一致
        if not self.queue_tts:
            return

        if self.cfg.voice_autorate:
            self.signal(text=tr("Sound speed alignment stage"))

        from videotrans.task._rate import TtsSpeedRate
        rate_inst = TtsSpeedRate(
            queue_tts=self.queue_tts,
            uuid=self.uuid,
            should_audiorate=self.cfg.voice_autorate if not is_txt else False,
            raw_total_time=self.queue_tts[-1]['end_time'],
            target_audio=self.cfg.target_wav,
            cache_folder=self.cfg.cache_folder,
            remove_silent_mid=self.cfg.remove_silent_mid if not is_txt else True,
            # 是否移除字幕间空隙 仅在未自动加速时且是srt文件时才起作用,txt配音时移除，即直接音频文件相连
            align_sub_audio=False  # 不对齐字幕 字幕配音不修原始字幕，因此对齐无意义
        )
        self.queue_tts = rate_inst.run()
        volume = self.cfg.volume.strip()
        if self.cfg.tts_type not in SUPPORT_VOLUME and volume != '+0%' and vail_file(self.cfg.target_wav):
            try:
                volume = 1 + float(volume.replace('%', '')) / 100
                tmp_name = self.cfg.cache_folder + f'/volume-{volume}-{Path(self.cfg.target_wav).name}'
                runffmpeg(['-y', '-i', self.cfg.target_wav, '-af', f"volume={volume}", tmp_name])
                shutil.copy2(tmp_name, os.path.normpath(self.cfg.target_wav))
            except Exception as e:
                logger.exception(f'配音完毕后调节音量失败 {e}', exc_info=True)

    def task_done(self):
        if self._exit(): return
        from videotrans.util.help_ffmpeg import runffmpeg, remove_silence_wav
        if Path(self.cfg.target_wav).is_file():
            # 只移除末尾静音
            remove_silence_wav(self.cfg.target_wav, rm_start=False)
            if self.out_ext.lower() != 'wav':
                # 同样不覆盖同名的 mp3/m4a 文件
                _output = self._free_name(f'{self.cfg.target_dir}/{self.cfg.noextname}.{self.out_ext}')
                runffmpeg(
                    ['-y', '-i', self.cfg.target_wav,_output]
                )
                try:
                    Path(self.cfg.target_wav).unlink(missing_ok=True)
                except OSError:
                    pass
        self.set_end(True)
