"""Exercise the real Qt dialog; no API credentials or network are required."""
import os
from unittest.mock import Mock

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
pytest.importorskip('PySide6.QtTest')

from PySide6.QtWidgets import QApplication, QLineEdit

from videotrans.configure.config import params, settings
from videotrans.configure.constants import INFER_MODELS
from videotrans.winform.infer import openwin


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def dialog(app, monkeypatch):
    monkeypatch.setattr(params, 'infer_key', 'test-infer-key')
    monkeypatch.setattr(params, 'infer_model', INFER_MODELS.split(',')[0])
    monkeypatch.setattr(params, 'infer_max_token', 16384)
    monkeypatch.setattr(settings, 'infer_model', INFER_MODELS)
    monkeypatch.setattr(params, 'save', Mock())
    monkeypatch.setattr(settings, 'save', Mock())
    win = openwin()
    yield win
    win.close()
    win.deleteLater()
    app.processEvents()


def test_key_is_masked_and_defaults_load(dialog):
    assert dialog.infer_key.echoMode() == QLineEdit.Password
    assert dialog.infer_key.text() == 'test-infer-key'
    assert dialog.infer_model.currentText() == 'infer/gpt-6.2-sol:low-cost'
    assert dialog.max_token.text() == '16384'
