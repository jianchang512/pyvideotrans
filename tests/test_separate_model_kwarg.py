from types import SimpleNamespace

import pytest

from videotrans.process import _audio_separate
from videotrans.task import _stage_prepare, separate_worker


class _BranchReached(Exception):
    pass


def _run_separator(monkeypatch, callback, kwargs):
    events = []

    def download(_folder, files):
        events.append(("download", tuple(files)))
        if {file.rsplit("/", 1)[-1].split("?", 1)[0] for file in files} == {
            "vocals.fp16.onnx",
            "accompaniment.fp16.onnx",
        }:
            return
        raise _BranchReached

    def spleeter(**_kwargs):
        events.append(("spleeter",))
        return True, None

    def audiocpp(**call_kwargs):
        events.append(("audiocpp", call_kwargs["uvr_model"]))
        return True, None

    monkeypatch.setattr(_audio_separate, "down_file_from_hf", download)
    monkeypatch.setattr(_audio_separate, "vocal_bgm_spleeter", spleeter)
    monkeypatch.setattr(_audio_separate, "_use_audiocpp", audiocpp)

    try:
        callback(**kwargs)
    except _BranchReached:
        pass
    return events


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("spleeter", [("download", ("vocals.fp16.onnx", "accompaniment.fp16.onnx")), ("spleeter",)]),
        ("mel_band_roformer", [("audiocpp", "mel_band_roformer")]),
        ("UVR-MDX-NET-Inst_HQ_3", [("download", ("UVR-MDX-NET-Inst_HQ_3.onnx",))]),
    ],
)
def test_separate_worker_forwards_selected_model(monkeypatch, tmp_path, model, expected):
    submitted = {}
    timeouts = []
    emitted = []

    class Future:
        @staticmethod
        def result(timeout):
            timeouts.append(timeout)
            return True, None

    def submit(callback, **kwargs):
        submitted.update(callback=callback, kwargs=kwargs)
        return Future()

    monkeypatch.setattr(
        separate_worker.GlobalProcessManager, "submit_task_cpu", submit
    )
    monkeypatch.setattr(separate_worker.tools, "set_process", lambda **_kwargs: None)

    if model in {"mel_band_roformer", "bs_roformer"}:
        from videotrans.util import gpus, help_audiocpp

        monkeypatch.setattr(
            help_audiocpp, "download_audiocpp_check", lambda **_kwargs: None
        )
        monkeypatch.setattr(gpus, "cpp_device", lambda **_kwargs: "cuda:0")
        from videotrans.configure import constants

        monkeypatch.setattr(constants, "IS_MAC_INTEL", False)

    worker = object.__new__(separate_worker.SeparateWorker)
    worker.file = str(tmp_path / "input.wav")
    worker.out = str(tmp_path)
    worker.uuid = "separate-model-test"
    worker.uvr_model = model
    worker.error = None
    worker.finish_event = SimpleNamespace(emit=emitted.append)

    worker.run()

    assert timeouts == [7200 * 2]
    assert emitted[-1] == "succeed"
    assert submitted["kwargs"]["uvr_model"] == model
    events = _run_separator(monkeypatch, submitted["callback"], submitted["kwargs"])
    normalized = [
        (
            event[0],
            tuple(path.rsplit("/", 1)[-1].split("?", 1)[0] for path in event[1]),
        )
        if event[0] == "download"
        else event
        for event in events
    ]
    assert normalized == expected


@pytest.mark.parametrize(
    ("is_mac_intel", "expected_device", "cpp_calls"),
    [(True, "cpu", []), (False, "cuda:0", [True])],
)
def test_separate_worker_uses_supported_roformer_device(
    monkeypatch, tmp_path, is_mac_intel, expected_device, cpp_calls
):
    submitted = {}
    actual_cpp_calls = []
    emitted = []
    timeouts = []

    class Future:
        @staticmethod
        def result(timeout):
            timeouts.append(timeout)
            return True, None

    def submit(_callback, **kwargs):
        submitted.update(kwargs)
        return Future()

    from videotrans.configure import constants
    from videotrans.util import gpus, help_audiocpp

    monkeypatch.setattr(constants, "IS_MAC_INTEL", is_mac_intel)
    monkeypatch.setattr(
        help_audiocpp, "download_audiocpp_check", lambda **_kwargs: None
    )
    monkeypatch.setattr(
        gpus,
        "cpp_device",
        lambda **kwargs: actual_cpp_calls.append(kwargs["is_cuda"]) or "cuda:0",
    )
    monkeypatch.setattr(
        separate_worker.GlobalProcessManager, "submit_task_cpu", submit
    )
    monkeypatch.setattr(separate_worker.tools, "set_process", lambda **_kwargs: None)

    worker = object.__new__(separate_worker.SeparateWorker)
    worker.file = str(tmp_path / "input.wav")
    worker.out = str(tmp_path)
    worker.uuid = "separate-device-test"
    worker.uvr_model = "mel_band_roformer"
    worker.error = None
    worker.finish_event = SimpleNamespace(emit=emitted.append)

    worker.run()

    assert worker.error is None
    assert timeouts == [7200 * 2]
    assert emitted[-1] == "succeed"
    assert submitted["device_name"] == expected_device
    assert actual_cpp_calls == cpp_calls


def test_prepare_stage_forwards_selected_model(monkeypatch, tmp_path):
    submitted = {}
    monkeypatch.setattr(_stage_prepare, "runffmpeg", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(_stage_prepare, "vail_file", lambda _path: False)

    stage = object.__new__(_stage_prepare.PrepareMixin)
    stage.uuid = "prepare-model-test"
    stage.cfg = SimpleNamespace(
        name=str(tmp_path / "input.mp4"),
        source_wav=str(tmp_path / "source.wav"),
        cache_folder=str(tmp_path),
        vocal=str(tmp_path / "vocal.wav"),
        instrument=str(tmp_path / "instrument.wav"),
        target_dir=str(tmp_path / "target"),
        uvr_model="spleeter",
        is_cuda=False,
    )
    stage._new_process = lambda **kwargs: submitted.update(kwargs) or False

    stage._split_audio_byraw(True)

    assert submitted["kwargs"]["uvr_model"] == "spleeter"
    events = _run_separator(
        monkeypatch, submitted["callback"], submitted["kwargs"]
    )
    normalized = [
        (
            event[0],
            tuple(path.rsplit("/", 1)[-1].split("?", 1)[0] for path in event[1]),
        )
        if event[0] == "download"
        else event
        for event in events
    ]
    assert normalized == [
        ("download", ("vocals.fp16.onnx", "accompaniment.fp16.onnx")),
        ("spleeter",),
    ]


def test_prepare_stage_without_model_uses_default(monkeypatch, tmp_path):
    submitted = {}
    monkeypatch.setattr(_stage_prepare, "runffmpeg", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(_stage_prepare, "vail_file", lambda _path: False)

    stage = object.__new__(_stage_prepare.PrepareMixin)
    stage.uuid = "prepare-default-model-test"
    stage.cfg = SimpleNamespace(
        name=str(tmp_path / "input.mp4"),
        source_wav=str(tmp_path / "source.wav"),
        cache_folder=str(tmp_path),
        vocal=str(tmp_path / "vocal.wav"),
        instrument=str(tmp_path / "instrument.wav"),
        target_dir=str(tmp_path / "target"),
        uvr_model=None,
        is_cuda=False,
    )
    stage._new_process = lambda **kwargs: submitted.update(kwargs) or False

    stage._split_audio_byraw(True)

    assert submitted["kwargs"]["uvr_model"] is None
    events = _run_separator(
        monkeypatch, submitted["callback"], submitted["kwargs"]
    )
    assert [
        tuple(path.rsplit("/", 1)[-1].split("?", 1)[0] for path in event[1])
        for event in events
        if event[0] == "download"
    ] == [("UVR-MDX-NET-Inst_HQ_4.onnx",)]
