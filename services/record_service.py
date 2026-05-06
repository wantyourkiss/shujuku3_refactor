from datetime import datetime
from typing import List

from core.models import FilterCriteria, Record
from repositories.record_repository import RecordRepository


class RecordService:
    def __init__(self, repository: RecordRepository):
        self.repository = repository

    def list_records(self) -> List[Record]:
        return self.repository.list_records()

    def distinct_types(self) -> List[str]:
        return self.repository.distinct_values("类型")

    def distinct_models(self) -> List[str]:
        return self.repository.distinct_values("型号")

    def distinct_locations(self) -> List[str]:
        return self.repository.distinct_values("采集地点")

    def apply_filter(self, records: List[Record], criteria: FilterCriteria) -> List[Record]:
        def include(rec: Record) -> bool:
            # 文本筛选采用“包含”语义，兼容业务人员常见模糊检索习惯。
            if criteria.type_keyword and criteria.type_keyword not in rec.type_name:
                return False
            if criteria.model_keyword and criteria.model_keyword not in rec.model:
                return False
            if criteria.location_keyword and criteria.location_keyword not in rec.location:
                return False
            if criteria.memo_keyword and criteria.memo_keyword not in rec.memo:
                return False
            if criteria.start_date or criteria.end_date:
                try:
                    # 日期字段异常时直接过滤掉，避免坏数据污染查询结果。
                    rec_date = datetime.strptime(rec.date_text, "%Y-%m-%d").date()
                except ValueError:
                    return False
                if criteria.start_date and rec_date < criteria.start_date:
                    return False
                if criteria.end_date and rec_date > criteria.end_date:
                    return False
            return True

        return [r for r in records if include(r)]

    def create_record(self, record: Record) -> None:
        if not record.folder.strip():
            raise ValueError("数据文件夹不能为空")
        self.repository.insert_record(record)

    def update_record(self, old_folder: str, record: Record) -> None:
        if not record.folder.strip():
            raise ValueError("数据文件夹不能为空")
        self.repository.update_record(old_folder, record)

    def delete_records(self, folders: List[str]) -> None:
        self.repository.delete_records(folders)
