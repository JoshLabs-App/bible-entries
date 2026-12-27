#!/usr/bin/env python3
"""Build data/scripture/<CODE>.json for all 66 books from the 1919 官话和合译本
(神版) transcription mirrored at GitHub raylexlee/bible2zhtts
(<繁体卷名>/converted.txt, itself a mirror of Wikisource 聖經(和合本)).

Fetch via GitHub API (custom.github-automation surrogate credential).
Raw files are cached under /tmp/b1919/raw/ when present.

Parsing rules (disclosed in data/scripture/README-1919.md):
- chapter header lines 第X章編輯 / 第X篇編輯 (Psalms); nav line before ch.1 dropped
- verse lines: <n><text>; combined-verse lines <n> <n+1><text> (Wikisource
  合节排版) are split at editorial split points in SPLITS below
- embedded combined verses (〡<n> mid-line: HEB 7:18, ROM 15:4),
  REV 12:17-18 (unlabelled) and JHN 7:53/8:1 (cross-chapter) also split
- 〡-〩 quotation-segment markers removed (as in existing scripture-john/acts)
- U+3000 挪抬 space before 神 normalised to a normal space (as existing files)
"""
import json, os, re, sys, urllib.parse, urllib.request, base64
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = "/tmp/b1919/raw"
FETCHED = "2026-12-27"

# code, English, simplified title, traditional title (verified against repo tree),
# canonical chapter count
BOOKS = [
 ("GEN","Genesis","创世记","創世記",50),("EXO","Exodus","出埃及记","出埃及記",40),
 ("LEV","Leviticus","利未记","利未記",27),("NUM","Numbers","民数记","民數記",36),
 ("DEU","Deuteronomy","申命记","申命記",34),("JOS","Joshua","约书亚记","約書亞記",24),
 ("JDG","Judges","士师记","士師記",21),("RUT","Ruth","路得记","路得記",4),
 ("1SA","1 Samuel","撒母耳记上","撒母耳記上",31),("2SA","2 Samuel","撒母耳记下","撒母耳記下",24),
 ("1KI","1 Kings","列王纪上","列王紀上",22),("2KI","2 Kings","列王纪下","列王紀下",25),
 ("1CH","1 Chronicles","历代志上","歷代志上",29),("2CH","2 Chronicles","历代志下","歷代志下",36),
 ("EZR","Ezra","以斯拉记","以斯拉記",10),("NEH","Nehemiah","尼希米记","尼希米記",13),
 ("EST","Esther","以斯帖记","以斯帖記",10),("JOB","Job","约伯记","約伯記",42),
 ("PSA","Psalms","诗篇","詩篇",150),("PRO","Proverbs","箴言","箴言",31),
 ("ECC","Ecclesiastes","传道书","傳道書",12),("SNG","Song of Songs","雅歌","雅歌",8),
 ("ISA","Isaiah","以赛亚书","以賽亞書",66),("JER","Jeremiah","耶利米书","耶利米書",52),
 ("LAM","Lamentations","耶利米哀歌","耶利米哀歌",5),("EZK","Ezekiel","以西结书","以西結書",48),
 ("DAN","Daniel","但以理书","但以理書",12),("HOS","Hosea","何西阿书","何西阿書",14),
 ("JOL","Joel","约珥书","約珥書",3),("AMO","Amos","阿摩司书","阿摩司書",9),
 ("OBA","Obadiah","俄巴底亚书","俄巴底亞書",1),("JON","Jonah","约拿书","約拿書",4),
 ("MIC","Micah","弥迦书","彌迦書",7),("NAM","Nahum","那鸿书","那鴻書",3),
 ("HAB","Habakkuk","哈巴谷书","哈巴谷書",3),("ZEP","Zephaniah","西番雅书","西番雅書",3),
 ("HAG","Haggai","哈该书","哈該書",2),("ZEC","Zechariah","撒迦利亚书","撒迦利亞書",14),
 ("MAL","Malachi","玛拉基书","瑪拉基書",4),("MAT","Matthew","马太福音","馬太福音",28),
 ("MRK","Mark","马可福音","馬可福音",16),("LUK","Luke","路加福音","路加福音",24),
 ("JHN","John","约翰福音","約翰福音",21),("ACT","Acts","使徒行传","使徒行傳",28),
 ("ROM","Romans","罗马书","羅馬書",16),("1CO","1 Corinthians","哥林多前书","哥林多前書",16),
 ("2CO","2 Corinthians","哥林多后书","哥林多後書",13),("GAL","Galatians","加拉太书","加拉太書",6),
 ("EPH","Ephesians","以弗所书","以弗所書",6),("PHP","Philippians","腓立比书","腓立比書",4),
 ("COL","Colossians","歌罗西书","歌羅西書",4),
 ("1TH","1 Thessalonians","帖撒罗尼迦前书","帖撒羅尼迦前書",5),
 ("2TH","2 Thessalonians","帖撒罗尼迦后书","帖撒羅尼迦後書",3),
 ("1TI","1 Timothy","提摩太前书","提摩太前書",6),("2TI","2 Timothy","提摩太后书","提摩太後書",4),
 ("TIT","Titus","提多书","提多書",3),("PHM","Philemon","腓利门书","腓利門書",1),
 ("HEB","Hebrews","希伯来书","希伯來書",13),("JAS","James","雅各书","雅各書",5),
 ("1PE","1 Peter","彼得前书","彼得前書",5),("2PE","2 Peter","彼得后书","彼得後書",3),
 ("1JN","1 John","约翰一书","約翰一書",5),("2JN","2 John","约翰二书","約翰二書",1),
 ("3JN","3 John","约翰三书","約翰三書",1),("JUD","Jude","犹大书","猶大書",1),
 ("REV","Revelation","启示录","啟示錄",22),
]

# Editorial split points for combined verses: (code, chapter, first_verse) ->
# list of substrings, each starting the next verse. Split points follow the
# standard CUV versification; the combined line itself is the Wikisource
# transcription's own layout (see README-1919.md for the full list/caveat).
SPLITS = {
 ("GEN",24,29):["看見金環"],
 ("EXO",38,14):["在門的左右"],
 ("LEV",3,14):["兩個腰子"],
 ("NUM",1,20):["共有"],("NUM",1,22):["共有"],("NUM",1,24):["共有"],
 ("NUM",1,26):["共有"],("NUM",1,28):["共有"],("NUM",1,30):["共有"],
 ("NUM",1,32):["共有"],("NUM",1,34):["共有"],("NUM",1,36):["共有"],
 ("NUM",1,38):["共有"],("NUM",1,40):["共有"],("NUM",1,42):["共有"],
 ("NUM",1,45):["共有"],
 ("NUM",4,39):["共有"],("NUM",4,43):["共有"],("NUM",4,47):["共有"],
 ("DEU",4,32):["這樣的大事"],
 ("DEU",13,12):["有些匪類"],
 ("DEU",13,17):["你要聽從耶和華"],
 ("DEU",15,4):["（在耶和華"],
 ("DEU",28,13):["耶和華就必使你作首"],
 ("DEU",28,58):["你若不謹守遵行"],
 ("DEU",29,10):["你們的妻子"],
 ("DEU",30,9):["因爲耶和華必再喜悅你"],
 ("JOS",3,10):["並且他必在你們面前趕出"],
 ("JOS",21,9):["因爲給他們拈出頭一鬮"],
 ("JDG",20,27):["以色列人問耶和華說"],
 ("1SA",25,30):["耶和華賜福與我主的時候"],
 ("2SA",3,9):["廢去掃羅的位"],
 ("1CH",4,17):["米列又娶猶大女子爲妻"],
 ("1CH",16,12):["你們要記念"],
 ("1CH",16,39):["每日早晚"],
 ("2CH",30,18):["希西家爲他們禱告"],
 ("NEH",12,28):["因爲歌唱的人"],
 ("EST",1,13):["王問他們說"],
 ("EST",8,11):["十二月、就是亞達月"],
 ("JOB",10,20):["求你停手寬容我"],
 ("JOB",38,37):["那時、誰能傾倒"],
 ("JOB",38,39):["少壯獅子在隱密處埋伏"],
 ("PSA",8,6):["使萬物","空中的鳥"],
 ("PSA",49,8):["因爲贖他生命的價值極貴"],
 ("PSA",63,5):["我也要以歡樂的嘴唇讚美你"],
 ("PSA",76,8):["神起來施行審判"],
 ("PSA",92,2):["早晨傳揚你的慈愛"],
 ("PSA",105,5):["你們要記念"],
 ("PSA",116,18):["你們要讚美耶和華"],
 ("PSA",135,1):["耶和華的僕人"],
 ("PRO",23,31):["終久是咬你如蛇"],
 ("PRO",26,18):["他就像瘋狂的人"],
 ("ECC",7,27):["我心仍要尋找"],
 ("ISA",4,3):["那時、賸在錫安"],
 ("ISA",65,6):["必將你們的罪孽"],
 ("JER",34,8):["叫各人任他希伯來的僕人"],
 ("JER",34,18):["在我面前立約"],
 ("JER",43,5):["與先知耶利米"],
 ("EZK",16,56):["那受了凌辱的亞蘭衆女"],
 ("EZK",18,10):["乃在山上喫過祭偶像之物"],
 ("EZK",39,26):["我在許多國的民眼前"],
 ("HOS",12,4):["在伯特利遇見耶和華"],
 ("ZEP",2,1):["趁命令沒有發出"],
 ("LUK",1,1):["是照傳道的人"],
 ("LUK",2,34):["叫許多人心裏的意念顯露出來"],
 ("ACT",1,24):["叫他得這使徒的位分"],
 ("ACT",4,29):["一面伸出你的手來"],
 ("ROM",15,3):["從前所寫的聖經"],
 ("EPH",6,2):["使你得福"],
 ("COL",2,20):["服從那不可拿"],
 ("HEB",7,17):["先前的條例"],
 ("REV",12,17):["那時龍就站在海邊的沙上"],
}

CN = {'零':0,'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9}
def cn_num(s):
    s = s.replace('零','')
    if '百' in s:
        a,b = s.split('百',1); return CN[a]*100 + (cn_num(b) if b else 0)
    if '十' in s:
        a,b = s.split('十',1); return (CN[a] if a else 1)*10 + (CN[b] if b else 0)
    return CN[s]

CHAP = re.compile(r'^第([一二三四五六七八九十百零]+)[章篇]編輯$')
VERSE = re.compile(r'^(\d+)((?:\s\d+)*)(.*)$')
QUOTE_MARK = re.compile(r'[〡〢〣〤〥〦〧〨〩〸〹〺]')

def fetch(trad):
    fn = os.path.join(CACHE, trad + ".txt")
    if os.path.exists(fn) and os.path.getsize(fn) > 0:
        return open(fn, encoding='utf-8').read()
    sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
    from dynamic_credentials import add_surrogate_to_request, read_json_response
    path = "/repos/raylexlee/bible2zhtts/contents/" + urllib.parse.quote(trad + "/converted.txt")
    req = urllib.request.Request("https://api.github.com" + path,
        headers={"Accept":"application/vnd.github+json","User-Agent":"muse"})
    add_surrogate_to_request(req, "custom.github-automation",
                             allowed_hosts=["api.github.com","github.com"])
    with urllib.request.urlopen(req, timeout=120) as r:
        d = read_json_response(r)
    text = base64.b64decode(d["content"]).decode('utf-8')
    os.makedirs(CACHE, exist_ok=True)
    open(fn, 'w', encoding='utf-8').write(text)
    return text

def clean(text):
    text = QUOTE_MARK.sub('', text)
    text = text.replace('　', ' ')          # 挪抬 U+3000 -> normal space
    return text

def parse(code, trad, raw):
    chapters, cur, combined = {}, None, []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        m = CHAP.match(line)
        if m:
            cur = cn_num(m.group(1)); chapters[cur] = {}; continue
        if cur is None:
            continue  # chapter nav line
        m = VERSE.match(line)
        assert m, (code, line)
        first = int(m.group(1))
        extra = [int(x) for x in m.group(2).split()]
        text = clean(m.group(3))
        # embedded combined verse: 〡<n> was stripped by clean(); detect on raw
        emb = [int(x) for x in re.findall(r'〡(\d+)', m.group(3))]
        if emb:
            extra = emb
            text = re.sub(r'〡\d+', '', m.group(3))
            text = clean(text)
        verses = [first] + extra
        if len(verses) == 1 and (code, cur, first) in SPLITS:
            verses = [first, first + 1]  # unlabelled combined verse (REV 12:17-18)
        if len(verses) > 1:
            combined.append((cur, verses))
            markers = SPLITS.get((code, cur, first))
            assert markers and len(markers) == len(verses) - 1, \
                (code, cur, verses, text[:60])
            parts, rest = [], text
            for mk in markers:
                i = rest.index(mk)
                # keep a preceding 挪抬 space with the following verse
                if i > 0 and rest[i-1] == ' ':
                    i -= 1
                parts.append(rest[:i]); rest = rest[i:]
            parts.append(rest)
        else:
            parts = [text]
        for v, t in zip(verses, parts):
            assert v not in chapters[cur], (code, cur, v)
            chapters[cur][v] = t
    # JHN 7:53 is merged into 8:1 in the transcription; split to match the
    # existing scripture-john.json versification.
    if code == "JHN":
        t = chapters[8][1]
        marker = "耶穌卻往橄欖山去"
        i = t.index(marker)
        chapters[7][53] = t[:i]
        chapters[8][1] = t[i:]
        combined.append((7, [53, "8:1"]))
    return chapters, combined

OLD_CHARS = "爲衆眞喫纔旣繙裏呌麼着"
CROSSCHECK = {
 "GEN": "2026-12-27 抽创1（31节）与 mondain-dev/cuv-1919 仓 tex/gen/gen_1.tex 逐节对照"
        "（宏 \\chientien=、\\yuentien=．\\chuan=。\\Chuan=○段落圈，见 cuv.tex 定义）："
        "措辞与旧标点一致，两源均有神前挪抬；差异仅字形（该仓作規範字為/眾/裡/著，"
        "本文件作1919旧字爲/衆/裏/着）与1:28一处标点（该仓「賜福給他們、」本文件"
        "「賜福給他們．」），未见措辞错误。详见 README-1919.md。",
 "PSA": "2026-12-27 browser.open 维基文库「聖經(和合本)/詩篇」页抽诗8（9节）对照："
        "节文与本文件一致，含6/7/8合节排版（页面作「6 7 8你派他管理…」）；"
        "页面繁体转换作爲→为等规范字，本文件保留镜像旧字。合节拆分点为编辑判断。",
 "DEU": "2026-12-27 browser.open 维基文库「聖經(和合本)/申命記」页抽申4（49节）与"
        "申13:12-18对照：节文一致，含4:32-33、13:12-13、13:17-18合节排版；"
        "拆分点为编辑判断。",
 "REV": "2026-12-27 browser.open 维基文库「聖經(和合本)/啟示錄」页抽启12（17行）对照："
        "节文一致；页面12:17含「那時龍就站在海邊的沙上」未标18节，本文件按通行分节"
        "拆为12:18，拆分点为编辑判断。",
 "JHN": "与现有 data/scripture-john.json 逐节比对（见 README-1919.md 差异表）；"
        "7:53在转录中并入8:1首句，本文件按现有约翰卷分节拆出。",
 "ACT": "与现有 data/scripture-acts.json 逐节比对（见 README-1919.md 差异表）；"
        "1:24-25、4:29-30合节拆分点与现有使徒行传卷一致。",
}

def main():
    outdir = os.path.join(ROOT, "data", "scripture")
    os.makedirs(outdir, exist_ok=True)
    summary = []
    for code, en, simp, trad, nchap in BOOKS:
        raw = fetch(trad)
        chapters, combined = parse(code, trad, raw)
        assert sorted(chapters) == list(range(1, nchap + 1)), (code, sorted(chapters))
        gaps = []
        for c in range(1, nchap + 1):
            vs = sorted(chapters[c])
            if vs != list(range(1, len(vs) + 1)):
                gaps.append((c, vs))
        assert not gaps, (code, gaps)
        nverses = sum(len(v) for v in chapters.values())
        full = "".join(t for ch in chapters.values() for t in ch.values())
        old = {c: full.count(c) for c in OLD_CHARS if full.count(c)}
        bracket = [f"{c}:{v}" for c in sorted(chapters) for v in sorted(chapters[c])
                   if chapters[c][v].startswith('〈')
                   and chapters[c][v].rstrip('。．').endswith('〉')]
        notes = []
        if combined:
            notes.append("合节拆分（编辑判断，拆分点见 README-1919.md）："
                         + "、".join(f"{c}:{vs[0]}-{vs[-1]}" for c, vs in combined))
        if bracket:
            notes.append("括注异文整节照录保留〈〉：" + "、".join(bracket))
        if code == "1CH":
            notes.append("21:31「大衞說、這就是耶和華　神的殿…」1919分节属21章，"
                         "现代版作22:1；本文件照1919转录分节，故21章31节、22章18节。")
        if code == "HEB":
            notes.append("11:6「必須信有神，且信他…」有一处现代逗号，系转录异例，照录未改（全库唯一）。")
        if code == "JON":
            notes.append("镜像卷首导航行只列1-3章，正文4章齐全。")
        meta = {
            "code": code,
            "book": en,
            "title": simp,
            "title_traditional": trad,
            "version": "官话和合译本1919年原版（神版）",
            "rights": "1919年原版已属公有领域；1988新标点和合本、2010和合本修订版仍受版权保护，本文件未使用",
            "source": f"维基文库「聖經 (和合本)/{trad}」转录镜像 GitHub raylexlee/bible2zhtts {trad}/converted.txt",
            "source_url": "https://zh.wikisource.org/wiki/"
                          + urllib.parse.quote(f"聖經_(和合本)/{trad}"),
            "mirror_url": "https://github.com/raylexlee/bible2zhtts/blob/main/"
                          + urllib.parse.quote(f"{trad}/converted.txt"),
            "fetched_date": FETCHED,
            "chapters": nchap,
            "verses": nverses,
            "verse_counts_by_chapter": {str(c): len(chapters[c])
                                        for c in range(1, nchap + 1)},
            "version_evidence": {
                "punctuation": "旧式标点 、 与 ．、无现代标点体系、无小标题",
                "old_chars": old,
                "nuotai": f"神字前挪抬空格共{full.count(' 神')}处（U+3000规范为普通空格，与现有约翰/使徒行传卷一致）",
            },
            "transcription_notes": notes,
            "crosscheck": CROSSCHECK.get(code,
                "未逐卷独立对照；全库校验与抽查（创1、诗8、申4/13、启12、约/徒全卷比对）见 README-1919.md。"),
        }
        doc = {"meta": meta,
               "chapters": {str(c): {str(v): chapters[c][v]
                                     for v in sorted(chapters[c])}
                            for c in range(1, nchap + 1)}}
        with open(os.path.join(outdir, code + ".json"), 'w', encoding='utf-8') as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
        summary.append((code, simp, nchap, nverses, combined, bracket))
        print(code, simp, nchap, nverses,
              "combined", len(combined), "bracket", bracket)
    print("TOTAL chapters", sum(s[2] for s in summary),
          "verses", sum(s[3] for s in summary))
    json.dump([[s[0], s[1], s[2], s[3],
                [[c, vs] for c, vs in s[4]], s[5]] for s in summary],
              open("/tmp/b1919/summary.json", 'w'), ensure_ascii=False)

if __name__ == "__main__":
    main()
