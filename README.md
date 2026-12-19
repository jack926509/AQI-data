# AQI-data

全台空氣品質指標（AQI）各測站最新資料，供 iPhone widget 等輕量用途讀取。

資料由 GitHub Actions 每小時從**環境部環境資料開放平臺** [AQX_P_432 空氣品質指標(AQI)](https://data.moenv.gov.tw/dataset/detail/AQX_P_432) 抓取，整理成 [`aqi.json`](aqi.json) 存在 `main` 分支。

> 本 repo 原名 `cems-data`，早期也抓 CEMS（AQX_P_187）資料，已於 2026-12-19 移除並改名；舊的 `snapshot.json` 只留在 git 歷史中。GitHub 目前會把舊名稱轉到新名稱，但請改用下方新網址。

## 讀取網址

```
https://raw.githubusercontent.com/jack926509/AQI-data/main/aqi.json
```

raw.githubusercontent.com 會快取約 5 分鐘。

## aqi.json 格式

```jsonc
{
  "generated_at": "2026-12-19T11:03:37+08:00",   // 本檔產生時間（台北）
  "source": "環境部環境資料開放平臺 AQX_P_432 空氣品質指標(AQI)",
  "note": "數值照錄環境部原值（字串）；查無值記為 null。",
  "publishtime_latest": "2026/12/19 10:00:00",   // 各站 publishtime 中最新的一個
  "count": 84,                                   // 測站數
  "zone_source": "AQX_P_07 areaname，部分依縣市對照",
  "zones": [                                     // 空品區摘要，依北到南排列
    {
      "zone": "高屏",                // 空品區
      "station_count": 17,
      "counties": ["屏東縣", "高雄市"],
      "aqi_max": "69",               // 區內最高 AQI（原值）
      "aqi_max_site": "屏東（琉球）",
      "aqi_max_status": "普通",
      "aqi_avg": 61                  // 區內各站 AQI 算術平均（四捨五入，自行計算）
    }
  ],
  "stations": [
    {
      "siteid": "36",
      "zone": "中部",               // 空品區
      "sitename": "南投",           // 測站名
      "county": "南投縣",           // 縣市
      "aqi": "40",                  // AQI
      "status": "良好",             // 狀態
      "pollutant": null,            // 主要污染物（AQI ≤ 50 時環境部不填，記為 null）
      "pm2_5": "8",                 // PM2.5，對應 API 欄位 pm2.5
      "pm10": "21",                 // PM10
      "o3": "6",                    // O3
      "publishtime": "2026/12/19 10:00:00"   // 發布時間
    }
  ]
}
```

- 數值照錄環境部原值（字串），不換算、不補值；欄位缺漏或空字串記為 `null`。
- 測站依空品區（北部、竹苗、中部、雲嘉南、高屏、宜蘭、花東、其他）、縣市、測站名排序。
- 空品區取自環境部測站基本資料 [AQX_P_07](https://data.moenv.gov.tw/dataset/detail/AQX_P_07) 的 `areaname`（離島金門、馬祖、澎湖在該資料集列為「其他」）。AQX_P_07 沒列到的測站，依縣市對照補上（對照表在 `scripts/fetch_aqi.py` 的 `COUNTY_ZONE`，與 AQX_P_07 的劃分一致）；`zone_source` 會註明是否有用到對照。
- `aqi_avg` 是自行計算的平均，不是環境部發布的數值；`aqi_max` 等其他欄位照錄原值。
- 抓取失敗時不覆寫，保留上一份 `aqi.json`，該次 Actions 會顯示失敗。

## 運作方式

- `scripts/fetch_aqi.py`：只用 Python 標準函式庫。呼叫 `https://data.moenv.gov.tw/api/v2/aqx_p_432`（`limit=1000`，一次取回全部測站）與 `aqx_p_07`（測站所屬空品區），產出 `aqi.json`。AQX_P_07 讀取失敗時，空品區全部改依縣市對照。日誌會列出 API 回傳的欄位名稱；若缺少預期欄位會印出 WARNING，該欄位輸出 `null`。
- `.github/workflows/aqi.yml`：
  - 每小時第 37 分（UTC）排程執行（GitHub 排程常延遲幾分鐘到幾十分鐘）。
  - 改到 `scripts/fetch_aqi.py` 或 `aqi.yml` 並推上 `main` 時也會執行；也可在 Actions 頁面手動執行（Run workflow）。
  - `aqi.json` 有變動才 commit。
- `.github/workflows/probe.yml`：不帶金鑰的連線測試，檢查 GitHub Actions 機器能否連到環境部 API（只在改到這個檔案或手動執行時跑）。

## API 金鑰

金鑰只放在 repo secret，不寫進程式或 commit：

Settings → Secrets and variables → Actions → Repository secrets → `MOENV_API_KEY`

金鑰可到環境部環境資料開放平臺註冊會員後申請。程式不會把含金鑰的網址印進日誌。

## 本機執行

```bash
MOENV_API_KEY=你的金鑰 python3 scripts/fetch_aqi.py aqi.json
```

## 說明

本資料僅為環境部公開資料的轉錄與整理，正式資料請以環境部公布者為準。
