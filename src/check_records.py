"""選做的電腦端自動檢查。執行 uv run src/check_records.py，不會連網或寫入正式紀錄。"""

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from storage import make_record, save_record


def check_records():
    """用範例資料檢查轉換、模式過濾、讀取失敗及 CSV 附加寫入。"""
    sample = {
        "event": "sitting",
        "mode": "test",
        "seq": 1,
        "distance_cm": 36.3,
        "sit_seconds": 5,
        "status": "已入座",
        "color": "green",
    }
    payload = json.dumps(sample).encode("utf-8")
    first = make_record(payload, "test")
    assert first["distance_cm"] == 36.3
    assert first["sit_seconds"] == 5

    # 模式不同或只是在測試連線時，都不該留下久坐紀錄。
    assert make_record(payload, "normal") is None
    assert make_record(b'{"event":"mqtt_test"}', "test") is None

    # 測距失敗時保留計時，不能把未知距離寫成 0 公分。
    sample["seq"] = 2
    sample["distance_cm"] = None
    sample["status"] = "讀取失敗"
    sample["color"] = "off"
    payload = json.dumps(sample).encode("utf-8")
    second = make_record(payload, "test")
    assert second["distance_cm"] is None
    assert second["sit_seconds"] == 5

    # 暫存資料夾只在測試期間使用。
    with TemporaryDirectory() as folder:
        path = Path(folder) / "check.csv"
        save_record(first, path)
        save_record(second, path)
        with open(path, "r", encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file))
        assert len(rows) == 2
        assert rows[0]["status"] == "已入座"
        assert rows[1]["distance_cm"] == ""
        assert rows[1]["seq"] == "2"


if __name__ == "__main__":
    try:
        check_records()
        print("資料轉換、訊息過濾與 CSV 寫入檢查通過。")
    except OSError as error:
        print("無法使用暫存檔，請檢查資料夾權限。", type(error).__name__)
        raise SystemExit(1)
