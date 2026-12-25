from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QDialog

from videotrans.configure.config import tr, params, ROOT_DIR
from videotrans.configure.constants import ANIWAFFLE_TTS_MODELS
from videotrans.util.help_misc import open_url


class Ui_aniwaffle(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowIcon(QIcon(f"{ROOT_DIR}/videotrans/styles/icon.ico"))
        self.setupUi(self)

    def setupUi(self, form):
        form.setObjectName("form")
        form.resize(600, 300)
        form.setWindowTitle("Aniwaffle TTS")

        v1 = QtWidgets.QVBoxLayout(form)

        label_0 = QtWidgets.QPushButton()
        label_0.setStyleSheet("background-color: rgba(255, 255, 255,0);text-align:left")
        label_0.setCursor(Qt.PointingHandCursor)
        label_0.setText('Aniwaffle - ' + tr("Get API Key"))
        label_0.clicked.connect(lambda: open_url(url='https://aniwaffle.com/app/keys'))
        v1.addWidget(label_0)

        voice_tips = QtWidgets.QLabel()
        voice_tips.setWordWrap(True)
        voice_tips.setText(tr("Anime-style character voices, English and Japanese. Of the built-in voices, only Kohana, Miharu and Shiho may be used commercially"))
        v1.addWidget(voice_tips)

        warining_tips = QtWidgets.QLabel()
        warining_tips.setWordWrap(True)
        warining_tips.setStyleSheet("""color:#aaaaaa;font-size:12px""")
        warining_tips.setText(tr("This channel is added and maintained by", "aniwaffle.com"))
        v1.addWidget(warining_tips)

        self.aniwaffle_key = QtWidgets.QLineEdit()
        self.aniwaffle_key.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        self.aniwaffle_key.setMinimumSize(QtCore.QSize(0, 35))
        self.aniwaffle_key.setPlaceholderText("SK")
        self.aniwaffle_tts_model = QtWidgets.QComboBox()
        self.aniwaffle_tts_model.setMinimumSize(QtCore.QSize(0, 35))
        self.aniwaffle_tts_model.addItems(ANIWAFFLE_TTS_MODELS.split(','))
        fields = QtWidgets.QFormLayout()
        fields.addRow(tr("SK"), self.aniwaffle_key)
        fields.addRow(tr("Model"), self.aniwaffle_tts_model)
        v1.addLayout(fields)

        self.set_aniwaffle = QtWidgets.QPushButton(tr("Save"))
        self.test_aniwaffle = QtWidgets.QPushButton(tr("Test"))
        self.update_btn = QtWidgets.QPushButton(tr("Update my voice"))
        h4 = QtWidgets.QHBoxLayout()
        for btn in (self.set_aniwaffle, self.test_aniwaffle, self.update_btn):
            btn.setMinimumSize(QtCore.QSize(0, 35))
            h4.addWidget(btn)
        v1.addLayout(h4)

    def update_ui(self):
        self.aniwaffle_key.setText(str(params.get("aniwaffle_key", '')))
        self.aniwaffle_tts_model.setCurrentText(params.get("aniwaffle_tts_model", ''))
