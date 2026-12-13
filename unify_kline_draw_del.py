path = r"D:\Users\0000\Desktop\tw-stock-ai-radar\index.html"
with open(path, "r", encoding="utf-8", errors="ignore") as f:
    html = f.read()

# 1. 清除多餘的 twForceDelCustomPriceScript
for tag_id in ['twForceDelCustomPriceScript']:
    s_t = f'<script id="{tag_id}">'
    e_t = '</script>'
    while s_t in html:
        a = html.find(s_t)
        b = html.find(e_t, a)
        if b != -1:
            end_p = b + len(e_t)
            if end_p < len(html) and html[end_p:end_p+1] == "\n":
                end_p += 1
            html = html[:a] + html[end_p:]
        else:
            html = html[:a]
            break

# 2. 直接替換 twProKlineScript 內的 syncDrawingUi 與畫線儲存管理，讓 × 點擊直接修改 customDrawings 並單一顯示畫線數
s_pro = '<script id="twProKlineScript">'
e_pro = '</script>'
pa = html.find(s_pro)
pb = html.find(e_pro, pa) if pa != -1 else -1

if pa == -1 or pb == -1:
    raise SystemExit("找不到 twProKlineScript")

pro_block = html[pa:pb + len(e_pro)]

# 修正 syncDrawingUi：單一畫線數 + 點擊 × 直接操作 customDrawings 與同步主程式
old_sync_start = pro_block.find("  function syncDrawingUi(canvas){")
old_sync_end = pro_block.find("  function bindToolButtons(canvas, sup20, res20){")

if old_sync_start == -1 or old_sync_end == -1:
    raise SystemExit("找不到 syncDrawingUi 區段")

new_sync_fn = r"""  window.__proRemoveDrawing = function(idx){
    idx = Number(idx);
    if (!isNaN(idx) && idx >= 0 && idx < customDrawings.length) {
      var removed = customDrawings.splice(idx, 1)[0];
      saveCustomDrawings();
      try {
        if (Array.isArray(window.__activeKlineDrawings) && removed && removed.price !== undefined) {
          for (var j = window.__activeKlineDrawings.length - 1; j >= 0; j--) {
            var it = window.__activeKlineDrawings[j];
            if (it && Math.abs(Number(it.price) - Number(removed.price)) < 0.05) {
              window.__activeKlineDrawings.splice(j, 1);
              break;
            }
          }
          if (typeof window.saveState === "function") window.saveState();
        }
      } catch(_e){}
      renderProKline();
    }
  };

  function syncDrawingUi(canvas){
    var card = canvas.closest ? canvas.closest(".card") : canvas.parentNode;
    if(card){
      var titleEl = card.querySelector(".card-title span");
      if(titleEl){
        var basePart = titleEl.textContent.split("|")[0].trim();
        var cleanTitle = basePart + " | 畫線數：" + customDrawings.length;
        if(titleEl.textContent !== cleanTitle){
          titleEl.textContent = cleanTitle;
        }
      }
      var listEl = card.querySelector(".draw-list");
      if(listEl){
        if(!customDrawings.length){
          listEl.innerHTML = "<span style='font-size:12px;color:#94a3b8;'>尚無自訂畫線，可點「一鍵畫20日支撐/壓力」或直接點擊圖表繪製。" +
            (pendingTrendPt ? "（趨勢線起點已選定：" + pendingTrendPt.price.toFixed(1) + "，請再點第二點）" : "") + "</span>";
        } else {
          listEl.innerHTML = customDrawings.map(function(d, i){
            var desc = d.type === "trend"
              ? ("趨勢線 #" + (i+1) + "：" + d.p1.price.toFixed(1) + " → " + d.p2.price.toFixed(1))
              : ((d.label || "水平線") + "：" + Number(d.price).toFixed(1));
            return "<span class='pill' style='display:inline-flex;align-items:center;gap:6px;padding:3px 9px;margin:2px;border-radius:999px;background:rgba(30,58,138,0.65);border:1px solid rgba(147,197,253,0.45);font-size:12px;color:#eff6ff;'>" +
              desc + " <button type='button' class='pro-del-x' data-pro-del='" + i + "' onclick='window.__proRemoveDrawing(" + i + ");event.stopPropagation();' style='border:none;background:transparent;color:#fca5a5;cursor:pointer;font-weight:700;padding:0 3px;line-height:1;'>×</button></span>";
          }).join("");
        }
      }
    }
  }

"""

pro_block = pro_block[:old_sync_start] + new_sync_fn + pro_block[old_sync_end:]
html = html[:pa] + pro_block + html[pb + len(e_pro):]

with open(path, "w", encoding="utf-8", newline="\n") as f:
    f.write(html)

print("已統一 twProKlineScript 內部畫線陣列與 × 刪除事件，並消除雙畫線數！")