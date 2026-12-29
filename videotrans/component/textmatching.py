import platform
import sys
import os
import re
import difflib
import datetime
import traceback
import time
import unicodedata
from pathlib import Path

from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                               QLabel, QPushButton, QTextEdit, QFileDialog,
                               QComboBox, QCheckBox,  QMessageBox)
from PySide6.QtCore import Qt, QThread, Signal, Slot, QSettings, QUrl

from videotrans.configure.config import ROOT_DIR, settings, defaulelang, tr, app_cfg
from videotrans.configure import config
from videotrans.configure.constants import FASTER_MODELS_DICT
from videotrans.ui._bottom_btn import _Bottom_btn_layout

from videotrans.util._ffmpeg_audio import conver_to_16k
from videotrans.util.help_down import check_and_down_hf



# ==========================================
# 2. 核心逻辑线程
# ==========================================

def s_to_srt_time(seconds):
    if seconds is None:
        return "00:00:00,000"
    td = datetime.timedelta(seconds=seconds)
    total_seconds = int(td.total_seconds())
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    millis = int(td.microseconds / 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"


# 不以空格分词的文字（泰、老挝、藏、缅甸、高棉、中、日、韩）及全角符号，可在任意字符后换行
NO_SPACE_SCRIPTS = re.compile(
    '[\u0e00-\u109f\u1100-\u11ff\u1780-\u17ff\u2e80-\ua4cf\uac00-\ud7ff'
    '\uf900-\ufaff\ufe00-\ufe6f\uff00-\uffef\U00020000-\U000effff]'
)


def _is_spaced_letter(char):
    """是否为以空格分词的文字（俄语、希腊语、波兰语、阿拉伯语等）的字母、数字或附加符号"""
    if NO_SPACE_SCRIPTS.match(char):
        return False
    return char.isalpha() or char.isdecimal() or unicodedata.category(char) in ('Mn', 'Mc')


def _splits_a_word(text, pos):
    """在 text[pos] 之后换行是否会把一个单词拆成两半"""
    # don’t、п’ять 中的撇号和波斯语的零宽不连字位于单词内部
    if text[pos] in '’\u200c' and 0 < pos < len(text) - 1:
        return _is_spaced_letter(text[pos - 1]) and _is_spaced_letter(text[pos + 1])
    return _is_spaced_letter(text[pos])


class AlignmentWorker(QThread):
    log_signal = Signal(str)
    finished_signal = Signal(str)
    error_signal = Signal(str)

    def __init__(self, audio_path, text_content, model_name, device, compute_type,language=None):
        super().__init__()
        self.audio_path = audio_path
        self.text_content = text_content
        self.device = device
        self.model_name=model_name
        self.compute_type = compute_type
        self.language =None if language=='auto' else  language
        self.local_dir = f'{ROOT_DIR}/models/models--' + FASTER_MODELS_DICT[model_name].replace('/', '--')

    def run(self):
        try:
            self.log_signal.emit(tr("status_loading_model", self.model_name, self.device))
            check_and_down_hf(self.model_name, FASTER_MODELS_DICT[self.model_name], self.local_dir, callback=self._progress_callback)
            from faster_whisper import WhisperModel

            try:
                model = WhisperModel(self.local_dir, device=self.device, compute_type=self.compute_type)
            except Exception as e:
                if self.device == "cuda":
                    self.log_signal.emit(tr("status_cuda_fail"))
                    model = WhisperModel(self.local_dir, device="cpu", compute_type="float32")
                else:
                    raise e

            self.log_signal.emit(tr("status_transcribing"))
            tempfile = f'{config.TEMP_DIR}/textmatching-{time.time()}.wav'
            try:
                conver_to_16k(self.audio_path, tempfile)
                segments, info = model.transcribe(
                    tempfile,
                    vad_filter=True,
                    condition_on_previous_text=False,
                    word_timestamps=True,
                    language=self.language,
                    temperature=0.0,
                    initial_prompt=settings.get(f'initial_prompt_{self.language.replace("-", "_")}') if self.language and self.language != 'auto' else None,
                    beam_size=int(settings.get('beam_size', 5)),
                    best_of=int(settings.get('best_of', 5)),
                    repetition_penalty=float(settings.get('repetition_penalty', 1.0)),
                    compression_ratio_threshold=float(settings.get('compression_ratio_threshold', 2.2)),
                )
            finally:
                Path(tempfile).unlink(missing_ok=True)

            # ---------- 1. 收集 whisper 字符级时间戳 ----------
            whisper_chars = []
            seg_count = 0
            for segment in segments:
                seg_count += 1
                if seg_count % 5 == 0:
                    self.log_signal.emit(tr("status_processing_seg", seg_count))
                self.log_signal.emit(segment.text)
                if not segment.words:
                    continue
                for word in segment.words:
                    w_text = word.word.strip()
                    if not w_text:
                        continue
                    duration = word.end - word.start
                    char_duration = duration / len(w_text)
                    for i, char in enumerate(w_text):
                        whisper_chars.append({
                            'char': char,
                            'start': word.start + (i * char_duration),
                            'end': word.start + ((i + 1) * char_duration),
                        })

            self.log_signal.emit(tr("status_extracted", len(whisper_chars)))

            # ---------- 2. 字符分类与规范化 ----------
            def _is_punc_or_space(ch):
                if not ch:
                    return True
                if ch.strip() == "":
                    return True
                cat = unicodedata.category(ch)
                return cat.startswith("P") or cat.startswith("Z")

            def _norm(ch):
                # 拉丁字母统一小写，提升匹配率；CJK 字符 isalpha() 也返回 True，但 lower() 无影响
                return ch.lower() if ch.isalpha() else ch

            # 文稿侧：建立 original_char 与规范化比较序列的映射
            target_chars_map = []
            comparison_target = []
            comp_to_orig_map = []  # comparison_target 索引 -> target_chars_map 索引
            for orig_idx, char in enumerate(self.text_content):
                is_punc = _is_punc_or_space(char)
                target_chars_map.append({
                    'original_char': char,
                    'is_punc': is_punc,
                    'start': None,
                    'end': None,
                })
                if not is_punc:
                    comparison_target.append(_norm(char))
                    comp_to_orig_map.append(orig_idx)

            # whisper 侧：同样过滤标点/空白，保留到 whisper_chars 的索引
            comparison_whisper = []
            comp_whisper_map = []  # comparison_whisper 索引 -> whisper_chars 索引
            for w_idx, wc in enumerate(whisper_chars):
                if not _is_punc_or_space(wc['char']):
                    comparison_whisper.append(_norm(wc['char']))
                    comp_whisper_map.append(w_idx)

            self.log_signal.emit(tr("status_aligning"))

            # ---------- 3. 分块模糊对齐 ----------
            # 策略：SequenceMatcher 找精确锚点 → 对 replace 间隙做局部 NW 对齐
            # 这样既保持性能（O(N) 级别），又能容忍 ASR 错别字

            def _nw_align(seq1, seq2, match=2.0, mismatch=-1.0, gap=-1.0):
                """字符级 Needleman-Wunsch 对齐，返回 [(i, j), ...]，None 表示 gap"""
                n, m = len(seq1), len(seq2)
                if n == 0 or m == 0:
                    return [(i, None) for i in range(n)] + [(None, j) for j in range(m)]
                dp = [[0.0] * (m + 1) for _ in range(n + 1)]
                ptr = [[0] * (m + 1) for _ in range(n + 1)]
                for i in range(1, n + 1):
                    dp[i][0] = i * gap
                    ptr[i][0] = 1
                for j in range(1, m + 1):
                    dp[0][j] = j * gap
                    ptr[0][j] = 2
                for i in range(1, n + 1):
                    for j in range(1, m + 1):
                        s = match if seq1[i - 1] == seq2[j - 1] else mismatch
                        diag = dp[i - 1][j - 1] + s
                        up = dp[i - 1][j] + gap
                        left = dp[i][j - 1] + gap
                        best = max(diag, up, left)
                        dp[i][j] = best
                        if best == diag:
                            ptr[i][j] = 0
                        elif best == up:
                            ptr[i][j] = 1
                        else:
                            ptr[i][j] = 2
                i, j = n, m
                path = []
                while i > 0 or j > 0:
                    if i > 0 and j > 0 and ptr[i][j] == 0:
                        path.append((i - 1, j - 1))
                        i -= 1
                        j -= 1
                    elif i > 0 and (j == 0 or ptr[i][j] == 1):
                        path.append((i - 1, None))
                        i -= 1
                    else:
                        path.append((None, j - 1))
                        j -= 1
                path.reverse()
                return path

            matcher = difflib.SequenceMatcher(
                None, comparison_target, comparison_whisper, autojunk=False
            )
            target_to_whisper = [None] * len(comparison_target)

            for tag, i1, i2, j1, j2 in matcher.get_opcodes():
                if tag == 'equal':
                    for k in range(i2 - i1):
                        target_to_whisper[i1 + k] = j1 + k
                elif tag == 'replace':
                    # 局部 NW：处理错别字、漏字、多字
                    local_path = _nw_align(
                        comparison_target[i1:i2],
                        comparison_whisper[j1:j2],
                    )
                    for lt, lw in local_path:
                        if lt is not None and lw is not None:
                            target_to_whisper[i1 + lt] = j1 + lw
                # delete（文稿有 ASR 无）/ insert（ASR 有文稿无）留 None

            # 分配已匹配字符的时间戳
            match_count = 0
            for t_idx, w_idx in enumerate(target_to_whisper):
                if w_idx is None:
                    continue
                orig_idx = comp_to_orig_map[t_idx]
                wc = whisper_chars[comp_whisper_map[w_idx]]
                target_chars_map[orig_idx]['start'] = wc['start']
                target_chars_map[orig_idx]['end'] = wc['end']
                match_count += 1

            self.log_signal.emit(tr("status_aligned", match_count))

            # ---------- 4. 插值修复 ----------
            non_punc_indices = [i for i, x in enumerate(target_chars_map) if not x['is_punc']]

            if non_punc_indices:
                # 找第一个已匹配字符的位置和起点时间
                first_matched_pos = None
                first_matched_start = None
                for pos, idx in enumerate(non_punc_indices):
                    if target_chars_map[idx]['start'] is not None:
                        first_matched_pos = pos
                        first_matched_start = target_chars_map[idx]['start']
                        break

                if first_matched_pos is not None:
                    # (a) 开头未匹配字符：从 first_matched_start 往前均匀推算，不侵入音频开头空白
                    if first_matched_pos > 0:
                        n_leading = first_matched_pos
                        # 保守估计：每字符 0.15s，但不小于 0
                        total_leading_dur = min(n_leading * 0.15, first_matched_start)
                        if total_leading_dur <= 0.0:
                            # 音频第一个声音就在 t=0，全部压到 0
                            for pos in range(first_matched_pos):
                                idx = non_punc_indices[pos]
                                target_chars_map[idx]['start'] = 0.0
                                target_chars_map[idx]['end'] = 0.0
                        else:
                            step = total_leading_dur / n_leading
                            base = first_matched_start - total_leading_dur
                            for pos in range(first_matched_pos):
                                idx = non_punc_indices[pos]
                                target_chars_map[idx]['start'] = base + pos * step
                                target_chars_map[idx]['end'] = base + (pos + 1) * step

                    # (b) 中间及尾部未匹配：按前后已匹配字符做均匀插值
                    pos = first_matched_pos + 1
                    while pos < len(non_punc_indices):
                        if target_chars_map[non_punc_indices[pos]]['start'] is not None:
                            pos += 1
                            continue
                        seg_start = pos
                        while (pos < len(non_punc_indices)
                               and target_chars_map[non_punc_indices[pos]]['start'] is None):
                            pos += 1
                        seg_end = pos
                        seg_len = seg_end - seg_start
                        prev_idx = non_punc_indices[seg_start - 1]
                        prev_end = target_chars_map[prev_idx]['end']
                        if prev_end is None:
                            prev_end = 0.0

                        if seg_end < len(non_punc_indices):
                            next_idx = non_punc_indices[seg_end]
                            next_start = target_chars_map[next_idx]['start']
                            if next_start is not None and next_start > prev_end:
                                step = (next_start - prev_end) / seg_len
                            else:
                                step = 0.05
                        else:
                            step = 0.15

                        for k in range(seg_len):
                            idx = non_punc_indices[seg_start + k]
                            target_chars_map[idx]['start'] = prev_end + k * step
                            target_chars_map[idx]['end'] = prev_end + (k + 1) * step

            # (c) 标点/空白字符：继承前一个非标点的 end（或后一个非标点的 start）
            for idx, item in enumerate(target_chars_map):
                if item['start'] is None and item['is_punc']:
                    prev_idx = None
                    for k in range(idx - 1, -1, -1):
                        if (not target_chars_map[k]['is_punc']
                                and target_chars_map[k]['end'] is not None):
                            prev_idx = k
                            break
                    next_idx = None
                    for k in range(idx + 1, len(target_chars_map)):
                        if (not target_chars_map[k]['is_punc']
                                and target_chars_map[k]['start'] is not None):
                            next_idx = k
                            break
                    if prev_idx is not None:
                        item['start'] = target_chars_map[prev_idx]['end']
                        item['end'] = target_chars_map[prev_idx]['end']
                    elif next_idx is not None:
                        item['start'] = target_chars_map[next_idx]['start']
                        item['end'] = target_chars_map[next_idx]['start']

            # ---------- 5. SRT 生成（保留原有断句逻辑） ----------
            self.log_signal.emit(tr("status_generating"))
            srt_parts = []
            srt_index = 1
            sentence_buffer = []
            line_start_time = None
            line_end_time = 0.0
            MAX_CHARS = 30
            punctuations = {'，', '。', '？', '！', '；', '：', ',', '.', '?', '!', ';', ':'}

            for idx, item in enumerate(target_chars_map):
                char = item['original_char']
                is_punc = item['is_punc']
                start = item['start']
                end = item['end']

                if char.strip() == "" and not is_punc:
                    continue

                if not is_punc and start is not None:
                    if line_start_time is None:
                        line_start_time = start
                    if end is not None:
                        line_end_time = end

                sentence_buffer.append(char)

                should_break = False
                # 1. 标点强制换行（紧邻两侧十进制数字的分隔符除外）
                is_numeric_separator = (
                    char in {'.', ',', ':', '：'}
                    and 0 < idx < len(target_chars_map) - 1
                    and target_chars_map[idx - 1]['original_char'].isdecimal()
                    and target_chars_map[idx + 1]['original_char'].isdecimal()
                )
                if char in punctuations and not is_numeric_separator:
                    should_break = True
                # 2. 原文换行
                elif char == '\n':
                    should_break = True
                # 3. 文件末尾（须先于长度限制判断，否则会丢失较长的最后一行）
                elif idx == len(target_chars_map) - 1:
                    should_break = True
                # 4. 长度限制
                elif len(sentence_buffer) >= MAX_CHARS:
                    if char.strip() == "":
                        should_break = True
                    elif ord(char) > 255 and not _splits_a_word(self.text_content, idx):
                        should_break = True
                    elif len(sentence_buffer) >= MAX_CHARS + 20:
                        should_break = True

                if should_break and sentence_buffer:
                    text_line = "".join(sentence_buffer).strip()
                    if text_line and line_start_time is not None:
                        self.log_signal.emit(text_line)
                        srt_parts.append(
                            f"{srt_index}\n"
                            f"{s_to_srt_time(line_start_time)} --> {s_to_srt_time(line_end_time)}\n"
                            f"{text_line}\n"
                        )
                        srt_index += 1
                    sentence_buffer = []
                    line_start_time = None

            if not srt_parts:
                self.error_signal.emit(tr("msg_no_alignment_cues"))
                return

            final_srt = "\n".join(srt_parts)
            self.finished_signal.emit(final_srt)

        except Exception as e:
            err_msg = traceback.format_exc()
            self.error_signal.emit(str(e) + "\n\n" + err_msg)

    def _progress_callback(self, data):
        if not data:
            return
        if isinstance(data,str):
            return self.log_signal.emit(data)
        msg_type = data.get("type")
        percent = data.get("percent")
        filename = data.get("filename")

        if msg_type == "file":
            self.log_signal.emit(f"Downloading {filename} {percent:.2f}%")
        else:
            current_file_idx = data.get("current")
            total_files = data.get("total")
            self.log_signal.emit(f"Downloading {current_file_idx}/{total_files} files")



# ==========================================
# 3. 界面主类
# ==========================================

class TEXTMATCHING(QWidget,_Bottom_btn_layout):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("MyTools", "WhisperForceAlign")
        self.setWindowTitle(tr("text_match_window_title"))
        self.resize(800, 700)
        self.worker = None
        self.output_key="textmatching_output_data"


        self.init_ui()
        self.load_settings()

    def init_ui(self):
        self.setWindowIcon(QIcon(f"{ROOT_DIR}/videotrans/styles/icon.ico"))
        main_layout = QVBoxLayout()
        main_layout.setSpacing(10)
        self.setLayout(main_layout)

        # 1. 音频选择

        audio_layout = QHBoxLayout()
        btn_audio = QPushButton(tr("btn_browse"))
        btn_audio.clicked.connect(self.select_audio)
        btn_audio.setCursor(Qt.PointingHandCursor)
        btn_audio.setMinimumHeight(30)
        audio_layout.addWidget(QLabel(tr("group_audio")))
        audio_layout.addWidget(btn_audio)
        main_layout.addLayout(audio_layout)
        self.audio_label = QLabel(tr("no_audio_selected"))
        self.audio_label.setStyleSheet("""color:#aaa;margin-left:10px""")
        main_layout.addWidget(self.audio_label)

        # 2.1 文件选择行
        file_layout = QHBoxLayout()
        self.txt_file_label = QLabel(tr("no_txt_selected"))
        self.txt_file_label.setStyleSheet("color: #aaa;margin-left:10px")
        btn_txt = QPushButton(tr("btn_select_txt"))
        btn_txt.clicked.connect(self.select_txt)
        btn_txt.setCursor(Qt.PointingHandCursor)
        btn_txt.setMinimumHeight(30)
        file_layout.addWidget(QLabel(tr("group_text")))
        file_layout.addWidget(btn_txt)
        main_layout.addLayout(file_layout)
        main_layout.addWidget(self.txt_file_label)


        # 2.2 标签 + 清空按钮行
        label_btn_layout = QHBoxLayout()
        label_btn_layout.addWidget(QLabel(tr("label_paste_text")))
        label_btn_layout.addStretch() # 弹簧，把清空按钮顶到右边

        btn_clear = QPushButton(tr("btn_clear"))
        btn_clear.setCursor(Qt.PointingHandCursor)
        btn_clear.setToolTip("Clear text")
        # 直接连接 clear 槽函数
        btn_clear.clicked.connect(self.clear_text_edit)
        btn_clear.setCursor(Qt.PointingHandCursor)

        label_btn_layout.addWidget(btn_clear)
        main_layout.addLayout(label_btn_layout)

        # 2.3 文本框
        self.text_edit = QTextEdit()
        self.text_edit.setPlaceholderText(tr("placeholder_text"))
        main_layout.addWidget(self.text_edit)

        # 3. 设置

        settings_layout = QHBoxLayout()

        settings_layout.addWidget(QLabel(tr("label_model")))
        self.combo_model = QComboBox()
        self.combo_model.setMinimumWidth(150)
        self.combo_model.addItems([ "large-v2", "large-v3","large-v3-turbo", "medium","tiny"])
        settings_layout.addWidget(self.combo_model)
        settings_layout.addWidget(QLabel(tr("Speech language")))
        self.language = QComboBox()
        self.language.setMinimumWidth(100)
        self.language.addItems(["auto", "zh", "en", "ja", "ko","ru","es","de","fr","it","pt","vi","th","ms","ar","kk","hi","hu","id","tr","nl","he","bn","ur","uk","nl","sw","yue"])
        settings_layout.addWidget(self.language)

        settings_layout.addStretch()

        self.check_cuda = QCheckBox(tr("check_cuda"))
        self.check_cuda.setChecked(True)
        settings_layout.addWidget(self.check_cuda)
        main_layout.addLayout(settings_layout)

        # 4. 操作区 (开始按钮 + 打开文件夹按钮)
        operation_layout = QHBoxLayout()

        self.btn_start = QPushButton(tr("btn_start"))
        self.btn_start.setFixedHeight(40)
        self.btn_start.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.btn_start.setCursor(Qt.PointingHandCursor)
        self.btn_start.clicked.connect(self.start_process)
        operation_layout.addWidget(self.btn_start)

        main_layout.addLayout(operation_layout)

        # 5. 日志区
        self.log_label = QLabel(tr("status_ready"))
        self.log_label.setAlignment(Qt.AlignCenter)
        self.log_label.setStyleSheet("padding: 10px; color: #aaa;")
        self.log_label.setWordWrap(True)
        main_layout.addWidget(self.log_label)
        main_layout.addLayout(self.get_bottom_btn_layout())

    # 辅助槽函数：清空文本框
    def clear_text_edit(self):
        self.text_edit.clear()


    # ==========================
    # 配置保存与读取逻辑
    # ==========================
    def load_settings(self):
        """启动时加载配置"""
        saved_model = self.settings.value("model_size", "large-v3-turbo")
        index = self.combo_model.findText(saved_model)
        if index != -1:
            self.combo_model.setCurrentIndex(index)
        language = self.settings.value("language", "auto")
        self.language.setCurrentText(language)

        use_cuda = self.settings.value("use_cuda", True, type=bool)
        self.check_cuda.setChecked(use_cuda)

        self.last_audio_dir = self.settings.value("last_audio_dir", "")
        self.last_txt_dir = self.settings.value("last_txt_dir", "")

    def save_current_settings(self):
        """保存当前面板上的设置"""
        self.settings.setValue("model_size", self.combo_model.currentText())
        self.settings.setValue("language", self.language.currentText())
        self.settings.setValue("use_cuda", self.check_cuda.isChecked())

    # ==========================
    # 业务逻辑
    # ==========================
    def select_audio(self):
        start_dir = self.last_audio_dir if self.last_audio_dir else ""
        path, _ = QFileDialog.getOpenFileName(self, tr("dialog_select_audio"), start_dir, "Audio Video Files (*.wav *.mp3 *.m4a *.flac *.aac *.mp4 *.mkv *.mov *.mpeg *.flv *.avi *.mpeg *.wmv *.wma *.ogg *.webm)")

        if path:
            self.audio_label.setText(path)
            self.audio_label.setStyleSheet("color: #ff0;")
            new_dir = os.path.dirname(path)
            self.last_audio_dir = new_dir
            self.settings.setValue("last_audio_dir", new_dir)

    def select_txt(self):
        start_dir = self.last_txt_dir if self.last_txt_dir else ""
        path, _ = QFileDialog.getOpenFileName(self, tr("dialog_select_txt"), start_dir, "Text Files (*.txt)")

        if path:
            self.txt_file_label.setText(path)
            self.txt_file_label.setStyleSheet("color: #ff0;")
            new_dir = os.path.dirname(path)
            self.last_txt_dir = new_dir
            self.settings.setValue("last_txt_dir", new_dir)

            try:
                with open(path, 'r', encoding='utf-8') as f:
                    self.text_edit.clear()
                    self.text_edit.setText(f.read())
            except Exception as e:
                QMessageBox.warning(self, tr("msg_warning"), tr("msg_read_txt_fail", str(e)))

    def start_process(self):
        self.save_current_settings()
        audio_path = self.audio_label.text()
        if audio_path == tr("no_audio_selected") or not os.path.exists(audio_path):
            QMessageBox.warning(self, tr("msg_warning"), tr("msg_select_audio_first"))
            return

        text_content = self.text_edit.toPlainText().strip()
        if not text_content:
            txt_path = self.txt_file_label.text()
            if txt_path != tr("no_txt_selected") and os.path.exists(txt_path):
                try:
                    with open(txt_path, 'r', encoding='utf-8') as f:
                        text_content = f.read()
                except Exception as e:
                    QMessageBox.critical(self, tr("msg_error"), tr("msg_read_txt_fail", str(e)))
                    return
            else:
                QMessageBox.warning(self, tr("msg_warning"), tr("msg_provide_text"))
                return

        if not text_content:
             QMessageBox.warning(self, tr("msg_warning"), tr("msg_text_empty"))
             return

        self.btn_start.setEnabled(False)
        self.btn_start.setText(tr("btn_processing"))
        self.log_label.setText(tr("status_init"))
        self.log_label.setStyleSheet("padding: 10px; border-radius: 5px; color: #148CD2;")

        model_size = self.combo_model.currentText()
        language = self.language.currentText()
        device = "cuda" if self.check_cuda.isChecked() else "cpu"
        compute_type = "float16" if device == "cuda" else "float32"

        self.worker = AlignmentWorker(audio_path, text_content, model_size, device, compute_type,language)
        self.worker.log_signal.connect(self.update_log)
        self.worker.finished_signal.connect(self.process_finished)
        self.worker.error_signal.connect(self.process_error)
        self.worker.start()

    @Slot(str)
    def update_log(self, message):
        self.log_label.setText(message)

    @Slot(str)
    def process_finished(self, srt_content):
        audio_path = self.audio_label.text()
        base_name = Path(audio_path).stem
        srt_path = os.path.normpath(f"{self.output_data.text()}/{base_name}.srt")

        try:
            with open(srt_path, 'w', encoding='utf-8') as f:
                f.write(srt_content)

            self.log_label.setText(tr("status_saved", srt_path))
            self.log_label.setStyleSheet("padding: 10px; border-radius: 5px; color: #ff0;")


        except Exception as e:
            self.process_error(tr("msg_save_fail", str(e)))

        self.reset_ui_state()

    @Slot(str)
    def process_error(self, error_msg):
        self.log_label.setText(tr("status_error"))
        self.log_label.setStyleSheet("background-color: #fff1f0; padding: 10px; border-radius: 5px; color: #cf1322;")
        self.reset_ui_state()
        QMessageBox.critical(self, tr("msg_error"), error_msg)

    def reset_ui_state(self):
        self.btn_start.setEnabled(True)
        self.btn_start.setText(tr("btn_start"))


