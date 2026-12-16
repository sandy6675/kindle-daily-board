#!/usr/bin/env python3
"""Generate Kindle family message board (1072x1448 grayscale PNG).

Fetches messages from the family-board Worker /data.json (public read),
weather from Open-Meteo (Yuanzhou, Yichun), renders like preview v5.
Checked-item cleanup (delete next morning) is handled by the Worker on read.
"""
from __future__ import annotations
import json, sys, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont

W, H = 1072, 1448
TZ = ZoneInfo("Asia/Shanghai")
BASE = "https://family-board.leon6675.workers.dev"
LAT, LON = 27.8043, 114.383  # Yuanzhou, Yichun (same as existing board config)
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
NAMES = [("ba", "爸"), ("ma", "妈"), ("jie", "姐"), ("di", "弟")]
WARM = [
    "天冷了，汤在炉头，回家总有一碗热的。",
    "日子慢慢过，家人都在，就是好日子。",
    "出门记得带伞，回家记得说一声。",
    "一家人吃饭，就是一天最好的时候。",
    "累了就早点睡，明天又是新的一天。",
    "互相惦记着，家就一直是暖的。",
    "小事别往心里去，饭要好好吃。",
    "灯亮着的地方，就是回家的方向。",
    "身体是自己的，熬夜要适可而止。",
    "有话好好说，有事一起商量。",
    "冬天再冷，屋里有笑声就不冷。",
    "记得喝水，记得活动，记得开心。",
    "一家人整整齐齐，比什么都强。",
    "忙归忙，别忘了给家里打个电话。",
    "热饭热菜，胜过千言万语。",
    "今天的烦恼，就留在今天吧。",
    "慢慢来，日子长着呢。",
    "出门在外，平安就是福。",
    "家里有人等，心里就有底。",
    "多笑笑，运气自然来。",
    "衣服穿暖和，饭菜吃热乎。",
    "有空一起散散步，说说话。",
    "难事一起扛，就不难了。",
    "早睡早起，精神百倍。",
    "感恩每一天，平平安安。",
    "家和万事兴，先从好好吃饭开始。",
    "别忘了夸夸身边的人。",
    "风雨再大，家是最稳的港湾。",
    "心宽一寸，路宽一丈。",
    "今晚的月亮，替我向家人问好。",
    "把日子过成喜欢的样子。",
]
WEATHER_CN = {0:"晴",1:"晴间多云",2:"多云",3:"阴",45:"雾",48:"雾",51:"毛毛雨",53:"小雨",55:"小雨",
 56:"冻雨",57:"冻雨",61:"小雨",63:"中雨",65:"大雨",66:"冻雨",67:"冻雨",71:"小雪",73:"中雪",
 75:"大雪",77:"雪",80:"阵雨",81:"阵雨",82:"暴雨",85:"阵雪",86:"阵雪",95:"雷阵雨",96:"雷阵雨",99:"雷阵雨"}

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "FamilyBoard/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))

def fetch_weather():
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
           "&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
           "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code"
           "&timezone=Asia%2FShanghai&forecast_days=1")
    d = get_json(url)
    cur, day = d["current"], d["daily"]
    wind = cur["wind_speed_10m"]
    level = 0 if wind < 1 else 1 if wind < 6 else 2 if wind < 12 else 3 if wind < 20 else 4 if wind < 29 else 5
    return (f"袁州 {WEATHER_CN.get(int(day['weather_code'][0]),'多云')} "
            f"{round(day['temperature_2m_min'][0])}~{round(day['temperature_2m_max'][0])}°C "
            f"湿度{round(cur['relative_humidity_2m'])}% "
            f"降雨概率{round(day['precipitation_probability_max'][0] or 0)}% 风{level}级")

def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)

def truncate(draw, text, fnt, max_w):
    if draw.textlength(text, font=fnt) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=fnt) > max_w:
        text = text[:-1]
    return text + "…"

def fmt_item_time(iso, today):
    if not iso:
        return ""
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TZ)
    except Exception:
        return ""
    if d.date() == today:
        return d.strftime("%H:%M")
    return f"{d.month}.{d.day} {d.strftime('%H:%M')}"

def draw_item(draw, x, y, w, item, today, fnt, fnt_time):
    done = bool(item.get("done"))
    gray = 140 if done else 0
    # checkbox
    draw.rectangle([x, y + 6, x + 30, y + 36], outline=gray, width=3)
    if done:
        draw.line([x + 5, y + 21, x + 13, y + 31], fill=gray, width=4)
        draw.line([x + 13, y + 31, x + 27, y + 10], fill=gray, width=4)
    t = fmt_item_time(item.get("createdAt"), today)
    tw = draw.textlength(t, font=fnt_time) if t else 0
    text = truncate(draw, item.get("text", ""), fnt, w - 48 - (tw + 10 if t else 0))
    draw.text((x + 48, y), text, font=fnt, fill=gray)
    if done:
        twd = draw.textlength(text, font=fnt)
        draw.line([x + 48, y + 24, x + 48 + twd, y + 24], fill=gray, width=2)
    if t:
        draw.text((x + w - tw, y + 8), t, font=fnt_time, fill=120)

def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("family-board.png")
    now = datetime.now(TZ)
    today = now.date()
    try:
        state = get_json(BASE + "/data.json")
    except Exception as e:
        print(f"data fetch failed: {e}", file=sys.stderr)
        state = {"sections": {}, "updated": {}}
    try:
        weather = fetch_weather()
    except Exception as e:
        print(f"weather failed: {e}", file=sys.stderr)
        weather = "袁州 天气暂缺"
    sections = state.get("sections", {})
    updated = state.get("updated", {})

    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    M = 42
    # Header
    week = "一二三四五六日"[now.weekday()]
    d.text((M, 36), f"{now.month}月{now.day}日 星期{week}", font=font(58, True), fill=0)
    gen = now.strftime("%H:%M") + " 更新"
    d.text((W - M - d.textlength(gen, font=font(26)), 52), gen, font=font(26), fill=120)
    d.text((M, 116), weather, font=font(36), fill=0)
    d.line([M, 172, W - M, 172], fill=0, width=3)

    # 2x2 message grid
    gap = 22
    cell_w = (W - 2 * M - gap) // 2
    cell_h = 308
    top = 196
    for idx, (key, name) in enumerate(NAMES):
        cx = M + (idx % 2) * (cell_w + gap)
        cy = top + (idx // 2) * (cell_h + gap)
        d.rounded_rectangle([cx, cy, cx + cell_w, cy + cell_h], radius=18, outline=0, width=3)
        d.rounded_rectangle([cx, cy, cx + cell_w, cy + 64], radius=18, fill=0)
        d.rectangle([cx, cy + 40, cx + cell_w, cy + 64], fill=0)
        d.text((cx + 22, cy + 8), name, font=font(40, True), fill=255)
        upd = updated.get(key)
        label = ""
        if upd:
            label = ("爸代写 " if key == "di" else "") + fmt_item_time(upd, today)
        if label:
            d.text((cx + cell_w - 20 - d.textlength(label, font=font(26)), cy + 18),
                   label, font=font(26), fill=255)
        items = (sections.get(key) or [])[:4]
        for i in range(4):
            iy = cy + 84 + i * 56
            if i < len(items):
                draw_item(d, cx + 22, iy, cell_w - 44, items[i], today, font(33), font(22))
            else:
                d.rectangle([cx + 22, iy + 6, cx + 52, iy + 36], outline=170, width=3)
                for dx in range(cx + 72, cx + cell_w - 30, 26):
                    d.line([dx, iy + 24, dx + 14, iy + 24], fill=190, width=2)

    # Family items
    fy = top + 2 * cell_h + gap + 26
    d.rectangle([M, fy, W - M, fy + 58], fill=0)
    d.text((M + 22, fy + 8), "家庭事项", font=font(38, True), fill=255)
    fy += 78
    fam = (sections.get("family") or [])[:8]
    # fill remaining space: distribute rows between fy and warm line
    warm_y = H - 108
    rows = max(len(fam), 6)
    row_h = min(64, max(48, (warm_y - 36 - fy) // rows))
    for i in range(rows):
        iy = fy + i * row_h
        if i < len(fam):
            draw_item(d, M + 6, iy, W - 2 * M - 12, fam[i], today, font(36), font(24))
        else:
            d.rectangle([M + 6, iy + 6, M + 36, iy + 36], outline=170, width=3)
            for dx in range(M + 56, W - M - 30, 26):
                d.line([dx, iy + 24, dx + 14, iy + 24], fill=190, width=2)
    d.line([M, warm_y - 28, W - M, warm_y - 28], fill=0, width=2)
    warm = WARM[now.timetuple().tm_yday % len(WARM)]
    d.text(((W - d.textlength(warm, font=font(38))) / 2, warm_y), warm, font=font(38), fill=0)
    img.save(out)
    print(f"saved {out} {img.size} weather={weather} warm={warm}")

if __name__ == "__main__":
    main()
