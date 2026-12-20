import ast
import builtins
import subprocess
import sys
import types
from pathlib import Path

import pytest
from packaging.requirements import Requirement

try:
    import tomllib
except ImportError:  # pragma: no cover - Python 3.10
    import tomli as tomllib


ROOT = Path(__file__).parents[1]
HEAVY_PACKAGES = {
    "accelerate",
    "bitsandbytes",
    "chatterbox-tts",
    "datasets",
    "diffusers",
    "f5-tts",
    "funasr",
    "g2pw",
    "keras",
    "modelscope",
    "omnivoice",
    "openai-whisper",
    "peft",
    "pyannote-audio",
    "pynini",
    "qwen-tts-pvt",
    "torch",
    "torchaudio",
    "transformers",
    "transformers4576",
    "wetextprocessing",
}


def _normalize(name):
    return name.lower().replace("_", "-").replace(".", "-")


def _metadata():
    with (ROOT / "pyproject.toml").open("rb") as file:
        project = tomllib.load(file)
    with (ROOT / "uv.lock").open("rb") as file:
        lock = tomllib.load(file)
    return project, lock


def _api_requirements():
    project, _ = _metadata()
    return [Requirement(item) for item in project["dependency-groups"]["api"]]


def _api_closure():
    _, lock = _metadata()
    packages = {}
    for package in lock["package"]:
        packages.setdefault(_normalize(package["name"]), []).append(package)

    pending = [(req.name, set(req.extras)) for req in _api_requirements()]
    closure = set()
    processed = set()
    while pending:
        raw_name, extras = pending.pop()
        name = _normalize(raw_name)
        state = (name, frozenset(extras))
        if state in processed:
            continue
        processed.add(state)
        closure.add(name)
        for package in packages.get(name, []):
            dependencies = list(package.get("dependencies", []))
            for extra in extras:
                dependencies.extend(package.get("optional-dependencies", {}).get(extra, []))
            for dependency in dependencies:
                dep_extras = dependency.get("extras", dependency.get("extra", []))
                if isinstance(dep_extras, str):
                    dep_extras = [dep_extras]
                pending.append((dependency["name"], set(dep_extras)))
    return closure


def test_api_group_uses_unpinned_project_dependencies():
    project, _ = _metadata()
    project_names = {
        _normalize(Requirement(item).name) for item in project["project"]["dependencies"]
    }
    requirements = _api_requirements()

    assert requirements
    assert all(_normalize(req.name) in project_names for req in requirements)
    assert all(not req.specifier and req.url is None and req.marker is None for req in requirements)
    extras = {_normalize(req.name): set(req.extras) for req in requirements}
    # 在函数内导入：默认语音识别渠道用 zhconv，默认说话人分离用 librosa
    assert {"faster-whisper", "gradio", "librosa", "ten-vad", "zhconv"} <= extras.keys()
    if "sherpa-onnx" in extras:
        assert "sherpa-onnx-core" in extras
    assert extras["httpx"] == {"socks"}
    assert extras["requests"] == {"socks"}


def test_api_group_lock_closure_has_no_heavy_packages():
    closure = _api_closure()
    blocked = closure & HEAVY_PACKAGES
    blocked.update(name for name in closure if name.startswith("transformers"))
    assert not blocked


LOCAL_ONLY_MODULES = {
    "videotrans.translator._m2m100": "sentencepiece",
    "videotrans.tts._mosstts": "sentencepiece",
    "videotrans.tts._piper": "g2pw",
    "videotrans.process.f5_tts": "f5-tts",
}
# The GUI opens realtime_stt lazily; sherpa-onnx and sounddevice stay in the API group.
SHARED_IMPORT_DIRS = (
    "component", "configure", "mainwin", "task", "util", "winform", "ui",
)
EXTRA_IMPORT_FILES = (
    ROOT / "videotrans/process/vad.py",
    ROOT / "videotrans/process/_stt_utils.py",
)
IMPORT_TO_DISTRIBUTION = {
    "PySide6": "pyside6",
    "aiohttp": "aiohttp",
    "alibabacloud_alimt20181012": "alibabacloud-alimt20181012",
    "alibabacloud_tea_openapi": "alibabacloud-tea-openapi",
    "alibabacloud_tea_util": "alibabacloud-tea-util",
    "azure": "azure-cognitiveservices-speech",
    "camb": "camb-sdk",
    "ctranslate2": "ctranslate2",
    "dashscope": "dashscope",
    "deepgram": "deepgram-sdk",
    "deepl": "deepl",
    "edge_tts": "edge-tts",
    "elevenlabs": "elevenlabs",
    "google": "google-genai",
    "gradio": "gradio",
    "gradio_client": "gradio-client",
    "gtts": "gtts",
    "httpx": "httpx",
    "librosa": "librosa",
    "litellm": "litellm",
    "numpy": "numpy",
    "onnxruntime": "onnxruntime",
    "openai": "openai",
    "pydub": "pydub",
    "pyrubberband": "pyrubberband",
    "qdarkstyle": "qdarkstyle",
    "requests": "requests",
    "scipy": "scipy",
    "sherpa_onnx": "sherpa-onnx",
    "sounddevice": "sounddevice",
    "soundfile": "soundfile",
    "speech_recognition": "speechrecognition",
    "ten_vad": "ten-vad",
    "tenacity": "tenacity",
    "tencentcloud": "tencentcloud-sdk-python-tmt",
    "tqdm": "tqdm",
    "urllib3": "urllib3",
}


def _online_import_files():
    files = [ROOT / name for name in ("sp.py", "cli.py", "webui.py")]
    for directory in SHARED_IMPORT_DIRS:
        files.extend((ROOT / "videotrans" / directory).rglob("*.py"))
    for channel in ("recognition", "translator", "tts"):
        directory = ROOT / "videotrans" / channel
        files.extend(
            path for path in directory.glob("*.py")
            if ".".join(path.relative_to(ROOT).with_suffix("").parts)
            not in LOCAL_ONLY_MODULES
        )
    return sorted(set(files).union(EXTRA_IMPORT_FILES))


def _module_level_imports(tree):
    def walk(node):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            return
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
            return
        if isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                yield node.module.split(".")[0]
            return
        for child in ast.iter_child_nodes(node):
            yield from walk(child)

    for node in tree.body:
        yield from walk(node)


def test_online_module_level_imports_are_in_api_closure():
    closure = _api_closure()
    missing = []
    unmapped = []
    for path in _online_import_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for name in _module_level_imports(tree):
            if name == "videotrans" or name in sys.stdlib_module_names:
                continue
            distribution = IMPORT_TO_DISTRIBUTION.get(name)
            if distribution is None:
                unmapped.append((path.relative_to(ROOT).as_posix(), name))
            elif _normalize(distribution) not in closure:
                missing.append((path.relative_to(ROOT).as_posix(), distribution))
    assert not unmapped
    assert not missing


def _block_torch(monkeypatch):
    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name == "torch" or name.startswith("torch."):
            raise ModuleNotFoundError("torch blocked by test", name="torch")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)


@pytest.fixture
def cli():
    import cli as module

    module.cuda_available.cache_clear()
    yield module
    module.cuda_available.cache_clear()


def test_cli_cuda_helper_falls_back_without_torch(cli, monkeypatch, capsys):
    _block_torch(monkeypatch)
    assert cli.cuda_available(False) is False
    assert cli.cuda_available(True) is False
    assert "torch" in capsys.readouterr().out


def test_cli_cuda_helper_keeps_torch_result(cli, monkeypatch):
    fake_torch = types.ModuleType("torch")
    fake_torch.cuda = types.SimpleNamespace(is_available=lambda: True)
    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    assert cli.cuda_available(True) is True


def test_vtv_cuda_without_torch_prints_once(cli, monkeypatch, capsys):
    args = cli.build_parser().parse_args(["--task", "vtv", "--cuda"])
    _block_torch(monkeypatch)

    params = cli.build_vtv_params(args)

    assert params["is_cuda"] is False
    assert len(capsys.readouterr().out.splitlines()) == 1


def test_broken_torch_install_is_still_reported(cli, monkeypatch):
    from videotrans.util import gpus

    real_import = builtins.__import__

    def broken(name, *args, **kwargs):
        if name == "torch":
            raise ImportError("libcupti.so.12: cannot open shared object file")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", broken)
    with pytest.raises(ImportError, match="libcupti"):
        cli.cuda_available(True)
    with pytest.raises(ImportError, match="libcupti"):
        gpus.check_hardware_availability()


def test_hardware_check_without_torch_keeps_non_torch_detection(monkeypatch):
    from videotrans.configure import config
    from videotrans.configure.config import app_cfg
    from videotrans.util import gpus

    fake_pynvml = types.ModuleType("pynvml")
    fake_pynvml.NVMLError = RuntimeError
    fake_pynvml.nvmlInit = lambda: None
    fake_pynvml.nvmlDeviceGetCount = lambda: 1
    monkeypatch.setitem(sys.modules, "pynvml", fake_pynvml)
    monkeypatch.setattr(gpus, "_os", "Linux")
    monkeypatch.setattr(gpus, "get_vulkan_devices", lambda: {"Test Vulkan": "vulkan:0"})
    monkeypatch.setattr(app_cfg, "NVIDIA_CUDA_NUMS", app_cfg.NVIDIA_CUDA_NUMS)
    monkeypatch.setattr(app_cfg, "MPS_NUMS", app_cfg.MPS_NUMS)
    monkeypatch.setattr(app_cfg, "NVIDIA_COUNT", app_cfg.NVIDIA_COUNT)
    monkeypatch.setattr(app_cfg, "VULKAN_LIST", app_cfg.VULKAN_LIST)
    monkeypatch.setattr(config, "ACCESS_DEVICES", config.ACCESS_DEVICES)
    _block_torch(monkeypatch)

    gpus.check_hardware_availability()

    assert app_cfg.NVIDIA_CUDA_NUMS == 0
    assert app_cfg.MPS_NUMS == 0
    assert config.ACCESS_DEVICES["Test Vulkan"] == "vulkan:0"


def test_hardware_check_keeps_cuda_results_with_torch(monkeypatch):
    from videotrans.configure import config
    from videotrans.configure.config import app_cfg
    from videotrans.util import gpus

    fake_pynvml = types.ModuleType("pynvml")
    fake_pynvml.NVMLError = RuntimeError
    fake_pynvml.nvmlInit = lambda: None
    fake_pynvml.nvmlDeviceGetCount = lambda: 1
    monkeypatch.setitem(sys.modules, "pynvml", fake_pynvml)
    fake_torch = types.ModuleType("torch")
    fake_torch.cuda = types.SimpleNamespace(
        is_available=lambda: True,
        device_count=lambda: 1,
        get_device_properties=lambda index: types.SimpleNamespace(
            name="Test GPU", total_memory=8 * 1024 ** 3
        ),
    )
    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    monkeypatch.setattr(gpus, "_os", "Linux")
    monkeypatch.setattr(gpus, "get_vulkan_devices", dict)
    monkeypatch.setattr(app_cfg, "NVIDIA_CUDA_NUMS", app_cfg.NVIDIA_CUDA_NUMS)
    monkeypatch.setattr(app_cfg, "MPS_NUMS", app_cfg.MPS_NUMS)
    monkeypatch.setattr(app_cfg, "NVIDIA_COUNT", app_cfg.NVIDIA_COUNT)
    monkeypatch.setattr(app_cfg, "VULKAN_LIST", app_cfg.VULKAN_LIST)
    monkeypatch.setattr(config, "ACCESS_DEVICES", config.ACCESS_DEVICES)

    gpus.check_hardware_availability()

    assert app_cfg.NVIDIA_CUDA_NUMS == 1


def test_nvenc_probe_without_torch_runs_ffmpeg_and_continues(monkeypatch, tmp_path):
    from videotrans.configure import config
    from videotrans.configure.config import app_cfg
    from videotrans.util import _ffmpeg_hwcodec as hwcodec

    calls = []

    def fake_run(command, **kwargs):
        encoder = command[command.index("-c:v") + 1]
        calls.append(encoder)
        if encoder.endswith("_nvenc"):
            raise subprocess.CalledProcessError(1, command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(hwcodec.platform, "system", lambda: "Linux")
    monkeypatch.setattr(hwcodec.subprocess, "run", fake_run)
    monkeypatch.setattr(hwcodec, "ROOT_DIR", tmp_path.as_posix())
    monkeypatch.setattr(config, "TEMP_DIR", tmp_path.as_posix())
    monkeypatch.setattr(app_cfg, "codec_cache", {})
    _block_torch(monkeypatch)

    selected = hwcodec.get_video_codec(264, force=True)

    assert calls[:2] == ["h264_nvenc", "h264_vaapi"]
    assert selected == "h264_vaapi"
