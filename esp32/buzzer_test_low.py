"""智慧久坐提醒器｜MH-FMD 低電位觸發蜂鳴器單音測試。

對照 ESP32 講義第 22、23 頁。按 F5 後蜂鳴器響 1 秒。
拔掉 USB 後再接線。VCC 接 3.3 V，I/O 接 GPIO25，GND 接 GND。
"""

try:
    from machine import Pin, PWM  # Pin 控制腳位，PWM 產生讓蜂鳴器發聲的方波
except ImportError:
    Pin = None  # 電腦上的 Python 沒有 ESP32 的腳位模組
import time                  # 控制發聲時間


def beep(seconds):
    """發出一聲，參數 seconds 決定要響幾秒。"""
    pin = Pin(25, Pin.OUT, value=1)  # 這塊模組低電位觸發，先用 1 保持安靜
    frequency = 1000                 # 每秒重複 1000 次波形，控制音高
    duty = 512                       # 約一半時間是高電位，一半是低電位
    buzzer = PWM(pin, freq=frequency, duty=duty)  # 開始發聲

    try:
        time.sleep(seconds)          # 例如 seconds 是 1，就等 1 秒
    finally:                         # 正常結束或按 Ctrl+C 都會執行
        buzzer.deinit()              # 停止輸出方波
        pin.init(Pin.OUT, value=1)   # 將腳位恢復成高電位，保持靜音


if __name__ == "__main__":
    if Pin is None:
        print("請在 Thonny 選擇 MicroPython (ESP32) 後按 F5。")
    else:
        print("蜂鳴器測試開始，預計響 1 秒")
        beep(1)                          # 將 1 傳給 beep() 的參數 seconds
        print("蜂鳴器測試結束")
