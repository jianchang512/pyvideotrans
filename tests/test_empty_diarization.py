import sys
from types import ModuleType, SimpleNamespace

import pytest

from videotrans.process import _audio_speakers


def _inputs(tmp_path):
    input_file = tmp_path / "audio.wav"
    input_file.write_bytes(b"")
    subtitles_file = tmp_path / "subtitles.json"
    subtitles_file.write_text("[[0, 1000]]", encoding="utf-8")
    return input_file, subtitles_file, tmp_path / "speaker.json"


def _run_cam(tmp_path, monkeypatch, empty=True, words_file=None):
    pipelines = ModuleType("modelscope.pipelines")
    turns = [] if empty else [[0.0, 1.0, 0]]
    pipelines.pipeline = lambda **_kwargs: lambda *_args, **_kwargs: {"text": turns}
    modelscope = ModuleType("modelscope")
    modelscope.pipelines = pipelines
    monkeypatch.setitem(sys.modules, "modelscope", modelscope)
    monkeypatch.setitem(sys.modules, "modelscope.pipelines", pipelines)

    input_file, subtitles_file, speaker_file = _inputs(tmp_path)
    result = _audio_speakers.cam_speakers(
        input_file=input_file,
        subtitles_file=subtitles_file,
        speak_file=speaker_file,
        words_file=words_file,
    )
    return result, speaker_file


def _run_pyannote(tmp_path, monkeypatch, empty=True, words_file=None):
    turn = SimpleNamespace(start=0.0, end=1.0)

    class EmptyDiarization:
        def itertracks(self, yield_label=False):
            assert yield_label is True
            return iter(()) if empty else iter(((turn, None, "SPEAKER_00"),))

    class Pipeline:
        @classmethod
        def from_pretrained(cls, _path):
            return cls()

        def to(self, _device):
            return None

        def __call__(self, _audio, **_kwargs):
            return EmptyDiarization()

    task = SimpleNamespace(Specifications=object, Problem=object, Resolution=object)
    audio = ModuleType("pyannote.audio")
    audio.Pipeline = Pipeline
    audio.core = SimpleNamespace(task=task)
    pyannote = ModuleType("pyannote")
    pyannote.audio = audio
    torch = SimpleNamespace(
        serialization=SimpleNamespace(add_safe_globals=lambda _values: None),
        torch_version=SimpleNamespace(TorchVersion=object),
        device=lambda value: value,
    )
    torchaudio = ModuleType("torchaudio")
    torchaudio.load = lambda _path: (object(), 16000)
    monkeypatch.setattr(_audio_speakers, "_hook_hf", lambda: None)
    monkeypatch.setitem(sys.modules, "pyannote", pyannote)
    monkeypatch.setitem(sys.modules, "pyannote.audio", audio)
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "torchaudio", torchaudio)

    input_file, subtitles_file, speaker_file = _inputs(tmp_path)
    result = _audio_speakers.pyannote_speakers(
        input_file=input_file,
        subtitles_file=subtitles_file,
        speak_file=speaker_file,
        words_file=words_file,
    )
    return result, speaker_file


def _run_built(tmp_path, monkeypatch, empty=True, words_file=None):
    class Audio:
        def __getitem__(self, _key):
            return []

    class Config:
        def __init__(self, **_kwargs):
            pass

        def validate(self):
            return True

    class EmptyResult(list):
        def sort_by_start_time(self):
            return self

    class Diarization:
        sample_rate = 16000

        def __init__(self, _config):
            pass

        def process(self, _audio, callback=None):
            assert callback is not None
            if empty:
                return EmptyResult()
            return EmptyResult([SimpleNamespace(start=0.0, end=1.0, speaker=0)])

    librosa = ModuleType("librosa")
    librosa.resample = lambda audio, **_kwargs: audio
    soundfile = ModuleType("soundfile")
    soundfile.read = lambda *_args, **_kwargs: (Audio(), 16000)
    sherpa = ModuleType("sherpa_onnx")
    sherpa.OfflineSpeakerDiarizationConfig = Config
    sherpa.OfflineSpeakerSegmentationModelConfig = Config
    sherpa.OfflineSpeakerSegmentationPyannoteModelConfig = Config
    sherpa.SpeakerEmbeddingExtractorConfig = Config
    sherpa.FastClusteringConfig = Config
    sherpa.OfflineSpeakerDiarization = Diarization
    monkeypatch.setitem(sys.modules, "librosa", librosa)
    monkeypatch.setitem(sys.modules, "soundfile", soundfile)
    monkeypatch.setitem(sys.modules, "sherpa_onnx", sherpa)
    monkeypatch.setattr(_audio_speakers, "ROOT_DIR", str(tmp_path))
    model = tmp_path / "models/onnx/nemo_en_titanet_small.onnx"
    model.parent.mkdir(parents=True)
    model.touch()

    input_file, subtitles_file, speaker_file = _inputs(tmp_path)
    result = _audio_speakers.built_speakers(
        input_file=input_file,
        subtitles_file=subtitles_file,
        speak_file=speaker_file,
        language="en",
        words_file=words_file,
    )
    return result, speaker_file


@pytest.mark.parametrize("run_backend", (_run_cam, _run_pyannote, _run_built))
def test_empty_diarization_is_reported_as_failure(tmp_path, monkeypatch, run_backend):
    result, speaker_file = run_backend(tmp_path, monkeypatch)

    assert result == (False, "0 speakers")
    assert not speaker_file.exists()


@pytest.mark.parametrize("run_backend", (_run_cam, _run_pyannote, _run_built))
def test_empty_diarization_preserves_words_file(tmp_path, monkeypatch, run_backend):
    words_file = tmp_path / "words_timestamp.json"
    original_words = '[{"word": "hello", "start": 0.0, "end": 0.4}, {"word": "world", "start": 0.5, "end": 0.9}]'
    words_file.write_text(original_words, encoding="utf-8")

    result, speaker_file = run_backend(
        tmp_path,
        monkeypatch,
        words_file=words_file,
    )

    assert result == (False, "0 speakers")
    assert words_file.read_text(encoding="utf-8") == original_words
    assert not speaker_file.exists()


@pytest.mark.parametrize("run_backend", (_run_cam, _run_pyannote, _run_built))
def test_nonempty_diarization_still_writes_speakers(tmp_path, monkeypatch, run_backend):
    result, speaker_file = run_backend(tmp_path, monkeypatch, empty=False)

    assert result == (True, None)
    assert speaker_file.read_text(encoding="utf-8") == '["spk0"]'
