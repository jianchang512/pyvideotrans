import os
import platform
import random
import re
import shutil
import socket
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Any, Dict

import requests

from videotrans import logger
from videotrans.configure import config
from videotrans.configure.config import app_cfg,ROOT_DIR
from videotrans.configure.constants import LLAMA_MODEL_MAP
from videotrans.util.help_misc import make_executable

_os=platform.system()
_IS_WINDOWS = _os == "Windows"

# 只有"需要重启"的线程会拿到这把锁；健康时所有线程走快路径直接返回。
_START_LOCK = threading.Lock()

# /health 探测超时。2s 。
_HEALTH_TIMEOUT = 2

# 可用硬件设备
_DEVICES_LIST=[]

def _port_is_free(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def _pick_port(retries: int = 20) -> int:
    for _ in range(retries):
        port = random.randint(8899, 10500)
        if _port_is_free(port):
            return port
    raise RuntimeError("未能在 8899-10500 范围内找到空闲端口，请检查系统端口占用")


def _read_tail(path: Optional[Path], limit: int = 2000) -> str:
    if not path:
        return ""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - limit))
            return f.read().decode(errors="ignore")
    except Exception:
        return ""


@dataclass
class LLAMA_Server:
    proc: Any = None
    port: int = 0
    api_endpoint: Optional[str] = None
    status: bool = False
    cfg_file: Optional[str] = None

    # 内部状态
    _log_fp: Any = field(default=None, repr=False)
    _log_path: Optional[Path] = field(default=None, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    # ---------------- 探测----------------
    def is_activate(self) -> bool:
        """
        纯读探测，不修改任何状态、不杀进程，可被任意线程并发调用。
        失败时只返回 False，由 start() 负责清理与重启。
        """
        if not self.api_endpoint:
            return False
        # 快判：进程已经退出，无需 HTTP 探测
        if self.proc is None or self.proc.poll() is not None:
            logger.debug("[Llama.cpp] 进程不存在或已退出，需要重启")
            return False
        try:
            r = requests.get(f"{self.api_endpoint}/health", timeout=_HEALTH_TIMEOUT)
            if r.status_code == 200:
                logger.debug(f"[Llama.cpp]: running on {_DEVICES_LIST=}  {self.api_endpoint}")
                return True
            logger.debug(f"[Llama.cpp] /health 返回 {r.status_code}")
        except requests.RequestException as e:
            logger.debug(f"[Llama.cpp] /health 探测失败: {e}")
        return False

    # ---------------- 幂等停止 ----------------
    def quit(self) -> None:
        """幂等、线程安全、永不抛异常。"""
        with self._lock:
            proc, self.proc = self.proc, None
            self.status = False
            if proc and proc.poll() is None:
                try:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        logger.warning(f"[Llama.cpp] terminate 超时，强制 kill pid={proc.pid}")
                        proc.kill()
                        proc.wait(timeout=5)
                except Exception as e:
                    logger.warning(f"[Llama.cpp] 停止进程异常: {e}")

            if self._log_fp:
                try:
                    self._log_fp.close()
                except Exception:
                    pass
                self._log_fp = None


    def _create_cfg(self) -> None:

        ini_cfg=f"""
version = 1
[*]
c = 16384
"""
        for k,v in LLAMA_MODEL_MAP.items():
            ini_cfg+=f'\n\n[{k}]\nmodel={ROOT_DIR}/models/{v["file"]}\n'

        cfg_path = Path(config.TEMP_ROOT) / f"llama-{self.port}.ini"
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_path.write_text(ini_cfg, encoding="utf-8")
        self.cfg_file = str(cfg_path)

    # ---------------- 就绪等待 ----------------
    def _wait_ready(self, timeout: float = 30.0, interval: float = 0.5) -> bool:
        deadline = time.monotonic() + timeout
        attempt = 0
        while time.monotonic() < deadline:
            attempt += 1
            # 子进程提前退出 → 立即失败
            if self.proc and self.proc.poll() is not None:
                raise RuntimeError(
                    f"LLAMA.cpp quit (code={self.proc.returncode})\n"
                    f"Logs: {self._log_path}\n------\n{_read_tail(self._log_path)}"
                )
            try:
                r = requests.get(f"{self.api_endpoint}/health", timeout=2)
                if r.status_code == 200:
                    logger.debug(f"LLAMA.cpp 启动成功[第{attempt}次探测] {self.api_endpoint}")
                    return True
            except requests.RequestException:
                pass
            time.sleep(interval)
        return False

    def _check_device(self):
        if _DEVICES_LIST:return _DEVICES_LIST[0]
        if _os=='Darwin':
            _DEVICES_LIST.append(None)
            return None
        # 核对可用设备
        # 行首匹配 CUDA0 / Vulkan1 之类，忽略大小写
        _DEVICE_PATTERN = re.compile(r'^\s*((?:CUDA|Vulkan)\d+)', re.IGNORECASE | re.MULTILINE)
        try:
            result = subprocess.run(
                [get_llamabin(), "--list-devices"],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            # stdout 为主，stderr 也一并扫描以防某些 build 打印到 stderr
            output = (result.stdout or "") + (result.stderr or "")
        except Exception as exc:
            logger.exception("执行 llama-server --list-devices 异常: %s", exc)
            return None
        logger.debug(f'LLAMA检测可用硬件加速器:{output=}')
        devices = _DEVICE_PATTERN.findall(output)
        if not devices:
            return None
        _DEVICES_LIST.append(",".join(devices))
        return _DEVICES_LIST[0]

    # ---------------- 启动（非线程安全，由外层 _START_LOCK 保护） ----------------
    def start(self) -> bool:
        if self.is_activate():
            return True
        exe = get_llamabin()
        exe_parent=f'{ROOT_DIR}/llama_cpp' if exe !='llama-server' else ROOT_DIR
        # 清理上一次可能残留的进程/句柄（restart 情形）
        self.quit()
        self.port = _pick_port()
        self.api_endpoint = f"http://127.0.0.1:{self.port}"
        self._create_cfg()

        cmd=[exe]
        devices=self._check_device()
        if devices:
            cmd.append('--device')
            cmd.append(devices)

        cmd += [
                "--host",
                "127.0.0.1",
                "--port",
                str(self.port),
                "--models-max",
                "2",
                "--sleep-idle-seconds",
                "60",
                "--models-preset",
               self.cfg_file
        ]
        logger.debug(f"启动 LLAMA.cpp server... cmd={cmd}")

        log_path = Path(config.TEMP_ROOT) / f"llama-{self.port}.log"
        self._log_path = log_path
        self._log_fp = open(log_path, "wb")

        kwargs: Dict[str, Any] = {}
        if _IS_WINDOWS:
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

        try:
            self.proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=self._log_fp,
                stderr=subprocess.STDOUT,
                cwd=str(exe_parent),
                **kwargs,
            )
            if self._wait_ready():
                self.status = True
                return True
        except Exception:
            self.quit()
            raise

        self.quit()
        raise RuntimeError(
            f"LLAMA.cpp starting timeout (cmd={cmd})\n"
            f"Logs: {log_path}\n---  ---\n{_read_tail(log_path)}"
        )


def activate_llama_server(trk=None) -> bool:
    """
    业务线程唯一入口：
    - 服务健康：快速返回 True（不拿锁、不重启）。
    - 服务不在/已死/探测失败：拿锁、幂等创建、重启。
    - 启动失败：抛异常，业务侧 try/except。
    """
    srv: Optional[LLAMA_Server] = getattr(config, "LLAMA_SERVER_CFG", None)

    # 健康直接返回
    if srv is not None and srv.is_activate():
        return True

    # 串行化"创建 + 重启"
    if trk and hasattr(trk,'signal'):
        trk.signal(text="Starting LLAMA.cpp server...")
    with _START_LOCK:
        srv = getattr(config, "LLAMA_SERVER_CFG", None)
        if srv is None:
            srv = LLAMA_Server()
            config.LLAMA_SERVER_CFG = srv

        # 可能在上一个持锁线程里已经恢复
        if srv.is_activate():
            return True

        srv.start()
    if trk and hasattr(trk,'signal'):
        trk.signal(text="Start LLAMA.cpp server succeed...")
    logger.debug(f"LLAMA.cpp 已就绪 {_DEVICES_LIST=}]: api={srv.api_endpoint}")
    return True


# 下载 audiocpp
# 1. windows首选cuda，若存在n卡或不存在vulkan设备，则下载cuda版本。 其他下载vulkan版本，检测vulkan版本是否--list-device可用，若报错，仍重新下载cuda版
# 2. linux上仅下载 Vulkan 版本
# 3. macos仅下载 arm64版本
def download_llamacpp_check(callback=None)->bool:

    try:
        get_llamabin()
        return True
    except FileNotFoundError:
        pass

    from videotrans.configure.constants import LLAMA_LINUX_VULKAN,LLAMA_MAC_ARM_VULKAN,LLAMA_WIN_CUDA,LLAMA_WIN_VULKAN
    from videotrans.util.help_down import down_zip
    ext=".exe" if _os=='Windows' else ''
    p=Path(f'{ROOT_DIR}/llama_cpp/llama-server{ext}')

    if _os == 'Darwin':
        down_zip(str(p.parent), LLAMA_MAC_ARM_VULKAN, callback=callback)
        make_executable(str(p))
        return True

    if _os=='Linux':
        down_zip(str(p.parent), LLAMA_LINUX_VULKAN, callback=callback)
        make_executable(str(p))
        return True


    # Win 不存在n卡 但是 存在vulkan设备，下载vulkan版本
    if app_cfg.NVIDIA_CUDA_NUMS==0 and app_cfg.VULKAN_LIST:
        try:
            down_zip(str(p.parent),LLAMA_WIN_VULKAN,callback=callback)
            # Win 上 vulkan 可能存在但无法使用，需判断，无法使用时重新下载 cuda
            proc = subprocess.run(
                [str(p), "--list-devices"],
                capture_output=True,
                text=True,
                check=True,
                timeout=20,
                encoding="utf-8",
                errors="ignore",
            )
            if proc.returncode==0: return True
            logger.error(f'检测 llama.cpp 支持的 vulkan 硬件设备时出错:{proc.returncode=},{proc.stderr=},{proc.stdout=}')

        except Exception as e:
            logger.error(f'检测 llama.cpp 支持的 vulkan 硬件设备时出错，尝试下载 CUDA+CPU 版本:{e}')

        # 不可用
        try:
            shutil.rmtree(str(p.parent),ignore_errors=True)
        except OSError:
            pass

    #其他情况，或 vulkan 无法运行时，重新下载 cuda 版本
    down_zip(str(p.parent),LLAMA_WIN_CUDA,callback=callback)
    return True


# 获取 二进制执行文件  llama-server
def get_llamabin()->str:
    llama_bin=f'{ROOT_DIR}/llama_cpp/llama-server'
    if _os=='Windows':
        llama_bin=f'{llama_bin}.exe'
    if Path(llama_bin).exists(): return llama_bin
    # 环境中存在，则使用
    if shutil.which("llama-server"):
        return "llama-server"
    # 需下载
    raise FileNotFoundError(f'No File: {llama_bin}')
