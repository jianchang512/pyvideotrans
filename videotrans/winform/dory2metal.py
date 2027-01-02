def openwin():
    from videotrans.winform import get_cls
    from pathlib import Path
    from videotrans.configure.config import tr, params
    from videotrans.util.TestSrtTrans import TestSrtTrans
    from videotrans import translator
    from videotrans.winform._helpers import make_feed_translator, make_setallmodels

    winobj = get_cls(Path(__file__).stem)()
    winobj.update_ui()

    feed = make_feed_translator(winobj, "test")

    def _fix_url(url):
        if url and not url.startswith('http'):
            return 'http://' + url
        return url

    def test():
        params["dory2metal_api"] = _fix_url(winobj.dory2metal_api.text().strip())
        params["dory2metal_model"] = winobj.dory2metal_model.currentText()
        params["dory2metal_max_token"] = winobj.max_token.text().strip()
        params.save()
        winobj.test.setText(tr("Testing..."))
        task = TestSrtTrans(parent=winobj, translator_type=translator.DORY2METAL_INDEX)
        task.uito.connect(feed)
        task.start()

    def save():
        params["dory2metal_api"] = _fix_url(winobj.dory2metal_api.text().strip())
        params["dory2metal_model"] = winobj.dory2metal_model.currentText()
        params["dory2metal_max_token"] = winobj.max_token.text().strip()
        params.save()
        winobj.close()

    winobj.set.clicked.connect(save)
    winobj.edit_allmodels.textChanged.connect(make_setallmodels(winobj, 'dory2metal_model', 'dory2metal_model'))
    winobj.test.clicked.connect(test)
    return winobj
