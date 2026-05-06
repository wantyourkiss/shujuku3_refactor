import sqlite3
from pathlib import Path
from typing import Iterable, List, Optional

from core.models import ImportRow, Record


class RecordRepository:
    def __init__(self, db_path: Path):
        self.db_path = db_path

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _noise_column(self, conn: sqlite3.Connection) -> str:
        # 兼容历史数据库中“ 噪声源”异常列名，读取时统一映射为“噪声源”。
        cols = [row[1] for row in conn.execute("PRAGMA table_info(jilu)").fetchall()]
        if "噪声源" in cols:
            return "噪声源"
        if " 噪声源" in cols:
            return " 噪声源"
        return "噪声源"

    def list_records(self) -> List[Record]:
        conn = self._connect()
        try:
            noise_col = self._noise_column(conn)
            cursor = conn.execute(
                f"""
                SELECT 数据文件夹, 类型, 型号, 采集日期, 采集地点, [{noise_col}] AS 噪声源, 备注
                FROM jilu
                ORDER BY 数据文件夹 ASC
                """
            )
            rows = cursor.fetchall()
            return [
                Record(
                    folder=(row["数据文件夹"] or ""),
                    type_name=(row["类型"] or ""),
                    model=(row["型号"] or ""),
                    date_text=(row["采集日期"] or ""),
                    location=(row["采集地点"] or ""),
                    noise=(row["噪声源"] or ""),
                    memo=(row["备注"] or ""),
                )
                for row in rows
            ]
        finally:
            conn.close()

    def distinct_values(self, column: str) -> List[str]:
        if column not in {"类型", "型号", "采集地点"}:
            return []
        conn = self._connect()
        try:
            cursor = conn.execute(
                f"SELECT DISTINCT [{column}] AS v FROM jilu WHERE [{column}] IS NOT NULL AND [{column}] <> '' ORDER BY [{column}]"
            )
            return [row["v"] for row in cursor.fetchall()]
        finally:
            conn.close()

    def insert_record(self, record: Record) -> None:
        conn = self._connect()
        try:
            noise_col = self._noise_column(conn)
            conn.execute(
                f"""
                INSERT INTO jilu(数据文件夹, 类型, 型号, 采集日期, 采集地点, [{noise_col}], 备注)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.folder,
                    record.type_name,
                    record.model,
                    record.date_text,
                    record.location,
                    record.noise,
                    record.memo,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def update_record(self, old_folder: str, record: Record) -> None:
        conn = self._connect()
        try:
            noise_col = self._noise_column(conn)
            conn.execute(
                f"""
                UPDATE jilu
                SET 数据文件夹=?, 类型=?, 型号=?, 采集日期=?, 采集地点=?, [{noise_col}]=?, 备注=?
                WHERE 数据文件夹=?
                """,
                (
                    record.folder,
                    record.type_name,
                    record.model,
                    record.date_text,
                    record.location,
                    record.noise,
                    record.memo,
                    old_folder,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def delete_records(self, folders: Iterable[str]) -> None:
        folder_list = [x for x in folders if x]
        if not folder_list:
            return
        conn = self._connect()
        try:
            conn.executemany("DELETE FROM jilu WHERE 数据文件夹=?", [(x,) for x in folder_list])
            conn.commit()
        finally:
            conn.close()

    def bulk_insert_with_transaction(self, rows: List[ImportRow]) -> None:
        if not rows:
            return
        conn = self._connect()
        try:
            noise_col = self._noise_column(conn)
            # 批量入库显式开启事务，任何一条失败都会整体回滚。
            conn.execute("BEGIN")
            conn.executemany(
                f"""
                INSERT INTO jilu(数据文件夹, 类型, 型号, 采集日期, 采集地点, [{noise_col}], 备注)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        row.folder,
                        row.type_name,
                        row.model,
                        row.date_text,
                        row.location,
                        row.noise,
                        row.memo,
                    )
                    for row in rows
                ],
            )
            conn.commit()
        except Exception:
            # 与文件复制回滚配合，保证“文件+数据库”一致性。
            conn.rollback()
            raise
        finally:
            conn.close()
