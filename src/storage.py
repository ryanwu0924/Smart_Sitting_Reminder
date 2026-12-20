"""智慧久坐提醒器｜把 ESP32 的一筆資料整理成一列 CSV。"""

import csv
import json
import math
from datetime import datetime


# 第一欄是電腦收到訊息的時間。其他欄位沿用 ESP32 的名稱。
COLUMNS = ["received_at", "mode", "seq", "distance_cm", "sit_seconds", "status", "color"]
STATES = ["空位", "確認入座中", "已入座", "確認離座中", "讀取失敗"]
COLORS = ["off", "green", "yellow", "red"]


def make_record(payload, mode):
    """把位元組轉成字典、檢查資料並回傳紀錄。無關的訊息回傳 None。"""
    if len(payload) > 4096:
        raise ValueError("超過本專題一筆資料的預期大小")

    text = payload.decode("utf-8")       # 位元組轉成文字
    packet = json.loads(text)           # JSON 文字轉成 Python 字典
    if type(packet) != dict:
        raise ValueError("需要一筆 JSON 物件")
    if packet.get("event") != "sitting":
        return None                     # 不把 mqtt_test 收發測試存進久坐紀錄

    expected_mode = mode
    if mode == "demo":
        expected_mode = "test"          # 離線範例模擬測試版的格式
    if packet.get("mode") != expected_mode:
        return None

    seq = packet["seq"]
    distance = packet["distance_cm"]
    seconds = packet["sit_seconds"]
    status = packet["status"]
    color = packet["color"]

    if type(seq) != int or seq < 1:
        raise ValueError("序號必須是正整數")
    if type(seconds) != int or seconds < 0:
        raise ValueError("久坐秒數必須是非負整數")
    if status not in STATES or color not in COLORS:
        raise ValueError("座位狀態或燈色不符")

    if distance is None:
        if status != "讀取失敗":
            raise ValueError("缺少有效距離")
    else:
        if type(distance) != int and type(distance) != float:
            raise ValueError("距離必須是數字")
        if math.isfinite(distance) == False or distance < 2 or distance > 400:
            raise ValueError("距離不在感測器的有效範圍內")
        distance = round(distance, 1)

    record = {}
    record["received_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    record["mode"] = mode               # 離線資料標為 demo，與實機資料分開
    record["seq"] = seq
    record["distance_cm"] = distance    # None 寫進 CSV 時會是空白
    record["sit_seconds"] = seconds
    record["status"] = status
    record["color"] = color
    return record


def save_record(record, path):
    """以附加模式存一筆。檔案不存在或內容為空時，才寫入欄位名稱。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = True
    if path.exists() == True and path.stat().st_size > 0:
        write_header = False

    # a 表示加在檔案最後，utf-8-sig 方便 Windows 的 Excel 顯示中文。
    with open(path, "a", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        if write_header == True:
            writer.writeheader()
        writer.writerow(record)


def show_record(record):
    """印出剛存好的座位紀錄，距離顯示到小數點後一位。"""
    distance = record["distance_cm"]
    if distance is None:
        cm = "--"
    else:
        cm = f"{distance:.1f}"

    print(f"第 {record['seq']} 筆｜{cm} cm｜{record['status']}｜"
          f"{record['sit_seconds']} 秒｜{record['color']}")
