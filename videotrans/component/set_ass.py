import json
import re
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QSize, QTimer
from PySide6.QtGui import QColor, QPixmap, QFont, QBrush, QPainterPath, QTransform, QPainterPathStroker, QIcon
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFormLayout,
    QFontComboBox, QSpinBox, QDoubleSpinBox, QCheckBox, QComboBox, QColorDialog, QGridLayout,
    QGroupBox, QWidget, QGraphicsView, QGraphicsScene, QGraphicsPixmapItem,
    QGraphicsRectItem, QGraphicsPathItem, QScrollArea, QLineEdit, QInputDialog, QMessageBox
)

from videotrans.configure._languages_dict import LISTEN_TEXT
from videotrans.configure.config import ROOT_DIR, tr, settings
from videotrans.configure.constants import DEFAULT_STYLE

# 兼容旧版本
JSON_FILE = f'{ROOT_DIR}/videotrans/ass.json'
PREVIEW_IMAGE = f'{ROOT_DIR}/videotrans/styles/preview.png'
PRESET_DIR = f'{ROOT_DIR}/models/asscfg'
PRESET_INI = f'{PRESET_DIR}/default.ini'


class ColorPicker(QWidget):
    colorChanged = Signal()

    def __init__(self, color_str, parent=None):
        super().__init__(parent)
        self.setLayout(QHBoxLayout())
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.color_swatch = QLabel()
        self.color_swatch.setFixedSize(30, 20)
        self.color_swatch.setStyleSheet("border: 1px solid black;")
        self.button = QPushButton(tr("choose_color"))
        self.layout().addWidget(self.color_swatch)
        self.layout().addWidget(self.button)
        self.color = self.parse_color(color_str)
        self.update_swatch()
        self.button.clicked.connect(self.choose_color)

    @staticmethod
    def parse_color(color_str):
        if not color_str.startswith('&H') or not color_str.endswith('&'):
            return QColor(255, 255, 255, 255)
        hex_str = color_str[2:-1].upper()
        if len(hex_str) == 6:
            a = 0
            b = int(hex_str[0:2], 16)
            g = int(hex_str[2:4], 16)
            r = int(hex_str[4:6], 16)
        elif len(hex_str) == 8:
            a = int(hex_str[0:2], 16)
            b = int(hex_str[2:4], 16)
            g = int(hex_str[4:6], 16)
            r = int(hex_str[6:8], 16)
        else:
            return QColor(255, 255, 255, 255)
        return QColor(r, g, b, 255 - a)

    def to_ass_color(self):
        r = self.color.red()
        g = self.color.green()
        b = self.color.blue()
        a = 255 - self.color.alpha()
        return f'&H{a:02X}{b:02X}{g:02X}{r:02X}&'

    def choose_color(self):
        dialog = QColorDialog(self.color, self)
        dialog.setOption(QColorDialog.ShowAlphaChannel, True)
        if dialog.exec():
            self.color = dialog.currentColor()
            self.update_swatch()
            self.colorChanged.emit()

    def update_swatch(self):
        self.color_swatch.setStyleSheet(f"background-color: rgba({self.color.red()},{self.color.green()},{self.color.blue()},{self.color.alpha()}); border: 1px solid black;")


class PreviewWidget(QGraphicsView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene = QGraphicsScene()
        self.setScene(self.scene)
        self.background_item = None
        self.items = []
        self.load_background()

    def load_background(self):
        if Path(PREVIEW_IMAGE).exists():
            pixmap = QPixmap(PREVIEW_IMAGE)
            self.background_item = QGraphicsPixmapItem(pixmap)
            self.background_item.setZValue(-10)
            self.scene.addItem(self.background_item)
            self.setSceneRect(self.background_item.boundingRect())
        else:
            self.setSceneRect(0, 0, 640, 360)

    def clear_items(self):
        for item in self.items:
            self.scene.removeItem(item)
        self.items = []

    def update_preview(self, style):
        self.clear_items()

        text = LISTEN_TEXT["en"]

        font = QFont(style['Fontname'], style['Fontsize'])
        font.setBold(bool(style['Bold']))
        font.setItalic(bool(style['Italic']))
        font.setUnderline(bool(style['Underline']))
        font.setStrikeOut(bool(style['StrikeOut']))
        font.setLetterSpacing(QFont.AbsoluteSpacing, style['Spacing'])

        if isinstance(style['PrimaryColour'], str):
            primary_color = ColorPicker.parse_color(style['PrimaryColour'])
        else:
            primary_color = style['PrimaryColour']
        if isinstance(style['OutlineColour'], str):
            outline_color = ColorPicker.parse_color(style['OutlineColour'])
        else:
            outline_color = style['OutlineColour']
        if isinstance(style['BackColour'], str):
            back_color = ColorPicker.parse_color(style['BackColour'])
        else:
            back_color = style['BackColour']

        path = QPainterPath()
        path.addText(0, 0, font, text)

        text_rect = path.boundingRect()

        effective_outline = style['Outline'] if style['BorderStyle'] == 1 else 0

        shadow_item = None
        back_rect = None
        outline_item = None

        fill_item = QGraphicsPathItem(path)
        fill_item.setPen(Qt.NoPen)
        fill_item.setBrush(QBrush(primary_color))
        self.scene.addItem(fill_item)
        self.items.append(fill_item)

        main_item = fill_item

        if effective_outline > 0:
            stroker = QPainterPathStroker()
            stroker.setWidth(effective_outline * 2)
            stroker.setCapStyle(Qt.RoundCap)
            stroker.setJoinStyle(Qt.RoundJoin)
            outline_path = stroker.createStroke(path)
            outline_item = QGraphicsPathItem(outline_path)
            outline_item.setPen(Qt.NoPen)
            outline_item.setBrush(QBrush(outline_color))
            self.scene.addItem(outline_item)
            self.items.append(outline_item)
            outline_item.setZValue(-1)
            main_item = outline_item

        if style['BorderStyle'] == 3:
            box_padding = style['Outline']
            box_rect = text_rect.adjusted(-box_padding, -box_padding, box_padding, box_padding)
            back_rect = QGraphicsRectItem(box_rect)
            back_rect.setBrush(QBrush(outline_color))
            back_rect.setPen(Qt.NoPen)
            self.scene.addItem(back_rect)
            self.items.append(back_rect)
            back_rect.setZValue(-1)
            fill_item.setZValue(1)

        if style['Shadow'] > 0:
            if style['BorderStyle'] == 1:
                shadow_path = QPainterPath()
                shadow_path.addText(0, 0, font, text)
                stroker = QPainterPathStroker()
                stroker.setWidth(effective_outline * 2)
                stroker.setCapStyle(Qt.RoundCap)
                stroker.setJoinStyle(Qt.RoundJoin)
                widened_shadow = stroker.createStroke(shadow_path) + shadow_path
                shadow_item = QGraphicsPathItem(widened_shadow)
                shadow_item.setPen(Qt.NoPen)
                shadow_item.setBrush(QBrush(back_color))
                self.scene.addItem(shadow_item)
                self.items.append(shadow_item)
                shadow_item.setZValue(-2)
            elif style['BorderStyle'] == 3:
                box_padding = style['Outline']
                shadow_rect = text_rect.adjusted(-box_padding, -box_padding, box_padding, box_padding)
                shadow_item = QGraphicsRectItem(shadow_rect)
                shadow_item.setBrush(QBrush(back_color))
                shadow_item.setPen(Qt.NoPen)
                self.scene.addItem(shadow_item)
                self.items.append(shadow_item)
                shadow_item.setZValue(-2)

        transform = QTransform()
        transform.scale(style['ScaleX'] / 100.0, style['ScaleY'] / 100.0)
        transform.rotate(style['Angle'])

        for item in self.items:
            if shadow_item is None or item != shadow_item:
                item.setTransform(transform)
        if style['Shadow'] > 0:
            shadow_item.setTransform(transform)

        scene_rect = self.sceneRect()
        text_bounding = fill_item.mapToScene(fill_item.boundingRect()).boundingRect()
        width = text_bounding.width()
        height = text_bounding.height()

        align = style['Alignment']
        margin_l = style['MarginL']
        margin_r = style['MarginR']
        margin_v = style['MarginV']

        if align in [1, 4, 7]:
            x = margin_l
        elif align in [3, 6, 9]:
            x = scene_rect.width() - width - margin_r
        else:
            x = (scene_rect.width() - width) / 2

        if align in [7, 8, 9]:
            y = margin_v
        elif align in [1, 2, 3]:
            y = scene_rect.height() - height - margin_v
        else:
            y = (scene_rect.height() - height) / 2

        fill_item.setPos(x, y)
        if outline_item:
            outline_item.setPos(x, y)
        if back_rect:
            back_rect.setPos(x, y)
        if style['Shadow'] > 0:
            shadow_item.setPos(x + style['Shadow'], y + style['Shadow'])


class SET_ASS(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("window_title"))
        self.setWindowFlags(self.windowFlags() | Qt.WindowMaximizeButtonHint)
        self.resize(1000, 600)
        self.setModal(True)
        self.setWindowIcon(QIcon(f"{ROOT_DIR}/videotrans/styles/icon.ico"))

        # 预览刷新防抖定时器（避免频繁重建 scene 造成卡顿）
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(60)
        self._preview_timer.timeout.connect(self._refresh_preview)

        # 当前预设名，None 表示尚未保存为预设
        self.current_preset = None

        self.main_layout = QVBoxLayout(self)

        # --- 预设选择 ---
        preset_layout = QHBoxLayout()
        preset_label = QLabel(tr("preset"))
        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumSize(QSize(220, 28))
        self.preset_combo.currentTextChanged.connect(self.on_preset_changed)
        self.save_as_btn = QPushButton(tr("save_as"))
        self.save_as_btn.setCursor(Qt.PointingHandCursor)
        self.save_as_btn.clicked.connect(self.save_as_preset)
        preset_layout.addWidget(preset_label)
        preset_layout.addWidget(self.preset_combo)
        preset_layout.addWidget(self.save_as_btn)
        preset_layout.addStretch()
        self.main_layout.addLayout(preset_layout)


        # --- CJK / Other 字幕长度 ---
        maxlen_layout = QHBoxLayout()
        cjk_label = QLabel(tr('CJK Subtitle Length:'))
        self.cjk_len = QLineEdit()
        self.cjk_len.setMinimumSize(QSize(0, 30))
        self.cjk_len.setText('15')
        maxlen_layout.addWidget(cjk_label)
        maxlen_layout.addWidget(self.cjk_len)

        other_label = QLabel(tr('CJK Subtitle Length:'))
        self.other_len = QLineEdit()
        self.other_len.setMinimumSize(QSize(0, 30))
        self.other_len.setText('40')
        maxlen_layout.addWidget(other_label)
        maxlen_layout.addWidget(self.other_len)
        maxlen_layout.addStretch()
        self.main_layout.addLayout(maxlen_layout)


        content_layout = QHBoxLayout()

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.form_group = QGroupBox('')
        self.form_layout = QFormLayout()

        # Font
        self.font_combo = QFontComboBox()
        self.font_combo.currentFontChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("font"), self.font_combo)
        self.bottom_font_combo = QFontComboBox()
        self.form_layout.addRow(tr("bottom_font"), self.bottom_font_combo)

        # Font size
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(1, 200)
        self.font_size_spin.valueChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("font_size"), self.font_size_spin)
        self.bottom_font_size_spin = QSpinBox()
        self.bottom_font_size_spin.setRange(1, 200)
        self.form_layout.addRow(tr("bottom_font_size"), self.bottom_font_size_spin)

        # Colors
        self.primary_color_picker = ColorPicker(DEFAULT_STYLE['PrimaryColour'])
        self.primary_color_picker.colorChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("primary_color"), self.primary_color_picker)
        self.bottom_primary_color_picker = ColorPicker(DEFAULT_STYLE['Bottom_PrimaryColour'])
        self.form_layout.addRow(tr("bottom_primary_color"), self.bottom_primary_color_picker)

        self.secondary_color_picker = ColorPicker(DEFAULT_STYLE['SecondaryColour'])
        self.secondary_color_picker.colorChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("secondary_color"), self.secondary_color_picker)
        self.bottom_secondary_color_picker = ColorPicker(DEFAULT_STYLE['Bottom_SecondaryColour'])
        self.form_layout.addRow(tr("bottom_secondary_color"), self.bottom_secondary_color_picker)

        self.outline_color_picker = ColorPicker(DEFAULT_STYLE['OutlineColour'])
        self.outline_color_picker.colorChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("outline_color"), self.outline_color_picker)
        self.bottom_outline_color_picker = ColorPicker(DEFAULT_STYLE['Bottom_OutlineColour'])
        self.form_layout.addRow(tr("bottom_outline_color"), self.bottom_outline_color_picker)

        self.back_color_picker = ColorPicker(DEFAULT_STYLE['BackColour'])
        self.back_color_picker.colorChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("back_color"), self.back_color_picker)
        self.bottom_back_color_picker = ColorPicker(DEFAULT_STYLE['Bottom_BackColour'])
        self.form_layout.addRow(tr("bottom_back_color"), self.bottom_back_color_picker)

        # Bold, Italic, Underline, StrikeOut
        self.bold_check = QCheckBox()
        self.bold_check.stateChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("bold"), self.bold_check)
        self.bottom_bold_check = QCheckBox()
        self.form_layout.addRow(tr("bottom_bold"), self.bottom_bold_check)

        self.italic_check = QCheckBox()
        self.italic_check.stateChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("italic"), self.italic_check)
        self.bottom_italic_check = QCheckBox()
        self.form_layout.addRow(tr("bottom_italic"), self.bottom_italic_check)

        self.underline_check = QCheckBox()
        self.underline_check.stateChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("underline"), self.underline_check)

        self.strikeout_check = QCheckBox()
        self.strikeout_check.stateChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("strikeout"), self.strikeout_check)

        # ScaleX, ScaleY
        self.scale_x_spin = QSpinBox()
        self.scale_x_spin.setRange(1, 1000)
        self.scale_x_spin.valueChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("scale_x"), self.scale_x_spin)

        self.scale_y_spin = QSpinBox()
        self.scale_y_spin.setRange(1, 1000)
        self.scale_y_spin.valueChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("scale_y"), self.scale_y_spin)

        # Spacing
        self.spacing_spin = QSpinBox()
        self.spacing_spin.setRange(-100, 100)
        self.spacing_spin.valueChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("spacing"), self.spacing_spin)

        # Angle
        self.angle_spin = QSpinBox()
        self.angle_spin.setRange(-360, 360)
        self.angle_spin.valueChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("angle"), self.angle_spin)

        # BorderStyle
        self.border_style_combo = QComboBox()
        self.border_style_combo.addItems([tr("border_style_outline"), tr("border_style_opaque")])
        self.border_style_combo.currentIndexChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("border_style"), self.border_style_combo)

        # Outline (border size)
        self.outline_spin = QDoubleSpinBox()
        self.outline_spin.setSingleStep(0.1)
        self.outline_spin.setRange(0.0, 10.0)
        self.outline_spin.setDecimals(1)
        self.outline_spin.valueChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("outline_size"), self.outline_spin)

        # Shadow
        self.shadow_spin = QDoubleSpinBox()
        self.shadow_spin.setRange(0.0, 10.0)
        self.shadow_spin.setSingleStep(0.1)
        self.shadow_spin.setDecimals(1)
        self.shadow_spin.valueChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("shadow_size"), self.shadow_spin)

        # Alignment
        self.alignment_group = QGroupBox(tr("alignment"))
        self.alignment_group.setStyleSheet("QGroupBox { margin-bottom: 12px;margin-top:12px }")
        self.alignment_layout = QGridLayout()
        self.alignment_buttons = []
        for i in range(1, 10):
            btn = QPushButton(str(i))
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, val=i: self.set_alignment(val))
            self.alignment_buttons.append(btn)
        positions = [(0, 0, 7), (0, 1, 8), (0, 2, 9),
                     (1, 0, 4), (1, 1, 5), (1, 2, 6),
                     (2, 0, 1), (2, 1, 2), (2, 2, 3)]
        for row, col, val in positions:
            self.alignment_layout.addWidget(self.alignment_buttons[val - 1], row, col)
        self.alignment_group.setLayout(self.alignment_layout)
        self.alignment_group.setStyleSheet("""
    QGroupBox {
        margin-top: 14px;
        padding-top: 10px;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 10px;
        padding: 0 3px;
    }
""")
        self.form_layout.addRow(self.alignment_group)

        # Margins
        self.margin_l_spin = QSpinBox()
        self.margin_l_spin.setRange(0, 1000)
        self.margin_l_spin.valueChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("margin_left"), self.margin_l_spin)

        self.margin_r_spin = QSpinBox()
        self.margin_r_spin.setRange(0, 1000)
        self.margin_r_spin.valueChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("margin_right"), self.margin_r_spin)

        self.margin_v_spin = QSpinBox()
        self.margin_v_spin.setRange(0, 1000)
        self.margin_v_spin.valueChanged.connect(self.update_preview)
        self.form_layout.addRow(tr("margin_vertical"), self.margin_v_spin)

        self.form_group.setLayout(self.form_layout)
        self.scroll_area.setWidget(self.form_group)

        content_layout.addWidget(self.scroll_area)

        # Preview
        self.preview_group = QGroupBox('')
        preview_layout = QVBoxLayout()
        self.preview_widget = PreviewWidget()
        preview_layout.addWidget(self.preview_widget)
        self.preview_group.setLayout(preview_layout)
        content_layout.addWidget(self.preview_group)

        self.main_layout.addLayout(content_layout)

        # Buttons
        self.buttons_layout = QHBoxLayout()
        self.save_btn = QPushButton(tr("save_settings"))
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.clicked.connect(self.save_settings)
        self.save_btn.setMinimumSize(QSize(200, 35))
        self.restore_btn = QPushButton(tr("restore"))
        self.restore_btn.clicked.connect(self.restore_defaults)
        self.restore_btn.setMaximumSize(QSize(150, 20))
        self.restore_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn = QPushButton(tr("close_window"))
        self.close_btn.clicked.connect(self.close)
        self.close_btn.setMaximumSize(QSize(150, 20))
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.buttons_layout.addWidget(self.save_btn)
        self.buttons_layout.addWidget(self.restore_btn)
        self.buttons_layout.addWidget(self.close_btn)
        self.main_layout.addLayout(self.buttons_layout)

        # 读取全局设置（不属于预设）
        self.cjk_len.setText(str(settings.get("cjk_len", "15")))
        self.other_len.setText(str(settings.get("other_len", "40")))

        # 延迟初始化预设，避免窗口构造时卡顿
        QTimer.singleShot(10, self.init_presets)

    # ------------------------------------------------------------------
    # 预设相关
    # ------------------------------------------------------------------
    def init_presets(self):
        """初始化预设下拉框并加载默认预设。"""
        # 确保目录存在
        try:
            Path(PRESET_DIR).mkdir(parents=True, exist_ok=True)
        except Exception:
            pass

        # 读取所有预设名
        presets = sorted([f.stem for f in Path(PRESET_DIR).glob('*.json')])

        # 目录为空：尝试从 ass.json 复制为 default.json，否则用 DEFAULT_STYLE 创建
        if not presets:
            if Path(JSON_FILE).exists():
                try:
                    shutil.copy(JSON_FILE, f'{PRESET_DIR}/default.json')
                    presets = ['default']
                except Exception:
                    pass
            if not presets:
                try:
                    with open(f'{PRESET_DIR}/default.json', 'w', encoding='utf-8') as f:
                        json.dump(DEFAULT_STYLE, f, indent=4, ensure_ascii=False)
                    presets = ['default']
                except Exception:
                    pass

        # 完全失败：直接使用 DEFAULT_STYLE
        if not presets:
            self.apply_style(dict(DEFAULT_STYLE))
            return

        # 读取上次保存的默认预设名
        last = presets[0]
        if Path(PRESET_INI).exists():
            try:
                saved = Path(PRESET_INI).read_text(encoding='utf-8').strip()
                if saved in presets:
                    last = saved
            except Exception:
                pass

        # 填充下拉框
        self.preset_combo.blockSignals(True)
        self.preset_combo.clear()
        self.preset_combo.addItems(presets)
        self.preset_combo.setCurrentText(last)
        self.preset_combo.blockSignals(False)

        self.current_preset = last
        self.load_preset(last)

    def load_preset(self, name):
        """从预设 json 加载样式到界面。"""
        path = Path(PRESET_DIR) / f'{name}.json'
        try:
            with open(path, 'r', encoding='utf-8') as f:
                style = json.load(f)
        except Exception:
            style = dict(DEFAULT_STYLE)
        self.apply_style(style)

    def apply_style(self, style):
        """把 style 字典应用到所有控件。"""
        self.font_combo.setCurrentFont(style.get('Fontname', 'Arial'))
        self.bottom_font_combo.setCurrentFont(style.get('Bottom_Fontname', 'Arial'))
        self.font_size_spin.setValue(style.get('Fontsize', 16))
        self.bottom_font_size_spin.setValue(style.get('Bottom_Fontsize', 16))

        self.primary_color_picker.color = ColorPicker.parse_color(style.get('PrimaryColour', '&H00FFFFFF&'))
        self.primary_color_picker.update_swatch()
        self.bottom_primary_color_picker.color = ColorPicker.parse_color(style.get('Bottom_PrimaryColour', '&H00FFFFFF&'))
        self.bottom_primary_color_picker.update_swatch()

        self.secondary_color_picker.color = ColorPicker.parse_color(style.get('SecondaryColour', '&H00FFFFFF&'))
        self.secondary_color_picker.update_swatch()
        self.outline_color_picker.color = ColorPicker.parse_color(style.get('OutlineColour', '&H00000000&'))
        self.outline_color_picker.update_swatch()
        self.back_color_picker.color = ColorPicker.parse_color(style.get('BackColour', '&H00000000&'))
        self.back_color_picker.update_swatch()
        self.bold_check.setChecked(bool(style.get('Bold', 0)))
        self.italic_check.setChecked(bool(style.get('Italic', 0)))

        self.bottom_secondary_color_picker.color = ColorPicker.parse_color(style.get('Bottom_SecondaryColour', '&H00FFFFFF&'))
        self.bottom_secondary_color_picker.update_swatch()
        self.bottom_outline_color_picker.color = ColorPicker.parse_color(style.get('Bottom_OutlineColour', '&H00000000&'))
        self.bottom_outline_color_picker.update_swatch()
        self.bottom_back_color_picker.color = ColorPicker.parse_color(style.get('Bottom_BackColour', '&H00000000&'))
        self.bottom_back_color_picker.update_swatch()
        self.bottom_bold_check.setChecked(bool(style.get('Bottom_Bold', 0)))
        self.bottom_italic_check.setChecked(bool(style.get('Bottom_Italic', 0)))

        self.underline_check.setChecked(bool(style.get('Underline', 0)))
        self.strikeout_check.setChecked(bool(style.get('StrikeOut', 0)))
        self.scale_x_spin.setValue(style.get('ScaleX', 100))
        self.scale_y_spin.setValue(style.get('ScaleY', 100))
        self.spacing_spin.setValue(style.get('Spacing', 0))
        self.angle_spin.setValue(style.get('Angle', 0))
        self.border_style_combo.setCurrentIndex(0 if style.get('BorderStyle', 1) == 1 else 1)
        self.outline_spin.setValue(style.get('Outline', 1))
        self.shadow_spin.setValue(style.get('Shadow', 0))
        self.set_alignment(style.get('Alignment', 2))
        self.margin_l_spin.setValue(style.get('MarginL', 10))
        self.margin_r_spin.setValue(style.get('MarginR', 10))
        self.margin_v_spin.setValue(style.get('MarginV', 10))

    def on_preset_changed(self, name):
        """下拉框切换预设时加载对应 json。"""
        if not name or name == self.current_preset:
            return
        self.current_preset = name
        self.load_preset(name)

    def _add_preset_to_combo(self, name):
        """将预设名加入下拉框并选中。"""
        self.preset_combo.blockSignals(True)
        if self.preset_combo.findText(name) < 0:
            self.preset_combo.addItem(name)
        self.preset_combo.setCurrentText(name)
        self.preset_combo.blockSignals(False)

    def save_as_preset(self):
        """另存为：弹框输入名字，覆盖其他预设前确认。"""
        name, ok = QInputDialog.getText(
            self, tr("preset_name"), tr("enter_preset_name"),
            QLineEdit.Normal, self.current_preset or ""
        )
        if not ok:
            return
        name = name.strip()
        if not name:
            return
        # 过滤非法文件名字符
        name = re.sub(r'[\\/:*?"<>|]', '_', name)
        preset_path = Path(PRESET_DIR) / f'{name}.json'
        try:
            has_collision = name != self.current_preset and preset_path.exists()
        except OSError:
            has_collision = False
        if has_collision:
            answer = QMessageBox.question(
                self, tr("save_as"), tr("overwrite_preset_confirm", name),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.current_preset = name
        self._add_preset_to_combo(name)
        self.save_settings(continue_open=True)

    # ------------------------------------------------------------------
    # 对齐方式
    # ------------------------------------------------------------------
    def set_alignment(self, value):
        for btn in self.alignment_buttons:
            btn.setChecked(False)
        self.alignment_buttons[value - 1].setChecked(True)
        self.update_preview()

    def get_alignment(self):
        for i, btn in enumerate(self.alignment_buttons):
            if btn.isChecked():
                return i + 1
        return 2

    # ------------------------------------------------------------------
    # 保存 / 恢复
    # ------------------------------------------------------------------
    def save_settings(self,continue_open=False):
        style = self.get_current_style()

        # 尚未关联预设：弹框输入名字
        if not self.current_preset:
            name, ok = QInputDialog.getText(
                self, tr("preset_name"), tr("enter_preset_name")
            )
            if not ok:
                return
            name = name.strip()
            if not name:
                return
            name = re.sub(r'[\\/:*?"<>|]', '_', name)
            self.current_preset = name
            self._add_preset_to_combo(name)

        try:
            preset_path = Path(PRESET_DIR) / f'{self.current_preset}.json'
            with open(preset_path, 'w', encoding='utf-8') as f:
                json.dump(style, f, indent=4, ensure_ascii=False)

            # 记录上次使用的默认预设名
            Path(PRESET_INI).write_text(self.current_preset, encoding='utf-8')
        except Exception:
            pass

        settings['cjk_len'] = self.cjk_len.text()
        settings['other_len'] = self.other_len.text()
        settings.save()
        if not continue_open:
            self.close()

    def restore_defaults(self):
        """恢复为 DEFAULT_STYLE（不改文件，用户点击保存后才生效）。"""
        self.apply_style(dict(DEFAULT_STYLE))

    def get_current_style(self):
        style = {
            'Name': self.current_preset or 'Default',
            'Fontname': self.font_combo.currentText(),
            'Bottom_Fontname': self.bottom_font_combo.currentText(),
            'Fontsize': self.font_size_spin.value(),
            'Bottom_Fontsize': self.bottom_font_size_spin.value(),
            'PrimaryColour': self.primary_color_picker.to_ass_color(),
            'Bottom_PrimaryColour': self.bottom_primary_color_picker.to_ass_color(),
            'SecondaryColour': self.secondary_color_picker.to_ass_color(),
            'OutlineColour': self.outline_color_picker.to_ass_color(),
            'BackColour': self.back_color_picker.to_ass_color(),
            'Bold': 1 if self.bold_check.isChecked() else 0,
            'Italic': 1 if self.italic_check.isChecked() else 0,
            'Bottom_SecondaryColour': self.bottom_secondary_color_picker.to_ass_color(),
            'Bottom_OutlineColour': self.bottom_outline_color_picker.to_ass_color(),
            'Bottom_BackColour': self.bottom_back_color_picker.to_ass_color(),
            'Bottom_Bold': 1 if self.bottom_bold_check.isChecked() else 0,
            'Bottom_Italic': 1 if self.bottom_italic_check.isChecked() else 0,
            'Underline': 1 if self.underline_check.isChecked() else 0,
            'StrikeOut': 1 if self.strikeout_check.isChecked() else 0,
            'ScaleX': self.scale_x_spin.value(),
            'ScaleY': self.scale_y_spin.value(),
            'Spacing': self.spacing_spin.value(),
            'Angle': self.angle_spin.value(),
            'BorderStyle': 1 if self.border_style_combo.currentIndex() == 0 else 3,
            'Outline': self.outline_spin.value(),
            'Shadow': self.shadow_spin.value(),
            'Alignment': self.get_alignment(),
            'MarginL': self.margin_l_spin.value(),
            'MarginR': self.margin_r_spin.value(),
            'MarginV': self.margin_v_spin.value(),
            'Encoding': 1
        }
        return style

    # ------------------------------------------------------------------
    # 预览刷新（防抖）
    # ------------------------------------------------------------------
    def update_preview(self):
        """触发预览刷新（防抖：60ms 内多次调用只执行最后一次）。"""
        if self._preview_timer is not None:
            self._preview_timer.start()

    def _refresh_preview(self):
        try:
            style = self.get_current_style()
            self.preview_widget.update_preview(style)
        except Exception:
            pass