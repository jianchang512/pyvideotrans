import copy,os
import shutil
import time
from pathlib import Path

from videotrans.configure.config import tr, logger
from videotrans.translator import run as run_trans
from videotrans.util.help_misc import vail_file
from videotrans.util.help_srt import get_subtitle_from_srt, delete_punc, delete_ellipsis


class TranslateMixin:

    def trans(self) -> None:
        _st=time.time()
        if self._exit() or not self.should_trans: return

        self.precent += 3
        self.signal(text=tr('starttrans'))

        if vail_file(self.cfg.target_sub):
            self.signal(
                text=Path(self.cfg.target_sub).read_text(encoding="utf-8", errors="ignore"),
                type='replace_subtitle'
            )
            if (self.cfg.app_mode == 'tiqu'
                    and Path(self.cfg.target_sub).parent == Path(self.cfg.cache_folder)
                    and not (Path(self.cfg.target_dir) / f"{self.cfg.noextname}.srt").exists()):
                self._publish_extracted_srt()
            return

        rawsrt = get_subtitle_from_srt(self.cfg.source_sub, is_file=True)
        self.signal(text=tr('kaishitiquhefanyi'))

        target_srt = run_trans(
            translate_type=self.cfg.translate_type,
            text_list=copy.deepcopy(rawsrt),
            uuid=self.uuid,
            source_code=self.cfg.source_language_code,
            target_code=self.cfg.target_language_code,
            is_cuda=self.cfg.is_cuda,
            model_name=self.cfg.translate_model_name
        )
        if self._exit():  return

        target_srt = self.check_target_sub(rawsrt, target_srt)
        # 删除原字幕标点
        if self.cfg.fix_punc==2:
            for it in rawsrt:
                it['text']=delete_punc(it['text'])
            self._save_srt_target(rawsrt, self.cfg.source_sub)
        # 无需配音或提取模式，在此移除标点
        if self.cfg.app_mode=='tiqu' or not self.should_dubbing:
            for it in target_srt:
                it['text']=delete_ellipsis(it['text'])
                if self.cfg.fix_punc==2:
                    it['text']=delete_punc(it['text'])


        if self.cfg.app_mode=='tiqu':
            try:
                shutil.copy2(self.cfg.source_sub, os.path.normpath(f"{self.cfg.target_dir}/{self.cfg.noextname}-{self.cfg.source_language_code}.srt"))
            except OSError as e:
                logger.exception(f'copy2 error:{e}',exc_info=True)
            if self.cfg.output_srt > 0 and self.cfg.source_language_code != self.cfg.target_language_code:
                _source_srt_len = len(rawsrt)
                for i, it in enumerate(target_srt):
                    if i < _source_srt_len and self.cfg.output_srt == 1:
                        it['text'] = ("\n".join([rawsrt[i]['text'].strip(), it['text'].strip()])).strip()
                    elif i < _source_srt_len and self.cfg.output_srt == 2:
                        it['text'] = ("\n".join([it['text'].strip(), rawsrt[i]['text'].strip()])).strip()

        self._save_srt_target(target_srt, self.cfg.target_sub)

        if self.cfg.app_mode == 'tiqu':
            self._publish_extracted_srt()

        self.signal(text=tr('endtrans'))
        logger.debug(f'[字幕翻译阶段结束耗时]:{time.time()-_st}s')

    def _publish_extracted_srt(self) -> None:
        output = Path(self.cfg.target_dir) / f"{self.cfg.noextname}.srt"
        if self.cfg.copysrt_rawvideo:
            output = Path(self.cfg.name).with_suffix('.srt')
        elif self._extraction_source_from_output:
            # The existing video-named subtitle was supplied as source input.
            output = output.with_name(f"{self.cfg.noextname}-{self.cfg.target_language_code}.srt")
        if not output.exists():
            shutil.copy2(self.cfg.target_sub, output)
