path = r"D:\Users\0000\Desktop\tw-stock-ai-radar\index.html"
with open(path, "r", encoding="utf-8", errors="ignore") as f:
    lines = f.readlines()

start_idx = -1
end_idx = -1
for i, ln in enumerate(lines):
    if 'const c = document.getElementById("klineWorkCanvas");' in ln:
        start_idx = i
    if start_idx != -1 and 'document.getElementById("toggleMaBtn").onclick' in ln:
        end_idx = i
        break

if start_idx == -1 or end_idx == -1:
    raise SystemExit("找不到 klineWorkCanvas 區塊邊界")

clean_block = [
    '      const c = document.getElementById("klineWorkCanvas");\n',
    '      let hoverPt = null;\n',
    '      const redraw = () => { if (typeof window.renderProKline === "function") window.renderProKline(); };\n',
    '      redraw();\n',
    '      c.onmousemove = null;\n',
    '      c.onmouseleave = null;\n',
    '      c.onclick = null;\n',
    '      document.getElementById("addSupResBtn").onclick = null;\n',
    '      window.__activeKlineDrawings = drawings;\n',
    '      window.__syncHostDrawings = function(nextArr){\n',
    '        if(Array.isArray(nextArr)){\n',
    '          drawings.length = 0;\n',
    '          nextArr.forEach(function(it){ drawings.push(it); });\n',
    '        }\n',
    '        saveState();\n',
    '        renderView(st, series);\n',
    '      };\n',
    '      vc.querySelectorAll("button[data-del-d]").forEach(btn => {\n',
    '        btn.onclick = (ev) => {\n',
    '          ev.preventDefault();\n',
    '          ev.stopPropagation();\n',
    '          const idx = Number(btn.dataset.delD);\n',
    '          if (!isNaN(idx) && idx >= 0 && idx < drawings.length) {\n',
    '            drawings.splice(idx, 1);\n',
    '            saveState();\n',
    '            renderView(st, series);\n',
    '          }\n',
    '        };\n',
    '      });\n'
]

lines[start_idx:end_idx] = clean_block
with open(path, "w", encoding="utf-8", newline="\n") as f:
    f.writelines(lines)

print("已清理重複綁定並補齊 button[data-del-d] 的 saveState 與 renderView 重繪！")