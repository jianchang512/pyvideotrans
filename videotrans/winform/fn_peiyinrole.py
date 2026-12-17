

def openwin():
    # from videotrans.winform import set_device_list
    from videotrans.util.gpus import exists_hard
    from videotrans.util.help_role import get_audiocpp_rolelist,get_openrouter_role
    from videotrans.util._srt_parse import ass_to_srt
    from videotrans.translator import LANGNAME_DICT
    from videotrans.winform import get_cls
    from videotrans.task.taskcfg import InputFile
    from videotrans.util._ffmpeg_misc import format_video
    from videotrans.util.help_misc import show_error
    from videotrans.util.help_role import role_menu
    from videotrans.task.taskcfg import TaskCfgTTS
    from videotrans.configure.constants import LISTEN_TEXT
    import json,re
    import os,time
    from pathlib import Path
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QFileDialog
    from videotrans.configure.config import tr, app_cfg, params
    from videotrans.configure import config
    from videotrans.task.dubbing import DubbingSrt
    from videotrans import translator, tts


    EDGE_LANGUANGES_DICT = {}
    for k, v in LANGNAME_DICT.items():
        if k != 'auto':
            EDGE_LANGUANGES_DICT[k]=v

    uuid = None

    def toggle_state(state):
        winobj.hecheng_importbtn.setDisabled(state)
        winobj.hecheng_language.setDisabled(state)
        winobj.tts_type.setDisabled(state)
        winobj.hecheng_role.setDisabled(state)
        winobj.listen_btn.setDisabled(state)
        winobj.hecheng_rate.setDisabled(state)
        winobj.voice_autorate.setDisabled(state)
        winobj.volume_rate.setDisabled(state)
        winobj.pitch_rate.setDisabled(state)
        winobj.out_format.setDisabled(state)
        winobj.save_to_srt.setDisabled(state)
        winobj.hecheng_startbtn.setDisabled(state)
        winobj.hecheng_importbtn.setDisabled(state)
        winobj.clear_button.setDisabled(state)
        winobj.tmp_rolelist.setDisabled(state)
        winobj.assign_role_button.setDisabled(state)
        winobj.index_role_emotion_btn.setDisabled(state)
        winobj.hecheng_stop.setDisabled(not state)
        # winobj.device_combo.setDisabled(state)

    def feed(d):
        if winobj.has_done:
            return
        if isinstance(d, str):
            d = json.loads(d)
        if d['type'] != 'error':
            winobj.loglabel.setStyleSheet("""color:#148cd2;background-color:transparent""")
            winobj.error_msg = ""
            winobj.loglabel.setToolTip('')

        if d['type'] == 'error':
            winobj.error_msg = d['text']
            winobj.loglabel.setToolTip(tr("View details error"))
            winobj.has_done = True
            winobj.hecheng_startbtn.setText(tr("zhixingwc"))
            toggle_state(False)
            winobj.loglabel.setText(d['text'][:150])
            winobj.loglabel.setStyleSheet("""color:#ff0000;background-color:transparent""")
            winobj.loglabel.setCursor(Qt.PointingHandCursor)
        elif d['type'] in ['logs', 'succeed']:
            if d['text']:
                winobj.loglabel.setText(d['text'])
                winobj.hecheng_startbtn.setText(f"{tr('running')}  {d['text'][:60]}...")
        elif d['type'] == 'jindu':
            winobj.hecheng_startbtn.setText(d['text'])
        elif d['type'] == 'end':
            winobj.has_done = True
            winobj.loglabel.setText(tr('quanbuend'))
            winobj.hecheng_startbtn.setText(tr("zhixingwc"))
            toggle_state(False)

    def listen_voice_fun():
        lang = translator.get_code(show_text=winobj.hecheng_language.currentText())
        if not lang or lang == '-':
            return show_error(tr("The current language does not support audition"))
        text = LISTEN_TEXT.get(lang.split('-')[0])
        if not text:
            return show_error(tr('The current language does not support audition'))
        role = winobj.hecheng_role.currentText()
        if not role or role == 'No':
            return show_error(tr('mustberole'))
        voice_dir = config.TEMP_DIR + '/listen_voice'
        Path(voice_dir).mkdir(parents=True, exist_ok=True)
        lujing_role = role.replace('/', '-')

        rate = int(winobj.hecheng_rate.value())
        tts_type = winobj.tts_type.currentIndex()
        rate = f"+{rate}%" if rate >= 0 else f"{rate}%"
        volume = int(winobj.volume_rate.value())
        volume = f'+{volume}%' if volume >= 0 else f'{volume}%'
        pitch = int(winobj.pitch_rate.value())
        pitch = f'+{pitch}Hz' if pitch >= 0 else f'{pitch}Hz'

        voice_file = f"{voice_dir}/{tts_type}-{lang}-{time.time()}.wav"

        obj = {
            "text": text,
            "rate": rate,
            "role": role,
            "filename": voice_file,
            "tts_type": tts_type,
            "language": lang,
            "volume": volume,
            "pitch": pitch,
        }

        if role == 'clone':
            return show_error(
                tr("The original sound clone cannot be auditioned"))

        raw_text = winobj.listen_btn.text()

        def feed(d):
            winobj.listen_btn.setDisabled(False)
            winobj.listen_btn.setText(raw_text)
            if d != "ok":
                show_error(d)

        winobj.listen_btn.setDisabled(True)
        winobj.listen_btn.setText('load...')
        model_name=winobj.tts_model.currentText()
        from videotrans.util.ListenVoice import ListenVoice
        wk = ListenVoice(parent=winobj, queue_tts=[obj], language=lang, tts_type=tts_type,model_name=model_name)
        wk.uito.connect(feed)
        wk.start()

    def hecheng_start_fun():
        nonlocal uuid

        if not winobj.srt_path:
            return show_error(
                tr("Please import an SRT subtitle file first."))

        Path(config.TEMP_DIR).mkdir(parents=True, exist_ok=True)
        winobj.has_done = False
        language = winobj.hecheng_language.currentText()
        default_role = winobj.hecheng_role.currentText()  # Default role
        rate = int(winobj.hecheng_rate.value())
        tts_type = winobj.tts_type.currentIndex()



        _rs=tts.is_input_api(tts_type=tts_type)
        if isinstance(_rs,str):
            return show_error(_rs)

        if tts_type not in [tts.EDGE_TTS,tts.OMNIVOICE_TTS,tts.G_TTS]:
            langcode = translator.get_code(show_text=language)
            is_allow_lang_res = tts.is_allow_lang(langcode=langcode, tts_type=tts_type)
            winobj.loglabel.setText(is_allow_lang_res if is_allow_lang_res is not True else '')
        else:
            code_list = [key for key, value in EDGE_LANGUANGES_DICT.items() if value == language]
            if not code_list:
                return show_error(f'{language} is not support -1')
            langcode = code_list[0]
        toggle_state(True)
        if rate >= 0:
            rate = f"+{rate}%"
        else:
            rate = f"{rate}%"
        volume = int(winobj.volume_rate.value())
        pitch = int(winobj.pitch_rate.value())
        volume = f'+{volume}%' if volume >= 0 else f'{volume}%'
        pitch = f'+{pitch}Hz' if pitch >= 0 else f'{pitch}Hz'

        video_obj:InputFile = format_video(winobj.srt_path, None)
        # 与文字配音相同，输出目录设在 video_obj 上：cfg | video_obj 时以 video_obj 的值为准
        video_obj['target_dir'] = winobj.output_data.text() if not winobj.save_to_srt.isChecked() else video_obj.dirname
        uuid = video_obj['uuid']
        app_cfg.rm_uuid(uuid)
        is_cuda=winobj.is_cuda.isChecked()
        cfg = {
            "voice_role": default_role,  # Default role
            "cache_folder": config.TEMP_DIR + f'/{uuid}',
            "target_language_code": langcode,
            "voice_rate": rate,
            "volume": volume,
            "uuid": uuid,
            "pitch": pitch,
            "tts_type": tts_type,
            "voice_autorate": winobj.voice_autorate.isChecked(),
            "remove_silent_mid": winobj.remove_silent_mid.isChecked(),
            "align_sub_audio": False,
            "is_cuda": is_cuda,
            "tts_model_name":winobj.tts_model.currentText()
        }
        app_cfg.dubbing_role={}

        for row in range(winobj.subtitle_table.rowCount()):
            _role=winobj.subtitle_table.item(row, 3).text().strip()
            if default_role in ['-','No'] and not _role:
                toggle_state(False)
                return show_error(tr("The subtitle line does not specify a voice actor",row+1))
            app_cfg.dubbing_role[row+1]=_role
            winobj.subtitles[row]['text']=winobj.subtitle_table.item(row,5).text().strip()

        trk = DubbingSrt(cfg=TaskCfgTTS(**cfg | video_obj),
                         subs=winobj.subtitles,
                         is_multi_role=True,
                         out_ext=winobj.out_format.currentText())
        app_cfg.dubb_queue.put_nowait(trk)
        from videotrans.task.child_win_sign import SignThread
        th = SignThread(uuid_list=[uuid], parent=winobj)
        th.uito.connect(feed)
        th.start()

        winobj.hecheng_startbtn.setText(tr("running"))
        params["dubb_source_language"] = winobj.hecheng_language.currentIndex()
        params["dubb_tts_type"] = tts_type
        params["dubb_role"] = winobj.hecheng_role.currentIndex()
        params["dubb_out_format"] = winobj.out_format.currentIndex()
        params["dubb_voice_autorate"] = winobj.voice_autorate.isChecked()
        params["dubb_save_to_srt"] = winobj.save_to_srt.isChecked()
        params["dubb_is_cuda"] = winobj.is_cuda.isChecked()
        params["dubb_hecheng_rate"] = int(winobj.hecheng_rate.value())
        params["dubb_pitch_rate"] = int(winobj.pitch_rate.value())
        params["dubb_volume_rate"] = int(winobj.volume_rate.value())
        if tts_type==tts.AUDIOCPP_TTS:
            params["audiocpp_model"] = winobj.tts_model.currentText()
        if not params["dubb_voice_autorate"]:
            params['dubb_remove_silent_mid'] = winobj.remove_silent_mid.isChecked()
        params.save()

    def stop_tts():
        nonlocal uuid
        winobj.has_done = True
        winobj.loglabel.setText('Stoped')
        winobj.hecheng_startbtn.setText(tr("zhixingwc"))
        toggle_state(False)
        if uuid:
            app_cfg.stoped_uuid_set.add(uuid)
        uuid = None

    def getlangnamelist(tts_type=0):
        return  list(EDGE_LANGUANGES_DICT.values())

    def tts_type_change(type):
        app_cfg.dubbing_role = {}
        winobj.reset_assigned_roles()
        winobj.index_role_emotion_btn.setVisible(type == tts.INDEX_TTS)
        if type in tts.CHANGE_BY_LANGUAGE:
            winobj.volume_rate.setDisabled(False)
            winobj.pitch_rate.setDisabled(False)
        else:
            winobj.volume_rate.setDisabled(True)
            winobj.pitch_rate.setDisabled(True)

        current_text = winobj.hecheng_language.currentText()
        langnamelist = getlangnamelist(type)
        winobj.hecheng_language.clear()
        winobj.hecheng_language.addItems(langnamelist)
        if current_text in langnamelist:
            winobj.hecheng_language.setCurrentText(current_text)
        code = translator.get_code(show_text=current_text)

        winobj.loglabel.setText('')
        if type not in [tts.EDGE_TTS,tts.OMNIVOICE_TTS,tts.G_TTS]:
            is_allow_lang_res = tts.is_allow_lang(langcode=code, tts_type=type)
            winobj.loglabel.setText(is_allow_lang_res if is_allow_lang_res is not True else '')

        role_list = role_menu(type, code)
        _origin_role=winobj.hecheng_role.currentText()
        winobj.hecheng_role.clear()
        if 'clone' in role_list:
            role_list.remove('clone')
        winobj.hecheng_role.addItems(role_list)
        if _origin_role and _origin_role in role_list:
            winobj.hecheng_role.setCurrentText(_origin_role)
        _rs=tts.is_input_api(tts_type=type)
        if isinstance(_rs,str):
            return show_error(_rs)
        if type in tts.SHOW_MODEL_LIST:
            tts_model_list,default_tts_model= tts.get_ttsmodel_list(tts_type=type)
            if tts_model_list:
                winobj.tts_model.clear()
                winobj.tts_model.addItems(tts_model_list)
                winobj.tts_model.show()
            if default_tts_model:
                winobj.tts_model.setCurrentText(default_tts_model)


            if type==tts.AUDIOCPP_TTS:
                model_name=default_tts_model or params.get("audiocpp_model")
                support_languages= get_audiocpp_rolelist(model_name).get('support_languages') if model_name else None
                if support_languages:
                    winobj.loglabel.setText( f"{model_name} {tr('Only support')} "+(",".join([tr(code) for code in support_languages])))
        else:
            winobj.tts_model.hide()


    def hecheng_language_fun(t):
        tts_type = winobj.tts_type.currentIndex()
        if tts_type in [tts.EDGE_TTS,tts.OMNIVOICE_TTS,tts.G_TTS]:
            code_list = [key for key, value in EDGE_LANGUANGES_DICT.items() if value == t]
            code = code_list[0] if code_list else '-'
        else:
            code = translator.get_code(show_text=t)
            if code and code != '-':
                is_allow_lang_reg = tts.is_allow_lang(langcode=code, tts_type=tts_type)
                winobj.loglabel.setText(is_allow_lang_reg if is_allow_lang_reg is not True else '')

        # 角色不随语言变化
        if tts_type not in tts.CHANGE_BY_LANGUAGE:
            return

        winobj.hecheng_role.clear()
        if t == '-' or not code:
            winobj.hecheng_role.addItems(['No'])

        role_list = role_menu(tts_type, code)
        if 'clone' in role_list:
            role_list.remove('clone')
        winobj.hecheng_role.addItems(role_list)

    def hecheng_import_fun():
        fname, _ = QFileDialog.getOpenFileName(winobj, "SRT", params.get('last_opendir', '.'),
                                               "SRT files (*.srt *.ass)")
        if not fname:
            return

        params['last_opendir'] = os.path.dirname(fname)
        params.save()
        if fname.lower().endswith(".ass"):
            fname_new=config.TEMP_ROOT+f"/multi-role-from-ass-{time.time()}.srt"
            ass_to_srt(fname,fname_new,True)
            winobj.parse_and_display_srt(fname_new,fname)
        else:
            winobj.parse_and_display_srt(fname,None)


    def show_detail_error():
        if winobj.error_msg:
            show_error(winobj.error_msg)

    def check_voice_autorate(state):
        winobj.remove_silent_mid.setVisible(not state)

    def set_tts_language_tips(model_name):
        # openrouter.ai 当模型改变时，对应配音角色也应该改变
        tts_type=winobj.tts_type.currentIndex()
        if tts_type not in [tts.AUDIOCPP_TTS,tts.OPENROUTER_API]: return
        if tts_type==tts.AUDIOCPP_TTS:
            support_languages=get_audiocpp_rolelist(model_name).get('support_languages')
            if support_languages:
                winobj.loglabel.setText( f"{model_name} {tr('Only support')} "+(",".join([tr(code) for code in support_languages])))
            else:
                winobj.loglabel.setText('')
            return
        # tts_type == tts.OPENROUTER_API:
        new_voice_list=get_openrouter_role(model_name)
        langcode = translator.get_code(show_text=winobj.hecheng_language.currentText())
        thelang_voice=[]
        if langcode and langcode !='-':
            # 查看是否有专属该语言的角色，例如 `langcode-`|`-langcode`，如果有，则仅显示这些角色，否则显示全部
            thelang_voice=[v for v in new_voice_list if re.match(rf'^{langcode}[_-].*?|.*?[_-]{langcode}$',v,flags=re.I)]
            if thelang_voice:
                thelang_voice.insert(0,'No')
        winobj.hecheng_role.clear()
        winobj.hecheng_role.addItems(thelang_voice or new_voice_list)

    def open_index_role_emotions():
        from videotrans.tts._index_emotion import (
            is_role_emotion_role,
            parse_emo_weight,
            parse_role_emotions,
            set_role_emotion,
        )
        from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

        if int(params.get("index_version", 1)) <= 0:
            return show_error(
                tr("Index-TTS V1 does not support emotion settings.")
            )

        roles = [
            winobj.hecheng_role.itemText(index)
            for index in range(winobj.hecheng_role.count())
            if winobj.hecheng_role.itemText(index) not in ("-", "No", "clone")
            and is_role_emotion_role(winobj.hecheng_role.itemText(index))
        ]
        if not roles:
            return show_error(tr("Please select a valid role from the dropdown list."))

        settings_win = app_cfg.child_forms.get("gradiowin")
        text_box = (
            getattr(settings_win, "indextts_role_emotions", None)
            if settings_win is not None
            else None
        )

        try:
            default_weight = parse_emo_weight(
                params.get("index_emo_weight", 0.65)
            )
            text = str(params.get("index_role_emotions", ""))
            # 设置窗口有未保存内容时，不允许选择器覆盖
            if (
                text_box is not None
                and text_box.toPlainText().rstrip() != text.rstrip()
            ):
                return show_error(
                    tr(
                        "The Index-TTS settings window has unsaved role emotion text. Save or undo it there, then open the picker again."
                    )
                )
            parse_role_emotions(text, default_weight)
        except ValueError as e:
            return show_error(str(e))

        def apply_change(role, emotion):
            old_saved = str(params.get("index_role_emotions", ""))
            updated = set_role_emotion(old_saved, role, emotion)
            params["index_role_emotions"] = updated
            params.save()
            if text_box is not None:
                text_box.setPlainText(updated)
            return updated

        dialog = IndexRoleEmotionDialog(
            roles=roles,
            current_role=winobj.hecheng_role.currentText(),
            text=text,
            default_weight=default_weight,
            apply_change=apply_change,
            show_error=show_error,
            parent=winobj,
        )
        winobj.index_role_emotion_dialog = dialog
        dialog.exec()
        dialog.deleteLater()

    winobj = get_cls(Path(__file__).stem)()
    def _bind():
        if not params.get('dubb_voice_autorate', False):
            winobj.remove_silent_mid.setVisible(True)
            winobj.remove_silent_mid.setChecked(bool(params.get('dubb_remove_silent_mid', False)))

        winobj.voice_autorate.setChecked(bool(params.get('dubb_voice_autorate', False)))
        winobj.save_to_srt.setChecked(bool(params.get('dubb_save_to_srt', False)))
        winobj.is_cuda.setChecked(bool(params.get('dubb_is_cuda', False)))
        winobj.hecheng_rate.setValue(int(params.get('dubb_hecheng_rate', 0)))
        winobj.pitch_rate.setValue(int(params.get('dubb_pitch_rate', 0)))
        winobj.volume_rate.setValue(int(params.get('dubb_volume_rate', 0)))

        last_tts_type = int(params.get("dubb_tts_type", 0))

        winobj.out_format.setCurrentIndex(int(params.get("dubb_out_format", 0)))
        winobj.tts_type.setCurrentIndex(last_tts_type)
        winobj.tts_model.currentTextChanged.connect(set_tts_language_tips)
        winobj.hecheng_language.addItems(getlangnamelist(last_tts_type))
        winobj.hecheng_language.setCurrentIndex(int(params.get("dubb_source_language", 0)))

        winobj.hecheng_importbtn.clicked.connect(hecheng_import_fun)
        winobj.hecheng_startbtn.clicked.connect(hecheng_start_fun)
        winobj.hecheng_stop.clicked.connect(stop_tts)
        winobj.listen_btn.clicked.connect(listen_voice_fun)
        winobj.index_role_emotion_btn.clicked.connect(open_index_role_emotions)
        winobj.loglabel.clicked.connect(show_detail_error)

        winobj.tts_type.currentIndexChanged.connect(tts_type_change)
        winobj.voice_autorate.toggled.connect(check_voice_autorate)

        winobj.hecheng_language.currentTextChanged.connect(hecheng_language_fun)

        tts_type_change(last_tts_type)

        winobj.hecheng_role.setCurrentIndex(int(params.get("dubb_role", 0)))

    _bind()
    return winobj

