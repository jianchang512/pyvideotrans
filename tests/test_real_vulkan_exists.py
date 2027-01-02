from videotrans.configure.config import app_cfg
from videotrans.util import gpus


def test_real_vulkan_exists_skips_probe_on_darwin(monkeypatch):
    monkeypatch.setattr(app_cfg, "AUDIOCPP_REAL_VULKAN", None)
    monkeypatch.setattr(app_cfg, "VULKAN_LIST", {"Test Vulkan": "vulkan:0"})
    monkeypatch.setattr(gpus, "_os", "Darwin")
    calls = []
    monkeypatch.setattr(gpus, "is_support", lambda backend: calls.append(backend) or True)

    assert gpus.real_vulkan_exists() is False
    assert app_cfg.AUDIOCPP_REAL_VULKAN is False
    assert calls == []


def test_real_vulkan_exists_skips_probe_without_vulkan_devices(monkeypatch):
    monkeypatch.setattr(app_cfg, "AUDIOCPP_REAL_VULKAN", None)
    monkeypatch.setattr(app_cfg, "VULKAN_LIST", {})
    monkeypatch.setattr(gpus, "_os", "Windows")
    calls = []
    monkeypatch.setattr(gpus, "is_support", lambda backend: calls.append(backend) or True)

    assert gpus.real_vulkan_exists() is False
    assert app_cfg.AUDIOCPP_REAL_VULKAN is False
    assert calls == []


def test_real_vulkan_exists_probes_and_caches_when_available(monkeypatch):
    monkeypatch.setattr(app_cfg, "AUDIOCPP_REAL_VULKAN", None)
    monkeypatch.setattr(app_cfg, "VULKAN_LIST", {"AMD Radeon RX 6700M:vulkan0": "vulkan:0"})
    monkeypatch.setattr(gpus, "_os", "Windows")
    calls = []
    monkeypatch.setattr(gpus, "is_support", lambda backend: calls.append(backend) or True)

    assert gpus.real_vulkan_exists() is True
    assert gpus.real_vulkan_exists() is True
    assert calls == ["vulkan"]
