

def openwin():
    from videotrans.winform import get_cls
    from videotrans.util._ffmpeg_runner import runffmpeg
    from videotrans.util._srt_parse import get_subtitle_from_srt, subtitle_file_encoding
    from videotrans.util.help_misc import show_error
    import json
    import os
    import shutil
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from PySide6.QtCore import QThread, Signal, QUrl,QTimer
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtWidgets import QFileDialog
    from videotrans.configure.config import tr,app_cfg, params
    from videotrans.configure import config

    def ffmpeg_input(file, tmp):
        """将 GBK 或带 BOM 的 UTF-16/32 字幕另存为 UTF-8，避免 ffmpeg 漏掉字幕或输出空文件。"""
        encoding = subtitle_file_encoding(file)
        if encoding == 'utf-8-sig':
            return file
        try:
            with open(file, encoding=encoding, newline='') as f:
                text = f.read()
        except UnicodeDecodeError:
            # 无法解码时仍将原文件交给 ffmpeg
            return file
        utf8_file = os.path.join(tmp, 'input' + Path(file).suffix)
        Path(utf8_file).write_bytes(text.encode('utf-8'))
        return utf8_file

    def convert_with_ffmpeg(file, target=None):
        """导出 TXT 时先转为临时 SRT，读取后与临时输入文件一并清理。"""
        with TemporaryDirectory(dir=config.TEMP_DIR) as tmp:
            source = ffmpeg_input(file, tmp)
            output = target or os.path.join(tmp, 'converted.srt')
            runffmpeg(["-y", "-i", os.path.normpath(source), output])
            if target is None:
                return get_subtitle_from_srt(output, is_file=True)

    class CompThread(QThread):
        uito = Signal(str)

        def __init__(self, *, parent=None, subtitlefiles=None, target_format=""):
            super().__init__(parent=parent)
            self.subtitlefiles = subtitlefiles
            self.target_format = target_format.lower()

        def post(self, type='logs', text=""):
            self.uito.emit(json.dumps({"type": type, "text": text}))

        def run(self):
            try:
                target_dir=winobj.output_data.text()
                failures = []
                for i, v in enumerate(self.subtitlefiles):
                    # 单个文件失败时继续处理后续文件
                    try:
                        raw_path = Path(v)
                        # 格式不变直接复制
                        if raw_path.suffix.lower() == f'.{self.target_format}':
                            target_file = os.path.normpath(target_dir + f'/{raw_path.name}')
                            if not (os.path.exists(target_file) and os.path.samefile(v, target_file)):
                                shutil.copy2(v, target_file)
                            continue
                        if self.target_format == 'txt':
                            if raw_path.name.lower().endswith('.srt'):
                                srt_list = get_subtitle_from_srt(v, is_file=True)
                            else:
                                srt_list = convert_with_ffmpeg(v)
                            txt_list = []
                            for srt in srt_list:
                                txt_list.append(srt['text'])
                            with open(os.path.normpath(target_dir + f"/{Path(v).stem}.{self.target_format}"), 'w', encoding='utf-8') as f:
                                f.write("\n".join(txt_list))
                            continue
                        convert_with_ffmpeg(v, os.path.join(target_dir, f"{raw_path.stem}.{self.target_format}"))
                    except Exception as e:  # noqa: BLE001
                        from videotrans.configure.excepts import get_msg_from_except
                        failures.append(f"{Path(v).name}: {get_msg_from_except(e)}")
                    finally:
                        jd = round((i + 1) * 100 / len(self.subtitlefiles), 2)
                        self.post(type='jd', text=f'{jd}%')
            except Exception as e:
                from videotrans.configure.excepts import get_msg_from_except
                self.post(type='error', text=get_msg_from_except(e))
            else:
                if failures:
                    self.post(type='error', text="\n".join(failures))
                else:
                    self.post(type="ok", text='Ended')

    def feed(d):
        if winobj.has_done:
            return
        d = json.loads(d)
        if d['type'] == "error":
            winobj.has_done = True
            show_error(d['text'])
            winobj.startbtn.setText(tr("start operate"))
            winobj.startbtn.setDisabled(False)
            winobj.logs.setText(d['text'])
            winobj.logs.setStyleSheet("""color:#ff0000""")
        elif d['type'] == 'jd' or d['type'] == 'logs':
            winobj.logs.setText(d['text'])
        else:
            winobj.has_done = True
            winobj.startbtn.setText(tr('zhixingwc'))
            winobj.startbtn.setDisabled(False)
            winobj.logs.setText(tr('quanbuend'))
            winobj.subtitlefiles = []
            winobj.pathdir.setText('')

    def get_file():
        fnames, _ = QFileDialog.getOpenFileNames(winobj, tr('selectmp4'),
                                                 params.get('last_opendir',''), "Subtitles files(*.srt *.vtt *.ass)")
        if len(fnames) < 1:
            return
        winobj.subtitlefiles = []
        for it in fnames:
            winobj.subtitlefiles.append(it)

        if len(winobj.subtitlefiles) > 0:
            params['last_opendir'] = os.path.dirname(fnames[0])
            winobj.pathdir.setText(",".join(winobj.subtitlefiles))

    def start():
        if len(winobj.subtitlefiles) < 1:
            show_error(tr("Must select subtitles"))
            return
        winobj.has_done = False
        winobj.logs.setStyleSheet("""color:#dddddd;text-align:center""")
        winobj.logs.setText("")

        winobj.startbtn.setText(
            tr("under implementation in progress..."))
        winobj.startbtn.setDisabled(True)
        target_format = winobj.formatlist.currentText()
        task = CompThread(parent=winobj, subtitlefiles=winobj.subtitlefiles,
                          target_format=target_format)
        task.uito.connect(feed)
        task.start()
        params['subtitlecover_outformat']=target_format
        params.save()

    winobj = get_cls(Path(__file__).stem)()
    def _bind():
        winobj.selectbtn.clicked.connect(lambda: get_file())
        winobj.startbtn.clicked.connect(start)
        winobj.formatlist.setCurrentText(params.get('subtitlecover_outformat','srt'))
    _bind()
    return winobj

