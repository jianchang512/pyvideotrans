# 合成配音



def openwin():
    # from videotrans.winform import set_device_list
    from videotrans.util.gpus import exists_hard
    from videotrans.util.help_role import get_audiocpp_rolelist,get_openrouter_role
    from videotrans.translator import LANGNAME_DICT
    from videotrans.winform import get_cls
    from videotrans.util.help_misc import show_error
    from videotrans.util.help_role import role_menu
    from videotrans.util.help_srt import read_srt_text
    from typing import List
    from videotrans.task.taskcfg import InputFile
    from datetime import datetime
    from videotrans.configure.constants import LISTEN_TEXT
    import re,time
    import json
    from pathlib import Path
    from PySide6.QtCore import  Qt
    from PySide6 import QtWidgets
    from videotrans.configure.config import tr, app_cfg, params
    from videotrans.configure import config
    from videotrans.task.taskcfg import TaskCfgTTS
    from videotrans import translator, tts



    EDGE_LANGUANGES_DICT = {}
    for k, v in LANGNAME_DICT.items():
        if k != 'auto':
            EDGE_LANGUANGES_DICT[k]=v

    uuid_list = list()
    percent = ""


    def toggle_state(state):
        winobj.hecheng_plaintext.setDisabled(state)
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
        winobj.hecheng_stop.setDisabled(not state)
        # winobj.device_combo.setDisabled(state)

    def feed(d):
        nonlocal percent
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
            winobj.loglabel.setToolTip(tr("View  details error"))
            winobj.has_done = True
            winobj.hecheng_startbtn.setText(tr("zhixingwc"))
            toggle_state(False)
            winobj.loglabel.setText(d['text'][:150])
            winobj.loglabel.setStyleSheet("""color:#ff0000;background-color:transparent""")
            winobj.loglabel.setCursor(Qt.PointingHandCursor)
            if len(winobj.hecheng_importbtn.filelist) > 0:
                winobj.hecheng_plaintext.clear()
        elif d['type'] in ['logs']:
            winobj.loglabel.setText(f"{percent} {d['text']}")
            winobj.hecheng_startbtn.setText(f"{tr('running')} {percent} {d['text'][:60]}...")
        elif d['type'] == 'jindu':
            percent = d['text']
        elif d['type'] == 'end':
            percent = ''
            winobj.has_done = True
            winobj.hecheng_importbtn.filelist = []
            winobj.hecheng_importbtn.setText(tr('Import text to be translated from a file..'))
            winobj.loglabel.setText(tr('quanbuend'))
            winobj.hecheng_startbtn.setText(tr("zhixingwc"))
            toggle_state(False)
            winobj.hecheng_plaintext.clear()
            winobj.hecheng_importbtn.filelist = []

    # 试听配音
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
        tts_type = winobj.tts_type.currentIndex()

        rate = int(winobj.hecheng_rate.value())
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

    # tab-4 语音合成
    def hecheng_start_fun():
        nonlocal uuid_list

        Path(config.TEMP_DIR).mkdir(parents=True, exist_ok=True)
        winobj.has_done = False
        txt = winobj.hecheng_plaintext.toPlainText().strip()
        language = winobj.hecheng_language.currentText()
        role = winobj.hecheng_role.currentText()
        rate = int(winobj.hecheng_rate.value())
        tts_type = winobj.tts_type.currentIndex()

        if language == '-' or role in ['No', '-', '']:
            return show_error(tr('yuyanjuesebixuan'))

        _rs=tts.is_input_api(tts_type=tts_type)
        if isinstance(_rs,str):
            return show_error(_rs)

        # 语言是否支持
        if tts_type not in  [tts.EDGE_TTS,tts.OMNIVOICE_TTS,tts.G_TTS]:
            langcode = translator.get_code(show_text=language)
            is_allow_lang_res = tts.is_allow_lang(langcode=langcode, tts_type=tts_type)

            winobj.loglabel.setText(is_allow_lang_res if is_allow_lang_res is not True else '')
        else:
            code_list = [key for key, value in EDGE_LANGUANGES_DICT.items() if value == language]
            if not code_list:
                return show_error(f'{language} is not support -1')
            langcode = code_list[0]


        rate = f"+{rate}%" if rate >= 0 else f"{rate}%"
        volume = int(winobj.volume_rate.value())
        pitch = int(winobj.pitch_rate.value())
        volume = f'+{volume}%' if volume >= 0 else f'{volume}%'
        pitch = f'+{pitch}Hz' if pitch >= 0 else f'{pitch}Hz'

        if len(winobj.hecheng_importbtn.filelist) < 1 and not txt:
            return show_error(
                tr("Must import srt file or fill in text box with text"))
        toggle_state(True)

        if txt:
            newsrtfile = config.TEMP_DIR + f"/{datetime.now().strftime('%Y%m%d-%H%M%S')}."
            is_srt = re.match(
                r'^1\s*[\r\n]+\s*\d{1,2}:\d{1,2}:\d{1,2}(,\d{1,3})?\s*-->\s*\d{1,2}:\d{1,2}:\d{1,2}(,\d{1,3})?', txt)
            if not is_srt:
                newsrtfile += 'txt'
                Path(newsrtfile).write_text(txt, encoding='utf-8')
            else:
                newsrtfile += 'srt'
                with open(newsrtfile, "w", encoding="utf-8") as f:
                    f.write(txt)
            winobj.hecheng_importbtn.filelist.append(newsrtfile)
        from videotrans.util.help_ffmpeg import format_video
        video_list:List[InputFile] = [format_video(it, None) for it in winobj.hecheng_importbtn.filelist]
        uuid_list = [obj['uuid'] for obj in video_list]
        is_cuda=winobj.is_cuda.isChecked()

        for it in video_list:
            app_cfg.rm_uuid(it['uuid'])
            # 保存到原位置：保存到各自字幕所在文件夹。文本框中输入的文字被保存在临时文件夹中，没有原位置，且临时文件夹在退出软件时会被删除，因此仍保存到输出目录
            if winobj.save_to_srt.isChecked() and Path(it.dirname) != Path(config.TEMP_DIR).resolve():
                it['target_dir'] = it.dirname
            else:
                it['target_dir'] = winobj.output_data.text()
            cfg = {
                "voice_role": role,
                "cache_folder": config.TEMP_DIR + f'/{it["uuid"]}',
                "target_language_code": langcode,
                "voice_rate": rate,
                "volume": volume,
                "uuid": it['uuid'],
                "pitch": pitch,
                "tts_type": tts_type,
                "voice_autorate": winobj.voice_autorate.isChecked(),
                "remove_silent_mid": winobj.remove_silent_mid.isChecked(),
                "align_sub_audio": False,
                "is_cuda": is_cuda,
                "tts_model_name":winobj.tts_model.currentText()
            }
            from videotrans.task.dubbing import DubbingSrt
            trk = DubbingSrt(cfg=TaskCfgTTS(**cfg | it), out_ext=winobj.out_format.currentText())
            app_cfg.dubb_queue.put_nowait(trk)
            winobj.hecheng_plaintext.clear()
            winobj.hecheng_plaintext.insertPlainText(read_srt_text(it['name']))
        from videotrans.task.child_win_sign import SignThread
        th = SignThread(uuid_list=uuid_list, parent=winobj)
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
        nonlocal uuid_list
        winobj.has_done = True
        winobj.hecheng_importbtn.filelist = []
        winobj.hecheng_importbtn.setText(tr('Import text to be translated from a file..'))
        winobj.loglabel.setText('Stoped')
        winobj.hecheng_startbtn.setText(tr("zhixingwc"))
        toggle_state(False)
        if uuid_list:
            for uuid in uuid_list:
                app_cfg.stoped_uuid_set.add(uuid)
        uuid_list = list()

    def getlangnamelist(tts_type=0):
        return  list(EDGE_LANGUANGES_DICT.values())

    # tts类型改变
    def tts_type_change(type):
        current_text = winobj.hecheng_language.currentText()

        winobj.hecheng_language.clear()
        langnamelist = getlangnamelist(type)

        winobj.hecheng_language.addItems(langnamelist)
        code = translator.get_code(show_text=current_text)
        if current_text in langnamelist:
            winobj.hecheng_language.setCurrentText(current_text)

        winobj.loglabel.setText('')
        if type not in [tts.EDGE_TTS,tts.OMNIVOICE_TTS,tts.G_TTS]:
            is_allow_lang_res = tts.is_allow_lang(langcode=code, tts_type=type)
            winobj.loglabel.setText(is_allow_lang_res if is_allow_lang_res is not True else '')

        role_list = role_menu(type, code)
        _origin_role=winobj.hecheng_role.currentText()
        winobj.hecheng_role.clear()
        if "clone" in role_list:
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


    # 合成语言变化，需要获取到角色
    def hecheng_language_fun(t):
        tts_type = winobj.tts_type.currentIndex()
        if tts_type in [tts.EDGE_TTS,tts.OMNIVOICE_TTS,tts.G_TTS]:
            code_list = [key for key, value in EDGE_LANGUANGES_DICT.items() if value == t]
            if not code_list:
                code = None
            else:
                code = code_list[0]
        else:
            code = translator.get_code(show_text=t)
            if code and code != '-':
                is_allow_lang_reg = tts.is_allow_lang(langcode=code, tts_type=tts_type)
                if is_allow_lang_reg is not True:
                    winobj.loglabel.setText(is_allow_lang_reg)
                else:
                    winobj.loglabel.setText('')

        # 不是跟随语言变化的配音渠道，无需继续处理
        if tts_type not in tts.CHANGE_BY_LANGUAGE:
            return
        winobj.hecheng_role.clear()
        if t == '-' or not code:
            winobj.hecheng_role.addItems(['No'])
            return
        role_list = role_menu(tts_type, code)
        if 'clone' in role_list:
            role_list.remove('clone')
        winobj.hecheng_role.addItems(role_list)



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

    winobj = get_cls(Path(__file__).stem)()
    def _bind():
        from videotrans.component.component import PeiyinDropButton
        winobj.hecheng_importbtn = PeiyinDropButton(tr('Import text to be translated from a file..'))
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Minimum)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(winobj.hecheng_importbtn.sizePolicy().hasHeightForWidth())
        winobj.hecheng_importbtn.setSizePolicy(sizePolicy)
        winobj.hecheng_importbtn.setMinimumSize(0, 150)
        winobj.hecheng_layout.insertWidget(0, winobj.hecheng_importbtn)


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
        winobj.hecheng_language.addItems(getlangnamelist(last_tts_type))
        winobj.hecheng_language.setCurrentIndex(int(params.get("dubb_source_language", 0)))
        winobj.tts_type.setCurrentIndex(last_tts_type)

        winobj.out_format.setCurrentIndex(int(params.get("dubb_out_format", 0)))

        winobj.hecheng_startbtn.clicked.connect(hecheng_start_fun)
        winobj.hecheng_stop.clicked.connect(stop_tts)
        winobj.listen_btn.clicked.connect(listen_voice_fun)
        winobj.hecheng_language.currentTextChanged.connect(hecheng_language_fun)
        winobj.tts_model.currentTextChanged.connect(set_tts_language_tips)
        winobj.tts_type.currentIndexChanged.connect(tts_type_change)
        winobj.voice_autorate.toggled.connect(check_voice_autorate)
        winobj.loglabel.clicked.connect(show_detail_error)

        tts_type_change(last_tts_type)
        winobj.hecheng_role.setCurrentIndex(int(params.get("dubb_role", 0)))



    _bind()
    return winobj
