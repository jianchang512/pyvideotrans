import sys
import types

import pytest

CHANNELS = (
    "audiocpp",
    "chatterbox",
    "mosstts",
    "supertonic",
    "vits",
    "zipvoice",
)


class _Tensor:
    ndim = 1

    def detach(self):
        return self

    def cpu(self):
        return self

    def numpy(self):
        return [1]


class _Samples:
    samples = (1,)
    sample_rate = 24000


def _instance(cls, queue):
    tts = cls.__new__(cls)
    tts.queue_tts = queue
    tts.is_redubb = False
    tts.is_cuda = False
    tts.language = "en"
    tts.local_dir = "unused"
    tts.model_name = "mock"
    tts.gguf_obj = {}
    tts.speed = 1
    tts.len = len(queue)
    tts.signal = lambda **kwargs: None
    tts.convert_to_wav = lambda *args: None
    tts.get_ref_wav = lambda item: ("reference.wav", "reference text")
    return tts


def _run(channel, texts, monkeypatch, tmp_path):
    soundfile = types.ModuleType("soundfile")
    soundfile.write = lambda *args, **kwargs: None
    monkeypatch.setitem(sys.modules, "soundfile", soundfile)
    monkeypatch.setitem(sys.modules, "sherpa_onnx", types.ModuleType("sherpa_onnx"))
    librosa = types.ModuleType("librosa")
    librosa.load = lambda *args, **kwargs: ([1], 24000)
    monkeypatch.setitem(sys.modules, "librosa", librosa)
    moss_runtime = types.ModuleType("videotrans.mosstts.onnx_tts_runtime")
    moss_runtime.OnnxTtsRuntime = object
    monkeypatch.setitem(
        sys.modules, "videotrans.mosstts.onnx_tts_runtime", moss_runtime
    )
    supertonic_helper = types.ModuleType("videotrans.util.helper_supertonic")
    supertonic_helper.load_text_to_speech = lambda *args: None
    supertonic_helper.load_voice_style = lambda *args, **kwargs: None
    monkeypatch.setitem(
        sys.modules, "videotrans.util.helper_supertonic", supertonic_helper
    )

    from videotrans.tts import (
        _audiocpp,
        _chatterbox,
        _mosstts,
        _supertonic,
        _vits,
        _zipvoice,
    )

    calls = []
    queue = [
        {"text": text, "filename": f"line-{i}.wav", "role": "en_female"}
        for i, text in enumerate(texts)
    ]

    if channel == "audiocpp":
        monkeypatch.setattr(_audiocpp.app_cfg, "exit_soft", False)
        monkeypatch.setattr(_audiocpp, "activate_audiocpp_server", lambda self: None)
        monkeypatch.setattr(
            _audiocpp,
            "vail_file",
            lambda filename: filename.endswith("-24k.wav"),
        )
        tts = _instance(_audiocpp.AudiocppTTS, queue)
        tts._api = lambda payload, filename: calls.append(payload["input"])
    elif channel == "chatterbox":
        class Model:
            sr = 24000

            def generate(self, text, **kwargs):
                calls.append(text)
                return _Tensor()

        package = types.ModuleType("chatterbox")
        package.__path__ = []
        model_module = types.ModuleType("chatterbox.mtl_tts")
        model_module.ChatterboxMultilingualTTS = types.SimpleNamespace(
            from_local=lambda *args, **kwargs: Model()
        )
        monkeypatch.setitem(sys.modules, "chatterbox", package)
        monkeypatch.setitem(sys.modules, "chatterbox.mtl_tts", model_module)
        monkeypatch.setattr(_chatterbox.app_cfg, "exit_soft", False)
        monkeypatch.setattr(_chatterbox, "whisper_device", lambda *args, **kwargs: "cpu")
        monkeypatch.setattr(
            _chatterbox,
            "vail_file",
            lambda filename: filename.endswith("-24k.wav"),
        )
        monkeypatch.setattr(_chatterbox.sf, "write", lambda *args, **kwargs: None)
        tts = _instance(_chatterbox.ChatterBoxTTS, queue)
    elif channel == "mosstts":
        class Runtime:
            def __init__(self, **kwargs):
                self.manifest = {"generation_defaults": {}}

            def synthesize(self, text, **kwargs):
                calls.append(text)

        args = types.SimpleNamespace(
            model_dir="unused",
            cpu_threads=1,
            max_new_frames=1,
            do_sample=False,
            sample_mode="mock",
            execution_provider="cpu",
            text_temperature=1,
            text_top_p=1,
            text_top_k=1,
            audio_temperature=1,
            audio_top_p=1,
            audio_top_k=1,
            audio_repetition_penalty=1,
            enable_wetext_processing=False,
            disable_wetext_processing=False,
            enable_normalize_tts_text=False,
            disable_normalize_tts_text=False,
            voice="mock",
            realtime_streaming_decode=False,
            voice_clone_max_text_tokens=1,
            seed=1,
        )
        monkeypatch.setattr(_mosstts.app_cfg, "exit_soft", False)
        monkeypatch.setattr(_mosstts, "Args", lambda: args)
        monkeypatch.setattr(_mosstts, "OnnxTtsRuntime", Runtime)
        monkeypatch.setattr(
            _mosstts,
            "vail_file",
            lambda filename: filename.endswith("-raw.wav"),
        )
        tts = _instance(_mosstts.MossTTS, queue)
    elif channel == "supertonic":
        class Duration:
            def item(self):
                return 1

        class Wav:
            def __getitem__(self, key):
                return [1]

        class Model:
            sample_rate = 1

            def __call__(self, text, *args):
                calls.append(text)
                return Wav(), Duration()

        monkeypatch.setattr(_supertonic.app_cfg, "exit_soft", False)
        monkeypatch.setattr(_supertonic, "load_text_to_speech", lambda *args: Model())
        monkeypatch.setattr(_supertonic, "load_voice_style", lambda *args, **kwargs: None)
        monkeypatch.setattr(
            _supertonic,
            "vail_file",
            lambda filename: filename.endswith("-tmp.wav"),
        )
        monkeypatch.setattr(_supertonic.sf, "write", lambda *args, **kwargs: None)
        tts = _instance(_supertonic.SupertonicTTS, queue)
    elif channel == "vits":
        class Model:
            def generate(self, text, **kwargs):
                calls.append(text)
                return _Samples()

        monkeypatch.setattr(_vits.app_cfg, "exit_soft", False)
        monkeypatch.setattr(_vits, "_t", lambda *args: (Model(), 0))
        monkeypatch.setattr(
            _vits,
            "vail_file",
            lambda filename: filename.endswith("-24k.wav"),
        )
        monkeypatch.setattr(_vits.sf, "write", lambda *args, **kwargs: None)
        tts = _instance(_vits.VitsCNEN, queue)
    else:
        class Model:
            def generate(self, text, config):
                calls.append(text)
                return _Samples()

        class GenerationConfig:
            def __init__(self):
                self.extra = {}

        reference = tmp_path / "reference.wav"
        reference.touch()
        monkeypatch.setattr(_zipvoice.app_cfg, "exit_soft", False)
        monkeypatch.setattr(
            _zipvoice,
            "sherpa_onnx",
            types.SimpleNamespace(GenerationConfig=GenerationConfig),
        )
        monkeypatch.setattr(_zipvoice.librosa, "load", lambda *args, **kwargs: ([1], 24000))
        monkeypatch.setattr(
            _zipvoice,
            "vail_file",
            lambda filename: filename.endswith("-24k.wav"),
        )
        monkeypatch.setattr(_zipvoice.sf, "write", lambda *args, **kwargs: None)
        tts = _instance(_zipvoice.ZipVoice, queue)
        tts._create_tts = lambda: Model()
        tts.get_ref_wav = lambda item: (reference, "reference text")

    tts._exec()
    return calls


@pytest.mark.parametrize("channel", CHANNELS)
def test_custom_exec_skips_whitespace_only_text(channel, monkeypatch, tmp_path):
    assert _run(channel, ["   \t"], monkeypatch, tmp_path) == []


@pytest.mark.parametrize("channel", CHANNELS)
def test_custom_exec_only_sends_voiced_text(channel, monkeypatch, tmp_path):
    assert _run(channel, ["  ", "Speak this"], monkeypatch, tmp_path) == ["Speak this"]
