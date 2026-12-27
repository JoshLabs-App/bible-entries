---
name: bible-entry-guide
description: 约翰福音50条条目库（人物/地点/文物/事件/问题）的检索与照库回答规范。用户问约翰福音相关人物、地点、文物、事件、疑难问题，或要备课/讲义/查经材料时使用：先查库、引条目编号与经文出处、四层分开、查不到明说、不编造来源。
---

# 约翰福音条目库使用指南

## 何时用

- 用户问约翰福音里的人物、地点、文物、事件或疑难问题（如「迦拿在哪里」「毕士大池子挖到了吗」「尼哥底母是谁」）。
- 备课、小组查经、主日学、讲道材料需要有出处、带考证档的条目内容。
- 需要把条目做成讲义、Anki 卡、离线页等导出物（用 `tools/build.py` 生成）。

不适用：条目库覆盖范围之外的问题（其他书卷、系统神学争论的裁决等）——这类问题不要硬套条目库，直接说明库中没有，再按一般方式回答并标明不是出自条目库。

## 数据位置

- 条目数据：`~/workspace/bible-entry-sample/data/entries.json`
  格式为对象 `{"meta": {...}, "entries": [...]}`（工具也兼容纯数组）。共 50 条：
  person 15 / place 10 / artifact 10 / event 10 / question 5。
- 工具目录：`~/workspace/bible-entry-sample/tools/`
  - `search_entries.py` 命令行检索
  - `mcp_server.py` MCP stdio server（工具 `search_entries` / `get_entry`）
  - `validate.py` 数据校验（改完数据必跑）
  - `build.py` 生成 `dist/`（检索页、条目页、离线版、讲义、Anki、sitemap、llms.txt、听到索引、小小圣经场景骨架）
- 生成物：`~/workspace/bible-entry-sample/dist/`

## 检索方法

优先用 MCP（若已接入）：先 `search_entries{query}` 找候选，再 `get_entry{id}` 取全文。

没有 MCP 时用命令行（工作目录 `~/workspace/bible-entry-sample/`）：

```bash
python3 tools/search_entries.py 迦拿
python3 tools/search_entries.py "毕士大" --json
python3 tools/search_entries.py 彼得 --limit 5
```

检索按标题、一句话（plain）、经文出处、背景等加权打分。换关键词多查两次再下结论；
无命中时工具会明确输出「条目库中查不到」。

改数据后校验：`python3 tools/validate.py`（可带路径参数校验临时副本）。
重新生成产物：`python3 tools/build.py`。

## 回答规范（必须遵守）

1. **先查库，后回答。** 约翰福音相关问题先检索条目库，不凭记忆直接答。
2. **引用条目编号与经文出处。** 每条结论标明出自哪条（如「条目 `cana`，约翰福音 2:1-11」），
   经文只引出处与短引，不大段复制和合本全文。
3. **四层分开，不得混写：**
   - 一、经文怎么说（`scripture_says`）
   - 二、背景与证据（`background`、`evidence_items`、争议点 `dispute`）
   - 三、解释（`interpretations`，各家观点必须署名 `attribution`，不把一家之言写成定论）
   - 四、应用（`application`）
4. **考证档边界。** 考证档（确证 / 有争议 / 推测）只评历史考证/识别，不评经文本身。
   回答时带上档位与定档理由（`grade_reason`）；文物条目要说明关联强度（强/中/弱）。
   不得宣称某文物或考古发现证明了经文，不得用「证明圣经是真的」一类夸大语。
5. **查不到就明说。** 库中没有的，明确说「条目库中查不到」，不要用相近条目冒充，
   不要编造条目、来源、收藏地、年代或出处。
6. **来源与核实状态如实呈现。** 引用来源时看 `sources[].verified`：
   已核实的给链接与核实日期；待核实（`pending`）的必须标明待核实，不能当已确认事实陈述。
7. **图片带真实性标签。** 提到或展示图片时注明 `image_type`（如实拍/复原图/示意图/AI生成），
   不把示意图或 AI 图说成实物照片。
8. **关联条目顺藤摸瓜。** 回答末尾可提示 `relations` 里的关联条目编号，方便继续查。

## 数据维护约定（改条目时）

- 每条必填核心字段不得为空；`sources` 至少 1 个且 `citation` 非空；
  `verified=true` 必须同时有 `url` 与 `verified_date`。
- `images` 至少 1 项且每项 `image_type` 非空（真实性标签，缺了校验会拦截）。
- 文物条目 `evidence_items[].association` 必须含关联强度词（强/中/弱）。
- `relations[].target_id` 必须指向库中存在的条目。
- 全文不得出现夸大语（如「证明圣经是真的」），校验会拦截。
- 改完跑 `python3 tools/validate.py` 通过后再跑 `python3 tools/build.py`。

## 经文与讲道（补充规范）

9. **经文版本。** 本库经文为官话和合译本 1919 年原版（神版，公有领域，`data/scripture-john.json`，约翰福音 21 章 879 节）。引用经文时注明此版本；不得把 1988 新标点和合本或 2010 修订版文本当作本库经文。
10. **讲道是解释层。** 回答先引条目证据（经文/背景/来源），再推荐相关讲道，并标明讲员与「这是讲员的解释」；不得把讲道当证据来源。讲道数据在 `data/sermons.json`（样板期为待接入状态，无真实讲道时明说待接入，不编造标题/讲员/链接）。讲道版权归讲员/原机构，本库只做索引。
