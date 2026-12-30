# -*- coding: utf-8 -*-
import json
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

from videotrans.configure.config import ROOT_DIR, tr, app_cfg, settings, logger


# Tokens that let a crafted `ffmpeg_cmd` setting introduce a new input/output
# source (e.g. "-i http://attacker/path") instead of just tuning an existing
# encode. Blocking these closes the SSRF path while still allowing the
# field's intended use: encoder-tuning flags like "-bf 7 -b_ref_mode middle".
_FFMPEG_CMD_FORBIDDEN_FLAGS = {"-i"}
_os=platform.system()

def _reject_unsafe_ffmpeg_cmd(custom_params):
    for token in custom_params:
        if token in _FFMPEG_CMD_FORBIDDEN_FLAGS or "://" in token:
            raise ValueError(
                f"自定义ffmpeg命令参数包含不允许的内容: {token!r}。"
                " 该字段不能用于指定新的输入/输出源或网络协议 (Custom ffmpeg command"
                " arguments may not introduce a new input/output source or network protocol)."
            )


def add_custom_params(cmd):
    # 把设置中的自定义ffmpeg命令参数添加在输出文件(cmd 最后一项)之前
    if not settings.get('ffmpeg_cmd'):
        return cmd
    custom_params = [p for p in settings.get('ffmpeg_cmd', '').split(' ') if p]
    _reject_unsafe_ffmpeg_cmd(custom_params)
    return cmd[:-1] + custom_params + cmd[-1:]


def extract_concise_error(stderr_text: str,stdout:str="") -> str:
    if not stderr_text:
        return f"Unknown error (empty stderr) {stdout}"

    lines = stderr_text.strip().splitlines()
    if not lines:
        return "Unknown error (empty stderr lines)"

    result = re.findall(r'Error\s(.*?)\n', stderr_text)
    if not result:
        return " ".join(lines[-10:])
    return " ".join(result)


def runffmpeg(arg, *, noextname=None, force_cpu=True, cmd_dir=None):
    if settings.get('force_lib'):
        force_cpu = True

    final_args = arg

    cmd = ['ffmpeg', "-hide_banner", "-nostdin", "-ignore_unknown"]
    if "-y" not in final_args:
        cmd.append("-y")
    cmd.extend(final_args)

    if cmd and Path(cmd[-1]).suffix:
        cmd[-1] = Path(cmd[-1]).as_posix()

    cmd = add_custom_params(cmd)

    try:
        if app_cfg.exit_soft:
            return
        subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors='replace',
            check=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW if _os == 'Windows' else 0,
            cwd=cmd_dir
        )
        if noextname:
            app_cfg.queue_novice[noextname] = "end"
        return True
    except FileNotFoundError as e:
        logger.error(f"命令未找到: {cmd[0]}。请确保 ffmpeg 已安装并在系统 PATH 中。")
        if noextname:
            app_cfg.queue_novice[noextname] = f"error:{e}"
        raise
    except subprocess.CalledProcessError as e:
        error_message = e.stderr or ""
        logger.error(f"FFmpeg 命令执行失败 (force_cpu={force_cpu})。\n命令: {' '.join(cmd)}\n错误: {error_message} {e.stdout}")
        err = extract_concise_error(e.stderr,e.stdout)
        if noextname:
            app_cfg.queue_novice[noextname] = f"error:{err}"
        ffmpeg_output = f"{error_message} {e.stdout or ''}"
        if _os == 'Windows' and 'No such file or directory' in ffmpeg_output:
            _err = get_filepath_from_cmd(cmd)
            err = _err or err
        from videotrans.configure.excepts import FFmpegError
        raise FFmpegError(err) from e
    except Exception as e:
        if noextname:
            app_cfg.queue_novice[noextname] = f"error:{e}"
        logger.error(f"执行 ffmpeg 时发生未知错误,{cmd=}:\n{e}")
        raise


def get_filepath_from_cmd(cmd: list):
    file_list = [cmd[i + 1] for i, param in enumerate(cmd) if param == '-i']
    file_list.append(cmd[-1])
    special = ['"', "'", "`", "*", "?", ":", ">", "<", "|", "\n", "\r"]
    for file in file_list:
        if len(file) >= 255:
            return tr(
                'The file path and file name may be too long. Please move the file to a flat and short directory and rename the file to a shorter name, ensuring that the length from the drive letter to the end of the file name does not exceed 255 characters: {},For example D:/videotrans/1.mp4 D:/videotrans/2.wav',
                file)
        for flag in special:
            path = file[2:] if flag == ":" and re.match(r"^[A-Za-z]:[/\\]", file) else file
            if flag in path:
                return tr(
                    'There may be special characters in the file name or path. Please move the file to a simple directory consisting of English and numerical characters, rename the file to a simple name, and try again to avoid errors: {},For example D:/videotrans/1.mp4 D:/videotrans/2.wav',
                    file)
    return None
