from pathlib import Path

class DiarizMixin:

    def diariz(self):
        if self._exit() or not self.should_dubbing or not self.cfg.enable_diariz or self.max_speakers == 1 or Path(
                self.cfg.cache_folder + "/speaker.json").exists():
            return
        self._diariz_common(subtitle_sub=self.cfg.source_sub)

