import json

from videotrans.configure.config import params, tr
from videotrans.translator._xindu import API_BASE
from videotrans.util.help_misc import set_process, show_error


def _model_ids(body):
    try:
        catalog = json.loads(body)
    except (ValueError, TypeError):
        return []
    rows = catalog.get("data") if isinstance(catalog, dict) else None
    if not isinstance(rows, list):
        return []
    ids = []
    for row in rows:
        model = row.get("id") if isinstance(row, dict) else None
        if isinstance(model, str) and model.strip() and model.isprintable():
            ids.append(model.strip())
    return list(dict.fromkeys(ids))


def openwin():
    from PySide6.QtCore import QUrl
    from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
    from videotrans import translator
    from videotrans.util.TestSrtTrans import TestSrtTrans
    from videotrans.winform import get_cls
    from videotrans.winform._helpers import make_feed_translator

    win = get_cls("xindu")()
    win.update_ui()
    manager = QNetworkAccessManager(win)
    pending = None

    def invalidate():
        nonlocal pending
        if pending is not None:
            previous, pending = pending, None
            previous.abort()
        win.refresh.setEnabled(True)
        win.model.clear()
        win.model.setEditText("")

    def refresh():
        nonlocal pending
        key = win.key.text().strip()
        if not key:
            return show_error(tr("Please input Secret"))
        if not key.isascii() or not key.isprintable():
            return show_error(tr("Xindu check key"))
        if pending is not None:
            previous, pending = pending, None
            previous.abort()
        request = QNetworkRequest(QUrl(API_BASE + "/models"))
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.ManualRedirectPolicy,
        )
        request.setTransferTimeout(15000)
        request.setRawHeader(b"Authorization", b"Bearer " + key.encode("ascii"))
        win.refresh.setEnabled(False)
        pending = manager.get(request)

    def on_models(reply):
        nonlocal pending
        reply.deleteLater()
        if reply is not pending:
            return
        pending = None
        win.refresh.setEnabled(True)
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        if status in (401, 403):
            return show_error(tr("Xindu check key"))
        if status != 200:
            return show_error(tr("Xindu catalog unavailable"))
        models = _model_ids(bytes(reply.readAll()))
        if not models:
            return show_error(tr("Xindu catalog unavailable"))
        selected = win.model.currentText().strip()
        win.model.clear()
        win.model.addItems(models)
        # Discovery is not a grant to auto-select the first paid model.
        if selected in models:
            win.model.setCurrentIndex(models.index(selected))
        else:
            win.model.setCurrentIndex(-1)
            win.model.setEditText("")

    def store(testing=False):
        key = win.key.text().strip()
        model = win.model.currentText().strip()
        if testing and not key:
            show_error(tr("Please input Secret"))
            return False
        if key and (not key.isascii() or not key.isprintable()):
            show_error(tr("Xindu check key"))
            return False
        if key and not model:
            show_error(tr("Xindu select model"))
            return False
        models = [win.model.itemText(i) for i in range(win.model.count())]
        if model and model not in models:
            models.append(model)
        params["xindu_key"] = key
        params["xindu_models"] = models if key else []
        params["xindu_model"] = model if key else ""
        params["xindu_protocol"] = win.protocol.currentData()
        params["xindu_max_token"] = win.max_token.value()
        params.save()
        set_process(type="refresh_translation_models", text=str(translator.XINDU_INDEX))
        return True

    def test():
        if not store(testing=True):
            return
        win.test.setText(tr("Testing..."))
        # TestSrtTrans reads params in its worker; freeze form while testing.
        win.setEnabled(False)
        task = TestSrtTrans(parent=win, translator_type=translator.XINDU_INDEX)
        task.uito.connect(make_feed_translator(win, "test"))
        task.finished.connect(lambda: win.setEnabled(True))
        task.finished.connect(task.deleteLater)
        task.start()

    def save():
        if store():
            win.close()

    manager.finished.connect(on_models)
    win.key.textChanged.connect(invalidate)
    win.finished.connect(invalidate)
    win.refresh.clicked.connect(refresh)
    win.test.clicked.connect(test)
    win.save.clicked.connect(save)
    return win
