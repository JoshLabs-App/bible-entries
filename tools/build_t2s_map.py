#!/usr/bin/env python3
"""Derive tools/t2s_map.json （繁->简 single-char map) by verse-aligning
baibanbao/chinese-union-version-bible data/source-cut.json.gz （繁体） with
data/source-cus.json.gz （简体）.

IMPORTANT: cut/cus are the MODERN-punctuation Union Version. They are used
ONLY to derive glyph correspondences, never as scripture text. The 1919
text in data/scripture/ comes solely from the Wikisource transcription
mirror (see build_scripture_1919.py).

Method: strip whitespace/punctuation from both sides of each verse; the
two sides have identical length for every one of the 31,103 verses and
every traditional char maps to exactly one simplified char across the
whole corpus (verified in-script), so positional pairing is exact, not
statistical. A small manual supplement (MANUAL below) covers 1919 old
glyphs absent from the modern text （爲/裏/衆/喫/...); it is disclosed in
data/scripture/README-1919.md.
"""
import base64, collections, gzip, json, os, re, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOBS = {  # git blob shas from the repo tree (data/ dir), 2026-12-27
    "source-cut": "8f09720a867e7131ebf267791d7b186a34c1d87f",
    "source-cus": "9fada2c1a9736f62e8fd1b3847cfbc8937de0477",
}
# 1919 old/variant glyphs not present in modern cut, with their simplified
# equivalents (standard variant->simplified correspondences; identity where
# the char is already the simplified form but absent from cut).
MANUAL = dict(zip(
    "爲裏着衆衞喫豫旣眞羣汚纔塲徧輭牀寃躱愼畧朶鈎燄卽彀窰儆疎躭睏僱繙稭鬬犂絃槪顚餧峯倂蹧効罣粃罎僞尅昇餬甎煖噝跥徵遶顋堦麅崗陞竈韮嶽諠譁騌鑪豔賸箒缾蝱覩枴勅",
    "为里着众卫吃预既真群污才场遍软床冤躲慎略朵钩焰即够窑警疏耽困雇翻秸斗犁弦概颠喂峰并糟效挂秕坛伪克升糊砖暖咝跺征绕腮阶狍岗升灶韭岳喧哗鬃炉艳剩帚瓶虻睹拐敕"))
MANUAL.update({c: c for c in "姐姆泯幌藤楷爹胄"})

def fetch(name, sha):
    cache = f"/tmp/b1919/{name}.json"
    if os.path.exists(cache):
        return json.load(open(cache, encoding='utf-8'))
    sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
    from dynamic_credentials import add_surrogate_to_request, read_json_response
    req = urllib.request.Request(
        f"https://api.github.com/repos/baibanbao/chinese-union-version-bible/git/blobs/{sha}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "muse"})
    add_surrogate_to_request(req, "custom.github-automation",
                             allowed_hosts=["api.github.com", "github.com"])
    with urllib.request.urlopen(req, timeout=120) as r:
        d = read_json_response(r)
    text = gzip.decompress(base64.b64decode(d["content"])).decode('utf-8')
    os.makedirs("/tmp/b1919", exist_ok=True)
    open(cache, 'w', encoding='utf-8').write(text)
    return json.loads(text)

def verses(doc):
    return {(b["nr"], c["chapter"], v["verse"]): v["text"]
            for b in doc["books"] for c in b["chapters"] for v in c["verses"]}

STRIP = re.compile(r'[\s，。、；：？！「」『』（）〈〉《》·…—\-]')

def main():
    trad = verses(fetch("source-cut", BLOBS["source-cut"]))
    simp = verses(fetch("source-cus", BLOBS["source-cus"]))
    assert set(trad) == set(simp) and len(trad) == 31103
    pairs = collections.defaultdict(collections.Counter)
    for k in trad:
        a, b = STRIP.sub('', trad[k]), STRIP.sub('', simp[k])
        assert len(a) == len(b), k
        for x, y in zip(a, b):
            pairs[x][y] += 1
    derived = {}
    for x, c in pairs.items():
        (y, n), = c.most_common(1)
        assert len(c) == 1, (x, c)  # deterministic 1-1 in source
        if ord(x) >= 0x2E80:  # drop latin/digit/entity residue keys
            derived[x] = y
    print("derived entries", len(derived))
    overlap = {k: (derived[k], v) for k, v in MANUAL.items()
               if k in derived and derived[k] != v}
    assert not overlap, overlap
    t2s = dict(sorted({**derived, **MANUAL}.items()))
    print("manual supplement", len(MANUAL), "total map", len(t2s))
    with open(os.path.join(ROOT, "tools", "t2s_map.json"), 'w', encoding='utf-8') as f:
        json.dump(t2s, f, ensure_ascii=False, indent=0, sort_keys=True)
        f.write("\n")
    # coverage over the 1919 text
    cnt = collections.Counter()
    sdir = os.path.join(ROOT, "data", "scripture")
    for fn in os.listdir(sdir):
        if fn.endswith(".json"):
            d = json.load(open(os.path.join(sdir, fn), encoding='utf-8'))
            for ch in d["chapters"].values():
                for t in ch.values():
                    cnt.update(t)
    cjk = {c: n for c, n in cnt.items()
           if ord(c) >= 0x2E80 and c not in '、。．〈〉『』（）'}
    for label, m in [("derived only", derived), ("with manual", t2s)]:
        unc = {c: n for c, n in cjk.items() if c not in m}
        print(label, "distinct coverage %.2f%% (%d/%d)" % (
            100 * (1 - len(unc) / len(cjk)), len(cjk) - len(unc), len(cjk)),
            "occurrence coverage %.4f%%" % (
            100 * (1 - sum(unc.values()) / sum(cjk.values()))))
        print(" uncovered:", sorted(unc.items(), key=lambda x: -x[1])[:100])

if __name__ == "__main__":
    main()
