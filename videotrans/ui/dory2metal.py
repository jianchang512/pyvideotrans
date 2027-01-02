from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QDialog

from videotrans.configure.config import tr, settings, params, ROOT_DIR
from videotrans.util.help_misc import open_url


class Ui_dory2metal(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowIcon(QIcon(f"{ROOT_DIR}/videotrans/styles/icon.ico"))
        self.setupUi(self)
    def setupUi(self, form):
        self.has_done = False
        form.setObjectName("form")
        form.resize(600, 600)

        v1 = QtWidgets.QVBoxLayout(form)

        h3 = QtWidgets.QHBoxLayout()
        h4 = QtWidgets.QHBoxLayout()

        label_0 = QtWidgets.QPushButton()
        label_0.setGeometry(QtCore.QRect(10, 10, 580, 35))
        label_0.setStyleSheet("background-color: rgba(255, 255, 255,0);text-align:left")
        label_0.setCursor(Qt.PointingHandCursor)
        label_0.setText('dory2-metal - github.com/maralski/dory2-metal')
        label_0.clicked.connect(lambda: open_url(url='https://github.com/maralski/dory2-metal'))
        v1.addWidget(label_0)
        warining_tips=QtWidgets.QLabel()
        warining_tips.setWordWrap(True)
        warining_tips.setStyleSheet("""color:#aaaaaa;font-size:12px""")
        warining_tips.setText(tr("Local server for NVIDIA Dory2.0-4B on Apple Silicon Macs, no key needed. k1 to k3 loop the model fewer times: faster, but usually less accurate. NVIDIA lists English as the only supported language, so check translations into other languages"))
        v1.addWidget(warining_tips)

        self.label_3 = QtWidgets.QLabel()
        self.label_3.setObjectName("label_3")
        self.dory2metal_api = QtWidgets.QLineEdit()
        self.dory2metal_api.setMinimumSize(QtCore.QSize(0, 35))
        self.dory2metal_api.setObjectName("dory2metal_api")
        h3.addWidget(self.label_3)
        h3.addWidget(self.dory2metal_api)
        v1.addLayout(h3)

        h_token = QtWidgets.QHBoxLayout()

        label_token = QtWidgets.QLabel()
        label_token.setObjectName("label_token")
        label_token.setText(tr("Maximum output token"))
        self.max_token = QtWidgets.QLineEdit()
        self.max_token.setMinimumSize(QtCore.QSize(0, 35))
        self.max_token.setObjectName("max_token")

        h_token.addWidget(label_token)
        h_token.addWidget(self.max_token)
        v1.addLayout(h_token)

        h_model = QtWidgets.QHBoxLayout()
        self.label_selectmodel = QtWidgets.QLabel()
        self.label_selectmodel.setObjectName("label_selectmodel")
        self.label_selectmodel.setText(tr('Text  Or Srt  Translation')+tr("Model"))
        self.dory2metal_model = QtWidgets.QComboBox()
        self.dory2metal_model.setMinimumSize(QtCore.QSize(0, 35))
        self.dory2metal_model.setObjectName("dory2metal_model")
        h_model.addWidget(self.label_selectmodel)
        h_model.addWidget(self.dory2metal_model)
        v1.addLayout(h_model)

        self.label_allmodels = QtWidgets.QLabel()
        self.label_allmodels.setObjectName("label_allmodels")
        self.label_allmodels.setText(
            tr("Fill in all available models, separated by commas. After filling in, you can select them above"))
        v1.addWidget(self.label_allmodels)

        self.edit_allmodels = QtWidgets.QPlainTextEdit()
        self.edit_allmodels.setObjectName("edit_allmodels")
        v1.addWidget(self.edit_allmodels)

        self.label_4 = QtWidgets.QLabel()
        self.label_4.setObjectName("label_4")

        self.template = QtWidgets.QPlainTextEdit()
        self.template.setObjectName("template")
        self.template.setReadOnly(True)
        v1.addWidget(self.label_4)
        v1.addWidget(self.template)

        self.set = QtWidgets.QPushButton()
        self.set.setMinimumSize(QtCore.QSize(0, 35))
        self.set.setObjectName("set")

        self.test = QtWidgets.QPushButton()
        self.test.setMinimumSize(QtCore.QSize(0, 30))
        self.test.setObjectName("test")
        self.test.setText(tr("Test"))

        h4.addWidget(self.set)
        h4.addWidget(self.test)
        v1.addLayout(h4)
        self.template.setPlainText(tr("Prompt: Please open the {} file directly to modify it", 'dory2metal', 'dory2metal'))

        self.retranslateUi(form)
        QtCore.QMetaObject.connectSlotsByName(form)

    def update_ui(self):
        allmodels_str = settings.get('dory2metal_model', '')
        allmodels = str(settings.get('dory2metal_model', '')).split(',')
        self.dory2metal_model.clear()
        self.dory2metal_model.addItems(allmodels)
        self.edit_allmodels.setPlainText(allmodels_str)
        self.dory2metal_api.setText(str(params.get("dory2metal_api", '')))
        self.dory2metal_model.setCurrentText(params.get("dory2metal_model", ''))
        self.max_token.setText(str(params.get("dory2metal_max_token", '')))

    def retranslateUi(self, form):
        form.setWindowTitle("dory2-metal: " + tr('This channel needs deployed and started before available'))
        self.label_3.setText(tr("API URL"))
        self.label_4.setText(tr("{lang} represents the target language name, do not delete it."))
        self.set.setText(tr('Save'))
