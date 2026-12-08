import json
import re
import time
import urllib.request
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HOST = "127.0.0.1"
PORT = 8765
CACHE_TTL_SEC = 180
_CACHE = {}
_MARKET_META = {"ts": 0.0, "names": {}, "val": {}, "inst": {}}


def fetch_json(url: str, timeout: float = 6.0):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) StockRadarLocal/2.0",
            "Accept": "application/json,text/plain,*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw)


def to_float(val, default=None):
    if val is None:
        return default
    s = str(val).replace(",", "").replace("%", "").strip()
    if s in ("", "-", "--", "N/A", "null", "None"):
        return default
    try:
        return float(s)
    except ValueError:
        return default


def refresh_market_meta():
    now = time.time()
    if _MARKET_META["names"] and (now - _MARKET_META["ts"]) < 1800:
        return

    names = dict(_MARKET_META["names"])
    val_map = dict(_MARKET_META["val"])
    inst_map = dict(_MARKET_META["inst"])

    # 1. 上市股名
    try:
        rows = fetch_json("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL", timeout=5.0)
        if isinstance(rows, list):
            for r in rows:
                c = str(r.get("Code") or "").strip()
                n = str(r.get("Name") or "").strip()
                if c and n:
                    names[c] = n
    except Exception:
        pass

    # 2. 上櫃股名
    try:
        rows = fetch_json("https://www.tpex.org.tw/openapi/v1/tpex_mainboard_quotes", timeout=5.0)
        if isinstance(rows, list):
            for r in rows:
                c = str(r.get("SecuritiesCompanyCode") or "").strip()
                n = str(r.get("CompanyName") or "").strip()
                if c and n:
                    names[c] = n
    except Exception:
        pass

    # 3. 上市本益比、殖利率、股價淨值比 (BWIBBU_ALL)
    try:
        rows = fetch_json("https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL", timeout=5.0)
        if isinstance(rows, list):
            for r in rows:
                c = str(r.get("Code") or "").strip()
                if not c:
                    continue
                pe = to_float(r.get("PEratio"))
                pb = to_float(r.get("PBratio"))
                dy = to_float(r.get("DividendYield"))
                val_map[c] = {"pe": pe, "pb": pb, "yield": dy, "source": "TWSE 公開財報估值"}
    except Exception:
        pass

    # 4. 上櫃本益比、殖利率、股價淨值比
    try:
        rows = fetch_json("https://www.tpex.org.tw/openapi/v1/tpex_mainboard_peratio_analysis", timeout=5.0)
        if isinstance(rows, list):
            for r in rows:
                c = str(r.get("SecuritiesCompanyCode") or "").strip()
                if not c:
                    continue
                pe = to_float(r.get("PriceEarningRatio"))
                pb = to_float(r.get("PriceBookRatio"))
                dy = to_float(r.get("YieldRatio"))
                val_map[c] = {"pe": pe, "pb": pb, "yield": dy, "source": "TPEx 公開財報估值"}
    except Exception:
        pass

    # 5. 上市三大法人買賣超 (T86_ALL，單位：股 -> 換算張數)
    try:
        rows = fetch_json("https://openapi.twse.com.tw/v1/fund/T86_ALL", timeout=5.0)
        if isinstance(rows, list):
            for r in rows:
                c = str(r.get("Code") or "").strip()
                if not c:
                    continue
                f_net = to_float(r.get("ForeignInvestorsIncludeMainlandAreaInvestorsNetBuySell"), 0.0)
                t_net = to_float(r.get("SecuritiesInvestmentTrustCompaniesNetBuySell"), 0.0)
                d_net = to_float(r.get("DealersNetBuySell"), 0.0)
                tot_net = to_float(r.get("TotalNetBuySell"), f_net + t_net + d_net)
                inst_map[c] = {
                    "foreignLots": int(round(f_net / 1000.0)),
                    "trustLots": int(round(t_net / 1000.0)),
                    "dealerLots": int(round(d_net / 1000.0)),
                    "totalLots": int(round(tot_net / 1000.0)),
                    "source": "TWSE 三大法人日報",
                }
    except Exception:
        pass

    # 6. 上櫃三大法人買賣超
    try:
        rows = fetch_json("https://www.tpex.org.tw/openapi/v1/tpex_3insti_daily_trading", timeout=5.0)
        if isinstance(rows, list):
            for r in rows:
                c = str(r.get("SecuritiesCompanyCode") or "").strip()
                if not c:
                    continue
                f_net = to_float(r.get("ForeignInvestorsNetBuySell"), 0.0)
                t_net = to_float(r.get("InvestmentTrustNetBuySell"), 0.0)
                d_net = to_float(r.get("DealersNetBuySell"), 0.0)
                tot_net = to_float(r.get("TotalNetBuySell"), f_net + t_net + d_net)
                inst_map[c] = {
                    "foreignLots": int(round(f_net / 1000.0)),
                    "trustLots": int(round(t_net / 1000.0)),
                    "dealerLots": int(round(d_net / 1000.0)),
                    "totalLots": int(round(tot_net / 1000.0)),
                    "source": "TPEx 三大法人日報",
                }
    except Exception:
        pass

    _MARKET_META["ts"] = now
    _MARKET_META["names"] = names
    _MARKET_META["val"] = val_map
    _MARKET_META["inst"] = inst_map


def compute_quant_metrics(series, inst_info):
    closes = [d["close"] for d in series]
    highs = [d["high"] for d in series]
    lows = [d["low"] for d in series]
    vols = [d["vol"] for d in series]
    last_close = closes[-1]

    win20_h = highs[-20:] if len(highs) >= 20 else highs
    win20_l = lows[-20:] if len(lows) >= 20 else lows
    sup20 = round(min(win20_l), 2)
    res20 = round(max(win20_h), 2)

    ma20 = sum(closes[-20:]) / min(20, len(closes))
    ma5 = sum(closes[-5:]) / min(5, len(closes))
    vol5 = sum(vols[-5:]) / max(1, min(5, len(vols)))
    vol20 = sum(vols[-20:]) / max(1, min(20, len(vols)))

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

    score = max(25, min(92, score))
    if score >= 68 and last_close > ma20:
        signal = "站穩月線且量能偏多"
    elif score >= 58:
        signal = "均線多方架構觀察"
    elif last_close < ma20 and (inst_info and inst_info.get("totalLots", 0) < 0):
        signal = "月線下方且法人調節"
    else:
        signal = "區間震盪留意支撐"

    return {
        "sup": sup20,
        "res": res20,
        "ma5": round(ma5, 2),
        "ma20": round(ma20, 2),
        "score": score,
        "signal": signal,
    }


def get_yahoo_series_suffix(code: str, suffix: str):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.{suffix}?range=3mo&interval=1d"
    data = fetch_json(url)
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

    val_info = _MARKET_META["val"].get(code)
    inst_info = _MARKET_META["inst"].get(code)
    quant = compute_quant_metrics(series, inst_info)

    out = {
        "ok": True,
        "isReal": True,
        "source": f"真實公開資料 ({market_tag}行情 + 證交所/櫃買統計)",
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
        "signal": quant["signal"],
    }
    cn_name = _MARKET_META["names"].get(code) or meta.get("shortName")
    if cn_name:
        out["name"] = str(cn_name).strip()
    if val_info:
        if val_info.get("pe") is not None:
            out["pe"] = val_info["pe"]
        if val_info.get("pb") is not None:
            out["pb"] = val_info["pb"]
        if val_info.get("yield") is not None:
            out["yield"] = val_info["yield"]
        out["valReal"] = True
    if inst_info:
        out["inst"] = inst_info
        out["instReal"] = True
    return out


def get_yahoo_series(code: str):
    refresh_market_meta()
    for suffix in ("TW", "TWO"):
        try:
            res = get_yahoo_series_suffix(code, suffix)
            if res and res.get("ok"):
                return res
        except Exception:
            continue
    return None


def get_twse_day_all(code: str):
    refresh_market_meta()
    url = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
    rows = fetch_json(url)
    if not isinstance(rows, list):
        return None
    for row in rows:
        if str(row.get("Code", "")).strip() == code:
            close = to_float(row.get("ClosingPrice"), 0.0)
            if close <= 0:
                return None
            open_p = to_float(row.get("OpeningPrice"), close)
            high_p = to_float(row.get("HighestPrice"), close)
            low_p = to_float(row.get("LowestPrice"), close)
            chg = round(to_float(row.get("Change"), 0.0), 2)
            lots = int(round(to_float(row.get("TradeVolume"), 0.0) / 1000.0))
            prev_close = close - chg
            pct_val = (chg / prev_close * 100) if prev_close > 0 else 0.0
            out = {
                "ok": True,
                "isReal": True,
                "source": "真實公開資料 (TWSE 證交所盤後)",
                "tradeDate": datetime.now().strftime("%Y-%m-%d"),
                "updatedAt": datetime.now().strftime("%H:%M:%S"),
                "code": code,
                "name": str(row.get("Name") or code).strip(),
                "base": close,
                "open": open_p,
                "high": high_p,
                "low": low_p,
                "chg": chg,
                "pct": f"{'+' if chg >= 0 else ''}{pct_val:.2f}%",
                "vol": f"{lots:,}",
            }
            val_info = _MARKET_META["val"].get(code)
            inst_info = _MARKET_META["inst"].get(code)
            if val_info:
                if val_info.get("pe") is not None:
                    out["pe"] = val_info["pe"]
                if val_info.get("pb") is not None:
                    out["pb"] = val_info["pb"]
                if val_info.get("yield") is not None:
                    out["yield"] = val_info["yield"]
                out["valReal"] = True
            if inst_info:
                out["inst"] = inst_info
                out["instReal"] = True
            return out
    return None


def resolve_code(code: str):
    now = time.time()
    hit = _CACHE.get(code)
    if hit and (now - hit["ts"]) < CACHE_TTL_SEC:
        return hit["payload"]

    payload = None
    for fn in (get_yahoo_series, get_twse_day_all):
        try:
            payload = fn(code)
            if payload and payload.get("ok"):
                break
        except Exception:
            payload = None

    if not payload:
        payload = {"ok": False, "code": code, "reason": "public source unavailable"}
    else:
        _CACHE[code] = {"ts": now, "payload": payload}
    return payload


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
        parsed = urlparse(self.path)
        if parsed.path == "/api/stock":
            qs = parse_qs(parsed.query)
            raw_code = (qs.get("code") or ["2330"])[0].strip().upper()
            code = re.sub(r"[^0-9A-Za-z]", "", raw_code) or "2330"
            self.send_json(resolve_code(code))
            return

        if parsed.path == "/api/batch":
            qs = parse_qs(parsed.query)
            raw_codes = (qs.get("codes") or ["2330"])[0]
            codes = []
            for part in raw_codes.split(","):
                c = re.sub(r"[^0-9A-Za-z]", "", part.strip().upper())
                if c and c not in codes:
                    codes.append(c)
            items = {c: resolve_code(c) for c in codes[:15]}
            self.send_json({"ok": True, "items": items})
            return

        if parsed.path == "/" or parsed.path == "":
            self.path = "/index.html"
        return super().do_GET()

    def log_message(self, format, *args):
        return


def main():
    server = ThreadingHTTPServer((HOST, PORT), RadarHandler)
    print(f"[STOCK RADAR] Local server running at http://{HOST}:{PORT}/index.html")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()