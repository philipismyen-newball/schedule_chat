"""日程的 XLS 持久化；只处理本程序创建的三列表格。"""
import os
import tempfile
import threading
from datetime import date, datetime
from pathlib import Path

import xlrd
import xlwt

HEADERS = ["日期", "主题", "是否有效"]


class ScheduleStore:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.RLock()

    @staticmethod
    def _date(value):
        if not isinstance(value, str):
            raise ValueError("日期必须是 YYYY-MM-DD 格式")
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            raise ValueError("日期必须是有效的 YYYY-MM-DD 格式") from None
        if parsed.isoformat() != value:
            raise ValueError("日期必须是 YYYY-MM-DD 格式")
        return value

    @staticmethod
    def _topic(value):
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > 300:
            raise ValueError("主题不能为空，且不能超过 300 字")
        return value.strip()

    def _read(self):
        if not self.path.exists():
            return []
        book = xlrd.open_workbook(str(self.path))
        sheet = book.sheet_by_index(0)
        if sheet.nrows == 0 or sheet.row_values(0) != HEADERS:
            raise ValueError("XLS 表头不正确，应为：日期、主题、是否有效")
        rows = []
        for i in range(1, sheet.nrows):
            values = sheet.row_values(i)
            if len(values) != 3:
                raise ValueError(f"第 {i + 1} 行格式不正确")
            d = values[0]
            if sheet.cell_type(i, 0) == xlrd.XL_CELL_DATE:
                d = xlrd.xldate_as_datetime(d, book.datemode).date().isoformat()
            if values[2] not in ("是", "否"):
                raise ValueError(f"第 {i + 1} 行的是否有效应为‘是’或‘否’")
            rows.append({"日期": self._date(str(d)), "主题": self._topic(values[1]), "是否有效": values[2]})
        return rows

    def _write(self, rows):
        if len(rows) > 65535:
            raise ValueError("XLS 文件已达到最大行数，请备份并更换文件")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        book = xlwt.Workbook()
        sheet = book.add_sheet("日程")
        for col, name in enumerate(HEADERS):
            sheet.write(0, col, name)
        for idx, row in enumerate(rows, 1):
            for col, name in enumerate(HEADERS):
                sheet.write(idx, col, row[name])
        fd, tmp = tempfile.mkstemp(prefix=".schedule_", suffix=".xls", dir=self.path.parent)
        os.close(fd)
        try:
            book.save(tmp)
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def list(self, include_invalid=False):
        with self.lock:
            rows = self._read()
            return [{"id": i + 2, **r} for i, r in enumerate(rows) if include_invalid or r["是否有效"] == "是"]

    def create(self, date_value, topic):
        row = {"日期": self._date(date_value), "主题": self._topic(topic), "是否有效": "是"}
        with self.lock:
            rows = self._read()
            rows.append(row)
            self._write(rows)
            return {"id": len(rows) + 1, **row}

    def change(self, row_id, expected_date, expected_topic, new_date=None, new_topic=None, delete=False):
        if isinstance(row_id, bool) or not isinstance(row_id, int):
            raise ValueError("id 必须是整数")
        self._date(expected_date)
        self._topic(expected_topic)
        if not delete and new_date is None and new_topic is None:
            raise ValueError("修改日程时至少提供新日期或新主题")
        if new_date is not None:
            self._date(new_date)
        if new_topic is not None:
            new_topic = self._topic(new_topic)
        with self.lock:
            rows = self._read()
            if row_id < 2 or row_id > len(rows) + 1:
                raise ValueError("找不到该日程，请先重新查询")
            row = rows[row_id - 2]
            if row["是否有效"] != "是" or row["日期"] != expected_date or row["主题"] != expected_topic:
                raise ValueError("日程内容已变化或已删除，请重新查询")
            if delete:
                row["是否有效"] = "否"
            else:
                if new_date is not None:
                    row["日期"] = new_date
                if new_topic is not None:
                    row["主题"] = new_topic
            self._write(rows)
            return {"id": row_id, **row}
