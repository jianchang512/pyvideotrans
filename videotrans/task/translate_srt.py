import copy,os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from videotrans.configure._paths import ROOT_DIR
from videotrans.configure.config import tr, logger, settings
from videotrans.task._base import BaseTask
from videotrans.task.taskcfg import TaskCfgSTS, SrtItem
from videotrans.translator import run, AI_TRANS_CHANNELS, LLAMA_CPP_INDEX

"""
批量 翻译字幕 面板
"""


@dataclass
class TranslateSrt(BaseTask):
    cfg: TaskCfgSTS = field(default_factory=TaskCfgSTS, repr=False)
    # 输出格式，例如单语字幕 双语字幕等。
    out_format: int = field(init=True, default=0)
    # 固定应该翻译
    should_trans: bool = True

    def __post_init__(self):
        super().__post_init__()
        # 存放目标文件夹
        if not self.cfg.target_dir:
            self.cfg.target_dir = f"{ROOT_DIR}/output"
        # 生成目标字幕文件
        self.cfg.target_sub = self.cfg.target_dir + '/' + self.cfg.noextname + f'.{self.cfg.target_language_code}.srt'

        self.cfg.source_sub = self.cfg.name
        # 如果原始和结果文件相同，为避免覆盖，提前复制
        if self.cfg.name == self.cfg.target_sub:
            shutil.copy2(self.cfg.source_sub, os.path.normpath(f"{self.cfg.source_sub}-OriginalSubtitles.srt"))
        self.signal(text=tr("Transation subtitles"))
        Path(self.cfg.target_dir).mkdir(parents=True, exist_ok=True)
        if self.cfg.cache_folder:
            Path(self.cfg.cache_folder).mkdir(parents=True, exist_ok=True)
        logger.debug(f'{self}')

    def __repr__(self):
        _msg = []
        isTrue = {True: tr("Selected"), False: tr("Not-Selected")}
        outs=[
            tr("Monolingual subtitles"),
            tr("Target language up(Bilingual)"),
            tr("Target language under(Bilingual)")
        ]
        from videotrans.util.tools import get_tanslate_type
        _msg.append(tr("Text  Or Srt  Translation"))
        _msg.append(f'{self.cfg.name=}, \n{self.cfg.target_sub=}')
        _msg.append(f"{tr('Translate channel')}:{get_tanslate_type(self.cfg.translate_type)},{tr('Speech language')}:{self.cfg.source_language},{tr('Target lang')}:{self.cfg.target_language}")
        if self.cfg.translate_type in AI_TRANS_CHANNELS and self.cfg.translate_type != LLAMA_CPP_INDEX:
            _msg.append(f"{isTrue[settings['aisendsrt']]} {tr('Send SRT')}, {tr('aitrans_thread_title')}:{settings.get('aitrans_thread')}")
        else:
            _msg.append(f'{tr("trans_thread_title")}: {settings.get("trans_thread")}')
        _msg.append(f'{tr("Out format")}: {outs[self.out_format]}')
        _msg.append(f'{self.cfg=}')
        return "\n".join(_msg)


    def trans(self):
        if self._exit(): return
        from videotrans.util.help_srt import get_subtitle_from_srt
        source_sub_list: List[SrtItem] = get_subtitle_from_srt(self.cfg.source_sub)
        raw_subtitles = run(
            translate_type=self.cfg.translate_type,
            text_list=copy.deepcopy(source_sub_list),
            uuid=self.uuid,
            source_code=self.cfg.source_language_code,
            target_code=self.cfg.target_language_code,
            is_cuda=self.cfg.is_cuda,
            model_name=self.cfg.translate_model_name
        )
        if not raw_subtitles or len(raw_subtitles) < 1:
            from videotrans.configure.excepts import TranslateSrtError
            raise TranslateSrtError(tr("Translation subtitles result is empty"))

        if self._exit(): return
        raw_subtitles = self.check_target_sub(source_sub_list, raw_subtitles)

        for it in raw_subtitles:
            it['text']=it['text'].strip().strip('...').strip('…').strip()

        # 单语字幕
        if self.out_format == 0:
            self._save_srt_target(raw_subtitles, self.cfg.target_sub)
            self.signal(text=Path(self.cfg.target_sub).read_text(encoding='utf-8'), type='replace')
            return

        target_length = len(raw_subtitles)
        srt_string = ""
        # 双语字幕
        for i, it in enumerate(source_sub_list):
            if self.out_format == 1:
                tmp_text = f"{raw_subtitles[i]['text'].strip()}\n" if i < target_length else ''
                tmp_text += it["text"].strip()
            else:
                tmp_text = f"{raw_subtitles[i]['text'].strip()}" if i < target_length else ''
                tmp_text = f"{it['text'].strip()}\n{tmp_text}"
            srt_string += f"{it['line']}\n{it['time']}\n{tmp_text.strip()}\n\n"
        self.cfg.target_sub = self.cfg.target_sub[:-4] + f'-{self.out_format}.srt'
        with Path(self.cfg.target_sub).open('w', encoding='utf-8') as f:
            f.write(srt_string)
        self.signal(text=srt_string, type='replace')

    def task_done(self):
        if self._exit(): return
        self.set_end(True)
