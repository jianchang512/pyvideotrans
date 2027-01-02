"""An explicitly looped background must reach the end of the dub, even for short overruns."""
import shutil
from types import SimpleNamespace

import pytest

pytest.importorskip("pydub.generators")
from pydub import AudioSegment
from pydub.generators import WhiteNoise

from videotrans.task._stage_audio import AudioMixin

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg and ffprobe are required"
)


@pytest.mark.parametrize("stage", ["_separate", "_back_music"])
@pytest.mark.parametrize(
    "dub_ms,loop,expect_bed_at_end",
    [(1500, 1, True), (2000, 1, True), (2750, 1, True), (3000, 1, True),
     (3500, 1, True), (2750, 0, False)],
)
def test_background_covers_dub_when_looping(tmp_path, stage, dub_ms, loop, expect_bed_at_end):
    voice, background = tmp_path / "target.wav", tmp_path / "instrument.wav"
    AudioSegment.silent(duration=dub_ms, frame_rate=48000).export(voice, format="wav")
    WhiteNoise(sample_rate=48000).to_audio_segment(duration=2000, volume=-12).export(background, format="wav")

    class Task(AudioMixin):
        should_dubbing = True

        def _exit(self):
            return False

        def signal(self, **kwargs):
            pass

    task = Task()
    task.cfg = SimpleNamespace(
        target_wav=voice.as_posix(), cache_folder=tmp_path.as_posix(), background_music=background.as_posix(),
        embed_bgm=True, instrument=background.as_posix(), loop_backaudio=loop, backaudio_volume=0.8,
    )
    getattr(task, stage)()

    mixed = AudioSegment.from_wav(task.cfg.target_wav)
    assert len(mixed) == dub_ms
    assert mixed[100:250].rms > 100
    assert (mixed[-250:-50].rms > 100) == expect_bed_at_end
