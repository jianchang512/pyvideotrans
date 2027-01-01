"""Ownership of CLI video-translation result folders (GUI is unchanged)."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

MARKER = '.pyvideotrans-source.json'
LOCK = '.pyvideotrans-vtv.lock'
_CODE = re.compile(r'[A-Za-z0-9_-]+\Z')
_DIGEST = re.compile(r'[a-f0-9]{64}\Z')
_CHUNK = 1024 * 1024
_MAX_MARKER_BYTES = 65536


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, separators=(',', ':')).encode()).hexdigest()


def _path_key(path):
    return os.path.normcase(str(path.resolve()))


def _version(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _file_digest(path):
    """Read complete bytes and check stable, like-for-like observations."""
    path = Path(path)
    path_before = path.stat()
    if not stat.S_ISREG(path_before.st_mode):
        raise ValueError('VTV input must be a regular file.')
    with path.open('rb') as f:
        before = os.fstat(f.fileno())
        # Windows path stat and handle fstat may expose different ctime values.
        # Compare identity separately and compare timestamps only within an API.
        if not before.st_ino or not path_before.st_ino or (
                before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns
        ) != (path_before.st_dev, path_before.st_ino, path_before.st_size, path_before.st_mtime_ns):
            raise ValueError('VTV file identity is unavailable or changed.')
        data = hashlib.sha256()
        while chunk := f.read(_CHUNK):
            data.update(chunk)
        with path.open('rb') as reopened:
            if (_version(before) != _version(os.fstat(f.fileno()))
                    or _version(before) != _version(os.fstat(reopened.fileno()))
                    or _version(path_before) != _version(path.stat())):
                raise ValueError('VTV file changed while identifying it; retry after changes stop.')
    return data.hexdigest()


def source_id(source):
    """Identify source bytes and canonical path without recording the path."""
    source = Path(source).resolve(strict=True)
    return _digest([_path_key(source), _file_digest(source)])


def _linked(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _exists(path):
    return os.path.lexists(path)


def _directory_id(path):
    if _linked(path) or not path.is_dir():
        raise ValueError('VTV output must be a real directory, not a link or file.')
    info = path.stat()
    if not info.st_ino:
        raise ValueError('VTV output filesystem does not provide a stable directory identity; choose another --output-dir.')
    return _digest([_path_key(path), info.st_dev, info.st_ino])


@contextmanager
def output_lock(root):
    """Only one CLI VTV task in an output root; a stale lock fails closed."""
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    lock = root / LOCK
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise ValueError(f'VTV output directory is locked ({LOCK}). Use another --output-dir, or remove the empty lock only after confirming no VTV task is running.') from exc
    lease = _directory_id(lock)
    try:
        yield root
    finally:
        # Never remove a replaced lock, or another process's contents.
        if _exists(lock) and _directory_id(lock) == lease:
            lock.rmdir()


def _result_entries(folder):
    """Single strict traversal; errors propagate rather than silently skipping paths."""
    root_id = _directory_id(folder)
    pending = [folder]
    seen = set()
    directory_versions = {}
    while pending:
        parent = pending.pop()
        parent_id = _directory_id(parent)
        directory_versions[parent] = _version(parent.stat())
        with os.scandir(parent) as children:
            for child in children:
                path = Path(child.path)
                info = path.lstat()
                if (stat.S_ISLNK(info.st_mode)
                        or bool(getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)):
                    raise ValueError('VTV result contains a linked file/directory; choose another --output-dir.')
                name = path.relative_to(folder).as_posix()
                directory = stat.S_ISDIR(info.st_mode)
                if directory:
                    name += '/'
                    pending.append(path)
                elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise ValueError('VTV result contains a nonregular or hard-linked file; choose another --output-dir.')
                if name in seen:
                    raise ValueError('VTV duplicate result entry; no results were changed.')
                seen.add(name)
                if name == MARKER:
                    continue
                yield path, name, directory
        if _directory_id(parent) != parent_id:
            raise ValueError('VTV result directory changed during scan.')
    if (_directory_id(folder) != root_id or
            any(_version(path.stat()) != before for path, before in directory_versions.items())):
        raise ValueError('VTV result directory changed during scan.')


def _check_links(folder):
    for _ in _result_entries(folder):
        pass


def _commitment(inventory):
    # Hash every relative path (including empty directories) and its full
    # content digest in deterministic order, with unambiguous JSON framing.
    # Marker size is independent of the number/length of generated paths.
    return {'count': len(inventory),
            'digest': _digest([(n, 'dir' if n.endswith('/') else 'file', v)
                               for n, v in sorted(inventory.items())])}


def _validate_owner(owner, directory):
    if (not isinstance(owner, dict) or set(owner) != {'version', 'source', 'directory', 'languages', 'state', 'inventory'}
            or type(owner['version']) is not int or owner['version'] != 3
            or not isinstance(owner['source'], str) or not _DIGEST.fullmatch(owner['source'])
            or owner['directory'] != directory
            or not isinstance(owner['languages'], list) or not owner['languages']
            or not all(isinstance(x, str) and _CODE.fullmatch(x) for x in owner['languages'])
            or owner['languages'] != sorted(set(owner['languages']))
            or owner['state'] not in ('reserved', 'running', 'complete')
            or not isinstance(owner['inventory'], dict) or set(owner['inventory']) != {'count', 'digest'}
            or type(owner['inventory']['count']) is not int or owner['inventory']['count'] < 0
            or not isinstance(owner['inventory']['digest'], str)
            or not _DIGEST.fullmatch(owner['inventory']['digest'])):
        raise ValueError('invalid marker content')


def _unique_json_pairs(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError('duplicate marker key')
        result[name] = value
    return result


def _load_owner(data, directory):
    if len(data) > _MAX_MARKER_BYTES:
        raise ValueError('marker exceeds size limit')
    owner = json.loads(data.decode('utf-8'), object_pairs_hook=_unique_json_pairs)
    _validate_owner(owner, directory)
    return owner


def _read_owner(folder):
    if not _exists(folder):
        return None
    directory = _directory_id(folder)
    marker = folder / MARKER
    if not _exists(marker):
        return None
    try:
        if _linked(marker) or not marker.is_file() or marker.stat().st_nlink != 1:
            raise ValueError('invalid marker file')
        with marker.open('rb') as f:
            return _load_owner(f.read(_MAX_MARKER_BYTES + 1), directory)
    except (OSError, ValueError) as exc:
        raise ValueError('VTV output ownership marker is invalid or stale; choose another --output-dir. Existing data was not adopted.') from exc


def _write_owner(folder, owner, old):
    marker = folder / MARKER
    data = json.dumps(owner, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('utf-8')
    # One exact bound and schema for read and write, checked before mutation.
    if _load_owner(data, _directory_id(folder)) != owner:
        raise ValueError('VTV marker serialization mismatch.')
    if old is None:
        with marker.open('xb') as f:
            f.write(data)
    else:
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode='wb', dir=folder, delete=False) as f:
                tmp = Path(f.name)
                f.write(data)
            if _read_owner(folder) != old:
                raise ValueError('VTV output ownership changed; stop.')
            tmp.replace(marker)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
    if _read_owner(folder) != owner:
        raise ValueError('VTV marker readback mismatch; no further result mutations permitted.')


def _inventory(folder):
    """Exact file set; unknown files, links and even empty subdirs are not ignored."""
    entries = {}
    for path, name, directory in _result_entries(folder):
        if directory:
            entries[name] = '0' * 64
        else:
            entries[name] = _file_digest(path)
    return entries


def _require_inventory(folder, owner):
    inventory = _inventory(folder)
    if _commitment(inventory) != owner['inventory']:
        raise ValueError('VTV result contains unknown, missing or modified files; no results were modified. Use a separate --output-dir.')
    return inventory


def reserve_output(root, source, legacy_name, languages, *, adopt=False, clear=True):
    """Select a stable destination and never touch an existing ambiguous result."""
    if adopt and clear:
        raise ValueError('--adopt-output requires --no-clear-cache.')
    if not all(isinstance(x, str) and _CODE.fullmatch(x) for x in languages):
        raise ValueError('VTV language codes must be nonempty file-safe codes.')
    source = Path(source).resolve(strict=True)
    identity = source_id(source)
    if Path(legacy_name).name != legacy_name or legacy_name in ('', '.', '..'):
        raise ValueError('Invalid VTV result folder name.')
    legacy = root / legacy_name
    prefix = legacy_name
    while len(prefix.encode('utf-8')) > 180:
        prefix = prefix[:-1]
    alternate = root / f'{prefix}--{identity[:32]}'
    alt_owner = _read_owner(alternate)
    copy_from = None
    if alt_owner and alt_owner['source'] == identity:
        if adopt:
            raise ValueError('VTV source already has its own output folder; omit --adopt-output.')
        folder, old = alternate, alt_owner
    else:
        old = _read_owner(legacy)
        if old and old['source'] != identity:
            if adopt:
                raise ValueError('VTV output is owned by another source; cannot adopt it.')
            folder, old = alternate, alt_owner
            if _exists(folder):
                raise ValueError('VTV source-specific output is occupied or ownership is unknown; choose another --output-dir.')
        else:
            if old is None and _exists(alternate):
                raise ValueError('VTV source-specific output is occupied or ownership is unknown; choose another --output-dir.')
            folder = legacy
    if source.is_relative_to(folder.resolve()):
        raise ValueError('VTV input is inside its result folder; choose another --output-dir.')
    if _exists(folder):
        _directory_id(folder)
        if old is None and any(folder.iterdir()):
            if not adopt:
                raise ValueError('VTV output is unmarked and ownership is unknown; choose another --output-dir, or use --adopt-output --no-clear-cache only if you know it belongs to this input.')
            # Adoption copies only explicitly selected subtitles to a fresh folder.
            # Never take ownership of the unmarked legacy folder or modify its files.
            _check_links(folder)
            preloads = [folder / f'{lang}.srt' for lang in sorted(set(languages))
                        if _exists(folder / f'{lang}.srt')]
            if not preloads or not all(p.is_file() for p in preloads):
                raise ValueError('VTV adoption requires selected regular subtitle files.')
            copy_from, folder = folder, alternate
            if _exists(folder):
                raise ValueError('VTV adoption destination is occupied; choose another --output-dir.')
        elif old is not None:
            if adopt:
                raise ValueError('VTV source already has its own output folder; omit --adopt-output.')
            if old['state'] == 'running':
                raise ValueError('VTV result contains interrupted work; no results were modified. Use a separate --output-dir.')
            _require_inventory(folder, old)
            return folder, identity
        elif adopt:
            raise ValueError('VTV adoption requires existing manual subtitles.')
    elif adopt:
        raise ValueError('VTV adoption requires an existing unmarked folder.')
    if not _exists(folder):
        folder.mkdir()
    owner = {'version': 3, 'source': identity, 'directory': _directory_id(folder),
             'languages': sorted(set(languages)), 'state': 'reserved', 'inventory': _commitment({})}
    if copy_from is not None:
        # Record running before any copy; interruption may not confer ownership.
        _write_owner(folder, {**owner, 'state': 'running'}, None)
        initial = _read_owner(folder)
        copied = {}
        for lang in sorted(set(languages)):
            src = copy_from / f'{lang}.srt'
            if not _exists(src):
                continue
            if _linked(src) or not src.is_file() or src.stat().st_nlink != 1:
                raise ValueError('VTV preload is not a regular single-link file.')
            before = _file_digest(src)
            with src.open('rb') as inp, (folder / src.name).open('xb') as out:
                while chunk := inp.read(_CHUNK):
                    out.write(chunk)
            if _file_digest(src) != before or _file_digest(folder / src.name) != before:
                raise ValueError('VTV preload changed during copying; original was not altered.')
            copied[src.name] = before
        if _inventory(folder) != copied:
            raise ValueError('VTV adoption found untracked files; original was not altered.')
        owner['inventory'] = _commitment(copied)
        _write_owner(folder, owner, initial)
    else:
        _write_owner(folder, owner, None)
    return folder, identity


def verify_output(folder, source, identity, languages, *, clear=False):
    """Validate complete provenance and invalidate it before any task mutation."""
    folder, source = Path(folder), Path(source).resolve(strict=True)
    owner = _read_owner(folder)
    if (owner is None or owner['source'] != identity or source_id(source) != identity
            or source.is_relative_to(folder.resolve())):
        raise ValueError('VTV output ownership or input changed; no results were cleared or reused.')
    if owner['state'] == 'running':
        raise ValueError('VTV result contains interrupted work; no results were modified. Use a separate --output-dir.')
    inventory = _require_inventory(folder, owner)
    if clear and owner['state'] == 'reserved' and inventory:
        raise ValueError('VTV reserved preloads require no-clear mode; choose another --output-dir.')
    prior = {} if clear else inventory
    updated = {**owner, 'state': 'running', 'languages': sorted(set(languages)),
               'inventory': _commitment(prior)}
    # No successful manifest can survive a partial mutation.
    _write_owner(folder, updated, owner)
    if clear:
        for name in sorted(inventory, key=lambda n: (n.count('/'), n), reverse=True):
            path = folder / name
            if name.endswith('/'):
                path.rmdir()
            else:
                if _linked(path) or path.stat().st_nlink != 1 or _file_digest(path) != inventory[name]:
                    raise ValueError('VTV output changed after verification; changed file retained.')
                path.unlink()
    return prior


def _task_path(task, path):
    identity = getattr(task.cfg, 'cli_output_id', '')
    if not isinstance(identity, str) or not identity:
        return None
    root = Path(task.cfg.target_dir).absolute()
    path = Path(path).absolute()
    if not path.is_relative_to(root) or path == root:
        return None
    reservation = _read_owner(root)
    if reservation is None or reservation['state'] != 'running' or reservation['source'] != identity:
        raise ValueError('VTV running result reservation changed; no further result writes permitted.')
    # Never write through a linked ancestor inside the result directory.
    for candidate in (path, *path.parents):
        if candidate == root.parent:
            break
        if _exists(candidate) and _linked(candidate):
            raise ValueError('VTV output path contains a link; no result overwritten.')
    return path, path.relative_to(root).as_posix()


def check_task_output(task, path, *, directory=False):
    """Immediately before an actual task write, reject unknown/edited paths."""
    info = _task_path(task, path)
    if info is None:
        return
    path, name = info
    if not _exists(path):
        return
    if directory:
        if not path.is_dir():
            raise ValueError('VTV generated directory path is occupied.')
        name += '/'
        actual = '0' * 64
    else:
        if not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError('VTV generated file path is not a regular single-link file.')
        actual = _file_digest(path)
    expected = task.cli_generated.get(name, task.cli_prior.get(name))
    if expected != actual:
        raise ValueError('VTV output path contains untracked or modified data; no result overwritten.')


def record_task_output(task, path, *, directory=False):
    """Record bytes immediately after a concrete successful task write."""
    info = _task_path(task, path)
    if info is None:
        return
    path, name = info
    if directory:
        if not path.is_dir():
            raise ValueError('VTV generated directory is missing.')
        task.cli_generated[name + '/'] = '0' * 64
    else:
        if not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError('VTV generated file is missing or nonregular.')
        task.cli_generated[name] = _file_digest(path)


def finish_output(folder, source, identity, generated, *, prior=None):
    """Record the exact completed task's generated paths, not unrelated data."""
    folder = Path(folder)
    owner = _read_owner(folder)
    if (owner is None or owner['state'] != 'running' or owner['source'] != identity
            or source_id(source) != identity):
        raise ValueError('VTV input or result changed during processing; no reusable manifest was written.')
    prior = {} if prior is None else prior
    if _commitment(prior) != owner['inventory']:
        raise ValueError('VTV prior inventory proof changed; no reusable manifest was written.')
    inventory = _inventory(folder)
    expected = {**prior, **generated}
    # Every prior entry not replaced by a proven task write must still be
    # present and unchanged. An externally removed prior path is not proof
    # of a successful resume, even if the task's current language completed.
    if inventory != expected:
        raise ValueError('VTV result contains untracked files; results retained without reusable manifest.')
    _write_owner(folder, {**owner, 'state': 'complete', 'inventory': _commitment(inventory)}, owner)
