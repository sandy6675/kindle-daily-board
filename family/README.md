# 家庭留言看板

Kindle 558 家庭留言看板：编辑页在 Cloudflare Worker `family-board`（KV 存储），
看板图 https://family-board.leon6675.workers.dev/board.png ，每天 06:12/18:12 由 Muse 定时任务运行 tools/generate_family_board.py 生成并上传。
勾选规则：浏览器勾选已完成，次日 06:12 生成时删除；未勾选保留。
