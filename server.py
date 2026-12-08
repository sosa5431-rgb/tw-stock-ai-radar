import json
import re
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HOST = "127.0.0.1"
PORT = 8765


def fetch_json(url: str, timeout: float = 5.0):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) StockRadarLocal/1.0",
            "Accept": "application/json,text/plain,*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw)


def get_yahoo_series(code: str):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.TW?range=3mo&interval=1d"
    data = fetch_json(url)
    result = (data.get("chart") or {}).get("result") or []
    if not result:
        return None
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
    return {
        "ok": True,
        "source": "Python本機代理 -> Yahoo Finance",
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
                "source": "Python本機代理 -> TWSE 證交所盤後",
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


class RadarHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=".", **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/stock":
            qs = parse_qs(parsed.query)
            raw_code = (qs.get("code") or ["2330"])[0].strip().upper()
            code = re.sub(r"[^0-9A-Za-z]", "", raw_code) or "2330"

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

            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/" or parsed.path == "":
            self.path = "/index.html"
        return super().do_GET()

    def log_message(self, format, *args):
        return


def main():
    server = ThreadingHTTPServer((HOST, PORT), RadarHandler)
    print(f"[STOCK RADAR] Local server running at http://{HOST}:{PORT}/index.html")
    print("[STOCK RADAR] Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[STOCK RADAR] Server stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()