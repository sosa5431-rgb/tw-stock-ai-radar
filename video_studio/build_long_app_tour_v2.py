import asyncio
import os
import subprocess
import edge_tts

BASE_DIR = r"D:\Users\0000\Desktop\tw-stock-ai-radar\video_studio"
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
OUT_DIR = os.path.join(BASE_DIR, "output_long_v2")
os.makedirs(OUT_DIR, exist_ok=True)

# 強制鎖定男性旁白語音，避免跳成女聲
MALE_VOICES = ["zh-TW-YunJheNeural", "zh-CN-YunxiNeural", "zh-CN-YunjianNeural"]

# highlights 格式：(x, y, w, h, 開始比例, 結束比例) —— 以 1920x1080 畫布為基準
# 左側導覽列大致在 x=18~340；右側內容區大致在 x=360~1880
CHAPTERS = [
    {
        "id": "00",
        "title": "00 開場：玩樂生活台股智研",
        "image": "00_opening.png",
        "chibi_intro_only": True,
        "text": "大家好，我是林顧問！歡迎來到玩樂生活台股智研。這是一套以全球大數據、風險與價值評估為核心的台股研判工作台，整合即時脈動、技術、籌碼、基本面、策略回測與事件風險分析，協助您先控風險、再看價值與動能。",
        "highlights": [
            (20, 20, 320, 95, 0.25, 0.55),
            (380, 120, 1480, 820, 0.55, 0.95)
        ]
    },
    {
        "id": "01",
        "title": "01 總覽",
        "image": "01_overview.png",
        "chibi_intro_only": False,
        "text": "第一個項目是總覽。這裡是每日看盤的第一視角總控台，匯聚全球宏觀風險、台美股指數、個股即時行情與綜合評分，並整合主K線二十日支撐壓力與法人籌碼多空能量兩大圖表，讓您一頁掌握多空格局。",
        "highlights": [
            (18, 130, 320, 58, 0.05, 0.25),
            (380, 120, 1480, 220, 0.25, 0.52),
            (380, 360, 720, 560, 0.52, 0.76),
            (1120, 360, 740, 560, 0.76, 0.96)
        ]
    },
    {
        "id": "02",
        "title": "02 主力動能",
        "image": "02_momentum.png",
        "chibi_intro_only": False,
        "text": "第二個項目是主力動能。聚焦成交量變化、量價配合度與短中長均線排列，協助您辨識行情是否有實質成交量支撐，區分帶量突破與無量反彈，避免在動能衰竭的轉折點追高殺低。",
        "highlights": [
            (18, 192, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "03",
        "title": "03 K線工作台",
        "image": "03_kline.png",
        "chibi_intro_only": False,
        "text": "第三個項目是K線工作台。提供進階技術圖表與畫線分析空間，支援多週期K線檢視、趨勢線與支撐壓力標記，適合細看價格結構與關鍵關卡攻防，把技術型態轉化為明確的波段進出場參考。",
        "highlights": [
            (18, 254, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "04",
        "title": "04 產業星鏈",
        "image": "04_supplychain.png",
        "chibi_intro_only": False,
        "text": "第四個項目是產業星鏈。完整梳理標的所屬的上下游供應鏈、關鍵零組件與同業關聯網路。當單一公司出現訂單或產能變化時，能快速查閱關聯廠商連動，判斷是族群共振還是單兵表現。",
        "highlights": [
            (18, 316, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "05",
        "title": "05 產業比較",
        "image": "05_peercompare.png",
        "chibi_intro_only": False,
        "text": "第五個項目是產業比較。將目標個股與同產業標的放在同一把尺上進行多維度評分與橫向對照，避免只看單一股票的優缺點，透過同業比較找出族群中體質、估值與動能兼具的強勢標的。",
        "highlights": [
            (18, 378, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "06",
        "title": "06 基本面",
        "image": "06_fundamental.png",
        "chibi_intro_only": False,
        "text": "第六個項目是基本面。呈現公司營運體質、營收與獲利趨勢、業務結構與內在價值評估重點，直接回答這家公司賺不賺錢、體質穩不穩健，協助中長線布局時過濾基本面惡化的標的。",
        "highlights": [
            (18, 440, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "07",
        "title": "07 財報估值",
        "image": "07_valuation.png",
        "chibi_intro_only": False,
        "text": "第七個項目是財報估值。專注於本益比PE、股價淨值比PB及歷史估值高低位階對照，協助判斷目前股價相對於獲利與淨值是偏貴、合理還是便宜，作為評估安全邊際與分批承接的重要依據。",
        "highlights": [
            (18, 502, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "08",
        "title": "08 籌碼風險",
        "image": "08_chips.png",
        "chibi_intro_only": False,
        "text": "第八個項目是籌碼風險。追蹤外資、投信、自營商買賣超動向、法人籌碼集中度與潛在鬆動風險，幫助您看清市場大資金流向與法人態度轉折，降低逆勢對作的籌碼風險。",
        "highlights": [
            (18, 564, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "09",
        "title": "09 風險價值研判",
        "image": "09_riskvalue.png",
        "chibi_intro_only": False,
        "text": "第九個項目是風險價值研判。將風險承受度、報酬潛力與各項評估分數收斂為決策建議，協助您把零散的技術、籌碼與估值訊號整合成可執行的框架，判斷該積極進攻、區間操作或保守觀望。",
        "highlights": [
            (18, 626, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "10",
        "title": "10 新聞快訊",
        "image": "10_news.png",
        "chibi_intro_only": False,
        "text": "第十個項目是新聞快訊。即時彙整與標的及市場相關的線上新聞動態，讓您第一時間掌握突發消息、法說財報快訊與政策動向，減少資訊落差並迅速評估對股價的潛在影響。",
        "highlights": [
            (18, 688, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "11",
        "title": "11 持倉警示",
        "image": "11_alerts.png",
        "chibi_intro_only": False,
        "text": "第十一個項目是持倉警示。圍繞部位控管、停損線、停利目標與風險警示條件設定，在行情波動加劇時提供紀律提醒，協助事先規劃出場條件與風險上限，避免情緒化扛單。",
        "highlights": [
            (18, 750, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "12",
        "title": "12 策略回測",
        "image": "12_backtest.png",
        "chibi_intro_only": False,
        "text": "第十二個項目是策略回測。針對進出場交易規則進行歷史資料模擬驗證與績效統計，用歷史走勢檢驗策略勝率、報酬與最大回撤表現，讓交易邏輯經過數據驗證後再實際應用。",
        "highlights": [
            (18, 812, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "13",
        "title": "13 任務報告",
        "image": "13_report.png",
        "chibi_intro_only": False,
        "text": "第十三個項目是任務報告。針對您的自選股清單進行批次掃描與重點彙整，當關注標的較多時，省去逐檔手動點開比對的時間，快速產出結構化摘要，大幅提升盤後複盤效率。",
        "highlights": [
            (18, 874, 320, 58, 0.05, 0.25),
            (380, 160, 1480, 760, 0.25, 0.96)
        ]
    },
    {
        "id": "14",
        "title": "14 大數據整合風險評估",
        "image": "14_bigdata.png",
        "chibi_intro_only": False,
        "text": "最後壓軸是大數據整合風險評估。整合財經數據、公開新聞、產業消息與市場傳聞，算出上漲、下跌與震盪機率及整合風險指數，並產出深度嚴格事件評筆，同時支援基準重算與A加B即時抓取雙層模式。以上指標僅供研究參考，投資請審慎評估風險。",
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
    # 優先挑選 Windows 內建男性語音（如 Danny / David / 志明等男聲）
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
    # 每次重跑皆重新產生，確保全段皆為一致男性語音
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
    # 為每個區段產生淡入淡出亮框（半透明暖金填充 + 亮黃外框），避免背景一直放大縮小
    filters = []
    for (x, y, w, h, s_ratio, e_ratio) in highlights:
        t1 = max(0.0, dur * s_ratio)
        t2 = min(dur, dur * e_ratio)
        if t2 <= t1 + 0.15:
            continue
        en_expr = f"between(t,{t1:.2f},{t2:.2f})"
        # 內層微亮填色 + 外框線條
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

    concat_list = os.path.join(OUT_DIR, "concat_v2.txt")
    srt_path = os.path.join(OUT_DIR, "subtitles_v2.srt")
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

            # 固定 1920x1080 畫面，不對底圖做反覆放大縮小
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
                # 僅在開場前約 10 秒顯示右下角 Q 版林顧問，之後自動消失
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

    merged_raw = os.path.join(OUT_DIR, "merged_v2_raw.mp4")
    final_mp4 = os.path.join(OUT_DIR, "玩樂生活台股智研_14大功能完整長影片_v2.mp4")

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

    print("V2 完整長影片已輸出：", final_mp4)

if __name__ == "__main__":
    asyncio.run(main())