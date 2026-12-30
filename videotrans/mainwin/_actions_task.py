import platform
import re
from pathlib import Path
from typing import Union

from PySide6 import QtWidgets
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QMessageBox

from videotrans.configure import constants
from videotrans.configure.config import tr, app_cfg,TEMP_ROOT
from videotrans.task.taskcfg import InputFile, SignMsg




class WinActionTaskMixin:

    def create_btns(self):
        from videotrans.util.help_ffmpeg import format_video
        from videotrans.util.help_misc import show_error
        self.main.show_tips.setText(tr('Creating progress bar, please wait'))
        target_dir = (Path(
            self.queue_mp4[0]).parent / '_video_out').as_posix() if not self.main.target_dir else self.main.target_dir
        self.obj_list = []

        forbid_names = []
        for video_path in self.queue_mp4:
            obj: InputFile = format_video(video_path, target_dir)
            if platform.system() == "Windows" and re.search(r'[?:<>*|/"]', obj['basename']):
                forbid_names.append(obj['basename'])
                continue
            self.obj_list.append(obj)

        if forbid_names:
            self.update_status("stop")
            show_error(tr('win-forbid-name', '?:<>*|/"') + "\n" + ("\n".join(forbid_names)))
            return

        self.cfg.update(
            {'app_mode': self.main.app_mode}
        )

        is_editable=self.main.app_mode not in ['tiqu'] and len(self.obj_list) == 1
        for obj in self.obj_list:
            self.add_process_btn(
                    target_dir=Path(obj['target_dir']).as_posix() if self.cfg.get('app_mode') == 'tiqu' or not self.cfg.get(
                        'only_out_mp4') else target_dir,
                    name=obj['name'],
                    uuid=obj['uuid'],
                    show_delbtn=not is_editable# 非单视频模式才有删除按钮
                )
            self.uuid_queue_mp4[obj['uuid']] = (obj['name'], target_dir)
        self.main.show_tips.setText('')
        if is_editable:
            self.cfg['batch']=False
            from videotrans.task.only_one import Worker
            task = Worker(
                parent=self.main,
                file=self.obj_list[0],
                cfg=self.cfg
            )
            task.uito.connect(self.update_data)
            task.start()
            return

        from videotrans.task.mult_video import MultVideo
        task = MultVideo(parent=self.main, cfg=self.cfg, input_file_list=self.obj_list)
        task.start()

    def retry(self):
        from videotrans.util.help_ffmpeg import format_video
        if not self.retry_queue_mp4:
            self.main.retrybtn.setVisible(False)
            return
        self.edit_action='edit_subtitle_source'
        self._disabled_button(True)
        self.main.retrybtn.setVisible(False)
        self.delete_process()
        self.update_status('ing')
        self.obj_list = []

        for v in self.retry_queue_mp4:
            obj: InputFile = format_video(v.get('name'), v.get('target_dir'))
            self.obj_list.append(obj)
            self.add_process_btn(
                target_dir=Path(obj['target_dir']).as_posix() if self.cfg.get('app_mode') == 'tiqu' or not self.cfg.get(
                    'only_out_mp4') else v.get('target_dir'),
                name=obj['name'],
                uuid=obj['uuid'],
                show_delbtn=True
            )

        self.cfg['clear_cache'] = False
        self.cfg['batch'] = True
        from videotrans.task.mult_video import MultVideo
        task = MultVideo(parent=self.main, cfg=self.cfg, input_file_list=self.obj_list)
        task.start()
        self.main.startbtn.setDisabled(False)
        self.retry_queue_mp4 = []

    def add_process_btn(self, *, target_dir: str = None, name: str = None, uuid=None,show_delbtn=False):
        from videotrans.component.progressbar import ClickableProgressBar
        # 非提取模式，并且多个视频，显式删除按钮
        clickable_progress_bar = ClickableProgressBar(self)
        clickable_progress_bar.progress_bar.setValue(0)
        clickable_progress_bar.setText(tr("waitforstart"))
        clickable_progress_bar.setMinimumSize(500, 50)

        clickable_progress_bar.setToolTip(tr('mubiao'))
        if self.cfg.get('app_mode') == 'tiqu' and self.cfg.get('copysrt_rawvideo'):
            target_dir = Path(name).parent.as_posix()

        clickable_progress_bar.setTarget(
            target_dir=target_dir,
            name=name
        )
        clickable_progress_bar.setCursor(Qt.PointingHandCursor)
        if show_delbtn:
            h=QtWidgets.QHBoxLayout()
            delbtn=QtWidgets.QPushButton()
            delbtn.setText('\u2715')
            delbtn.setToolTip(tr('Del task'))
            delbtn.setCursor(Qt.PointingHandCursor)
            delbtn.clicked.connect(lambda :self._del_task(uuid))
            self.delbtns[uuid]=delbtn
            h.addWidget(clickable_progress_bar)
            h.addWidget(delbtn)
            self.main.processlayout.addLayout(h)
        else:
            self.main.processlayout.addWidget(clickable_progress_bar)
        if uuid:
            self.processbtns[uuid] = clickable_progress_bar

    def _del_task(self,uuid):
        if not uuid:return
        reply = QMessageBox.question(
                    self.main,
                    tr("Delete and stop the task"),
                    tr("Delete and stop the task"),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        with app_cfg.batch_lock:
            app_cfg.batch_pending_uuids.discard(uuid)
            app_cfg.stoped_uuid_set.add(uuid)
            Path(f'{TEMP_ROOT}/{uuid}.pid').touch(exist_ok=True)
        if uuid in self.delbtns:
            try:
                self.delbtns[uuid].deleteLater()
            except Exception:
                pass
        if uuid in self.processbtns:
            try:
                self.processbtns[uuid].deleteLater()
                del self.processbtns[uuid]
            except Exception:
                pass
        active = any(obj['uuid'] in app_cfg.batch_pending_uuids or obj['uuid'] not in app_cfg.stoped_uuid_set
                     for obj in self.obj_list)
        if not active:
            self.update_status('stop')

    def set_process_btn_text(self, d):
        text, uuid, _type = d['text'], d.get('uuid', ''), d.get('type', 'logs')
        if not uuid or uuid not in self.processbtns:
            return
        if _type == 'set_precent' and self.processbtns[uuid].precent < 100:
            t, precent = text.split('???')
            precent = int(float(precent) * 100) / 100
            self.processbtns[uuid].setPrecent(precent)
            self.processbtns[uuid].setText(f'{t}')
        elif _type == 'logs' and self.processbtns[uuid].precent < 100:
            self.processbtns[uuid].setText(text)
        elif _type == 'succeed':
            self.processbtns[uuid].setEnd()
            if self.processbtns[uuid].name in self.queue_mp4:
                self.queue_mp4.remove(self.processbtns[uuid].name)
        elif _type == 'error':
            self.processbtns[uuid].setError(text)
            self.processbtns[uuid].progress_bar.setStyleSheet('color:#ff0000')
            self.processbtns[uuid].setCursor(Qt.PointingHandCursor)

    def update_status(self, type):
        if self.had_click_btn: return
        from videotrans.util.help_misc import show_error, shutdown_system
        self.had_click_btn = True
        app_cfg.batch_run_id += 1
        with app_cfg.batch_lock:
            app_cfg.current_status = type
            app_cfg.batch_pending_uuids.clear()
            if type != 'ing':
                for it in self.obj_list:
                    app_cfg.stoped_uuid_set.add(it['uuid'])
        if type == 'ing':
            self.disabled_widget(True)
            self.main.startbtn.setText(tr("starting..."))
            self.had_click_btn = False
            return
        self.main.subtitle_area.clear()
        self.main.startbtn.setText(tr(type))

        self.disabled_widget(False)
        self._disabled_button(False)
        if type == 'end':
            if self.processbtns:
                for prb in self.processbtns.values():
                    prb.setEnd()
            if self.main.shutdown.isChecked():
                try:
                    shutdown_system()
                except Exception as e:
                    show_error(tr('shutdownerror') + str(e))
        else:
            app_cfg.set_countdown(-1)
            self.set_djs_timeout()
            if self.processbtns:
                for it in self.obj_list:
                    if it['uuid'] in self.processbtns:
                        self.processbtns[it['uuid']].setPause()

        if self.main.app_mode == 'tiqu':
            self.set_tiquzimu()
        self._reset()
        self.had_click_btn = False
        app_cfg.onlyone_importsrtfile=None

    def update_data(self, uuid: Union[str, None] = "", d: Union[SignMsg, None] = None):
        from videotrans import recognition
        from videotrans.util.help_misc import show_error
        if uuid and uuid not in [it['uuid'] for it in self.obj_list]:
            return

        if d['type'] == 'ffmpeg':
            self.main.startbtn.setText(d['text'])
            self.main.startbtn.setDisabled(True)
            self.main.startbtn.setStyleSheet("""color:#ff0000""")
            return
        if d['type'] == 'refresh_translation_models':
            from videotrans.translator import get_model_list
            channel = int(d['text'])
            models, selected = get_model_list(translate_type=channel)
            for form, selector in ((self.main, 'translate_type'),
                                   (app_cfg.child_forms.get('fn_fanyisrt'), 'fanyi_translate_type')):
                if form is None or getattr(form, selector).currentIndex() != channel:
                    continue
                combo = form.translate_model_name
                combo.clear()
                combo.addItems(models or [])
                if selected:
                    combo.setCurrentText(selected)
                else:
                    combo.setCurrentIndex(-1)
                combo.setVisible(bool(models))
            return
        if d['type'] == 'refreshtts':
            currentIndex = self.main.tts_type.currentIndex()
            if currentIndex > 0:
                self.main.tts_type.setCurrentIndex(0)
                QTimer.singleShot(100, lambda: self.main.tts_type.setCurrentIndex(currentIndex))
            return
        if d['type'] == 'refreshmodel_list' and self.main.recogn_type.currentIndex() in [recognition.FASTER_WHISPER,
                                                                                         recognition.Faster_Whisper_XXL,
                                                                                         recognition.CRISPASR]:
            current_model_name = self.main.model_name.currentText()
            self.main.model_name.clear()
            self.main.model_name.addItems(
                constants.CRISPASR_MODELS.split(',') if self.main.recogn_type.currentIndex() == recognition.CRISPASR else constants.WHISPER_MODELS.split(','))
            self.main.model_name.setCurrentText(current_model_name)
            return
        if d['type'] == 'shitingerror':
            show_error(d['text'])
            return

        if d['type'] in ['logs', 'error', 'succeed', 'set_precent']:
            self.set_process_btn_text(d)
            if uuid and d['type'] in ['error', 'succeed']:
                app_cfg.stoped_uuid_set.add(d['uuid'])
                if d['uuid'] in self.delbtns:
                    try:
                        self.delbtns[d['uuid']].deleteLater()
                    except Exception:
                        pass
                self._check_all_done()

            if not uuid or d['type'] != 'error': return
            vdata = self.uuid_queue_mp4.get(uuid)
            if not vdata: return
            self.retry_queue_mp4.append(InputFile(name=vdata[0], target_dir=vdata[1]))
            return

        if d['type'] == 'end':
            self.update_status('end')
            self.main.retrybtn.setVisible(True if self.retry_queue_mp4 else False)
            return

        if d['type'] == 'edit_dubbing':
            self.edit_action='edit_dubbing'
            from videotrans.component.onlyone_set_editdubb import EditDubbingResultDialog

            dialog = EditDubbingResultDialog(
                novoice_mp4=app_cfg.onlyone_novoice_mp4,
                parent=self.main
            )
            
            if dialog.exec():
                self.set_djs_timeout()
            else:
                self.update_status('stop')
            return
            
        if d['type'] == 'edit_subtitle_source':
            if self.edit_action!='edit_subtitle_source':return
            from videotrans.component.onlyone_set_recogn import EditRecognResultDialog

            dialog = EditRecognResultDialog(
                parent=self.main
            )
            if dialog.exec():
                self.set_djs_timeout()
            else:
                self.update_status('stop')
            dialog=None
            return
        if d['type'] == 'edit_recogn2_subtitle':
            self.edit_action='edit_recogn2_subtitle'
            from videotrans.component.onlyone_set_recogn2 import EditRecognResultDialog2

            dialog = EditRecognResultDialog2(
                parent=self.main
            )

            if dialog.exec():
                self.set_djs_timeout()
            else:
                self.update_status('stop')
            return
        if d['type'] == 'edit_subtitle_target':
            self.edit_action='edit_subtitle_target'
            from videotrans.component.onlyone_set_role import SpeakerAssignmentDialog
            dialog = SpeakerAssignmentDialog(
                all_voices=self.main.current_rolelist,
                parent=self.main
            )
            if dialog.exec():
                self.set_djs_timeout()
            else:
                self.update_status('stop')
            return
        if d['type'] == "subtitle" and app_cfg.current_status == 'ing':
            self.main.subtitle_area.moveCursor(QTextCursor.End)
            self.main.subtitle_area.insertPlainText(d['text'])
            return
        if d['type'] == 'replace_subtitle':
            self.main.subtitle_area.clear()
            self.main.subtitle_area.insertPlainText(d['text'])
            return
        if d['type'] == 'proxy_error':
            show_error(f"{tr('Proxy')}: {d['text']}\n{tr('The network proxy address you fill in seems to be incorrect')}")

    def _check_all_done(self):
        active = any(obj['uuid'] in app_cfg.batch_pending_uuids or obj['uuid'] not in app_cfg.stoped_uuid_set
                     for obj in self.obj_list)
        if not active:
            self.update_status('end')
            self.main.retrybtn.setVisible(bool(self.retry_queue_mp4))
