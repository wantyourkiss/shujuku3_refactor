from pathlib import Path
from typing import List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QStandardItem, QStandardItemModel
from PyQt5.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
)

from controllers.analysis_window import AnalysisWindow
from controllers.filter_dialog import FilterDialog
from core.migration import migrate_db
from core.models import Record
from core.path_utils import ensure_dir, resolve_existing_dir, safe_child
from repositories.record_repository import RecordRepository
from services.file_service import FileService
from services.record_service import RecordService
from threads.file_transfer_worker import FileTransferWorker
from ui.ui_MainWindow import Ui_MainWindow


class MainWindow(QMainWindow):
    HEADERS = ["数据文件夹", "类型", "型号", "采集日期", "采集地点", "噪声源", "备注"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        self.base_path: Optional[Path] = None
        self.sour_path: Optional[Path] = None
        self.log_path: Optional[Path] = None
        self.repository: Optional[RecordRepository] = None
        self.record_service: Optional[RecordService] = None
        self.file_service: Optional[FileService] = None

        self.records: List[Record] = []
        self.filtered_records: List[Record] = []
        self.current_worker = None
        self.progress_dialog = None
        self.analysis_windows = []

        self.model = QStandardItemModel(self)
        self.model.setHorizontalHeaderLabels(self.HEADERS)
        self.ui.tableView.setModel(self.model)
        self.ui.tableView.setSortingEnabled(True)
        self.ui.tableView.selectionModel().selectionChanged.connect(self._on_selection_changed)

        self._wire_actions()

    def _wire_actions(self):
        self.ui.actOpenDB.triggered.connect(self.open_workspace)
        self.ui.actRecInsert.triggered.connect(self.import_records)
        self.ui.actRecAppend.triggered.connect(self.add_record)
        self.ui.actRecDelete.triggered.connect(self.delete_selected)
        self.ui.actSubmit.triggered.connect(self.update_selected)
        self.ui.actRevert.triggered.connect(self.refresh_records)
        self.ui.actFilter.triggered.connect(self.filter_records)
        self.ui.btnClearFilter.clicked.connect(self.clear_filter)
        self.ui.actExport.triggered.connect(self.export_records)
        self.ui.actRecDownload.triggered.connect(self.download_selected)
        self.ui.actAnalysis.triggered.connect(self.open_analysis)

        self.ui.comboFields.currentIndexChanged.connect(self.sort_table)
        self.ui.radioBtnAscend.clicked.connect(self.sort_table)
        self.ui.radioBtnDescend.clicked.connect(self.sort_table)

    def open_workspace(self):
        base_text = QFileDialog.getExistingDirectory(self, "选择数据存放目录")
        if not base_text:
            return

        self.base_path = resolve_existing_dir(base_text)
        self.sour_path = ensure_dir(str(self.base_path / "sour"))
        self.log_path = self.base_path / "操作记录.xlsx"

        db_path = self.base_path / "shujuku.db"
        # 每次打开工作目录先执行迁移，保证旧库结构可被新逻辑安全使用。
        migrate_db(db_path)

        self.repository = RecordRepository(db_path)
        self.record_service = RecordService(self.repository)
        self.file_service = FileService(self.repository)

        self._enable_actions()
        self.refresh_records()

    def _enable_actions(self):
        self.ui.actRecInsert.setEnabled(True)
        self.ui.actRecAppend.setEnabled(True)
        self.ui.actRecDelete.setEnabled(True)
        self.ui.actSubmit.setEnabled(True)
        self.ui.actRevert.setEnabled(True)
        self.ui.actFilter.setEnabled(True)
        self.ui.actExport.setEnabled(True)
        self.ui.actRecDownload.setEnabled(True)
        self.ui.actAnalysis.setEnabled(True)
        self.ui.groupBoxSort.setEnabled(True)

    def refresh_records(self):
        # 统一刷新入口：拉取数据、重渲染、刷新筛选项。
        self.records = self.record_service.list_records() if self.record_service else []
        self.filtered_records = list(self.records)
        self._render_records(self.filtered_records)
        self._refresh_filter_options()

    def _render_records(self, records: List[Record]):
        self.model.removeRows(0, self.model.rowCount())
        for rec in records:
            row = [
                QStandardItem(rec.folder),
                QStandardItem(rec.type_name),
                QStandardItem(rec.model),
                QStandardItem(rec.date_text),
                QStandardItem(rec.location),
                QStandardItem(rec.noise),
                QStandardItem(rec.memo),
            ]
            self.model.appendRow(row)

        self.ui.labNum.setText(f"数据记录：{len(records)}条")
        self.ui.labType.setText(f"数据类型：{len(set(r.type_name for r in records if r.type_name))}种")
        self.ui.labModel.setText(f"数据型号：{len(set(r.model for r in records if r.model))}种")

    def _refresh_filter_options(self):
        self.ui.comboFields.clear()
        self.ui.comboFields.addItems(self.HEADERS)

        self.ui.dbComboType.clear()
        self.ui.dbComboModel.clear()
        self.ui.dbComboLoc.clear()

        self.ui.dbComboType.addItems(self.record_service.distinct_types())
        self.ui.dbComboModel.addItems(self.record_service.distinct_models())
        self.ui.dbComboLoc.addItems(self.record_service.distinct_locations())

    def _selected_folder_names(self) -> List[str]:
        indexes = self.ui.tableView.selectionModel().selectedRows(0)
        return [self.model.itemFromIndex(index).text() for index in indexes]

    def _selected_record(self) -> Record:
        indexes = self.ui.tableView.selectionModel().selectedRows(0)
        if not indexes:
            return None
        row = indexes[0].row()
        return Record(
            folder=self.model.item(row, 0).text(),
            type_name=self.model.item(row, 1).text(),
            model=self.model.item(row, 2).text(),
            date_text=self.model.item(row, 3).text(),
            location=self.model.item(row, 4).text(),
            noise=self.model.item(row, 5).text(),
            memo=self.model.item(row, 6).text(),
        )

    def _record_from_editor(self) -> Record:
        return Record(
            folder=self.ui.dbEditName.text().strip(),
            type_name=self.ui.dbComboType.currentText().strip(),
            model=self.ui.dbComboModel.currentText().strip(),
            date_text=self.ui.dbEditDate.date().toString("yyyy-MM-dd"),
            location=self.ui.dbComboLoc.currentText().strip(),
            noise=self.ui.dbComboNoise.currentText().strip(),
            memo=self.ui.dbEditMemo.toPlainText().strip(),
        )

    def _fill_editor(self, rec: Record):
        self.ui.dbEditName.setText(rec.folder)
        self.ui.dbComboType.setCurrentText(rec.type_name)
        self.ui.dbComboModel.setCurrentText(rec.model)
        self.ui.dbComboLoc.setCurrentText(rec.location)
        self.ui.dbComboNoise.setCurrentText(rec.noise)
        self.ui.dbEditMemo.setPlainText(rec.memo)

    def _on_selection_changed(self, *_):
        rec = self._selected_record()
        if rec:
            self._fill_editor(rec)

    def add_record(self):
        try:
            self.record_service.create_record(self._record_from_editor())
            self.refresh_records()
        except Exception as exc:
            QMessageBox.warning(self, "新增失败", str(exc))

    def update_selected(self):
        selected = self._selected_record()
        if not selected:
            QMessageBox.information(self, "提示", "请先选择一条记录")
            return
        try:
            self.record_service.update_record(selected.folder, self._record_from_editor())
            self.refresh_records()
        except Exception as exc:
            QMessageBox.warning(self, "更新失败", str(exc))

    def delete_selected(self):
        folders = self._selected_folder_names()
        if not folders:
            QMessageBox.information(self, "提示", "请先选择至少一条记录")
            return
        try:
            self.record_service.delete_records(folders)
            self.refresh_records()
        except Exception as exc:
            QMessageBox.warning(self, "删除失败", str(exc))

    def filter_records(self):
        # 筛选在内存记录上执行，避免复杂字符串拼接 SQL 的维护风险。
        dialog = FilterDialog(
            [""] + self.record_service.distinct_types(),
            [""] + self.record_service.distinct_models(),
            [""] + self.record_service.distinct_locations(),
            self,
        )
        if dialog.exec_() != dialog.Accepted:
            return
        criteria = dialog.criteria()
        self.filtered_records = self.record_service.apply_filter(self.records, criteria)
        self._render_records(self.filtered_records)
        self.ui.btnClearFilter.setEnabled(True)

    def clear_filter(self):
        self.filtered_records = list(self.records)
        self._render_records(self.filtered_records)
        self.ui.btnClearFilter.setEnabled(False)

    def sort_table(self):
        column = self.ui.comboFields.currentIndex()
        order = Qt.AscendingOrder if self.ui.radioBtnAscend.isChecked() else Qt.DescendingOrder
        self.ui.tableView.sortByColumn(column, order)

    def import_records(self):
        if not self.base_path:
            return
        user_name, ok = QInputDialog.getText(self, "签名", "操作人姓名", QLineEdit.Normal)
        if not ok:
            return

        from_text = QFileDialog.getExistingDirectory(self, "选择导入目录")
        if not from_text:
            return

        from_dir = resolve_existing_dir(from_text)
        template_path = from_dir / "导入模板.xlsx"
        if not template_path.exists():
            QMessageBox.warning(self, "错误", "未找到导入模板.xlsx")
            return

        try:
            # 导入包含“模板读取 -> 校验 -> 文件复制+入库(失败回滚)”完整链路。
            rows = self.file_service.read_import_template(template_path)
            self.file_service.validate_import(from_dir, self.sour_path, rows)
            count, docs = self.file_service.import_with_rollback(from_dir, self.sour_path, rows)
            if self.log_path.exists():
                self.file_service.append_operation_log(self.log_path, user_name, "导入数据", docs)
            self.refresh_records()
            QMessageBox.information(self, "成功", f"成功导入 {count} 条记录")
        except Exception as exc:
            QMessageBox.warning(self, "导入失败", str(exc))

    def export_records(self):
        out_text = QFileDialog.getExistingDirectory(self, "选择导出目录")
        if not out_text:
            return
        out_dir = resolve_existing_dir(out_text)

        selected = self.ui.tableView.selectionModel().selectedRows(0)
        rows = selected if selected else [self.model.index(r, 0) for r in range(self.model.rowCount())]
        records = []
        for idx in rows:
            row = idx.row()
            records.append(
                {
                    "数据文件夹": self.model.item(row, 0).text(),
                    "类型": self.model.item(row, 1).text(),
                    "型号": self.model.item(row, 2).text(),
                    "采集日期": self.model.item(row, 3).text(),
                    "采集地点": self.model.item(row, 4).text(),
                    "噪声源": self.model.item(row, 5).text(),
                    "备注": self.model.item(row, 6).text(),
                }
            )

        try:
            out_path = self.file_service.export_records_excel(records, out_dir)
            QMessageBox.information(self, "导出成功", f"文件已保存: {out_path.name}")
        except Exception as exc:
            QMessageBox.warning(self, "导出失败", str(exc))

    def download_selected(self):
        folders = self._selected_folder_names()
        if not folders:
            QMessageBox.information(self, "提示", "请先选择要导出的记录")
            return

        user_name, ok = QInputDialog.getText(self, "签名", "操作人姓名", QLineEdit.Normal)
        if not ok:
            return

        out_text = QFileDialog.getExistingDirectory(self, "选择导出目录")
        if not out_text:
            return

        out_dir = resolve_existing_dir(out_text)
        tasks = []
        for folder in folders:
            src = safe_child(self.sour_path, folder)
            dst = safe_child(out_dir, folder)
            if not src.exists():
                QMessageBox.warning(self, "错误", f"源目录不存在: {folder}")
                return
            if dst.exists():
                QMessageBox.warning(self, "错误", f"目标目录已存在: {folder}")
                return
            tasks.append((src, dst))

        self.progress_dialog = QProgressDialog("正在导出数据...", "取消", 0, len(tasks), self)
        self.progress_dialog.setWindowTitle("导出数据")
        self.progress_dialog.setWindowModality(Qt.WindowModal)
        self.progress_dialog.setCancelButton(None)
        self.progress_dialog.setValue(0)

        # 导出采用后台线程，避免大量文件复制阻塞主界面。
        self.current_worker = FileTransferWorker(tasks, rollback_on_error=False, parent=self)
        self.current_worker.progress_signal.connect(self._on_transfer_progress)
        self.current_worker.done_signal.connect(lambda copied: self._on_transfer_done(user_name, folders, copied))
        self.current_worker.error_signal.connect(self._on_transfer_error)
        self.current_worker.start()

    def _on_transfer_progress(self, current, total, name):
        if self.progress_dialog:
            self.progress_dialog.setMaximum(total)
            self.progress_dialog.setValue(current)
            self.progress_dialog.setLabelText(f"已复制: {name}")

    def _on_transfer_done(self, user_name: str, folders: List[str], copied: List[str]):
        if self.progress_dialog:
            self.progress_dialog.setValue(self.progress_dialog.maximum())
        if self.log_path.exists():
            self.file_service.append_operation_log(self.log_path, user_name, "导出数据", folders)
        QMessageBox.information(self, "完成", f"成功导出 {len(copied)} 个目录")

    def _on_transfer_error(self, message, copied):
        QMessageBox.warning(self, "导出失败", f"{message}\n已完成: {len(copied)}")

    def open_analysis(self):
        rec = self._selected_record()
        if not rec:
            QMessageBox.information(self, "提示", "请先选择要分析的数据")
            return

        target_dir = safe_child(self.sour_path, rec.folder)
        if not target_dir.exists():
            QMessageBox.warning(self, "错误", "记录对应的数据目录不存在")
            return

        window = AnalysisWindow(target_dir, self)
        window.setAttribute(Qt.WA_DeleteOnClose)
        self.analysis_windows.append(window)
        window.show()
