#!/usr/bin/env python3
"""從環境部環境資料開放平臺 AQX_P_432（空氣品質指標 AQI）抓全台各測站最新資料，產出 aqi.json。

金鑰只從環境變數 MOENV_API_KEY 讀取；日誌不印出含金鑰的網址。
數值照錄環境部原值（字串），查無值（欄位缺漏或空字串）記為 null。
空品區：優先取環境部測站基本資料 AQX_P_07 的 areaname；取不到時依縣市對照（見 COUNTY_ZONE），並在 zone_source 註明。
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
SITES_API = "https://data.moenv.gov.tw/api/v2/aqx_p_07"
ZONE_ORDER = ["北部", "竹苗", "中部", "雲嘉南", "高屏", "宜蘭", "花東", "其他"]
COUNTY_ZONE = {
    "基隆市": "北部", "臺北市": "北部", "新北市": "北部", "桃園市": "北部",
    "新竹市": "竹苗", "新竹縣": "竹苗", "苗栗縣": "竹苗",
    "臺中市": "中部", "彰化縣": "中部", "南投縣": "中部",
    "雲林縣": "雲嘉南", "嘉義縣": "雲嘉南", "嘉義市": "雲嘉南", "臺南市": "雲嘉南",
    "高雄市": "高屏", "屏東縣": "高屏",
    "宜蘭縣": "宜蘭",
    "花蓮縣": "花東", "臺東縣": "花東",
    "澎湖縣": "其他", "金門縣": "其他", "連江縣": "其他",  # 環境部 AQX_P_07 將離島列為「其他」
}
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


def fetch(key, api=API):
    params = {"api_key": key, "format": "JSON", "limit": "1000", "offset": "0"}
    url = api + "?" + urllib.parse.urlencode(params)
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


def short_zone(name):
    """「北部空品區」→「北部」；認不得就原樣回傳。"""
    if not name:
        return None
    n = name.replace("空品區", "").replace("空氣品質區", "").strip()
    return n or None


def site_zones(key):
    """siteid -> 空品區（AQX_P_07 areaname）。失敗回傳空 dict。"""
    try:
        recs = [{str(k).lower(): v for k, v in r.items()} for r in fetch(key, SITES_API)]
    except urllib.error.HTTPError as e:
        print(f"AQX_P_07: HTTP {e.code}; zones from county map")
        return {}
    except Exception as e:
        print(f"AQX_P_07: {type(e).__name__}; zones from county map")
        return {}
    fields = sorted({k for r in recs for k in r})
    print(f"AQX_P_07: {len(recs)} records, fields={fields}")
    out = {}
    for r in recs:
        sid, area = val(r, "siteid"), val(r, "areaname")
        if sid and area:
            out[sid] = short_zone(area)
    print(f"AQX_P_07: areaname values={sorted(set(out.values()))}")
    return out


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def zone_summary(stations):
    names = ZONE_ORDER + sorted({s["zone"] for s in stations if s["zone"] and s["zone"] not in ZONE_ORDER})
    out = []
    for z in names:
        ss = [s for s in stations if s["zone"] == z]
        if not ss:
            continue
        ok = [(num(s["aqi"]), s) for s in ss if num(s["aqi"]) is not None]
        top = max(ok, key=lambda x: x[0]) if ok else None
        out.append({
            "zone": z,
            "station_count": len(ss),
            "counties": sorted({s["county"] for s in ss if s["county"]}),
            "aqi_max": top[1]["aqi"] if top else None,
            "aqi_max_site": top[1]["sitename"] if top else None,
            "aqi_max_status": top[1]["status"] if top else None,
            "aqi_avg": round(sum(a for a, _ in ok) / len(ok)) if ok else None,
        })
    return out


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
    zones = site_zones(key)
    stations, from_map = [], 0
    for r in recs:
        s = {out: val(r, src) for out, src in EXTRA.items()}
        s.update({out: val(r, src) for out, src in FIELDS.items()})
        z = zones.get(s["siteid"])
        if not z:
            z = COUNTY_ZONE.get(s["county"])
            from_map += 1 if z else 0
        s["zone"] = z
        stations.append(s)
    unknown = sorted({s["county"] for s in stations if not s["zone"]})
    if unknown:
        print(f"WARNING: no zone for counties {unknown} (zone = null)")
    print(f"zones: {len(stations) - from_map} stations from AQX_P_07, {from_map} from county map")
    order = {z: i for i, z in enumerate(ZONE_ORDER)}
    stations.sort(key=lambda s: (order.get(s["zone"], 99), s["county"] or "", s["sitename"] or ""))
    times = sorted({s["publishtime"] for s in stations if s["publishtime"]})
    snap = {
        "generated_at": datetime.now(TPE).isoformat(timespec="seconds"),
        "source": "環境部環境資料開放平臺 AQX_P_432 空氣品質指標(AQI)",
        "note": "數值照錄環境部原值（字串）；查無值記為 null。zones 的 aqi_avg 為該區各站 AQI 算術平均（四捨五入），非環境部發布值。",
        "publishtime_latest": times[-1] if times else None,
        "count": len(stations),
        "zone_source": "AQX_P_07 areaname" if from_map == 0 else ("縣市對照" if from_map == len(stations) else "AQX_P_07 areaname，部分依縣市對照"),
        "zones": zone_summary(stations),
        "stations": stations,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"done: {len(stations)} stations, latest publishtime {snap['publishtime_latest']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
