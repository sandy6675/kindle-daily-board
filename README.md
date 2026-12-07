# Kindle 每日信息看板

为 Kindle 558 / KOReader DayPane 生成 1072×1448 黑白 PNG 看板。

## 当前版本：无 AI API

- **新闻：** BBC World、BBC Technology、The Guardian World、The Guardian Technology 的公开 RSS。自动抓取、按时间筛选、跨来源去重，展示英文原文标题及媒体提供的 RSS 摘要。不会将标题拼接伪装成 AI 综合改写。
- **天气：** Open-Meteo 免费接口，使用宜春坐标，显示当前温度、天气状况、当天最低/最高温和湿度。
- **英语 Tips：** 本地词库，每天轮换 3 条新闻英语表达；词库可在 `data/tips.json` 扩充。
- **图片：** Python + Pillow，固定 1072×1448，黑白 PNG。
- **自动部署：** GitHub Actions 每天北京时间 06:30、18:30 运行；也支持手动执行。GitHub schedule 可能有几分钟延迟。

## Kindle 图片地址

`https://sandy6675.github.io/kindle-daily-board/board.png`

DayPane 插件继续使用这个 URL，无需更改。

## 配置

宜春坐标、时区及字体路径位于 `config.json`。此版本不调用 AI API，不需要 API 密钥、GitHub Secrets 或额外付费服务。

## 说明

RSS 摘要的内容和长度由媒体决定；部分新闻源可能只提供标题。英文内容是原始报道标题及摘要，不是 AI 综合改写，也不附加机器翻译。若 RSS 源临时不可用，生成过程会记录错误；至少需要一条新闻和有效天气数据才通过发布前校验。

首次完整生成与 Pages 发布验证：2026-12-07 23:34（北京时间）。
