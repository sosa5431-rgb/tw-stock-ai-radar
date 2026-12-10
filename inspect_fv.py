with open("index.html", "r", encoding="utf-8", errors="ignore") as f:
    lines = f.read().splitlines()

keys = ["fundamental", "valuation", "財報估值指標", "20 日高低區間", "基本面", "財報估值"]
for idx, line in enumerate(lines, 1):
    if any(k in line for k in keys):
        s = max(1, idx - 3)
        e = min(len(lines), idx + 10)
        print(f"=== Line {idx} ===")
        for j in range(s, e + 1):
            print(f"{j:4d}: {lines[j-1][:160]}")