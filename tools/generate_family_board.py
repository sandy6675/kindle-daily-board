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
import json, os, sys, urllib.error, urllib.request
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
"简单生活，心灵才有空处。《瓦尔登湖》梭罗",
"人越少依赖外物，越自由。《人生的智慧》叔本华",
"幸福多半取决于我们是谁。《人生的智慧》叔本华",
"健康是幸福的第一条件。《人生的智慧》叔本华",
"闲暇用得好，人才完整。《人生的智慧》叔本华",
"清晨醒来，先想想活着真好。《沉思录》马可·奥勒留",
"障碍常是通往前方的路。《沉思录》马可·奥勒留",
"心安之处，日子自有光。《沉思录》马可·奥勒留",
"学而时习之，不亦说乎。《论语》孔子",
"己所不欲，勿施于人。《论语》孔子",
"三人行，必有我师焉。《论语》孔子",
"知之者不如好之者。《论语》孔子",
"上善若水，水利万物。《道德经》老子",
"知足者富，强行者有志。《道德经》老子",
"千里之行，始于足下。《道德经》老子",
"大道至简，顺其自然。《道德经》老子",
"吾生也有涯，而知也无涯。《庄子》庄子",
"相濡以沫，不如相忘于江湖。《庄子》庄子",
"宠辱不惊，闲看庭前花开。《小窗幽记》陈继儒",
"心地干净，读书处处是净土。《菜根谭》洪应明",
"真正的要紧事，要用心看。《小王子》圣埃克苏佩里",
"你为玫瑰花的时间，使它珍贵。《小王子》圣埃克苏佩里",
"生如夏花之绚烂。《飞鸟集》泰戈尔",
"世界以痛吻我，我报之以歌。《飞鸟集》泰戈尔",
"你的孩子，不是你的孩子。《先知》纪伯伦",
"爱不占有，也不被占有。《先知》纪伯伦",
"读书使人充实，讨论使人机敏。《培根随笔》培根",
"习惯是人生的主宰。《培根随笔》培根",
"顺境时谨慎，逆境时坚韧。《培根随笔》培根",
"认识自己，是智慧的开始。《申辩篇》柏拉图",
"凡不能毁灭我的，使我更强。《偶像的黄昏》尼采",
"不曾起舞的日子，是辜负生命。《查拉图斯特拉》尼采",
"人可以被毁灭，不能被打败。《老人与海》海明威",
"这是最好的时代，也是最坏的。《双城记》狄更斯",
"世上最宽广的是人的心灵。《悲惨世界》雨果",
"黑暗中总有一线光明。《悲惨世界》雨果",
"真诚待人，也真诚待己。《哈姆雷特》莎士比亚",
"简洁是智慧的灵魂。《哈姆雷特》莎士比亚",
"读书破万卷，下笔如有神。《奉赠韦左丞》杜甫",
"会当凌绝顶，一览众山小。《望岳》杜甫",
"长风破浪会有时，直挂云帆。《行路难》李白",
"天生我材必有用。《将进酒》李白",
"山重水复疑无路，柳暗花明。《游山西村》陆游",
"纸上得来终觉浅，绝知要躬行。《冬夜读书》陆游",
"不畏浮云遮望眼，自缘身在最高层。《登飞来峰》王安石",
"问渠那得清如许，为有源头活水来。《观书有感》朱熹",
"莫听穿林打叶声，何妨吟啸且徐行。《定风波》苏轼",
"人有悲欢离合，月有阴晴圆缺。《水调歌头》苏轼",
"采菊东篱下，悠然见南山。《饮酒》陶渊明",
"山气日夕佳，飞鸟相与还。《饮酒》陶渊明",
"斯是陋室，惟吾德馨。《陋室铭》刘禹锡",
"沉舟侧畔千帆过，病树前头万木春。《酬乐天》刘禹锡",
"少年易学老难成，一寸光阴不可轻。《偶成》朱熹",
"黑发不知勤学早，白首方悔读书迟。《劝学》颜真卿",
"书山有路勤为径，学海无涯苦作舟。《增广贤文》",
"一粥一饭，当思来之不易。《朱子家训》朱柏庐",
"宜未雨而绸缪，毋临渴而掘井。《朱子家训》朱柏庐",
"读书贵有恒，子弟要耐心。《曾国藩家书》曾国藩",
"物来顺应，未来不迎，当时不杂。《曾国藩家书》曾国藩",
"世事洞明皆学问，人情练达即文章。《红楼梦》曹雪芹",
"好风凭借力，送我上青云。《红楼梦》曹雪芹",
"路漫漫其修远兮，吾将上下而求索。《离骚》屈原",
"老骥伏枥，志在千里。《龟虽寿》曹操",
"海内存知己，天涯若比邻。《送杜少府》王勃",
"欲穷千里目，更上一层楼。《登鹳雀楼》王之涣",
"命运压不垮心中有光的人。《巴黎圣母院》雨果",
"美与丑，常在一念之间。《巴黎圣母院》雨果",
"宽广的心，能容下苦难。《悲惨世界》雨果",
# From Huang bookshelf (166 books, my-bookshelf data.json, added 2026-12-19)
"人人为我，我为人人。《三个火枪手》大仲马",
"全部智慧，在等待和希望里。《基度山恩仇记》大仲马",
"慢慢走，欣赏啊。《给青年的十二封信》朱光潜",
"你真是一个好孩子。《窗边的小豆豆》黑柳彻子",
"你是谁，世界从何而来。《苏菲的世界》乔斯坦·贾德",
"我仍相信人心本善。《安妮日记》安妮·弗兰克",
"人是一根会思考的芦苇。《思想录》帕斯卡尔",
"凡是自强不息者，终能得救。《浮士德》歌德",
"走自己的路，让别人去说吧。《神曲》但丁",
"给时光以生命。《三体》刘慈欣",
"弱小和无知不是障碍，傲慢才是。《三体》刘慈欣",
"太阳每时每刻都是旭日。《我与地坛》史铁生",
"痛是难免的，苦是甘愿的。《当我谈跑步时我谈些什么》村上春树",
"对抗鼠疫，唯一方式是诚实。《鼠疫》加缪",
"看清生活，依然热爱生活。《约翰·克利斯朵夫》罗曼·罗兰",
"在自然界，没有孤立的事物。《寂静的春天》卡森",
"对危险的恐惧，比危险更可怕。《鲁滨孙飘流记》笛福",
"排除不可能，剩下的就是真相。《福尔摩斯》柯南·道尔",
"希望是好事，人间至善。《肖申克的救赎》斯蒂芬·金",
"世界是一个舞台。《皆大欢喜》莎士比亚",
"凡是过去，皆为序章。《暴风雨》莎士比亚",
"冬天来了，春天还会远吗。《西风颂》雪莱",
"美即是真，真即是美。《希腊古瓮颂》济慈",
"春天，破晓时最美。《枕草子》清少纳言",
"人生的意义，在于与人合作。《自卑与超越》阿德勒",
"幸福取决于思想的质量。《沉思录》马可·奥勒留",
"我愿清醒而有意义地生活。《瓦尔登湖》梭罗",
"自由的孩子最自觉。《好妈妈胜过好老师》尹建莉",
"走的人多了，也便成了路。《故乡》鲁迅",
"俯首甘为孺子牛。《自嘲》鲁迅",
"求仙问卜，不如自己做主。《西游记》吴承恩",
"山高自有客行路，水深自有渡船人。《西游记》吴承恩",
"天下大势，分久必合。《三国演义》罗贯中",
"非淡泊无以明志，非宁静无以致远。《诫子书》诸葛亮",
"假作真时真亦假。《红楼梦》曹雪芹",
"天地有大美而不言。《庄子》庄子",
"君子之交淡若水。《庄子》庄子",
"北冥有鱼，其名为鲲。《庄子》庄子",
"知人者智，自知者明。《道德经》老子",
"胜人者有力，自胜者强。《道德经》老子",
"合抱之木，生于毫末。《道德经》老子",
"图难于其易，为大于其细。《道德经》老子",
"他山之石，可以攻玉。《诗经》",
"如切如磋，如琢如磨。《诗经》",
"投我以木瓜，报之以琼琚。《诗经》",
"锲而不舍，金石可镂。《劝学》荀子",
"出淤泥而不染。《爱莲说》周敦颐",
"不以物喜，不以己悲。《岳阳楼记》范仲淹",
"醉翁之意不在酒。《醉翁亭记》欧阳修",
"行到水穷处，坐看云起时。《终南别业》王维",
"明月松间照，清泉石上流。《山居秋暝》王维",
"随风潜入夜，润物细无声。《春夜喜雨》杜甫",
"两岸猿声啼不住，轻舟已过万重山。《早发白帝城》李白",
"海日生残夜，江春入旧年。《次北固山下》王湾",
"但愿人长久，千里共婵娟。《水调歌头》苏轼",
"此心安处是吾乡。《定风波》苏轼",
"竹杖芒鞋轻胜马，谁怕。《定风波》苏轼",
"小荷才露尖尖角，早有蜻蜓立上头。《小池》杨万里",
"接天莲叶无穷碧，映日荷花别样红。《晓出净慈寺》杨万里",
"山不厌高，海不厌深。《短歌行》曹操",
"时间分岔，通向无数的将来。《小径分岔的花园》博尔赫斯",
# Wang Xiaobo / Mu Xin verbatim quotes (shelf titles only, verified 2026-12-20
# against published excerpts / reader transcriptions; clauses excerpted from
# longer sentences keep the original wording)
"人有兄长是好的。《我的精神家园》王小波",
"井底之蛙也拥有一片天空。《我的精神家园》王小波",
"最初的爱好无可替代。《我的精神家园》王小波",
"用一片童心来思考问题。《我的精神家园》王小波",
"其实每一本书都应该有趣。《青铜时代》王小波",
"文字是用来读，用来听，不是用来看的。《青铜时代》王小波",
"他还应该拥有诗意的世界。《青铜时代》王小波",
"人不是容器，人是导管。《哥伦比亚的倒影》木心",
"那浮氽的盌，随之而去的是我的童年。《哥伦比亚的倒影》木心",
"这种事以后多着呢。《哥伦比亚的倒影》木心",
# Wang Xiaobo, second batch (2026-12-20, Huang named both books; shelf:
# complete-works vol.7 Chenmo de Duoshushu, vol.8 Wode Jingshen Jiayuan).
# Verbatim clauses checked against essay texts: preface + Chenmo de
# Duoshushu + Siwei de Lequ + Kexue de Meihao; Wode Jingshen Jiayuan +
# Huaiyi Sanbuqu xu + Wo Weishenme Yao Xiezuo. Mild/family-suitable only.
"明白些道理，遇见些有趣的事。《沉默的大多数》王小波",
"开口是银，沉默是金。《沉默的大多数》王小波",
"有趣是有道理而且新奇。《沉默的大多数》王小波",
"把有趣的书换上无趣的皮。《沉默的大多数》王小波",
"科学是个不断学习的过程。《沉默的大多数》王小波",
"人要爱平等、爱自由。《沉默的大多数》王小波",
"十三岁的孩子也可以有一片精神家园。《我的精神家园》王小波",
"千万丈的大厦总要有片奠基石。《我的精神家园》王小波",
"篱笆上开满了紫色的牵牛花。《我的精神家园》王小波",
"有趣是一个开放的空间。《我的精神家园》王小波",
"凡人都喜欢有趣。《我的精神家园》王小波",
"因为那座山峰在那里。《我的精神家园》王小波",
# Astafyev / Pushkin / Tolstoy / Montaigne (2026-12-20, Huang named them).
# Shelf: Yu Wang + Shuhao (Lixiangguo 2017; Yu Wang is a 9-translator
# volume, these pieces Xiao Zhang, not Xia Zhongyi), Pushkin 3 vols
# (Onegin = Zhiliang, same as shelf; poems Ge Baoquan, shelf shixuan
# edition unconfirmed), Tolstoy 4 vols (checked Liu Liaoyi / Li Gang /
# Zhou Yang-Xie Sutai / Fangxin, shelf editions unconfirmed), Montaigne
# Liu Yifei selection (no text online; checked Liang Zongdai / Ma Zhencheng).
# Verbatim clauses from published excerpts / full texts; display full stop
# added where the clause originally ran on. Long Tolstoy lines drop the
# author name via fit_warm. Captain's Daughter motto skipped: Feng Chun
# wording unverified online.
"鲍耶是个劳动者，非常驯顺的勤劳者。《鱼王》阿斯塔菲耶夫",
"鲍耶宠爱孩子。《鱼王》阿斯塔菲耶夫",
"河底像缀上了点点金色的繁星。《鱼王》阿斯塔菲耶夫",
"一滴椭圆形的露珠，饱满凝重。《鱼王》阿斯塔菲耶夫",
"让天下万物各得其所。《鱼王》阿斯塔菲耶夫",
"循着一个树号走向另一个树号。《树号》阿斯塔菲耶夫",
"碧空清澄。青山隐隐。《树号》阿斯塔菲耶夫",
"玉露铺满大地，夜空的群星更大更亮。《树号》阿斯塔菲耶夫",
"蔚蓝的天空下，一片蔚蓝的田野。《树号》阿斯塔菲耶夫",
"田地恬静，向信赖的心敞开。《树号》阿斯塔菲耶夫",
"心儿永远向往着未来。《假如生活欺骗了你》普希金",
"让一只小鸟恢复了自由。《小鸟》普希金",
"严寒和太阳，真是多么美好的日子！《冬天的早晨》普希金",
"再见吧，自由奔放的大海！《致大海》普希金",
"大自然面带明丽的笑容。《叶甫盖尼·奥涅金》普希金",
"找到点什么，哪怕一小点。《叶甫盖尼·奥涅金》普希金",
"躺下——缩作一团，起来——抖擞一下。《战争与和平》托尔斯泰",
"就是在城市里，春天依然是春天。《复活》托尔斯泰",
"对善于等待的人，一切都来得恰当其时。《战争与和平》托尔斯泰",
"雨天割草晴天收嘛！《安娜·卡列尼娜》托尔斯泰",
"一切都在动，都在闪烁着光亮。《三死》托尔斯泰",
"我所描画的就是我自己。《蒙田随笔》蒙田",
"心灵愈充实愈敞开。《蒙田随笔》蒙田",
"重要的莫过于激发孩子的渴求与热情。《蒙田随笔》蒙田",
"我只要求做人明智，而不是博学雄辩。《蒙田随笔》蒙田",
"最美丽的心灵是善于灵活适应的心灵。《蒙田随笔》蒙田",
"记忆不强的人切勿学人撒谎。《蒙田随笔》蒙田",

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

def get_json(url, headers=None, attempts=3):
    import subprocess, time
    last = None
    for i in range(attempts):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "FamilyBoard/1.0", "Accept-Encoding": "identity",
                **(headers or {})})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = e
            # A 429 is an instruction to back off, not to retry harder or
            # repeat the same request through curl. Let fetch_weather()
            # move straight to the independent fallback source.
            if e.code == 429:
                raise
            time.sleep(1 + i)
        except Exception as e:
            last = e
            time.sleep(1 + i)
    # curl fallback (workers.dev chunked responses can break urllib)
    cmd = ["curl", "-sf", "--max-time", "20"]
    for key, value in (headers or {}).items():
        cmd += ["-H", f"{key}: {value}"]
    cmd.append(url)
    out = subprocess.run(cmd, capture_output=True, timeout=30)
    if out.returncode == 0 and out.stdout:
        return json.loads(out.stdout.decode("utf-8"))
    raise last

WEATHER_CACHE = Path(os.environ.get(
    "FAMILY_BOARD_WEATHER_CACHE",
    Path(__file__).resolve().with_name(".weather-cache.json")))

def _wind_level(wind):
    return (0 if wind < 1 else 1 if wind < 6 else 2 if wind < 12
            else 3 if wind < 20 else 4 if wind < 29 else 5)

def _rain_text(day, compact=False):
    if day.get("rain_prob") is not None:
        return f"降雨{round(day['rain_prob'])}%" if compact else f"降雨概率{round(day['rain_prob'])}%"
    precip = day.get("precip_mm")
    if precip is not None and precip > 0:
        return f"降水{precip:g}mm" if compact else f"预计降水{precip:g}mm"
    return ""

def _format_weather(data, stale=False):
    from datetime import date
    today = datetime.now(TZ).date()
    days = [d for d in data["days"] if date.fromisoformat(d["date"]) >= today]
    if not days or days[0]["date"] != today.isoformat():
        raise ValueError("weather forecast does not include today")
    day = days[0]
    rain = _rain_text(day)
    if stale:
        today_line = (f"袁州 {day['text']} {round(day['min'])}~{round(day['max'])}°C"
                      + (f" {rain}" if rain else "") + "（昨日预报）")
    else:
        cur = data["current"]
        today_line = (f"袁州 现在{round(cur['temp'])}° {day['text']} "
                      f"{round(day['min'])}~{round(day['max'])}°C "
                      f"湿度{round(cur['humidity'])}%"
                      + (f" {rain}" if rain else "")
                      + f" 风{_wind_level(cur['wind'])}级")
    parts = []
    for future in days[1:4]:
        dt = date.fromisoformat(future["date"])
        rain = _rain_text(future, compact=True)
        parts.append(f"{dt.month}/{dt.day} {future['text']}"
                     f"{round(future['min'])}~{round(future['max'])}°"
                     + (f" {rain}" if rain else ""))
    return today_line, " · ".join(parts)

def _fetch_open_meteo():
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
           "&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
           "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code"
           "&timezone=Asia%2FShanghai&forecast_days=4")
    d = get_json(url)
    cur, daily = d["current"], d["daily"]
    return {
        "source": "Open-Meteo",
        "fetched_at": datetime.now(TZ).isoformat(),
        "current": {"temp": cur["temperature_2m"],
                    "humidity": cur["relative_humidity_2m"],
                    "wind": cur["wind_speed_10m"]},
        "days": [{
            "date": daily["time"][i],
            "text": WEATHER_CN.get(int(daily["weather_code"][i]), "多云"),
            "min": daily["temperature_2m_min"][i],
            "max": daily["temperature_2m_max"][i],
            "rain_prob": daily["precipitation_probability_max"][i],
        } for i in range(len(daily["time"]))],
    }

def _met_symbol_text(symbol):
    base = symbol.split("_")[0]
    if "thunder" in base:
        return "雷阵雨"
    if "sleet" in base:
        return "雨夹雪"
    if "snow" in base:
        return "雪"
    if "heavyrain" in base:
        return "大雨"
    if "lightrain" in base or "drizzle" in base:
        return "小雨"
    if "rain" in base:
        return "雨"
    return {"clearsky": "晴", "fair": "晴间多云", "partlycloudy": "多云",
            "cloudy": "阴", "fog": "雾"}.get(base, "多云")

def _fetch_met_norway():
    # Independent fallback for Open-Meteo 429s. MET Norway requires an
    # identifying User-Agent; the public board repo is the contact point.
    url = ("https://api.met.no/weatherapi/locationforecast/2.0/compact"
           f"?lat={LAT:.4f}&lon={LON:.4f}")
    d = get_json(url, headers={
        "User-Agent": "FamilyBoard/1.0 (+https://github.com/sandy6675/kindle-daily-board)"})
    series = d["properties"]["timeseries"]
    if not series:
        raise ValueError("MET Norway returned no forecast steps")
    first = series[0]["data"]["instant"]["details"]
    by_day = {}
    for i, step in enumerate(series):
        when = datetime.fromisoformat(step["time"].replace("Z", "+00:00")).astimezone(TZ)
        details = step["data"]["instant"]["details"]
        bucket = by_day.setdefault(when.date().isoformat(),
                                   {"date": when.date().isoformat(), "temps": [],
                                    "precip_mm": 0.0, "symbol": None, "symbol_hour": None})
        bucket["temps"].append(details["air_temperature"])
        next_1 = step["data"].get("next_1_hours") or {}
        next_6 = step["data"].get("next_6_hours") or {}
        spacing_hours = 1
        if i + 1 < len(series):
            following = datetime.fromisoformat(
                series[i + 1]["time"].replace("Z", "+00:00")).astimezone(TZ)
            spacing_hours = (following - when).total_seconds() / 3600
        precip_step = next_6 if spacing_hours > 1 and next_6 else next_1
        bucket["precip_mm"] += float(
            (precip_step.get("details") or {}).get("precipitation_amount") or 0)
        symbol = ((next_6.get("summary") or {}).get("symbol_code")
                  or (next_1.get("summary") or {}).get("symbol_code"))
        if symbol and (bucket["symbol_hour"] is None
                       or abs(when.hour - 12) < abs(bucket["symbol_hour"] - 12)):
            bucket["symbol"] = symbol
            bucket["symbol_hour"] = when.hour
    days = []
    for date_text in sorted(by_day):
        bucket = by_day[date_text]
        days.append({"date": date_text,
                     "text": _met_symbol_text(bucket["symbol"] or "cloudy"),
                     "min": min(bucket["temps"]), "max": max(bucket["temps"]),
                     "precip_mm": round(bucket["precip_mm"], 1)})
    return {
        "source": "MET Norway",
        "fetched_at": datetime.now(TZ).isoformat(),
        "current": {"temp": first["air_temperature"],
                    "humidity": first["relative_humidity"],
                    "wind": first["wind_speed"] * 3.6},
        "days": days,
    }

def fetch_weather():
    errors = []
    for fetcher in (_fetch_open_meteo, _fetch_met_norway):
        try:
            data = fetcher()
            lines = _format_weather(data)
            try:
                WEATHER_CACHE.write_text(json.dumps(data, ensure_ascii=False),
                                         encoding="utf-8")
            except Exception as e:
                print(f"weather cache write failed: {e}", file=sys.stderr)
            if data["source"] != "Open-Meteo":
                print(f"weather source: {data['source']} (primary unavailable)",
                      file=sys.stderr)
            return lines
        except Exception as e:
            errors.append(f"{fetcher.__name__}: {e}")
    # Last resort: yesterday's forecast still contains a forecast for
    # today. Label it as such rather than presenting it as current.
    try:
        cached = json.loads(WEATHER_CACHE.read_text(encoding="utf-8"))
        fetched = datetime.fromisoformat(cached["fetched_at"])
        age_hours = (datetime.now(TZ) - fetched).total_seconds() / 3600
        if age_hours <= 36:
            print(f"weather sources failed ({'; '.join(errors)}); "
                  f"using {age_hours:.1f}h-old cached forecast", file=sys.stderr)
            return _format_weather(cached, stale=True)
    except Exception as e:
        errors.append(f"cache: {e}")
    raise RuntimeError("; ".join(errors))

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

def fit_warm(draw, warm, fnt, max_w):
    """One-line fit for the bottom quote: full text first; if too long,
    drop the author name; if still too long, drop the source (book title)
    too, leaving only the quote itself. Truncate only as a last resort."""
    import re
    if draw.textlength(warm, font=fnt) <= max_w:
        return warm
    m = re.match(r"^(.*。)《([^》]+)》(.*)$", warm)
    if m:
        quote, book = m.group(1), m.group(2)
        no_author = f"{quote}《{book}》"
        if draw.textlength(no_author, font=fnt) <= max_w:
            return no_author
        if draw.textlength(quote, font=fnt) <= max_w:
            return quote
        return truncate(draw, quote, fnt, max_w)
    return truncate(draw, warm, fnt, max_w)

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
    def fit_font(text, size):
        while size > 24 and d.textlength(text, font=font(size)) > W - 2 * M:
            size -= 1
        return font(size)
    d.text((M, 98), weather, font=fit_font(weather, 35), fill=0)
    if weather_future:
        d.text((M, 142), weather_future, font=fit_font(weather_future, 30), fill=60)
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
    warm = fit_warm(d, warm_for_day(today), font(36), W - 2 * M)
    d.text(((W - d.textlength(warm, font=font(36))) / 2, warm_y), warm, font=font(36), fill=0)
    img.save(out)
    print(f"saved {out} {img.size} weather={weather} warm={warm}")

if __name__ == "__main__":
    main()
