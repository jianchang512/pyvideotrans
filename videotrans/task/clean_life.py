import shutil
from pathlib import Path
from videotrans.configure.config import logger,TEMP_ROOT,app_cfg

def kill_processes(process_name_list=None):
    """
    强制结束由本程序（包括其进程池子进程）启动的指定名称的进程
    用户自己运行的，以及同时运行的其他实例的同名进程不受影响
    """
    import psutil

    names = tuple(process_name_list or ())
    for proc in psutil.Process().children(recursive=True):
        try:
            if proc.name().lower().startswith(names):
                proc.kill()
        except psutil.NoSuchProcess:
            # 已自行结束
            pass
        except Exception as e:
            logger.warning(f"Error killing {proc}: {e}")

def safe_quit():
    from videotrans.configure import config
    from videotrans.configure._paths import REDUBB_STATUS_FILE, IPC_STATUS_FILE
    app_cfg.exit_soft = True
    app_cfg.current_status = 'stop'
    Path(REDUBB_STATUS_FILE).touch(exist_ok=True)
    Path(IPC_STATUS_FILE).touch(exist_ok=True)
    # 须在停止服务之前执行：llama-server 退出后，它为各模型启动的子进程就无法再找到
    try:
        kill_processes(['ffmpeg','audiocpp_cli','audiocpp_server','llama-server'])
    except Exception:
        pass
    if config.AUDIO_SERVER_CFG and hasattr(config.AUDIO_SERVER_CFG,'quit'):
        try:
            config.AUDIO_SERVER_CFG.quit()
        except Exception:
            pass
    if config.LLAMA_SERVER_CFG and hasattr(config.LLAMA_SERVER_CFG,'quit'):
        try:
            config.LLAMA_SERVER_CFG.quit()
        except Exception:
            pass


    # 清理 TEMP_ROOT 下的 txt srt json 文件，
    # 不直接删除 tmp 文件夹，避免同时启动多个实例导致其他报错，保留 pid 状态文件，防止其他实例出错
    for it in Path(TEMP_ROOT).iterdir():
        if not it.is_file() or it.suffix.lower()=='.pid':
            continue
        try:
            it.unlink(missing_ok=True)
        except OSError:
            pass
    try:
        shutil.rmtree(config.TEMP_DIR, ignore_errors=True)
    except OSError:
        pass
