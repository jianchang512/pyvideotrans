"""Exercise the real Qt dialog; no API credentials or network are required."""
import os
from unittest.mock import Mock

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
pytest.importorskip('PySide6.QtTest')

from PySide6.QtWidgets import QApplication, QLineEdit

from videotrans.configure.config import params, settings
from videotrans.configure.constants import ANUBISROUTER_MODELS
from videotrans.winform.anubisrouter import openwin


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def dialog(app, monkeypatch):
    monkeypatch.setattr(params, 'anubisrouter_key', 'test-anubisrouter-key')
    monkeypatch.setattr(params, 'anubisrouter_model', ANUBISROUTER_MODELS.split(',')[0])
    monkeypatch.setattr(params, 'anubisrouter_max_token', 16384)
    monkeypatch.setattr(settings, 'anubisrouter_model', ANUBISROUTER_MODELS)
    monkeypatch.setattr(params, 'save', Mock())
    monkeypatch.setattr(settings, 'save', Mock())
    win = openwin()
    yield win
    win.close()
    win.deleteLater()
    app.processEvents()


def test_key_is_masked_and_defaults_load(dialog):
    assert dialog.anubisrouter_key.echoMode() == QLineEdit.Password
    assert dialog.anubisrouter_key.text() == 'test-anubisrouter-key'
    assert dialog.anubisrouter_model.currentText() == 'deepseek/deepseek-v4.1-flash'
    assert dialog.max_token.text() == '16384'
