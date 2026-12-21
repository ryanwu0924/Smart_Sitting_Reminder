"""智慧久坐提醒器｜共陰極 RGB LED 單獨測試。

對照 ESP32 講義第 27、28 頁。每色各串 220 Ω，共陰極接 GND。
按 F5 後依序亮紅、綠、藍、黃，每色 1 秒，重複 3 輪後熄滅。
"""

try:
    from machine import Pin  # 控制 ESP32 腳位
except ImportError:
    Pin = None  # 電腦上的 Python 沒有 ESP32 的腳位模組
import time              # 控制亮燈時間


def test_rgb():
    """依序測試三種單色，再把紅光和綠光混成黃光。"""
    red = Pin(23, Pin.OUT, value=0)    # 紅色腳位，0 表示關燈
    green = Pin(22, Pin.OUT, value=0)  # 綠色腳位
    blue = Pin(21, Pin.OUT, value=0)   # 藍色腳位

    try:
        for i in range(1, 4):          # i 依序是 1、2、3
            print("第", i, "輪")

            # 第一個顏色，紅燈
            red.value(1)              # 只打開紅光
            green.value(0)
            blue.value(0)
            print("紅")
            time.sleep(1)

            # 第二個顏色，綠燈
            red.value(0)
            green.value(1)            # 只打開綠光
            blue.value(0)
            print("綠")
            time.sleep(1)

            # 第三個顏色，藍燈
            red.value(0)
            green.value(0)
            blue.value(1)             # 只打開藍光
            print("藍")
            time.sleep(1)

            # 第四個顏色，黃燈
            red.value(1)              # 同時打開紅光和綠光
            green.value(1)
            blue.value(0)
            print("黃（紅＋綠）")
            time.sleep(1)

    except KeyboardInterrupt:          # 按 Ctrl+C 時執行這一段
        print("已手動停止")
    finally:                           # 正常結束或中途停止都會關燈
        red.value(0)
        green.value(0)
        blue.value(0)
        print("RGB 測試結束")


if __name__ == "__main__":
    if Pin is None:
        print("請在 Thonny 選擇 MicroPython (ESP32) 後按 F5。")
    else:
        test_rgb()  # 直接執行這個檔案時，呼叫上方的測試函式
