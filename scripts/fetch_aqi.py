#!/usr/bin/env python3
"""從環境部環境資料開放平臺 AQX_P_432（空氣品質指標 AQI）抓全台各測站最新資料，產出 aqi.json。

金鑰只從環境變數 MOENV_API_KEY 讀取；日誌不印出含金鑰的網址。
數值照錄環境部原值（字串），查無值（欄位缺漏或空字串）記為 null。
抓取失敗時不寫檔、以非 0 結束，保留上一份 aqi.json。
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://data.moenv.gov.tw/api/v2/aqx_p_432"
TPE = timezone(timedelta(hours=8))
# 輸出欄位 <- API 欄位（小寫比對）
FIELDS = {
    "sitename": "sitename",
    "county": "county",
    "aqi": "aqi",
    "status": "status",
    "pollutant": "pollutant",
    "pm2_5": "pm2.5",
    "pm10": "pm10",
    "o3": "o3",
    "publishtime": "publishtime",
}
EXTRA = {"siteid": "siteid"}


def fetch(key):
    params = {"api_key": key, "format": "JSON", "limit": "1000", "offset": "0"}
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "cems-data-fetcher", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode("utf-8-sig")
    data = json.loads(body)
    if isinstance(data, dict) and isinstance(data.get("records"), list):
        return data["records"]
    if isinstance(data, list):
        return data
    keys = ",".join(sorted(data.keys())) if isinstance(data, dict) else type(data).__name__
    raise ValueError("unexpected response: " + keys)


def val(rec, key):
    v = rec.get(key)
    if v is None:
        return None
    v = str(v).strip()
    return v if v != "" else None


def main():
    key = os.environ.get("MOENV_API_KEY", "").strip()
    if not key:
        print("MOENV_API_KEY 未設定", file=sys.stderr)
        return 2
    out_path = sys.argv[1] if len(sys.argv) > 1 else "aqi.json"
    try:
        records = fetch(key)
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code}", file=sys.stderr)
        return 1
    except Exception as e:  # 不印網址，避免金鑰外洩
        print(type(e).__name__, file=sys.stderr)
        return 1
    recs = [{str(k).lower(): v for k, v in r.items()} for r in records]
    if not recs:
        print("0 records; aqi.json not written", file=sys.stderr)
        return 1
    fields = sorted({k for r in recs for k in r})
    print(f"{len(recs)} records, fields={fields}")
    missing = [src for src in list(FIELDS.values()) + list(EXTRA.values()) if src not in fields]
    if missing:
        print(f"WARNING: fields not in API response (output as null): {missing}")
    stations = []
    for r in recs:
        s = {out: val(r, src) for out, src in EXTRA.items()}
        s.update({out: val(r, src) for out, src in FIELDS.items()})
        stations.append(s)
    stations.sort(key=lambda s: (s["county"] or "", s["sitename"] or ""))
    times = sorted({s["publishtime"] for s in stations if s["publishtime"]})
    snap = {
        "generated_at": datetime.now(TPE).isoformat(timespec="seconds"),
        "source": "環境部環境資料開放平臺 AQX_P_432 空氣品質指標(AQI)",
        "note": "數值照錄環境部原值（字串）；查無值記為 null。",
        "publishtime_latest": times[-1] if times else None,
        "count": len(stations),
        "stations": stations,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"done: {len(stations)} stations, latest publishtime {snap['publishtime_latest']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
