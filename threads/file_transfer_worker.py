import shutil
from pathlib import Path
from typing import List, Tuple

from PyQt5.QtCore import QThread, pyqtSignal


class FileTransferWorker(QThread):
    # progress_signal: 当前序号, 总数, 当前目录名
    progress_signal = pyqtSignal(int, int, str)
    # done_signal: 已复制目标目录列表
    done_signal = pyqtSignal(list)
    # error_signal: 错误信息, 失败前已复制目录列表
    error_signal = pyqtSignal(str, list)

    def __init__(self, tasks: List[Tuple[Path, Path]], rollback_on_error: bool = False, parent=None):
        super().__init__(parent)
        self.tasks = tasks
        self.rollback_on_error = rollback_on_error

    def run(self):
        copied = []
        total = len(self.tasks)
        try:
            for index, (src, dst) in enumerate(self.tasks, start=1):
                shutil.copytree(src, dst)
                copied.append(str(dst))
                self.progress_signal.emit(index, total, dst.name)
            self.done_signal.emit(copied)
        except Exception as exc:
            if self.rollback_on_error:
                # 按逆序回滚，减少目录嵌套时的删除失败概率。
                for item in reversed(copied):
                    path = Path(item)
                    if path.exists():
                        shutil.rmtree(path, ignore_errors=True)
            self.error_signal.emit(str(exc), copied)
