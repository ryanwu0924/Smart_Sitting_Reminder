"""智慧久坐提醒器｜電腦端第 8-1 階段。請從專案根目錄執行 uv run src/main.py。

先讀 main()，再讀 on_connect()、on_message()。資料檢查與 CSV 寫檔放在 storage.py。
對照《01_MQTT-Introduction》第 23 頁，使用 Paho 2.x 的回呼函式。
"""

import getpass  # 讓使用者輸入 MQTT 密碼時，畫面不顯示密碼
import json     # 離線練習時，模擬 ESP32 送出的 JSON
import time     # 連線失敗時，稍等一下再試

from storage import make_record, save_record, show_record


BROKER = "mqtt.clearsky.idv.tw"  # 沿用 ESP32 的課堂主機
PORT = 1883
KEEPALIVE = 60                   # 與 ESP32 連線設定一致


def choose_mode():
    """顯示選單，確認輸入有效後回傳模式名稱。"""
    print("1　接收 ESP32 測試版（60 秒、90 秒）")
    print("2　接收 ESP32 正式版（60 分鐘、90 分鐘）")
    print("3　離線練習（使用範例資料，不連網）")
    print("0　離開")

    while True:
        choice = input("請選擇 1、2、3 或 0 > ").strip()
        if choice == "1":
            return "test"
        elif choice == "2":
            return "normal"
        elif choice == "3":
            return "demo"
        elif choice == "0":
            return "exit"
        else:
            print("輸入不在選單中，請再試一次。")


def get_student_id():
    """學號會用來組成訂閱主題。保留原本大小寫，避免訂錯主題。"""
    while True:
        student_id = input("輸入板子上相同的學號 > ").strip()
        if student_id.isascii() == True and student_id.isalnum() == True:
            return student_id
        print("只填學號的英文字母和數字，不用填整條 Topic。")


def receive(data, payload):
    """處理一筆訊息，只有成功寫進檔案的資料才會列入紀錄。"""
    try:
        record = make_record(payload, data["mode"])
        if record is None:
            return False  # 忽略自我測試、不同版本等無關訊息

        save_record(record, data["path"])
    except (ValueError, TypeError, KeyError, RecursionError, OverflowError) as error:
        print("[略過] 資料格式不符，已保留先前紀錄。", type(error).__name__)
        return False
    except OSError as error:
        print("[存檔失敗] 請檢查資料夾權限或關閉 Excel 內的 CSV。", type(error).__name__)
        return False

    data["count"] = data["count"] + 1
    history = data["history"]
    history.append(record)          # 串列中的每一筆資料都是一個字典
    if len(history) > 5:
        history.pop(0)              # 記憶體只留最近五筆，CSV 保留所有已寫入的資料
    show_record(record)
    return True


def on_connect(client, data, flags, reason_code, properties):
    """Broker 回覆連線結果。每次連上或重新連上，都訂閱目前選定的主題。"""
    if reason_code != 0:
        print("[連線被拒絕]", reason_code, "請核對課堂 MQTT 設定。")
        client.disconnect()
        return

    print("[MQTT] 已連線，正在訂閱。")
    result, mid = client.subscribe(data["topic"], qos=0)
    if result != 0:
        print("[訂閱失敗] 無法送出訂閱要求。", result)
        client.disconnect()


def on_subscribe(client, data, mid, reason_codes, properties):
    """確認 Broker 同意訂閱，才顯示等待資料。"""
    if len(reason_codes) == 0 or reason_codes[0].is_failure == True:
        print("[訂閱失敗] 請核對學號、主題或課堂帳號權限。")
        client.disconnect()
        return
    print("[已訂閱]", data["suffix"])
    print("等待新資料。請在 Thonny 執行同一版本的 ESP32 程式，按 Ctrl+C 停止電腦端。")


def on_message(client, data, message):
    """只處理指定主題的新訊息。message.payload 是 ESP32 送來的位元組。"""
    if message.topic != data["topic"]:
        return
    if message.retain == True:
        return                     # 忽略剛訂閱時伺服器送來的舊資料
    receive(data, message.payload)


def on_disconnect(client, data, flags, reason_code, properties):
    """執行中若意外斷線，由 Paho 的網路迴圈重連。"""
    if reason_code != 0:
        print("[網路] 連線中斷，等待重新連線。")


def connect_broker(client, attempt):
    """初次建立連線遇到網路錯誤時，遞迴重試，最多嘗試三次。"""
    try:
        result = client.connect(BROKER, PORT, keepalive=KEEPALIVE)
        if result == 0:
            return True  # 終止條件一，已送出連線要求。登入結果要等 on_connect。
        print("連線要求失敗，代碼", result)
    except OSError as error:
        print(f"第 {attempt} 次連線失敗，錯誤類型", type(error).__name__)

    if attempt >= 3:
        print("已嘗試三次。請檢查網路，或重新執行並選 3 離線練習。")
        return False     # 終止條件二，已達三次

    wait_seconds = attempt * 2
    print(f"等 {wait_seconds} 秒再試。")
    time.sleep(wait_seconds)
    return connect_broker(client, attempt + 1)  # 下一次的問題相同，只改變嘗試次數


def start_mqtt(data):
    """在電腦接收 ESP32 的 JSON。MQTT 帳密只在本次程式執行時輸入。"""
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        print('請先在專案根目錄執行 uv add "paho-mqtt>=2.1,<3"。')
        return

    student_id = get_student_id()
    if data["mode"] == "test":
        data["suffix"] = "/aita/esp32/sitting_test"
    else:
        data["suffix"] = "/aita/esp32/sitting_data"
    data["topic"] = student_id + data["suffix"]

    username = input("課堂 MQTT 帳號 > ").strip()
    password = getpass.getpass("課堂 MQTT 密碼（輸入時不顯示）> ")
    if username == "" or password == "":
        print("帳號或密碼未填，這次沒有連線。")
        return

    # ESP32 的 Client ID 是學號。電腦加上 PC，兩邊就能同時使用。
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                         client_id="PC" + student_id, userdata=data)
    client.username_pw_set(username, password)
    client.connect_timeout = 5
    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    try:
        if connect_broker(client, 1) == True:
            client.loop_forever()  # 持續等訊息，收到後會執行 on_message()
    finally:
        client.disconnect()


def run_demo(data):
    """用五筆虛擬資料練習解碼、顯示和存檔，不連上課堂 Broker。"""
    print("[離線練習] 下列數字是範例，並非實機量測。")
    samples = [
        [36.3, 5, "已入座", "green"],
        [36.4, 60, "已入座", "yellow"],
        [35.8, 90, "已入座", "red"],
        [None, 90, "讀取失敗", "off"],
        [210.0, 0, "空位", "off"],
    ]
    seq = 0
    for sample in samples:
        seq = seq + 1
        packet = {"event": "sitting", "mode": "test", "seq": seq}
        packet["distance_cm"] = sample[0]
        packet["sit_seconds"] = sample[1]
        packet["status"] = sample[2]
        packet["color"] = sample[3]
        payload = json.dumps(packet).encode("utf-8")
        receive(data, payload)


def main():
    """選擇資料來源、準備紀錄、開始接收，並在結束時顯示摘要。"""
    from pathlib import Path
    mode = choose_mode()
    if mode == "exit":
        return

    # 依程式檔案的位置找出專案根目錄，三個模式各自保存。
    folder = Path(__file__).resolve().parent.parent / "data"
    data = {}
    data["mode"] = mode
    data["count"] = 0
    data["history"] = []
    data["path"] = folder / ("sitting_" + mode + ".csv")
    print("儲存位置", data["path"])

    try:
        if mode == "demo":
            run_demo(data)
        else:
            start_mqtt(data)
    except KeyboardInterrupt:
        print("\n已停止接收。")
    except (OSError, ValueError, RuntimeError, EOFError) as error:
        print("本次接收已停止，請檢查網路、套件和終端機。", type(error).__name__)

    print(f"本次成功寫入 {data['count']} 筆。")
    if len(data["history"]) > 0:
        print("最後一筆狀態", data["history"][-1]["status"])


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n已離開。")
