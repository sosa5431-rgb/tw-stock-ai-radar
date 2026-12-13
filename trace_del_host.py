path = r"D:\Users\0000\Desktop\tw-stock-ai-radar\index.html"
with open(path, "r", encoding="utf-8", errors="ignore") as f:
    lines = f.readlines()

for i, ln in enumerate(lines, 1):
    if i < 2500 and any(k in ln for k in ["getDrawings(", "function saveState", "drawChips", "data-del-d"]):
        s = max(1, i - 3)
        e = min(len(lines), i + 8)
        print(f"=== 第 {i} 行 ===")
        for j in range(s, e + 1):
            print(f"{j}: {lines[j-1].rstrip()[:150]}")