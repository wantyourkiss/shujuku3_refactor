import sqlite3
from pathlib import Path


REQUIRED_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS jilu(
    数据文件夹 TEXT NOT NULL,
    类型 TEXT NOT NULL DEFAULT '',
    型号 TEXT NOT NULL DEFAULT '',
    采集日期 TEXT NOT NULL DEFAULT '',
    采集地点 TEXT NOT NULL DEFAULT '',
    噪声源 TEXT NOT NULL DEFAULT '',
    备注 TEXT NOT NULL DEFAULT ''
)
"""


def _table_columns(conn: sqlite3.Connection, table_name: str) -> list:
    cursor = conn.execute(f"PRAGMA table_info({table_name})")
    return [row[1] for row in cursor.fetchall()]


def migrate_db(db_path: Path) -> None:
    conn = sqlite3.connect(str(db_path))
    try:
        # 保证首次运行即可获得标准表结构。
        conn.execute(REQUIRED_TABLE_SQL)
        cols = _table_columns(conn, "jilu")

        # 兼容历史列名" 噪声源"（带前导空格）
        if " 噪声源" in cols and "噪声源" not in cols:
            # 先新增标准列，再把历史数据迁移过来，避免直接改列名造成兼容问题。
            conn.execute("ALTER TABLE jilu ADD COLUMN 噪声源 TEXT NOT NULL DEFAULT ''")
            conn.execute("UPDATE jilu SET 噪声源 = [ 噪声源] WHERE [ 噪声源] IS NOT NULL")

        # 唯一索引保障一条记录对应一个数据目录；其余索引用于常用筛选加速。
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_jilu_folder_unique ON jilu(数据文件夹)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jilu_type ON jilu(类型)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jilu_model ON jilu(型号)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jilu_date ON jilu(采集日期)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jilu_loc ON jilu(采集地点)")
        conn.commit()
    finally:
        conn.close()
