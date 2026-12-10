import asyncio
import os
import subprocess
import edge_tts

BASE_DIR = r"D:\Users\0000\Desktop\tw-stock-ai-radar\video_studio"
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
OUT_DIR = os.path.join(BASE_DIR, "output_long_v3")
os.makedirs(OUT_DIR, exist_ok=True)

# 強制鎖定男性旁白語音
MALE_VOICES = ["zh-TW-YunJheNeural", "zh-CN-YunxiNeural", "zh-CN-YunjianNeural"]

# 依去重後的精準分工更新旁白與高亮框（x, y, w, h, 開始比例, 結束比例）
CHAPTERS = [
    {
        "id": "00",
        "title": "00 開場：玩樂生活台股智研",
        "image": "00_opening.png",
        "chibi_intro_only": True,
        "text": "大家好，我是林顧問！歡迎來到玩樂生活台股智研。這是一套以全球大數據、風險與價值評估為核心的台股研判工作台，把即時脈動、技術、籌碼、基本面、策略回測與事件風險拆解清楚，協助您先控風險、再看價值與動能。",
        "highlights": [
            (20, 20, 320, 95, 0.25, 0.55),
            (380, 120, 1480, 820, 0.55, 0.95)
        ]
    },
    {
        "id": "01",
        "title": "01 總覽（風險價值）",
        "image": "01_overview.png",
        "chibi_intro_only": False,
        "text": "第一頁是總覽。這是看盤的第一視角總控台，匯聚宏觀與指數快照、個股即時行情、綜合評分，以及主K線二十日支撐壓力與法人籌碼多空能量兩張核心圖表，讓您先看清整體盤面輪廓。",
        "highlights": [
            (18, 130, 320, 58, 0.05, 0.25),
            (380, 120, 1480, 220, 0.25, 0.52),
            (380, 360, 720, 560, 0.52, 0.76),
            (1120, 360, 740, 560, 0.76, 0.96)
        ]
    },
    {
        "id": "02",
        "title": "02 主力動能（量價）",
        "image": "02_momentum.png",
        "chibi_intro_only": False,
        "text": "第二頁是主力動能。這裡專注成交量變化、量價配合度與短中長均線動能，用來判斷行情是否有實質成交量推動或動能轉弱，避免在量能退潮時追高。",
        "highlights": [
            (18, 192, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "03",
        "title": "03 K線工作台（畫線）",
        "image": "03_kline.png",
        "chibi_intro_only": False,
        "text": "第三頁是K線工作台。這裡專注價格K線結構與畫線工具，用來標記趨勢線、支撐壓力線與關鍵價位，把價格型態整理成明確的波段觀察線位。",
        "highlights": [
            (18, 254, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "04",
        "title": "04 產業星鏈（同業）",
        "image": "04_supplychain.png",
        "chibi_intro_only": False,
        "text": "第四頁是產業星鏈。這裡聚焦上下游供應鏈、關鍵零組件與同業關聯網路，用來追蹤產業鏈連動關係，判斷事件屬於族群共振還是單一公司表現。",
        "highlights": [
            (18, 316, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "05",
        "title": "05 產業比較（評分）",
        "image": "05_peercompare.png",
        "chibi_intro_only": False,
        "text": "第五頁是產業比較。這裡把目標個股與同產業或同類型標的放在同一把尺上橫向評分對照，用來比較同族群內的相對強弱，避免只看單一標的。",
        "highlights": [
            (18, 378, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "06",
        "title": "06 基本面（估值）",
        "image": "06_fundamental.png",
        "chibi_intro_only": False,
        "text": "第六頁是基本面。這裡專注公司營運與獲利體質，檢視營收、獲利能力與財務體質趨勢，回答公司本身賺不賺錢、體質穩不穩健，不與本益比倍數混淆。",
        "highlights": [
            (18, 440, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "07",
        "title": "07 財報估值（PE/PB）",
        "image": "07_valuation.png",
        "chibi_intro_only": False,
        "text": "第七頁是財報估值。這裡專注本益比、股價淨值比與歷史估值高低位階，用來判斷目前股價相對財報是偏貴、合理還是便宜，作為評估安全邊際的依據。",
        "highlights": [
            (18, 502, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "08",
        "title": "08 籌碼風險（三大法人）",
        "image": "08_chips.png",
        "chibi_intro_only": False,
        "text": "第八頁是籌碼風險。這裡專注外資、投信、自營商買賣超與法人籌碼集中或鬆動風險，用來觀察大資金流向與法人態度轉折，降低逆勢對作風險。",
        "highlights": [
            (18, 564, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "09",
        "title": "09 風險價值研判（決策）",
        "image": "09_riskvalue.png",
        "chibi_intro_only": False,
        "text": "第九頁是風險價值研判。這裡整合多維度評估形成整體風險與價值判讀及操作立場建議，聚焦進場或布局前該怎麼看、如何取捨。",
        "highlights": [
            (18, 626, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "10",
        "title": "10 新聞快訊（線上新聞）",
        "image": "10_news.png",
        "chibi_intro_only": False,
        "text": "第十頁是新聞快訊。這裡彙整與標的或市場相關的即時新聞與消息動態，聚焦最新發生了什麼事件，讓您第一時間掌握消息面變化。",
        "highlights": [
            (18, 688, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "11",
        "title": "11 持倉警示（停損停利）",
        "image": "11_alerts.png",
        "chibi_intro_only": False,
        "text": "第十一頁是持倉警示。這裡聚焦已持有部位的停損、停利與風控警示條件，屬於持倉後的出場紀律管理，協助控制部位風險。",
        "highlights": [
            (18, 750, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "12",
        "title": "12 策略回測（回測）",
        "image": "12_backtest.png",
        "chibi_intro_only": False,
        "text": "第十二頁是策略回測。這裡專注於歷史資料下的策略規則模擬驗證與績效統計，用歷史走勢檢驗策略邏輯，與即時盤面研判清楚分開。",
        "highlights": [
            (18, 812, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "13",
        "title": "13 任務報告（自選掃描）",
        "image": "13_report.png",
        "chibi_intro_only": False,
        "text": "第十三頁是任務報告。這裡聚焦自選清單的批次掃描任務與重點彙整，解決多檔標的逐一翻查的效率問題，適合盤後快速掃描多檔自選股。",
        "highlights": [
            (18, 874, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "14",
        "title": "14 大數據整合風險評估（AI研判）",
        "image": "14_bigdata.png",
        "chibi_intro_only": False,
        "text": "第十四頁是大數據整合風險評估。針對單一標的整合財經數據、公開新聞、產業消息與市場傳聞，產出漲跌震盪機率、整合風險指數與逐條事件評筆，並支援基準重算與A加B即時抓取雙層模式。以上指標僅供研究參考，投資請審慎評估風險。",
        "highlights": [
            (18, 936, 320, 62, 0.05, 0.22),
            (380, 150, 1480, 260, 0.22, 0.52),
            (380, 430, 1480, 360, 0.52, 0.78),
            (380, 810, 1480, 150, 0.78, 0.96)
        ]
    }
]

def get_duration(media_path):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", media_path
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())

def format_srt_time(seconds):
    ms = int(round((seconds - int(seconds)) * 1000))
    s = int(seconds) % 60
    m = (int(seconds) // 60) % 60
    h = int(seconds) // 3600
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def windows_male_tts(text, wav_path):
    ps_cmd = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$male = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Gender -eq 'Male' } | Select-Object -First 1; "
        "if ($male) { $s.SelectVoice($male.VoiceInfo.Name) }; "
        "$s.Rate = 1; "
        f"$s.SetOutputToWaveFile('{wav_path}'); "
        f"$s.Speak('{text.replace(chr(39), chr(39)+chr(39))}'); "
        "$s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=True)

async def generate_male_audio(text, out_audio):
    for voice in MALE_VOICES:
        for _ in range(2):
            try:
                comm = edge_tts.Communicate(text, voice, rate="+5%")
                await comm.save(out_audio)
                if os.path.exists(out_audio) and os.path.getsize(out_audio) > 500:
                    return f"男聲 ({voice})"
            except Exception:
                await asyncio.sleep(1.0)
    wav_tmp = out_audio + ".wav"
    windows_male_tts(text, wav_tmp)
    subprocess.run(["ffmpeg", "-y", "-i", wav_tmp, "-c:a", "libmp3lame", "-b:a", "192k", out_audio], check=True)
    if os.path.exists(wav_tmp):
        os.remove(wav_tmp)
    return "Windows 本機男聲"

def resolve_chapter_image(ch):
    exact = os.path.join(ASSETS_DIR, ch["image"])
    if os.path.exists(exact):
        return exact
    imgs = [
        os.path.join(ASSETS_DIR, fn)
        for fn in sorted(os.listdir(ASSETS_DIR))
        if fn.lower().endswith((".png", ".jpg", ".jpeg"))
    ]
    if not imgs:
        return None
    for p in imgs:
        base = os.path.basename(p)
        if base.startswith(ch["id"] + "_") or base.startswith(ch["id"] + "-"):
            return p
    return imgs[int(ch["id"]) % len(imgs)]

def build_highlight_filters(highlights, dur):
    filters = []
    for (x, y, w, h, s_ratio, e_ratio) in highlights:
        t1 = max(0.0, dur * s_ratio)
        t2 = min(dur, dur * e_ratio)
        if t2 <= t1 + 0.15:
            continue
        en_expr = f"between(t,{t1:.2f},{t2:.2f})"
        filters.append(f"drawbox=x={x}:y={y}:w={w}:h={h}:color=0xfacc15@0.14:t=fill:enable='{en_expr}'")
        filters.append(f"drawbox=x={x}:y={y}:w={w}:h={h}:color=0xfacc15@0.95:t=4:enable='{en_expr}'")
    return filters

def run_ffmpeg(cmd):
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        print("FFMPEG 錯誤輸出：", res.stderr[-800:])
        raise subprocess.CalledProcessError(res.returncode, cmd)

async def main():
    v_codec = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"]
    chibi_path = os.path.join(ASSETS_DIR, "chibi_host.mp4")
    has_chibi = os.path.exists(chibi_path)

    concat_list = os.path.join(OUT_DIR, "concat_v3.txt")
    srt_path = os.path.join(OUT_DIR, "subtitles_v3.srt")
    cur_time = 0.0

    with open(concat_list, "w", encoding="utf-8") as f_list, open(srt_path, "w", encoding="utf-8") as f_srt:
        for idx, ch in enumerate(CHAPTERS, start=1):
            mp3_path = os.path.join(OUT_DIR, f"voice_{ch['id']}.mp3")
            v_info = await generate_male_audio(ch["text"], mp3_path)

            dur = get_duration(mp3_path) + 0.6
            start_str = format_srt_time(cur_time)
            end_str = format_srt_time(cur_time + dur - 0.2)
            f_srt.write(f"{idx}\n{start_str} --> {end_str}\n[{ch['title']}] {ch['text']}\n\n")
            cur_time += dur

            img_path = resolve_chapter_image(ch)
            seg_mp4 = os.path.join(OUT_DIR, f"seg_{ch['id']}.mp4")

            if img_path and os.path.exists(img_path):
                bg_input = ["-loop", "1", "-t", f"{dur:.2f}", "-i", img_path]
            else:
                bg_input = ["-f", "lavfi", "-i", f"color=c=0x0b1220:s=1920x1080:r=25:d={dur:.2f}"]

            hl_list = build_highlight_filters(ch.get("highlights", []), dur)
            hl_chain = ("," + ",".join(hl_list)) if hl_list else ""

            show_chibi = has_chibi and ch.get("chibi_intro_only", False)
            chibi_sec = min(10.0, max(3.0, dur * 0.45))

            print(f"[{ch['id']}/14] {ch['title']} | {v_info} | Q版退場:{'前10秒後隱藏' if show_chibi else '本段不顯示'}")

            if show_chibi:
                fc = (
                    f"[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,"
                    f"pad=1920:1080:(ow-iw)/2:(oh-ih)/2:0x0b1220,fps=25{hl_chain}[bg];"
                    f"[1:v]scale=340:190:force_original_aspect_ratio=decrease,"
                    f"pad=340:190:(ow-iw)/2:(oh-ih)/2:0x0b1220,fps=25[host];"
                    f"[bg][host]overlay=W-w-32:H-h-32:enable='between(t,0,{chibi_sec:.2f})'[v]"
                )
                cmd = [
                    "ffmpeg", "-y", *bg_input,
                    "-stream_loop", "-1", "-t", f"{dur:.2f}", "-i", chibi_path,
                    "-i", mp3_path,
                    "-filter_complex", fc,
                    "-map", "[v]", "-map", "2:a",
                    *v_codec, "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", seg_mp4
                ]
            else:
                fc = (
                    f"[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,"
                    f"pad=1920:1080:(ow-iw)/2:(oh-ih)/2:0x0b1220,fps=25{hl_chain}[v]"
                )
                cmd = [
                    "ffmpeg", "-y", *bg_input, "-i", mp3_path,
                    "-filter_complex", fc,
                    "-map", "[v]", "-map", "1:a",
                    *v_codec, "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", seg_mp4
                ]

            run_ffmpeg(cmd)
            f_list.write(f"file '{seg_mp4.replace(chr(92), '/')}'\n")

    merged_raw = os.path.join(OUT_DIR, "merged_v3_raw.mp4")
    final_mp4 = os.path.join(OUT_DIR, "玩樂生活台股智研_14大功能完整長影片_v3.mp4")

    run_ffmpeg(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c", "copy", merged_raw])

    srt_escaped = srt_path.replace("\\", "/").replace(":", "\\:")
    sub_style = "FontName=Microsoft JhengHei,FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BackColour=&H88000000,BorderStyle=3,Outline=1,MarginV=28"
    sub_res = subprocess.run([
        "ffmpeg", "-y", "-i", merged_raw,
        "-vf", f"subtitles='{srt_escaped}':force_style='{sub_style}'",
        *v_codec, "-pix_fmt", "yuv420p",
        "-c:a", "copy", final_mp4
    ], capture_output=True, text=True, encoding="utf-8", errors="replace")

    if sub_res.returncode != 0:
        run_ffmpeg(["ffmpeg", "-y", "-i", merged_raw, "-c", "copy", final_mp4])

    print("V3 完整長影片已輸出：", final_mp4)

if __name__ == "__main__":
    asyncio.run(main())