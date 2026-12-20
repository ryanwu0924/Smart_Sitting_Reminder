"""智慧久坐提醒器｜MQTT 正式版。

在 Thonny 選 MicroPython (ESP32)，按 F5 執行，按 Ctrl+C 停止。
同一時間只執行一個版本。網路設定沿用板子上的 wifi_config.py。
先看 main() 裡的執行順序，再依序讀它呼叫的函式。
對照 ESP32 講義第 70 頁測距、第 27～28 頁全彩燈、第 22～23 頁蜂鳴器。
"""

import time  # 讀取時間與等待
import json  # 把座位資料轉成 MQTT 訊息

try:
    from machine import Pin, PWM  # Pin 控制腳位，PWM 產生蜂鳴器需要的方波
except ImportError:
    Pin = None  # 在一般電腦執行時，main() 會提示要切換到 ESP32


# 1. 設定距離和時間。1 秒等於 1000 毫秒。
SEAT_CM = 55              # 小於 55 公分才算在範圍內
CONFIRM_MS = 5000         # 入座、離座都要連續確認 5 秒
UNIT_MS = 60000           # 1 分鐘等於 60000 毫秒
YELLOW_MS = 60 * UNIT_MS  # 黃燈從第 60 個時間單位開始
RED_MS = 90 * UNIT_MS     # 紅燈從第 90 個時間單位開始


MODE = "normal"          # 用來區分測試版和正式版
TOPIC_END = "/aita/esp32/sitting_data"  # 程式會在前面加上自己的學號
SEND_MS = 5000          # 網路上傳週期固定為 5 秒
RETRY_MS = 15000        # 網路異常時，至少隔 15 秒再嘗試


# 2. 量出使用者與感測器之間的距離。這一段用微秒（us）。
def get_distance(trig, echo):
    """用 Trig 觸發測距，讀取 Echo，回傳公分數。讀取失敗就回傳 None。"""
    if echo.value() == 1:           # 上一次的回音還沒結束
        return None

    trig.value(0)                   # 先讓 Trig 維持低電位
    time.sleep_us(2)                # 等 2 微秒
    trig.value(1)                   # 送出觸發訊號
    time.sleep_us(10)               # 維持 10 微秒
    trig.value(0)                   # 結束觸發

    # 先等 Echo 從 0 變成 1，最多等 30000 微秒（30 毫秒）。
    now_us = time.ticks_us()                   # 現在的時間
    timeout = time.ticks_add(now_us, 30000)    # 算出截止時間
    while echo.value() == 0:
        now_us = time.ticks_us()
        left_us = time.ticks_diff(timeout, now_us)  # 還可以等多久
        if left_us <= 0:
            return None

    # Echo 變成 1 後，記錄它維持高電位的時間。
    start_us = time.ticks_us()
    while echo.value() == 1:
        now_us = time.ticks_us()
        passed_us = time.ticks_diff(now_us, start_us)  # 已經過了多久
        if passed_us >= 30000:
            return None

    end_us = time.ticks_us()
    duration = time.ticks_diff(end_us, start_us)  # 超音波來回的時間
    one_way = duration / 2                        # 除以 2 得到單程時間
    distance = one_way / 29.1                     # 換算成公分

    if distance >= 2 and distance <= 400:         # 只接受有效的測量範圍
        return distance
    else:
        return None


# 3. 用字典記住上一次的座位狀態。從這裡開始用毫秒（ms）。
def new_state():
    """建立並回傳一份空座位的紀錄。"""
    state = {}
    state["seated"] = False    # 還沒確認有人坐下
    state["sit_ms"] = 0        # 已坐了幾毫秒
    state["change_ms"] = None  # None 表示目前沒有在確認入座或離座
    state["last_alarm"] = -1   # -1 表示這次入座還沒響過
    return state


# 4. 依照本次距離及兩次測量的時間差，更新座位狀態。
def update_seat(state, distance, gap_ms):
    """更新字典中的計時紀錄，回傳目前的座位狀態文字。"""
    if distance is None:
        state["change_ms"] = None  # 取消未完成的確認，保留已坐時間
        return "讀取失敗"

    if distance < SEAT_CM:
        near = True           # 例如 36.3 公分，人在範圍內
    else:
        near = False          # 例如 55.1 公分，人在範圍外

    if state["seated"] == True:
        state["sit_ms"] = state["sit_ms"] + gap_ms  # 累加經過的毫秒數

    # 本次讀值與已確認的狀態相同，表示不用再等 5 秒。
    if near == state["seated"]:
        state["change_ms"] = None
        if near == True:
            return "已入座"
        else:
            return "空位"

    # 走到這裡，表示可能剛坐下或剛離開。
    if state["change_ms"] is None:
        state["change_ms"] = 0  # 第一次發現變化，從 0 開始計時
    else:
        state["change_ms"] = state["change_ms"] + gap_ms

    if state["change_ms"] < CONFIRM_MS:
        if near == True:
            return "確認入座中"
        else:
            return "確認離座中"

    # 連續滿 5 秒才正式改變狀態。
    if near == True:
        state["seated"] = True
        state["sit_ms"] = state["change_ms"]  # 前面確認入座的 5 秒也算入
        status = "已入座"
    else:
        state["seated"] = False
        state["sit_ms"] = 0                   # 確認離座後才歸零
        status = "空位"

    state["change_ms"] = None
    state["last_alarm"] = -1  # 下一次入座可以重新提醒
    return status


# 5. 決定要亮什麼顏色，以及這一次要響幾聲。
def get_reminder(state, status):
    """依據座位狀態回傳兩個值，第一個是燈色，第二個是響聲次數。"""
    if state["seated"] == False:
        return ("熄燈", 0)
    if status == "讀取失敗":
        return ("熄燈", 0)

    elapsed = state["sit_ms"]
    if elapsed >= RED_MS:                 # 先判斷紅燈，因為 90 也大於 60
        color = "紅燈"
        count = 3
        red_time = elapsed - RED_MS       # 進入紅燈後已過了幾毫秒
        units = red_time // UNIT_MS       # // 只取完整的時間單位
        alarm = units + 1                 # 紅燈的提醒編號為 1、2、3……
    elif elapsed >= YELLOW_MS:
        color = "黃燈"
        count = 1
        alarm = 0                         # 黃燈期間一直用同一個編號
    else:
        return ("綠燈", 0)

    if status == "確認離座中":
        return (color, 0)                 # 先保留燈色，暫停發聲
    if alarm == state["last_alarm"]:
        return (color, 0)                 # 相同編號已響過，這次不用再響

    state["last_alarm"] = alarm           # 記住這一組提醒的編號
    return (color, count)


# 6. 分別控制紅、綠、藍三隻腳。共陰極 LED 用 1 表示亮，0 表示熄滅。
def set_led(led, color):
    """按照指定顏色開關 RGB 的三個腳位。"""
    red = led[0]        # GPIO23
    green = led[1]      # GPIO22
    blue = led[2]       # GPIO21

    if color == "綠燈":
        red.value(0)
        green.value(1)
    elif color == "黃燈":
        red.value(1)    # 紅光和綠光同時亮就會混成黃光
        green.value(1)
    elif color == "紅燈":
        red.value(1)
        green.value(0)
    else:
        red.value(0)    # 空位或讀取失敗時熄燈
        green.value(0)
    blue.value(0)       # 三種提醒顏色都不需要藍光


# 7. 讓蜂鳴器響一聲或連響三聲。
def beep(pin, count):
    """控制蜂鳴器，每聲響 0.1 秒，兩聲之間停 0.1 秒。"""
    for i in range(1, count + 1):  # 如果 count 是 3，i 就依序是 1、2、3
        sound = PWM(pin, freq=1000, duty=512)  # 1000 Hz，約 50% 工作週期
        try:
            time.sleep_ms(100)
        finally:                        # 即使按下 Ctrl+C 也會停止發聲
            sound.deinit()
            pin.init(Pin.OUT, value=1)  # 低電位觸發的模組用高電位靜音

        if i < count:                   # 最後一聲結束後不用再等
            time.sleep_ms(100)


# 8. 先整理每一項資料，再印到 Thonny。
def show_result(distance, status, sit_ms, color, count):
    """顯示距離、座位狀態、已坐時間、燈色和這一輪的響聲次數。"""
    if distance is None:
        cm = "--"
    else:
        cm = "{:.1f}".format(distance)  # 距離顯示到小數點後一位

    seconds = sit_ms // 1000            # 毫秒換成完整的秒數
    minutes = seconds // 60             # 已經過幾個完整的分鐘
    left_seconds = seconds % 60         # % 取餘數，例如 65 秒還剩 5 秒
    if left_seconds < 10:
        second_text = "0" + str(left_seconds)  # 5 秒顯示為 05 秒
    else:
        second_text = str(left_seconds)
    duration = str(minutes) + " 分 " + second_text + " 秒"

    message = cm + " cm｜" + status + "｜" + duration + "｜" + color
    if count > 0:
        message = message + "｜響 " + str(count) + " 聲"
    print(message)


# 9. 組成 MQTT 要傳的資料。保留數字型別，讓電腦和 Node-RED 可以直接繪圖。
def make_data(seq, distance, status, sit_ms, color):
    """整理一筆座位資料，回傳字典。seq 是這次開機執行後的發送序號。"""
    data = {}
    data["event"] = "sitting"    # 可與單次連線測試的 mqtt_test 區分
    data["mode"] = MODE
    data["seq"] = seq
    if distance is None:
        data["distance_cm"] = None  # 轉成 JSON 後會顯示 null
    else:
        data["distance_cm"] = round(distance, 1)
    data["sit_seconds"] = sit_ms // 1000
    data["status"] = status

    if color == "綠燈":
        data["color"] = "green"
    elif color == "黃燈":
        data["color"] = "yellow"
    elif color == "紅燈":
        data["color"] = "red"
    else:
        data["color"] = "off"
    return data


# 10. Wi-Fi 和 MQTT 的連線狀態獨立存放。網路中斷不會把久坐時間歸零。
def new_link():
    """從板子讀取設定，回傳連線紀錄。缺少套件或設定時繼續使用本機提醒。"""
    try:
        import network
        import wifi_config as config
        from umqtt.simple import MQTTClient
        student_id = config.STUDENT_ID.strip()
        if student_id == "" or config.WIFI_SSID == "":
            print("[本機] 請補齊板子上的學號和 Wi-Fi 名稱，再按 F5。")
            return None
        if "/" in student_id or "+" in student_id or "#" in student_id:
            print("[本機] STUDENT_ID 只填學號，不填 Topic。")
            return None

        try:
            wifi = network.WLAN(network.STA_IF)
        except AttributeError:
            wifi = network.WLAN(network.WLAN.IF_STA)
        wifi.active(True)
        link = {}
        link["wifi"] = wifi
        link["config"] = config
        link["id"] = student_id.encode()
        link["topic"] = (student_id + TOPIC_END).encode()
        link["client"] = None
        link["last_wifi"] = None
        link["last_error"] = None
        link["last_send"] = None
        link["status"] = ""
        link["color"] = ""
        link["seq"] = 0
        return link
    except Exception as error:
        print("[本機] 無法啟用網路，請檢查 wifi_config.py 和 umqtt.simple。", type(error).__name__)
        return None


def close_mqtt(link):
    """釋放這次 MQTT 連線。若網路已斷線，仍繼續執行本機提醒。"""
    if link is None:
        return
    client = link["client"]
    if client is None:
        return
    link["client"] = None
    try:
        client.disconnect()
    except Exception:
        try:
            client.sock.close()  # 連線失敗時，可能只建立了 socket
        except Exception:
            pass


def connect_mqtt(link, now):
    """尚未連上 Wi-Fi 就先返回。連上後建立 MQTT 連線，成功回傳 True。"""
    from umqtt.simple import MQTTClient
    wifi = link["wifi"]
    config = link["config"]
    if wifi.isconnected() == False:
        close_mqtt(link)
        if link["last_wifi"] is not None:
            if time.ticks_diff(now, link["last_wifi"]) < RETRY_MS:
                return False
        print("[Wi-Fi] 連線中，本機提醒繼續運作")
        link["last_wifi"] = now
        wifi.connect(config.WIFI_SSID, config.WIFI_PASS)
        return False   # 下一輪再檢查，不用在這裡一直等待

    link["last_wifi"] = None
    if link["client"] is not None:
        return True

    user = config.MQTT_USER.encode()
    password = config.MQTT_PASS.encode()
    client = MQTTClient(link["id"], config.MQTT_BROKER,
                        port=config.MQTT_PORT, user=user, password=password,
                        keepalive=60)  # 沿用通過連線測試的設定
    link["client"] = client
    try:
        client.connect(timeout=3)
    except TypeError:
        client.connect()  # 舊版套件若不支援 timeout，就使用原本的連線方式
    link["last_send"] = None  # 重新連上時立即回報目前狀態
    print("[MQTT] 已連線，主題尾段", TOPIC_END)
    return True


# 11. 正常每 5 秒送一次。座位狀態或燈色改變時，不用等 5 秒。
def send_if_needed(link, distance, status, sit_ms, color):
    """需要更新時發布一筆 JSON。連線失敗就先保留本機功能，稍後重試。"""
    if link is None:
        return
    now = time.ticks_ms()
    if link["last_error"] is not None:
        elapsed = time.ticks_diff(now, link["last_error"])
        if elapsed < RETRY_MS:
            return
        link["last_error"] = None

    try:
        ready = connect_mqtt(link, now)
        if ready == False:
            return

        send = False
        if link["last_send"] is None:
            send = True
        elif time.ticks_diff(now, link["last_send"]) >= SEND_MS:
            send = True
        if status != link["status"] or color != link["color"]:
            send = True
        if send == False:
            return

        seq = link["seq"] + 1
        data = make_data(seq, distance, status, sit_ms, color)
        text = json.dumps(data)  # Python 字典轉成 JSON 文字
        client = link["client"]
        client.publish(link["topic"], text.encode(), retain=False, qos=0)
        link["seq"] = seq
        link["last_send"] = time.ticks_ms()
        link["status"] = status
        link["color"] = color
        print("[MQTT] 已送出", text)  # 請到 MQTT Explorer 核對是否收到相同序號
    except Exception as error:
        close_mqtt(link)
        link["last_error"] = time.ticks_ms()
        print("[網路] 暫停上傳，約 15 秒後重試。", type(error).__name__)
        if len(error.args) > 0:
            if isinstance(error.args[0], int):
                print("錯誤碼", error.args[0])


# 12. 主程式串起測距、提醒和 MQTT 上傳。
def main():
    """準備腳位，重複測距、計時、控制提醒，並上傳座位資料。"""
    if Pin is None:
        print("請在 Thonny 選擇 MicroPython (ESP32) 後按 F5。")
        return

    trig = Pin(26, Pin.OUT, value=0)    # 送出超音波觸發訊號
    echo = Pin(27, Pin.IN)              # 讀取經電阻分壓的回音訊號
    buzzer = Pin(25, Pin.OUT, value=1)  # 蜂鳴器先保持靜音
    red = Pin(23, Pin.OUT, value=0)
    green = Pin(22, Pin.OUT, value=0)
    blue = Pin(21, Pin.OUT, value=0)
    led = [red, green, blue]            # 三個腳位依照紅、綠、藍存進串列

    state = new_state()
    link = None   # 網路連線與座位狀態分開處理
    last_valid = None       # 上一輪有效測距的時間
    last_print = None       # 上一次印出資料的時間
    last_status = ""        # 上一次印出的座位狀態
    print("正式版｜距離小於", SEAT_CM, "cm 判為有人，Ctrl+C 停止")

    try:
        link = new_link()   # 失敗時仍可在本機計時、亮燈和發聲
        time.sleep_ms(200)  # 讓感測器先穩定
        while True:
            # 第一步，取得距離。感測器發生錯誤時，下一輪會再量一次。
            try:
                distance = get_distance(trig, echo)
            except (OSError, ValueError):
                distance = None

            # 第二步，計算距離上一次測量經過多久。
            now = time.ticks_ms()
            if last_valid is None:
                gap_ms = 0  # 第一次測量或前一次失敗時，沒有可比較的時間
            else:
                gap_ms = time.ticks_diff(now, last_valid)

            if distance is None:
                last_valid = None  # 下一輪跳過這段讀取失敗的時間
            else:
                last_valid = now   # 留給下一輪計算時間差

            # 第三步，更新入座時間，再決定燈色與響聲。
            status = update_seat(state, distance, gap_ms)
            result = get_reminder(state, status)
            color = result[0]      # 第一個回傳值是燈色
            count = result[1]      # 第二個回傳值是要響幾聲
            set_led(led, color)

            # 第四步，通常每秒印一次。狀態改變或要響時就立即印出。
            show = False
            if last_print is None:
                show = True        # 第一次執行
            else:
                wait_ms = time.ticks_diff(now, last_print)
                if wait_ms >= 1000:
                    show = True

            if status != last_status:
                show = True
            if count > 0:
                show = True

            if show == True:
                show_result(distance, status, state["sit_ms"], color, count)
                last_print = now
                last_status = status

            # 第五步，先讓蜂鳴器完成這次提醒。
            if count > 0:
                beep(buzzer, count)
            # 第六步，檢查是否要上傳。網路處理不改動 state。
            send_if_needed(link, distance, status, state["sit_ms"], color)
            time.sleep_ms(150)
    finally:
        buzzer.init(Pin.OUT, value=1)  # 程式停止時讓蜂鳴器靜音
        trig.value(0)                  # 停止觸發超音波
        set_led(led, "熄燈")
        close_mqtt(link)               # 最後關閉 MQTT 連線


# 直接按 F5 執行這份檔案時，才呼叫 main()。
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:          # 使用者按下 Ctrl+C
        print("已停止久坐提醒")
    except (OSError, ValueError, RuntimeError) as error:
        print("無法操作硬體，請檢查板子與接線。", error)
