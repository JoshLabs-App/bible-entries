#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""条目↔讲道双向关联：按经文范围重叠自动匹配，人工关联优先。

排序：人工关联(related_entry_ids) > 经文范围精确重叠 > 同章 > 同卷。
讲道是解释层，不是证据层；匹配结果只用于推荐相关讲道。
"""
import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def parse_ref(ref):
    """'18:28-19:16' / '5:2' / '11章' / '7:53-8:11' -> (ch_start, v_start, ch_end, v_end)"""
    s = str(ref).strip()
    m = re.match(r"^(\d+)章$", s)
    if m:
        c = int(m.group(1)); return (c, 1, c, 999)
    m = re.match(r"^(\d+):(\d+)-(\d+):(\d+)$", s)
    if m:
        return tuple(int(x) for x in m.groups())
    m = re.match(r"^(\d+):(\d+)-(\d+)$", s)
    if m:
        c, a, b = (int(x) for x in m.groups()); return (c, a, c, b)
    m = re.match(r"^(\d+):(\d+)$", s)
    if m:
        c, v = (int(x) for x in m.groups()); return (c, v, c, v)
    m = re.match(r"^(\d+)-(\d+)章", s)
    if m:
        a, b = (int(x) for x in m.groups()); return (a, 1, b, 999)
    return None


def entry_ranges(entry):
    out = []
    for r in entry.get("scripture_refs") or []:
        if isinstance(r, dict) and not r.get("cross_ref"):
            p = parse_ref(r.get("ref", ""))
            if p:
                out.append(p)
    return out


def sermon_range(sermon):
    sr = sermon.get("scripture_range") or {}
    cs = sr.get("chapter_start")
    if cs is None:
        return None
    return (cs, sr.get("verse_start") or 1, sr.get("chapter_end") or cs, sr.get("verse_end") or 999)


def _overlap(a, b):
    return (a[0], a[1]) <= (b[2], b[3]) and (b[0], b[1]) <= (a[2], a[3])


def match_score(entry, sermon):
    """返回 (等级, 说明)：3人工 2精确重叠 1同章 0同卷 -1不匹配"""
    if entry.get("id") in (sermon.get("related_entry_ids") or []):
        return 3, "人工关联"
    entry_books = {r.get("book") for r in (entry.get("scripture_refs") or [])
                   if isinstance(r, dict) and not r.get("cross_ref")}
    if (sermon.get("scripture_range") or {}).get("book") not in entry_books:
        return -1, "不同卷"
    sr = sermon_range(sermon)
    if sr is None:
        return -1, "讲道无经文范围"
    ranges = entry_ranges(entry)
    if not ranges:
        return -1, "条目无本卷经文范围，不自动匹配讲道"
    # 只有讲道节范围已知时才算精确重叠；仅章级范围降为同章，避免误报精确匹配
    if (sermon.get("scripture_range") or {}).get("verse_start"):
        for r in ranges:
            if _overlap(r, sr):
                return 2, "经文节范围精确重叠"
    for r in ranges:
        if r[0] <= sr[2] and sr[0] <= r[2]:
            return 1, "同章"
    return 0, "同卷"
    return -1, "不同卷"


def _speaker_key(speaker):
    """讲员多样性归一：『约翰·派博』与『派博』视为同一讲员。"""
    s = str(speaker or "").strip()
    return s.split("·")[-1] if "·" in s else s


def _quality(sermon):
    """同相关性等级内的质量分：有音频 > 有文字稿；时长适中（15–45 分钟）加分。"""
    q = 0.0
    if sermon.get("has_audio"):
        q += 10
    if sermon.get("has_text"):
        q += 3
    d = sermon.get("duration_seconds")
    if d:
        minutes = d / 60
        if 15 <= minutes <= 45:
            q += 8
        elif 10 <= minutes < 15 or 45 < minutes <= 60:
            q += 4
        elif minutes > 90:
            q -= 4
    return q


_RELATED_CACHE = {}

def related_sermons(entry, sermons, limit=5):
    _key = (entry.get("id"), id(sermons), limit)
    if _key in _RELATED_CACHE:
        return _RELATED_CACHE[_key]
    result = _related_sermons_uncached(entry, sermons, limit)
    _RELATED_CACHE[_key] = result
    return result

def _related_sermons_uncached(entry, sermons, limit=5):
    """排序：相关性等级（人工>精确节范围>同章>同卷）为纲，等级权重 100，
    同等级内按质量分（音频/文字/时长适中）；贪心选取时已选讲员每次重复扣 20 分，
    使前 5 篇尽量不同讲员；权重小于等级差（100），实测 620 篇数据下精确匹配篇数不降。"""
    entry_books = {r.get("book") for r in (entry.get("scripture_refs") or [])
                   if isinstance(r, dict) and not r.get("cross_ref")}
    scored = []
    for s in sermons:
        if entry_books and (s.get("scripture_range") or {}).get("book") not in entry_books \
                and entry.get("id") not in (s.get("related_entry_ids") or []):
            continue
        lvl, why = match_score(entry, s)
        if lvl >= 0:
            scored.append({"sermon": s, "match_level": lvl, "match_reason": why,
                           "score": lvl * 100 + _quality(s),
                           "layer_note": "讲员的解释（解释层），非证据来源"})
    scored.sort(key=lambda x: (-x["score"], x["sermon"].get("id") or ""))
    picked, speaker_count = [], {}
    pool = list(scored)
    while pool and len(picked) < limit:
        best = max(enumerate(pool), key=lambda p: (
            p[1]["score"] - 20 * speaker_count.get(
                _speaker_key(p[1]["sermon"].get("speaker")), 0), -p[0]))[1]
        pool.remove(best)
        key = _speaker_key(best["sermon"].get("speaker"))
        speaker_count[key] = speaker_count.get(key, 0) + 1
        picked.append(best)
    return picked


def load_sermons(path=None):
    """默认合并 data/sermons-full/ 全66卷分卷索引（去重后原讲道）；
    显式传 path 时只读该文件。未定主经文文件不参与条目匹配，不载入。"""
    if path:
        p = Path(path)
        if not p.exists():
            return {"status": "待接入真实讲道元数据"}, []
        raw = json.loads(p.read_text(encoding="utf-8"))
        return raw.get("meta") or {}, raw.get("sermons") or []
    full = PROJECT_ROOT / "data" / "sermons-full"
    sermons, seen = [], set()
    if full.exists():
        for f in sorted(full.glob("*.json")):
            if f.name.startswith("UNDETERMINED") or f.name.startswith("_"):
                continue
            raw = json.loads(f.read_text(encoding="utf-8"))
            for s in raw.get("sermons") or []:
                if s.get("id") not in seen:
                    seen.add(s.get("id")); sermons.append(s)
    if sermons:
        return {"status": f"已接入听道全库索引（分卷文件合并 {len(sermons)} 篇已定主经文讲道）",
                "sermon_count": len(sermons)}, sermons
    p = PROJECT_ROOT / "data" / "sermons.json"
    if not p.exists():
        return {"status": "待接入真实讲道元数据"}, []
    raw = json.loads(p.read_text(encoding="utf-8"))
    return raw.get("meta") or {}, raw.get("sermons") or []
