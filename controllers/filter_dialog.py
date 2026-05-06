from datetime import datetime

from PyQt5.QtWidgets import QDialog

from core.models import FilterCriteria
from ui.ui_FileFilter import Ui_QFileFilter


class FilterDialog(QDialog):
    def __init__(self, type_values, model_values, location_values, parent=None):
        super().__init__(parent)
        self.ui = Ui_QFileFilter()
        self.ui.setupUi(self)
        self.ui.CBType.addItems(type_values)
        self.ui.CBModel.addItems(model_values)
        self.ui.CBLoc.addItems(location_values)

    def criteria(self) -> FilterCriteria:
        def parse_date(text: str):
            text = text.strip()
            if not text:
                return None
            try:
                return datetime.strptime(text, "%Y-%m-%d").date()
            except ValueError:
                # 日期格式不合法时按空条件处理，避免弹窗打断筛选流程。
                return None

        return FilterCriteria(
            type_keyword=self.ui.CBType.currentText().strip(),
            model_keyword=self.ui.CBModel.currentText().strip(),
            start_date=parse_date(self.ui.DatePre.text()),
            end_date=parse_date(self.ui.DateAft.text()),
            location_keyword=self.ui.CBLoc.currentText().strip(),
            memo_keyword=self.ui.LineWord.text().strip(),
        )
