import asyncio
import os
import subprocess
import edge_tts

BASE_DIR = r"D:\Users\0000\Desktop\tw-stock-ai-radar\video_studio"
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
OUT_DIR = os.path.join(BASE_DIR, "output")
os.makedirs(OUT_DIR, exist_ok=True)

VOICES = ["zh-TW-YunJheNeural", "zh-TW-HsiaoChenNeural", "zh-CN-YunxiNeural"]

SCENES = [
    {
        "id": "01",
        "image": "01_intro.png",
        "text": "大家好，我是林顧問！今天帶大家用一分鐘認識玩樂生活台股智研，把盤面、籌碼與大數據風險研判放進同一張工作台。"
    },
    {
        "id": "02",
        "image": "02_overview.png",
        "text": "在總覽頁面上方，您可以直接切換自選標的，並搭配三十秒自動更新，同時對照主K線支撐壓力與三大法人多空能量。"
    },
    {
        "id": "03",
        "image": "03_bigdata.png",
        "text": "大數據整合風險評估會拆解財經數據、公開新聞與市場傳聞，算出上漲、下跌與震盪機率，並給出整合風險指數與逐條事件評筆。"
    },
    {
        "id": "04",
        "image": "04_twotier.png",
        "text": "操作上分成兩層：想看基準事件與盤面重算，點重新執行AI研判；想納入即時動態融合估算，點立即執行A加B即時抓取與AI估算。"
    },
    {
        "id": "05",
        "image": "05_outro.png",
        "text": "無論是本機端啟動伺服器，或是在瀏覽器檢視，都能快速完成標的研判。以上量化指標僅供研究參考，投資請依自身風險承受度審慎評估。"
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

def make_fallback_mp3(text, mp3_path):
    approx_sec = max(3.5, len(text) * 0.22)
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=mono",
        "-t", f"{approx_sec:.2f}", "-c:a", "libmp3lame", "-b:a", "128k", mp3_path
    ], check=True)

async def save_with_retry(text, mp3_path):
    for voice in VOICES:
        for attempt in range(2):
            try:
                communicate = edge_tts.Communicate(text, voice, rate="+5%")
                await communicate.save(mp3_path)
                if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 500:
                    return True
            except Exception:
                await asyncio.sleep(1.5)
    make_fallback_mp3(text, mp3_path)
    return False

async def generate_tts():
    for sc in SCENES:
        mp3_path = os.path.join(OUT_DIR, f"voice_{sc['id']}.mp3")
        ok = await save_with_retry(sc["text"], mp3_path)
        status = "線上語音成功" if ok else "改用備援音檔"
        print(f"[{sc['id']}] {status}: {mp3_path}")

def build_video():
    asyncio.run(generate_tts())
    chibi_path = os.path.join(ASSETS_DIR, "chibi_host.mp4")
    has_chibi = os.path.exists(chibi_path)

    concat_list = os.path.join(OUT_DIR, "concat.txt")
    srt_path = os.path.join(OUT_DIR, "subtitles.srt")
    cur_time = 0.0

    with open(concat_list, "w", encoding="utf-8") as f_list, open(srt_path, "w", encoding="utf-8") as f_srt:
        for idx, sc in enumerate(SCENES, start=1):
            mp3_path = os.path.join(OUT_DIR, f"voice_{sc['id']}.mp3")
            img_path = os.path.join(ASSETS_DIR, sc["image"])
            seg_mp4 = os.path.join(OUT_DIR, f"seg_{sc['id']}.mp4")

            dur = get_duration(mp3_path) + 0.6
            start_str = format_srt_time(cur_time)
            end_str = format_srt_time(cur_time + dur - 0.2)
            f_srt.write(f"{idx}\n{start_str} --> {end_str}\n{sc['text']}\n\n")
            cur_time += dur

            if not os.path.exists(img_path):
                bg_input = ["-f", "lavfi", "-i", f"color=c=0x0f172a:s=1920x1080:d={dur}"]
            else:
                bg_input = ["-loop", "1", "-t", str(dur), "-i", img_path]

            if has_chibi:
                cmd = [
                    "ffmpeg", "-y",
                    *bg_input,
                    "-stream_loop", "-1", "-t", str(dur), "-i", chibi_path,
                    "-i", mp3_path,
                    "-filter_complex",
                    "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:0x0f172a[bg];"
                    "[1:v]scale=380:-1[host];"
                    "[bg][host]overlay=W-w-36:H-h-36:shortest=1[v]",
                    "-map", "[v]", "-map", "2:a",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", seg_mp4
                ]
            else:
                cmd = [
                    "ffmpeg", "-y",
                    *bg_input,
                    "-i", mp3_path,
                    "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:0x0f172a",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", seg_mp4
                ]

            subprocess.run(cmd, check=True)
            f_list.write(f"file '{seg_mp4.replace(chr(92), '/')}'\n")

    merged_no_sub = os.path.join(OUT_DIR, "merged_raw.mp4")
    final_mp4 = os.path.join(OUT_DIR, "玩樂生活台股智研_16x9完整介紹.mp4")

    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c", "copy", merged_no_sub], check=True)

    srt_escaped = srt_path.replace("\\", "/").replace(":", "\\:")
    sub_style = "FontName=Microsoft JhengHei,FontSize=24,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BackColour=&H80000000,BorderStyle=3,Outline=1,MarginV=35"
    subprocess.run([
        "ffmpeg", "-y", "-i", merged_no_sub,
        "-vf", f"subtitles='{srt_escaped}':force_style='{sub_style}'",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "copy", final_mp4
    ], check=True)

    print("完整影片已生成：", final_mp4)

if __name__ == "__main__":
    build_video()