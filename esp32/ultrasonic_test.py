"""智慧久坐提醒器｜HC-SR04 單獨測距測試。

對照 ESP32 講義第 69、70、72 頁。用 Thonny 按 F5，量測 10 次後停止。
"""

try:
    from machine import Pin  # 控制 ESP32 腳位
except ImportError:
    Pin = None  # 電腦上的 Python 沒有 ESP32 的腳位模組
import time              # 計算超音波往返時間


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


def test_ultrasonic():
    """在 ESP32 初始化腳位，連續測量 10 次距離。"""
    trig = Pin(26, Pin.OUT)  # GPIO26 送出觸發訊號
    echo = Pin(27, Pin.IN)   # GPIO27 接收經過電阻分壓的回音訊號
    trig.value(0)            # 先讓觸發腳維持低電位

    try:
        time.sleep_ms(200)          # 等 0.2 秒，讓感測器穩定
        for i in range(1, 11):      # i 從 1 到 10
            distance = get_distance(trig, echo)
            if distance is None:
                print("第", i, "次  讀取失敗")
            else:
                cm = "{:.1f}".format(distance)  # 保留小數點後一位
                print("第", i, "次  " + cm + " cm")

            if i < 10:             # 第 10 次量完就結束
                time.sleep(1)       # 其餘每次量完都等待 1 秒
    except KeyboardInterrupt:       # 按 Ctrl+C 時執行這一段
        print("已手動停止測距")
    finally:                        # 正常量完或中途停止都會執行
        trig.value(0)
        print("測距測試結束")


if __name__ == "__main__":
    if Pin is None:
        print("請在 Thonny 選擇 MicroPython (ESP32) 後按 F5。")
    else:
        test_ultrasonic()
