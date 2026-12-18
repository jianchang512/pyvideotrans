import json
from pathlib import Path

from videotrans import logger
from videotrans.configure.config import settings
from videotrans.util._srt_parse import get_subtitle_from_srt


class DiarizMixin:

    def diariz(self):
        # 只要 do_diarize 是 False,无论是否选中都不分离说话人
        if self._exit() or not self.should_dubbing or not self.do_diarize or not self.cfg.enable_diariz or self.max_speakers == 1 or Path(
                self.cfg.cache_folder + "/speaker.json").exists():
            return

        self._diariz_common()
        words_file=self.cfg.cache_folder+"/words_timestamp.json"# 字级时间戳数据，若存在则重新断句，以便分离更准确
        if Path(words_file).exists() and not Path(self.cfg.cache_folder + "/speaker.json").exists():
            all_words=json.loads(Path(words_file).read_text(encoding="utf-8"))
            if not all_words or not all(
                    isinstance(it, dict) and it.get("speaker") for it in all_words):
                logger.warning('字级时间戳中没有说话人标记，说话人分离可能失败，跳过重新断句')
                return
            logger.debug(f'说话人分离完成后填充到字级时间戳数据，需要再次重新断句')
            # 说话人插入字级时间戳数据后，需要重新断句
            min_speech = max(int(float(settings.get('min_speech_duration_ms', 1000))), 200)
            # 最长片段不得大于25s,并且不得小于 _min_speech
            max_speech = min(int(float(settings.get('max_speech_duration_s', 6)) * 1000), 25000)
            if max_speech<=min_speech:
                max_speech=min_speech+1000
            from videotrans.process._stt_utils import resegment_for_spk
            resegment_for_spk(
                all_words=all_words,
                language=self.cfg.detect_language.split("-")[0],
                max_speech_ms=max_speech,
                min_speech_ms=min_speech,
                subtitle_file=self.cfg.source_sub,
                speaker_file=self.cfg.cache_folder + "/speaker.json"
            )
            self.source_srt_list = get_subtitle_from_srt(self.cfg.source_sub, is_file=True)
