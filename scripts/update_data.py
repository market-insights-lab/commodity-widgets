"""Fetch free, trusted commodity prices and write docs/data.json.

Sources
- U.S. EIA daily spot prices (public domain): Brent, WTI, Henry Hub natural gas.
- World Bank Commodity Price Data, "Pink Sheet" (CC BY 4.0): monthly average prices.

Run:  python scripts/update_data.py            (writes docs/data.json)
      python scripts/update_data.py --check    (fetch and validate only)
If any source fails validation the previous data.json is kept and the script exits 1,
so a scheduled GitHub Action shows a failed run instead of publishing bad numbers.
"""
import io, json, re, sys, datetime as dt
from pathlib import Path
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "data.json"
UA = {"User-Agent": "commodity-widgets/1.0 (+data refresh)"}

EIA = [  # id, name, unit, file
    ("brent", "Brent crude", "USD/bbl", "https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls"),
    ("wti", "WTI crude", "USD/bbl", "https://www.eia.gov/dnav/pet/hist_xls/RWTCd.xls"),
    ("henryhub", "Natural gas, Henry Hub", "USD/MMBtu", "https://www.eia.gov/dnav/ng/hist_xls/RNGWHHDd.xls"),
]
EIA_PAGE = "https://www.eia.gov/dnav/pet/pet_pri_spt_s1_d.htm"

# id, name, sector, World Bank column header (start of text), unit shown
WB = [
    ("gold", "Gold", "Metals", "Gold", "USD/oz"),
    ("silver", "Silver", "Metals", "Silver", "USD/oz"),
    ("platinum", "Platinum", "Metals", "Platinum", "USD/oz"),
    ("copper", "Copper", "Metals", "Copper", "USD/t"),
    ("aluminium", "Aluminium", "Metals", "Aluminum", "USD/t"),
    ("nickel", "Nickel", "Metals", "Nickel", "USD/t"),
    ("zinc", "Zinc", "Metals", "Zinc", "USD/t"),
    ("tin", "Tin", "Metals", "Tin", "USD/t"),
    ("ironore", "Iron ore", "Metals", "Iron ore", "USD/dmtu"),
    ("eugas", "Natural gas, Europe", "Energy", "Natural gas, Europe", "USD/MMBtu"),
    ("lng", "LNG, Japan", "Energy", "Liquefied natural gas", "USD/MMBtu"),
    ("coal", "Coal, Australian", "Energy", "Coal, Australian", "USD/t"),
    ("wheat", "Wheat, US HRW", "Agriculture", "Wheat, US HRW", "USD/t"),
    ("maize", "Maize (corn)", "Agriculture", "Maize", "USD/t"),
    ("soybeans", "Soybeans", "Agriculture", "Soybeans", "USD/t"),
    ("palmoil", "Palm oil", "Agriculture", "Palm oil", "USD/t"),
    ("coffee", "Coffee, Arabica", "Agriculture", "Coffee, Arabica", "USD/kg"),
    ("cocoa", "Cocoa", "Agriculture", "Cocoa", "USD/kg"),
    ("sugar", "Sugar, world", "Agriculture", "Sugar, world", "USD/kg"),
    ("cotton", "Cotton", "Agriculture", "Cotton", "USD/kg"),
    ("rubber", "Rubber, TSR20", "Agriculture", "Rubber, TSR20", "USD/kg"),
    ("urea", "Urea", "Fertilizers", "Urea", "USD/t"),
]
WB_PAGE = "https://www.worldbank.org/en/research/commodity-markets"
WB_FALLBACK = ("https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/"
               "related/CMO-Historical-Data-Monthly.xlsx")


def get(url, timeout=90):
    r = requests.get(url, headers=UA, timeout=timeout)
    r.raise_for_status()
    return r.content


def eia_series(url, keep=260):
    df = pd.read_excel(io.BytesIO(get(url)), sheet_name="Data 1", skiprows=2)
    df = df.iloc[:, :2].dropna()
    df.columns = ["d", "p"]
    df["p"] = pd.to_numeric(df["p"], errors="coerce")
    df = df.dropna().tail(keep)
    pts = [[pd.Timestamp(d).strftime("%Y-%m-%d"), round(float(p), 4)] for d, p in zip(df["d"], df["p"])]
    if len(pts) < 30:
        raise ValueError(f"too few EIA points from {url}")
    age = (dt.date.today() - dt.date.fromisoformat(pts[-1][0])).days
    if age > 14:
        raise ValueError(f"EIA data from {url} is {age} days old")
    return pts


def wb_url():
    try:
        html = get(WB_PAGE, 60).decode("utf-8", "ignore")
        links = re.findall(r'https?://[^"\']*CMO-Historical-Data-Monthly\.xlsx', html)
        if links:
            return links[0]
    except Exception as e:  # page layout can change; fall back to last known file
        print("World Bank page lookup failed, using fallback:", e)
    return WB_FALLBACK


def wb_series(keep=36):
    url = wb_url()
    raw = pd.read_excel(io.BytesIO(get(url)), sheet_name="Monthly Prices", header=None)
    updated = str(raw.iloc[3, 0]).replace("Updated on", "").strip()
    heads = [str(h).strip() for h in raw.iloc[4].tolist()]
    body = raw.iloc[6:].copy()
    body = body[body[0].astype(str).str.match(r"^\d{4}M\d{2}$")]
    months = [f"{m[:4]}-{m[5:]}-01" for m in body[0].astype(str)]
    out = {}
    for cid, name, sector, head, unit in WB:
        col = next((i for i, h in enumerate(heads) if h.lower().startswith(head.lower())), None)
        if col is None:
            raise ValueError(f"World Bank column '{head}' not found")
        vals = pd.to_numeric(body[col], errors="coerce").tolist()
        pts = [[m, round(float(v), 4)] for m, v in zip(months, vals) if pd.notna(v)][-keep:]
        if len(pts) < 12:
            raise ValueError(f"too few World Bank points for {name}")
        out[cid] = pts
    last = dt.date.fromisoformat(months[-1])
    if (dt.date.today() - last).days > 120:
        raise ValueError(f"World Bank file looks stale (last month {months[-1]})")
    return url, updated, out


def build():
    items = []
    for cid, name, unit, url in EIA:
        items.append({"id": cid, "name": name, "sector": "Energy", "unit": unit, "freq": "daily",
                      "source": "U.S. EIA", "sourceUrl": EIA_PAGE, "licence": "Public domain",
                      "hist": eia_series(url)})
    url, updated, wb = wb_series()
    for cid, name, sector, head, unit in WB:
        items.append({"id": cid, "name": name, "sector": sector, "unit": unit, "freq": "monthly",
                      "source": "World Bank Pink Sheet", "sourceUrl": WB_PAGE, "licence": "CC BY 4.0",
                      "hist": wb[cid]})
    return {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "worldBankUpdated": updated, "worldBankFile": url, "items": items}


if __name__ == "__main__":
    try:
        data = build()
    except Exception as e:
        print("Update failed, keeping previous data:", e, file=sys.stderr)
        sys.exit(1)
    for it in data["items"]:
        print(f"{it['id']:10} {it['hist'][-1][0]}  {it['hist'][-1][1]:>10}  ({it['freq']})")
    if "--check" not in sys.argv:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        print("Wrote", OUT, f"{OUT.stat().st_size/1024:.0f} KB")
