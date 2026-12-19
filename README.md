# cems-data

台電本島 8 座電廠的 CEMS（煙道連續自動監測）最新一小時資料快照，供 iPhone widget 等輕量用途讀取。

資料由 GitHub Actions 每小時從**環境部環境資料開放平臺** [AQX_P_187 固定污染源 CEMS 1 小時紀錄值](https://data.moenv.gov.tw/dataset/detail/AQX_P_187) 抓取，整理成 [`snapshot.json`](snapshot.json) 存在 `main` 分支。

## 讀取網址

```
https://raw.githubusercontent.com/jack926509/cems-data/main/snapshot.json
```

raw.githubusercontent.com 會快取約 5 分鐘。

## iPhone widget

用 Claude App 的「Widgets」小工具讀這個網址：每 30 分鐘左右重新讀取（實際時間由 iOS 決定），顯示 SO2／NOx 佔標準比例最高的電廠與各廠排序。加入方式：主畫面長按 → 編輯 → 加入小工具 → Claude →「Widgets」，再長按 → 編輯小工具 → 選「台電 CEMS」。需要 iOS 26.4 以上和最新版 Claude App。

## 範圍

| 廠 | 管制編號 (cno) |
|---|---|
| 協和 | C1400170 |
| 林口 | F1700736 |
| 大潭 | H5307960 |
| 通霄 | K7000764 |
| 台中 | L0200473 |
| 興達 | S3200688 |
| 南部 | E5400878 |
| 大林 | E5600896 |

測項：`222` SO2、`223` NOx、`236` O2、`248` 排放流率、`259` 溫度。

## snapshot.json 格式

```jsonc
{
  "generated_at": "2026-12-19T10:52:22+08:00",   // 快照產生時間（台北）
  "source": "環境部環境資料開放平臺 AQX_P_187 ...",
  "note": "...",
  "items": { "222": "SO2", "223": "NOx", "236": "O2", "248": "排放流率", "259": "溫度" },
  "plants": [
    {
      "name": "台中",
      "cno": "L0200473",
      "data_time": "2026-12-19T07:00:00",        // 該廠最新一筆 m_time，照錄環境部原值
      "stacks": [
        {
          "polno": "P011",                        // 排放管道編號
          "items": {
            "NOx": {
              "item": "223",
              "m_value": "20.69",                 // 監測值（原始字串）
              "std": "22.00",                     // 標準值（原始字串）
              "unit": "ppm",
              "std_s": "...",
              "code2": "NA10",                    // 狀態碼
              "code2desc": "...",                 // 狀態說明
              "pct_of_std": 94.0                  // m_value / std × 100（僅 SO2、NOx）
            }
            // SO2、O2、排放流率、溫度：同樣欄位，O2 等不算 pct_of_std
          }
        }
      ]
    },
    { "name": "某廠", "cno": "...", "error": "no_data" }   // 查無資料
  ]
}
```

- 每廠只取 API 回傳中最新的一個 `m_time`，列出該小時各管道的 5 個測項；某管道沒有某測項（例如燃氣機組沒有 SO2）就不列。
- `m_value`、`std`、`unit`、`std_s`、`code2`、`code2desc` 都**照錄環境部原值**，不換算、不補值。停機或異常時可能是空字串或 0。
- `pct_of_std` 只在 `m_value` 是數字且 `std` 大於 0 時才算，否則為 `null`。
- `error`：`no_data` 表示 API 查無該廠資料；`fetch_failed` 表示當次抓取失敗（附 `detail`，例如 `HTTP 500`）。出錯的廠不會沿用舊數字，也不會補值。

## aqi.json（全台空氣品質指標）

```
https://raw.githubusercontent.com/jack926509/cems-data/main/aqi.json
```

來源：環境部環境資料開放平臺 [AQX_P_432 空氣品質指標(AQI)](https://data.moenv.gov.tw/dataset/detail/AQX_P_432)，全台各測站（目前 84 站），每小時第 37 分（UTC）更新（`.github/workflows/aqi.yml`、`scripts/fetch_aqi.py`）。

```jsonc
{
  "generated_at": "2026-12-19T11:03:37+08:00",
  "source": "環境部環境資料開放平臺 AQX_P_432 空氣品質指標(AQI)",
  "publishtime_latest": "2026/12/19 10:00:00",
  "count": 84,
  "stations": [
    {
      "siteid": "36",
      "sitename": "南投",           // 測站名
      "county": "南投縣",           // 縣市
      "aqi": "40",                  // AQI
      "status": "良好",             // 狀態
      "pollutant": null,            // 主要污染物（AQI ≤ 50 時環境部不填，記為 null）
      "pm2_5": "8",                 // API 欄位 pm2.5
      "pm10": "21",
      "o3": "6",
      "publishtime": "2026/12/19 10:00:00"   // 發布時間
    }
  ]
}
```

- 數值照錄環境部原值（字串），不換算；欄位缺漏或空字串記為 `null`。
- 依縣市、測站名排序。
- 抓取失敗時不覆寫，保留上一份 aqi.json，該次 Actions 會顯示失敗。

## 免責說明

本資料僅為環境部公開資料的轉錄與整理。`pct_of_std` 只是監測值除以標準值的算術結果；單一小時值與排放標準的比較方式（平均時段、狀態碼、校正等）依法規另有規定，**本專案不認定任何違法情事**。正式資料請以環境部公布者為準。

## 運作方式

- `scripts/fetch_cems.py`：只用 Python 標準函式庫。逐廠呼叫 `https://data.moenv.gov.tw/api/v2/aqx_p_187`，參數 `filters=cno,EQ,<管制編號>`、`limit=1000`，產出 `snapshot.json`。
- `.github/workflows/fetch.yml`：
  - 每小時第 17 分（UTC）排程執行（GitHub 排程常延遲幾分鐘到幾十分鐘）。
  - 改到 `scripts/fetch_cems.py` 或 `fetch.yml` 並推上 `main` 時也會執行；也可在 Actions 頁面手動執行（Run workflow）。
  - `snapshot.json` 有變動才 commit。
- `.github/workflows/probe.yml`：不帶金鑰的連線測試，檢查 GitHub Actions 機器能否連到環境部 API。

## API 金鑰

金鑰只放在 repo secret，不寫進程式或 commit：

Settings → Secrets and variables → Actions → Repository secrets → `MOENV_API_KEY`

金鑰可到環境部環境資料開放平臺註冊會員後申請。程式不會把含金鑰的網址印進日誌。

## 本機執行

```bash
MOENV_API_KEY=你的金鑰 python3 scripts/fetch_cems.py snapshot.json
```
