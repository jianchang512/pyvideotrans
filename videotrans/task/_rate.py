# 原理解释见 @docs/Synchronize.md
# 源码地址 https://github.com/jianchang512/pyvideotrans/blob/main/videotrans/task/_rate.py
"""
# 2026-1224 修改

视频慢速 + 音频加速 + 视频加速，单选或全选，进行同步处理
---

处理之前，会将所有字幕开始和结束时刻设为首尾相连，并将第一条字幕开始时间强制设为0，以便吞并可能存在的开始短片段，方便处理。
同时将最后一条字幕结束时间设为视频总长

在最终处理完毕后合并音频前，再判断如果第1条配音时长短于第一条视频片段，则音频左侧再补充静音，防止某些类似 第 3秒才开始的音频错误的第0秒开始
---

 - 因 【视频慢速】处理无法精确到ms，每个片段会存在 几十ms到几百ms 的误差，随着视频时长增长，误差越来越大，为弥补该误差，先执行【视频慢速】处理，再根据真实视频片段时长，执行配音变速处理，当使用 pyrubberband 扩展处理音频时，误差最终可消除为0

- 若同时选中【音频加速】，实际视频和音频变速幅度均为约一半[特例：先判断单独音频加速倍数是否小于1.2，若是，则跳过视频慢速]


---
---

# 【视频加速特别说明】

[视频加速]：效果不佳，不建议使用

字幕原区间前后可能存在静音区域。例如，字幕5与字幕6之间可能有数百毫秒至数秒的静音。出于以下两点考虑，在同步对齐前，会将字幕5后的静音区间合并给字幕5，导致字幕5的原区间比实际更大：

1. 尽量利用静音区间，以减小配音加速幅度，降低音调变化烈度。
2. 几十到几百毫秒的极短区间在视频裁切和视频慢速（set=PTS）时极可能失败，且误差较大；大量短片段误差累积，会导致最终实际视频产生极大误差。

因此，在最终同步之前，会让每条字幕吸收其后的空白区间。这就在判断和实际进行视频加速时引发了以下问题：

1. 判断“配音时长 < 原区间时长”就进行视频加速，但这里的原区间时长是吸收静音区间后的；真实原区间可能小于或等于配音时长，自然不应进行加速。
2. 即便配音时长 < 真实原区间（未吸收静音区间），也应仅对真实原区间片段的视频加速；然而实际上会连同已吸收的静音区间一同加速，显然不合理。例如：配音3秒，真实原区间5秒，静音区间6秒。正确情况下应对5秒的真实原区间加速到3秒，但实际却是将5秒+6秒一起加速到3秒，这显然不合理。

要解决这个问题，就要求每条字幕严格保持原始真实区间，不吸收其后的静音区间。但正如上述所说，这会导致大量极短片段（几十毫秒到几百毫秒），在ffmpeg裁切时极可能出错（一帧本身需要占据数十毫秒）；而且每次裁切都会有数毫秒到数十毫秒的误差，长视频累积下来影响很大，还会严重增加程序复杂性。


当前视频加速实际采用策略: 变速倍数按照 未吸收静音前的原始字幕区间计算，然后照此比例得出应加速到的目标时长，例如 配音2s，原始吸收前字幕6s，当前吸收后9s，实际视频加速应为 6s/2s=3x, 9s/3=3s(实际目标时长达到3s)，而非简单 9s加速到2s，以尽量降低加速幅度

"""

import math
import os
import shutil
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

# 引入 soundfile 和 audio 处理
import numpy as np
from videotrans.util import tools,pydub_guard
from pydub import AudioSegment
import soundfile as sf

from videotrans.configure import config
from videotrans.configure.config import CPU_NUMS, ROOT_DIR, logger, settings, tr

from videotrans.configure.constants import INSTALL_RUBBERBAND_TIPS
from videotrans.util.help_misc import read_last_n_lines

try:
    import pyrubberband as pyrb

    HAS_RUBBERBAND = True
except ImportError:
    HAS_RUBBERBAND = False


DEFAULT_MAX_VIDEO_SPEEDUP_RATE = 10.0


def validate_video_speedup_factor(
        factor, *, max_factor=DEFAULT_MAX_VIDEO_SPEEDUP_RATE
) -> float:
    """Return a safe video speed-up factor (1x through ``max_factor``)."""
    if isinstance(factor, bool) or isinstance(max_factor, bool):
        raise TypeError("Video speed-up factor must be a number")
    try:
        value = float(factor)
        maximum = float(max_factor)
    except (TypeError, ValueError) as exc:
        raise ValueError("Video speed-up factor must be a number") from exc
    if not math.isfinite(value) or not math.isfinite(maximum):
        raise ValueError("Video speed-up factor must be finite")
    if maximum < 1:
        raise ValueError("Maximum video speed-up factor must be at least 1")
    if not 1 <= value <= maximum:
        raise ValueError(
            f"Video speed-up factor must be between 1 and {maximum:g}"
        )
    return value


def _format_filter_number(value: float) -> str:
    text = f"{value:.10g}"
    return f"{text}.0" if "." not in text and "e" not in text.lower() else text


def build_atempo_filter(speed_factor: float) -> str:
    """Build an FFmpeg atempo chain without changing pitch.

    Individual ``atempo`` stages are kept inside FFmpeg's portable 0.5-2.0
    range.  Video speed-up uses factors above 1, but supporting both directions
    keeps this helper symmetric with the existing slow-motion calculations.
    """
    try:
        remaining = float(speed_factor)
    except (TypeError, ValueError) as exc:
        raise ValueError("Audio tempo factor must be a number") from exc
    if not math.isfinite(remaining) or remaining <= 0:
        raise ValueError("Audio tempo factor must be finite and greater than 0")

    stages = []
    while remaining > 2:
        stages.append("atempo=2.0")
        remaining /= 2
    while remaining < 0.5:
        stages.append("atempo=0.5")
        remaining /= 0.5
    stages.append(f"atempo={_format_filter_number(remaining)}")
    return ",".join(stages)


def _build_video_setpts_filter(source_duration_ms, target_duration_ms) -> str:
    """Build the PTS filter shared by video slow-down and speed-up."""
    source_duration = float(source_duration_ms)
    target_duration = float(target_duration_ms)
    if source_duration <= 0 or target_duration <= 0:
        raise ValueError("Video source and target durations must be greater than 0")
    return f"setpts={_format_filter_number(target_duration / source_duration)}*PTS"


def _cut_video_get_duration(task, novoice_mp4_original, preset, crf, fps_mode)->dict:
    """
    裁切视频片段，并根据需要进行慢速（PTS）处理。
    Args:
        task:  {"start":   # 需截取的开始时间点
                "end":   # 需截取的结束时间点
                "target_time":  # 视频变速后需达到的目标时长
                "tts_index": 字幕序号
            }
        novoice_mp4_original:  用于截取片段的原始视频
        preset: 预设
        crf: crf值
        fps_mode: 帧率模式

    Returns:

    """
    # 变速后实际时长 ms
    task['actual_duration'] = 0

    # 强制使用绝对路径
    input_video_path = Path(novoice_mp4_original).resolve().as_posix()

    # 需要裁切的原始片段起始
    source_duration_ms = task['end'] - task['start']
    if source_duration_ms <= 0:
        logger.error(f"[Video-Cut] 片段{task.get('tts_index')} 原始时长<=0: {task=}，跳过处理")
        return task
    source_duration_s = source_duration_ms / 1000.0

    # 目标时长 ms
    target_duration_ms = task.get('target_time', source_duration_ms)
    ss_time = tools.ms_to_time_string(ms=task['start'], sepflag='.')

    # PTS 系数
    pts_factor = target_duration_ms / source_duration_ms #task.get('pts', 1.0)
    video_filter = _build_video_setpts_filter(source_duration_ms, target_duration_ms)
    speed_type="裁切不变速"
    if pts_factor!=1.0:
        speed_type="视频慢速" if pts_factor>1.0 else "视频加速"

    flag = f'[Video-Cut {speed_type}] 字幕{task.get("tts_index")}: 裁切时长={source_duration_ms}ms,  PTS={pts_factor}, 变速目标时长={target_duration_ms}ms'

    # 主命令构建
    cmd = [
        '-y',
        '-ss', ss_time,
        '-t', f'{source_duration_s:.6f}',
        '-i', input_video_path,  # 使用绝对路径
        '-an',
        '-c:v', 'libx264',
        '-g', '1',
        '-preset', preset,
        '-crf', crf,
        '-pix_fmt', 'yuv420p',
        '-vf', video_filter
    ]

    cmd.extend(fps_mode)
    cmd.append(os.path.basename(task['filename']))
    # 获取工作目录（用于存放临时文件）
    work_dir = Path(task['filename']).parent.as_posix()
    try:
        # 执行 FFmpeg
        tools.runffmpeg(cmd, force_cpu=True, cmd_dir=work_dir)
        file_path = Path(task['filename'])
        # 检查是否成功，如果失败则执行兜底逻辑
        if not file_path.exists() or file_path.stat().st_size < 1024:
            logger.error(f"{flag} 变速生成失败或文件无效，尝试无变速剪切兜底:{task=}...")

            # 【修正】兜底命令也必须包含 fps_mode 和 setpts=PTS 以保证拼接兼容性
            cmd_backup = [
                             '-y',
                             '-ss', ss_time,
                             '-t', f'{source_duration_s:.6f}',  # 兜底使用原始时长
                             '-i', input_video_path,
                             '-an',
                             '-c:v', 'libx264',
                             '-g', '1',
                             '-preset', preset,
                             '-crf', crf,
                             '-pix_fmt', 'yuv420p',
                             '-vf', 'setpts=PTS',  # 显式添加
                         ] + fps_mode

            cmd_backup.append(os.path.basename(task['filename']))
            tools.runffmpeg(cmd_backup, force_cpu=True, cmd_dir=work_dir)
            pts_factor = 1.0

        # 再次检查
        if file_path.exists() and file_path.stat().st_size >= 1024:
            try:
                real_time = tools.get_video_duration(task["filename"])
            except Exception as e:
                logger.error(f"{flag} 获取视频片段时长失败，对齐可能偏差: {e}")
                real_time = source_duration_ms

            task['actual_duration'] = real_time
            # CFR 可能丢帧或补帧，自定义参数也可能覆盖 setpts。只在默认 VFR 下返回片内时间比例。
            if 'vfr' in fps_mode and not settings.get('ffmpeg_cmd'):
                task['pts_factor'] = pts_factor
            logger.debug(f"{flag}, 变速后实际时长: {real_time}ms, 实际时长-目标时长={real_time - target_duration_ms}ms")
        else:
            task['actual_duration'] = 0
            logger.error(f"{flag} 最终生成失败。")
    except Exception as e:
        logger.error(f"{flag} 处理异常: {e}")
        try:
            if Path(task['filename']).exists():
                Path(task['filename']).unlink()
        except OSError:
            pass

    return task


def _change_speed_rubberband(input_path, target_duration,idx=0)->bool:
    """

    Args:
        input_path: 待处理原始配音文件
        target_duration: 变速后达到时长ms
        idx: 字幕序号

    Returns: bool

    """
    try:
        y, sr = sf.read(input_path)
        if len(y) == 0:
            logger.error(f"[rubberband] 空音频文件: {input_path=},{target_duration=}")
            return False

        current_duration = round((len(y) / sr) * 1000)

        if target_duration <= 0: target_duration = 1

        if target_duration >= current_duration:
            return False

        time_stretch_rate = current_duration / target_duration

        # 限制范围
        time_stretch_rate = max(0.2, min(time_stretch_rate, 50.0))

        logger.debug(
            f"[rubberband]字幕{idx} 配音时长:{current_duration}ms, 目标时长:{target_duration}ms 倍率:{time_stretch_rate:.2f}")

        y_stretched = pyrb.time_stretch(y, sr, time_stretch_rate)

        # 如果是单声道 (ndim=1)，复制为双声道
        if y_stretched.ndim == 1:
            y_stretched = np.column_stack((y_stretched, y_stretched))

        sf.write(input_path, y_stretched, sr)

    except Exception as e:
        logger.error(f"[rubberband] 音频处理失败 {input_path}: {e}")
        return False
    return True


def _precise_speed_up_audio(input_path=None, target_duration=None,idx=0)->bool:
    """

    Args:
        input_path: 待处理原始配音文件
        target_duration: 变速后达到时长ms
        idx: 字幕序号

    Returns: bool

    """
    # 使用 pydub 获取当前时长（避免双重读取）
    current_duration_ms = len(AudioSegment.from_file(input_path, format='wav'))

    speed_factor = current_duration_ms / target_duration
    logger.debug(
        f"[ffmpeg atempo]字幕{idx} 配音时长:{current_duration_ms}ms, 目标时长:{target_duration}ms, 倍率:{speed_factor:.2f}")

    filter_str = build_atempo_filter(speed_factor)

    cmd = [
        '-y',
        '-i',
        input_path,
        '-filter:a',
        filter_str,
        '-t', f"{target_duration / 1000.0}",  # 强制裁剪到目标时长，防止精度误差
        '-ar', "48000",
        '-ac', "2",
        '-c:a', 'pcm_s16le',
        f'{input_path}-after.wav'
    ]
    try:
        tools.runffmpeg(cmd)
        shutil.copy2(f'{input_path}-after.wav', input_path)
    except Exception as e:
        logger.exception(f'音频加速atempo失败:{e}')
        return False
    return True


class SpeedRate:
    AUDIO_SAMPLE_RATE = 48000
    AUDIO_CHANNELS = 2
    # 音频和视频同时启用时，如果配音/字幕倍率低于此阈值，仅加速音频，不慢速视频
    BOTH_MODE_AUDIO_ONLY_THRESHOLD = 1.2

    def __init__(self,
                 *,
                 queue_tts=None,#配音后的字幕队列数据
                 should_videorate=False,
                 should_video_speedup=False,
                 should_audiorate=False,
                 uuid=None,
                 novoice_mp4=None,
                 raw_total_time=0,
                 target_audio=None,
                 cache_folder=None,
                 remove_silent_mid=False,
                 align_sub_audio=True
                 ):
        """

        Args:
            queue_tts: [
                    {'text': 'xx',
                    'line': 1,
                    'start_time': 1650,
                    'end_time': 4670,
                    'filename': '配音文件'},...]
            should_videorate: 是否选中视频慢速
            should_video_speedup: 是否选中视频加速
            should_audiorate: 是否选中音频加速
            uuid: 唯一ID，用于信号传输
            novoice_mp4: 原始无声视频
            raw_total_time: 原始视频时长
            target_audio: 目标配音文件
            cache_folder: 临时缓存目录
            remove_silent_mid: 是否移除字幕间静音区间，仅在 音频加速和视频慢速都未选中时生效
            align_sub_audio: 是否对齐字幕和语音，仅在 音频加速和视频慢速都未选中时生效
        """
        self.align_sub_audio = align_sub_audio
        self.remove_silent_mid = remove_silent_mid
        # 原始视频时长 ms
        self.raw_total_time = raw_total_time if raw_total_time is not None else 0
        self.queue_tts = queue_tts
        self.len_queue = len(queue_tts)
        # 是否选中了 视频慢速
        self.should_videorate = should_videorate
        # 是否选中了 视频加速
        self.should_video_speedup = should_video_speedup
        # 是否选中了 音频加速
        self.should_audiorate = should_audiorate
        self.uuid = uuid
        # 原始mp4，用于视频慢速时裁切
        self.novoice_mp4_original = novoice_mp4
        self.novoice_mp4 = novoice_mp4
        self.concat_video_is_end=False

        self.cache_folder = cache_folder if cache_folder else Path(
            f'{config.TEMP_DIR}/{str(uuid if uuid else time.time())}').as_posix()
        Path(self.cache_folder).mkdir(parents=True, exist_ok=True)

        # 默认动态帧率
        self.fps_mode = ["-fps_mode", "vfr"]
        ## 是否使用固定帧率        
        if settings.get('fps_mode') == 'cfr':
            video_fps = tools.get_video_info(novoice_mp4, video_fps=True) if novoice_mp4 and Path(
                novoice_mp4).exists() else 30
            self.fps_mode = ["-r", f"{video_fps}", "-fps_mode", "cfr"]
        # 输出变速后的音频
        self.target_audio = target_audio
        # 超过 50 和 10 会发生致命错误
        self.max_audio_speed_rate = float(settings.get('max_audio_speed_rate', 50))
        self.max_video_pts_rate = float(settings.get('max_video_pts_rate', 10))
        try:
            self.max_video_speedup_rate = validate_video_speedup_factor(
                settings.get('max_video_speedup_rate', DEFAULT_MAX_VIDEO_SPEEDUP_RATE),
                max_factor=DEFAULT_MAX_VIDEO_SPEEDUP_RATE,
            )
        except (TypeError, ValueError):
            self.max_video_speedup_rate = DEFAULT_MAX_VIDEO_SPEEDUP_RATE
        # 存放待 音频加速 数据
        self.audio_data = []
        # 存放待视频慢速 数据
        self.video_for_clips = []
        # 视频变速结束后数据
        self.had_processed_video_clips = []

        # 为方便处理，将第一条字幕左侧强制左移到0点，但配音实际可能在大于0时开始，因此最终第0条配音应右移
        self.audio0_left_pad = 0

        self.crf = "18"
        self.preset = "veryfast"

        try:
            if Path(ROOT_DIR + "/crf.txt").exists():
                self.crf = str(int(Path(ROOT_DIR + "/crf.txt").read_text()))
            if Path(ROOT_DIR + "/preset.txt").exists():
                preset_tmp = str(Path(ROOT_DIR + "/preset.txt").read_text().strip())
                if preset_tmp in ['ultrafast', 'veryfast', 'medium', 'slow']:
                    self.preset = preset_tmp
        except Exception:
            pass

        self.audio_speed_rubberband = shutil.which("rubberband")
        logger.debug(
            f"开始语音视频字幕对齐处理：音频加速={self.should_audiorate}, "
            f"视频慢速={self.should_videorate}, 视频加速={self.should_video_speedup}")
        if not HAS_RUBBERBAND or not self.audio_speed_rubberband:
            logger.warning(f"Rubberband 不可用，将使用 pydub+ffmpeg 处理音频加速(较粗糙不精确)。\n建议安装，加速效果更精确\n{INSTALL_RUBBERBAND_TIPS}")

    def run(self):
        if not self.queue_tts:
            return []
        if not self.should_audiorate and not self.should_videorate and not self.should_video_speedup:
            logger.debug("未选中任何变速，进入普通拼接模式。")
            self._run_no_rate_change_mode()
            return self.queue_tts

        # 1. 预处理
        self._prepare_data()

        # 2. 计算
        self._calculate_adjustments()

        # 3. 先视频变速 因视频变速不准确，有误差，变速后，音频再按实际视频时长做变速
        if (self.should_videorate or self.should_video_speedup) and self.video_for_clips:
            tools.set_process(text=tr('Adjust video speed') + '...', uuid=self.uuid)
            self.had_processed_video_clips, _total_ms = self._video_speeddown()
            logger.debug(f'视频变速处理完毕，有效视频片段:{len(self.had_processed_video_clips)=}个, 片段累计时长:{_total_ms}ms')
            self._concat_video(self.had_processed_video_clips)
            try:
                self.raw_total_time = tools.get_video_duration(self.novoice_mp4)
                logger.debug(f"新视频连接生成完毕，实际总时长: {self.raw_total_time}ms")
            except Exception:
                pass

        # 4. 音频变速
        if self.audio_data:
            tools.set_process(text=tr('Sound speed alignment stage') + '...', uuid=self.uuid)
            self._execute_audio_speedup_rubberband()

        # 5. 音频对齐拼接
        tools.set_process(text=tr('Concatenating final audio'), uuid=self.uuid)
        self._concat_audio_aligned()

        return self.queue_tts

    def _prepare_data(self):
        """数据清洗与预处理"""
        tools.set_process(text=tr("Preparing data"), uuid=self.uuid)

        if self.novoice_mp4_original and tools.vail_file(self.novoice_mp4_original):
            self.raw_total_time = tools.get_video_duration(self.novoice_mp4_original)

        logger.debug(f'原始视频时长：{self.raw_total_time=}ms')

        # 强制第一条字幕开始时间为0
        self.queue_tts[0]['real_sub_duration']=self.queue_tts[0]['end_time']-self.queue_tts[0]['start_time']
        if self.queue_tts[0]['start_time'] > 0:
            self.audio0_left_pad = self.queue_tts[0]['start_time']
            self.queue_tts[0]['start_time'] = 0
            logger.debug(f'第0条字幕开始时间强制设为0，记录偏移 {self.audio0_left_pad=}ms')
        # 如果最后一条结束时间  self.raw_total_time 避免遗漏视频画面
        if self.queue_tts[-1]['end_time']<self.raw_total_time:
            # 视频变速后只保留各字幕区间内的画面，片尾再长也要并入最后一条，否则会被裁掉
            if self.raw_total_time - self.queue_tts[-1]['end_time']>300000 and not (self.should_videorate or self.should_video_speedup):
                logger.error(f'最后一条字幕距离视频结束距离大于 5 分钟，数据异常')
            else:
                # 片尾空白不计入加速倍率，只有一句时已在起点归零前保存了时长。
                last = self.queue_tts[-1]
                last.setdefault('real_sub_duration', last['end_time'] - last['start_time'])
                last['end_time'] = self.raw_total_time
                logger.debug(f'最后一条字幕结束时间强制设为 {self.raw_total_time=}ms')
        elif (self.should_videorate or self.should_video_speedup) and self.queue_tts[-1]['start_time'] < self.raw_total_time < self.queue_tts[-1]['end_time']:
            # 视频慢速时，超出视频末尾的部分没有画面可慢放，截到视频末尾
            logger.debug(f"最后一条字幕结束时间 {self.queue_tts[-1]['end_time']}ms 超出视频时长，强制设为 {self.raw_total_time=}ms")
            self.queue_tts[-1]['end_time'] = self.raw_total_time


        for i, current in enumerate(self.queue_tts):
            # 将字幕开始时间、结束时间，首尾相连,相连之前先保存原始真实字幕区间长度
            if "real_sub_duration" not in current:
                current['real_sub_duration']=current['end_time']-current['start_time']
            if i < len(self.queue_tts) - 1:
                next_sub = self.queue_tts[i + 1]
                current['end_time'] = next_sub['start_time']
            current['start_time_source'] = current['start_time']
            current['end_time_source'] = current['end_time']
            current['dubb_time'] = 0

        for i, current in enumerate(self.queue_tts):
            source_duration = current['end_time_source'] - current['start_time_source']
            # 可用字幕区间时长
            current['source_duration'] = source_duration

            # 设置配音文件时长
            if not tools.vail_file(current.get('filename')):
                dummy_wav = self._create_silen_file(f'place_{i}', source_duration)
                current['filename'] = dummy_wav
                current['dubb_time'] = source_duration
                logger.debug(f"[Prepare] 字幕[{current['line']}] 无配音，生成 {source_duration}ms 静音占位")
            else:
                current['dubb_time'] = len(AudioSegment.from_file(current['filename']))

    def _calculate_adjustments(self):
        """
            计算策略
            音频加速、视频慢速 至少选中了其中一个，或全部选中
        """
        tools.set_process(text=tr("Calculating sync adjustments"), uuid=self.uuid)

        modes = []
        if self.should_audiorate:
            modes.append("音频加速")
        if self.should_videorate:
            modes.append("视频慢速")
        if self.should_video_speedup:
            modes.append("视频加速")
        logger.debug(f"[{'+'.join(modes)}]")
        for i, it in enumerate(self.queue_tts):
            mode_log=""
            source_duration = it['source_duration']
            if source_duration <= 0:
                continue

            dubb_duration = it['dubb_time']  # 实际配音时长
            # 需达到的目标时长
            video_target = source_duration
            audio_target = source_duration

            # 仅音频加速
            if self.should_audiorate and not self.should_videorate and not self.should_video_speedup:
                # 配音大于原字幕时长时，对音频做加速处理，短于时不处理，在合并时末尾加静音
                ratio = 1.0
                if dubb_duration > source_duration:
                    ratio = dubb_duration / source_duration
                    if ratio > self.max_audio_speed_rate:
                        audio_target = int(dubb_duration / self.max_audio_speed_rate)
                    else:
                        audio_target = source_duration
                # 存在音频加速并且不存在视频慢速时，注册音频加速的任务
                # 存在视频慢速时，无论是否选择音频加速，都会强制应用，区别仅在于视频慢速幅度不同
                self.audio_data.append({
                    "filename": it['filename'],
                    "dubb_time": dubb_duration,  # 变速前实际配音时长
                    "target_time": audio_target  # 变速结束后需达到的目标时长
                })
                logger.debug(
                    f'仅音频加速: {dubb_duration=}ms, {audio_target=}ms, ratio={min(ratio, self.max_audio_speed_rate)}')
                continue

            if dubb_duration > source_duration:
                slow_video_no=""
                if self.should_videorate and not self.should_audiorate:
                    video_target = dubb_duration
                    if video_target / source_duration > self.max_video_pts_rate:
                        video_target = int(source_duration * self.max_video_pts_rate)
                elif self.should_videorate and self.should_audiorate:
                    # < 1.2  视频不需要变速，
                    if dubb_duration / source_duration > self.BOTH_MODE_AUDIO_ONLY_THRESHOLD:
                        # 音频加速和视频慢速各自负担一半时间差
                        diff = dubb_duration - source_duration
                        video_target = round(source_duration + (diff / 2))
                        slow_video_no=f" [视频慢速 + 音频加速 各承担一半]"
                    else:
                        slow_video_no=f" [仅音频加速可低于 {self.BOTH_MODE_AUDIO_ONLY_THRESHOLD}, 跳过视频慢速处理]"

                mode_log+=f"[配音大于原区间 考虑 配音加速 + 视频慢速]: 字幕{i} 可用区间: {source_duration}ms, 配音时长: {dubb_duration}ms,目标时长:{video_target}ms,  {slow_video_no}"
            elif 0 < dubb_duration < it['real_sub_duration'] and self.should_video_speedup:
                # 视频加速，需配音小于真实的原字幕区间时长 real_sub_duration
                video_target = max(
                    dubb_duration,
                    math.ceil(source_duration / self.max_video_speedup_rate),
                    # 变速倍数按照 未吸收静音前的原始字幕区间计算，然后照此比例得出应加速到的目标时长，例如 配音2s，原始吸收前字幕6s，当前吸收后9s，实际视频加速应为 6s/2s=3x, 9s/3=3s(实际目标时长达到3s)，而非简单 9s加速到2s，以尽量降低加速幅度
                    math.ceil(source_duration*dubb_duration/it['real_sub_duration'])
                )
                speed_factor = source_duration / video_target
                # Keep the computed value on the same validation path as UI/settings.
                validate_video_speedup_factor(
                    speed_factor, max_factor=self.max_video_speedup_rate
                )
                mode_log += (
                    f"[配音小于原区间 考虑 视频加速]: 字幕{i} 可用区间: {source_duration}ms, real_sub_duration:{it['real_sub_duration']}ms,"
                    f"配音时长: {dubb_duration}ms, 目标时长:{video_target}ms, 视频加速 {speed_factor:.2f}x"
                )
            else:
                mode_log+=f"[无需变速]: 字幕{i} 可用区间: {source_duration}ms, 配音时长: {dubb_duration}ms,"

            if mode_log:
                logger.debug(mode_log)
            # 所有片段均注册,无需视频慢速的则 PTS=1.0
            self.video_for_clips.append({
                "start": it['start_time_source'],  # 需截取的开始时间点
                "end": it['end_time_source'],  # 需截取的结束时间点
                "target_time": video_target,  # 视频变速后需达到的目标时长
                "tts_index": i
            })

    def _execute_audio_speedup_rubberband(self):
        if len(self.audio_data) < 1: return
        all_task = []
        _wok = min(12, len(self.audio_data), max(CPU_NUMS, 1))
        logger.debug(f"[音频加速] 使用{_wok}个进程，处理 {len(self.audio_data)} 个配音片段")
        with ProcessPoolExecutor(max_workers=int(_wok)) as pool:
            for i, d in enumerate(self.audio_data):
                if d['dubb_time'] > d['target_time']:
                    all_task.append(pool.submit(
                        _change_speed_rubberband if HAS_RUBBERBAND and self.audio_speed_rubberband else _precise_speed_up_audio,
                        d['filename'], d['target_time'],i))

            for i, task in enumerate(all_task):
                try:
                    tools.set_process(text=f'Audio {i}/{len(all_task)}', uuid=self.uuid)
                    task.result()
                except Exception:
                    pass

    def _video_speeddown(self):
        data = []
        for i, clip_info in enumerate(self.video_for_clips):
            clip_info['filename'] = Path(self.cache_folder, f"clip_{i}.mp4").as_posix()
            data.append(clip_info)

        if len(data) < 1:
            return [], 0

        all_task = []
        processed_clips = []
        _wok = min(12, len(data), max(CPU_NUMS, 1))
        logger.debug(f'[视频变速] 使用{_wok}个进程处理 {len(data)} 个视频片段')
        with ProcessPoolExecutor(max_workers=int(_wok)) as pool:
            for i, d in enumerate(data):
                all_task.append(
                    pool.submit(_cut_video_get_duration, d, self.novoice_mp4_original, self.preset, self.crf,
                                self.fps_mode))

            for i, task in enumerate(all_task):
                tools.set_process(text=f'Video {i}/{len(all_task)}', uuid=self.uuid)
                try:
                    res = task.result()
                    if res:
                        processed_clips.append(res)
                except Exception as e:
                    logger.error(f"[视频变速] 任务异常: {e}")

        processed_clips.sort(key=lambda x: x.get('tts_index', 0))
        _total_ms = sum([it.get('actual_duration', 0) for it in processed_clips])

        if _total_ms <= 0:
            logger.error('没有生成任何有效视频片段，保留原视频和原时间轴')
            return processed_clips, _total_ms

        if len(processed_clips) != len(self.queue_tts):
            logger.warning(
                f'共 {len(processed_clips)} 个视频切片数量，与原始字幕数量 {len(self.queue_tts)} 不等，可能存在双字幕嵌入匹配错误')

        speedup_indexes = {
            clip['tts_index']
            for clip in self.video_for_clips
            if clip['target_time'] < clip['end'] - clip['start']
        }

        # 首段从 0 开始加速时，片头空白也会缩短。按片内时间比例换算，避免计入片尾误差。
        first = processed_clips[0]
        pts_factor = first.get('pts_factor', 1.0)
        if (self.should_video_speedup and first['tts_index'] == 0 and first['start'] == 0
                and first.get('actual_duration', 0) > 0 and 0 < pts_factor < 1):
            self.audio0_left_pad = round(self.audio0_left_pad * pts_factor)

        # 仅视频慢速：配音不变速，但时间轴同样要以视频片段实际时长为准，否则每条几十毫秒的误差会不断累积
        only_slow_video = not self.should_audiorate and not self.should_video_speedup
        # 片段生成失败的字幕是否保留配音：仅视频慢速时，或有字幕没有片段时(如开始时间相同)保留，其他情况丢弃
        keep_failed_dub = only_slow_video or len(processed_clips) != len(self.queue_tts)

        # 根据 process_clips 实际时长，更新队列
        # 按字幕序号对应片段：开始时间相同的字幕没有片段，不能按位置对应
        self.audio_data = []
        durations = {clip['tts_index']: clip.get('actual_duration', 0) for clip in processed_clips}
        st=0
        for i, it in enumerate(self.queue_tts):
            it['start_time']=st
            actual_duration = durations.get(i, 0)  # 变速结束后需达到的目标时长
            ed=st+actual_duration
            it['end_time']=ed
            if actual_duration > 0 or not keep_failed_dub:
                it['source_duration']=actual_duration
            else:
                # 失败的片段不占用新视频的时间轴，它的配音保持原速，由后面的静音吸收
                it['no_clip']=True
            st=ed

        # Preserve the existing video-slow-only behavior: without audio auto-rate,
        # slow motion must never enqueue an audio speed-up task.
        if only_slow_video:
            return processed_clips, _total_ms

        for i, it in enumerate(self.queue_tts):
            # When audio auto-rate is disabled, only a clip that was actually
            # shortened may need correction for post-encode duration drift.
            # Unchanged 1x clips must not accelerate a longer dub.
            if not self.should_audiorate and i not in speedup_indexes:
                continue
            if it.get('no_clip'):
                continue
            target = it['source_duration']
            if self.should_audiorate and not self.should_videorate:
                # 未启用视频慢速时，开启视频加速不应解除配音加速上限。
                target = max(target, math.ceil(it['dubb_time'] / max(1, self.max_audio_speed_rate)))
            tmp={
                "filename": it['filename'],
                "dubb_time": it['dubb_time'],  # 变速前实际配音时长
                "target_time": target
            }
            self.audio_data.append(tmp)

        return processed_clips, _total_ms

    def _concat_video(self, processed_clips):
        txt_content = []
        valid_cnt = 0
        for clip in processed_clips:
            if clip.get('actual_duration', 0) > 0 and Path(clip['filename']).exists():
                # 切片和清单在同一目录，只写文件名，避免缓存路径中的单引号影响解析。
                name = Path(clip['filename']).name
                txt_content.append(f"file '{name}'")
                valid_cnt += 1
            else:
                logger.error(f"[Video-Concat] 忽略无效片段: {clip=}")

        if valid_cnt == 0:
            logger.error("[Video-Concat] 没有有效片段，跳过拼接")
            return

        concat_list = Path(self.cache_folder, "video_concat.txt").as_posix()
        with open(concat_list, 'w', encoding='utf-8') as f:
            f.write("\n".join(txt_content))

        tools.set_process(text=tr('Concat videos'), uuid=self.uuid)
        output_path = Path(self.cache_folder, "merged_video.mp4").as_posix()
        logger.debug(f"[Video-Concat] 合并 {valid_cnt} 个视频片段 -> {output_path}")

        protxt = f'{self.cache_folder}/concatvideo-{time.time()}.txt'
        self.concat_video_is_end=False
        threading.Thread(target=self._hebing_pro, args=(protxt,tr('Concat videos')), daemon=True).start()

        tools.runffmpeg(['-y',"-progress", protxt, '-f', 'concat', '-safe', '0', '-i', concat_list, '-c', 'copy', output_path], force_cpu=True, cmd_dir=self.cache_folder)
        self.concat_video_is_end=True

        if Path(output_path).exists():
            try:
                os.replace(output_path, self.novoice_mp4)
            except Exception:
                shutil.copy2(output_path, self.novoice_mp4)
            
            self._del_mp4_clip()


    def _hebing_pro(self, protxt,title=""):
            timeout = 0
            while 1:
                if self.concat_video_is_end:
                    return
                timeout += 1
                if timeout > 1200:
                    return
                content = read_last_n_lines(protxt)
                if not content:
                    time.sleep(1)
                    continue

                if content[-1] == 'progress=end':
                    return
                idx = len(content) - 1
                end_time = "00:00:00"
                while idx > 0:
                    if content[idx].startswith('out_time='):
                        end_time = content[idx].split('=')[1].strip()
                        break
                    idx -= 1
                tools.set_process(text=f"{title} {end_time}",uuid=self.uuid)
                time.sleep(1)

    def _del_mp4_clip(self):
        deleted_count = 0
        for f in Path(self.cache_folder).glob('clip_*.mp4'):
            try:
                f.unlink()
                deleted_count += 1
            except OSError as e:
                logger.exception(f"无法删除文件 {f.name}: {e}", exc_info=True)
        logger.debug(f'共删除了 {deleted_count} 个临时视频切片')

    def _concat_audio_aligned(self):
        audio_list = []
        # 对 第0条 配音 特殊处理
        if self.audio0_left_pad > 0:  # 需左侧填充空白
            logger.debug(f'第0条字幕原始左偏移值: {self.audio0_left_pad=}')
            _audio0_ms = len(AudioSegment.from_file(self.queue_tts[0]['filename']))
            _sub_ms = self.queue_tts[0]['end_time']
            if _sub_ms > _audio0_ms:  # 大于音频片段，第0条字幕开始时间应右移
                _start_time = min(_sub_ms - _audio0_ms, self.audio0_left_pad)
                logger.debug(f'第0条字幕需恢复偏移值:{_start_time=}')
                self.queue_tts[0]['start_time'] = _start_time
                self.queue_tts[0]['source_duration'] = self.queue_tts[0]['end_time'] - _start_time

        if self.queue_tts[0]['start_time'] > 0:
            audio_list.append(self._create_silen_file("head_0", self.queue_tts[0]['start_time']))


        _total_ms = self.queue_tts[0]['start_time']
        # 当前字幕区间在视频中的结束时刻
        _slot_end = _total_ms
        for i, it in enumerate(self.queue_tts):
            if it['source_duration'] <= 0:
                continue
            it['start_time'] = _total_ms
            if not it.get('no_clip'):
                _slot_end += it['source_duration']

            if not it['filename'] or not Path(it['filename']).exists():
                it['end_time'] = it['start_time'] + it['source_duration']
                audio_list.append(self._create_silen_file(f"nofilename_{i}", it['source_duration']))
                _total_ms += it['source_duration']
                continue

            seg = AudioSegment.from_file(it['filename'])
            audio_list.append(it['filename'])
            _len = len(seg)
            _total_ms += _len
            it['end_time'] = it['start_time'] + _len

            if _total_ms < _slot_end:
                # 配音在字幕区间内提前结束，添加静音到区间末尾。若前面的配音超出了区间，则由此处静音吸收，避免后续字幕全部延后
                audio_list.append(self._create_silen_file(f"tail_{i}", _slot_end - _total_ms))
                _total_ms = _slot_end

        logger.debug(f'连接音频前，配音音频总时长累计: {_total_ms=}ms , {self.raw_total_time=}ms')
        # 如果音频时长小于视频时长，末尾加静音
        if _total_ms < self.raw_total_time:
            audio_list.append(self._create_silen_file(f"append_video_end", self.raw_total_time - _total_ms))
            _total_ms+=self.raw_total_time - _total_ms

        logger.debug(f'变速处理后，音频片段连接前， 配音总时长: {_total_ms}ms, 视频总时长: {self.raw_total_time}ms')
        self._exec_concat_audio(audio_list)



    def _run_no_rate_change_mode(self):
        # 不变速时直接拼接
        tools.set_process(text=tr("Merging audio (No Speed Change)..."), uuid=self.uuid)

        audio_concat_list = []
        # 配音已统一为 48 kHz。按采样帧而非每句取整后的毫秒拼接，只在写字幕时取整。
        frames_per_ms = self.AUDIO_SAMPLE_RATE // 1000
        total_frames = 0

        def add_silence(name, frames):
            path = Path(self.cache_folder, f"silence_{name}.wav").as_posix()
            AudioSegment(data=bytes(frames * 2 * self.AUDIO_CHANNELS), sample_width=2,
                         frame_rate=self.AUDIO_SAMPLE_RATE, channels=self.AUDIO_CHANNELS).export(path, format="wav")
            audio_concat_list.append(path)

        for i, it in enumerate(self.queue_tts):
            gap = it['start_time'] * frames_per_ms - total_frames
            if not self.remove_silent_mid and gap > 0:
                add_silence(f"gap_{i}", gap)
                total_frames += gap

            start_frame = total_frames
            if tools.vail_file(it.get('filename')):
                audio_concat_list.append(it['filename'])
                dub = AudioSegment.from_file(it['filename'])
                total_frames += round(dub.frame_count() * self.AUDIO_SAMPLE_RATE / dub.frame_rate)
            elif it.get('filename'):
                frames = (it['end_time'] - it['start_time']) * frames_per_ms
                if frames > 0:
                    add_silence(f"sub_{i}", frames)
                    total_frames += frames

            it['end_pos_for_concat'] = round(total_frames / frames_per_ms)
            if self.align_sub_audio:
                it['start_time'] = round(start_frame / frames_per_ms)
                it['end_time'] = it['end_pos_for_concat']

        tail = self.raw_total_time * frames_per_ms - total_frames
        if tail > 0:
            add_silence("tail_end", tail)

        self._exec_concat_audio(audio_concat_list)

    def _create_silen_file(self, name, duration_ms):
        path = Path(self.cache_folder, f"silence_{name}.wav").as_posix()
        duration_ms = max(1, int(duration_ms))
        AudioSegment.silent(duration=duration_ms, frame_rate=self.AUDIO_SAMPLE_RATE) \
            .set_channels(self.AUDIO_CHANNELS) \
            .export(path, format="wav")
        return path

    def _exec_concat_audio(self, file_list):
        if not file_list: return

        concat_txt = Path(self.cache_folder, 'final_audio_concat.txt').as_posix()
        tools.create_concat_txt(file_list, concat_txt=concat_txt)

        temp_wav = Path(self.cache_folder, 'final_audio_temp.wav').as_posix()
        protxt = f'{self.cache_folder}/concataudio-{time.time()}.txt'
        self.concat_video_is_end=False
        threading.Thread(target=self._hebing_pro, args=(protxt,tr('Concatenating final audio')), daemon=True).start()
        # 强制使用 cache_folder 作为 cwd，避免相对路径问题
        cmd = ['-y', "-progress",protxt,'-f', 'concat', '-safe', '0', '-i', concat_txt, '-c:a', 'copy', temp_wav]
        tools.runffmpeg(cmd, force_cpu=True, cmd_dir=self.cache_folder)
        self.concat_video_is_end=True
        if Path(temp_wav).exists():
            _last_len = len(AudioSegment.from_file(temp_wav, format="wav"))
            try:
                os.replace(temp_wav, self.target_audio)
            except Exception:
                shutil.copy2(temp_wav, os.path.normpath(self.target_audio))
                
            logger.debug(f"音频片段连接后，实际时长 {_last_len}ms, 已生成到: {self.target_audio}")
        else:
            logger.error("音频片段连接失败")
            _last_len = 0
        return _last_len  # 返回音频长度 ms


# 专门针对 文字配音 单独处理
class TtsSpeedRate(SpeedRate):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.should_videorate = False
        self.max_audio_speed_rate = 50

    def run(self):
        if not self.should_audiorate:
            logger.debug("[SpeedRate] 未启用变速，进入普通拼接模式。")
            self._run_no_rate_change_mode()
            return self.queue_tts
        # 删除时间轴不合法的
        self.queue_tts = [it for it in self.queue_tts if it['end_time'] - it['start_time'] > 0]
        logger.debug("[SpeedRate] 启用变速，进入对齐模式。")
        # 1. 预处理
        self._prepare_data()
        # 2. 计算
        self._calculate_adjustments()
        # 3. 音频变速
        if self.audio_data:
            tools.set_process(text='Processing audio speed...', uuid=self.uuid)
            self._execute_audio_speedup_rubberband()

        tools.set_process(text='Concatenating final audio...', uuid=self.uuid)
        self._concat_audio_aligned()

        return self.queue_tts

    def _prepare_data(self):
        """数据清洗与预处理"""
        tools.set_process(text="Preparing data...", uuid=self.uuid)

        _len = len(self.queue_tts)
        for i in range(_len):
            current = self.queue_tts[i]
            if i < _len - 1:
                current['end_time'] = self.queue_tts[i + 1]['start_time']

            current['source_duration'] = current['end_time'] - current['start_time']

            # 检查配音文件
            if not tools.vail_file(current.get('filename')):
                # 生成占位静音
                dummy_wav = self._create_silen_file(f'place_{i}', current['source_duration'])
                current['filename'] = dummy_wav
                current['dubb_time'] = current['source_duration']
                logger.debug(f"[Prepare] 字幕[{current['line']}] 无配音，生成 {current['source_duration']}ms 静音占位")
            else:
                current['dubb_time'] = len(AudioSegment.from_file(current['filename']))

    def _calculate_adjustments(self):
        """计算策略"""
        tools.set_process(text="Calculating sync adjustments...", uuid=self.uuid)

        for i, it in enumerate(self.queue_tts):
            source_dur = it['source_duration']
            dubb_dur = it['dubb_time']
            if dubb_dur <= 0 or source_dur <= 0:
                continue
            audio_target = dubb_dur

            mode_log = f"[为字幕配音] {i=}"
            if dubb_dur > source_dur:
                self.audio_data.append({
                    "filename": it['filename'],
                    "dubb_time": dubb_dur,
                    "target_time": source_dur  # 不限制，强制加速到对齐
                })

            logger.debug(
                f"[Calc] Mode={mode_log} Line={it['line']} | Source_duration={source_dur} Dubb_duration={dubb_dur} -> TargetA={audio_target}")

    def _concat_audio_aligned(self):
        logger.debug("[Audio] 开始对齐拼接...")

        audio_concat_list = []
        # 已拼接音频的总时长
        _total_ms = 0

        # 恢复原始时间轴
        for i, it in enumerate(self.queue_tts):
            # 添加前导静音
            if i == 0 and it['start_time'] > 0:
                audio_concat_list.append(self._create_silen_file(f"gap_{i}", it['start_time']))
                _total_ms = it['start_time']

            # 真实配音时长
            if it.get('filename') and Path(it['filename']).exists():
                audio_concat_list.append(it['filename'])
                dubb_len = len(AudioSegment.from_file(it['filename']))
            else:
                audio_concat_list.append(self._create_silen_file(f"sub_{i}", it['source_duration']))
                dubb_len = it['source_duration']
            _total_ms += dubb_len
            # 配音在字幕区间结束前播完，添加静音到区间末尾。开始时间相同的字幕没有可用区间，其配音超出的时长由此处静音吸收，避免后续配音全部延后
            if _total_ms < it['end_time']:
                audio_concat_list.append(self._create_silen_file(f"end_{i}", it['end_time'] - _total_ms))
                _total_ms = it['end_time']
        self._exec_concat_audio(audio_concat_list)
