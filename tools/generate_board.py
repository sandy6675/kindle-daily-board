#!/usr/bin/env python3
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import urlopen
import json, os

W,H=1072,1448
REG='/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc'
BOLD='/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc'
# Ubuntu package fonts-noto-cjk installs this path.
if not os.path.exists(REG):
    REG='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    BOLD='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
def f(sz,b=False): return ImageFont.truetype(BOLD if b else REG,sz)
im=Image.new('1',(W,H),1); d=ImageDraw.Draw(im)
x=58; right=W-58; y=38; black=0; gray=110
now=datetime.now(ZoneInfo('Asia/Shanghai'))
d.text((x,y),now.strftime('%A  ·  %d %b %Y').upper(),font=f(27,True),fill=black)
d.text((right-205,y+2),'DAYPANE  /  01',font=f(22),fill=gray); y+=58
d.text((x,y),'每日信息看板',font=f(54,True),fill=black); y+=76
d.line((x,y,right,y),fill=black,width=4); y+=22
d.text((x,y),'今日新闻  /  WORLD + AI',font=f(32,True),fill=black); y+=52
news=[
('以色列反对派领袖艾森科特宣布组建联盟，挑战内塔尼亚胡政府；仍待议会信任投票。','AP / Financial Times'),
('美国军方初步调查称，霍尔木兹海峡附近一架 F-16 遭另一架美军飞机误击。','AP / BBC'),
('美国主要交易所开始提供每个工作日 23 小时股票交易，亚洲投资者更易参与美股。','Financial Times'),
('OpenAI 与 Anthropic 的模型发现互联网加密漏洞，相关公司加快修复并讨论安全责任。','One Turn / AP'),
('韩国电池制造商 LG Energy Solution 遭网络攻击，多地生产受到影响。','One Turn / Bloomberg')
]
def wrap(text,font,maxw):
    lines=[]; line=''
    for ch in text:
        if line and d.textlength(line+ch,font=font)>maxw:
            lines.append(line); line=ch
        else: line+=ch
    if line: lines.append(line)
    return lines
for i,(headline,source) in enumerate(news,1):
    d.text((x,y),f'{i:02d}',font=f(24,True),fill=gray)
    lines=wrap(headline,f(28),right-x-100)
    for j,line in enumerate(lines): d.text((x+52,y+j*36),line,font=f(28),fill=black)
    sy=y+len(lines)*36+1
    d.text((x+52,sy),source,font=f(20),fill=gray)
    y=sy+34
    d.line((x+52,y-7,right,y-7),fill=gray,width=1)
y+=5
d.text((x,y),'宜春天气  /  江西',font=f(31,True),fill=black); y+=47
try:
    url='https://api.open-meteo.com/v1/forecast?latitude=27.83333&longitude=114.4&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=Asia%2FShanghai&forecast_days=1'
    wx=json.load(urlopen(url,timeout=15)); c=wx['current']; day=wx['daily']
    temp=f"{day['temperature_2m_min'][0]:.0f}–{day['temperature_2m_max'][0]:.0f}°C"
    detail=f"当前 {c['temperature_2m']:.1f}°C  ·  体感 {c['apparent_temperature']:.1f}°C  ·  湿度 {c['relative_humidity_2m']}%"
    rain=f"降水概率 {day['precipitation_probability_max'][0]}%"
except Exception:
    temp='天气数据暂不可用'; detail=''; rain='请查看最新天气预报'
d.text((x,y),temp,font=f(43,True),fill=black)
d.text((x+300,y+10),detail,font=f(22),fill=gray); y+=54
d.text((x,y),rain+'  ·  数据：Open-Meteo',font=f(20),fill=gray); y+=36
d.line((x,y,right,y),fill=black,width=3); y+=17
d.text((x,y),'英语 Tips  /  间隔复习',font=f(31,True),fill=black); y+=47
tips=[
('raise a red flag','引起警觉；提示潜在风险'),
('be grilled over','因某事遭到严厉质询'),
('a common refrain','反复出现、屡被重复的说法'),
('in contrast to','与……形成对比')
]
for a,b in tips:
    d.text((x,y),a,font=f(26,True),fill=black); d.text((x+345,y+2),b,font=f(22),fill=gray); y+=35
y+=2
d.text((x,y),'句型：The report sounds the alarm over ...',font=f(25,True),fill=black); y+=34
d.text((x,y),'The report sounds the alarm over growing cyber risks.',font=f(21),fill=gray); y+=31
d.text((x,y),'练习：用 raise a red flag 写一个与今日新闻相关的句子。',font=f(20),fill=black); y+=34
d.line((x,y,right,y),fill=gray,width=1); y+=12
d.text((x,y),f'更新：{now:%Y-%m-%d %H:%M}（北京时间）  ·  新闻为英文媒体报道摘要',font=f(17),fill=gray)
if y+24>H: raise SystemExit(f'Layout overflow: {y+24}')
im.save('board.png',optimize=True)
print(f'Created board.png: {W}x{H}, {y+24}px used')
