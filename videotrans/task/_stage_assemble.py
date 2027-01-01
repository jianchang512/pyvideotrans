import glob
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import threading
from pathlib import Path

from videotrans import translator
from videotrans.task.cli_vtv_output import check_task_output, record_task_output
from videotrans.configure.config import tr, app_cfg, settings, logger
from videotrans.configure.excepts import VideoTransError, FFmpegError
from videotrans.util._ffmpeg_runner import add_custom_params
from videotrans.util.help_ffmpeg import get_video_codec, get_audio_time, runffmpeg, get_video_duration
from videotrans.util.help_misc import vail_file, read_last_n_lines, is_novoice_mp4


def _dub_tail_filter(video, video_ms, audio_ms) -> str:
    """在渲染硬字幕之前补画面，避免顺延到片尾之后的字幕消失。"""
    from videotrans.util.help_ffmpeg import runffprobe

    # 变帧率视频的末帧可能晚于流时长，带剪辑列表的 MP4 帧数也可能包含已裁掉的帧。
    # 从片尾附近的关键帧开始检查显示时间，避免 trim 截掉原画面。
    try:
        info = json.loads(runffprobe([
            '-v', 'error', '-select_streams', 'v:0', '-read_intervals', f'{video_ms / 1000:.3f}%',
            '-show_entries', 'packet=pts_time:format=start_time', '-of', 'json', video
        ]))
        start = float(info['format']['start_time'])
        last_pts = max(float(p['pts_time']) for p in info['packets'])
        last_ms = round((last_pts - start) * 1000)
    except (FFmpegError, KeyError, TypeError, ValueError, OverflowError) as e:
        logger.error(f'无法确认末帧时间，跳过硬字幕补帧: {video_ms=}, {audio_ms=}, {type(e).__name__}')
        return ""

    if not 0 <= last_ms < audio_ms:
        return ""
    end = f"{audio_ms / 1000:.3f}"
    return f"tpad=stop_mode=clone:stop_duration={end},trim=end={end},"


class AssembleMixin:

    def assembling(self) -> None:
        _st=time.time()
        if self._exit() or self.is_audio_trans or self.cfg.app_mode == 'tiqu' or not self.should_hebing:
            return
        self.precent = self.precent + 3 if self.precent < 95 else self.precent
        self.signal(text=tr('kaishihebing'))
        self._join_video_audio_srt()
        logger.debug(f'[音频+字幕+画面合成阶段结束耗时]:{time.time()-_st}s')

    def task_done(self) -> None:
        if self._exit(): return
        self.precent = max(99, self.precent)

        if self.cfg.app_mode == 'tiqu':
            try:
                Path(self.cfg.source_sub).unlink(missing_ok=True)
                Path(self.cfg.target_sub).unlink(missing_ok=True)
            except OSError:
                logger.warning('仅提取模式时，清理中间文件失败，跳过')
            return self.set_end(True)

        if self.is_audio_trans and vail_file(self.cfg.target_wav):
            try:
                audio_out = os.path.normpath(f"{self.cfg.target_dir}/{self.cfg.target_language_code}-{self.cfg.noextname}.wav")
                check_task_output(self, audio_out)
                shutil.copy2(self.cfg.target_wav, audio_out)
                record_task_output(self, audio_out)
            except shutil.SameFileError:
                pass
            return self.set_end(True)

        if not Path(self.cfg.targetdir_mp4).exists():
            return self.set_end(False)

        def _newname(name):
            new_name=name
            while True:
                if not (Path(self.cfg.target_dir).parent / new_name).exists():
                    return new_name
                new_name=f'(1){new_name}'

        if self.cfg.only_out_mp4:
            # 需要移动到父级目录下
            dst  =Path(self.cfg.target_dir).parent
            name = Path(self.cfg.targetdir_mp4).name

            try:
                if (dst / name).exists():
                    dst=dst / _newname(str(name))
                shutil.move(self.cfg.targetdir_mp4, os.path.normpath(dst))
            except OSError as e:
                shutil.copy2(self.cfg.targetdir_mp4, os.path.normpath(dst))
                logger.exception(f'仅输出mp4时清理临时文件移动视频位置出错，跳过 {e}', exc_info=True)
            else:
                if dst.exists():
                    shutil.rmtree(self.cfg.target_dir, ignore_errors=True)
        
        self.set_end(True)


    def _join_video_audio_srt(self) -> None:
        if self._exit() or not self.should_hebing:
            return
        self.signal(text="Checking novoice.mp4...")
        is_novoice_mp4(self.cfg.novoice_mp4, self.uuid)
        if not Path(self.cfg.novoice_mp4).exists():
            raise VideoTransError(f'{self.cfg.novoice_mp4} 不存在')

        if self.should_dubbing and not vail_file(self.cfg.target_wav):
            raise VideoTransError(f"{tr('The audio file does not exist')}:{self.cfg.target_wav}")

        self.precent = min(max(90, self.precent), 98)
        target_m4a = self.cfg.cache_folder + "/will_embed.m4a"
        output_source_output = True
        duration_ms = int(get_video_duration(self.cfg.novoice_mp4))
        if not self.should_dubbing:
            self.signal(text=tr("Get original sound..."))
            self._get_origin_audio(target_m4a,duration_ms)
        else:
            output_source_output = False
            cmd = [
                "-y",
                "-i",
                self.cfg.name,
                "-vn",
                "-b:a", "128k",
                "-c:a",
                "aac",
                self.cfg.source_wav_output
            ]

            def _output():
                nonlocal output_source_output
                try:
                    check_task_output(self, self.cfg.source_wav_output)
                    runffmpeg(cmd)
                    record_task_output(self, self.cfg.source_wav_output)
                except Exception as e:
                    logger.exception(f'单独输出原始视频中音频文件到目标文件夹失败，跳过{e}', exc_info=True)
                finally:
                    output_source_output = True
            threading.Thread(target=_output, daemon=True).start()
            self.signal(text=tr("Check manually added BGM..."))
            self._back_music()
            self.signal(text=tr("Check original BGM..."))
            self._separate()


            _cmd=[
                "-y",
                "-i",
                os.path.basename(self.cfg.target_wav),
                "-ac", "2", "-b:a", "128k", "-c:a", "aac",
                os.path.basename(target_m4a)
            ]
            self.signal(text=tr("Process voiceover for embedding..."))
            runffmpeg(_cmd, cmd_dir=self.cfg.cache_folder)

        check_task_output(self, self.cfg.target_wav_output)
        shutil.copy2(target_m4a, os.path.normpath(self.cfg.target_wav_output))
        record_task_output(self, self.cfg.target_wav_output)
        self.precent = min(max(95, self.precent), 98)
        _video_output_ext = settings.get('out_video_ext', '.mp4')
        subtitles_file, subtitle_langcode = None, None
        if self.cfg.subtitle_type > 0:
            self.signal(text=tr("Organize subtitles for embedding..."))
            subtitles_file, subtitle_langcode = self._process_subtitles()

        if _video_output_ext!='.mp4':
            subtitle_langcode=translator.get_mkv_code(subtitle_langcode)

        audio_ms = get_audio_time(target_m4a)
        a_v_offset=audio_ms-duration_ms
        logger.debug(f'最终合并视频前：音频时长 {audio_ms}ms, 视频时长: {duration_ms}ms ' + (f'，音频大于时长 {a_v_offset}ms, 应实现视频末尾定格' if a_v_offset>0 else ''))
        # 中间处理均为 h264, 若最终输出也是264，可直接 copy
        is_copy_mode = str(self.video_codec_num) == '264'
        is_lossless= is_copy_mode and not self.cfg.video_autorate and not self.cfg.video_speedup and self.cfg.subtitle_type not in [1, 3]
        if is_lossless:
            logger.debug(f'当前原始视频是标准264, 输出也是264，未视频慢速，未嵌入硬字幕，实现无损输出。')

        tmp_target_mp4 = self.cfg.cache_folder + f"/laste_target{_video_output_ext}"


        try:
            protxt = self.cfg.cache_folder + f"/compose{time.time()}.txt"
            protxt_basename = os.path.basename(protxt)
            threading.Thread(target=self._hebing_pro, args=(protxt,), daemon=True).start()

            novoice_mp4_basename = os.path.basename(self.cfg.novoice_mp4)
            target_m4a_basename = os.path.basename(target_m4a)
            tmp_target_mp4_basename = os.path.basename(tmp_target_mp4)

            if not app_cfg.video_codec:
                self.signal(text=tr("Check supported hardware codes..."))
                app_cfg.video_codec = get_video_codec(compat=self.video_codec_num)
            self.signal(text=tr("Video + Subtitles + Dubbing in merge"))
            cmd0 = [
                "-y",
                "-progress",
                protxt_basename
            ]

            cmd1 = [
                "-i",
                novoice_mp4_basename,
                "-i",
                target_m4a_basename
            ]
            enc_qua = ['-crf', f'{settings.get("crf", 23)}', '-preset', settings.get('preset', 'medium')]

            fps_mode=None
            if settings.get('fps_mode')=='cfr':
                fps_mode=["-r",f"{self.video_info['video_fps']}","-fps_mode","cfr"]
            elif self.cfg.video_autorate or self.cfg.video_speedup:
                fps_mode=["-fps_mode","vfr"]
            if self.cfg.subtitle_type not in [1, 3]:
                if self.cfg.subtitle_type in [2, 4]:
                    cmd1.extend(["-i", subtitles_file])
                cmd1.extend([
                    '-map',
                    '0:v',
                    '-map',
                    '1:a'
                ])
                if self.cfg.subtitle_type in [2, 4]:
                    cmd1.extend(['-map', '2:s'])

                cmd1.extend([
                    "-c:v",
                    "copy"  if is_copy_mode else f"libx{self.video_codec_num}",
                    "-c:a",
                    "copy",
                ])
                if self.cfg.subtitle_type in [2, 4]:
                    cmd1.extend([
                        "-c:s",
                        "mov_text" if _video_output_ext == '.mp4' else 'srt',
                        "-metadata:s:s:0",
                        f"language={subtitle_langcode}"
                    ])

                cmd2 = [
                    "-movflags",
                    "+faststart",
                ]
                if fps_mode:
                    cmd2.extend(fps_mode)

                cmd2.extend([tmp_target_mp4_basename])
                if is_copy_mode:
                    logger.debug(f'[最终视频合成]copy模式，无需重新编码:\n{cmd0 + cmd1 + cmd2}')
                    runffmpeg(cmd0 + cmd1 + cmd2, cmd_dir=self.cfg.cache_folder, force_cpu=True)
                elif app_cfg.video_codec.startswith('libx') or settings.get('force_lib'):
                    logger.debug(f'[最终视频合成]不支持硬件编码或指定了强制软编解码:\n{cmd0 + cmd1 + cmd2}')
                    runffmpeg(cmd0 + cmd1 + enc_qua + cmd2, cmd_dir=self.cfg.cache_folder, force_cpu=True)
                else:
                    hw_decode_args, _, vcodec, enc_args = self._get_hard_cfg()
                    cmd1[cmd1.index('-c:v') + 1] = vcodec
                    try:
                        self._subprocess(cmd0 + hw_decode_args + cmd1 + enc_args + cmd2)
                    except Exception as e:
                        cmd1[cmd1.index('-c:v') + 1] = f'libx{self.video_codec_num}'
                        logger.exception(f'硬件处理视频合成失败，回退软编 {e}', exc_info=True)
                        logger.debug(f'cmd=\n{cmd0 + cmd1 + enc_qua + cmd2}')
                        runffmpeg(cmd0 + cmd1 + enc_qua + cmd2, cmd_dir=self.cfg.cache_folder, force_cpu=True)

            else:
                cmd1.append('-filter_complex')
                pad = ""
                if self.should_dubbing and 0 < duration_ms < audio_ms and any(
                    it['end_time'] > duration_ms for it in self.queue_tts
                ):
                    pad = _dub_tail_filter(self.cfg.novoice_mp4, duration_ms, audio_ms)
                subtitle_filter = [f"[0:v]{pad}subtitles=filename='{subtitles_file}'[v_out]"]
                cmd2 = [
                    "-map",
                    "[v_out]",
                    "-map",
                    "1:a",
                    "-c:v",
                    f'libx{self.video_codec_num}',
                    '-c:a',
                    'copy',
                ]
                cmd3 = ["-movflags", "+faststart"]

                if fps_mode:
                    cmd3.extend(fps_mode)
                cmd3.extend([ tmp_target_mp4_basename])
                if app_cfg.video_codec.startswith('libx') or settings.get('force_lib'):
                    logger.debug(f'[最终视频合成]不支持硬件编解码或指定了强制软编解码:\n{cmd0 + cmd1 + cmd2}')
                    runffmpeg(cmd0 + cmd1 + subtitle_filter + cmd2 + enc_qua + cmd3,
                                    cmd_dir=self.cfg.cache_folder, force_cpu=True)
                else:
                    try:
                        hw_decode_args, vf_string, vcodec, enc_args = self._get_hard_cfg(subtitles_file, pad=pad)
                        cmd2[cmd2.index('-c:v') + 1] = vcodec
                        self._subprocess(cmd0 + hw_decode_args + cmd1 + [vf_string] + cmd2 + enc_args + cmd3)
                    except Exception as e:
                        cmd2[cmd2.index('-c:v') + 1] = f'libx{self.video_codec_num}'
                        logger.exception(f'硬件处理视频合成失败，回退软编 {e}', exc_info=True)
                        logger.debug(f'cmd=\n{cmd0 + cmd1 + subtitle_filter + cmd2 + enc_qua + cmd3}')
                        runffmpeg(cmd0 + cmd1 + subtitle_filter + cmd2 + enc_qua + cmd3,
                                        cmd_dir=self.cfg.cache_folder, force_cpu=True)

        except Exception as e:
            raise VideoTransError(tr('Error in embedding the final step of the subtitle dubbing')+str(e)) from e

        if Path(tmp_target_mp4).exists():
            self.cfg.targetdir_mp4=self.cfg.targetdir_mp4[:-4]+_video_output_ext
            try:
                # Windows上超长路径会报错 最多允许259(260)个字符，其中文件名字不允许超过 254(255), 留些冗余
                continue_move=True
                # f"{self.cfg.target_dir}/{self.cfg.noextname}.mp4"
                if platform.system()=='Windows' and  len(self.cfg.targetdir_mp4)>=254:
                    try:
                        translated_path=os.path.normpath(f'{self.cfg.target_dir}/translated{_video_output_ext}')
                        check_task_output(self, translated_path)
                        shutil.move(tmp_target_mp4, translated_path)
                        record_task_output(self, translated_path)
                        self.cfg.targetdir_mp4=translated_path
                        continue_move=False
                    except OSError:
                        logger.warning(f'缩短视频名后移动仍失败:{self.cfg.targetdir_mp4=}')

                if continue_move:
                    check_task_output(self, self.cfg.targetdir_mp4)
                    shutil.move(tmp_target_mp4, os.path.normpath(self.cfg.targetdir_mp4))
                    record_task_output(self, self.cfg.targetdir_mp4)
            except Exception as e:
                logger.exception(e,exc_info=True)
                try:
                    check_task_output(self, self.cfg.targetdir_mp4)
                    shutil.copy2(tmp_target_mp4, os.path.normpath(self.cfg.targetdir_mp4))
                    record_task_output(self, self.cfg.targetdir_mp4)
                except Exception as e:
                    logger.exception(e,exc_info=True)
                    raise VideoTransError(tr('Translation successful but transfer failed.', tmp_target_mp4)) from e

        while output_source_output is not True:
            if app_cfg.exit_soft:return
            time.sleep(1)
        return

    def _get_origin_audio(self, output,duration_ms=0):
        if self.video_info.get('streams_audio', 0) == 0:
            # 原视频没有声音，生成与画面等长的静音，后续仍按有音轨合并画面和字幕
            return runffmpeg([
                "-y",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=r=48000:cl=stereo",
                "-t",
                f"{duration_ms / 1000.0}",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                output
            ])
        cmd = [
            "-y",
            "-i",
            self.cfg.name,
            "-vn"
        ]
        v_a_offset=int(self.video_info['time'])-duration_ms
        if duration_ms>0 and v_a_offset>100:
            cmd.extend(['-af', f'apad=pad_dur={v_a_offset/1000.0}'])

        cmd.extend(['-c:a', 'aac', '-b:a', '128k',output])
        return runffmpeg(cmd)

    def _hebing_pro(self, protxt) -> None:
        while 1:
            if app_cfg.exit_soft or self.hasend or self.uuid in app_cfg.stoped_uuid_set: return
            content = read_last_n_lines(protxt)
            if not content:
                time.sleep(0.5)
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
            self.signal(text=tr('kaishihebing') + f' {end_time}')
            time.sleep(0.5)

    def _get_hard_cfg(self, subtitles_file=None, codec=None, crf=None, *, pad=""):
        os_name = platform.system()
        if not app_cfg.video_codec:
            app_cfg.video_codec = get_video_codec(compat=self.video_codec_num)
        hw_type = app_cfg.video_codec
        logger.debug(f'原始{hw_type=}')

        if '_' in hw_type:
            _hw_type_list = hw_type.lower().split('_')
            if _hw_type_list[0] == 'vaapi':
                hw_type = 'vaapi'
            else:
                hw_type = _hw_type_list[1]

        logger.debug(f'整理后{hw_type=}')

        codec = f'{self.video_codec_num}' if not codec else codec
        vcodec = f"libx{codec}"
        _crf = f'{settings.get("crf", 23) if crf is None else crf}'

        global_args = []
        render = f"{pad}subtitles=filename='{subtitles_file}'"
        vf_string = f"[0:v]{render}[v_out]"

        _preset = settings.get('preset', 'medium')
        if 'fast' in _preset:
            _preset = 'fast'
        elif 'slow' in _preset:
            _preset = 'slow'

        if _preset not in ['fast', 'slow', 'medium']:
            _preset = 'medium'
        enc_args = ['-crf', _crf, '-preset', _preset]

        PRESET_MAP = {
            'nvenc': {'fast': 'p2', 'medium': 'p4', 'slow': 'p7'},
            'qsv': {'fast': 'fast', 'medium': 'medium', 'slow': 'slow'},
            'amf': {'fast': 'speed', 'medium': 'balanced', 'slow': 'quality'},
            'vaapi': {'fast': 'fast', 'medium': 'medium', 'slow': 'slow'},
            'videotoolbox': None
        }

        # CRF 0 表示无损，而 NVENC 的 -cq 0 是自动码率，此时仍用软编
        if hw_type in ['nvenc'] and _crf != '0':
            vcodec = "h264_nvenc" if codec == '264' else "hevc_nvenc"
            enc_args = ['-cq', _crf, '-preset', PRESET_MAP.get('nvenc').get(_preset, 'p4')]
            if settings.get('hw_decode'):
                # 解码后的帧传回内存：帧留在显存时 ffmpeg 无法按元数据旋转画面，手机竖拍视频会横着输出
                global_args = ['-hwaccel', 'cuda']

            return global_args, vf_string, vcodec, enc_args
        if hw_type in ['videotoolbox']:
            vcodec = "h264_videotoolbox" if codec == '264' else "hevc_videotoolbox"
            quality = int(100 - (int(_crf) * 1.4))
            enc_args = ['-q:v', f'{int(max(1, min(quality, 100)))}']
            return global_args, vf_string, vcodec, enc_args

        if hw_type in ['qsv', 'amf', 'vaapi']:
            if os_name == 'Linux':
                devices = glob.glob('/dev/dri/renderD*')
                device = devices[0] if devices else '/dev/dri/renderD128'
                if settings.get('hw_decode'):
                    global_args = ['-hwaccel', 'vaapi', '-hwaccel_device', device, '-hwaccel_output_format', 'vaapi']
                    vf_string = f"[0:v]hwdownload,format=nv12,{render},format=nv12,hwupload[v_out]"
                else:
                    global_args = [
                        '-init_hw_device', f'vaapi=vaapi:{device}'
                    ]
                    vf_string = f"[0:v]{render},format=nv12,hwupload[v_out]"
                vcodec = "h264_vaapi" if codec == '264' else "hevc_vaapi"
                enc_args = ['-qp', _crf, '-preset', PRESET_MAP.get('vaapi').get(_preset, 'medium')]
                return global_args, vf_string, vcodec, enc_args

            if hw_type in ['qsv']:
                vcodec = "h264_qsv" if codec == '264' else "hevc_qsv"
                enc_args = ['-global_quality', _crf, '-preset', PRESET_MAP.get('qsv').get(_preset, 'medium')]
            else:
                vcodec = "h264_amf" if codec == '264' else "hevc_amf"
                enc_args = ['-rc', 'cqp', '-qp_p', _crf, '-qp_i', _crf, '-quality',
                            PRESET_MAP.get('amf').get(_preset, 'balanced')]
            return global_args, vf_string, vcodec, enc_args

        return global_args, vf_string, vcodec, enc_args

    def _subprocess(self, cmd):
        # 与 runffmpeg 一样添加自定义ffmpeg命令参数
        cmd = add_custom_params(cmd)
        logger.debug(f'[尝试硬件编解码执行命令]\n{" ".join(cmd)}\n')
        if app_cfg.exit_soft:
            return
        cmd = ["ffmpeg", "-nostdin"] + cmd

        proc = subprocess.Popen(
            cmd,
            encoding="utf-8",
            errors="ignore",
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            creationflags=(
                subprocess.CREATE_NO_WINDOW if platform.system() == "Windows" else 0
            ),
            cwd=self.cfg.cache_folder,
        )

        _t, _n = 0, 0
        while True:
            try:
                # 内部超时等待 0.1s，同时自动清空缓冲区（无需 sleep）
                stdout, stderr = proc.communicate(timeout=0.1)
                break  # 进程执行完成，跳出循环
            except subprocess.TimeoutExpired:
                _t += 0.1
                _n += 1
                if _n % 10 == 0:
                    self.signal(
                        text=f'Merging  {round(_t, 1)}s'
                    )
                if app_cfg.exit_soft:
                    proc.kill()
                    proc.communicate()
                    return True

        if proc.returncode != 0:
            logger.error(f"尝试使用硬件执行命令出错:{stderr}\n{stdout},{cmd=}")
            raise RuntimeError(f"{stderr},{stdout}")
        return True
