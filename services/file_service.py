import shutil
import time
from pathlib import Path
from typing import List, Tuple

import openpyxl

from core.models import ImportRow
from core.path_utils import safe_child
from repositories.record_repository import RecordRepository


class FileService:
    def __init__(self, repository: RecordRepository):
        self.repository = repository

    def read_import_template(self, template_path: Path) -> List[ImportRow]:
        workbook = openpyxl.load_workbook(str(template_path), read_only=True)
        try:
            sheet = workbook.active
            rows = []
            for idx, row in enumerate(sheet.iter_rows(values_only=True)):
                # 第一行默认为表头。
                if idx == 0:
                    continue
                values = ["" if v is None else str(v).strip() for v in row]
                # 模板列不足时补齐，避免因用户删列导致索引报错。
                while len(values) < 7:
                    values.append("")
                if not values[0]:
                    continue
                rows.append(
                    ImportRow(
                        folder=values[0],
                        type_name=values[1],
                        model=values[2],
                        date_text=values[3],
                        location=values[4],
                        noise=values[5],
                        memo=values[6],
                    )
                )
            return rows
        finally:
            workbook.close()

    def validate_import(self, from_dir: Path, sour_dir: Path, rows: List[ImportRow]) -> None:
        if not rows:
            raise ValueError("导入模板没有有效数据")
        for row in rows:
            # 使用安全路径拼接，防止非法目录名越界访问。
            src = safe_child(from_dir, row.folder)
            dst = safe_child(sour_dir, row.folder)
            if not src.exists() or not src.is_dir():
                raise FileNotFoundError(f"导入目录缺少文件夹: {row.folder}")
            if dst.exists():
                raise FileExistsError(f"目标目录已存在同名文件夹: {row.folder}")

    def import_with_rollback(self, from_dir: Path, sour_dir: Path, rows: List[ImportRow]) -> Tuple[int, List[str]]:
        copied_dirs: List[Path] = []
        try:
            # 先复制文件，再批量入库；任一阶段失败都回滚已复制目录。
            for row in rows:
                src = safe_child(from_dir, row.folder)
                dst = safe_child(sour_dir, row.folder)
                shutil.copytree(src, dst)
                copied_dirs.append(dst)
            self.repository.bulk_insert_with_transaction(rows)
            return len(rows), [x.name for x in copied_dirs]
        except Exception:
            # 反向删除已复制目录，尽量恢复导入前状态。
            for copied in reversed(copied_dirs):
                if copied.exists():
                    shutil.rmtree(copied, ignore_errors=True)
            raise

    def export_records_excel(self, records: List[dict], output_dir: Path) -> Path:
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        headers = ["数据文件夹", "类型", "型号", "采集日期", "采集地点", "噪声源", "备注"]
        sheet.append(headers)
        for record in records:
            sheet.append([record.get(h, "") for h in headers])
        filename = f"数据记录{time.strftime('%Y%m%d%H%M%S')}.xlsx"
        out_path = output_dir / filename
        workbook.save(str(out_path))
        return out_path

    def append_operation_log(self, log_path: Path, user_name: str, action: str, docs: List[str]) -> None:
        workbook = openpyxl.load_workbook(str(log_path))
        try:
            sheet = workbook.active
            now_text = time.strftime("%Y.%m.%d-%H:%M", time.localtime())
            detail = "操作文件：" + ", ".join(docs)
            sheet.append([now_text, user_name, action, detail])
            workbook.save(str(log_path))
        finally:
            workbook.close()
