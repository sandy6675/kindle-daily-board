1	#!/usr/bin/env python3
     2	"""Build a static, no-AI Kindle daily board from public RSS and Open-Meteo."""
     3	from __future__ import annotations
     4	import html, json, re, sys, time, urllib.request, xml.etree.ElementTree as ET
     5	from datetime import datetime, timedelta, timezone
     6	from email.utils import parsedate_to_datetime
     7	from pathlib import Path
     8	from zoneinfo import ZoneInfo
     9	from PIL import Image, ImageDraw, ImageFont
    10	
    11	ROOT = Path(__file__).resolve().parents[1]
    12	CFG = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
    13	TZ = ZoneInfo(CFG.get('timezone', 'Asia/Shanghai'))
    14	W, H = 1072, 1448
    15	FONT_REG = CFG.get('font_regular', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
    16	FONT_BOLD = CFG.get('font_bold', '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc')
    17	SOURCES = [
    18	    ('BBC World', 'https://feeds.bbci.co.uk/news/world/rss.xml', 'world'),
    19	    ('Reuters World', 'https://news.google.com/rss/search?q=when:36h+site:reuters.com/world&ceid=US:en&hl=en-US&gl=US', 'world'),
    20	    ('AP News', 'https://flipboard.com/@associatedpress/top-stories-u7govdf1z.rss', 'world'),
    21	    ('The Guardian World', 'https://www.theguardian.com/world/rss', 'world'),
    22	    ('BBC Technology', 'https://feeds.bbci.co.uk/news/technology/rss.xml', 'tech'),
    23	    ('Reuters Technology', 'https://news.google.com/rss/search?q=when:36h+site:reuters.com/technology&ceid=US:en&hl=en-US&gl=US', 'tech'),
    24	    ('The Guardian Technology', 'https://www.theguardian.com/technology/rss', 'tech'),
    25	]
    26	AI_RE = re.compile(r'\b(ai|artificial intelligence|openai|chatgpt|claude|gemini|llm|machine learning|deep learning|robotics|nvidia|chipmaker|semiconductor)\b', re.I)
    27	
    28	
    29	def get(url: str, timeout: int = 20) -> bytes:
    30	    req = urllib.request.Request(url, headers={'User-Agent': 'KindleDailyBoard/1.0 (+https://github.com/sandy6675/kindle-daily-board)', 'Accept': '*/*'})
    31	    with urllib.request.urlopen(req, timeout=timeout) as response:
    32	        return response.read(2_000_000)
    33	
    34	
    35	def clean(value: str) -> str:
    36	    value = re.sub(r'<[^>]+>', ' ', value or '')
    37	    value = html.unescape(value)
    38	    return re.sub(r'\s+', ' ', value).strip()
    39	
    40	
    41	def parse_date(value: str) -> datetime | None:
    42	    if not value:
    43	        return None
    44	    try:
    45	        d = parsedate_to_datetime(value)
    46	        if d.tzinfo is None:
    47	            d = d.replace(tzinfo=timezone.utc)
    48	        return d.astimezone(timezone.utc)
    49	    except Exception:
    50	        try:
    51	            return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(timezone.utc)
    52	        except Exception:
    53	            return None
    54	
    55	
    56	def fetch_news(now: datetime) -> tuple[list[dict], list[dict]]:
    57	    items: list[dict] = []
    58	    errors = []
    59	    for source, url, category in SOURCES:
    60	        try:
    61	            root = ET.fromstring(get(url))
    62	            for node in root.findall('.//item'):
    63	                title = clean(node.findtext('title', default=''))
    64	                desc = clean(node.findtext('description', default=''))
    65	                link = clean(node.findtext('link', default=''))
    66	                date_raw = node.findtext('pubDate', default='')
    67	                if not date_raw:
    68	                    date_raw = node.findtext('{http://purl.org/dc/elements/1.1/}date', default='')
    69	                published = parse_date(date_raw)
    70	                if not title or not link:
    71	                    continue
    72	                if published and published < now - timedelta(hours=36):
    73	                    continue
    74	                items.append({'title': title, 'summary': desc, 'link': link, 'source': source,
    75	                              'category': category, 'published': published.isoformat() if published else ''})
    76	        except Exception as exc:
    77	            errors.append({'source': source, 'error': str(exc)[:180]})
    78	    # De-duplicate across syndication feeds using normalized title tokens.
    79	    unique, seen = [], set()
    80	    for item in sorted(items, key=lambda x: x['published'], reverse=True):
    81	        key = re.sub(r'[^a-z0-9]+', ' ', item['title'].lower()).strip()
    82	        if key in seen:
    83	            continue
    84	        seen.add(key)
    85	        unique.append(item)
    86	    world = [x for x in unique if x['category'] == 'world']
    87	    tech = [x for x in unique if x['category'] == 'tech']
    88	    ai = [x for x in tech if AI_RE.search(x['title'] + ' ' + x['summary'])]
    89	
    90	    # Spread WORLD headlines across publishers first, so one busy feed cannot
    91	    # occupy the whole section. Then fill remaining slots by recency.
    92	    selected = []
    93	    world_sources = list(dict.fromkeys(x['source'] for x in world))
    94	    for source in world_sources:
    95	        candidate = next((x for x in world if x['source'] == source and x not in selected), None)
    96	        if candidate and len(selected) < 4:
    97	            selected.append(candidate)
    98	    selected += [x for x in world if x not in selected][:4-len(selected)]
    99	
   100	    # One dedicated AI/technology story, preferably with an explicit AI signal.
   101	    ai_pick = (ai or tech)[:1]
   102	    selected += [x for x in ai_pick if x not in selected]
   103	    if len(selected) < 5:
   104	        selected += [x for x in unique if x not in selected][:5-len(selected)]
   105	    for item in selected:
   106	        item['is_ai'] = item['category'] == 'tech' or bool(AI_RE.search(item['title'] + ' ' + item['summary']))
   107	    return selected[:5], errors
   108	
   109	
   110	def fetch_weather() -> dict:
   111	    lat, lon = CFG['weather']['lat'], CFG['weather']['lon']
   112	    url = ('https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s'
   113	           '&current=temperature_2m,relative_humidity_2m,weather_code'
   114	           '&daily=temperature_2m_max,temperature_2m_min&timezone=Asia%%2FShanghai') % (lat, lon)
   115	    data = json.loads(get(url).decode('utf-8'))
   116	    current, daily = data['current'], data['daily']
   117	    code = int(current['weather_code'])
   118	    descriptions = {0:'晴',1:'大致晴朗',2:'局部多云',3:'阴',45:'雾',48:'雾凇',51:'毛毛雨',53:'毛毛雨',55:'毛毛雨',61:'小雨',63:'中雨',65:'大雨',71:'小雪',73:'中雪',75:'大雪',80:'阵雨',81:'阵雨',82:'强阵雨',95:'雷暴',96:'雷暴伴冰雹',99:'强雷暴'}
   119	    return {'city': CFG['weather']['city'], 'temp': round(current['temperature_2m']),
   120	            'humidity': int(current['relative_humidity_2m']), 'code': code,
   121	            'text': descriptions.get(code, '天气'), 'low': round(daily['temperature_2m_min'][0]),
   122	            'high': round(daily['temperature_2m_max'][0]), 'fetchedAt': current.get('time')}
   123	
   124	
   125	def font(size: int, bold: bool = False):
   126	    path = FONT_BOLD if bold else FONT_REG
   127	    try:
   128	        return ImageFont.truetype(path, size)
   129	    except OSError:
   130	        fallback = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
   131	        return ImageFont.truetype(fallback, size)
   132	
   133	
   134	def wrap(draw, text, fnt, max_width):
   135	    words = text.split()
   136	    lines, line = [], ''
   137	    for word in words:
   138	        candidate = (line + ' ' + word).strip()
   139	        if line and draw.textlength(candidate, font=fnt) > max_width:
   140	            lines.append(line)
   141	            line = word
   142	        else:
   143	            line = candidate
   144	    if line:
   145	        lines.append(line)
   146	    return lines
   147	
   148	
   149	def shorten(text: str, limit: int = 230) -> str:
   150	    text = re.sub(r'\s+', ' ', text).strip()
   151	    if len(text) > limit:
   152	        text = text[:limit].rsplit(' ', 1)[0].rstrip(' ,;:-') + '…'
   153	    return text
   154	
   155	
   156	def build_image(news: list[dict], weather: dict, now: datetime) -> Image.Image:
   157	    image = Image.new('L', (W, H), 255)
   158	    draw = ImageDraw.Draw(image)
   159	    margin, right = 54, W - 54
   160	    black, gray = 0, 105
   161	    # Header row: date on the left; complete weather and actual generation time on the right.
   162	    day = '一二三四五六日'[now.weekday()]
   163	    draw.text((margin, 42), f'周{day} · {now.month}.{now.day}', font=font(43, True), fill=black)
   164	    wx = f"{weather['city']}天气  {weather['temp']}°C  {weather['text']}"
   165	    draw.text((right - draw.textlength(wx, font=font(29, True)), 39), wx, font=font(29, True), fill=black)
   166	    wx2 = f"{weather['low']}–{weather['high']}°C  ·  湿度 {weather['humidity']}%"
   167	    draw.text((right - draw.textlength(wx2, font=font(25)), 83), wx2, font=font(25), fill=gray)
   168	    update = '更新 ' + now.strftime('%H:%M')
   169	    draw.text((right - draw.textlength(update, font=font(23)), 121), update, font=font(23), fill=gray)
   170	    draw.line((margin, 169, right, 169), fill=gray, width=2)
   171	
   172	    title = '每日信息看板'
   173	    draw.text(((W - draw.textlength(title, font=font(49, True))) / 2, 192), title, font=font(49, True), fill=black)
   174	    draw.line((margin, 270, right, 270), fill=black, width=4)
   175	
   176	    # News section: four WORLD stories plus one AI story where available.
   177	    y = 298
   178	    section = '今日新闻 ／ WORLD + AI'
   179	    draw.text((margin, y), section, font=font(34, True), fill=black)
   180	    y += 59
   181	    if not news:
   182	        draw.text((margin, y), 'News feeds are temporarily unavailable.', font=font(27), fill=black)
   183	        y += 42
   184	    for idx, item in enumerate(news):
   185	        source = item['source']
   186	        tag = 'WORLD' if item['category'] == 'world' else ('AI' if item.get('is_ai') else 'TECH')
   187	        label = f"{tag}  ·  {source}"
   188	        draw.text((margin, y), label, font=font(20, True), fill=gray)
   189	        y += 25
   190	        title_fnt = font(27, True)
   191	        title_lines = wrap(draw, item['title'], title_fnt, W - margin * 2)
   192	        for line in title_lines[:2]:
   193	            draw.text((margin, y), line, font=title_fnt, fill=black)
   194	            y += 34
   195	        summary = shorten(item['summary'], 150)
   196	        if summary:
   197	            summary_fnt = font(27)
   198	            summary_lines = wrap(draw, summary, summary_fnt, W - margin * 2)
   199	            # Keep each story compact while using the same readable size as its title.
   200	            line = summary_lines[0]
   201	            if len(summary_lines) > 1:
   202	                line = line.rstrip(' .,:;') + '…'
   203	            draw.text((margin, y), line, font=summary_fnt, fill=black)
   204	            y += 34
   205	        y += 8
   206	        if idx != len(news) - 1:
   207	            draw.line((margin, y, right, y), fill=190, width=1)
   208	            y += 8
   209	
   210	    # Rotate through the phrase bank and fit as many complete entries as the
   211	    # remaining page height permits. Every Tips line uses the same body size.
   212	    draw.line((margin, y + 2, right, y + 2), fill=black, width=3)
   213	    y += 22
   214	    tips = json.loads((ROOT / 'data' / 'tips.json').read_text(encoding='utf-8'))
   215	    tips_title = '英语 Tips ／ 间隔复习'
   216	    draw.text((margin, y), tips_title, font=font(34, True), fill=black)
   217	    y += 48
   218	    rotation = now.date().toordinal() * 3
   219	    chosen = [tips[(rotation * 3 + i) % len(tips)] for i in range(len(tips))]
   220	    body_fnt = font(26)
   221	    phrase_fnt = font(26, True)
   222	    bottom_limit = H - 42
   223	    shown = 0
   224	    for item in chosen:
   225	        phrase_lines = wrap(draw, item['phrase'], phrase_fnt, W - margin * 2)
   226	        meaning_lines = wrap(draw, item['meaning'], body_fnt, W - margin * 2 - 8)
   227	        example_lines = wrap(draw, 'e.g. ' + item['example'], body_fnt, W - margin * 2 - 8)
   228	        block_height = (len(phrase_lines) + len(meaning_lines) + len(example_lines)) * 32 + 10
   229	        if y + block_height > bottom_limit:
   230	            break
   231	        for line in phrase_lines:
   232	            draw.text((margin, y), line, font=phrase_fnt, fill=black)
   233	            y += 32
   234	        for line in meaning_lines:
   235	            draw.text((margin + 8, y), line, font=body_fnt, fill=black)
   236	            y += 32
   237	        for line in example_lines:
   238	            draw.text((margin + 8, y), line, font=body_fnt, fill=black)
   239	            y += 32
   240	        y += 10
   241	        shown += 1
   242	
   243	    # No technical footer: leave a clean bottom margin for the screensaver view.
   244	    return image.convert('1', dither=Image.Dither.FLOYDSTEINBERG)
   245	
   246	
   247	def main():
   248	    now = datetime.now(timezone.utc)
   249	    local_now = now.astimezone(TZ)
   250	    weather = fetch_weather()
   251	    news, feed_errors = fetch_news(now)
   252	    image = build_image(news, weather, local_now)
   253	    out = ROOT / 'board.png'
   254	    image.save(out, format='PNG', optimize=True)
   255	    metadata = {'generatedAt': local_now.isoformat(), 'date': local_now.strftime('%Y-%m-%d'),
   256	                'timezone': str(TZ), 'image': 'board.png', 'width': W, 'height': H,
   257	                'weather': weather, 'newsCount': len(news), 'news': news,
   258	                'feedErrors': feed_errors, 'mode': 'no-ai-rss'}
   259	    (ROOT / 'board.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
   260	    print(json.dumps({'image': str(out), 'generatedAt': metadata['generatedAt'], 'weather': weather,
   261	                      'newsCount': len(news), 'feedErrors': feed_errors}, ensure_ascii=False, indent=2))
   262	
   263	if __name__ == '__main__':
   264	    main()