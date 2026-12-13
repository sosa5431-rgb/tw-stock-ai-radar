path = r"D:\Users\0000\Desktop\tw-stock-ai-radar\index.html"
with open(path, "r", encoding="utf-8", errors="ignore") as f:
    text = f.read()

old_block = """      vc.querySelectorAll("button[data-del-d]").forEach(btn => {
        btn.onclick = (ev) => {
          ev.preventDefault();
          ev.stopPropagation();
          const idx = Number(btn.dataset.delD);
          if (!isNaN(idx) && idx >= 0 && idx < drawings.length) {
            drawings.splice(idx, 1);
            saveState();
            renderView(st, series);
          }
        };
      });"""

new_block = """      vc.querySelectorAll("button[data-del-d]").forEach(btn => {
        btn.onclick = (ev) => {
          ev.preventDefault();
          ev.stopPropagation();
          const attrVal = btn.getAttribute("data-del-d");
          const idx = (attrVal !== null && attrVal !== "") ? Number(attrVal) : Number(btn.dataset.delD);
          const chip = btn.closest ? btn.closest(".pill, span") : btn.parentElement;
          const chipTxt = chip ? String(chip.textContent || "") : "";
          const mPrice = chipTxt.match(/([0-9]+(?:\\.[0-9]+)?)/);
          const pNum = mPrice ? Number(mPrice[1]) : NaN;

          if (!isNaN(idx) && idx >= 0 && idx < drawings.length) {
            drawings.splice(idx, 1);
          } else if (!isNaN(pNum)) {
            for (let i = drawings.length - 1; i >= 0; i--) {
              if (drawings[i] && Math.abs(Number(drawings[i].price) - pNum) < 0.05) {
                drawings.splice(i, 1);
                break;
              }
            }
          }

          try {
            const kStore = "tw_radar_pro_kline_drawings_v2";
            const rawPro = localStorage.getItem(kStore);
            if (rawPro && !isNaN(pNum)) {
              const arrPro = JSON.parse(rawPro);
              if (Array.isArray(arrPro)) {
                const nextPro = arrPro.filter(it => !(it && Math.abs(Number(it.price) - pNum) < 0.05));
                localStorage.setItem(kStore, JSON.stringify(nextPro));
              }
            }
          } catch(_e){}

          if (chip && chip.parentElement) chip.parentElement.removeChild(chip);
          saveState();
          renderView(st, series);
          if (typeof window.renderProKline === "function") {
            setTimeout(() => window.renderProKline(), 30);
          }
        };
      });"""

if old_block not in text:
    raise SystemExit("找不到第 1033~1041 行 button[data-del-d] 區塊")

text = text.replace(old_block, new_block, 1)
with open(path, "w", encoding="utf-8", newline="\n") as f:
    f.write(text)

print("已更新 button[data-del-d] 點擊邏輯，同步清除主程式與 pro_kline 存檔並重繪！")