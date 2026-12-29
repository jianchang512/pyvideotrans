from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from videotrans.configure._app_cfg import AppCfg
from videotrans.mainwin import _actions_task
from videotrans.task import mult_video
from videotrans.task.taskcfg import InputFile


@pytest.fixture
def batch(monkeypatch, tmp_path):
    state = AppCfg(current_status='ing')
    monkeypatch.setattr(mult_video, 'app_cfg', state)
    monkeypatch.setattr(_actions_task, 'app_cfg', state)
    monkeypatch.setattr(_actions_task, 'TEMP_ROOT', str(tmp_path))
    from videotrans.configure import _paths
    monkeypatch.setattr(_paths, 'TEMP_ROOT', str(tmp_path))
    files = [InputFile(uuid=uuid, target_dir=str(tmp_path / uuid))
             for uuid in ('first', 'next')]
    marker = Path(files[1].target_dir) / 'existing.srt'
    marker.parent.mkdir()
    marker.write_text('previous result', encoding='utf-8')
    constructed = []

    def construct(*, cfg):
        constructed.append(cfg.uuid)
        target = Path(cfg.target_dir)
        if cfg.clear_cache:
            (target / marker.name).unlink(missing_ok=True)
        target.mkdir(exist_ok=True)
        (target / 'new.srt').write_text('new result', encoding='utf-8')
        return SimpleNamespace(uuid=cfg.uuid, hasend=False)

    monkeypatch.setattr(mult_video, 'TransCreate', construct)
    action = MagicMock()
    action.had_click_btn = False
    action.obj_list = files
    action.processbtns = {}
    action.main.app_mode = 'tiqu'

    def status(value):
        _actions_task.WinActionTaskMixin.update_status(action, value)

    def scheduler(size, inputs=files, clear_cache=True):
        monkeypatch.setattr(mult_video, 'settings', {'batch_nums': size})
        return mult_video.MultVideo(parent=None, cfg={'clear_cache': clear_cache},
                                    input_file_list=inputs)

    return SimpleNamespace(state=state, files=files, marker=marker,
                           constructed=constructed, status=status, scheduler=scheduler, action=action)


def test_stop_while_waiting(batch, monkeypatch):
    worker = batch.scheduler(1)
    waiting = Event()
    resume = Event()

    def wait(_):
        waiting.set()
        assert resume.wait(5)
        for task in batch.state.prepare_queue.queue:
            task.hasend = True

    monkeypatch.setattr(mult_video.time, 'sleep', wait)
    worker.start()
    try:
        assert waiting.wait(5)
        batch.status('stop')
    finally:
        resume.set()
        assert worker.wait(5000)

    assert batch.constructed == ['first']
    assert [task.uuid for task in batch.state.prepare_queue.queue] == ['first']
    assert batch.marker.read_text(encoding='utf-8') == 'previous result'
    assert list(batch.marker.parent.iterdir()) == [batch.marker]
    assert batch.state.stoped_uuid_set == {'first', 'next'}


def test_stop_during_unlimited_batch(batch):
    class StopAfterFirst(list):
        def __iter__(self):
            for index, item in enumerate(super().__iter__()):
                if index == 1 and batch.constructed:
                    batch.status('stop')
                yield item

        def __getitem__(self, index):
            result = super().__getitem__(index)
            return StopAfterFirst(result) if isinstance(index, slice) else result

    batch.scheduler(0, StopAfterFirst(batch.files)).run()
    assert batch.constructed == ['first']
    assert [task.uuid for task in batch.state.prepare_queue.queue] == ['first']
    assert batch.marker.read_text(encoding='utf-8') == 'previous result'
    assert list(batch.marker.parent.iterdir()) == [batch.marker]
    assert batch.state.stoped_uuid_set == {'first', 'next'}


def test_rapid_restart_does_not_revive_old_scheduler(batch, monkeypatch):
    old_scheduler = batch.scheduler(1)
    restarted = []

    def restart(_):
        batch.status('stop')
        batch.status('ing')
        restarted.append(batch.scheduler(1))
        for task in batch.state.prepare_queue.queue:
            task.hasend = True

    monkeypatch.setattr(mult_video.time, 'sleep', restart)
    old_scheduler.run()
    assert batch.constructed == ['first']
    assert batch.state.prepare_queue.get_nowait().uuid == 'first'
    assert batch.marker.is_file()

    def finish(_):
        queued = list(batch.state.prepare_queue.queue)
        if len(queued) == 1:
            # The deferred file must stay stopped for an old queued worker,
            # while still counting as pending in the deliberate new run.
            assert 'next' in batch.state.stoped_uuid_set
            batch.state.stoped_uuid_set.add('first')
            _actions_task.WinActionTaskMixin._check_all_done(batch.action)
            batch.action.update_status.assert_not_called()
        for task in queued:
            task.hasend = True

    monkeypatch.setattr(mult_video.time, 'sleep', finish)
    restarted[0].run()
    assert batch.constructed == ['first', 'first', 'next']
    assert [task.uuid for task in batch.state.prepare_queue.queue] == ['first', 'next']
    assert 'next' not in batch.state.stoped_uuid_set


@pytest.mark.parametrize('size', [0, 1, 2])
def test_batches_complete_and_retry_clears_old_stop_marks(batch, monkeypatch, size):
    batch.status('stop')
    batch.status('ing')
    batch.state.stoped_uuid_set.update({'first', 'next'})

    def finish(_):
        for task in batch.state.prepare_queue.queue:
            task.hasend = True

    monkeypatch.setattr(mult_video.time, 'sleep', finish)
    batch.scheduler(size, clear_cache=False).run()
    assert batch.constructed == ['first', 'next']
    assert [task.uuid for task in batch.state.prepare_queue.queue] == ['first', 'next']
    assert not batch.state.stoped_uuid_set
    assert batch.marker.read_text(encoding='utf-8') == 'previous result'


def test_stop_before_thread_starts(batch):
    worker = batch.scheduler(1)
    batch.status('stop')
    batch.status('ing')
    worker.run()
    assert not batch.constructed
    assert batch.state.prepare_queue.empty()
    assert batch.marker.is_file()


def test_retry_action_admits_failed_input(batch, monkeypatch, tmp_path):
    from videotrans.util.help_ffmpeg import format_video

    source = tmp_path / 'retry.wav'
    source.write_bytes(b'disposable input')
    obj = format_video(str(source), str(tmp_path))
    batch.state.stoped_uuid_set.add(obj.uuid)
    batch.action.retry_queue_mp4 = [InputFile(name=str(source), target_dir=str(tmp_path))]
    batch.action.cfg = {'app_mode': 'tiqu', 'clear_cache': True}
    batch.action.update_status.side_effect = batch.status
    batch.status('stop')
    scheduled = []
    worker_cls = mult_video.MultVideo

    def scheduler(*, parent, cfg, input_file_list):
        worker = worker_cls(parent=None, cfg=cfg, input_file_list=input_file_list)
        scheduled.append(worker)
        return worker

    monkeypatch.setattr(mult_video, 'MultVideo', scheduler)
    monkeypatch.setattr(mult_video, 'settings', {'batch_nums': 0})
    _actions_task.WinActionTaskMixin.retry(batch.action)
    assert scheduled[0].wait(5000)
    assert batch.constructed == [obj.uuid]
    assert batch.state.prepare_queue.get_nowait().uuid == obj.uuid
    assert obj.uuid not in batch.state.stoped_uuid_set
    assert batch.action.cfg['clear_cache'] is False

def test_delete_pending_file_does_not_admit_it(batch, monkeypatch):
    batch.action.delbtns = {}
    worker = batch.scheduler(1)
    monkeypatch.setattr(_actions_task.QMessageBox, 'question',
                        lambda *args: _actions_task.QMessageBox.StandardButton.Yes)

    def delete_next(_):
        _actions_task.WinActionTaskMixin._del_task(batch.action, 'next')
        for task in batch.state.prepare_queue.queue:
            task.hasend = True

    monkeypatch.setattr(mult_video.time, 'sleep', delete_next)
    worker.run()
    assert batch.constructed == ['first']
    assert batch.marker.read_text(encoding='utf-8') == 'previous result'
    assert 'next' in batch.state.stoped_uuid_set
