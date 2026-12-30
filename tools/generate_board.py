#!/usr/bin/env python3
"""Build a static, no-AI Kindle daily board from public RSS and Open-Meteo."""
from __future__ import annotations
import html, json, re, sys, time, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
TZ = ZoneInfo(CFG.get('timezone', 'Asia/Shanghai'))
W, H = 1072, 1448
FONT_REG = CFG.get('font_regular', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
FONT_BOLD = CFG.get('font_bold', '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc')
SOURCES = [
    # Broad international-news pool. Selection below favors different publishers.
    ('BBC World', 'https://feeds.bbci.co.uk/news/world/rss.xml', 'world'),
    ('Reuters World', 'https://news.google.com/rss/search?q=when:36h+site:reuters.com/world&ceid=US:en&hl=en-US&gl=US', 'world'),
    ('AP News', 'https://news.google.com/rss/search?q=when:36h+site:apnews.com&ceid=US:en&hl=en-US&gl=US', 'world'),
    ('The Guardian World', 'https://www.theguardian.com/world/rss', 'world'),
    ('The Washington Post', 'https://feeds.washingtonpost.com/rss/world', 'world'),
    ('The New Yorker', 'https://www.newyorker.com/feed/news', 'world'),
    ('The Economist', 'https://news.google.com/rss/search?q=when:36h+site:economist.com/international&ceid=US:en&hl=en-US&gl=US', 'world'),
    ('Bloomberg', 'https://feeds.bloomberg.com/politics/news.rss', 'world'),
    ('The New York Times', 'https://rss.nytimes.com/services/xml/rss/nyt/World.xml', 'world'),
    ('Financial Times', 'https://www.ft.com/world?format=rss', 'world'),
    # Finance pool supplies the dedicated FINANCE headline (Huang, 2026-12-31:
    # news is 3 WORLD + 1 FINANCE + 1 AI). Same publisher families as above.
    ('BBC Business', 'https://feeds.bbci.co.uk/news/business/rss.xml', 'finance'),
    ('Reuters Business', 'https://news.google.com/rss/search?q=when:36h+site:reuters.com/business&ceid=US:en&hl=en-US&gl=US', 'finance'),
    ('Reuters Markets', 'https://news.google.com/rss/search?q=when:36h+site:reuters.com/markets&ceid=US:en&hl=en-US&gl=US', 'finance'),
    ('The Guardian Business', 'https://www.theguardian.com/business/rss', 'finance'),
    ('Bloomberg Markets', 'https://feeds.bloomberg.com/markets/news.rss', 'finance'),
    ('Financial Times Companies', 'https://www.ft.com/companies?format=rss', 'finance'),
    ('The New York Times Business', 'https://rss.nytimes.com/services/xml/rss/nyt/Business.xml', 'finance'),
    # Technology pool supplies the dedicated AI headline.
    ('BBC Technology', 'https://feeds.bbci.co.uk/news/technology/rss.xml', 'tech'),
    ('Reuters Technology', 'https://news.google.com/rss/search?q=when:36h+site:reuters.com/technology&ceid=US:en&hl=en-US&gl=US', 'tech'),
    ('The Guardian Technology', 'https://www.theguardian.com/technology/rss', 'tech'),
    ('Bloomberg Technology', 'https://feeds.bloomberg.com/technology/news.rss', 'tech'),
    ('The New York Times Technology', 'https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml', 'tech'),
    ('Financial Times Technology', 'https://www.ft.com/technology?format=rss', 'tech'),
]
AI_RE = re.compile(r'\b(ai|artificial intelligence|openai|chatgpt|claude|gemini|llm|machine learning|deep learning|robotics|nvidia|chipmaker|semiconductor)\b', re.I)
# Google News site: searches (Reuters above) can surface off-section stories,
# so the FINANCE pick prefers an explicit finance signal in title/summary.
FINANCE_RE = re.compile(r'\b(market|markets|stock|stocks|shares|share price|wall street|dow|nasdaq|s&p|ftse|nikkei|hang seng|fed|federal reserve|central bank|interest rate|inflation|economy|economic|gdp|bank|banks|oil|gold|dollar|euro|yen|yuan|currency|earnings|profit|profits|revenue|trade|tariff|tariffs|investor|investors|bond|bonds|yield|yields|jobs report|unemployment|retail sales|consumer spending|housing|mortgage|ipo|merger|acquisition|antitrust|regulator|oil prices|gas prices)\b', re.I)


def get(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': 'KindleDailyBoard/1.0 (+https://github.com/sandy6675/kindle-daily-board)', 'Accept': '*/*'})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read(2_000_000)


def clean(value: str) -> str:
    value = re.sub(r'<[^>]+>', ' ', value or '')
    value = html.unescape(value)
    return re.sub(r'\s+', ' ', value).strip()


def parse_date(value: str) -> datetime | None:
    if not value:
        return None
    try:
        d = parsedate_to_datetime(value)
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(timezone.utc)
    except Exception:
        try:
            return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(timezone.utc)
        except Exception:
            return None


def fetch_news(now: datetime) -> tuple[list[dict], list[dict]]:
    items: list[dict] = []
    errors = []
    for source, url, category in SOURCES:
        try:
            root = ET.fromstring(get(url))
            for node in root.findall('.//item'):
                title = clean(node.findtext('title', default=''))
                desc = clean(node.findtext('description', default=''))
                link = clean(node.findtext('link', default=''))
                date_raw = node.findtext('pubDate', default='')
                if not date_raw:
                    date_raw = node.findtext('{http://purl.org/dc/elements/1.1/}date', default='')
                published = parse_date(date_raw)
                if not title or not link:
                    continue
                if published and published < now - timedelta(hours=36):
                    continue
                items.append({'title': title, 'summary': desc, 'link': link, 'source': source,
                              'category': category, 'published': published.isoformat() if published else ''})
        except Exception as exc:
            errors.append({'source': source, 'error': str(exc)[:180]})
    # De-duplicate across syndication feeds using normalized title tokens.
    unique, seen = [], set()
    for item in sorted(items, key=lambda x: x['published'], reverse=True):
        key = re.sub(r'[^a-z0-9]+', ' ', item['title'].lower()).strip()
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    world = [x for x in unique if x['category'] == 'world']
    finance = [x for x in unique if x['category'] == 'finance']
    tech = [x for x in unique if x['category'] == 'tech']
    ai = [x for x in tech if AI_RE.search(x['title'] + ' ' + x['summary'])]

    # Huang, 2026-12-31: 3 WORLD + 1 FINANCE + 1 AI, in that order.
    # Spread WORLD headlines across publishers first, so one busy feed cannot
    # occupy the whole section. Then fill remaining slots by recency.
    selected = []
    world_sources = list(dict.fromkeys(x['source'] for x in world))
    for source in world_sources:
        candidate = next((x for x in world if x['source'] == source and x not in selected), None)
        if candidate and len(selected) < 3:
            selected.append(candidate)
    selected += [x for x in world if x not in selected][:3-len(selected)]

    # One dedicated FINANCE story, most recent with an explicit finance
    # signal preferred (pools are already deduped across categories by
    # normalized title above); any finance-pool story is the fallback.
    finance_signal = [x for x in finance if FINANCE_RE.search(x['title'] + ' ' + x['summary'])]
    selected += [x for x in (finance_signal or finance) if x not in selected][:1]

    # One dedicated AI story, preferably with an explicit AI signal; a tech
    # story without one is labelled AI/TECH, not AI (see build_image).
    ai_pick = (ai or tech)[:1]
    selected += [x for x in ai_pick if x not in selected]

    # Fallback: if a pool came up empty, fill from the other pools. Labels
    # stay truthful because they derive from each item's own category, and
    # the stable sort below keeps WORLD before FINANCE before AI/TECH.
    if len(selected) < 5:
        selected += [x for x in unique if x not in selected][:5-len(selected)]
    rank = {'world': 0, 'finance': 1, 'tech': 2}
    selected.sort(key=lambda x: rank.get(x['category'], 3))
    for item in selected:
        item['is_ai'] = bool(AI_RE.search(item['title'] + ' ' + item['summary']))
    return selected[:5], errors

def apply_pinned_headline(news: list[dict], local_now: datetime) -> list[dict]:
    """Pin data/headline.json first on its show_on local date only.

    Huang can pin a headline the RSS pools would miss (e.g. a Reuters
    business story, since the Reuters source only searches /world).
    Total stays five: the last WORLD story is dropped, the FINANCE and AI
    stories kept (3 WORLD + 1 FINANCE + 1 AI becomes pinned + 2 WORLD +
    FINANCE + AI).
    On any other date, or if the file is missing/invalid, news is unchanged.
    """
    try:
        data = json.loads((ROOT / 'data' / 'headline.json').read_text(encoding='utf-8'))
    except Exception:
        return news
    if data.get('show_on') != local_now.strftime('%Y-%m-%d') or not data.get('title'):
        return news
    pinned = {'title': data['title'], 'summary': '', 'link': data.get('link', ''),
              'source': data.get('source', 'Reuters'), 'category': 'world',
              'published': '', 'is_ai': False, 'pinned': True}
    rest = [x for x in news if x['title'].lower() != pinned['title'].lower()]
    if len(rest) >= 5:
        world_idx = [i for i, x in enumerate(rest) if x['category'] == 'world']
        if world_idx:
            rest.pop(world_idx[-1])
    return ([pinned] + rest)[:5]



def _fetch_weather_live() -> dict:
    lat, lon = CFG['weather']['lat'], CFG['weather']['lon']
    url = ('https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s'
           '&current=temperature_2m,relative_humidity_2m,weather_code'
           '&daily=temperature_2m_max,temperature_2m_min&timezone=Asia%%2FShanghai') % (lat, lon)
    data = json.loads(get(url).decode('utf-8'))
    current, daily = data['current'], data['daily']
    code = int(current['weather_code'])
    descriptions = {0:'晴',1:'大致晴朗',2:'局部多云',3:'阴',45:'雾',48:'雾凇',51:'毛毛雨',53:'毛毛雨',55:'毛毛雨',61:'小雨',63:'中雨',65:'大雨',71:'小雪',73:'中雪',75:'大雪',80:'阵雨',81:'阵雨',82:'强阵雨',95:'雷暴',96:'雷暴伴冰雹',99:'强雷暴'}
    return {'city': CFG['weather']['city'], 'temp': round(current['temperature_2m']),
            'humidity': int(current['relative_humidity_2m']), 'code': code,
            'text': descriptions.get(code, '天气'), 'low': round(daily['temperature_2m_min'][0]),
            'high': round(daily['temperature_2m_max'][0]), 'fetchedAt': current.get('time')}


def fetch_weather() -> dict:
    """Retry transient weather failures, then reuse the last published weather."""
    errors = []
    for attempt, delay in enumerate((0, 2, 5), start=1):
        if delay:
            time.sleep(delay)
        try:
            weather = _fetch_weather_live()
            weather['stale'] = False
            return weather
        except Exception as exc:
            errors.append(f'attempt {attempt}: {type(exc).__name__}: {exc}')
            print(f'Weather request failed ({errors[-1]})', file=sys.stderr)

    # GitHub Pages retains the last successfully deployed board.json. Reuse
    # only its weather object so a temporary upstream 5xx does not block the
    # entire image build and deployment.
    previous_url = 'https://sandy6675.github.io/kindle-daily-board/board.json'
    try:
        previous = json.loads(get(previous_url, timeout=12).decode('utf-8'))
        weather = previous.get('weather')
        required = ('city', 'temp', 'humidity', 'text', 'low', 'high')
        if isinstance(weather, dict) and all(key in weather for key in required):
            weather = dict(weather)
            weather['stale'] = True
            weather['fallbackNote'] = 'Live weather unavailable; reused last published reading.'
            print('Using last published weather because the live weather service failed.', file=sys.stderr)
            return weather
    except Exception as exc:
        errors.append(f'previous published weather: {type(exc).__name__}: {exc}')

    raise RuntimeError('Live weather failed after retries and no previously published weather was available: '
                       + ' | '.join(errors))


def font(size: int, bold: bool = False):
    path = FONT_BOLD if bold else FONT_REG
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        fallback = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
        return ImageFont.truetype(fallback, size)


def wrap(draw, text, fnt, max_width):
    words = text.split()
    lines, line = [], ''
    for word in words:
        candidate = (line + ' ' + word).strip()
        if line and draw.textlength(candidate, font=fnt) > max_width:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines


def shorten(text: str, limit: int = 230) -> str:
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) > limit:
        text = text[:limit].rsplit(' ', 1)[0].rstrip(' ,;:-') + '…'
    return text



def calendar_labels(now: datetime) -> tuple[str, str]:
    """Return Chinese lunar date and an optional major festival / solar term."""
    from lunar_python import Solar
    solar = Solar.fromYmd(now.year, now.month, now.day)
    lunar = solar.getLunar()
    lunar_date = lunar.getMonthInChinese() + '月' + lunar.getDayInChinese()

    # Major traditional lunar festivals.
    lunar_day = (lunar.getMonth(), lunar.getDay())
    lunar_festivals = {
        (1, 1): '春节', (1, 15): '元宵',
        (5, 5): '端午', (7, 7): '七夕',
        (7, 15): '中元', (8, 15): '中秋',
        (9, 9): '重阳', (12, 8): '腊八',
        (12, 23): '北方小年', (12, 24): '南方小年',
    }
    event = lunar_festivals.get(lunar_day, '')

    # Gregorian public / traditional observances commonly shown on a Chinese calendar.
    solar_festivals = {
        (1, 1): '元旦', (2, 14): '情人节', (3, 8): '妇女节',
        (5, 1): '劳动节', (6, 1): '儿童节', (10, 1): '国庆节',
        (12, 25): '圣诞节',
    }
    event = event or solar_festivals.get((now.month, now.day), '')

    # A solar term takes precedence when it falls on this exact date.
    jieqi = lunar.getJieQi()
    if jieqi:
        event = jieqi
    # Lunar New Year's Eve is the day immediately before lunar New Year's Day.
    tomorrow_lunar = solar.next(1).getLunar()
    if lunar.getMonth() == 12 and tomorrow_lunar.getMonth() == 1 and tomorrow_lunar.getDay() == 1:
        event = '除夕'
    return lunar_date, event


def load_board_lists(now: datetime) -> tuple[list[dict], list[dict]]:
    """Load calendar export; return (Work events, birthday events)."""
    today = now.date()
    end_date = today + timedelta(days=9)

    def read_json(name: str, fallback: dict) -> dict:
        try:
            return json.loads((ROOT / 'data' / name).read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            return fallback

    calendar_data = read_json('calendar.json', {'events': []})

    events = []
    for item in calendar_data.get('events', []):
        calendar_name = str(item.get('calendar', '')).strip()
        calendar_key = calendar_name.lower()
        # Keep only the two calendars requested: Work and Birthdays.
        if not (calendar_key.startswith('work') or 'birthday' in calendar_key or '生日' in calendar_name):
            continue
        raw_date = item.get('date') or item.get('startDate') or ''
        try:
            event_date = datetime.fromisoformat(str(raw_date).replace('Z', '+00:00')).date()
        except ValueError:
            continue
        if today <= event_date <= end_date:
            events.append({
                'date': event_date,
                'title': clean(str(item.get('title', '')).strip()),
                'calendar': calendar_name,
                'time': str(item.get('time', '')).strip(),
            })
    events = [item for item in events if item['title']]
    events.sort(key=lambda x: (x['date'], x['time'], x['title']))

    # Repeating events (same title + time, e.g. a daily all-day reminder)
    # show only their nearest occurrence in the 10-day window, so a
    # long-term daily item stays visible without filling the column.
    seen = set()
    deduped = []
    for e in events:
        key = (e['calendar'].lower(), e['title'], e['time'])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(e)
    events = deduped

    work = [e for e in events if e['calendar'].lower().startswith('work')]
    birthdays = [e for e in events if e not in work]
    return work, birthdays


def build_image(news: list[dict], weather: dict, now: datetime) -> Image.Image:
    image = Image.new('L', (W, H), 255)
    draw = ImageDraw.Draw(image)
    margin, right = 54, W - 54
    black, gray = 0, 105
    # Header row: weekday, Gregorian date, lunar date and today's festival / solar term.
    day = '一二三四五六日'[now.weekday()]
    lunar_date, calendar_event = calendar_labels(now)
    date_label = f'周{day}・{now.month}.{now.day}  {lunar_date}'
    if calendar_event:
        date_label += f'  {calendar_event}'
    draw.text((margin, 47), date_label, font=font(31, True), fill=black)
    wx = f"{weather['city']}天气  {weather['temp']}°C  {weather['text']}"
    draw.text((right - draw.textlength(wx, font=font(29, True)), 39), wx, font=font(29, True), fill=black)
    wx2 = f"{weather['low']}–{weather['high']}°C  ·  湿度 {weather['humidity']}%"
    draw.text((right - draw.textlength(wx2, font=font(25)), 83), wx2, font=font(25), fill=gray)
    update = '更新 ' + now.strftime('%H:%M')
    draw.text((right - draw.textlength(update, font=font(23)), 121), update, font=font(23), fill=gray)
    draw.line((margin, 169, right, 169), fill=gray, width=2)

    # Remove the standalone board title and move the news section upward.
    draw.line((margin, 169, right, 169), fill=black, width=4)

    # News section: three WORLD, one FINANCE and one AI story where available.
    y = 196
    section = '今日新闻 ／ WORLD + FINANCE + AI'
    draw.text((margin, y), section, font=font(34, True), fill=black)
    y += 59
    if not news:
        draw.text((margin, y), 'News feeds are temporarily unavailable.', font=font(27), fill=black)
        y += 42
    for idx, item in enumerate(news):
        source = item['source']
        tag = {'world': 'WORLD', 'finance': 'FINANCE'}.get(
            item['category'], 'AI' if item.get('is_ai') else 'AI/TECH')
        label = f"{tag}  ·  {source}"
        draw.text((margin, y), label, font=font(20, True), fill=gray)
        y += 25
        title_fnt = font(27, True)
        title_lines = wrap(draw, item['title'], title_fnt, W - margin * 2)
        for line in title_lines[:2]:
            draw.text((margin, y), line, font=title_fnt, fill=black)
            y += 34
        y += 8
        if idx != len(news) - 1:
            draw.line((margin, y, right, y), fill=190, width=1)
            y += 8

    # Work schedule and birthdays merged into one chronological list,
    # split evenly across two columns (Huang, 2026-12-13).
    # Reminders were dropped 2026-12-12.
    events, birthdays = load_board_lists(now)
    draw.line((margin, y + 2, right, y + 2), fill=black, width=3)
    y += 18
    gap = 34
    col_w = (right - margin - gap) // 2
    left_x, right_x = margin, margin + col_w + gap
    body_fnt = font(25)
    small_fnt = font(20)
    # No column headings (Huang, 2026-12-12): content starts right
    # under the divider.
    list_y = y
    row_gap = 5

    def draw_column(items, x, width):
        cy = list_y
        for item in items:
            date_text = item['date'].strftime('%-m.%-d')
            if item['time']:
                date_text += ' ' + item['time']
            line_text = date_text + ' ' + item['title']
            # One line per calendar event (Huang, 2026-12-16): truncate
            # with an ellipsis instead of wrapping onto a second row.
            if draw.textlength(line_text, font=body_fnt) > width:
                while line_text and draw.textlength(
                        line_text + '…', font=body_fnt) > width:
                    line_text = line_text[:-1]
                line_text = line_text.rstrip() + '…'
            draw.text((x, cy), line_text, font=body_fnt, fill=black)
            cy += 34
            cy += row_gap
        return cy

    combined = sorted(events + birthdays,
                        key=lambda x: (x['date'], x['time'], x['title']))
    half = (len(combined) + 1) // 2
    left_end = draw_column(combined[:half], left_x, col_w)
    right_end = draw_column(combined[half:], right_x, col_w)
    footer_y = max(left_end, right_end)
    if not combined:
        draw.text((left_x, list_y), '未来10天暂无日程', font=small_fnt, fill=gray)
    # Source labels intentionally omitted to keep the two list sections clean.
    # Start the Tips section immediately after the taller list column.
    y = max(footer_y, list_y + 25) + 2

    # Each Tips entry is exactly two rows: phrase + meaning, then the
    # unchanged English example sentence.
    draw.line((margin, y + 2, right, y + 2), fill=black, width=3)
    y += 22
    tips = json.loads((ROOT / 'data' / 'tips.json').read_text(encoding='utf-8'))
    tips_title = '英语 Tips ／ 间隔复习'
    draw.text((margin, y), tips_title, font=font(34, True), fill=black)
    y += 48
    # Spaced repetition (forgetting curve): 2 new phrases a day, then the
    # same phrases return after 1, 3, 7, 15 and 30 days. Selection is
    # deterministic from the date, so morning/evening boards agree.
    from datetime import date as _date
    epoch = _date(2026, 12, 12)
    day_no = (now.date() - epoch).days
    def cohort(d):
        # A cohort is fixed by its position in the pool: day d learns
        # tips[2d] and tips[2d+1]. Never wrap around with modulo:
        # phrases appended to the end of the pool (the daily briefing
        # additions) would otherwise surface early as reviews of
        # pre-epoch days (e.g. labelled 7天前 before ever being new),
        # and every append would shift the wrapped cohorts. Days
        # before the epoch have no cohort, and a cohort past the end
        # of the pool is simply not scheduled yet.
        if d < 0:
            return []
        return tips[2 * d:2 * d + 2]
    chosen = [('新学', item) for item in cohort(day_no)]
    for gap, label in [(1, '昨天'), (3, '3天前'),
                       (7, '7天前'), (15, '15天前'),
                       (30, '30天前')]:
        chosen += [(label, item) for item in cohort(day_no - gap)]
    # Fill remaining bottom whitespace with preview phrases from the
    # coming days; the draw loop stops at the bottom limit, so extra
    # entries simply do not render when the board is already full.
    for ahead in range(1, 9):
        chosen += [('预习', item) for item in cohort(day_no + ahead)]
    # Actual entry content is ~56px (two rows). Fill the bottom as full
    # as possible (Huang, 2026-12-16, like the 2026-12-15 18:56 board):
    # only a small breathing margin at the very bottom.
    bottom_limit = H - 20
    shown = 0
    for tag, item in chosen:
        # Leave room for the bottom margin; list sections above take priority.
        # Reset font sizes for every entry so one long item does not shrink
        # the typography of all following tips.
        phrase_size = 25
        example_size = 23
        phrase_fnt = font(phrase_size, True)
        meaning_fnt = font(phrase_size)
        example_fnt = font(example_size)
        phrase_width = draw.textlength(item['phrase'], font=phrase_fnt)
        meaning_width = draw.textlength(item['meaning'], font=meaning_fnt)
        example_text = 'e.g. ' + item['example']
        example_width = draw.textlength(example_text, font=example_fnt)
        # Keep each entry to two physical rows by reducing font size only when
        # a long phrase/meaning pair or example would otherwise wrap.
        while phrase_width + 18 + meaning_width > W - margin * 2 - 98 and phrase_size > 18:
            phrase_size -= 1
            phrase_fnt = font(phrase_size, True)
            meaning_fnt = font(phrase_size)
            phrase_width = draw.textlength(item['phrase'], font=phrase_fnt)
            meaning_width = draw.textlength(item['meaning'], font=meaning_fnt)
        while example_width > W - margin * 2 - 106 and example_size > 17:
            example_size -= 1
            example_fnt = font(example_size)
            example_width = draw.textlength(example_text, font=example_fnt)
        # Six pixels of breathing room between neighboring entries.
        # Fit check uses the real content height (56), not the full
        # 64px block, so the last entry can use the bottom space.
        block_height = 64
        if y + 56 > bottom_limit:
            break
        tag_w = 82
        draw.rectangle((margin, y + 3, margin + tag_w, y + 33), outline=black, width=2)
        tag_fnt = font(19)
        tw = draw.textlength(tag, font=tag_fnt)
        draw.text((margin + (tag_w - tw) / 2, y + 5), tag, font=tag_fnt, fill=black)
        text_x = margin + tag_w + 16
        draw.text((text_x, y), item['phrase'], font=phrase_fnt, fill=black)
        meaning_x = text_x + phrase_width + 18
        draw.text((meaning_x, y), item['meaning'], font=meaning_fnt, fill=black)
        draw.text((text_x + 8, y + 31), example_text, font=example_fnt, fill=black)
        y += block_height
        shown += 1

    # No technical footer: leave a clean bottom margin for the screensaver view.
    return image.convert('1', dither=Image.Dither.FLOYDSTEINBERG)


def main():
    now = datetime.now(timezone.utc)
    local_now = now.astimezone(TZ)
    weather = fetch_weather()
    news, feed_errors = fetch_news(now)
    news = apply_pinned_headline(news, local_now)
    image = build_image(news, weather, local_now)
    out = ROOT / 'board.png'
    image.save(out, format='PNG', optimize=True)
    metadata = {'generatedAt': local_now.isoformat(), 'date': local_now.strftime('%Y-%m-%d'),
                'timezone': str(TZ), 'image': 'board.png', 'width': W, 'height': H,
                'weather': weather, 'newsCount': len(news), 'news': news,
                'feedErrors': feed_errors, 'mode': 'no-ai-rss'}
    (ROOT / 'board.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'image': str(out), 'generatedAt': metadata['generatedAt'], 'weather': weather,
                      'newsCount': len(news), 'feedErrors': feed_errors}, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()