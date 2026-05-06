from dataclasses import dataclass
from datetime import date
from typing import Optional


COL_FOLDER = "数据文件夹"
COL_TYPE = "类型"
COL_MODEL = "型号"
COL_DATE = "采集日期"
COL_LOCATION = "采集地点"
COL_NOISE = "噪声源"
COL_MEMO = "备注"


@dataclass
class Record:
    folder: str
    type_name: str
    model: str
    date_text: str
    location: str
    noise: str
    memo: str


@dataclass
class FilterCriteria:
    type_keyword: str = ""
    model_keyword: str = ""
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    location_keyword: str = ""
    memo_keyword: str = ""


@dataclass
class ImportRow:
    folder: str
    type_name: str
    model: str
    date_text: str
    location: str
    noise: str
    memo: str
