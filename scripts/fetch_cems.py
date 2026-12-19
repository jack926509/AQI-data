#!/usr/bin/env python3
"""從環境部環境資料開放平臺 AQX_P_187（CEMS 1 小時紀錄值）抓台電本島 8 廠最新一小時資料，產出 snapshot.json。

金鑰只從環境變數 MOENV_API_KEY 讀取，不寫進程式；日誌不印出含金鑰的網址。
數值照錄環境部原值，佔標準百分比僅為 m_value / std 的算術結果，不代表違法認定。
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://data.moenv.gov.tw/api/v2/aqx_p_187"
TPE = timezone(timedelta(hours=8))

PLANTS = [
    ("協和", "C1400170"),
    ("林口", "F1700736"),
    ("大潭", "H5307960"),
    ("通霄", "K7000764"),
    ("台中", "L0200473"),
    ("興達", "S3200688"),
    ("南部", "E5400878"),
    ("大林", "E5600896"),
]
ITEMS = {"222": "SO2", "223": "NOx", "236": "O2", "248": "排放流率", "259": "溫度"}
PCT_ITEMS = {"222", "223"}
KEEP = ["m_value", "std", "unit", "std_s", "code2", "code2desc"]


def fetch(key, cno):
    params = {
        "api_key": key,
        "format": "JSON",
        "limit": "1000",
        "offset": "0",
        "filters": f"cno,EQ,{cno}",
    }
    url = API + "?" + urllib.parse.urlencode(params, safe=",")
    req = urllib.request.Request(url, headers={"User-Agent": "cems-data-fetcher", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode("utf-8-sig")
    data = json.loads(body)
    if isinstance(data, dict):
        recs = data.get("records")
        if recs is None:
            raise ValueError("unexpected response keys: " + ",".join(sorted(data.keys())))
        return recs
    if isinstance(data, list):
        return data
    raise ValueError("unexpected response type")


def norm(rec):
    return {str(k).lower(): v for k, v in rec.items()}


def to_float(v):
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return None


def build_plant(name, cno, records):
    recs = [norm(r) for r in records]
    recs = [r for r in recs if str(r.get("cno", cno)).strip() == cno]
    if not recs:
        return {"name": name, "cno": cno, "error": "no_data"}
    latest = max(str(r.get("m_time", "")) for r in recs)
    if not latest:
        return {"name": name, "cno": cno, "error": "no_data"}
    stacks = {}
    for r in recs:
        if str(r.get("m_time", "")) != latest:
            continue
        item = str(r.get("item", "")).strip()
        if item not in ITEMS:
            continue
        polno = str(r.get("polno", "")).strip()
        entry = {"item": item}
        for k in KEEP:
            entry[k] = r.get(k)
        if item in PCT_ITEMS:
            mv, sd = to_float(r.get("m_value")), to_float(r.get("std"))
            entry["pct_of_std"] = round(mv / sd * 100, 1) if mv is not None and sd is not None and sd > 0 else None
        stacks.setdefault(polno, {})[ITEMS[item]] = entry
    if not stacks:
        return {"name": name, "cno": cno, "data_time": latest, "error": "no_data"}
    return {
        "name": name,
        "cno": cno,
        "data_time": latest,
        "stacks": [{"polno": p, "items": stacks[p]} for p in sorted(stacks)],
    }


def main():
    key = os.environ.get("MOENV_API_KEY", "").strip()
    if not key:
        print("MOENV_API_KEY 未設定", file=sys.stderr)
        return 2
    out_path = sys.argv[1] if len(sys.argv) > 1 else "snapshot.json"
    plants = []
    for name, cno in PLANTS:
        try:
            recs = fetch(key, cno)
            if recs:
                sample = norm(recs[0])
                times = sorted({str(norm(r).get("m_time", "")) for r in recs})
                print(f"{name} {cno}: {len(recs)} records, fields={sorted(sample.keys())}, "
                      f"m_time {times[0] if times else '-'} ~ {times[-1] if times else '-'}")
            else:
                print(f"{name} {cno}: 0 records")
            plants.append(build_plant(name, cno, recs))
        except (urllib.error.HTTPError) as e:
            print(f"{name} {cno}: HTTP {e.code}", file=sys.stderr)
            plants.append({"name": name, "cno": cno, "error": "fetch_failed", "detail": f"HTTP {e.code}"})
        except Exception as e:  # 不印網址，避免金鑰外洩
            print(f"{name} {cno}: {type(e).__name__}", file=sys.stderr)
            plants.append({"name": name, "cno": cno, "error": "fetch_failed", "detail": type(e).__name__})
    snap = {
        "generated_at": datetime.now(TPE).isoformat(timespec="seconds"),
        "source": "環境部環境資料開放平臺 AQX_P_187 固定污染源CEMS 1小時紀錄值",
        "note": "數值照錄環境部原值；pct_of_std 為 m_value/std×100 之計算結果，不代表違法認定。",
        "items": ITEMS,
        "plants": plants,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
        f.write("\n")
    ok = sum(1 for p in plants if "error" not in p)
    print(f"done: {ok}/{len(plants)} plants with data")
    return 0


if __name__ == "__main__":
    sys.exit(main())
