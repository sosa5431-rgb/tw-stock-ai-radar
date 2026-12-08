import json
import re
import time
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HOST = "127.0.0.1"
PORT = 8765
CACHE_TTL_SEC = 180
_CACHE = {}
_NAME_MAP = {}
_NAME_MAP_TS = 0.0


def fetch_json(url: str, timeout: float = 5.0):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) StockRadarLocal/1.2",
            "Accept": "application/json,text/plain,*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw)


def refresh_name_map():
    global _NAME_MAP, _NAME_MAP_TS
    now = time.time()
    if _NAME_MAP and (now - _NAME_MAP_TS) < 3600:
        return
    mapping = {}
    # 上市 TWSE
    try:
        rows = fetch_json("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL", timeout=4.0)
        if isinstance(rows, list):
            for r in rows:
                c = str(r.get("Code") or "").strip()
                n = str(r.get("Name") or "").strip()
                if c and n:
                    mapping[c] = n
    except Exception:
        pass
    # 上櫃 TPEx
    try:
        rows = fetch_json("https://www.tpex.org.tw/openapi/v1/tpex_mainboard_quotes", timeout=4.0)
        if isinstance(rows, list):
            for r in rows:
                c = str(r.get("SecuritiesCompanyCode") or "").strip()
                n = str(r.get("CompanyName") or "").strip()
                if c and n:
                    mapping[c] = n
    except Exception:
        pass
    if mapping:
        _NAME_MAP = mapping
        _NAME_MAP_TS = now


def get_yahoo_series_suffix(code: str, suffix: str):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.{suffix}?range=3mo&interval=1d"
    data = fetch_json(url)
    result = (data.get("chart") or {}).get("result") or []
    if not result:
        return None
    meta = result[0].get("meta") or {}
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
            series.append({
                "idx": len(series),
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
    out = {
        "ok": True,
        "source": f"本機代理 -> Yahoo ({market_tag})",
        "code": code,
        "base": last["close"],
        "open": last["open"],
        "high": last["high"],
        "low": last["low"],
        "chg": chg,
        "pct": pct_str,
        "vol": f"{last['vol']:,}",
        "series": series,
    }
    cn_name = _NAME_MAP.get(code) or meta.get("shortName")
    if cn_name:
        out["name"] = str(cn_name).strip()
    return out


def get_yahoo_series(code: str):
    refresh_name_map()
    for suffix in ("TW", "TWO"):
        try:
            res = get_yahoo_series_suffix(code, suffix)
            if res and res.get("ok"):
                return res
        except Exception:
            continue
    return None


def get_twse_day_all(code: str):
    url = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
    rows = fetch_json(url)
    if not isinstance(rows, list):
        return None
    for row in rows:
        if str(row.get("Code", "")).strip() == code:
            def to_num(val, fallback=0.0):
                s = str(val or "").replace(",", "").strip()
                try:
                    return float(s)
                except ValueError:
                    return fallback

            close = to_num(row.get("ClosingPrice"), 0.0)
            if close <= 0:
                return None
            open_p = to_num(row.get("OpeningPrice"), close)
            high_p = to_num(row.get("HighestPrice"), close)
            low_p = to_num(row.get("LowestPrice"), close)
            chg = round(to_num(row.get("Change"), 0.0), 2)
            lots = int(round(to_num(row.get("TradeVolume"), 0.0) / 1000.0))
            prev_close = close - chg
            pct_val = (chg / prev_close * 100) if prev_close > 0 else 0.0
            return {
                "ok": True,
                "source": "本機代理 -> TWSE 證交所盤後",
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