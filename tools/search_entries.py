#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""圣经条目库（约翰福音+使徒行传100条） — 命令行关键词检索。

用法:
    python3 tools/search_entries.py 迦拿
    python3 tools/search_entries.py "水变酒" --json
    python3 tools/search_entries.py 彼得 --data /tmp/copy.json --limit 5

按标题/question_title/plain/背景/经文出处/经文所说等字段加权打分。
无命中时明确输出「条目库中查不到」，退出码仍为 0（查不到不是程序错误）。
仅用 Python 标准库。可被 mcp_server.py import 复用 search()。
"""
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA = PROJECT_ROOT / "data" / "entries.json"


def load_entries(path=DEFAULT_DATA):
    """兼容 {meta, entries} 对象与纯数组两种格式，返回 (meta, entries)。"""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return {}, raw
    if isinstance(raw, dict) and isinstance(raw.get("entries"), list):
        return raw.get("meta") or {}, raw["entries"]
    raise ValueError("数据格式不对：应为 {meta, entries} 对象或纯数组")


def _text(v):
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def _refs_text(entry):
    parts = []
    for r in entry.get("scripture_refs") or []:
        if isinstance(r, dict):
            parts.append(" ".join(_text(r.get(k)) for k in ("book", "ref", "cross_ref")))
        else:
            parts.append(_text(r))
    return " ".join(parts)


# 字段权重：标题最高，其次一句话与出处，背景/经文所说次之
FIELD_WEIGHTS = [
    ("title", 10),
    ("question_title", 8),
    ("plain", 6),
    ("_refs", 6),
    ("scripture_says", 3),
    ("background", 3),
    ("application", 2),
    ("grade_reason", 2),
    ("dispute", 2),
    ("id", 5),
    ("type", 1),
]


STOP_PHRASES = ["是什么意思", "什么意思", "是真实历史人物吗", "在哪里", "是谁", "是什么", "为什么", "怎么", "吗", "呢", "？", "?"]


def expand_terms(query):
    """中文无空格查询：去疑问词后，整词 + 二元组（bigram）匹配。"""
    q = str(query).strip()
    for sp in STOP_PHRASES:
        q = q.replace(sp, " ")
    parts = [t for t in q.replace("，", " ").replace(",", " ").split() if t]
    terms = []  # (term, factor)
    for p in parts:
        terms.append((p, 1.0))
        if len(p) >= 4:
            for i in range(len(p) - 1):
                terms.append((p[i:i + 2], 0.35))
    return terms


def score_entry(entry, terms):
    fields = {}
    for name, _w in FIELD_WEIGHTS:
        fields[name] = _refs_text(entry) if name == "_refs" else _text(entry.get(name))
    extra = _text(entry.get("evidence_items")) + _text(entry.get("interpretations"))
    score = 0.0
    for term, factor in terms:
        t = term.lower()
        if not t:
            continue
        for name, weight in FIELD_WEIGHTS:
            if t in fields[name].lower():
                score += weight * factor
        if t in extra.lower():
            score += 2 * factor
    return round(score, 2)


def search(query, entries, limit=10):
    """返回按分数降序的 [{entry, score}]，只含 score>0 的命中。"""
    terms = expand_terms(query)
    hits = []
    for e in entries:
        if not isinstance(e, dict):
            continue
        s = score_entry(e, terms)
        if s >= 6:  # 阈值防 bigram 弱匹配把库外问题误报为命中
            hits.append({"entry": e, "score": s})
    hits.sort(key=lambda h: (-h["score"], h["entry"].get("id") or ""))
    return hits[:limit]


def summarize(entry, width=90):
    plain = _text(entry.get("plain")).strip()
    return plain if len(plain) <= width else plain[:width] + "…"


def main(argv):
    args = argv[1:]
    as_json = "--json" in args
    args = [a for a in args if a != "--json"]
    data_path, limit, query_parts = DEFAULT_DATA, 10, []
    i = 0
    while i < len(args):
        if args[i] == "--data" and i + 1 < len(args):
            data_path = Path(args[i + 1]); i += 2
        elif args[i] == "--limit" and i + 1 < len(args):
            limit = int(args[i + 1]); i += 2
        else:
            query_parts.append(args[i]); i += 1
    query = " ".join(query_parts).strip()
    if not query:
        print("用法: python3 tools/search_entries.py <查询词> [--json] [--data 路径] [--limit N]",
              file=sys.stderr)
        return 2
    try:
        _meta, entries = load_entries(data_path)
    except FileNotFoundError:
        print(f"数据文件不存在: {data_path}", file=sys.stderr)
        return 2
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"数据读取失败: {exc}", file=sys.stderr)
        return 2

    hits = search(query, entries, limit=limit)
    if as_json:
        print(json.dumps({
            "query": query,
            "found": bool(hits),
            "message": "" if hits else "条目库中查不到",
            "results": [{
                "id": h["entry"].get("id"),
                "title": h["entry"].get("title"),
                "question_title": h["entry"].get("question_title"),
                "type": h["entry"].get("type"),
                "grade": h["entry"].get("grade"),
                "plain": h["entry"].get("plain"),
                "scripture_refs": h["entry"].get("scripture_refs"),
                "score": h["score"],
            } for h in hits],
        }, ensure_ascii=False, indent=2))
        return 0

    if not hits:
        print(f"条目库中查不到与「{query}」相关的条目。")
        print("（请勿凭空编造；可换关键词再查，或明确告知提问者库中没有。）")
        return 0
    print(f"查到 {len(hits)} 条（查询: {query}）:")
    for h in hits:
        e = h["entry"]
        refs = "；".join(
            (r.get("ref") or "") for r in (e.get("scripture_refs") or []) if isinstance(r, dict))
        print(f"- [{e.get('id')}] {e.get('title')}（{e.get('type')}，考证档:{e.get('grade')}，"
              f"分数:{h['score']}）{refs}")
        print(f"  {summarize(e)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
