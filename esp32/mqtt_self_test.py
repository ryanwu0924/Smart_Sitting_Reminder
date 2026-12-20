"""智慧久坐提醒器｜第 7-1 階段，ESP32 單次 MQTT 收發測試。

先將私人設定 wifi_config.py 存在 ESP32，再用 Thonny 執行本檔。
本程式不會控制任何腳位，也不會傳送距離、入座時間或 Wi-Fi 設定。
"""

import time   # 控制重試間隔，並產生本次測試的編號
import json   # 把字典轉成 JSON 文字


# 收到訊息的函式和主程式共用這本小字典。
test = {}
test["topic"] = None     # 這次訂閱的主題
test["sent"] = None      # 這次發布的完整內容
test["received"] = False # 尚未收到相同內容


def on_message(topic, message):
    """收到訊息時，核對主題和內容。其他訊息一律略過。"""
    if topic == test["topic"]:
        if message == test["sent"]:
            test["received"] = True


def connect_wifi(network, config):
    """讓 ESP32 連上 Wi-Fi，成功回傳 True，等待約 10 秒仍失敗就回傳 False。"""
    try:
        wifi = network.WLAN(network.STA_IF)  # 使用課堂的寫法
    except AttributeError:
        wifi = network.WLAN(network.WLAN.IF_STA)  # 相容新版介面名稱

    wifi.active(True)
    if wifi.isconnected() == True:
        return True

    wifi.connect(config.WIFI_SSID, config.WIFI_PASS)
    for i in range(1, 21):         # 最多檢查 20 次
        time.sleep_ms(500)        # 每次間隔半秒
        if wifi.isconnected() == True:
            return True
    return False


def wait_for_message(client):
    """檢查有沒有收到剛才送出的訊息，回傳 True 或 False。"""
    for i in range(1, 51):
        client.check_msg()        # 有訊息時會呼叫 on_message()
        if test["received"] == True:
            return True
        time.sleep_ms(100)        # 如果還沒收到，就等 0.1 秒再檢查
    return False


def main():
    """檢查環境，連線後先訂閱再發布，完成一次收發後就斷開 MQTT。"""
    try:
        import network
    except ImportError:
        print("請在 Thonny 選擇 MicroPython (ESP32) 後按 F5。")
        return

    try:
        from umqtt.simple import MQTTClient
    except ImportError:
        print("ESP32 缺少 umqtt.simple，請用 Thonny 的套件管理器安裝到板子。")
        return

    try:
        import wifi_config as config  # 從板子讀取私人設定
    except ImportError:
        print("找不到設定檔。請確認 ESP32 根目錄有 wifi_config.py。")
        return
    except SyntaxError:
        print("請檢查 wifi_config.py 的引號。截圖時請遮住帳密。")
        return

    student_id = config.STUDENT_ID.strip()
    if student_id == "" or config.WIFI_SSID == "":
        print("請先在板子的 wifi_config.py 填入學號和 Wi-Fi 名稱。")
        return
    if "/" in student_id or "+" in student_id or "#" in student_id:
        print("學號欄請只填學號，不用填整條主題。")
        return

    stage = "Wi-Fi"
    connected = False
    try:
        print("[1] 正在連接 Wi-Fi")
        wifi_ok = connect_wifi(network, config)
        if wifi_ok == False:
            print("[1] 連線逾時，請確認熱點已開啟，並檢查名稱及密碼。")
            return
        print("[1] Wi-Fi 已連線")

        stage = "MQTT 連線"
        print("[2] 正在連接", config.MQTT_BROKER)
        client_id = student_id.encode()  # 將字串轉成 MQTT 套件使用的位元組
        user = config.MQTT_USER.encode()
        password = config.MQTT_PASS.encode()
        client = MQTTClient(client_id, config.MQTT_BROKER,
                            port=config.MQTT_PORT, user=user, password=password,
                            keepalive=60)  # 沿用課堂講義第 15 頁，單位是秒
        client.set_callback(on_message)  # 指定收到訊息時要執行哪個函式
        try:
            client.connect(timeout=8)
        except TypeError:
            print("[2] 舊版套件改用一般連線。若長時間沒回應，請按 Ctrl+C。")
            client.connect()
        connected = True
        print("[2] MQTT 已連線")

        stage = "訂閱"
        topic_name = student_id + "/aita/esp32/sitting_test"  # A/B 實測通過的 B 主題
        topic = topic_name.encode()
        test["topic"] = topic
        test["sent"] = None
        test["received"] = False
        client.subscribe(topic, qos=0)   # 先訂閱，才能收到後面發布的訊息
        print("[3] 已訂閱測試主題，尾段為 /aita/esp32/sitting_test")

        stage = "發布"
        data = {}
        data["event"] = "mqtt_test"
        data["test_id"] = time.ticks_us()  # 用本次編號區分前一次的測試
        text = json.dumps(data)             # 將字典轉成 JSON
        message = text.encode()             # 將文字轉成位元組
        test["sent"] = message
        client.publish(topic, message, retain=False, qos=0)
        print("[4] 已送出", text)

        stage = "接收"
        received = wait_for_message(client)
        if received == True:
            print("[5] 已收到相同訊息，測試編號", data["test_id"])
            print("[PASS] MQTT 收發成功")
        else:
            print("[5] 等待期間沒有收到相同訊息。請到 MQTT Explorer 核對主題和編號。")

    except Exception as error:
        print("測試中止，發生在", stage, "，錯誤類型", type(error).__name__)
        if len(error.args) > 0:
            if isinstance(error.args[0], int):  # 只顯示數字錯誤碼，避免印出設定內容
                print("錯誤碼", error.args[0])
    finally:
        if connected == True:
            try:
                client.disconnect()         # 完成或中止後關閉 MQTT 連線
            except (OSError, AttributeError):
                print("MQTT 連線已中斷。")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("已手動停止測試。")
    except (AttributeError, TypeError):
        print("請比對設定範本，檢查 wifi_config.py 的欄位名稱和引號。")
