import json
import os
import re
import socket
import ssl
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8765"))
DATA_DIR = os.environ.get("DATA_DIR", "data")
SNAPSHOT_FILE = os.path.join(DATA_DIR, "market_snapshot.json")

STOCK_TTL_SEC = 25
MACRO_TTL_SEC = 30
META_TTL_SEC = 900
NEWS_TTL_SEC = 300

_LOCK = threading.Lock()
_STOCK_CACHE = {}
_NEWS_CACHE = {}
_MACRO_CACHE = {"ts": 0.0, "payload": None}
_MARKET_META = {
    "ts": 0.0,
    "names": {},
    "val": {},
    "inst": {},
    "inst_date": "",
    "inst_loaded": False,
}


def get_lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def load_snapshot():
    if not os.path.exists(SNAPSHOT_FILE):
        return
    try:
        with open(SNAPSHOT_FILE, "r", encoding="utf-8") as f:
            snap = json.load(f)
        with _LOCK:
            if isinstance(snap.get("meta"), dict):
                m = snap["meta"]
                _MARKET_META["names"] = m.get("names") or {}
                _MARKET_META["val"] = m.get("val") or {}
                _MARKET_META["inst"] = m.get("inst") or {}
                _MARKET_META["inst_date"] = m.get("inst_date") or ""
                _MARKET_META["inst_loaded"] = bool(m.get("inst_loaded"))
            if isinstance(snap.get("stocks"), dict):
                now = time.time()
                for k, v in snap["stocks"].items():
                    if isinstance(v, dict) and v.get("ok"):
                        _STOCK_CACHE[k] = {"ts": now - 10, "payload": v}
    except Exception:
        pass


def save_snapshot():
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with _LOCK:
            stocks_dump = {k: v["payload"] for k, v in list(_STOCK_CACHE.items())[-100:] if v.get("payload", {}).get("ok")}
            meta_dump = {
                "names": dict(list(_MARKET_META["names"].items())[:4000]),
                "val": dict(list(_MARKET_META["val"].items())[:4000]),
                "inst": dict(list(_MARKET_META["inst"].items())[:4000]),
                "inst_date": _MARKET_META["inst_date"],
                "inst_loaded": _MARKET_META["inst_loaded"],
            }
        tmp_path = SNAPSHOT_FILE + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump({"savedAt": datetime.now().isoformat(), "meta": meta_dump, "stocks": stocks_dump}, f, ensure_ascii=False)
        os.replace(tmp_path, SNAPSHOT_FILE)
    except Exception:
        pass


def fetch_text(url: str, timeout: float = 9.0):
    ctx = ssl.create_default_context()
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "application/json, application/xml, text/xml, text/plain, */*",
            "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_json(url: str, timeout: float = 9.0):
    raw = fetch_text(url, timeout=timeout).strip()
    if not raw:
        raise ValueError("Empty response")
    return json.loads(raw)


def to_float(val, default=None):
    if val is None:
        return default
    s = str(val).replace(",", "").replace("%", "").replace("+", "").strip()
    if s in ("", "-", "--", "N/A", "null", "None"):
        return default
    try:
        return float(s)
    except ValueError:
        return default


def pick_num(row: dict, keys, default=None):
    for k in keys:
        if k in row and row[k] is not None:
            v = to_float(row[k], None)
            if v is not None:
                return v
    for rk, rv in row.items():
        lk = str(rk).lower()
        for kw in keys:
            if str(kw).lower() in lk:
                v = to_float(rv, None)
                if v is not None:
                    return v
    return default


def fetch_first_available(urls, timeout: float = 9.0):
    for u in urls:
        for _ in range(2):
            try:
                data = fetch_json(u, timeout=timeout)
                if isinstance(data, list) and len(data) > 0:
                    return data
                if isinstance(data, dict):
                    if isinstance(data.get("fields"), list) and isinstance(data.get("data"), list) and len(data["data"]) > 0:
                        return data
                    if isinstance(data.get("data"), list) and len(data["data"]) > 0:
                        return data["data"]
            except Exception:
                time.sleep(0.35)
                continue
    return None


def parse_twse_rwd_t86(payload: dict):
    fields = payload.get("fields") or []
    rows = payload.get("data") or []
    date_str = str(payload.get("date") or "").strip()
    parsed = {}
    for r in rows:
        if not isinstance(r, list) or len(r) < len(fields):
            continue
        rec = {str(fields[i]).strip(): r[i] for i in range(len(fields))}
        code = str(rec.get("證券代號") or "").strip()
        if not code:
            continue

        f_net = pick_num(rec, ["外陸資買賣超股數(不含外資自營商)"], None)
        if f_net is None:
            f_buy = pick_num(rec, ["外陸資買進股數(不含外資自營商)"], 0.0)
            f_sell = pick_num(rec, ["外陸資賣出股數(不含外資自營商)"], 0.0)
            f_net = f_buy - f_sell

        fd_net = pick_num(rec, ["外資自營商買賣超股數"], None)
        if fd_net is None:
            fd_buy = pick_num(rec, ["外資自營商買進股數"], 0.0)
            fd_sell = pick_num(rec, ["外資自營商賣出股數"], 0.0)
            fd_net = fd_buy - fd_sell

        t_net = pick_num(rec, ["投信買賣超股數"], None)
        if t_net is None:
            t_buy = pick_num(rec, ["投信買進股數"], 0.0)
            t_sell = pick_num(rec, ["投信賣出股數"], 0.0)
            t_net = t_buy - t_sell

        d_net = pick_num(rec, ["自營商買賣超股數"], None)
        if d_net is None:
            ds_net = pick_num(rec, ["自營商買賣超股數(自行買賣)"], 0.0)
            dh_net = pick_num(rec, ["自營商買賣超股數(避險)"], 0.0)
            if ds_net != 0.0 or dh_net != 0.0:
                d_net = ds_net + dh_net
            else:
                d_buy = pick_num(rec, ["自營商買進股數"], 0.0)
                d_sell = pick_num(rec, ["自營商賣出股數"], 0.0)
                d_net = d_buy - d_sell

        tot_net = pick_num(rec, ["三大法人買賣超股數"], None)
        if tot_net is None:
            tot_net = f_net + fd_net + t_net + d_net

        parsed[code] = {
            "foreignLots": int(round((f_net + fd_net) / 1000.0)),
            "trustLots": int(round(t_net / 1000.0)),
            "dealerLots": int(round(d_net / 1000.0)),
            "totalLots": int(round(tot_net / 1000.0)),
            "tradeDate": date_str,
            "source": f"TWSE T86 三大法人日報 ({date_str or '最新'})",
        }
    return parsed, date_str


def refresh_market_meta(force: bool = False):
    now = time.time()
    with _LOCK:
        has_names = bool(_MARKET_META["names"])
        has_inst = bool(_MARKET_META["inst_loaded"]) and len(_MARKET_META["inst"]) > 50
        age = now - _MARKET_META["ts"]
    if not force and has_names and has_inst and age < META_TTL_SEC:
        return

    names = dict(_MARKET_META["names"])
    val_map = dict(_MARKET_META["val"])
    inst_map = dict(_MARKET_META["inst"])
    inst_date = _MARKET_META["inst_date"]
    inst_loaded = has_inst

    twse_day_rows = fetch_first_available(["https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"])
    if isinstance(twse_day_rows, list):
        for r in twse_day_rows:
            c = str(r.get("Code") or r.get("證券代號") or "").strip()
            n = str(r.get("Name") or r.get("證券名稱") or "").strip()
            if c and n:
                names[c] = n

    tpex_quote_rows = fetch_first_available(["https://www.tpex.org.tw/openapi/v1/tpex_mainboard_quotes"])
    if isinstance(tpex_quote_rows, list):
        for r in tpex_quote_rows:
            c = str(r.get("SecuritiesCompanyCode") or r.get("代號") or "").strip()
            n = str(r.get("CompanyName") or r.get("名稱") or "").strip()
            if c and n:
                names[c] = n

    twse_val_rows = fetch_first_available(["https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL"])
    if isinstance(twse_val_rows, list):
        for r in twse_val_rows:
            c = str(r.get("Code") or r.get("證券代號") or "").strip()
            if c:
                val_map[c] = {
                    "pe": to_float(r.get("PEratio") or r.get("本益比")),
                    "pb": to_float(r.get("PBratio") or r.get("股價淨值比")),
                    "yield": to_float(r.get("DividendYield") or r.get("殖利率(%)")),
                    "source": "TWSE 公開財報估值",
                }

    tpex_val_rows = fetch_first_available(["https://www.tpex.org.tw/openapi/v1/tpex_mainboard_peratio_analysis"])
    if isinstance(tpex_val_rows, list):
        for r in tpex_val_rows:
            c = str(r.get("SecuritiesCompanyCode") or r.get("代號") or "").strip()
            if c:
                val_map[c] = {
                    "pe": to_float(r.get("PriceEarningRatio") or r.get("本益比")),
                    "pb": to_float(r.get("PriceBookRatio") or r.get("股價淨值比")),
                    "yield": to_float(r.get("YieldRatio") or r.get("殖利率(%)")),
                    "source": "TPEx 公開財報估值",
                }

    twse_rwd_payload = fetch_first_available([
        "https://www.twse.com.tw/rwd/zh/fund/T86?response=json&selectType=ALLBUT0999",
    ])
    if isinstance(twse_rwd_payload, dict) and isinstance(twse_rwd_payload.get("data"), list):
        parsed_twse, d_str = parse_twse_rwd_t86(twse_rwd_payload)
        if parsed_twse:
            inst_map.update(parsed_twse)
            if d_str:
                inst_date = d_str
            inst_loaded = True
    else:
        twse_inst_rows = fetch_first_available(["https://openapi.twse.com.tw/v1/fund/T86_ALL"])
        if isinstance(twse_inst_rows, list):
            for r in twse_inst_rows:
                c = str(r.get("Code") or r.get("證券代號") or "").strip()
                if not c:
                    continue
                f_net = pick_num(r, [
                    "ForeignInvestorsIncludeMainlandAreaInvestorsNetBuySell",
                    "ForeignInvestorsNetBuySell",
                    "外陸資買賣超股數(不含外資自營商)",
                    "外資買賣超股數",
                ], 0.0)
                t_net = pick_num(r, ["SecuritiesInvestmentTrustCompaniesNetBuySell", "投信買賣超股數"], 0.0)
                d_net = pick_num(r, ["DealersNetBuySell", "自營商買賣超股數"], 0.0)
                tot_net = pick_num(r, ["TotalNetBuySell", "三大法人買賣超股數"], f_net + t_net + d_net)
                inst_map[c] = {
                    "foreignLots": int(round(f_net / 1000.0)),
                    "trustLots": int(round(t_net / 1000.0)),
                    "dealerLots": int(round(d_net / 1000.0)),
                    "totalLots": int(round(tot_net / 1000.0)),
                    "source": "TWSE T86 三大法人日報",
                }
            inst_loaded = True

    tpex_inst_rows = fetch_first_available(["https://www.tpex.org.tw/openapi/v1/tpex_3insti_daily_trading"])
    if isinstance(tpex_inst_rows, list):
        for r in tpex_inst_rows:
            c = str(r.get("SecuritiesCompanyCode") or r.get("Code") or r.get("代號") or "").strip()
            if not c:
                continue
            f_net = pick_num(r, ["ForeignInvestorsNetBuySell", "外資買賣超股數"], 0.0)
            t_net = pick_num(r, ["InvestmentTrustNetBuySell", "投信買賣超股數"], 0.0)
            d_net = pick_num(r, ["DealersNetBuySell", "自營商買賣超股數"], 0.0)
            tot_net = pick_num(r, ["TotalNetBuySell", "三大法人買賣超股數"], f_net + t_net + d_net)
            inst_map[c] = {
                "foreignLots": int(round(f_net / 1000.0)),
                "trustLots": int(round(t_net / 1000.0)),
                "dealerLots": int(round(d_net / 1000.0)),
                "totalLots": int(round(tot_net / 1000.0)),
                "source": "TPEx 三大法人日報",
            }
        inst_loaded = True

    with _LOCK:
        _MARKET_META["ts"] = now
        _MARKET_META["names"] = names
        _MARKET_META["val"] = val_map
        _MARKET_META["inst"] = inst_map
        _MARKET_META["inst_date"] = inst_date
        _MARKET_META["inst_loaded"] = inst_loaded
    save_snapshot()


def fetch_yahoo_quote_item(symbol: str, label: str, category: str):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?range=5d&interval=1d"
    data = fetch_json(url, timeout=6.5)
    result = (data.get("chart") or {}).get("result") or []
    if not result:
        return None
    meta = result[0].get("meta") or {}
    quote = ((result[0].get("indicators") or {}).get("quote") or [{}])[0]
    closes = [x for x in (quote.get("close") or []) if x is not None]
    if not closes:
        return None
    last = float(closes[-1])
    prev = float(closes[-2]) if len(closes) > 1 else float(meta.get("chartPreviousClose") or last)
    chg = round(last - prev, 2)
    pct = round((chg / prev * 100.0), 2) if prev else 0.0
    return {
        "symbol": symbol,
        "label": label,
        "category": category,
        "price": round(last, 2),
        "chg": chg,
        "pct": pct,
        "pctStr": f"{'+' if pct >= 0 else ''}{pct:.2f}%",
        "isReal": True,
    }


def resolve_global_macro(force: bool = False):
    now = time.time()
    with _LOCK:
        if not force and _MACRO_CACHE["payload"] and (now - _MACRO_CACHE["ts"]) < MACRO_TTL_SEC:
            return _MACRO_CACHE["payload"]

    targets = [
        ("^TWII", "台灣加權指數", "台股大盤"),
        ("^GSPC", "美股 S&P 500", "全球股市"),
        ("^IXIC", "那斯達克指數", "科技風向"),
        ("^SOX", "費城半導體指數", "半導體風險"),
        ("^VIX", "VIX 恐慌指數", "波動風險"),
        ("DX-Y.NYB", "美元指數", "全球美元"),
        ("TWD=X", "美元/台幣匯率", "資金流向"),
        ("CL=F", "紐約輕原油期貨", "通膨/能源"),
        ("GC=F", "黃金期貨", "避險資產"),
        ("^TNX", "美國10年期公債殖利率", "利率風險"),
    ]
    items = []
    for sym, lbl, cat in targets:
        try:
            it = fetch_yahoo_quote_item(sym, lbl, cat)
            if it:
                items.append(it)
        except Exception:
            continue

    risk_points = 0
    risk_notes = []
    for it in items:
        sym = it["symbol"]
        pct = it["pct"]
        if sym == "^VIX":
            if it["price"] >= 22 or pct >= 8:
                risk_points += 20
                risk_notes.append(f"VIX {it['price']} 偏高或急升，全球避險情緒升溫")
            elif it["price"] >= 17:
                risk_points += 8
                risk_notes.append(f"VIX {it['price']} 處於警戒區，留意盤勢震盪")
        elif sym in ("^SOX", "^IXIC", "^GSPC", "^TWII"):
            if pct <= -2.0:
                risk_points += 18
                risk_notes.append(f"{it['label']}單日回檔 {it['pctStr']}，外圍系統性壓力升高")
            elif pct <= -0.8:
                risk_points += 8
                risk_notes.append(f"{it['label']}走弱 {it['pctStr']}，短線風險偏好降溫")
        elif sym == "DX-Y.NYB":
            if pct >= 0.6:
                risk_points += 8
                risk_notes.append(f"美元指數走強 {it['pctStr']}，留意新興市場與亞幣資金壓力")
        elif sym == "TWD=X":
            if pct >= 0.5:
                risk_points += 10
                risk_notes.append(f"美元走強（台幣貶值 {it['pctStr']}），留意資金匯出壓力")
        elif sym == "CL=F":
            if pct >= 3.0:
                risk_points += 8
                risk_notes.append(f"原油單日急漲 {it['pctStr']}，留意通膨與成本風險")
        elif sym == "^TNX":
            if pct >= 2.5:
                risk_points += 8
                risk_notes.append(f"美債殖利率走揚 {it['pctStr']}，留意高估值科技股折現壓力")

    global_risk_score = min(95, max(15, 25 + risk_points))
    payload = {
        "ok": True,
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "isReal": len(items) > 0,
        "items": items,
        "globalRiskScore": global_risk_score,
        "riskNotes": risk_notes if risk_notes else ["全球主要指數、美元指數、利率、匯率與原物料暫無極端異常，持續每 30 秒追蹤"],
    }
    with _LOCK:
        _MACRO_CACHE["ts"] = now
        _MACRO_CACHE["payload"] = payload
    return payload


def compute_quant_metrics(series, inst_info, pe_val, pb_val, global_risk_score):
    closes = [d["close"] for d in series]
    highs = [d["high"] for d in series]
    lows = [d["low"] for d in series]
    vols = [d["vol"] for d in series]
    last_close = closes[-1]
    last_bar = series[-1]

    win20_h = highs[-20:] if len(highs) >= 20 else highs
    win20_l = lows[-20:] if len(lows) >= 20 else lows
    sup20 = round(min(win20_l), 2)
    res20 = round(max(win20_h), 2)

    ma20 = sum(closes[-20:]) / min(20, len(closes))
    ma5 = sum(closes[-5:]) / min(5, len(closes))
    vol5 = sum(vols[-5:]) / max(1, min(5, len(vols)))
    vol20 = sum(vols[-20:]) / max(1, min(20, len(vols)))

    val_score = 55
    if isinstance(pe_val, (int, float)) and pe_val > 0:
        if pe_val <= 12:
            val_score += 18
        elif pe_val <= 18:
            val_score += 10
        elif pe_val <= 25:
            val_score += 2
        elif pe_val > 35:
            val_score -= 12
    if isinstance(pb_val, (int, float)) and pb_val > 0:
        if pb_val <= 1.5:
            val_score += 12
        elif pb_val <= 3.0:
            val_score += 4
        elif pb_val > 7.5:
            val_score -= 8
    if res20 > sup20:
        pos_ratio = (last_close - sup20) / (res20 - sup20)
        if pos_ratio <= 0.35:
            val_score += 8
        elif pos_ratio >= 0.85:
            val_score -= 8
    val_score = max(15, min(95, int(round(val_score))))

    amp_pct = ((last_bar["high"] - last_bar["low"]) / last_bar["low"] * 100.0) if last_bar["low"] > 0 else 0.0
    dist_sup_pct = ((last_close - sup20) / sup20 * 100.0) if sup20 > 0 else 0.0
    risk_score = int(round(global_risk_score * 0.45 + 22))
    if last_close < ma20:
        risk_score += 12
    if amp_pct >= 4.0:
        risk_score += 10
    elif amp_pct >= 2.5:
        risk_score += 5
    if dist_sup_pct <= 2.5:
        risk_score += 8
    if inst_info and isinstance(inst_info.get("totalLots"), int) and inst_info["totalLots"] < 0:
        risk_score += 8
    risk_score = max(15, min(95, risk_score))

    score = 50
    if last_close > ma20:
        score += 10
    else:
        score -= 8
    if last_close > ma5:
        score += 6
    if ma5 > ma20:
        score += 6
    if vol5 > vol20 * 1.1:
        score += 5
    if inst_info and isinstance(inst_info.get("totalLots"), int):
        if inst_info["totalLots"] > 0:
            score += 8
        elif inst_info["totalLots"] < 0:
            score -= 6
    score -= int(round((risk_score - 50) * 0.2))
    score = max(20, min(95, score))

    if score >= 68 and last_close > ma20 and risk_score < 60:
        signal = "站穩月線且風險可控"
    elif score >= 58:
        signal = "均線架構觀察留意風險"
    elif last_close < ma20 and risk_score >= 60:
        signal = "月線下方且風險偏高防守"
    else:
        signal = "區間震盪嚴控停損"

    return {
        "sup": sup20,
        "res": res20,
        "ma5": round(ma5, 2),
        "ma20": round(ma20, 2),
        "score": score,
        "valueScore": val_score,
        "riskScore": risk_score,
        "ampPct": round(amp_pct, 2),
        "signal": signal,
    }


def get_yahoo_series_suffix(code: str, suffix: str, macro_payload: dict):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.{suffix}?range=3mo&interval=1d"
    data = fetch_json(url, timeout=7.5)
    result = (data.get("chart") or {}).get("result") or []
    if not result:
        return None
    meta = result[0].get("meta") or {}
    timestamps = result[0].get("timestamp") or []
    quote = ((result[0].get("indicators") or {}).get("quote") or [{}])[0]
    closes = quote.get("close") or []
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    vols = quote.get("volume") or []

    series = []
    for i in range(len(closes)):
        c, o, h, l = closes[i], opens[i], highs[i], lows[i]
        if c is not None and o is not None and h is not None and l is not None:
            v = vols[i] if i < len(vols) and vols[i] is not None else 0
            dt_str = ""
            if i < len(timestamps) and timestamps[i]:
                dt_str = datetime.fromtimestamp(timestamps[i]).strftime("%Y-%m-%d")
            series.append({
                "idx": len(series),
                "date": dt_str,
                "open": round(float(o), 2),
                "high": round(float(h), 2),
                "low": round(float(l), 2),
                "close": round(float(c), 2),
                "vol": int(round(float(v) / 1000)),
            })
    if not series:
        return None

    last = series[-1]
    prev = series[-2] if len(series) > 1 else last
    chg = round(last["close"] - prev["close"], 2)
    pct_val = (chg / prev["close"] * 100) if prev["close"] else 0.0
    pct_str = f"{'+' if chg >= 0 else ''}{pct_val:.2f}%"
    market_tag = "上市" if suffix == "TW" else "上櫃"

    with _LOCK:
        val_info = _MARKET_META["val"].get(code)
        inst_info = _MARKET_META["inst"].get(code)
        cn_name = _MARKET_META["names"].get(code) or meta.get("shortName")

    pe_v = val_info.get("pe") if val_info else None
    pb_v = val_info.get("pb") if val_info else None
    g_risk = (macro_payload or {}).get("globalRiskScore", 45)
    quant = compute_quant_metrics(series, inst_info, pe_v, pb_v, g_risk)

    out = {
        "ok": True,
        "isReal": True,
        "source": f"已同步公開資料 ({market_tag}行情 + 全球大數據)",
        "tradeDate": last.get("date") or datetime.now().strftime("%Y-%m-%d"),
        "updatedAt": datetime.now().strftime("%H:%M:%S"),
        "code": code,
        "base": last["close"],
        "open": last["open"],
        "high": last["high"],
        "low": last["low"],
        "chg": chg,
        "pct": pct_str,
        "vol": f"{last['vol']:,}",
        "series": series,
        "sup": quant["sup"],
        "res": quant["res"],
        "ma5": quant["ma5"],
        "ma20": quant["ma20"],
        "score": quant["score"],
        "valueScore": quant["valueScore"],
        "riskScore": quant["riskScore"],
        "ampPct": quant["ampPct"],
        "signal": quant["signal"],
    }
    if cn_name:
        out["name"] = str(cn_name).strip()
    if val_info:
        if pe_v is not None:
            out["pe"] = pe_v
        if pb_v is not None:
            out["pb"] = pb_v
        if val_info.get("yield") is not None:
            out["yield"] = val_info["yield"]
        out["valReal"] = True
    if inst_info:
        out["inst"] = inst_info
        out["instReal"] = True
    return out


def resolve_code(code: str, force: bool = False):
    now = time.time()
    with _LOCK:
        hit = _STOCK_CACHE.get(code)
        if not force and hit and (now - hit["ts"]) < STOCK_TTL_SEC:
            return hit["payload"]

    refresh_market_meta(force=force)
    macro_payload = resolve_global_macro(force=force)

    payload = None
    for suffix in ("TW", "TWO"):
        try:
            res = get_yahoo_series_suffix(code, suffix, macro_payload)
            if res and res.get("ok"):
                payload = res
                break
        except Exception:
            continue

    if payload:
        with _LOCK:
            _STOCK_CACHE[code] = {"ts": now, "payload": payload}
        save_snapshot()
        return payload

    with _LOCK:
        if hit and hit.get("payload"):
            stale = dict(hit["payload"])
            stale["stale"] = True
            return stale
    return {"ok": False, "code": code, "reason": "public source unavailable"}


def resolve_news(code: str, name: str = "", force: bool = False):
    key = f"{code}:{name}"
    now = time.time()
    with _LOCK:
        hit = _NEWS_CACHE.get(key)
        if not force and hit and (now - hit["ts"]) < NEWS_TTL_SEC:
            return hit["payload"]

    q = f"{code} {name}".strip() if name else code
    rss_url = "https://news.google.com/rss/search?q=" + urllib.parse.quote(q) + "&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    try:
        xml_txt = fetch_text(rss_url, timeout=7.0)
        root = ET.fromstring(xml_txt)
        items = []
        for elem in root.findall(".//item")[:12]:
            title = (elem.findtext("title") or "").strip()
            link = (elem.findtext("link") or "").strip()
            pub_raw = (elem.findtext("pubDate") or "").strip()
            src_el = elem.find("source")
            source = (src_el.text or "Google 新聞") if src_el is not None else "Google 新聞"
            time_disp = pub_raw
            try:
                dt = parsedate_to_datetime(pub_raw)
                time_disp = dt.strftime("%m-%d %H:%M")
            except Exception:
                pass
            if title:
                items.append({
                    "title": title,
                    "link": link,
                    "source": source.strip(),
                    "time": time_disp,
                })
        payload = {"ok": True, "isReal": True, "query": q, "items": items}
    except Exception:
        payload = {"ok": False, "isReal": False, "query": q, "items": []}

    with _LOCK:
        _NEWS_CACHE[key] = {"ts": now, "payload": payload}
    return payload


def background_collector_loop():
    while True:
        time.sleep(30)
        try:
            resolve_global_macro(force=False)
            refresh_market_meta(force=False)
            with _LOCK:
                cached_codes = list(_STOCK_CACHE.keys())[:12]
            for c in cached_codes:
                resolve_code(c, force=True)
        except Exception:
            pass



import datetime as _dt
import json as _json
import re as _re
import urllib.parse as _parse
import urllib.request as _request

def _parse_twse_int(val):
    s = _re.sub(r"[^\d\-]", "", str(val or ""))
    if not s or s == "-":
        return 0
    try:
        return int(s)
    except Exception:
        return 0

def fetch_twse_t86_real(code: str):
    target = _re.sub(r"[^0-9A-Za-z]", "", str(code or "")).upper()
    if not target:
        return {"ok": False, "error": "缺少股票代號"}
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://www.twse.com.tw/",
        "Accept": "application/json, text/javascript, */*; q=0.01",
    }
    today = _dt.date.today()
    for offset in range(0, 10):
        d = today - _dt.timedelta(days=offset)
        if d.weekday() >= 5:
            continue
        ymd = d.strftime("%Y%m%d")
        url = f"https://www.twse.com.tw/rwd/zh/fund/T86?response=json&date={ymd}&selectType=ALLBUT0999"
        try:
            req = _request.Request(url, headers=headers)
            with _request.urlopen(req, timeout=8) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            data = _json.loads(raw)
            if str(data.get("stat", "")).upper() != "OK":
                continue
            for row in (data.get("data") or []):
                if len(row) >= 2 and str(row[0]).strip() == target:
                    f_sh = _parse_twse_int(row[4]) if len(row) > 4 else 0
                    t_sh = _parse_twse_int(row[7]) if len(row) > 7 else 0
                    d_sh = _parse_twse_int(row[11]) if len(row) > 11 else 0
                    tot_sh = _parse_twse_int(row[-1]) if len(row) > 0 else 0
                    return {
                        "ok": True,
                        "code": target,
                        "name": str(row[1]).strip(),
                        "trade_date": f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:8]}",
                        "source_url": "https://www.twse.com.tw/",
                        "foreign_net_lots": round(f_sh / 1000, 2),
                        "trust_net_lots": round(t_sh / 1000, 2),
                        "dealer_net_lots": round(d_sh / 1000, 2),
                        "total_net_lots": round(tot_sh / 1000, 2),
                    }
        except Exception:
            continue
    return {
        "ok": False,
        "code": target,
        "source_url": "https://www.twse.com.tw/",
        "error": "近 10 日內查無證交所 T86 公開資料或連線逾時（不寫入虛構數字）",
    }


class RadarHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=".", **kwargs)

    def send_json(self, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith('/api/twse-t86'):
            _qs = _parse.parse_qs(_parse.urlparse(self.path).query)
            _code = (_qs.get('code') or [''])[0]
            _payload = fetch_twse_t86_real(_code)
            _body = _json.dumps(_payload, ensure_ascii=False).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(_body)))
            self.end_headers()
            self.wfile.write(_body)
            return
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        force = (qs.get("force") or ["0"])[0] in ("1", "true", "yes")

        if parsed.path == "/healthz":
            self.send_json({"ok": True, "service": "wanle-tw-stock-radar", "time": datetime.now().isoformat()})
            return

        if parsed.path == "/api/stock":
            raw_code = (qs.get("code") or ["2330"])[0].strip().upper()
            code = re.sub(r"[^0-9A-Za-z]", "", raw_code) or "2330"
            self.send_json(resolve_code(code, force=force))
            return

        if parsed.path == "/api/batch":
            raw_codes = (qs.get("codes") or ["2330"])[0]
            codes = []
            for part in raw_codes.split(","):
                c = re.sub(r"[^0-9A-Za-z]", "", part.strip().upper())
                if c and c not in codes:
                    codes.append(c)
            items = {c: resolve_code(c, force=force) for c in codes[:15]}
            self.send_json({"ok": True, "items": items})
            return

        if parsed.path == "/api/macro":
            self.send_json(resolve_global_macro(force=force))
            return

        if parsed.path == "/api/watchlist":
            self.send_json({"ok": True, "watchlist": load_watchlist_store()})
            return
        if parsed.path == "/api/news":
            raw_code = (qs.get("code") or ["2330"])[0].strip().upper()
            code = re.sub(r"[^0-9A-Za-z]", "", raw_code) or "2330"
            name = (qs.get("name") or [""])[0].strip()
            self.send_json(resolve_news(code, name, force=force))
            return

        if parsed.path in ("/manifest.json", "/sw.js"):
            self.path = parsed.path
            return super().do_GET()
        if parsed.path == "/" or parsed.path == "":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/watchlist":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
                payload = json.loads(raw) if raw else {}
                wl = payload.get("watchlist") if isinstance(payload, dict) else []
                saved = save_watchlist_store(wl if isinstance(wl, list) else [])
                self.send_json({"ok": True, "watchlist": saved})
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)})
            return
        self.send_json({"ok": False, "error": "Not found"})
    def log_message(self, format, *args):
        return


WATCHLIST_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "watchlist_data.json")
DEFAULT_WATCHLIST = ["2330", "2317", "2454", "2382", "0050", "0056"]

def load_watchlist_store():
    try:
        if os.path.exists(WATCHLIST_FILE):
            with open(WATCHLIST_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                items = data.get("watchlist") if isinstance(data, dict) else data
                if isinstance(items, list):
                    cleaned = []
                    for x in items:
                        c = re.sub(r"[^0-9A-Za-z]", "", str(x).strip().upper())
                        if c and c not in cleaned:
                            cleaned.append(c)
                    if cleaned:
                        return cleaned
    except Exception:
        pass
    return list(DEFAULT_WATCHLIST)

def save_watchlist_store(items):
    cleaned = []
    for x in (items or []):
        c = re.sub(r"[^0-9A-Za-z]", "", str(x).strip().upper())
        if c and c not in cleaned:
            cleaned.append(c)
    if not cleaned:
        cleaned = list(DEFAULT_WATCHLIST)
    with open(WATCHLIST_FILE, "w", encoding="utf-8") as f:
        json.dump({"watchlist": cleaned}, f, ensure_ascii=False, indent=2)
    return cleaned
def main():
    load_snapshot()
    t = threading.Thread(target=background_collector_loop, daemon=True)
    t.start()
    lan_ip = get_lan_ip()
    server = ThreadingHTTPServer((HOST, PORT), RadarHandler)
    print(f"[玩樂生活台股智研] 本機: http://127.0.0.1:{PORT}/index.html | 區網: http://{lan_ip}:{PORT}/index.html")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        save_snapshot()
        server.server_close()


if __name__ == "__main__":
    main()