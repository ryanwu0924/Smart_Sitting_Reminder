"""智慧久坐提醒器｜公開用設定範本。這個檔案的個人資料欄位保持空白。

先在 Thonny 用「檔案 → 另存新檔」，選 MicroPython 裝置。
在 ESP32 根目錄存成 wifi_config.py，再在板子上的檔案填入下方五欄。
只需存檔，接著回到電腦上的 mqtt_self_test.py 按 F5。
"""

STUDENT_ID = ""    # 學號，英文字母大小寫要正確
WIFI_SSID = ""     # Wi-Fi 或熱點名稱
WIFI_PASS = ""     # Wi-Fi 或熱點密碼
MQTT_USER = ""     # 老師提供的 MQTT 帳號
MQTT_PASS = ""     # 老師提供的 MQTT 密碼

# ESP32 + MQTT 講義第 13 頁的範例主機。若老師已更新主機，請依課堂通知修改。
MQTT_BROKER = "mqtt.clearsky.idv.tw"
MQTT_PORT = 1883  # 課堂範例使用一般 MQTT，沒有啟用 TLS
