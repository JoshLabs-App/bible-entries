#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""圣经条目库（约翰福音+使徒行传100条） — 最小 MCP stdio JSON-RPC server（仅标准库）。

协议版本 2024-11-05，实现 initialize / ping / tools/list / tools/call。
工具: search_entries{query}, get_entry{id}。
用法: python3 tools/mcp_server.py [--data data/entries.json]
数据兼容 {meta, entries} 对象与纯数组两种格式。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from search_entries import load_entries, search  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROTOCOL_VERSION = "2024-11-05"

ANSWER_RULES = (
    "照库回答规范（必须遵守）："
    "1) 回答圣经人物/地点/文物/事件/问题前，先用 search_entries 查库，再用 get_entry 取全文；"
    "2) 回答须引用条目编号（id）与经文出处；"
    "3) 库中先引条目证据、再推荐相关讲道并标明讲员与“这是讲员的解释”，不得把讲道当证据来源（讲道数据待接入时明说待接入，不编造）；经文为1919官话和合译本原版（公有领域）；查不到就明确说「条目库中查不到」，不得凭空编造条目、来源或出处；"
    "4) 四层分开呈现：经文怎么说 / 背景与证据 / 解释（署名） / 应用，不得混写；"
    "5) 考证档（确证/有争议/推测）只评历史考证/识别，不评经文本身，"
    "不得宣称某文物或发现证明了经文。"
)

TOOLS = [
    {
        "name": "search_entries",
        "description": "按关键词检索圣经条目库（约翰福音+使徒行传），返回命中条目的 id/标题/一句话/考证档/出处。"
                       + ANSWER_RULES,
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "查询词，如人名、地名、文物名、事件或经文出处"},
                "limit": {"type": "integer", "description": "最多返回条数，默认 10"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_entry",
        "description": "按条目 id 取完整条目（四层内容、来源与核实状态、图片真实性标签、关联条目）。"
                       + ANSWER_RULES,
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string", "description": "条目编号，如 search_entries 返回的 id"},
            },
            "required": ["id"],
        },
    },
]


class Server:
    def __init__(self, data_path):
        self.data_path = data_path
        self._meta, self._entries = None, None

    def entries(self):
        if self._entries is None:
            self._meta, self._entries = load_entries(self.data_path)
        return self._entries

    def call_tool(self, name, arguments):
        arguments = arguments or {}
        if name == "search_entries":
            query = str(arguments.get("query") or "").strip()
            if not query:
                return {"found": False, "message": "查询词为空", "results": []}
            hits = search(query, self.entries(), limit=int(arguments.get("limit") or 10))
            if not hits:
                return {"query": query, "found": False,
                        "message": "条目库中查不到", "results": []}
            return {"query": query, "found": True, "results": [{
                "id": h["entry"].get("id"), "title": h["entry"].get("title"),
                "question_title": h["entry"].get("question_title"),
                "type": h["entry"].get("type"), "grade": h["entry"].get("grade"),
                "plain": h["entry"].get("plain"),
                "scripture_refs": h["entry"].get("scripture_refs"),
                "score": h["score"],
            } for h in hits]}
        if name == "get_entry":
            eid = str(arguments.get("id") or "").strip()
            for e in self.entries():
                if isinstance(e, dict) and e.get("id") == eid:
                    return {"found": True, "entry": e}
            return {"found": False, "message": f"条目库中查不到编号为 {eid} 的条目"}
        raise ValueError(f"未知工具: {name}")

    def handle(self, msg):
        method = msg.get("method")
        mid = msg.get("id")
        params = msg.get("params") or {}
        # 通知（无 id）不回包
        if mid is None:
            return None
        try:
            if method == "initialize":
                result = {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "bible-entry-sample", "version": "0.1.0"},
                    "instructions": ANSWER_RULES,
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                payload = self.call_tool(params.get("name"), params.get("arguments"))
                result = {
                    "content": [{"type": "text",
                                 "text": json.dumps(payload, ensure_ascii=False, indent=2)}],
                    "isError": False,
                }
            else:
                return {"jsonrpc": "2.0", "id": mid,
                        "error": {"code": -32601, "message": f"Method not found: {method}"}}
        except Exception as exc:  # noqa: BLE001 - 工具错误以 isError 返回，不崩 server
            if method == "tools/call":
                result = {"content": [{"type": "text", "text": f"工具执行错误: {exc}"}],
                          "isError": True}
            else:
                return {"jsonrpc": "2.0", "id": mid,
                        "error": {"code": -32603, "message": str(exc)}}
        return {"jsonrpc": "2.0", "id": mid, "result": result}


def main(argv):
    data_path = PROJECT_ROOT / "data" / "entries.json"
    if "--data" in argv:
        data_path = Path(argv[argv.index("--data") + 1])
    server = Server(data_path)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = server.handle(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
