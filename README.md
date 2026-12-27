# 圣经条目库 Bible Entries（全66卷 2,081 条）

正式站：https://askbible.me/tiaomu/ · MCP：https://askbible.me/tiaomu/mcp（search_entries / get_entry）

一份条目库，多个入口：全66卷人物、地点、文物、事件、难解经文共 **2,081 条**，每条四层分开——**经文怎么说 / 背景与证据 / 解释（署名） / 应用**。考证档（确证/有争议/推测）只评历史考证与人物、地点识别的确定程度，**不评经文本身**。

## 你想问的问题 → 去哪看

| 问题 | 入口 |
|---|---|
| 彼拉多是真实历史人物吗？毕士大池在哪里？ | 正式站检索页，或条目页 `entries/JN-A01.html`、`JN-L06.html` |
| 使徒行传4章小组查经 | 条目 `AC-E03`（彼得约翰被捕）、`AC-E04`（凡物公用与巴拿巴）、`AC-Q02`（4:12） |
| 没网/微信里想查 | 正式站 offline.html 离线单文件（含全66卷1919全文） |
| 小组查经要讲义 | `dist/讲义.pdf` / `dist/讲义.md` |
| 背人物地点 | `dist/anki.tsv` 导入 Anki |
| 让 AI 照库回答 | `skills/bible-entry-guide/` 或 MCP `https://askbible.me/tiaomu/mcp` |
| 相关讲道（听到） | 条目页「相关讲道」区块；听道全库去重后 7,235 篇原讲道，本库索引已定主经文 5,547 篇（只索引链接） |
| 地图 | 条目页内嵌「看到」真实地图（kd.askbible.me）与深链 |

## 真实数字

- 条目 2,081：全66卷（人物493/地点376/文物319/事件399/难解494）
- 来源核实 source_checked 1,967/2,081（94.5%），每卷≥80%；114条draft待核项写在条目里，不冒充已核实
- 经文：全66卷1,189章31,104节（1919官话和合译本原版，公有领域），繁简切换
- 讲道：听道全库源行10,732（音频课7,587+文字3,145），去重后原讲道7,235篇；1,189章覆盖有音频680/有文字1,089/空章0（呈现口径）。620篇只是约翰福音未去重子集
- 图片：只用授权清楚的真图（公版/CC0/CC BY/CC BY-SA），逐张记来源与许可；人物头像为古典艺术形象，标注非真容；无授权保持无图
- 坐标：OpenBible.info Geocoding（CC BY 4.0），争议地标 disputed_approx

## 怎么用 / 怎么改

```bash
python3 tools/validate.py
python3 tools/build.py
python3 tools/search_entries.py 巴拿巴
python3 tools/mcp_server.py
```

改一条条目（`data/entries.json`）后重跑 build，全部形态更新。禁止手改 `dist/`。

## 勘误

站内勘误表单 https://askbible.me/tiaomu/errata.html（预填条目编号），或 GitHub Issues。注明条目 id、错误位置与依据来源。

## 许可拆分

- **自有注释条目**：CC BY 4.0（`LICENSE-CONTENT`）
- **代码**：MIT（`LICENSE-CODE`）
- **经文**：官话和合译本 **1919 年原版（神版）公有领域**（维基文库转录）。1988 新标点和合本与 2010 修订版仍受版权保护，本库未使用
- **讲道**：版权归讲员/原机构，只索引元数据+链接，不含音频/全文；讲道是解释层，不是证据来源
- **图片**：逐张许可见条目 images 字段（公版/CC0/CC BY/CC BY-SA）
- **坐标**：OpenBible.info Geocoding CC BY 4.0
- 神学课程、诗歌内容不进入本条目库

数据版本 1.0.0（2026-12-27）。
