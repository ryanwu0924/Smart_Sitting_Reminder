# 智慧久坐提醒器

115-1 基礎程式設計（一）期末專題

## 一、專題介紹

ESP32 透過超音波感測器計算連續入座時間，坐滿一小時就亮燈並發出聲響，同時透過 MQTT 將座位狀態送到電腦，讓 Python 寫入 CSV、Node-RED 更新看板。

**第一次試用**　沒有硬體時，依第 6.1 節選 `3`，用五筆範例測試 CSV 寫入。要看實機提醒，請依第 6.4 節選 `1`，連續入座約 90 秒就能看到黃燈轉為紅燈。

## 二、使用者故事

身為一名經常需要長時間使用電腦及讀書的學生，我希望系統能自動偵測我的入座時間，並在長時間未離開座位時主動提醒我起身休息，因為我經常專注於眼前的事情而忘記休息。

往後靠一下和真正起身離開，都可能讓感測器量到較遠的距離。為了分辨這兩種情形，程式必須連續量到 5 秒的遠距離才會把計時歸零。這樣就算短暫移動身體，也能保留原本的久坐時間。

| 狀態 | 測試版 | 正式版 | 燈光與聲音 |
|---|---|---|---|
| 確認入座 | 距離連續 5 秒小於 55 cm | 同測試版 | 亮綠燈，前 5 秒計入已坐時間 |
| 第一次提醒 | 坐滿 60 秒 | 坐滿 60 分鐘 | 亮黃燈，響一聲 |
| 持續提醒 | 90 秒起，每秒一次 | 90 分鐘起，每分鐘一次 | 亮紅燈，每次響三聲 |
| 確認離座 | 距離連續 5 秒大於或等於 55 cm | 同測試版 | 熄燈、靜音、計時歸零 |

已入座後，距離剛達到 55 cm 時會先顯示「確認離座中」，暫停發聲。若在 5 秒內回到範圍，程式會繼續原本的計時。測試版已完成實機整合測試，正式版的長時間提醒仍待驗證。

## 三、硬體清單與接線表

### 硬體清單

| 元件 | 規格與數量 | 用途 |
|---|---|---|
| 開發板 | ESP32-S，38 腳，1 塊 | 測距、計時、控制提醒與傳送資料 |
| 超音波感測器 | HC-SR04，1 個 | 量測感測器與上半身的距離 |
| 全彩 LED | 四腳共陰極 RGB，1 顆 | 顯示綠、黃、紅三種燈號 |
| 無源蜂鳴器 | MH-FMD，1 個 | 以聲音提醒起身 |
| 電阻 | 220 Ω 共 3 顆，10 kΩ、20 kΩ 各 1 顆 | LED 各色限流與 Echo 分壓 |
| 麵包板、杜邦線 | 全尺寸免焊麵包板 1 塊、杜邦線 1 組 | 固定元件、連接電路 |
| USB 傳輸線 | USB-A 對 Micro-USB，1 條 | 由電腦供電並連接 Thonny |

### 接線表

改線前先拔掉 USB。各元件的 GND 接在一起。**HC-SR04 的 Echo 先經過分壓，再接 GPIO27。** 可放大查看[分壓電路與接線圖](docs/wiring.png)。

| 元件 | 元件腳位 | ESP32 腳位 | 電壓 | 備註 |
|---|---|---|---|---|
| 電腦 USB | USB-A | Micro-USB | 5 V | 開發板供電 |
| HC-SR04 | VCC | 5V | 5 V | 感測器電源 |
| HC-SR04 | Trig | GPIO26 | 3.3 V | 輸出 10 微秒的觸發訊號 |
| HC-SR04 | Echo | GPIO27 | 5 V 降至約 3.33 V | Echo 經 10 kΩ 接 GPIO27，同一接點經 20 kΩ 接地 |
| HC-SR04 | GND | GND | 0 V | 共地 |
| RGB LED | R（紅） | GPIO23 | 3.3 V | 串聯 220 Ω |
| RGB LED | G（綠） | GPIO22 | 3.3 V | 串聯 220 Ω |
| RGB LED | B（藍） | GPIO21 | 3.3 V | 串聯 220 Ω |
| RGB LED | K（共陰極） | GND | 0 V | 直接接地 |
| MH-FMD | VCC | 3V3 | 3.3 V | 蜂鳴器電源 |
| MH-FMD | I/O | GPIO25 | 3.3 V | 以 1000 Hz 的 PWM 發聲，靜音時輸出高電位 |
| MH-FMD | GND | GND | 0 V | 共地 |

## 四、系統架構圖與裝置爆炸圖

![圖 4-1　ESP32 經 Wi-Fi 連到 MQTT 主機，Python 和 Node-RED 各自訂閱](docs/architecture.png)

**圖 4-1　系統與網路架構。** ESP32 負責判斷入座和控制提醒。Python 與 Node-RED 各自向 MQTT 主機訂閱同一個主題。關掉 Python 後，CSV 會停止新增資料，Node-RED 仍可接收訊息。

![圖 3-1　感測器、開發板、LED、蜂鳴器、電阻、麵包板與線材的相對位置](docs/exploded_view.png)

**圖 3-1　裝置爆炸圖。** HC-SR04 直接放在桌面，探頭朝向座位，沒有外殼。開發板、LED、蜂鳴器與電阻插在麵包板上。虛線表示裝配方向，接線請對照[硬體說明](docs/wiring.md)。

## 五、MQTT Topic 規劃表

課堂 MQTT 主機為 `mqtt.clearsky.idv.tw`，使用 TCP 連接埠 `1883`，Keep Alive 為 60 秒。把 `YOUR_ID` 換成自己的學號，三端的大小寫要一致。主題最前面沒有斜線。

| 用途 | 完整 Topic | 發布者 → 訂閱者 | 訊息欄位節錄 | QoS | Retain |
|---|---|---|---|---|---|
| 單次通訊檢查 | `YOUR_ID/aita/esp32/sitting_test` | ESP32 → 同一塊 ESP32 | `event=mqtt_test` | 0 | 關閉 |
| 測試版 | `YOUR_ID/aita/esp32/sitting_test` | ESP32 → Python、Node-RED | `mode=test` | 0 | 關閉 |
| 正式版 | `YOUR_ID/aita/esp32/sitting_data` | ESP32 → Python、Node-RED | `mode=normal` | 0 | 關閉 |

測試版實測第 26 筆的 JSON 如下。兩個版本的 `sit_seconds` 都用秒表示。

```json
{
  "event": "sitting",
  "mode": "test",
  "seq": 26,
  "distance_cm": 12.7,
  "sit_seconds": 90,
  "status": "已入座",
  "color": "red"
}
```

- **發布時機**　座位狀態或燈色改變時立即送出，保持相同狀態時約每 5 秒送一次。Python 和看板只處理 `event` 為 `sitting` 的資料。
- **QoS 0**　提醒由板子控制，看板主要顯示最新狀態，因此容許偶爾漏掉一筆。漏掉的資料不會自動補回 CSV。
- **Retain 關閉**　新訂閱者等下一筆訊息，避免把上一次使用時的燈號當成現在的狀態。

[單次通訊檢查程式](esp32/mqtt_self_test.py)只用來測試收發。實機展示時請執行第 6.4 節的久坐程式。更多範例見 [MQTT 通訊紀錄](docs/topics.md)。

## 六、安裝與執行步驟

以下使用 Windows PowerShell。下載專案並解壓縮，用 VS Code 開啟含有 `pyproject.toml` 和 `uv.lock` 的資料夾。所有電腦端指令都在這一層執行。

### 6.1　先確認電腦能寫入 CSV

安裝 [uv](https://docs.astral.sh/uv/getting-started/installation/) 後，開啟 VS Code 的終端機。專案使用 Python 3.12 以上，`uv sync` 會依鎖定檔安裝 `paho-mqtt`。

```powershell
uv sync
uv run src/main.py
```

第一次先輸入 `3`，按 Enter。看到「本次成功寫入 5 筆」和「最後一筆狀態 空位」後，打開 `data/sitting_demo.csv`。第 4 筆的距離欄應該留白，已坐時間仍是 90 秒。這五筆是範例，完成套件安裝後就能離線執行。

| 選項 | 功能 | 寫入位置 |
|---|---|---|
| `1` | 接收 ESP32 測試版 | `data/sitting_test.csv` |
| `2` | 接收 ESP32 正式版 | `data/sitting_normal.csv` |
| `3` | 離線練習，使用 5 筆範例 | `data/sitting_demo.csv` |
| `0` | 離開 | 不寫入 |

若要檢查資料轉換、版本過濾、讀取失敗和 CSV 附加寫入，可執行下列指令。測試使用暫存資料夾。

```powershell
uv run src/check_records.py
```

### 6.2　匯入 Node-RED，先用按鈕測試看板

本專案使用 Node-RED 5.0.11 和 `node-red-dashboard` 3.6.6。若已裝好，可以直接啟動。首次安裝請先準備 [Node.js](https://nodejs.org/) 22.9 以上與 npm，再依 [Windows 安裝說明](https://nodered.org/docs/getting-started/windows) 操作。

1. 另開一個終端機。若尚未安裝 Node-RED，執行 `npm.cmd install -g node-red@5.0.11`。接著執行 `node-red.cmd`，保持這個終端機開啟。若服務已在執行，直接開啟編輯器。
2. 打開 [Node-RED 編輯器](http://localhost:1880/)。若缺少看板節點，在右上角選單開啟 **Manage palette → Install**，搜尋並安裝 `node-red-dashboard`。這個套件已停止維護，匯入本專案既有的 `ui_*` 節點仍需使用它。
3. 按 **Ctrl+I**，從檔案匯入 [node-red/flow.json](node-red/flow.json)，按 **Import**，再按 **Deploy**。已有「智慧久坐提醒器」分頁時，直接開啟原分頁即可。
4. 開啟[即時看板](http://localhost:1880/ui/)。回編輯器依序按左側五個節點的小方塊，確認看板依序顯示綠燈、黃燈、紅燈、讀取失敗、空位。

匯入的流程預設關閉 MQTT 自動連線。離線按鈕只會改變看板畫面，電腦端的 CSV 和 ESP32 燈號不會跟著變化。

### 6.3　準備 ESP32 與私人設定

1. 依第三節接線，再用 USB 傳輸線接上電腦。在 [Thonny](https://thonny.org/) 選擇 **MicroPython (ESP32)** 和對應的連接埠。新板子需先安裝 [ESP32 版 MicroPython](https://docs.micropython.org/en/latest/esp32/tutorial/intro.html)。
2. 在 Thonny 的 Shell 輸入 `from umqtt.simple import MQTTClient`。沒有出現錯誤就能繼續。若缺少套件，先關閉 Thonny、只接這一塊板子，在 PowerShell 執行 `uvx mpremote mip install umqtt.simple`，再開啟 Thonny 重試。
3. 用 Thonny 開啟 [esp32/wifi_config.example.py](esp32/wifi_config.example.py)。選擇「檔案 → 另存新檔 → MicroPython 裝置」，在**板子的根目錄**存成 `wifi_config.py`。
4. 只編輯板子上的副本，填入學號 `STUDENT_ID`、Wi-Fi 名稱 `WIFI_SSID`、Wi-Fi 密碼 `WIFI_PASS`、課堂帳號 `MQTT_USER` 和課堂密碼 `MQTT_PASS`。學號欄只填學號，存檔後先不要啟動板子程式。

課堂連線使用 TCP 1883，未啟用 TLS。請使用課堂專用帳密，保留公開範本的空白欄位。上傳 GitHub 或打包繳交時，排除私人設定、登入畫面和個人 CSV。

### 6.4　先訂閱，再開始量測

| 對照項目 | 測試版 | 正式版 |
|---|---|---|
| Python 選項 | `1` | `2` |
| Node-RED 主題尾段 | `sitting_test` | `sitting_data` |
| 在 Thonny 執行 | [sitting_mqtt_test.py](esp32/sitting_mqtt_test.py) | [sitting_mqtt_normal.py](esp32/sitting_mqtt_normal.py) |

1. **Node-RED**　雙擊「接收 ESP32」，把 Topic 中的 `YOUR_ID` 換成自己的學號。第一次使用測試版，保留結尾 `sitting_test`。
2. 按 Server 旁的鉛筆，在 **Connection** 勾選 **Connect automatically**，Client ID 留空，避免與 ESP32 重複。在 **Security** 填入課堂 MQTT 帳密，依序按 **Update → Done → Deploy**。確認「接收 ESP32」下方顯示 `connected`。
3. **Python**　在專案根目錄的終端機再執行 `uv run src/main.py`，輸入 `1`，依序輸入同一個學號及課堂 MQTT 帳密。看到「已訂閱」後再啟動 ESP32。
4. **ESP32**　在 Thonny 開啟電腦上的測試版程式，按 **F5**。先讓座位保持空位，再讓上半身距離探頭約 30～40 cm，維持到看板顯示紅燈。離開感測範圍至少 5 秒，確認回到空位。
5. **核對與停止**　看板來源應為「ESP32 測試版」。在同一輪測試找相同的 `seq`，比較 Thonny、看板和 CSV。測完分別在 Thonny 和 Python 終端機按 **Ctrl+C**，最後再停止 Node-RED。

切換正式版時，表中的三項都要一起改，修改 Node-RED 主題後要重新部署。正式版的 `sit_seconds` 到達 3600 和 5400 時，分別對應黃燈與紅燈。

**想從程式追一筆資料**　先看 [ESP32 測試版](esp32/sitting_mqtt_test.py) 的 `main()` 如何呼叫 `get_distance()`、`update_seat()` 和 `get_reminder()`，再看 `send_if_needed()` 如何發布訊息。電腦端由 [main.py](src/main.py) 的 `on_message()` 收件，再交給 [storage.py](src/storage.py) 的 `make_record()` 檢查和 `save_record()` 寫檔。

### 6.5　實機驗證

2026 年 12 月 20 日的整合測試共寫入 29 筆，以下節錄同一輪資料。第 28 筆距離已超過 55 cm，程式還在確認離座。第 29 筆才歸零。

| 序號 | 距離 | 已坐時間 | 座位狀態 | 燈號 |
|---:|---:|---:|---|---|
| 2 | 21.8 cm | 5 秒 | 已入座 | 綠燈 |
| 5 | 無有效讀值 | 12 秒 | 讀取失敗 | 熄燈 |
| 20 | 12.4 cm | 60 秒 | 已入座 | 黃燈 |
| 26 | 12.7 cm | 90 秒 | 已入座 | 紅燈 |
| 28 | 55.6 cm | 98 秒 | 確認離座中 | 紅燈 |
| 29 | 170.9 cm | 0 秒 | 空位 | 熄燈 |

每次重跑板子程式，序號都會從 1 開始，CSV 則接續寫入。比對時要選擇同一輪，並用 `sit_seconds` 判斷已坐多久。狀態改變時可能一秒內收到多筆，不能用筆數換算秒數。

詳細紀錄見[硬體與蜂鳴器測試](docs/hardware_results.md)、[電腦端接收紀錄](docs/pc_receiver.md)和 [Node-RED 整合測試](docs/node_red.md)。

## 七、已知問題與未來工作

| 情況 | 目前怎麼處理 | 下一步 |
|---|---|---|
| 身體移動時，距離在 55 cm 附近變動 | 入座與離座都要連續確認 5 秒 | 比較不同坐姿和擺放高度，調整門檻 |
| 感測器讀取失敗 | 保留已坐時間，暫停計時、熄燈並靜音。JSON 距離填 `null`，CSV 距離留白 | 比較不同角度下的讀取失敗次數 |
| Wi-Fi 或 MQTT 主機連不上 | ESP32 保留本機提醒，約隔 15 秒再試。重連後只送最新狀態 | 實測關閉熱點再恢復的過程，記錄重連時間 |
| 看板連續 15 秒收不到資料 | 提示並保留上筆讀值，無法單憑提示判斷中斷原因 | 增加 MQTT 遺囑訊息，協助分辨裝置是否離線 |
| 正式版尚未完整跑過 90 分鐘 | 先用測試版驗證燈號、響聲與離座歸零 | 使用正式版記錄滿 60、90 分鐘及後續每分鐘的提醒 |

### 初次連線失敗時的遞迴重試

電腦端的 [connect_broker()](src/main.py) 用遞迴處理初次連線失敗。每次都做相同的連線動作，只有嘗試次數不同。第一次失敗等 2 秒，第二次等 4 秒，成功送出連線要求或第 3 次仍失敗就停止遞迴。這和 ESP32 約每 15 秒重試的規則分開運作。

## 八、參考資料與 AI 使用聲明

### 參考資料

- 課程講義《基礎程式設計（一）》、ESP32 MicroPython、MQTT 與 Node-RED，及期末專題規格《Final_project.pdf》。
- [uv 安裝方式](https://docs.astral.sh/uv/getting-started/installation/)與 [MicroPython 套件管理](https://docs.micropython.org/en/latest/reference/packages.html)。
- [Node-RED 的 Windows 安裝步驟](https://nodered.org/docs/getting-started/windows)與 [node-red-dashboard 節點說明](https://flows.nodered.org/node/node-red-dashboard)。

### AI 使用聲明

我使用 ChatGPT（Codex）協助規劃程式流程、撰寫與修改 MicroPython 和 Python 程式、排查 MQTT 連線問題、設計 Node-RED 流程，以及整理圖表和文件。

我決定提醒時間和裝置擺放方式，實際接線、操作板子並測試 LED 和蜂鳴器。我也測試了兩條 MQTT 主題，採用能收到相同內容的主題，再用 Thonny、電腦端紀錄和 Node-RED 看板比對資料。正式版長時間提醒與關閉熱點後的自動重連仍待實測。
