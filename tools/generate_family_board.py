#!/usr/bin/env python3
"""Generate Kindle family message board (1072x1448 grayscale PNG).

Reads messages from family/data.json in this repo (written by the
GitHub-backed edit page); falls back to the family-board Worker
/data.json (public read) when the local file is absent,
weather from Open-Meteo (Yuanzhou, Yichun), renders v6 layout: 5 items/person, family fills remaining space.
Checked-item cleanup is handled by the Worker on read: anything checked
before the 07:10 morning update is deleted at that update (mode=morning);
the 18:30 update keeps checked items (mode=evening).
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
def warm_for_day(day):
    """Warm sentence for a date: random from the pool, seeded by date so
    repeated generations on the same day agree (changes at 00:01 with the
    weather update), and never the same as the previous day."""
    import random
    from datetime import date, timedelta
    prev = None
    idx = 0
    d = date(2026, 1, 1)
    while d <= day:
        idx = random.Random(d.toordinal()).randrange(len(WARM))
        if idx == prev:
            idx = (idx + 1) % len(WARM)
        prev = idx
        d += timedelta(days=1)
    return WARM[idx]

WEATHER_CN = {0:"晴",1:"晴间多云",2:"多云",3:"阴",45:"雾",48:"雾",51:"毛毛雨",53:"小雨",55:"小雨",
 56:"冻雨",57:"冻雨",61:"小雨",63:"中雨",65:"大雨",66:"冻雨",67:"冻雨",71:"小雪",73:"中雪",
 75:"大雪",77:"雪",80:"阵雨",81:"阵雨",82:"暴雨",85:"阵雪",86:"阵雪",95:"雷阵雨",96:"雷阵雨",99:"雷阵雨"}

def get_json(url):
    import subprocess, time
    last = None
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "FamilyBoard/1.0", "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            last = e
            time.sleep(1 + i)
    # curl fallback (workers.dev chunked responses can break urllib)
    out = subprocess.run(["curl", "-sf", "--max-time", "20", url],
                         capture_output=True, timeout=30)
    if out.returncode == 0 and out.stdout:
        return json.loads(out.stdout.decode("utf-8"))
    raise last

def fetch_weather():
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
           "&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
           "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code"
           "&timezone=Asia%2FShanghai&forecast_days=4")
    d = get_json(url)
    cur, day = d["current"], d["daily"]
    wind = cur["wind_speed_10m"]
    level = 0 if wind < 1 else 1 if wind < 6 else 2 if wind < 12 else 3 if wind < 20 else 4 if wind < 29 else 5
    today_line = (f"袁州 {WEATHER_CN.get(int(day['weather_code'][0]),'多云')} "
            f"{round(day['temperature_2m_min'][0])}~{round(day['temperature_2m_max'][0])}°C "
            f"湿度{round(cur['relative_humidity_2m'])}% "
            f"降雨概率{round(day['precipitation_probability_max'][0] or 0)}% 风{level}级")
    from datetime import date, timedelta
    parts=[]
    labels=["","",""]
    for i in range(1,4):
        dt=date.fromisoformat(day['time'][i])
        lab=labels[i-1]+f"{dt.month}/{dt.day}"
        parts.append(f"{lab} {WEATHER_CN.get(int(day['weather_code'][i]),'多云')}"
                     f"{round(day['temperature_2m_min'][i])}~{round(day['temperature_2m_max'][i])}° "
                     f"{round(day['precipitation_probability_max'][i] or 0)}%")
    return today_line, " · ".join(parts)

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
    avail = w - 48 - (tw + 10 if t else 0)
    raw = item.get("text", "")
    # shrink font a bit for long items before truncating
    size = fnt.size
    while size > 25 and draw.textlength(raw, font=font(size)) > avail:
        size -= 2
    if size != fnt.size:
        fnt = font(size)
    text = truncate(draw, raw, fnt, avail)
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
    # mode: explicit argv[2] wins; auto = morning only in the 06:30-07:10
    # window (generation may start slightly early). At/after 07:10 the
    # Worker's lazy cutoff already deletes pre-07:10 checks and keeps
    # later ones, so evening mode is correct for 18:30 and manual runs.
    mode = sys.argv[2] if len(sys.argv) > 2 else None
    if mode not in ("morning", "evening"):
        mins = now.hour * 60 + now.minute
        mode = "morning" if 6 * 60 + 30 <= mins < 7 * 60 + 10 else "evening"
    print(f"mode={mode}")
    state = None
    # GitHub-backed storage: family/data.json next to the repo root
    # (this script lives in tools/ in the repo, family-board/ locally).
    for cand in (Path(__file__).resolve().parent.parent / "family" / "data.json",
                 Path("family/data.json")):
        if cand.is_file():
            try:
                state = json.loads(cand.read_text(encoding="utf-8"))
                print(f"data source: {cand}")
                break
            except Exception as e:
                print(f"local data read failed ({cand}): {e}", file=sys.stderr)
    if state is None:
        try:
            state = get_json(BASE + "/data.json?mode=" + mode)
        except Exception as e:
            print(f"data fetch failed: {e}", file=sys.stderr)
            state = {"sections": {}, "updated": {}}
    try:
        weather, weather_future = fetch_weather()
    except Exception as e:
        print(f"weather failed: {e}", file=sys.stderr)
        weather, weather_future = "袁州 天气暂缺", ""
    sections = state.get("sections", {})
    updated = state.get("updated", {})

    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    M = 42
    # Header
    week = "一二三四五六日"[now.weekday()]
    d.text((M, 28), f"{now.month}月{now.day}日 星期{week}", font=font(58, True), fill=0)
    gen = now.strftime("%H:%M") + " 更新"
    d.text((W - M - d.textlength(gen, font=font(26)), 44), gen, font=font(26), fill=120)
    d.text((M, 98), weather, font=font(35), fill=0)
    if weather_future:
        d.text((M, 142), weather_future, font=font(30), fill=60)
    d.line([M, 184, W - M, 184], fill=0, width=3)

    # 2x2 message grid
    gap = 18
    cell_w = (W - 2 * M - gap) // 2
    cell_h = 316
    top = 198
    for idx, (key, name) in enumerate(NAMES):
        cx = M + (idx % 2) * (cell_w + gap)
        cy = top + (idx // 2) * (cell_h + gap)
        d.rounded_rectangle([cx, cy, cx + cell_w, cy + cell_h], radius=18, outline=0, width=3)
        d.rounded_rectangle([cx, cy, cx + cell_w, cy + 56], radius=18, fill=0)
        d.rectangle([cx, cy + 36, cx + cell_w, cy + 56], fill=0)
        d.text((cx + 22, cy + 6), name, font=font(38, True), fill=255)
        upd = updated.get(key)
        label = ""
        if upd:
            label = fmt_item_time(upd, today)
        if label:
            d.text((cx + cell_w - 20 - d.textlength(label, font=font(26)), cy + 14),
                   label, font=font(26), fill=255)
        items = (sections.get(key) or [])[:5]
        for i in range(5):
            iy = cy + 68 + i * 48
            if i < len(items):
                draw_item(d, cx + 22, iy, cell_w - 44, items[i], today, font(33), font(22))
            else:
                d.rectangle([cx + 22, iy + 6, cx + 52, iy + 36], outline=170, width=3)
                for dx in range(cx + 72, cx + cell_w - 30, 26):
                    d.line([dx, iy + 24, dx + 14, iy + 24], fill=190, width=2)

    # Menu / reminder two columns
    my = top + 2 * cell_h + gap + 14
    box_h = 112
    def text_lines(val):
        if isinstance(val, dict):
            val = val.get("text", "")
        if not val:
            return []
        return [ln.strip() for ln in str(val).splitlines() if ln.strip()]
    def wrap2(lines, fnt, max_w):
        out = []
        for ln in lines:
            while ln and len(out) < 2:
                if d.textlength(ln, font=fnt) <= max_w:
                    out.append(ln); break
                cut = len(ln)
                while cut > 1 and d.textlength(ln[:cut], font=fnt) > max_w:
                    cut -= 1
                out.append(ln[:cut]); ln = ln[cut:]
            if len(out) >= 2:
                break
        if len(out) == 2 and lines and d.textlength("".join(lines), font=fnt) > sum(d.textlength(x, font=fnt) for x in out):
            out[1] = truncate(d, out[1] + "…", fnt, max_w)
        return out
    for idx, (title, val) in enumerate([("今日菜单", state.get("menu")), ("明天提醒", state.get("reminder"))]):
        bx = M + idx * (cell_w + gap)
        d.rounded_rectangle([bx, my, bx + cell_w, my + box_h], radius=14, outline=0, width=3)
        d.text((bx + 20, my + 10), title, font=font(32, True), fill=0)
        lines = wrap2(text_lines(val), font(29), cell_w - 40)
        if lines:
            for i, ln in enumerate(lines[:2]):
                d.text((bx + 20, my + 50 + i * 32), ln, font=font(29), fill=0)
        else:
            for i in range(2):
                yy = my + 66 + i * 32
                for dx in range(bx + 20, bx + cell_w - 30, 26):
                    d.line([dx, yy, dx + 14, yy], fill=190, width=2)

    # Family items: fill all remaining space (capacity 8 rows)
    fy = my + box_h + 14
    d.rectangle([M, fy, W - M, fy + 54], fill=0)
    d.text((M + 22, fy + 7), "家庭事项", font=font(37, True), fill=255)
    fy += 66
    fam = (sections.get("family") or [])[:8]
    warm_y = H - 60
    rows = 8
    row_h = (warm_y - 30 - fy) // rows
    for i in range(rows):
        iy = fy + i * row_h
        if i < len(fam):
            draw_item(d, M + 6, iy, W - 2 * M - 12, fam[i], today, font(33), font(23))
        else:
            d.rectangle([M + 6, iy + 5, M + 34, iy + 33], outline=170, width=3)
            for dx in range(M + 54, W - M - 30, 26):
                d.line([dx, iy + 20, dx + 14, iy + 20], fill=190, width=2)
    d.line([M, warm_y - 22, W - M, warm_y - 22], fill=0, width=2)
    warm = warm_for_day(today)
    d.text(((W - d.textlength(warm, font=font(36))) / 2, warm_y), warm, font=font(36), fill=0)
    img.save(out)
    print(f"saved {out} {img.size} weather={weather} warm={warm}")

if __name__ == "__main__":
    main()
