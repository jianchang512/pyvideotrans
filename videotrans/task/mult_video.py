import time
from typing import List

from PySide6.QtCore import QThread
from videotrans.configure.config import settings, app_cfg, logger
from videotrans.task.taskcfg import TaskCfgVTT, InputFile
from videotrans.task.trans_create import TransCreate


class MultVideo(QThread):
    def __init__(self, *,
                 parent,
                 cfg,
                 input_file_list:List[InputFile]
                 ):
        super().__init__(parent=parent)
        self.cfg = cfg
        self.run_id = app_cfg.batch_run_id
        # 存放处理好的 视频路径等信息
        self.input_file_list = input_file_list
        self.batch_nums = 0
        try:
            self.batch_nums = int(float(settings.get('batch_nums', 0)))
        except (ValueError,TypeError):
            pass
        # 等待中的任务属于本轮运行，但尚未清除上一轮的停止标记。
        if self._is_active():
            app_cfg.batch_pending_uuids = {it['uuid'] for it in self.input_file_list}

    def _is_active(self):
        return (not app_cfg.exit_soft and app_cfg.current_status == 'ing'
                and self.run_id == app_cfg.batch_run_id)

    def run(self):
        if not self._is_active():
            return

        batch_size = self.batch_nums if self.batch_nums > 0 else len(self.input_file_list) or 1
        if self.batch_nums < 1:
            logger.debug(f'批量翻译模式并不限制数量')
        else:
            logger.debug(f'批量翻译模式，每批次 {self.batch_nums}')
        _obj_list_split = [self.input_file_list[i:i + batch_size] for i in range(0, len(self.input_file_list), batch_size)]
        for i,_it_split in enumerate(_obj_list_split):
            logger.debug(f'进入第 {i} 批次，当前批次数量:{len(_it_split)}')
            trk_list = []
            for it in _it_split:
                # TransCreate 会清理输出目录，必须与 Stop 串行化。
                with app_cfg.batch_lock:
                    if not self._is_active():
                        return
                    if it['uuid'] not in app_cfg.batch_pending_uuids:
                        continue
                    app_cfg.rm_uuid(it['uuid'])
                    app_cfg.batch_pending_uuids.discard(it['uuid'])
                    if not self._is_active():
                        return
                    trk = TransCreate(cfg=TaskCfgVTT(**(self.cfg | it | {'batch': True})))
                    if not self._is_active():
                        return
                    app_cfg.prepare_queue.put_nowait(trk)
                    trk_list.append(trk)

            if self.batch_nums < 1:
                return
            while True:
                if not self._is_active():
                    return
                if all(trk.hasend or trk.uuid in app_cfg.stoped_uuid_set for trk in trk_list):
                    break
                time.sleep(1)
