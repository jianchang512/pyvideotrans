import platform
import tempfile
import time
from pathlib import Path
import shutil, os
import zipfile

from videotrans.configure.config import tr, logger, app_cfg, settings
from urllib.parse import urlparse
import threading
import tqdm
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 全局锁对象防止同时下载模型，避免文件冲突或限流
download_lock = threading.Lock()
max_retries = 10  # 最大重试次数
retry_delay = 5  # 失败后等待几秒重试
_os=platform.system()

"""解析URL获取纯净文件名 (去除 ?query)"""


def get_filename_from_url(url) -> str:
    parsed = urlparse(url)
    return os.path.basename(parsed.path)


# 用于判断某个目录内是否存在指定类型的文件，存在则视为已存在
def file_exists(dirname, glob_patter='*.bin') -> bool:
    if isinstance(glob_patter, str):
        glob_patter = [glob_patter]
    for pat in glob_patter:
        for it in Path(dirname).glob(pat):
            return True
    return False


"""
若无法连接 huggingface.co
    针对 faster-whisper 系列模型， 使用 modelscope.cn 下载[https://modelscope.cn/collections/himyworld/faster-whisper]，速度更快，其他模型使用国内镜像 https://hf-mirror.com 下载(慢易报错429)
若可连接 huggingface.co ，则始终使用
"""
_original_http_get = None


def check_and_down_hf(model_id, repo_id, local_dir, callback=None, allow_list=None, token=None) -> bool:
    Path(local_dir).mkdir(exist_ok=True, parents=True)
    global _original_http_get
    from .help_misc import is_connect_hf

    import huggingface_hub.file_download as hf_fd
    if not _original_http_get:
        # ── 补丁 http_get: 注入 _ChunkTracker 绕过 tqdm ──
        _original_http_get = hf_fd.http_get
    import huggingface_hub
    from huggingface_hub.errors import LocalEntryNotFoundError

    _state = {"completed": 0, "total_files": 0}

    # ── 总进度 ──
    class QtAwareTqdm(tqdm.tqdm):
        def update(self, n=1):
            super().update(n)
            if not callback or not self.total or self.total <= 0:
                return
            _state["completed"] += n
            if _state["total_files"] == 0:
                _state["total_files"] = int(self.total)
            callback({"type": "batch", "current": int(self.n), "total": int(self.total)})

    def _patched_http_get(url, temp_file, *,
                          proxies=None, resume_size=0, headers=None,
                          expected_size=None, displayed_filename=None,
                          _nb_retries=5, _tqdm_bar=None, **kwargs):
        if expected_size is None:
            return _original_http_get(url, temp_file, proxies=proxies,
                                      resume_size=resume_size, headers=headers,
                                      expected_size=expected_size,
                                      displayed_filename=displayed_filename,
                                      _nb_retries=_nb_retries, _tqdm_bar=_tqdm_bar, **kwargs)

        class _ChunkTracker:
            def __init__(self):
                self.downloaded = resume_size

            def update(self, n):
                self.downloaded += n
                if callback:
                    pct = min(self.downloaded / expected_size * 100, 99.9)
                    name = displayed_filename or url.rsplit('/', 1)[-1].split('?')[0]
                    # 综合进度
                    completed = _state.get("completed", 0)
                    total = _state.get("total_files", 0)
                    # 单文件进度
                    callback({"type": "file", "percent": pct,
                              "filename": f'{model_id} [{completed + 1}/{total}](hf) {name}' if total > 0 else name})
                    if total > 0:
                        smooth = (completed + pct / 100) / total * 100
                        callback({
                            "type": "batch",
                            "current": completed + 1,
                            "total": total,
                            "percent": min(smooth, 99.9),
                        })

        return _original_http_get(url, temp_file, proxies=proxies,
                                  resume_size=resume_size, headers=headers,
                                  expected_size=expected_size,
                                  displayed_filename=displayed_filename,
                                  _nb_retries=_nb_retries,
                                  _tqdm_bar=_ChunkTracker())

    hf_fd.http_get = _patched_http_get

    try:

        try:
            huggingface_hub.snapshot_download(
                repo_id=repo_id,
                local_dir=local_dir,
                local_files_only=True
            )
        except LocalEntryNotFoundError:
            is_connect_hf()
            # 线程锁，避免同时多个下载或其他线程也在下载
            if callback:
                callback(' wait get download lock...')
            with download_lock:
                if callback:
                    callback(f'starting downloading {model_id}...')
                logger.debug(f'获取到下载锁，开始从 hf 下载 {repo_id}')
                for attempt in range(1, max_retries + 1):
                    try:
                        huggingface_hub.snapshot_download(
                            repo_id=repo_id,
                            local_dir=local_dir,
                            endpoint=os.environ.get('HF_ENDPOINT'),
                            tqdm_class=QtAwareTqdm if callback else None,
                            local_files_only=False,
                            # max_workers=1,
                            ignore_patterns=["*.msgpack", "*.h5", ".git*", "*.md","*.gguf","*.nemo"],
                            token=token,
                            allow_patterns=allow_list
                        )
                        break  # 下载成功，跳出循环
                    except Exception as e:
                        logger.exception(f"下载中断{attempt=}: {e}", exc_info=True)
                        if attempt < max_retries:
                            if callback:
                                callback(f"{tr('Please wait')}{retry_delay}s  {tr('Retry failed')}[{attempt}]...")
                            time.sleep(retry_delay)
                        else:
                            logger.error(f'重试下载 {attempt} 次仍失败')
                            raise

        junk_paths = [
            ".cache",
            "blobs",
            "refs",
            "snapshots",
            ".no_exist"
        ]

        for junk in junk_paths:
            full_path = Path(local_dir) / junk
            if full_path.exists():
                try:
                    if full_path.is_dir():
                        shutil.rmtree(full_path)
                    else:
                        os.remove(full_path)
                except OSError as e:
                    logger.exception(f"清理临时文件失败：{junk} {e}", exc_info=True)
    except Exception as e:
        from videotrans.configure.excepts import DownloadModelsError
        raise DownloadModelsError(tr("hf_model error", local_dir, f'https://huggingface.co/{repo_id}/tree/main')) from e
    finally:
        hf_fd.http_get = _original_http_get
    return True


# 非 https开头的，则必须以 / 开头，根据是否可访问自动添加 huggingface.co或 hf-mirror.com
# 如果是 http开头，则直接使用
def down_file_from_hf(local_dir, urls=None, callback=None) -> bool:
    Path(local_dir).mkdir(parents=True, exist_ok=True)
    from .help_misc import is_connect_hf
    from videotrans.configure.excepts import DownloadModelsError
    import requests
    endpoint = None
    # 复用底层 TCP 连接
    session = requests.Session()
    proxy = {"https": app_cfg.proxy} if app_cfg.proxy else None

    for index, url in enumerate(urls):
        try:
            filename = get_filename_from_url(url)
        except NameError:
            filename = url.split('/')[-1]  # fallback
            if '?' in filename:
                filename = filename.split('?')[0]

        final_file_path = Path(f'{local_dir}/{filename}')
        temp_file_path = Path(f'{local_dir}/{filename}.downloading')

        # 如果正式文件存在且有大小，说明之前已经 100% 成功下载过
        if final_file_path.exists() and final_file_path.stat().st_size > 0:
            if callback:
                callback(f'{filename}:100.00%')
            continue

        if not url.startswith('https://'):
            if not endpoint:
                is_connect_hf()
                endpoint = os.environ.get('HF_ENDPOINT')
            url = f'{endpoint}{url}'

        logger.debug(f'开始下载[{filename}]: {url}')

        retries = 0
        while retries < max_retries:
            try:
                headers = {}
                downloaded_size = 0

                # 检查临时文件是否存在以及已下载的大小
                if temp_file_path.exists():
                    downloaded_size = temp_file_path.stat().st_size
                    if downloaded_size > 0:
                        headers['Range'] = f'bytes={downloaded_size}-'

                if 'modelscope.cn' in url:
                    proxy = None
                with session.get(url, headers=headers, stream=True, timeout=(15, 30), verify=settings.get("verify_ssl",False),
                                 proxies=proxy) as response:
                    # 如果不是 200 (OK) 也不是 206 则抛出异常触发重试
                    if response.status_code not in (200, 206):
                        response.raise_for_status()

                    # 根据状态码自适应判断源站是否支持断点续传
                    if response.status_code == 206:
                        mode = 'ab'  # 追加
                        remaining_length = response.headers.get('content-length')
                        total_length = (downloaded_size + int(remaining_length)) if remaining_length else None
                    else:
                        mode = 'wb'  # 不覆盖
                        downloaded_size = 0
                        total_length = response.headers.get('content-length')
                        total_length = int(total_length) if total_length else None

                    with open(temp_file_path, mode) as dest_file_obj:
                        for chunk in response.iter_content(chunk_size=1024 * 1024):
                            if chunk:
                                dest_file_obj.write(chunk)
                                downloaded_size += len(chunk)
                                if callback:
                                    if total_length:
                                        file_percent = (downloaded_size / total_length) * 100
                                        callback(f'{filename}:{file_percent:.2f}%')
                                    else:
                                        # 源站无 content-length ，退化为显示已下载的数据量
                                        mb_size = downloaded_size / (1024 * 1024)
                                        callback(f'{filename}:{mb_size:.1f}MB')

                    # 确保下载没有中途悄悄结束
                    if total_length is not None and downloaded_size < total_length:
                        raise ConnectionError(f"文件截断：预期 {total_length} 字节，仅收到 {downloaded_size} 字节")

                    # 使用 replace 跨平台覆盖
                    temp_file_path.replace(final_file_path)
                    logger.debug(f'下载完成 {filename}')
                    break
            except Exception as e:
                retries += 1
                logger.warning(f'下载[{filename}]异常: {e}，正在进行重试 ({retries}/{max_retries})')
                status_code= getattr(e.response,"status_code",0) if hasattr(e,'response') else 0
                if status_code==404 or retries >= max_retries:
                    raise DownloadModelsError(
                        tr("downloading all files", local_dir) + f'\n[{url}]\n\n多次重试后仍然失败: {e}')

                time.sleep(min(2 ** retries, 30))
    return True


def down_zip(local_dir, zip_url, callback=None) -> bool:
    Path(local_dir).mkdir(parents=True, exist_ok=True)
    from videotrans.configure.excepts import DownloadModelsError
    import requests
    proxy = None
    if not zip_url.startswith('https:'):
        from .help_misc import is_connect_hf
        is_connect_hf()
        endpoint = os.environ.get('HF_ENDPOINT')
        zip_url=f'{endpoint}{zip_url}'
    # modelscope.cn 阿里魔塔不使用代理
    if 'modelscope.cn' not in zip_url:
        proxy = {"https": app_cfg.proxy} if app_cfg.proxy else None
    try:
        filename = get_filename_from_url(zip_url)
    except NameError:
        filename = zip_url.split('/')[-1]
        if '?' in filename:
            filename = filename.split('?')[0]

    logger.debug(f'Download from {zip_url} to {local_dir}')

    # 文件名带 .downloading 后缀 实现“断点续传”
    temp_zip_path = Path(local_dir) / f"{filename}.downloading"
    session = requests.Session()
    retries = 0
    while retries < max_retries:
        try:
            headers = {}
            downloaded_size = 0

            # 检查是否有未完成的临时 zip 文件，有则尝试断点续传
            if temp_zip_path.exists():
                downloaded_size = temp_zip_path.stat().st_size
                if downloaded_size > 0:
                    headers['Range'] = f'bytes={downloaded_size}-'

            with session.get(zip_url, headers=headers, stream=True, timeout=(15, 30), proxies=proxy,
                             verify=settings.get("verify_ssl",False)) as response:
                if response.status_code not in (200, 206):
                    response.raise_for_status()

                # 判断源站是否支持 206 Range 续传
                if response.status_code == 206:
                    mode = 'ab'  # 追加
                    remaining = response.headers.get('content-length')
                    total_length = (downloaded_size + int(remaining)) if remaining else None
                else:
                    mode = 'wb'  # 覆盖
                    downloaded_size = 0
                    total_length = response.headers.get('content-length')
                    total_length = int(total_length) if total_length else None

                with open(temp_zip_path, mode) as dest_file_obj:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            dest_file_obj.write(chunk)
                            downloaded_size += len(chunk)

                            if callback:
                                if total_length:
                                    file_percent = min(99.0, (downloaded_size / total_length) * 100)
                                    callback(f'{tr("Download Models")} {filename} {file_percent:.2f}%')
                                else:
                                    mb_size = downloaded_size / (1024 * 1024)
                                    callback(f'{tr("Download Models")} {filename} {mb_size:.1f}MB')

                # 确保 Zip 文件已被完全接收
                if total_length is not None and downloaded_size < total_length:
                    raise ConnectionError(f"Zip下载不完整：预期 {total_length} 字节，实际收到 {downloaded_size} 字节")
                break
        except Exception as e:
            retries += 1
            logger.warning(f'Zip下载[{filename}]发生异常: {e}，正在进行第 ({retries}/{max_retries}) 次重试...')
            status_code= getattr(e.response,"status_code",0) if hasattr(e,'response') else 0
            if status_code==404 or retries >= max_retries:
                msg = tr('model is missing. Please download it', local_dir)
                if callback:
                    callback(f'Error:{msg}')
                raise DownloadModelsError(f"{msg}\n[{zip_url}]\n多次重试后仍然失败: {e}")

            # 指数退避
            time.sleep(min(2 ** retries, 30))

    # === 校验并解压 Zip / Tar.gz 文件 ===
    try:
        if callback:
            callback('Extracting archive...')

        # .gz格式若内层有且仅有一层目录，则会忽略该目录，并将其内所有文件文件夹平铺到 local_dir 内
        # .zip 仅针对 llama,audio.cpp,crispasr 压缩包平铺
        if filename.endswith(('.tar.gz', '.tgz')):
            _extract_tar_gz(temp_zip_path, local_dir)

        else:
            _extral_zip(temp_zip_path,local_dir)
        if callback:
            callback('Downloaded end')
        logger.debug(f'下载并解压完毕:{filename}')

        if temp_zip_path.exists():
            temp_zip_path.unlink()

        return True

    except zipfile.BadZipFile as e:
        # 如果 Zip 损坏，立即删除坏文件
        if temp_zip_path.exists():
            temp_zip_path.unlink()
        msg = tr('model is missing. Please download it', local_dir)
        if callback:
            callback(f'Error: Corrupted zip file')
        raise DownloadModelsError(f"{msg}\n[{zip_url}]\n{e}")

    except Exception as e:
        msg = tr('model is missing. Please download it', local_dir)
        if callback:
            callback(f'Error:{msg}')
        raise DownloadModelsError(f"{msg}\n[{zip_url}]\n{e}")

def _safe_tar_members(tf, local_dir):
    """Validate every member of an untrusted tar before anything is written (CWE-22)."""
    import ntpath
    import re
    import tarfile

    root = os.path.realpath(os.fspath(local_dir))
    root_path = Path(root)

    def _parts(p):
        return [x for x in re.split(r'[\\/]', p) if x not in ('', '.')]

    safe = []
    for m in tf.getmembers():
        name = m.name
        if '\x00' in name:
            raise tarfile.TarError(f'unsafe tar member path: {name!r}')
        parts = _parts(name)
        if not parts:
            continue
        if '..' in parts or name.startswith(('/', '\\')) or ntpath.splitdrive(name)[0]:
            raise tarfile.TarError(f'unsafe tar member path: {name!r}')
        target = os.path.realpath(os.path.join(root, name))
        if not Path(target).is_relative_to(root_path):
            raise tarfile.TarError(f'unsafe tar member path: {name!r}')
        is_link = m.issym() or m.islnk()
        if is_link:
            link = m.linkname
            lp = _parts(link)
            if '\x00' in link or not lp or '..' in lp or link.startswith(('/', '\\')) or ntpath.splitdrive(link)[0]:
                raise tarfile.TarError(f'unsafe tar link: {name!r} -> {link!r}')
            link_base = root if m.islnk() else os.path.dirname(target)
            link_target = os.path.realpath(os.path.join(link_base, link))
            if not Path(link_target).is_relative_to(root_path):
                raise tarfile.TarError(f'unsafe tar link: {name!r} -> {link!r}')
        elif not (m.isreg() or m.isdir()):
            raise tarfile.TarError(f'unsafe tar member type: {name!r}')
        if not is_link:
            m.mode = 0o755 if m.isdir() else (m.mode & 0o755) | 0o600
        safe.append(m)
    return safe


def _extract_tar_gz(tar_path, local_dir):
    import tarfile

    local_dir = Path(local_dir)
    local_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tar_path, 'r:gz') as tf:
        members = _safe_tar_members(tf, local_dir)
        top_dirs = {m.name.split('/')[0] for m in members if m.name and not m.name.startswith('.')}
        extract_kwargs = {'members': members}
        if hasattr(tarfile, 'data_filter'):
            extract_kwargs['filter'] = 'data'
        tf.extractall(path=local_dir, **extract_kwargs)
        if len(top_dirs) == 1:
            top_dir = local_dir / next(iter(top_dirs))
            if not top_dir.is_symlink() and top_dir.is_dir() and top_dir != local_dir:
                stage_dir = Path(tempfile.mkdtemp(prefix='.tar_flatten_', dir=local_dir))
                try:
                    staged_top = stage_dir / top_dir.name
                    top_dir.rename(staged_top)
                    for item in staged_top.iterdir():
                        dest = local_dir / item.name
                        if dest.exists() or dest.is_symlink():
                            if dest.is_dir() and not dest.is_symlink():
                                shutil.rmtree(dest)
                            else:
                                dest.unlink()
                        shutil.move(str(item), str(dest))
                finally:
                    shutil.rmtree(stage_dir, ignore_errors=True)


# 解压zip，针对 llama, audio.cpp, crispasr 几个zip，内部可能存在唯一目录，需平铺
def _extral_zip(zip_path,local_dir):
    local_dir = Path(local_dir)
    FLAT_PREFIXES = ("llama", "crispasr", "audio")

    def _merge_item(item: Path, dest: Path):
        if item.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
            for child in item.iterdir():
                _merge_item(child, dest / child.name)
            item.rmdir()
            return
        if dest.exists():
            dest.unlink()
        shutil.move(str(item), str(dest))

    def _is_single_prefixed_dir(root: Path) -> Path | None:
        """如果 root 下只有唯一一个条目，且它是目录，且名字以指定前缀开头，返回该目录；否则返回 None。"""
        entries = list(root.iterdir())
        if len(entries) != 1:
            return None
        candidate = entries[0]
        if candidate.is_dir() and candidate.name.lower().startswith(FLAT_PREFIXES):
            return candidate
        return None


    with zipfile.ZipFile(zip_path) as zf, tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        zf.extractall(tmp_path)  # 先老老实实解压，不玩字符串解析

        single_dir = _is_single_prefixed_dir(tmp_path)

        if single_dir:
            # 平铺：把唯一子目录里的所有内容移到 local_dir
            local_dir.mkdir(parents=True, exist_ok=True)
            for item in single_dir.iterdir():
                _merge_item(item, local_dir / item.name)
        else:
            # 不符合条件，直接把临时目录里的内容整体搬过去
            local_dir.mkdir(parents=True, exist_ok=True)
            for item in tmp_path.iterdir():
                _merge_item(item, local_dir / item.name)


# 从 modelscope.cn 下载完整模型
# 优先加载本地模型，失败则在线下载
_orig_download_file_lists = None


def check_and_down_ms(model_id, callback=None, local_dir=None, allow_patterns=None) -> bool:
    global _orig_download_file_lists
    import modelscope.hub.snapshot_download as ms_sd
    if not _orig_download_file_lists:
        _orig_download_file_lists = ms_sd._download_file_lists
    from modelscope.hub.callback import TqdmCallback
    from modelscope.hub.snapshot_download import snapshot_download

    _state = {"completed": 0, "total_files": 0}

    def _patched_dfl(repo_files, *args, **kwargs):
        # 简单统计非 tree 条目数
        _state["total_files"] = sum(1 for f in repo_files if f.get('Type') != 'tree')
        return _orig_download_file_lists(repo_files, *args, **kwargs)

    ms_sd._download_file_lists = _patched_dfl

    # 回调类：追踪字节，不依赖 str(tqdm)
    class Pro(TqdmCallback):
        def __init__(self, *args):
            super().__init__(*args)
            self._downloaded = 0

        def update(self, size):
            super().update(size)
            self._downloaded += size
            if not callback:
                return
            try:
                pct = min(self._downloaded / max(self.file_size, 1) * 100, 99.9)
                # 格式: "[已下载数/总数] 文件名 进度%"
                callback(
                    f"[{_state['completed'] + 1}/"
                    f"{max(_state['total_files'], 1)}](ms) "
                    f"{model_id} {self.filename} {pct:.1f}%"
                )
            except Exception:
                pass

        def end(self):
            _state["completed"] += 1
            super().end()

    try:
        try:
            # 如果本地加载失败，则在线下载
            snapshot_download(model_id=model_id, local_files_only=True, progress_callbacks=[Pro], local_dir=local_dir)
            if callback:
                callback(f'{model_id} exists')
        except ValueError:
            # 线程锁，避免同时多个下载或其他线程也在下载
            if callback:
                callback('wait get download lock...')
            with download_lock:
                if callback:
                    callback(f'starting downloading {model_id}...')
                logger.debug(f'获取到下载锁，开始从 modelscope.cn 下载 {model_id}')
            snapshot_download(model_id=model_id, progress_callbacks=[Pro], local_dir=local_dir,
                              allow_patterns=allow_patterns)
        else:
            return True
    except Exception as e:
        from videotrans.configure.excepts import DownloadModelsError
        raise DownloadModelsError(
            tr("hf_model error", local_dir, f'https://modelscope.cn/models/{model_id}/files')) from e
    finally:
        ms_sd._download_file_lists = _orig_download_file_lists
    return True

