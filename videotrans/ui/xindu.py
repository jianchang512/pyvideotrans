from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
)

from videotrans.configure.config import ROOT_DIR, params, tr
from videotrans.util.help_misc import open_url


class Ui_xindu(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Xindu")
        self.setWindowIcon(QIcon(f"{ROOT_DIR}/videotrans/styles/icon.ico"))
        self.setMinimumWidth(480)
        layout = QFormLayout(self)

        docs = QPushButton("xindu.xyz — " + tr("Help document"))
        docs.clicked.connect(lambda: open_url(url="https://xindu.xyz"))
        layout.addRow(docs)

        maintainer = QLabel(tr("This channel is added and maintained by", "xindu.xyz"))
        maintainer.setWordWrap(True)
        layout.addRow(maintainer)

        notice = QLabel(tr("Xindu notice"))
        notice.setWordWrap(True)
        layout.addRow(notice)

        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.refresh = QPushButton(tr("Xindu refresh"))
        row = QHBoxLayout()
        row.addWidget(self.key)
        row.addWidget(self.refresh)
        layout.addRow(tr("SK"), row)

        self.protocol = QComboBox()
        self.protocol.addItem("Responses", "responses")
        self.protocol.addItem("Chat Completions", "chat")
        layout.addRow(tr("API"), self.protocol)

        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        layout.addRow(tr("Model"), self.model)

        self.max_token = QSpinBox()
        self.max_token.setRange(1, 2**31 - 1)
        layout.addRow(tr("Maximum output token"), self.max_token)

        prompt_hint = QLabel(tr("Prompt: Please open the {} file directly to modify it", "xindu", "xindu"))
        prompt_hint.setWordWrap(True)
        layout.addRow(prompt_hint)

        self.test = QPushButton(tr("Test"))
        self.save = QPushButton(tr("Save"))
        layout.addRow(self.test, self.save)

    def update_ui(self):
        self.key.setText(params.get("xindu_key", ""))
        self.model.clear()
        models = params.get("xindu_models", [])
        if isinstance(models, list):
            self.model.addItems(models)
        saved_model = params.get("xindu_model", "")
        if saved_model:
            self.model.setCurrentText(saved_model)
        else:
            self.model.setCurrentIndex(-1)
            self.model.setEditText("")
        self.protocol.setCurrentIndex(max(0, self.protocol.findData(params.get("xindu_protocol"))))
        self.max_token.setValue(int(params.get("xindu_max_token", 8192)))
