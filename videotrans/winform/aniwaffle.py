def openwin():
    import time
    from pathlib import Path

    from PySide6.QtCore import QThread, Signal

    from videotrans import tts
    from videotrans.configure import config
    from videotrans.configure.config import tr, params
    from videotrans.configure.constants import LISTEN_TEXT
    from videotrans.configure.excepts import get_msg_from_except
    from videotrans.util.ListenVoice import ListenVoice
    from videotrans.util.help_misc import set_process
    from videotrans.winform import get_cls
    from videotrans.winform._helpers import make_feed_tts

    winobj = get_cls(Path(__file__).stem)()
    winobj.update_ui()

    class _UpdateRole(QThread):
        uito = Signal(str)

        def run(self):
            try:
                from videotrans.tts._aniwaffle import update_roles
                update_roles()
                set_process(text='', type="refreshtts")
                self.uito.emit("ok")
            except Exception as e:
                self.uito.emit(get_msg_from_except(e))

    def _save_params():
        params["aniwaffle_key"] = winobj.aniwaffle_key.text().strip()
        params["aniwaffle_tts_model"] = winobj.aniwaffle_tts_model.currentText()
        params.save()

    def test():
        _save_params()
        winobj.test_aniwaffle.setText(tr("Testing..."))
        wk = ListenVoice(parent=winobj, queue_tts=[{
            "text": LISTEN_TEXT.get('en'),
            "role": 'Kohana',
            "filename": config.TEMP_DIR + f"/{time.time()}-aniwaffle.wav",
            "tts_type": tts.ANIWAFFLE_TTS}],
                         language="en",
                         tts_type=tts.ANIWAFFLE_TTS)
        wk.uito.connect(make_feed_tts(winobj, "test_aniwaffle"))
        wk.start()

    def update():
        _save_params()
        winobj.update_btn.setDisabled(True)
        wk = _UpdateRole(parent=winobj)
        wk.uito.connect(make_feed_tts(winobj, "test_aniwaffle", tr("Update my voice")))
        wk.finished.connect(lambda: winobj.update_btn.setDisabled(False))
        wk.start()

    def save():
        _save_params()
        winobj.close()

    winobj.test_aniwaffle.clicked.connect(test)
    winobj.update_btn.clicked.connect(update)
    winobj.set_aniwaffle.clicked.connect(save)
    return winobj
