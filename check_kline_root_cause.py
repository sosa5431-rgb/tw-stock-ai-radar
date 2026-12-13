path = r"D:\Users\0000\Desktop\tw-stock-ai-radar\index.html"
with open(path, "r", encoding="utf-8", errors="ignore") as f:
    lines = f.readlines()

print("=== 檢查 4660 ~ 4680 行 ===")
for j in range(4660, min(len(lines) + 1, 4681)):
    print(f"{j}: {lines[j-1].rstrip()[:140]}")

print("\n=== 檢查 renderProKline 內關鍵函式是否定義 ===")
needed = ["getActiveBars", "normalizeBars", "fallbackBars", "calcMA", "calcVolMA", "bindToolButtons", "syncDrawingUi"]
full = "".join(lines)
for fn in needed:
    found = ("function " + fn in full) or (fn + " =" in full) or ("const " + fn in full) or ("var " + fn in full)
    print(f"  {fn}: {'已定義' if found else '未找到!!'}")