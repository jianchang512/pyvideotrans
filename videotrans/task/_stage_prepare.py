import time,re,json,shutil,os
from pathlib import Path

from videotrans.task.cli_vtv_output import check_task_output, record_task_output
from videotrans.configure.config import tr, app_cfg, settings, logger, params
from videotrans.configure.excepts import VideoTransError
from videotrans.task.simple_runnable_qt import run_in_threadpool
from videotrans.util.help_ffmpeg import get_video_info, runffmpeg
from videotrans.util.help_misc import vail_file
from videotrans.util.help_srt import get_srt_from_list,get_subtitle_from_srt

class PrepareMixin:

    def prepare(self) -> None:
        _st=time.time()
        if self._exit(): return
        self.signal(text=tr("Hold on a monment..."))
        Path(self.cfg.cache_folder).mkdir(parents=True, exist_ok=True)
        Path(self.cfg.target_dir).mkdir(parents=True, exist_ok=True)

        # 仅为因同名冲突移入缓存的字幕复用已有文件。例如 en.mp4 英译德， 提取并翻译模式下将生成 en.srt(翻译后字幕视频同名),en-en.srt(识别后未翻译字幕 视频名加原语言代码)
        # 若上次已生成 en-en.srt（原文）和 en.srt（译文），优先复用 en-en.srt。
        # 若只有预载的 en.srt，复制到缓存并标记，在输出目录保存译文时改用 en-de.srt。
        if self.cfg.app_mode == 'tiqu':
            published = Path(self.cfg.target_dir) / f"{self.cfg.noextname}.srt"
            original = Path(self.cfg.target_dir) / f"{self.cfg.noextname}-{self.cfg.source_language_code}.srt"
            for subtitle in (self.cfg.source_sub, self.cfg.target_sub):
                cached = Path(subtitle)
                if cached.parent != Path(self.cfg.cache_folder) or vail_file(cached):
                    continue
                supplied = Path(self.cfg.target_dir) / cached.name
                if subtitle == self.cfg.source_sub and vail_file(original):
                    supplied = original
                if vail_file(supplied):
                    shutil.copy2(supplied, cached)
                    if (subtitle == self.cfg.source_sub and published.exists()
                            and supplied.samefile(published)):
                        self._extraction_source_from_output = True

        for path in (self.cfg.source_sub, self.cfg.target_sub, self.cfg.targetdir_mp4):
            check_task_output(self, path)
        self._unlink_size0([self.cfg.source_sub, self.cfg.target_sub, self.cfg.targetdir_mp4])
        self.video_info = get_video_info(self.cfg.name)
        self.video_time = self.video_info['time']
        logger.debug(f'原始输入文件信息:{self.video_info=}')
        audio_stream_len = self.video_info.get('streams_audio', 0)

        if self.video_info.get('video_streams', 0) < 1 and not self.is_audio_trans and self.cfg.app_mode != 'tiqu':
            raise VideoTransError(
                tr('The video file {} does not contain valid video data and cannot be processed.', self.cfg.name))

        if audio_stream_len < 1 and not vail_file(self.cfg.source_sub):
            raise VideoTransError(
                tr('There is no valid audio in the file {} and it cannot be processed. Please play it manually to confirm that there is sound.',
                   self.cfg.name))

        if self.video_info['video_codec_name'] == 'h264' and self.video_info['color'] == 'yuv420p':
            self.is_copy_video = True

        raw_vocal = f"{self.cfg.target_dir}/vocal.wav"
        if vail_file(raw_vocal):
            shutil.copy2(raw_vocal, os.path.normpath(self.cfg.vocal))

        raw_instrument = f"{self.cfg.target_dir}/instrument.wav"
        if vail_file(raw_instrument):
            shutil.copy2(raw_instrument, os.path.normpath(self.cfg.instrument))

        if not self.is_audio_trans and self.cfg.app_mode != 'tiqu':
            app_cfg.queue_novice[self.uuid] = 'ing'
            if not self.is_copy_video:
                self.signal(text=tr("Video needs transcoded and take a long time.."))
            run_in_threadpool(self._split_novoice_byraw)
        else:
            app_cfg.queue_novice[self.uuid] = 'end'

        if audio_stream_len > 0 and self.cfg.is_separate and (
                not vail_file(self.cfg.vocal) or not vail_file(self.cfg.instrument)):
            self.signal(text=tr('Separating background music'))
            try:
                self._split_audio_byraw(True)
            except Exception as e:
                logger.exception(f'分离人声背景声失败，跳过 {e}', exc_info=True)
            finally:
                if not vail_file(self.cfg.vocal) or not vail_file(self.cfg.instrument):
                    self.cfg.is_separate = False

        if audio_stream_len > 0 and not vail_file(self.cfg.source_wav) and vail_file(self.cfg.vocal):
            cmd = [
                "-y",
                "-i",
                self.cfg.vocal,
                "-ac",
                "1",
                "-ar",
                "16000",
                "-c:a",
                "pcm_s16le",
                self.cfg.source_wav
            ]
            try:
                logger.debug(f'存在单独的人声文件 vocal.wav, 使用此作为语音识别原始音频')
                runffmpeg(cmd)
            except Exception as e:
                logger.exception(f'将 人声文件 转为 16000 source_wav 时失败 {e}', exc_info=True)

        if audio_stream_len > 0 and not vail_file(self.cfg.source_wav):
            self._split_audio_byraw()
        if self.cfg.vocal and Path(self.cfg.vocal).exists():
            self.clone_ref = self.cfg.vocal

        # 如果存在原始字幕，并且字幕第一条开头存在说话人标识，提取出说话人
        if vail_file(self.cfg.source_sub):
            try:
                source_srt_list = get_subtitle_from_srt(self.cfg.source_sub, is_file=True)
                if source_srt_list:
                    spk_list=[]
                    edge_line=len(source_srt_list)/3
                    no_speak_line=0
                    for i,it in enumerate(source_srt_list):
                        # 无说话人的行多于 1/3 时，停止提取说话人
                        if no_speak_line>=edge_line:
                            spk_list=[]
                            break
                        groups=re.search(r'^\[(.*?)]',it['text'].strip(),flags=re.I)
                        if not groups:
                            if i==0: break
                            no_speak_line+=1
                            if i>0 and spk_list:
                                spk_list.append(spk_list[0])
                        else:
                            spk_list.append(groups.group(1))
                            # 从字幕中删掉说话人标识
                            p=rf"^\[{re.escape(groups.group(1))}\]"
                            it['text']=re.sub(p,'',it['text'])
                    if spk_list:
                        speaker_file = Path(self.cfg.target_dir) / "speaker.json"
                        check_task_output(self, speaker_file)
                        speaker_file.write_text(json.dumps(spk_list), encoding='utf-8')
                        record_task_output(self, speaker_file)
                        txt = get_srt_from_list(source_srt_list)
                        check_task_output(self, self.cfg.source_sub)
                        with open(self.cfg.source_sub, "w", encoding="utf-8", errors="ignore") as f:
                            f.write(txt)
                        record_task_output(self, self.cfg.source_sub)
            except Exception as e:
                logger.exception(f'从原始字幕中提取出说话人并删除标识后保存失败:{e}',exc_info=True)

        
        
        # 如果目标文件夹中存在 shibie.wav，则转为 ac 1 16000 wav 并直接使用其作为 语音识别音频，以及 克隆音频
        if not self.is_audio_trans and Path(f"{self.cfg.target_dir}/shibie.wav").exists():
            runffmpeg([
                "-y",
                "-i",
                f"{self.cfg.target_dir}/shibie.wav",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-c:a",
                "pcm_s16le",
                self.cfg.source_wav
            ])
            self.clone_ref=self.cfg.source_wav
            # 不再进行降噪
            self.cfg.remove_noise=False
        
        self.signal(text=tr('endfenliyinpin'))
        logger.debug(f'[预处理阶段结束耗时]:{time.time()-_st}s')

    def _split_novoice_byraw(self):
        import os
        from videotrans.configure.config import settings
        cmd = [
            "-y",
            "-fflags",
            "+genpts",
            "-i",
            self.cfg.name,
            "-an",
            "-c:v",
            "copy" if self.is_copy_video else f"libx264"
        ]
        _name = os.path.basename(self.cfg.novoice_mp4)
        enc_qua = [] if self.is_copy_video else ['-crf', '18']
        # 4:2:0 的 H.264 要求宽高为偶数，VP9、AV1 等视频可能是奇数，重新编码时裁掉右侧、底部多出的 1 像素
        # -c:v copy 时不能使用 -vf，此时 even 必须为 []
        odd_size = self.video_info.get('width', 0) % 2 or self.video_info.get('height', 0) % 2
        even = [] if self.is_copy_video or not odd_size else ['-vf', 'crop=trunc(iw/2)*2:trunc(ih/2)*2:0:0']
        if self.is_copy_video or settings.get('force_lib'):
            return runffmpeg(cmd + even + enc_qua + [_name], noextname=self.uuid, cmd_dir=self.cfg.cache_folder)

        try:
            # 与上面的软编码一样用质量 18。不带质量参数时编码器按默认值编码：libx264 为 crf 23，h264_nvenc 固定 2Mbps
            hw_decode_args, _, vcodec, enc_args = self._get_hard_cfg(codec="264", crf=18)
            if vcodec == 'libx264':
                enc_args = enc_qua
            cmd = [
                "-y",
                "-fflags",
                "+genpts",
            ]
            # 奇数尺寸不用显卡解码：NVDEC 把画面补成偶数尺寸，上面的裁剪去不掉补出的绿边
            cmd += [] if even else hw_decode_args

            cmd += [
                "-i",
                self.cfg.name,
                "-an",
                *even,
                "-c:v",
                vcodec,
                *enc_args,
                _name
            ]
            self._subprocess(cmd)
            app_cfg.queue_novice[self.uuid] = 'end'
        except Exception as e:
            logger.exception(f'硬件分离无声视频失败,尝试软分离 {e}', exc_info=True)
            return runffmpeg([
                "-y",
                "-fflags",
                "+genpts",
                "-i",
                self.cfg.name,
                "-an",
                *even,
                "-c:v",
                "libx264",
                *enc_qua,
                _name
            ], noextname=self.uuid, cmd_dir=self.cfg.cache_folder, force_cpu=True)

    def _split_audio_byraw(self, is_separate=False):
        cmd = [
            "-y",
            "-i",
            self.cfg.name,
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            self.cfg.source_wav
        ]
        rs = runffmpeg(cmd)
        if not is_separate:
            return rs

        tmpfile = self.cfg.cache_folder + "/441000_ac2_raw.wav"
        runffmpeg([
            "-y",
            "-i",
            self.cfg.name,
            "-vn",
            "-ac",
            "2",
            "-ar",
            "44100",
            "-c:a",
            "pcm_s16le",
            tmpfile
        ])

        if vail_file(self.cfg.vocal) and vail_file(self.cfg.instrument):
            return

        title = tr('Separating vocals and background music, which may take a longer time')
        from videotrans.process.prepare_audio import vocal_bgm
        kw = {"input_file": tmpfile, "vocal_file": self.cfg.vocal, "instr_file": self.cfg.instrument,
              "uvr_model": self.cfg.uvr_model,"is_cuda":self.cfg.is_cuda}
        try:
            if self.cfg.uvr_model in ['mel_band_roformer','bs_roformer']:
                from videotrans.util.help_audiocpp import download_audiocpp_check
                from videotrans.configure.constants import IS_MAC_INTEL
                from videotrans.util.gpus import cpp_device
                download_audiocpp_check(callback=self._process_callback)
                kw['device_name']= 'cpu' if IS_MAC_INTEL else cpp_device(is_cuda=self.cfg.is_cuda)

            rs = self._new_process(callback=vocal_bgm, title=title, kwargs=kw)
            if rs and vail_file(self.cfg.vocal) and vail_file(self.cfg.instrument):
                cmd = [
                    "-y",
                    "-i",
                    self.cfg.vocal,
                    "-ac",
                    "1",
                    "-ar",
                    "16000",
                    "-c:a",
                    "pcm_s16le",
                    '-af',
                    "volume=1.5",
                    self.cfg.source_wav
                ]
                runffmpeg(cmd)
                vocal_out = os.path.normpath(f'{self.cfg.target_dir}/vocal.wav')
                instrument_out = os.path.normpath(f'{self.cfg.target_dir}/instrument.wav')
                check_task_output(self, vocal_out)
                shutil.copy2(self.cfg.vocal, vocal_out)
                record_task_output(self, vocal_out)
                check_task_output(self, instrument_out)
                shutil.copy2(self.cfg.instrument, instrument_out)
                record_task_output(self, instrument_out)
        except Exception as e:
            logger.exception(f'人声背景声分离失败，静默跳过 {e}', exc_info=True)

