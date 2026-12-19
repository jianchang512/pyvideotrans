def openwin():
    from videotrans import translator
    from videotrans.configure.config import params, settings, tr
    from videotrans.configure.constants import BF16_MODELS
    from videotrans.util.help_misc import show_error
    from videotrans.util.TestSrtTrans import TestSrtTrans
    from videotrans.winform import get_cls
    from videotrans.winform._helpers import make_feed_translator

    win = get_cls('bf16')()
    win.update_ui()
    feed = make_feed_translator(win, 'test')

    def save():
        model = win.bf16_model.currentText().strip() or BF16_MODELS.split(',')[0]
        models = settings.get('bf16_model') or BF16_MODELS
        if model not in models.split(','):
            settings['bf16_model'] = f'{models},{model}'
            settings.save()
        params['bf16_key'] = win.bf16_key.text().strip()
        params['bf16_model'] = model
        params.save()

    def test():
        if not win.bf16_key.text().strip():
            return show_error(tr('Please input Secret'))
        save()
        win.test.setEnabled(False)
        win.test.setText(tr('Testing...'))
        task = TestSrtTrans(parent=win, translator_type=translator.BF16_INDEX)
        task.uito.connect(feed)
        task.finished.connect(lambda: win.test.setText(tr('Save and test')))
        task.finished.connect(lambda: win.test.setEnabled(True))
        task.finished.connect(task.deleteLater)
        task.start()

    win.save.clicked.connect(save)
    win.save.clicked.connect(win.close)
    win.test.clicked.connect(test)
    return win
