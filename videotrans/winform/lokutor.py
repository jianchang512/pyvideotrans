

def openwin():
    from videotrans.winform import get_cls
    from pathlib import Path
    from videotrans.configure.constants import LISTEN_TEXT
    from videotrans.util.help_misc import show_error
    from videotrans.configure.config import tr,app_cfg,params
    from videotrans.configure import config
    from videotrans.util.ListenVoice import ListenVoice


    winobj = get_cls(Path(__file__).stem)()
    winobj.update_ui()

    def feed(d):
        if d.startswith("ok"):
            from PySide6 import QtWidgets
            QtWidgets.QMessageBox.information(winobj, "OK", d[3:])
        else:
            show_error(d)
        winobj.test_lokutor.setText(tr("Test"))

    def test():
        params["lokutor_key"] = winobj.lokutor_key.text().strip()
        params.save()
        winobj.test_lokutor.setText(tr("Testing..."))
        from videotrans import tts
        import time
        wk = ListenVoice(parent=winobj, queue_tts=[{
            "text":  LISTEN_TEXT.get('en'),
            "role": 'F1',
            "filename": config.TEMP_DIR + f"/{time.time()}-lokutor.wav",
            "tts_type": tts.LOKUTOR_TTS}],
                         language="en",
                         tts_type=tts.LOKUTOR_TTS)
        wk.uito.connect(feed)
        wk.start()

    def save():
        params["lokutor_key"] = winobj.lokutor_key.text().strip()
        params.save()
        winobj.close()

    winobj.test_lokutor.clicked.connect(test)
    winobj.set_lokutor.clicked.connect(save)
    return winobj
