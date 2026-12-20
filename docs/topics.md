# 智慧久坐提醒器｜MQTT 主題與實測紀錄

## 從 MQTT Explorer 確認 ESP32 的訊息

測試時執行 `esp32/sitting_mqtt_test.py`。每當座位狀態或燈色改變，ESP32 會主動送出一筆 JSON。狀態穩定時約每 5 秒更新一次。

1. 用原本已連線成功的 ESP32，沿用板子根目錄的 `wifi_config.py`。在 Thonny 選 MicroPython (ESP32)，開啟電腦上的 `esp32/sitting_mqtt_test.py`，按 F5。不用把測試程式存成板子上的 `main.py`。
2. 在 MQTT Explorer 展開自己的學號 → `aita` → `esp32` → `sitting_test`。如果需設定訂閱，只填自己的完整主題。ESP32 以學號當 Client ID，MQTT Explorer 保留自己不同的 Client ID。
3. 先保持空位，再讓上半身與感測器的距離連續 5 秒小於 55 公分。確認 JSON 的 `event` 是 `sitting`，`status` 變成「已入座」，`color` 是 `green`。比對 Thonny 和 MQTT Explorer 中同一個 `seq` 的距離與秒數。
4. 離開感測範圍至少 5 秒。若量到有效的遠距離，應看見 `status` 回到「空位」、`sit_seconds` 歸零、`color` 變成 `off`。按 Ctrl+C 停止。
5. 截圖只保留自己的資料，遮住其他同學的學號和帳密。公開專案只放空白範本 `wifi_config.example.py`，不放私人設定檔。

若畫面仍只有 `test_id`，那是先前的單次測試。確認 Thonny 正在跑整合版，等下一筆 `seq` 更新。若編號沒有增加，先看 Thonny 是否印出「已連線」及「已送出」，再核對主題、伺服器及訂閱設定。

## 表 1　Topic 規劃

Broker 沿用課堂的 `mqtt.clearsky.idv.tw`，連接埠 1883，Keep Alive 為 60 秒。下表的 `<學號>` 由 ESP32 從設定檔讀取，電腦端則在啟動時輸入。不同版本擇一執行。

| 完整 Topic | 發布者 | 訂閱者 | 訊息範例 | QoS | Retain |
|---|---|---|---|---|---|
| `<學號>/aita/esp32/sitting_test` | ESP32 單次收發測試 | 同一塊 ESP32、MQTT Explorer | `{"event":"mqtt_test","test_id":12345}` | 0 | 否 |
| `<學號>/aita/esp32/sitting_test` | ESP32 久坐測試版 | MQTT Explorer、電腦端 Python、Node-RED | `{"event":"sitting","mode":"test","seq":5,"distance_cm":44.5,"sit_seconds":5,"status":"已入座","color":"green"}` | 0 | 否 |
| `<學號>/aita/esp32/sitting_data` | ESP32 久坐正式版 | 規劃使用 MQTT Explorer、電腦端 Python 與 Node-RED，待實測 | `{"event":"sitting","mode":"normal","seq":8,"distance_cm":35.6,"sit_seconds":3600,"status":"已入座","color":"yellow"}` | 0 | 否 |

- **主題選擇**　測試版沿用實測成功的 B 主題。電腦端與 Node-RED 只處理 `event` 等於 `sitting` 的資料，避免把單次連線測試寫入紀錄。正式版使用另一個主題，避免測試秒數混入正式紀錄。正式主題仍待實機確認。
- **QoS 0**　座位狀態會定期更新，偶爾漏一筆可等下一筆。燈號與蜂鳴器直接由 ESP32 控制。Thonny 的「已送出」只記錄本機發布動作，另一端收到的編號才是接收證據。
- **Retain 關閉**　避免新訂閱者把過去的座位狀態誤認成現況。新開啟的訂閱端等下一筆更新即可。MQTT Explorer 可能仍顯示自己上一次收到的資料，應核對序號是否在變動。
- **隱私**　只上傳表中欄位。此課堂連線沒有開啟 TLS。使用課程專用帳密，避免在內容加入姓名、密碼或其他個資。

## 如何讀懂程式

以下行號對應測試版。先讀第 379 行的 `main()`，再找到第 452 行呼叫的 `send_if_needed()`。

| 位置 | 作用 |
|---|---|
| 第 26～29 行 | 設定版本、主題尾段、上傳與重試間隔。 |
| 第 219 行 `make_data()` | 把已經量到的距離、已坐秒數、座位狀態和燈色放進字典。 |
| 第 244 行 `new_link()` | 讀取板子上的設定。把連線紀錄和座位計時分開。 |
| 第 298 行 `connect_mqtt()` | 先檢查 Wi-Fi，再連接 Broker。 |
| 第 333 行 `send_if_needed()` | 第一次傳送、距離上次已過 5 秒、座位狀態改變或燈色改變，符合其中一項就送出。 |
| 第 363 行 `client.publish()` | 將 JSON 文字轉成位元組，發布到自己的主題。 |

`seq` 從 1 開始，每次程式重跑就重新計數。兩版的 `sit_seconds` 都是實際秒數。測試版在 60 秒亮黃燈響 1 聲，90 秒起亮紅燈並每秒響 3 聲。正式版在 60 分鐘亮黃燈響 1 聲，90 分鐘起亮紅燈並每分鐘響 3 聲。兩版的入座與離座確認都需要連續 5 秒。

## 例外處理

- Wi-Fi 中斷時，保留本機計時與提醒，間隔約 15 秒重試。連線恢復後只送最新狀態，不補傳漏掉的歷史紀錄。
- Broker 連不上或發布出錯時，先釋放連線，約 15 秒後重試。網路呼叫是同步的，重新連線時可能短暫延後下一次測距。
- 設定檔或套件缺失時，保留本機提醒。修正設定或安裝套件後按 F5 重跑。
- 測距失敗時，距離欄位傳送 JSON 的 `null`，狀態顯示「讀取失敗」。保留已坐時間，暫停計時、熄燈並靜音。

## 表 2　實機驗證紀錄

| 編號 | 輸入／情境 | 預期輸出 | 實際輸出 | 結果 |
|---|---|---|---|---|
| M1 | 使用課堂主機，以 Keep Alive 60 秒連線 | Thonny 顯示 MQTT 已連線 | 畫面顯示 Wi-Fi 及 MQTT 都已連線 | 通過 |
| M2 | 主題 A，`course/115-1/<學號>/sitting/test` | 收到相同測試訊息 | A=EMPTY，這次等待期間沒有收到訊息，原因未確認 | 本次未通過 |
| M3 | 主題 B，`<學號>/aita/esp32/sitting_test` | 收到相同測試訊息 | B=PASS，收發程式比對成功。MQTT Explorer 在本人學號下顯示 1 個主題、1 筆訊息 | 通過 |
| M4 | 測試版入座滿 5 秒，查看 MQTT Explorer | 同一主題出現更新的序號、距離與秒數，入座後顯示 green | Explorer 截圖可見序號 50、確認入座中、0 秒。另一次電腦端實測有收到 green | Explorer 待補綠燈畫面 |
| M5 | 測試版連續入座達 60 秒和 90 秒，再離開至少 5 秒 | 依序收到 yellow、red、off，離座後秒數歸零 | 補測第 20 筆為 60 秒 yellow，第 26 筆為 90 秒 red，第 29 筆為 0 秒 off。Dashboard 顯示空位 | 實機通過 |
| M6 | 運作中關閉熱點，稍後恢復 | 本機繼續提醒，重新連線後上傳目前狀態 | 尚未記錄 | 待實測 |
| M7 | 執行正式版，訂閱 `sitting_data` | 收到 `mode` 為 `normal` 的資料 | 目前只有測試版的實機紀錄 | 待實測 |
| M8 | 電腦先訂閱 `sitting_test`，再執行 ESP32 測試版 | 電腦接收並存下入座、離座資料 | 收到序號 1～28。第 5 筆為 44.5 公分、已入座、5 秒、green。第 28 筆為 271.8 公分、空位、0 秒、off | 通過 |
| M9 | 讀取失敗後恢復 | 電腦保留已坐秒數，仍能接收下一筆 | 第 12 筆距離留空、7 秒、off。第 13 筆恢復為 55.7 公分、7 秒、green | 通過 |

M5 對應 29 筆的[Node-RED 實機補測](node_red.md)。M1～M3 來自 A/B 主題測試。M4 與 M8 使用不同輪次的截圖，重啟 ESP32 程式後序號會從 1 開始。M8、M9 的詳細資料見[電腦接收與 CSV 實測紀錄](pc_receiver.md)。

[硬體整合實測紀錄](hardware_results.md) 收錄了先前的黃燈、紅燈與蜂鳴器測試。停止程式後看到的 15 秒提示只能確認看板沒有收到新資料。關閉熱點後的自動重連（M6）與正式版（M7）仍待實機驗證。

課堂對照採用《Final_project.pdf》第 3 頁 Q4、Q5 的網路與測試表、第 4 頁 MQTT 發布及訂閱、第 5 頁設定檔規範。連線參考《ESP32 + MQTT + Raspberry + Node Red》第 13～15 頁。
