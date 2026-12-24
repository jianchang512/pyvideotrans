from PySide6 import QtWidgets
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

from videotrans.configure.config import params, settings, tr,ROOT_DIR
from videotrans.configure.constants import BF16_MODELS
from videotrans.util.help_misc import open_url


class Ui_bf16(QtWidgets.QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowIcon(QIcon(f"{ROOT_DIR}/videotrans/styles/icon.ico"))
        self.setupUi()

    def setupUi(self):
        self.setWindowTitle('bf16.ai')
        self.setMinimumWidth(480)
        layout = QtWidgets.QVBoxLayout(self)

        docs = QtWidgets.QPushButton('bf16.ai — ' + tr('Help document'))
        docs.clicked.connect(lambda: open_url(url='https://bf16.ai/docs'))
        docs.setCursor(Qt.PointingHandCursor)
        docs.setStyleSheet("""background-color:transparent""")
        layout.addWidget(docs)

        for text in (
            tr('This channel is added and maintained by', 'BF16 Team'),
            tr('This channel sends subtitles, context and glossary entries to bf16.ai. '
               'The bf16/auto models select a model automatically. Usage may incur charges.'),
        ):
            label = QtWidgets.QLabel(text)
            label.setWordWrap(True)
            layout.addWidget(label)

        fields = QtWidgets.QFormLayout()
        self.bf16_key = QtWidgets.QLineEdit()
        self.bf16_key.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        fields.addRow(tr('SK'), self.bf16_key)
        self.bf16_model = QtWidgets.QComboBox()
        self.bf16_model.setEditable(True)
        fields.addRow(tr('Model'), self.bf16_model)
        layout.addLayout(fields)

        prompts = QtWidgets.QLabel(tr('Prompt: Please open the {} file directly to modify it', 'bf16', 'bf16'))
        prompts.setWordWrap(True)
        layout.addWidget(prompts)
        buttons = QtWidgets.QHBoxLayout()
        self.save = QtWidgets.QPushButton(tr('Save'))
        self.save.setDefault(True)
        self.test = QtWidgets.QPushButton(tr('Save and test'))

        self.save.setCursor(Qt.PointingHandCursor)
        self.test.setCursor(Qt.PointingHandCursor)
        buttons.addWidget(self.save)
        buttons.addWidget(self.test)
        layout.addLayout(buttons)

    def update_ui(self):
        self.bf16_key.setText(params.get('bf16_key') or '')
        models = (settings.get('bf16_model') or BF16_MODELS).split(',')
        self.bf16_model.clear()
        self.bf16_model.addItems(models)
        self.bf16_model.setCurrentText(params.get('bf16_model') or models[0])
