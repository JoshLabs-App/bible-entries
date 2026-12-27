#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""约翰福音50条条目样板 — 数据校验。

用法:
    python3 tools/validate.py [数据文件路径]   # 默认 data/entries.json
    python3 tools/validate.py --data /tmp/copy.json

数据格式约定（两种都兼容）:
    1) 对象: {"meta": {...}, "entries": [...]}
    2) 纯数组: [...]
推荐用对象格式，meta 里放 version / updated 等版本信息。

退出码: 0=通过(可有警告), 1=有错误, 2=文件读不了/JSON坏了。
仅用 Python 标准库。
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

EXPECTED_TOTAL = None  # 66卷推广后总数动态，按卷门禁见 main 报告
EXPECTED_BY_TYPE = {"person": 0, "place": 0, "artifact": 0, "event": 0, "question": 0}
TYPES = set(EXPECTED_BY_TYPE)
GRADES = {"确证", "有争议", "推测"}
# 场景/难度枚举：覆盖常见中文写法与英文别名，避免数据作者用词差异误报；
# 不在此集合内的值报错，逼数据作者统一用词（新词请先加到这里再用）。
SCENES = {
    "主日学", "小组查经", "小组", "查经", "讲道", "讲台", "个人灵修", "灵修",
    "慕道友", "慕道", "传福音", "青少年", "儿童", "亲子", "成人", "新信徒", "备课", "护教",
    "门训", "探访", "安慰", "节期", "圣诞", "复活节", "受难周",
    "sunday_school", "small_group", "sermon", "devotion", "outreach",
    "youth", "children", "family", "adult", "new_believer", "discipleship",
}
DIFFICULTIES = {
    "入门", "进阶", "深入", "简单", "中等", "较难", "难", "基础", "中级", "高级",
    "beginner", "intermediate", "advanced", "easy", "medium", "hard",
}
# minutes 允许的分钟数（整数或数字字符串）；也允许 "5分钟" 写法
MINUTES_ALLOWED = {1, 2, 3, 5, 8, 10, 15, 20, 30, 45, 60}
ID_RE = re.compile(r"^[A-Z0-9]{2,3}-[PLAEQ][0-9]{2}$")
STRENGTH_WORDS = ("强", "中", "弱")
# 夸大语拦截：查具体夸大句式；含否定词的句子（如“不得写证明圣经…”）不算
EXAGGERATION_PATTERNS = [
    "证明圣经是真的", "证明圣经真实", "证明了圣经", "证明圣经无误",
    "铁证如山证明", "科学证明圣经",
]
NEGATION_WORDS = ("不", "勿", "禁", "避免", "切勿", "不要", "不得", "不能", "并非")

# 必须存在且非空的核心字段
REQUIRED_NONEMPTY = [
    "id", "type", "title", "question_title", "plain", "scripture_refs",
    "scripture_says", "background", "grade", "grade_reason",
    "interpretations", "application", "sources", "images",
    "scenes", "minutes", "difficulty", "verification_status",
    "license", "updated",
]
# 必须存在（可以为空字符串/空列表/null）的字段
REQUIRED_PRESENT = [
    "evidence_items", "dispute", "geo", "relations", "timeline",
    "links", "last_verified", "errata",
]


def load_entries(path):
    """读数据文件，兼容 {meta, entries} 对象与纯数组两种格式。返回 (meta, entries)。"""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return None, raw
    if isinstance(raw, dict) and isinstance(raw.get("entries"), list):
        return raw.get("meta") or {}, raw["entries"]
    raise ValueError("数据格式不对：应为 {meta, entries} 对象或纯数组")


def is_empty(v):
    return v is None or (isinstance(v, (str, list, dict)) and len(v) == 0) \
        or (isinstance(v, str) and not v.strip())


def iter_strings(obj):
    """递归产出对象里所有字符串（用于全文夸大语扫描）。"""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from iter_strings(v)


def check_exaggeration(entry, label, errors):
    for text in iter_strings(entry):
        # 按句切分，含否定词的句子跳过（如规范说明“不得写证明圣经…”）
        for sentence in re.split(r"[。！？!?；;\n]", text):
            if any(neg in sentence for neg in NEGATION_WORDS):
                continue
            for pat in EXAGGERATION_PATTERNS:
                if pat in sentence:
                    errors.append(f"{label}: 出现夸大语「{pat}」，考证档只评历史考证/识别，不得宣称证明经文")


def parse_minutes(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, str):
        m = re.search(r"\d+", v)
        return int(m.group()) if m else None
    return None


def validate(meta, entries):
    errors, warnings = [], []

    # ---- 计数 ----
    by_type = Counter(e.get("type") for e in entries if isinstance(e, dict))
    for t in by_type:
        if t not in TYPES:
            errors.append(f"出现未知 type: {t!r}（允许: {sorted(TYPES)}）")

    # ---- id 格式与去重 ----
    ids = []
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            errors.append(f"第 {i + 1} 条不是对象")
            continue
        eid = e.get("id")
        if not isinstance(eid, str) or not ID_RE.match(eid or ""):
            errors.append(f"第 {i + 1} 条 id 格式不对: {eid!r}（应为小写字母/数字/连字符/下划线）")
        else:
            ids.append(eid)
    dup = [x for x, c in Counter(ids).items() if c > 1]
    if dup:
        errors.append(f"id 重复: {dup}")
    id_set = set(ids)

    # ---- 逐条校验 ----
    for e in entries:
        if not isinstance(e, dict):
            continue
        label = f"[{e.get('id') or e.get('title') or '?'}]"

        for f in REQUIRED_NONEMPTY:
            if f not in e or is_empty(e.get(f)):
                errors.append(f"{label} 必填字段缺失或为空: {f}")
        for f in REQUIRED_PRESENT:
            if f not in e:
                warnings.append(f"{label} 缺少字段（可为空但应存在）: {f}")

        if e.get("grade") and e["grade"] not in GRADES:
            errors.append(f"{label} grade 应为 {sorted(GRADES)} 之一，实际 {e['grade']!r}")

        # scenes: 列表（也兼容单个字符串）
        scenes = e.get("scenes")
        if isinstance(scenes, str):
            scenes = [scenes]
        if isinstance(scenes, list):
            for s in scenes:
                if s not in SCENES:
                    errors.append(f"{label} scenes 含未登记场景 {s!r}（新场景先登记到 validate.py 的 SCENES）")
        elif scenes is not None:
            errors.append(f"{label} scenes 应为列表，实际 {type(scenes).__name__}")

        minutes = parse_minutes(e.get("minutes"))
        if e.get("minutes") is not None and minutes not in MINUTES_ALLOWED:
            errors.append(f"{label} minutes 应为 {sorted(MINUTES_ALLOWED)} 之一，实际 {e.get('minutes')!r}")

        if e.get("difficulty") and e["difficulty"] not in DIFFICULTIES:
            errors.append(f"{label} difficulty 应为 {sorted(DIFFICULTIES)} 之一，实际 {e['difficulty']!r}")

        # scripture_refs 结构
        refs = e.get("scripture_refs")
        if isinstance(refs, list):
            for r in refs:
                if not isinstance(r, dict) or is_empty(r.get("ref")):
                    errors.append(f"{label} scripture_refs 每项须含非空 ref: {r!r}")

        # sources: 至少1个、citation非空、verified=true 必须有 url+verified_date
        sources = e.get("sources")
        if isinstance(sources, list):
            if len(sources) < 1:
                errors.append(f"{label} sources 至少 1 个")
            for s in sources:
                if not isinstance(s, dict) or is_empty(s.get("citation")):
                    errors.append(f"{label} source 的 citation 不能为空: {s!r}")
                    continue
                if s.get("verified") is True:
                    if is_empty(s.get("url")):
                        errors.append(f"{label} source 已核实(verified=true)但缺 url: {s.get('citation')}")
                    if is_empty(s.get("verified_date")):
                        errors.append(f"{label} source 已核实(verified=true)但缺 verified_date: {s.get('citation')}")

        # images: 至少1项且 image_type 非空（真实性标签，缺了拦截）
        images = e.get("images")
        if isinstance(images, list):
            if len(images) < 1:
                errors.append(f"{label} images 至少 1 项（须带真实性标签 image_type）")
            for im in images:
                if not isinstance(im, dict) or is_empty(im.get("image_type")):
                    errors.append(f"{label} image 缺真实性标签 image_type，拦截: {im!r}")

        # 文物条目: evidence_items 至少1项，association 含关联强度词
        if e.get("type") == "artifact":
            ev = e.get("evidence_items")
            if not isinstance(ev, list) or len(ev) < 1:
                errors.append(f"{label} 文物条目须有至少 1 项 evidence_items")
            else:
                for item in ev:
                    assoc = (item or {}).get("association") or ""
                    if not any(w in assoc for w in STRENGTH_WORDS):
                        errors.append(
                            f"{label} evidence association 须含关联强度词（强/中/弱）: "
                            f"{(item or {}).get('name')!r} association={assoc!r}")

        # relations target 必须存在
        rels = e.get("relations")
        if isinstance(rels, list):
            for r in rels:
                target = (r or {}).get("target_id") if isinstance(r, dict) else None
                if not target:
                    errors.append(f"{label} relation 缺 target_id: {r!r}")
                elif target not in id_set:
                    errors.append(f"{label} relation 指向不存在的条目: {target}")
                elif target == e.get("id"):
                    warnings.append(f"{label} relation 指向自己")

        # interpretations 结构（警告级）
        interps = e.get("interpretations")
        if isinstance(interps, list):
            for it in interps:
                if not isinstance(it, dict) or is_empty(it.get("view")):
                    warnings.append(f"{label} interpretation 缺 view: {it!r}")
                elif is_empty(it.get("attribution")):
                    warnings.append(f"{label} interpretation 缺 attribution（观点须署名）: {it.get('view')[:30]}")

        check_exaggeration(e, label, errors)

    return errors, warnings


def main(argv):
    args = [a for a in argv[1:] if a != "--data"]
    path = Path(args[0]) if args else PROJECT_ROOT / "data" / "entries.json"
    if not path.is_absolute() and not path.exists():
        alt = PROJECT_ROOT / path
        if alt.exists():
            path = alt
    print(f"校验文件: {path}")
    try:
        meta, entries = load_entries(path)
    except FileNotFoundError:
        print("✗ 文件不存在")
        return 2
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"✗ 读取失败: {exc}")
        return 2

    fmt = "对象 {meta, entries}" if meta is not None else "纯数组"
    print(f"格式: {fmt}；条目数: {len(entries)}；meta: {meta or '（无）'}")
    by_type = Counter(e.get("type") for e in entries if isinstance(e, dict))
    print("类型分布: " + ", ".join(f"{t}={by_type.get(t, 0)}" for t in EXPECTED_BY_TYPE))
    from collections import defaultdict
    per_book = defaultdict(lambda: [0, 0])
    for e in entries:
        if isinstance(e, dict) and e.get("id"):
            k = str(e["id"]).split("-")[0]
            per_book[k][1] += 1
            if e.get("verification_status") == "source_checked":
                per_book[k][0] += 1
    print("逐卷核实率（门禁≥80%）:")
    for k in sorted(per_book):
        ok, tot = per_book[k]
        print(f"  {k}: {ok}/{tot} = {ok/tot:.0%}" + ("  ⚠未达门禁" if tot and ok/tot < 0.8 else ""))

    errors, warnings = validate(meta, entries)
    if warnings:
        print(f"\n警告 {len(warnings)} 条:")
        for w in warnings:
            print(f"  ⚠ {w}")
    if errors:
        print(f"\n✗ 错误 {len(errors)} 条:")
        for err in errors:
            print(f"  ✗ {err}")
        print("\n校验未通过。")
        return 1
    print("\n✓ 校验通过（无错误）。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
