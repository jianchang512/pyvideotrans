import copy
import platform
from pathlib import Path

from PySide6.QtCore import QTimer


from videotrans.configure.config import tr, params, settings, app_cfg,logger
from videotrans.translator import LLM_CONCERT_DICT
from videotrans.util.help_misc import ensure_safe_media_file, is_dir_not_empty, show_error


class WinActionCheckMixin:

    def set_translate_type(self, idx):
        try:
            from videotrans import translator
            t = self.main.target_language.currentText()
            rs = translator.is_allow_translate(translate_type=idx, show_target=t,only_key=False if t not in ['-','No'] else True)
            self.main.show_tips.setText(rs if rs is not True else '')
            translate_model_list,default_model= translator.get_model_list(translate_type=idx)
            if translate_model_list:
                self.main.translate_model_name.setVisible(True)
                self.main.translate_model_name.clear()
                self.main.translate_model_name.addItems(translate_model_list)
                if default_model:
                    self.main.translate_model_name.setCurrentText(default_model)
            else:
                self.main.translate_model_name.setVisible(False)
        except Exception as e:
            show_error(str(e))

    def set_subtitle_type(self, idx):
        if idx < 3:
            self.main.output_srt.hide()
        else:
            self.main.output_srt.setCurrentIndex(2)
            self.main.output_srt.show()

    def shound_translate(self):
        if self.main.target_language.currentText() == '-' or self.main.source_language.currentText() == '-':
            return False
        if self.main.target_language.currentText() == self.main.source_language.currentText():
            return False
        return True

    def check_tts(self):
        from videotrans import tts
        _rs=tts.is_input_api(tts_type=self.main.tts_type.currentIndex())
        if isinstance(_rs,str):
            return show_error(_rs)

        if self.main.target_language.currentText() == '-' and self.main.voice_role.currentText() not in ['No', '', ' ']:
            show_error(tr('wufapeiyin'))
            return False
        return True

    # 开始前确认配音渠道是否支持目标语言，不支持时询问是否继续，避免识别翻译完成后才在配音阶段失败
    def check_tts_lang(self):
        if self.main.voice_role.currentText() in ['No', '', ' ']:
            return True
        from videotrans import translator, recognition, tts
        langcode = translator.get_code(show_text=self.main.target_language.currentText())
        if not langcode or langcode in ['-', 'No']:
            return True
        rs = tts.is_allow_lang(langcode=langcode, tts_type=self.main.tts_type.currentIndex())
        if rs is True:
            return True
        from PySide6.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            self.main,
            tr('may not support'),
            f"{rs}\n\n{tr('Continue dubbing with this TTS channel anyway?')}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        return reply == QMessageBox.StandardButton.Yes

    def check_reccogn(self):
        from videotrans import translator, recognition
        langcode = translator.get_audio_code(show_source=self.main.source_language.currentText())
        recogn_type = self.main.recogn_type.currentIndex()
        model_name = self.main.model_name.currentText()
        res = recognition.is_allow_lang(langcode=langcode, recogn_type=recogn_type, model_name=model_name)
        self.main.show_tips.setText(res if res is not True else '')

        return recognition.is_input_api(recogn_type=recogn_type)

    def check_output(self):
        from PySide6.QtWidgets import QMessageBox
        input_folder = Path(self.queue_mp4[0]).parent
        output_folder = input_folder / '_video_out' if not self.main.target_dir else Path(self.main.target_dir)
        if not output_folder.exists():
            return True

        if self.main.only_out_mp4.isChecked() and input_folder.samefile(output_folder):
            show_error(
                tr("The output directory is not allowed to point to the input directory"))
            return False

        if not self.main.clear_cache.isChecked():
            return True
        for it in self.queue_mp4:
            p = Path(it)
            folder = output_folder / f'{p.stem}-{p.suffix.lower()[1:]}'
            if folder.exists() and is_dir_not_empty(str(folder)):
                reply = QMessageBox.question(
                    self.main,
                    tr("Are you sure the cleanup has been output?"),
                    tr("If you confirm to clean up, all files in the output directory will be deleted. If you manually specify the output directory, please make sure there are no important files in the directory and back it up in advance to avoid data loss.",
                       folder.as_posix()),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No
                )

                if reply != QMessageBox.StandardButton.Yes:
                    return False
                return True
        return True

    def check_name_length(self):
        if platform.system() != 'Windows':
            return True
        from PySide6.QtWidgets import QMessageBox
        for it in self.queue_mp4:
            _itlen = len(it)
            _namelen = len(Path(it).name)
            _total=_itlen+_namelen+12
            if _total >= 254:
                reply = QMessageBox.question(
                    self.main,
                    tr("The filename is too long"),
                    tr("Filename length check", _namelen, _itlen,_total) + f"\n\n{it}",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No
                )

                if reply != QMessageBox.StandardButton.Yes:
                    return False
                return True
        return True

    def check_start(self):
        from videotrans import recognition, translator,tts
        if app_cfg.current_status == 'ing':
            self.update_status('stop')
            return
        self.main.startbtn.setDisabled(True)
        self.cfg = {}
        app_cfg.line_roles = {}
        self.is_render = False
        app_cfg.set_countdown(int(float(settings.get('countdown_sec', 1))))

        if len(self.queue_mp4) < 1:
            show_error(tr("Video file must be selected"))
            self.main.startbtn.setDisabled(False)
            return

        self.cfg['translate_type'] = self.main.translate_type.currentIndex()
        self.cfg['source_language'] = self.main.source_language.currentText()
        self.cfg['target_language'] = self.main.target_language.currentText()
        # 直接返回 LANG_CODE 的键作为标识，真实目标语言名称在  runner 入口获取
        self.cfg['source_language_code'] = translator.get_code(show_text=self.cfg['source_language'])
        self.cfg['target_language_code'] = translator.get_code(show_text=self.cfg['target_language'])


        self.cfg['clear_cache'] = self.main.clear_cache.isChecked()
        self.cfg['only_out_mp4'] = self.main.only_out_mp4.isChecked()
        self.cfg['fix_punc'] = self.main.fix_punc.currentIndex()

        self.cfg['tts_type'] = self.main.tts_type.currentIndex()
        self.cfg['voice_role'] = self.main.voice_role.currentText()
        try:
            volume = int(self.main.volume_rate.value())
            pitch = int(self.main.pitch_rate.value())
        except (ValueError, TypeError):
            volume = 0
            pitch = 0
        self.cfg['volume'] = f'+{volume}%' if volume >= 0 else f'{volume}%'
        self.cfg['pitch'] = f'+{pitch}Hz' if pitch >= 0 else f'{pitch}Hz'

        recogn_type = self.main.recogn_type.currentIndex()
        self.cfg['recogn_type'] = recogn_type
        if recogn_type == recognition.Faster_Whisper_XXL and not self.show_xxl_select():
            self.main.startbtn.setDisabled(False)
            return
        self.cfg['model_name'] = self.main.model_name.currentText() if recogn_type in recognition.ALLOW_CHANGE_MODEL else None
        self.cfg['remove_noise'] = self.main.remove_noise.isChecked()
        self.cfg['noise_model'] = self.main.noise_model.currentText()

        self.cfg['subtitle_type'] = self.main.subtitle_type.currentIndex()

        self.cfg['voice_rate'] = self.main.voice_rate.value()
        try:
            voice_rate = int(self.main.voice_rate.value())
        except (TypeError, ValueError):
            voice_rate = 0
        self.cfg['voice_rate'] = f"+{voice_rate}%" if voice_rate >= 0 else f"{voice_rate}%"
        self.cfg['voice_autorate'] = self.main.voice_autorate.isChecked()
        self.cfg['video_autorate'] = self.main.video_autorate.isChecked()
        self.cfg['video_speedup'] = self.main.video_speedup.isChecked()

        self.cfg['is_separate'] = self.main.is_separate.isChecked()
        self.cfg['embed_bgm'] = self.main.embed_bgm.isChecked()
        self.cfg['background_music'] = self.main.back_audio.text().strip()
        self.cfg['enable_diariz'] = self.main.enable_diariz.isChecked()
        self.cfg['recogn2pass'] = self.main.recogn2pass.isChecked()
        self.cfg['nums_diariz'] = self.main.nums_diariz.currentIndex()

        if self.check_reccogn() is not True:
            self.main.startbtn.setDisabled(False)
            return

        if self.shound_translate():
            rs=translator.is_allow_translate(
                translate_type=self.cfg['translate_type'],
                show_target=self.main.target_language.currentText())

            self.main.show_tips.setText(rs if rs is not True else '')


        if self.check_tts() is not True:
            self.main.tts_type.setCurrentIndex(0)
            self.main.startbtn.setDisabled(False)
            return

        if self.check_tts_lang() is not True:
            self.main.startbtn.setDisabled(False)
            return

        self.cfg['rephrase'] = self.main.rephrase.isChecked()
        self.cfg['is_cuda'] = self.main.is_cuda.isChecked()

        self.cfg['remove_silent_mid'] = False
        self.cfg['align_sub_audio'] = True
        if not self.cfg['voice_autorate'] and not self.cfg['video_autorate'] and not self.cfg['video_speedup']:
            self.cfg['remove_silent_mid'] = self.main.remove_silent_mid.isChecked()
            self.cfg['align_sub_audio'] = self.main.align_sub_audio.isChecked()

        if self.main.app_mode == 'biaozhun' and not self.cfg.get('target_language_code') and self.cfg['subtitle_type'] > 0:
            self.main.startbtn.setDisabled(False)
            return show_error(
                tr("Target language must be selected to embed subtitles"))

        if self.check_name() is not True:
            self.main.startbtn.setDisabled(False)
            return

        if self.main.rephrase.isChecked():
            try:
                ai_type = settings.get('llm_ai_type', 1)
                ai_dict=LLM_CONCERT_DICT[ai_type]
                api_key=params.get(ai_dict['api_key_name'])

                if not api_key:
                    self.main.startbtn.setDisabled(False)
                    show_error(tr('llmduanju',ai_dict['name']))
                    return
            except Exception as e:
                logger.exception(f'校验LLM纠错设置时出错:{e}',exc_info=True)

        if self.check_name_length() is not True:
            self.main.startbtn.setDisabled(False)
            return
        if self.check_output() is not True:
            self.main.startbtn.setDisabled(False)
            return

        self.set_mode()
        self.cfg['app_mode'] = self.main.app_mode
        self.cfg['output_srt'] = self.main.output_srt.currentIndex()

        if self.main.recogn_type.currentIndex() == recognition.FASTER_WHISPER or self.main.app_mode == 'biaozhun':
            self.cfg['loop_backaudio'] = self.main.is_loop_bgm.currentIndex()
            try:
                self.cfg['backaudio_volume'] = float(self.main.bgmvolume.text())
            except (TypeError, ValueError):
                pass
        if self.main.tts_type.currentIndex()==tts.AUDIOCPP_TTS:
            params["audiocpp_model"] = self.main.tts_model.currentText()

        self.cfg['tts_model_name'] = self.main.tts_model.currentText()
        self.cfg['translate_model_name'] = self.main.translate_model_name.currentText()
        self.cfg['uvr_model']=self.main.bgm_model.currentText()
        self.cfg['speaker_model']=self.main.speaker_model.currentText()

        params.getset_params(self.cfg| {"select_file_type": self.main.select_file_type.isChecked()})
        params.save()

        self.delete_process()
        self.update_status('ing')
        settings['aisendsrt'] = self.main.aisendsrt.isChecked()
        settings['proxy'] = self.main.proxy.text().strip()
        settings.save()

        self._disabled_button(True)
        self.main.startbtn.setDisabled(False)
        self.retry_queue_mp4 = []
        self.uuid_queue_mp4 = {}

        self.main.retrybtn.setVisible(False)
        # 删除每个name文件中的  % *?" 等特殊符号
        self._rename_video()
        QTimer.singleShot(10,self.create_btns)

    # 重命名，移除原始文件名中的 %?*" 等，避免后续报错
    def _rename_video(self):
        _del=r'[%?*"\|<>:]'
        for i,it in enumerate(self.queue_mp4):
            self.queue_mp4[i]=ensure_safe_media_file(it)
