import platform,re
from pathlib import Path


from videotrans.configure.config import tr, settings, app_cfg
from videotrans.recognition import ALLOW_CHANGE_MODEL, get_model_by_type
from videotrans.util.help_misc import show_error
from videotrans.util.help_role import role_menu, get_audiocpp_rolelist,get_openrouter_role


class WinActionConfigMixin:

    @staticmethod
    def show_xxl_select():
        if platform.system() != 'Windows':
            show_error(
                tr("faster-whisper-xxl.exe is only available on Windows"))
            return False
        xxl_path = settings.get('Faster_Whisper_XXL', '')
        if not xxl_path or not Path(xxl_path).exists():
            from videotrans.component.xxl import XXL
            dialog = XXL()
            if dialog.exec():
                xxl_path = dialog.get_values()
                if xxl_path and Path(xxl_path).is_file():
                    return True
            show_error(
                tr("Must be selected, otherwise it cannot be used"))
            return False
        return True

    def recogn_type_change(self):
        from videotrans import translator, recognition
        recogn_type = self.main.recogn_type.currentIndex()
        if recogn_type == recognition.Faster_Whisper_XXL and not self.show_xxl_select():
            return

        if recogn_type not in ALLOW_CHANGE_MODEL:

            self.main.model_name.setDisabled(True)
            self.main.model_name_help.setDisabled(True)
        else:
            self.main.model_name_help.setDisabled(False)
            self.main.model_name.setDisabled(False)
            self.main.model_name.clear()
            self.main.model_name.addItems(get_model_by_type(recogn_type))

        lang = translator.get_code(show_text=self.main.source_language.currentText())

        is_allow_lang = recognition.is_allow_lang(langcode=lang, recogn_type=recogn_type,
                                                  model_name=self.main.model_name.currentText())
        
        self.main.show_tips.setText(str(is_allow_lang) if is_allow_lang is not True else '')

        if recognition.is_input_api(recogn_type=recogn_type) is not True:
            return

    def model_type_change(self):
        from videotrans import translator, recognition
        lang = translator.get_code(show_text=self.main.source_language.currentText())
        recogn_type = self.main.recogn_type.currentIndex()
        is_allow_lang = recognition.is_allow_lang(langcode=lang, recogn_type=recogn_type,
                                                  model_name=self.main.model_name.currentText())
        self.main.show_tips.setText(str(is_allow_lang) if is_allow_lang is not True else '')

    def tts_type_change(self, type):
        from videotrans import translator, tts
        lang = translator.get_code(show_text=self.main.target_language.currentText())
        if lang and lang != '-':
            is_allow_lang = tts.is_allow_lang(langcode=lang, tts_type=type)            
            self.main.show_tips.setText(str(is_allow_lang) if is_allow_lang is not True else '')

        app_cfg.line_roles = {}
        _role_list = role_menu(type, lang if lang and lang != '-' else None)
        _origin_role=self.main.voice_role.currentText()
        self.main.voice_role.clear()
        self.main.current_rolelist = _role_list
        self.main.voice_role.addItems(_role_list)
        if _origin_role and _origin_role in _role_list:
            self.main.voice_role.setCurrentText(_origin_role)
        _rs=tts.is_input_api(tts_type=type)
        if isinstance(_rs,str):
            return show_error(_rs)

        tts_model_list,default_tts_model= tts.get_ttsmodel_list(tts_type=type)
        if tts_model_list:
            self.main.tts_model.setVisible(True)
            self.main.tts_model.clear()
            self.main.tts_model.addItems(tts_model_list)
            if default_tts_model:
                self.main.tts_model.setCurrentText(default_tts_model)
        else:
            self.main.tts_model.setVisible(False)

    def set_tts_language_tips(self,model_name):
        from videotrans import tts,translator
        # openrouter.ai 当模型改变时，对应配音角色也应该改变
        tts_type=self.main.tts_type.currentIndex()
        if tts_type not in [tts.AUDIOCPP_TTS,tts.OPENROUTER_API]: return
        if tts_type==tts.AUDIOCPP_TTS:
            support_languages=get_audiocpp_rolelist(model_name).get('support_languages')
            if support_languages:
                self.main.show_tips.setText( f"{model_name} {tr('Only support')} "+(",".join([tr(code) for code in support_languages])))
            else:
                self.main.show_tips.setText('')
            return
        
        # tts_type == tts.OPENROUTER_API:
        new_voice_list=get_openrouter_role(model_name)
        langcode = translator.get_code(show_text=self.main.target_language.currentText())
        thelang_voice=[]
        if langcode and langcode !='-':
            # 查看是否有专属该语言的角色，例如 `langcode-`|`-langcode`，如果有，则仅显示这些角色，否则显示全部
            thelang_voice=[v for v in new_voice_list if re.match(rf'^{langcode}[_-].*?|.*?[_-]{langcode}$',v,flags=re.I)]
            if thelang_voice:
                thelang_voice.insert(0,'No')
        self.main.voice_role.clear()
        self.main.voice_role.addItems(thelang_voice or new_voice_list)

        


    def set_voice_role(self, t):
        from videotrans import translator, tts
        role = self.main.voice_role.currentText()
        code = translator.get_code(show_text=t)
        if code and code not in ['-','No']:
            _tips=""
            is_allow_lang = tts.is_allow_lang(langcode=code, tts_type=self.main.tts_type.currentIndex())
            if is_allow_lang is not True:
                _tips+=f'{is_allow_lang} '

            rs=translator.is_allow_translate(translate_type=self.main.translate_type.currentIndex(),
                                             show_target=t)
            if isinstance(rs,str):
                _tips+=rs
            self.main.show_tips.setText(_tips)

        if self.main.tts_type.currentIndex() not in tts.CHANGE_BY_LANGUAGE:
            if role != 'No' and self.main.app_mode in ['biaozhun']:
                self.main.listen_btn.show()
                self.main.listen_btn.setDisabled(False)
            else:
                self.main.listen_btn.hide()
            return

        self.main.voice_role.clear()
        if t == '-' or not code:
            self.main.voice_role.addItems(['No'])
            return

        _role_list = role_menu(self.main.tts_type.currentIndex(), code.split('-')[0])
        self.main.current_rolelist = _role_list
        self.main.voice_role.addItems(_role_list)
