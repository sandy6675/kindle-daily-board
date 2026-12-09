# Kindle 每日信息看板

为 Kindle 558 / KOReader DayPane 生成 1072×1448 黑白 PNG 看板。

## 当前版本：无 AI API

- **新闻：** 多家国际媒体公开 RSS。自动抓取、按时间筛选、跨来源去重；每条只显示分类/媒体来源和英文标题，不显示摘要。
- **天气：** Open-Meteo 免费接口，使用宜春坐标，显示当前温度、天气状况、当天最低/最高温和湿度。
- **待办事项：** 读取 `data/reminders.json`，显示所有未完成提醒，包括没有截止日期的提醒。
- **日程：** 读取 `data/calendar.json`，显示今天起未来 10 天（含今天）的日历事项，按日期排序。
- **英语 Tips：** 本地词库，每天轮换新闻英语表达；词库可在 `data/tips.json` 扩充。
- **图片：** Python + Pillow，固定 1072×1448，黑白 PNG。
- **自动部署：** GitHub Actions 每天北京时间 06:30、18:30 运行；也支持手动执行。GitHub schedule 可能有几分钟延迟。

## iPhone 日历与提醒事项数据格式

iPhone 快捷指令将分别更新以下两个公开 JSON 文件。只上传适合公开展示的标题和日期，不要包含私人备注、地址、联系方式或敏感信息。

`data/calendar.json` 示例：

```json
{
  "updatedAt": "2026-12-09T08:00:00+08:00",
  "events": [
    {
      "date": "2026-12-10",
      "time": "14:00",
      "title": "项目讨论",
      "calendar": "Work"
    }
  ]
}
```

`data/reminders.json` 示例：

```json
{
  "updatedAt": "2026-12-09T08:00:00+08:00",
  "items": [
    {"title": "整理阅读笔记", "completed": false},
    {"title": "确认出行安排", "completed": false}
  ]
}
```

日历只展示 `date` 在今天至未来第 9 天之间的事项；提醒事项只展示 `completed: false` 的项目。没有日期的提醒无需填写日期字段。

## Kindle 图片地址

`https://sandy6675.github.io/kindle-daily-board/board.png`

DayPane 插件继续使用这个 URL，无需更改。

## 配置

宜春坐标、时区及字体路径位于 `config.json`。此版本不调用 AI API，不需要 API 密钥、GitHub Secrets 或额外付费服务。

## 说明

RSS 摘要的内容和长度由媒体决定；部分新闻源可能只提供标题。英文内容是原始报道标题及摘要，不是 AI 综合改写，也不附加机器翻译。若 RSS 源临时不可用，生成过程会记录错误；至少需要一条新闻和有效天气数据才通过发布前校验。

首次完整生成与 Pages 发布验证：2026-12-07 23:34（北京时间）。
