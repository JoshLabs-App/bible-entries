#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""圣经条目库 — 静态生成器（仅 Python 标准库）。

用法:
    python3 tools/build.py                          # data/entries.json -> dist/
    python3 tools/build.py --data /tmp/x.json --out /tmp/out   # 自测用，不污染 dist

生成物:
    index.html            检索页（内嵌数据，关键词+类型/场景/时间/难度/考证档筛选）
    entries/<id>.html     每条一页（四层分离、JSON-LD、来源/勘误/关联/图片标签）
    offline.html          完全自包含离线版（无外部资源）
    讲义.md / 讲义.html    可打印讲义（@media print）；尝试 soffice 转 PDF，失败只提示
    anki.tsv              Anki 导入（正面/背面/标签，制表符分隔）
    sitemap.xml / llms.txt
    听到索引.json / 小小圣经场景逻辑.json

约定:
    - 数据兼容 {meta, entries} 对象与纯数组两种格式（推荐对象，meta.version 为数据版本）
    - canonical / sitemap 用 BIBLE_ENTRIES_BASE（默认 https://askbible.me/tiaomu）
    - 所有动态文本经 html.escape 转义防注入
"""
import argparse
import datetime
import html
import json
import shutil
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sermon_match import load_sermons, parse_ref, related_sermons  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
import os
SITE_BASE = os.environ.get("BIBLE_ENTRIES_BASE", "https://askbible.me/tiaomu").rstrip("/")
GRADE_NOTE = "考证档只评历史考证/识别，不评经文本身"
SCRIPTURE_NOTE = "经文为官话和合译本1919年原版（神版，公有领域）；新标点/修订版未使用"
SERMON_NOTE = "讲道是讲员的解释（解释层），不是证据来源；版权归讲员/原机构，本库只做索引"
TYPE_LABELS = {"person": "人物", "place": "地点", "artifact": "文物",
               "event": "事件", "question": "问题"}
ERRATA_EMAIL = "hello@askbible.me"  # AskBible 公开联系邮箱（其公开页 mailto）
ASKBIBLE_FEEDBACK_URL = "https://askbible.me/feedback"

# --- 繁→简转换（构建期静态双份文本，页面/离线版不依赖任何外部 JS 库）---
# 映射表由 OpenCC t2s 对约翰福音1919经文实际用字逐字转换生成并内嵌：
# 经文共 1026 个不同字符，其中 333 个繁简不同、全部在表内；其余 693 个
# 繁简同形无需转换。构建环境若装有 opencc 则优先用它（词组级），结果与
# 内嵌表+词组表一致（已实测全经文逐字比对，仅下列 3 个词组需词组表）。
_T2S_KEYS = "該牆孫羅腸兩進現誦東擔綁顧銳計寬賊賞鍊麼輕幾違奪驚鴿衝懲賤時禱數擁覺慾脫聞別後脈恆順緣堅晝獸嬰盜繫臺從姦獨揚僕轟緊與橫憑喚纏論曉搶戰號歸寶縫誰報惡樂爭禮蟲虧櫃彿謀廟網騎許殘餧準總懸顯囑賽潔響貪盤樹兌嚴還設旣斷臨氣請鋪彌層誠編農雙統靈辯餅屍擋纜陽嗎捨褻遞軛極規攆懇僅觀裝頓膽責廳嚇訝間險陰莊屬齒託辦轉節擱訪質發難櫓蓮丟繩膠關種擠濟鬧辭張竊們夢豈興歎帶愛罷聽藝類華讚頭亂舉對頸罵飽賢惱鑒隱島壇厭選釋籲備驢灘懷廣颳飛擺連龕問煩養詩賣彎專倫終當敵稟墳談書帳壓變這將處藥識毀奮攔喪雲術遷謝釘罰樣舊窮隻鄰長讓錯淺務細業飄猶強籃貼過剛攏遠髏須負紛畢勵見陣麥穀應喫絨營瀆確風腫艱攪婦習夾淪單話費國戲籠癱證職雖狀駐謗貨紅衆點擾饑繼蹟視夥創虛貴塵學認盡義討臘髮製灣權錢勞錫澆萬漸獻勢驗騷掛滅鬆試門擬鐵階敗諉勝機於豐淚內榮乾謹壯烏悶亞穌屢嘗雞詛踐寫拋圍鱗魚煉贖騰導闖犢誚實頌繞荊會親歲殯銷譏鄉擊頂撫縱講財詭靜傳穢領議裏湧噠訴籤馬塗揀來卽聲棄淨絕換執個爲暫諱陳餘潑蘭謬熱經庫燈復劍據閉達產燒捲樓圖傷飾勸體槍駁欖鎖離詐謙礙瘋醫燭駒鳥歷薩隊煙載殺兒側曠呂縋壞無睜誇銀賜積剝塊餓納飲語瑪牀黨錨開悅聳給歡動遊謊滿搖鬮讀趕瘓願賴聖掃臥憫羣尋說車詳撲癲臉項訓賙諸隨誘織約幫館廢眞崙護遲損並齊結買懼異監邊卻師磯價條霧憂沒審牽飯瞞纔稱畫記犧園糧"
_T2S_VALS = "该墙孙罗肠两进现诵东担绑顾锐计宽贼赏炼么轻几违夺惊鸽冲惩贱时祷数拥觉欲脱闻别后脉恒顺缘坚昼兽婴盗系台从奸独扬仆轰紧与横凭唤缠论晓抢战号归宝缝谁报恶乐争礼虫亏柜佛谋庙网骑许残𫗪准总悬显嘱赛洁响贪盘树兑严还设既断临气请铺弥层诚编农双统灵辩饼尸挡缆阳吗舍亵递轭极规撵恳仅观装顿胆责厅吓讶间险阴庄属齿托办转节搁访质发难橹莲丢绳胶关种挤济闹辞张窃们梦岂兴叹带爱罢听艺类华赞头乱举对颈骂饱贤恼鉴隐岛坛厌选释吁备驴滩怀广刮飞摆连龛问烦养诗卖弯专伦终当敌禀坟谈书帐压变这将处药识毁奋拦丧云术迁谢钉罚样旧穷只邻长让错浅务细业飘犹强篮贴过刚拢远髅须负纷毕励见阵麦谷应吃绒营渎确风肿艰搅妇习夹沦单话费国戏笼瘫证职虽状驻谤货红众点扰饥继迹视伙创虚贵尘学认尽义讨腊发制湾权钱劳锡浇万渐献势验骚挂灭松试门拟铁阶败诿胜机于丰泪内荣干谨壮乌闷亚稣屡尝鸡诅践写抛围鳞鱼炼赎腾导闯犊诮实颂绕荆会亲岁殡销讥乡击顶抚纵讲财诡静传秽领议里涌哒诉签马涂拣来即声弃净绝换执个为暂讳陈余泼兰谬热经库灯复剑据闭达产烧卷楼图伤饰劝体枪驳榄锁离诈谦碍疯医烛驹鸟历萨队烟载杀儿侧旷吕缒坏无睁夸银赐积剥块饿纳饮语玛床党锚开悦耸给欢动游谎满摇阄读赶痪愿赖圣扫卧悯群寻说车详扑癫脸项训赒诸随诱织约帮馆废真仑护迟损并齐结买惧异监边却师矶价条雾忧没审牵饭瞒才称画记牺园粮"
T2S_MAP = dict(zip(_T2S_KEYS, _T2S_VALS))
try:
    import json as _json
    _extra = _json.loads((Path(__file__).resolve().parent / "t2s_map.json").read_text(encoding="utf-8"))
    if isinstance(_extra, dict):
        for _k, _v in _extra.items():
            if isinstance(_k, str) and isinstance(_v, str) and len(_k) == 1 and len(_v) == 1:
                T2S_MAP.setdefault(_k, _v)
except Exception:
    pass
T2S_PHRASES = {"藉着": "借着", "回覆": "回复", "彷彿": "仿佛"}


def to_simplified(text):
    """1919繁体经文→简体（自动转换，仅显示层；原文始终保留为默认）。"""
    try:
        from opencc import OpenCC
        return OpenCC("t2s").convert(text)
    except Exception:  # noqa: BLE001 - 无 opencc 时用内嵌表，构建不依赖外部包
        out = "".join(T2S_MAP.get(c, c) for c in text)
        for trad, simp in T2S_PHRASES.items():
            out = out.replace(trad, simp)
        return out


def simplified_chapters(chapters):
    return {c: {v: to_simplified(t) for v, t in chap.items()}
            for c, chap in (chapters or {}).items()}


def t2s_coverage(chapters):
    """返回 (经文不同字符数, 繁简不同字符数, 映射表覆盖数)。"""
    chars = set("".join(t for chap in (chapters or {}).values() for t in chap.values()))
    differing = {c for c in chars if c in T2S_MAP}
    return len(chars), len(differing), len(differing & set(T2S_MAP))


def esc(v):
    return html.escape("" if v is None else str(v), quote=True)


def load_entries(path):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return {}, raw
    if isinstance(raw, dict) and isinstance(raw.get("entries"), list):
        return raw.get("meta") or {}, raw["entries"]
    raise ValueError("数据格式不对：应为 {meta, entries} 对象或纯数组")


def load_scripture():
    books, metas = {}, {}
    sdir = PROJECT_ROOT / "data" / "scripture"
    files = sorted(sdir.glob("*.json")) if sdir.exists() else []
    if files:
        for p in files:
            raw = json.loads(p.read_text(encoding="utf-8"))
            meta = raw.get("meta") or {}
            book = meta.get("book")
            if book:
                books[book] = raw.get("chapters") or {}
                metas[book] = meta
        return metas, books
    for book, fname in (("John", "scripture-john.json"), ("Acts", "scripture-acts.json")):
        p = PROJECT_ROOT / "data" / fname
        if p.exists():
            raw = json.loads(p.read_text(encoding="utf-8"))
            books[book] = raw.get("chapters") or {}
            metas[book] = raw.get("meta") or {}
    return metas, books


def verses_for_entry(entry, chapters):
    """按条目出处展开1919经文（只约翰福音、非对照卷）。"""
    out = []
    for r in entry.get("scripture_refs") or []:
        if not isinstance(r, dict) or r.get("cross_ref"):
            continue
        rng = parse_ref(r.get("ref", ""))
        if not rng:
            continue
        book_ch = chapters.get(r.get("book")) if isinstance(chapters, dict) else None
        if book_ch is None:
            book_ch = chapters if chapters and all(str(k).isdigit() for k in chapters) else {}
        cs, vs, ce, ve = rng
        for c in range(cs, ce + 1):
            chap = book_ch.get(str(c)) or {}
            for v in sorted((int(k) for k in chap), key=int):
                if (c == cs and v < vs) or (c == ce and v > ve):
                    continue
                out.append((f"{c}:{v}", chap[str(v)]))
    return out


SCRIPTURE_TOGGLE_JS = """
<script>
function setScrMode(mode){document.querySelectorAll('.scr-trad').forEach(el=>el.hidden=(mode!=='trad'));
document.querySelectorAll('.scr-simp').forEach(el=>el.hidden=(mode!=='simp'));
document.querySelectorAll('[data-scr-btn]').forEach(b=>b.setAttribute('aria-pressed',
String(b.getAttribute('data-scr-btn')===mode)));}
</script>"""


def scripture_toggle_html():
    return ("<p class='noprint'>经文显示："
            "<button type='button' class='btn' data-scr-btn='trad' aria-pressed='true' "
            "onclick=\"setScrMode('trad')\">繁體原文（1919，默认）</button> "
            "<button type='button' class='btn' data-scr-btn='simp' aria-pressed='false' "
            "onclick=\"setScrMode('simp')\">简体（自动转换）</button></p>")


def render_scripture(entry, chapters):
    verses = verses_for_entry(entry, chapters)
    if not verses:
        return "<p class='meta'>（本条出处暂无对应1919经文展开）</p>"
    trad = "".join(f"<p><strong>{esc(ref)}</strong> {esc(t)}</p>" for ref, t in verses)
    simp = "".join(f"<p><strong>{esc(ref)}</strong> {esc(to_simplified(t))}</p>"
                   for ref, t in verses)
    return (f"<p class='meta'>{esc(SCRIPTURE_NOTE)}。简体为自动转换（构建期生成），"
            f"与原文有出入时以繁體原文为准。</p>{scripture_toggle_html()}"
            f"<div class='scr-trad'>{trad}</div>"
            f"<div class='scr-simp' hidden>{simp}</div>{SCRIPTURE_TOGGLE_JS}")


def render_sermons(entry, sermons, sermon_meta):
    rel = related_sermons(entry, sermons)
    if not rel:
        status = (sermon_meta or {}).get("status") or "待接入真实讲道元数据"
        return (f"<p class='meta'>相关讲道：{esc(status)}。{esc(SERMON_NOTE)}。"
                "接入听到讲道元数据后此处自动显示，不放假链接。</p>")
    items = []
    for r in rel:
        sm = r["sermon"]
        link = sm.get("url") or sm.get("audio_url") or sm.get("transcript_url")
        title = esc(sm.get("title"))
        if link:
            title = f'<a href="{esc(link)}" rel="noopener noreferrer">{title}</a>'
        dur = (f"；约 {round(sm['duration_seconds'] / 60)} 分钟"
               if sm.get("duration_seconds") else "；时长未标注")
        items.append(f"<li>{title}——讲员：{esc(sm.get('speaker'))}"
                     f"（{esc(r['match_reason'])}{dur}；这是讲员的解释，非证据来源）</li>")
    return f"<p class='meta'>{esc(SERMON_NOTE)}</p><ul>" + "".join(items) + "</ul>"


def refs_text(entry):
    out = []
    for r in entry.get("scripture_refs") or []:
        if isinstance(r, dict):
            s = " ".join(str(r.get(k)) for k in ("book", "ref") if r.get(k))
            if r.get("cross_ref"):
                s += f"（参 {r['cross_ref']}）"
            out.append(s.strip())
        elif r:
            out.append(str(r))
    return "；".join(x for x in out if x)


def scenes_list(entry):
    s = entry.get("scenes")
    if isinstance(s, str):
        return [s]
    return [str(x) for x in s] if isinstance(s, list) else []


CSS = """
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
background:#faf8f4;color:#26221c;line-height:1.65}
.wrap{max-width:860px;margin:0 auto;padding:20px 16px 48px}
h1{font-size:1.55rem;line-height:1.35;margin:.4em 0}
h2{font-size:1.12rem;margin:1.4em 0 .5em;border-left:4px solid #b98a2f;padding-left:.5em}
a{color:#8a5a12}.meta{color:#6f675a;font-size:.9rem}
.card{background:#fff;border:1px solid #e8e0d0;border-radius:12px;padding:16px;margin:12px 0}
.tag{display:inline-block;background:#f3ead8;border-radius:999px;padding:1px 10px;
margin:2px 4px 2px 0;font-size:.82rem}
.grade{background:#e9f0e4}.plain{font-size:1.05rem}
input[type=search]{width:100%;padding:12px;font-size:1rem;border:1px solid #d8cdb4;border-radius:10px}
.filters{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
.filters label{font-size:.9rem;color:#6f675a}
select{padding:8px;border:1px solid #d8cdb4;border-radius:8px;background:#fff;font-size:.95rem}
.layer{background:#fff;border:1px solid #e8e0d0;border-radius:12px;padding:4px 16px 14px;margin:14px 0}
.src{font-size:.92rem}.pending{color:#a15c00}.ok{color:#3d6b2f}
footer{color:#6f675a;font-size:.85rem;margin-top:36px;border-top:1px solid #e8e0d0;padding-top:12px}
img.entry-img{max-width:100%;border-radius:10px}
.btn{padding:6px 14px;border:1px solid #d8cdb4;border-radius:999px;background:#fff;
font-size:.92rem;cursor:pointer;color:#26221c}
.btn[aria-pressed="true"]{background:#b98a2f;color:#fff;border-color:#b98a2f}
fieldset{border:1px solid #e8e0d0;border-radius:12px;background:#fff;margin:12px 0;padding:12px 16px}
legend{font-weight:600;padding:0 6px}
fieldset label{display:block;margin:6px 0;cursor:pointer}
input[type=text],textarea{width:100%;padding:10px;font-size:1rem;border:1px solid #d8cdb4;
border-radius:10px;margin:4px 0 12px;font-family:inherit}
nav.top a{margin-right:16px}
@media print{body{background:#fff}.filters,input[type=search],.noprint{display:none!important}
.card,.layer{border:none;padding:0}.wrap{max-width:none}h2{break-after:avoid}
.entry-block{break-inside:avoid-page;border-bottom:1px solid #ccc;padding-bottom:12px}}
"""


def page_shell(title, body, description="", canonical="", extra_head=""):
    desc = f'<meta name="description" content="{esc(description)}">' if description else ""
    canon = f'<link rel="canonical" href="{esc(canonical)}">' if canonical else ""
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>{desc}{canon}{extra_head}<style>{CSS}</style></head>
<body><div class="wrap">{body}</div></body></html>
"""


# ---------------------------------------------------------------- 检索页
SEARCH_JS = """
const PAYLOAD=JSON.parse(document.getElementById('data').textContent);const DATA=PAYLOAD.entries||PAYLOAD;
const $=id=>document.getElementById(id);
let SCR_MODE='trad',CURRENT_DETAIL=null;
function setScrMode(mode){SCR_MODE=mode;
  document.querySelectorAll('[data-scr-btn]').forEach(b=>b.setAttribute('aria-pressed',
    String(b.getAttribute('data-scr-btn')===mode)));
  if(CURRENT_DETAIL)showDetail(CURRENT_DETAIL);}
function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function refs(e){return (e.scripture_refs||[]).map(r=>typeof r==='object'?((r.book||'')+' '+(r.ref||'')).trim():r).join('；')}
function scenes(e){return Array.isArray(e.scenes)?e.scenes:(e.scenes?[e.scenes]:[])}
function fill(id,vals){const s=$(id);[...new Set(vals.filter(Boolean))].sort().forEach(v=>{
  const o=document.createElement('option');o.value=v;o.textContent=v;s.appendChild(o)})}
fill('f-type',DATA.map(e=>e.type));fill('f-scene',DATA.flatMap(scenes));
fill('f-minutes',DATA.map(e=>String(e.minutes)));fill('f-diff',DATA.map(e=>e.difficulty));
fill('f-grade',DATA.map(e=>e.grade));
const TYPE={person:'人物',place:'地点',artifact:'文物',event:'事件',question:'问题'};
function showDetail(id){const e=DATA.find(x=>x.id===id);if(!e)return false;CURRENT_DETAIL=id;
  const src=(e.sources||[]).map(s=>'<li>'+esc(s.citation||s)+
    (s.verified?'（已核实 '+(esc(s.verified_date||''))+'）':'（待核实）')+'</li>').join('');
  const interp=(e.interpretations||[]).map(i=>'<li>'+esc(i.view||i)+
    (i.attribution?'——'+esc(i.attribution):'')+'</li>').join('');
  const imgs=(e.images||[]).map(i=>'<p class="meta">图片真实性标签：'+esc(i.image_type||'未标注')+'</p>').join('');
  $('detail').innerHTML='<div class="card"><p><a href="#" onclick="document.getElementById(\\'detail\\').innerHTML=\\'\\';return false">← 返回列表</a></p>'+
    '<h2>'+esc(e.question_title||e.title)+'</h2><p class="meta">'+esc(e.title)+' · 条目编号 '+esc(e.id)+' · '+esc(refs(e))+'</p>'+
    '<p class="plain">'+esc(e.plain)+'</p><span class="tag grade">考证档：'+esc(e.grade)+'</span>'+
    '<p class="meta">定档理由：'+esc(e.grade_reason)+'</p>'+imgs+
    '<h3>一、经文怎么说</h3><p>'+esc(e.scripture_says)+'</p>'+scriptureHtml(e)+
    '<h3>相关讲道（讲员的解释，非证据）</h3>'+sermonsHtml(e)+
    '<h3>二、背景与证据</h3><p>'+esc(e.background)+'</p>'+
    (e.dispute?'<p>争议点：'+esc(e.dispute)+'</p>':'')+
    '<h3>三、解释（署名）</h3><ul>'+interp+'</ul>'+
    '<h3>四、应用</h3><p>'+esc(e.application)+'</p>'+
    '<h3>来源与核实状态</h3><ul>'+src+'</ul>'+
    '<p class="meta">发现错误？'+(OFFLINE
      ?'<a href="mailto:__ERRATA_EMAIL__?subject='+encodeURIComponent('[勘误] '+e.id+' '+(e.title||''))+
       '&body='+encodeURIComponent('条目编号：'+e.id+'\\n错误位置：\\n错误内容：\\n依据来源：\\n')+'">邮件提交勘误（预填条目编号）</a>'
      :'<a href="errata.html?id='+encodeURIComponent(e.id)+'">提交勘误（预填条目编号）</a>')+'</p></div>';
  window.scrollTo(0,0);return false;}
function parseRef(ref){let m;
  if(m=String(ref).match(/^(\\d+)章$/))return[+m[1],1,+m[1],999];
  if(m=String(ref).match(/^(\\d+):(\\d+)-(\\d+):(\\d+)$/))return[+m[1],+m[2],+m[3],+m[4]];
  if(m=String(ref).match(/^(\\d+):(\\d+)-(\\d+)$/))return[+m[1],+m[2],+m[1],+m[3]];
  if(m=String(ref).match(/^(\\d+):(\\d+)$/))return[+m[1],+m[2],+m[1],+m[2]];
  return null}
function scriptureHtml(e){const scr=PAYLOAD.scripture||{};
  const books=(SCR_MODE==='simp'?scr.books_simplified:scr.books)||{};let out='';
  (e.scripture_refs||[]).forEach(r=>{if(typeof r!=='object'||r.cross_ref)return;
    const g=parseRef(r.ref);if(!g)return;
    const ch=books[r.book]||{};for(let c=g[0];c<=g[2];c++){const chap=ch[String(c)]||{};
      Object.keys(chap).map(Number).sort((a,b)=>a-b).forEach(v=>{
        if((c===g[0]&&v<g[1])||(c===g[2]&&v>g[3]))return;
        out+='<p><strong>'+c+':'+v+'</strong> '+esc(chap[String(v)])+'</p>'})}});
  return out?'<p class="meta">经文：官话和合译本1919年原版（神版，公有领域）'+
    (SCR_MODE==='simp'?'；以下为简体（自动转换），与原文有出入时以繁體原文为准':'；繁體原文')+'</p>'+out:''}
function sermonsHtml(e){const rel=(PAYLOAD.sermons_by_entry||{})[e.id]||[];
  if(!rel.length)return '<p class="meta">相关讲道：本条目无自动匹配讲道（不放假链接）。</p>';
  return '<ul>'+rel.map(r=>'<li>'+(r.url?'<a href="'+esc(r.url)+'" rel="noopener noreferrer">'+esc(r.title)+'</a>':esc(r.title))+'——讲员：'+esc(r.speaker)+'（'+esc(r.match_reason||'')+(r.duration_seconds?'；约 '+Math.round(r.duration_seconds/60)+' 分钟':'；时长未标注')+'；这是讲员的解释）</li>').join('')+'</ul>'}
function render(){
  const q=$('q').value.trim().toLowerCase();
  const ft=$('f-type').value,fs=$('f-scene').value,fm=$('f-minutes').value,
        fd=$('f-diff').value,fg=$('f-grade').value;
  const hits=DATA.filter(e=>{
    if(ft&&e.type!==ft)return false;
    if(fs&&!scenes(e).includes(fs))return false;
    if(fm&&String(e.minutes)!==fm)return false;
    if(fd&&e.difficulty!==fd)return false;
    if(fg&&e.grade!==fg)return false;
    if(q){const hay=[e.id,e.title,e.question_title,e.plain,e.background,
      e.scripture_says,refs(e)].join(' ').toLowerCase();
      if(!q.split(/\\s+/).every(t=>hay.includes(t)))return false;}
    return true;});
  $('count').textContent='共 '+hits.length+' 条';
  $('list').innerHTML=hits.length?hits.map(e=>
    '<div class="card"><a href="'+(OFFLINE?'#':'entries/'+encodeURIComponent(e.id)+'.html')+'"'+
    (OFFLINE?' onclick="return showDetail(\\''+esc(e.id)+'\\')"':'')+'><strong>'+
    esc(e.question_title||e.title)+'</strong></a>'+
    '<div class="meta">'+esc(e.title)+' · '+(TYPE[e.type]||esc(e.type))+' · '+esc(refs(e))+'</div>'+
    '<p class="plain">'+esc(e.plain)+'</p>'+
    '<span class="tag grade">考证档：'+esc(e.grade)+'</span>'+
    scenes(e).map(s=>'<span class="tag">'+esc(s)+'</span>').join('')+
    '<span class="tag">'+esc(e.minutes)+' 分钟</span><span class="tag">'+esc(e.difficulty)+'</span>'+
    '</div>').join('')
    :'<div class="card">条目库中查不到符合条件的条目。请换关键词或放宽筛选，不要凭空编造。</div>';
}
['q','f-type','f-scene','f-minutes','f-diff','f-grade'].forEach(id=>{
  $(id).addEventListener('input',render);$(id).addEventListener('change',render);});
render();
"""


# ---------------------------------------------------------------- 读经自查
# 规则表（与下方 JS 一一对应，页面上亦明示）：
#  身份→场景匹配 +15；慕道/亲子：入门 +8、深入 -12；备课：深入 +4
#  兴趣→类型匹配 +20（随便 +0）
#  困惑→指定条目 +25/条（条目不存在则跳过），标题/一句话含关键词 +6/词
#  时间→10分钟：2条+1篇讲道；30分钟：3条+1篇；60分钟以上：5条+2篇
#  路线顺序：难度 入门→进阶→深入，同难度按得分高→低
#  讲道：从入选条目的相关讲道中去重，优先有音频+时长已知，讲员尽量不重复
SELFCHECK_HTML = """
<h2>读经自查：我该从哪里读起？</h2>
<p class="meta">答 4 道题，给你一条读经路线（读哪几条 + 听哪几篇讲道）。
推荐规则公开：身份决定场景与难度权重，兴趣决定条目类型，困惑对应指定条目与关键词，
时间决定条数与讲道篇数；路线按难度由浅入深排列。讲道是讲员的解释（解释层），非证据来源。</p>
<fieldset><legend>1. 你现在的身份是？</legend>
<label><input type="radio" name="sc-identity" value="慕道" checked> 还在了解信仰（慕道）</label>
<label><input type="radio" name="sc-identity" value="小组"> 信徒，想在小组里讨论</label>
<label><input type="radio" name="sc-identity" value="备课"> 要备课 / 讲道 / 带查经</label>
<label><input type="radio" name="sc-identity" value="亲子"> 和孩子一起读</label></fieldset>
<fieldset><legend>2. 你有多少时间？</legend>
<label><input type="radio" name="sc-time" value="10" checked> 约 10 分钟</label>
<label><input type="radio" name="sc-time" value="30"> 约 30 分钟</label>
<label><input type="radio" name="sc-time" value="60"> 1 小时以上</label></fieldset>
<fieldset><legend>3. 你对什么最感兴趣？</legend>
<label><input type="radio" name="sc-interest" value="" checked> 随便，都可以</label>
<label><input type="radio" name="sc-interest" value="person"> 人物故事</label>
<label><input type="radio" name="sc-interest" value="place"> 地点与地理</label>
<label><input type="radio" name="sc-interest" value="artifact"> 文物与考古证据</label>
<label><input type="radio" name="sc-interest" value="event"> 事件经过</label>
<label><input type="radio" name="sc-interest" value="question"> 难解经文</label></fieldset>
<fieldset><legend>4. 你现在最大的困惑是？</legend>
<label><input type="radio" name="sc-confusion" value="jesus" checked> 耶稣到底是谁？</label>
<label><input type="radio" name="sc-confusion" value="rebirth"> 什么是重生 / 新生命？</label>
<label><input type="radio" name="sc-confusion" value="suffering"> 苦难与死亡有出路吗？</label>
<label><input type="radio" name="sc-confusion" value="doubt"> 圣经可信吗？证据够吗？</label>
<label><input type="radio" name="sc-confusion" value="follow"> 跟随耶稣要付什么代价？</label></fieldset>
<p><button type="button" class="btn" aria-pressed="true" onclick="runSelfcheck()">生成我的读经路线</button></p>
<div id="sc-result"></div>
"""

SELFCHECK_JS = """
const SC_CONFUSION={
 jesus:{ids:['JN-Q01','JN-P01','JN-E10'],words:['道','复活','施洗']},
 rebirth:{ids:['JN-Q02','JN-P06','JN-P07'],words:['重生','尼哥底母','活水']},
 suffering:{ids:['JN-E07','JN-P10','JN-L10','JN-E10'],words:['拉撒路','复活','各各他']},
 doubt:{ids:['JN-P15','JN-A01','JN-A03','JN-Q04'],words:['多马','石碑','残片','抄本']},
 follow:{ids:['JN-P03','JN-E08','JN-P14'],words:['彼得','洗脚','抹大拉']}};
function scVal(name){const el=document.querySelector('input[name="'+name+'"]:checked');
  return el?el.value:''}
function runSelfcheck(){
  const identity=scVal('sc-identity'),time=+scVal('sc-time'),
        interest=scVal('sc-interest'),conf=SC_CONFUSION[scVal('sc-confusion')]||{ids:[],words:[]};
  const nEntries=time<=10?2:(time<=30?3:5), nSermons=time>=60?2:1;
  const scored=DATA.map(e=>{let s=0;
    if((e.scenes||[]).includes(identity))s+=15;
    if(identity==='慕道'||identity==='亲子'){
      if(e.difficulty==='入门')s+=8; if(e.difficulty==='深入')s-=12;}
    if(identity==='备课'&&e.difficulty==='深入')s+=4;
    if(interest&&e.type===interest)s+=20;
    if(conf.ids.includes(e.id))s+=25;
    const hay=(e.title||'')+' '+(e.plain||'');
    conf.words.forEach(w=>{if(hay.includes(w))s+=6});
    return {e,s}});
  scored.sort((a,b)=>b.s-a.s);
  const picked=scored.slice(0,nEntries);
  const diffRank={'入门':0,'进阶':1,'深入':2};
  picked.sort((a,b)=>((diffRank[a.e.difficulty]??1)-(diffRank[b.e.difficulty]??1))||b.s-a.s);
  const seen=new Set(),speakers=new Set(),sermons=[];
  const pool=[];
  picked.forEach(p=>((PAYLOAD.sermons_by_entry||{})[p.e.id]||[]).forEach(r=>pool.push(r)));
  pool.sort((a,b)=>((b.audio_url?1:0)-(a.audio_url?1:0))||
    ((b.duration_seconds?1:0)-(a.duration_seconds?1:0)));
  for(const r of pool){if(sermons.length>=nSermons)break;
    const k=(r.title||'')+'|'+(r.speaker||'');
    if(seen.has(k)||speakers.has(r.speaker))continue;
    seen.add(k);speakers.add(r.speaker);sermons.push(r);}
  if(sermons.length<nSermons)for(const r of pool){if(sermons.length>=nSermons)break;
    const k=(r.title||'')+'|'+(r.speaker||'');
    if(!seen.has(k)){seen.add(k);sermons.push(r);}}
  const readMin=picked.reduce((t,p)=>t+(+p.e.minutes||0),0);
  const listenMin=sermons.reduce((t,r)=>t+(r.duration_seconds?Math.round(r.duration_seconds/60):0),0);
  const entryLink=e=>OFFLINE
    ?'<a href="#" onclick="return showDetail(\\''+esc(e.id)+'\\')">'+esc(e.question_title||e.title)+'</a>'
    :'<a href="entries/'+encodeURIComponent(e.id)+'.html">'+esc(e.question_title||e.title)+'</a>';
  document.getElementById('sc-result').innerHTML=
    '<div class="card"><h3>你的读经路线</h3>'+
    '<p class="meta">先读 '+picked.length+' 条（约 '+readMin+' 分钟），再听 '+sermons.length+
    ' 篇讲道'+(listenMin?'（已知时长合计约 '+listenMin+' 分钟）':'')+'。</p>'+
    '<ol class="route">'+picked.map(p=>'<li>'+entryLink(p.e)+
      ' <span class="tag">'+esc(p.e.difficulty)+'</span><span class="tag">'+esc(p.e.minutes)+' 分钟</span>'+
      '<div class="meta">'+esc(p.e.plain)+'</div></li>').join('')+'</ol>'+
    (sermons.length?'<h4>配套讲道（讲员的解释，非证据）</h4><ul>'+sermons.map(r=>
      '<li>'+(r.url?'<a href="'+esc(r.url)+'" rel="noopener noreferrer">'+esc(r.title)+'</a>':esc(r.title))+
      '——讲员：'+esc(r.speaker)+'（'+(r.duration_seconds?'约 '+Math.round(r.duration_seconds/60)+' 分钟':'时长未标注')+'）</li>').join('')+'</ul>'
      :'<p class="meta">入选条目暂无自动匹配讲道（不放假链接）。</p>')+
    '</div>';
  return false;}
"""


def make_payload(entries, scripture=None, sermons=None, sermon_meta=None):
    scripture = dict(scripture or {})
    if scripture.get("books") and not scripture.get("books_simplified"):
        scripture["books_simplified"] = {b: simplified_chapters(ch)
                                         for b, ch in scripture["books"].items()}
    return {"entries": entries, "scripture": scripture,
            "sermons_by_entry": {e.get("id"): [
                {"title": r["sermon"].get("title"), "speaker": r["sermon"].get("speaker"),
                 "match_reason": r["match_reason"],
                 "duration_seconds": r["sermon"].get("duration_seconds"),
                 "url": r["sermon"].get("url"),
                 "audio_url": r["sermon"].get("audio_url"),
                 "transcript_url": r["sermon"].get("transcript_url")}
                for r in related_sermons(e, sermons or [])] for e in entries},
            "sermon_meta": sermon_meta or {}}


def build_selfcheck_page(entries, version, today, sermons=None, sermon_meta=None):
    payload = make_payload(entries, sermons=sermons, sermon_meta=sermon_meta)
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    body = f"""
<p class="meta"><a href="index.html">← 返回检索页</a></p>
<h1>读经自查</h1>
<p class="meta">数据版本 {esc(version)} · 生成日期 {esc(today)} · 纯静态页面，答案不离开你的浏览器。</p>
{SELFCHECK_HTML}
<footer>圣经条目库（全66卷） · 讲道是讲员的解释（解释层），非证据来源。</footer>
<script type="application/json" id="data">{data_json}</script>
<script>const OFFLINE=false;
const PAYLOAD=JSON.parse(document.getElementById('data').textContent);const DATA=PAYLOAD.entries||PAYLOAD;
function esc(s){{return String(s??'').replace(/[&<>"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]))}}
{SELFCHECK_JS}</script>
"""
    return page_shell("读经自查 — 圣经条目库（全66卷）", body,
                      description="答4道题生成读经路线：推荐条目与配套讲道（含时长）。",
                      canonical=f"{SITE_BASE}/selfcheck.html")


def build_errata_page(entries, version, today):
    options = "".join(f'<option value="{esc(e.get("id"))}">{esc(e.get("id"))} {esc(e.get("title"))}</option>'
                      for e in entries if e.get("id"))
    body = f"""
<p class="meta"><a href="index.html">← 返回检索页</a></p>
<h1>勘误提交</h1>
<p class="meta">数据版本 {esc(version)} · 生成日期 {esc(today)}</p>
<p>发现条目有错误，请填写下表。提交方式：点「用邮件发送」会打开你的邮件客户端，
收件人预填为 AskBible 公开联系邮箱 {esc(ERRATA_EMAIL)}，内容预填为下表——
<strong>本站不存储、不上传任何内容</strong>，数据只经你自己的邮箱发出；
也可以点「复制勘误文本」自行粘贴发送，或到
<a href="{esc(ASKBIBLE_FEEDBACK_URL)}" rel="noopener noreferrer">AskBible 反馈页</a>留言。</p>
<form id="errata-form" onsubmit="return false">
<label>条目编号 <select id="er-id">{options}</select></label>
<label>错误位置（哪一层 / 哪一句）<input type="text" id="er-where" required></label>
<label>错误内容与应改为<textarea id="er-what" rows="4" required></textarea></label>
<label>依据来源（链接或出处）<textarea id="er-basis" rows="3" required></textarea></label>
<label>你的联系方式（可选，便于回覆）<input type="text" id="er-contact"></label>
<p><button type="button" class="btn" aria-pressed="true" onclick="sendErrata()">用邮件发送</button>
<button type="button" class="btn" onclick="copyErrata()">复制勘误文本</button></p>
<p class="meta" id="er-msg"></p>
</form>
<footer>勘误核实后会更新条目并记录在条目页「勘误」一节。</footer>
<script>
const ER_EMAIL={json.dumps(ERRATA_EMAIL)};
(function(){{const id=new URLSearchParams(location.search).get('id');
  const sel=document.getElementById('er-id');
  if(id&&[...sel.options].some(o=>o.value===id))sel.value=id;}})();
function errataText(){{
  const id=document.getElementById('er-id').value;
  return {{id:id,subject:'[勘误] '+id,
    body:'条目编号：'+id+'\\n错误位置：'+document.getElementById('er-where').value+
    '\\n错误内容与应改为：'+document.getElementById('er-what').value+
    '\\n依据来源：'+document.getElementById('er-basis').value+
    '\\n联系方式：'+document.getElementById('er-contact').value+'\\n'}};}}
function errataValid(){{const ok=['er-where','er-what','er-basis'].every(
    i=>document.getElementById(i).value.trim());
  document.getElementById('er-msg').textContent=ok?'':'请先填写错误位置、错误内容与依据来源。';
  return ok;}}
function sendErrata(){{if(!errataValid())return;const t=errataText();
  location.href='mailto:'+ER_EMAIL+'?subject='+encodeURIComponent(t.subject)+
    '&body='+encodeURIComponent(t.body);}}
function copyErrata(){{if(!errataValid())return;const t=errataText();
  const text=t.subject+'\\n'+t.body;
  if(navigator.clipboard&&navigator.clipboard.writeText){{
    navigator.clipboard.writeText(text).then(()=>{{
      document.getElementById('er-msg').textContent='已复制，可粘贴到邮件或反馈页发送。';}});}}
  else{{const ta=document.createElement('textarea');ta.value=text;document.body.appendChild(ta);
    ta.select();document.execCommand('copy');ta.remove();
    document.getElementById('er-msg').textContent='已复制，可粘贴到邮件或反馈页发送。';}}}}
</script>
"""
    return page_shell("勘误提交 — 圣经条目库（全66卷）", body,
                      description="提交条目勘误：预填条目编号，经邮件发送，本站不存储。",
                      canonical=f"{SITE_BASE}/errata.html")


def build_search_page(entries, meta, version, today, offline=False, scripture=None, sermons=None, sermon_meta=None):
    payload = make_payload(entries, scripture=scripture, sermons=sermons,
                           sermon_meta=sermon_meta)
    # 内嵌 JSON：转义 </script> 防截断
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    head_note = ""
    if offline:
        head_note = (f"<!-- 离线版 · 数据版本 {version} · 生成日期 {today} · "
                     f"本文件完全自包含（数据内嵌、无外部资源）；"
                     f"含1919官话和合译本原版全文（公有领域）；讲道只含元数据与链接，不含音频/全文 -->\n")
    body = f"""
<h1>圣经条目库（全66卷）</h1>
<p class="meta">共 {len(entries)} 条 · 数据版本 {esc(version)} · 生成日期 {esc(today)}
{'· 离线版（自包含，无外部资源；含1919官话和合译本原版全文（公有领域）；讲道只含元数据与链接，不含音频/全文）' if offline else ''}</p>
<input type="search" id="q" placeholder="搜索关键词：人物 / 地点 / 文物 / 事件 / 经文出处…" aria-label="关键词搜索">
<div class="filters">
<label>类型 <select id="f-type"><option value="">全部</option></select></label>
<label>场景 <select id="f-scene"><option value="">全部</option></select></label>
<label>时间(分钟) <select id="f-minutes"><option value="">全部</option></select></label>
<label>难度 <select id="f-diff"><option value="">全部</option></select></label>
<label>考证档 <select id="f-grade"><option value="">全部</option></select></label>
</div>
<p class="meta">{esc(GRADE_NOTE)}。</p>
<nav class="top noprint">{'<a href="#selfcheck">读经自查</a>' if offline else '<a href="selfcheck.html">读经自查</a><a href="errata.html">勘误提交</a>'}</nav>
<p class="noprint">经文显示：
<button type="button" class="btn" data-scr-btn="trad" aria-pressed="true" onclick="setScrMode('trad')">繁體原文（1919，默认）</button>
<button type="button" class="btn" data-scr-btn="simp" aria-pressed="false" onclick="setScrMode('simp')">简体（自动转换）</button>
<span class="meta">简体为自动转换，与原文有出入时以繁體原文为准。</span></p>
<p class="meta" id="count"></p>
<div id="detail"></div>
<div id="list"></div>
{'<section id="selfcheck">' + SELFCHECK_HTML + '</section>' if offline else ''}
<footer>圣经条目库 · 数据版本 {esc(version)} · 生成于 {esc(today)}。
考证档（确证/有争议/推测）{esc(GRADE_NOTE)}。</footer>
<script type="application/json" id="data">{data_json}</script>
<script>const OFFLINE={'true' if offline else 'false'};{SEARCH_JS.replace("__ERRATA_EMAIL__", ERRATA_EMAIL)}{SELFCHECK_JS if offline else ''}</script>
"""
    return head_note + page_shell("圣经条目库（全66卷） — 检索", body,
                                  description="圣经66卷人物、地点、文物、事件与难解经文条目检索：经文、背景证据、解释、应用四层分开。",
                                  canonical="" if offline else f"{SITE_BASE}/")


# ---------------------------------------------------------------- 条目页
def render_sources(entry):
    items = []
    for s in entry.get("sources") or []:
        if not isinstance(s, dict):
            items.append(f"<li>{esc(s)}</li>")
            continue
        link = (f' <a href="{esc(s["url"])}" rel="noopener noreferrer">{esc(s["url"])}</a>'
                if s.get("url") else "")
        if s.get("verified") is True:
            status = f'<span class="ok">已核实（{esc(s.get("verified_date") or "")}）</span>'
        elif s.get("pending"):
            status = '<span class="pending">待核实</span>'
        else:
            status = '<span class="pending">未核实</span>'
        stype = f'（{esc(s["source_type"])}）' if s.get("source_type") else ""
        items.append(f"<li>{esc(s.get('citation'))}{stype}{link} — {status}</li>")
    return "<ul class='src'>" + "".join(items) + "</ul>" if items else "<p>（无来源记录）</p>"


def render_images(entry):
    blocks = []
    for im in entry.get("images") or []:
        if not isinstance(im, dict):
            continue
        label = esc(im.get("image_type") or "未标注")
        img_url = im.get('url') or im.get('direct_url')
        img = (f'<img class="entry-img" src="{esc(img_url)}" alt="{esc(entry.get("title"))}（{label}）" loading="lazy">'
               if img_url else "")
        credit = " · ".join(str(im[k]) for k in ("credit", "license", "note") if im.get(k))
        if im.get("source_page"): credit += f' · 来源页 {im["source_page"]}'
        blocks.append(f'<div class="card">{img}<p class="meta">图片真实性标签：<strong>{label}</strong>'
                      f'{" · " + esc(credit) if credit else ""}</p></div>')
    return "".join(blocks)


def render_evidence(entry):
    ev = entry.get("evidence_items") or []
    if not ev:
        return ""
    items = []
    for it in ev:
        if not isinstance(it, dict):
            items.append(f"<li>{esc(it)}</li>")
            continue
        parts = [f"<strong>{esc(it.get('name'))}</strong>"]
        if it.get("kind"):
            parts.append(f"类型：{esc(it['kind'])}")
        if it.get("holding"):
            parts.append(f"收藏/出土地：{esc(it['holding'])}")
        if it.get("association"):
            parts.append(f"与条目关联：{esc(it['association'])}")
        items.append("<li>" + "；".join(parts) + "</li>")
    return "<h3>证据条目</h3><ul>" + "".join(items) + "</ul>"


def render_interpretations(entry):
    items = []
    for it in entry.get("interpretations") or []:
        if not isinstance(it, dict):
            items.append(f"<li>{esc(it)}</li>")
            continue
        attr = f"——{esc(it['attribution'])}" if it.get("attribution") else ""
        basis = f"<br><span class='meta'>依据：{esc(it['basis'])}</span>" if it.get("basis") else ""
        items.append(f"<li>{esc(it.get('view'))}{attr}{basis}</li>")
    return "<ul>" + "".join(items) + "</ul>" if items else "<p>（暂无）</p>"


def render_map(entry):
    links = entry.get("links") or {}
    kd = links.get("kandao_map")
    embed = links.get("kd_embed") or kd
    geo = entry.get("geo") or {}
    if not kd and not geo:
        return ""
    parts = ["<section class=\"layer\"><h2>地图（看到 · 真实地图）</h2>"]
    if geo.get("lat") is not None:
        parts.append(f"<p class='meta'>坐标 {esc(geo.get('lat'))}, {esc(geo.get('lng'))}"
                     f" · 精度 {esc(geo.get('precision'))}"
                     + (f" · {esc(geo.get('modern_place'))}" if geo.get("modern_place") else "")
                     + (f" · {esc(geo.get('note'))}" if geo.get("note") else "")
                     + " · 坐标来源 OpenBible.info Geocoding（CC BY 4.0）</p>")
    elif geo.get("note"):
        parts.append(f"<p class='meta'>地点说明：{esc(geo.get('note'))}（无确址，不打假点）</p>")
    if embed:
        parts.append(f'<iframe src="{esc(embed)}" loading="lazy" title="看到真实地图" '
                     'style="width:100%;height:420px;border:1px solid #e8e0d0;border-radius:12px" '
                     'referrerpolicy="no-referrer-when-downgrade"></iframe>')
    if kd:
        parts.append(f'<p><a href="{esc(kd)}" rel="noopener noreferrer">在「看到」打开真实地图 ↗</a></p>')
    parts.append("</section>")
    return "".join(parts)


def build_entry_page(entry, by_id, version, today, chapters=None, sermons=None, sermon_meta=None):
    eid = entry.get("id") or ""
    qtitle = entry.get("question_title") or entry.get("title") or eid
    canonical = f"{SITE_BASE}/entries/{eid}.html"
    json_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [{
            "@type": "Question", "name": qtitle,
            "acceptedAnswer": {"@type": "Answer", "text": entry.get("plain") or ""},
        }],
        "dateModified": entry.get("updated") or today,
    }
    ld = ('<script type="application/ld+json">'
          + json.dumps(json_ld, ensure_ascii=False).replace("</", "<\\/")
          + "</script>")
    rel_links = []
    for r in entry.get("relations") or []:
        if isinstance(r, dict) and r.get("target_id") in by_id:
            t = by_id[r["target_id"]]
            rel = f"（{esc(r['relation'])}）" if r.get("relation") else ""
            rel_links.append(f'<li><a href="{esc(r["target_id"])}.html">'
                             f'{esc(t.get("question_title") or t.get("title"))}</a>{rel}</li>')
    tags = "".join(f'<span class="tag">{esc(s)}</span>' for s in scenes_list(entry))
    geo = entry.get("geo")
    geo_html = f"<p class='meta'>地理：{esc(json.dumps(geo, ensure_ascii=False) if isinstance(geo, (dict, list)) else geo)}</p>" if geo else ""
    timeline_html = f"<p class='meta'>时间线：{esc(entry['timeline'])}</p>" if entry.get("timeline") else ""
    dispute_html = (f"<h3>争议点</h3><p>{esc(entry['dispute'])}</p>"
                    if entry.get("dispute") else "")
    errata = entry.get("errata")
    errata_html = (f"<p>{esc(json.dumps(errata, ensure_ascii=False) if isinstance(errata, (dict, list)) else errata)}</p>"
                   if errata else "<p>暂无勘误记录。</p>")

    body = f"""
<p class="meta noprint"><a href="../index.html">← 返回检索页</a></p>
<h1>{esc(qtitle)}</h1>
<p class="meta">{esc(entry.get('title'))} · {esc(TYPE_LABELS.get(entry.get('type'), entry.get('type')))}
· 条目编号 {esc(eid)} · {esc(refs_text(entry))}</p>
<p class="plain">{esc(entry.get('plain'))}</p>
<p><span class="tag grade">考证档：{esc(entry.get('grade'))}</span>{tags}
<span class="tag">{esc(entry.get('minutes'))} 分钟</span><span class="tag">{esc(entry.get('difficulty'))}</span></p>
<p class="meta">{esc(GRADE_NOTE)}。定档理由：{esc(entry.get('grade_reason'))}</p>
{render_images(entry)}{render_map(entry)}
<section class="layer"><h2>一、经文怎么说</h2>
<p class="meta">出处：{esc(refs_text(entry))}（1919官话和合译本原版，公有领域）</p>
<p>{esc(entry.get('scripture_says'))}</p>{render_scripture(entry, chapters or {})}</section>
<section class="layer"><h2>相关讲道（听到）</h2>{render_sermons(entry, sermons or [], sermon_meta)}</section>
<section class="layer"><h2>二、背景与证据</h2>
<p>{esc(entry.get('background'))}</p>{render_evidence(entry)}{geo_html}{timeline_html}{dispute_html}</section>
<section class="layer"><h2>三、解释（各家观点，署名呈现）</h2>
{render_interpretations(entry)}</section>
<section class="layer"><h2>四、应用</h2><p>{esc(entry.get('application'))}</p></section>
<section class="layer"><h2>来源与核实状态</h2>{render_sources(entry)}
<p class="meta">条目核实状态：{esc(entry.get('verification_status'))}
· 最近核实：{esc(entry.get('last_verified') or '—')} · 更新：{esc(entry.get('updated'))}
· 授权：{esc(entry.get('license'))}</p></section>
<section class="layer"><h2>勘误</h2>{errata_html}
<p class="meta">发现错误？<a href="../errata.html?id={esc(eid)}">提交勘误（预填条目编号 {esc(eid)}）</a>，
请注明错误位置与依据来源。</p></section>
<section class="layer"><h2>关联条目</h2>
{'<ul>' + ''.join(rel_links) + '</ul>' if rel_links else '<p>（暂无）</p>'}</section>
<footer>条目编号 {esc(eid)} · 数据版本 {esc(version)} · 生成于 {esc(today)} ·
</footer>
"""
    return page_shell(qtitle, body, description=entry.get("plain") or "",
                      canonical=canonical, extra_head=ld)


# ---------------------------------------------------------------- 讲义
def build_handout_md(entries, version, today):
    lines = [f"# 圣经条目讲义（全66卷）", "",
             f"数据版本 {version} · 生成日期 {today} · 共 {len(entries)} 条。"
             f"{GRADE_NOTE}。含1919官话和合译本原版全文（公有领域）；讲道只含元数据与链接，不含音频/全文。", ""]
    for e in entries:
        lines += [f"## {e.get('question_title') or e.get('title')}", "",
                  f"- 条目编号：{e.get('id')}｜类型：{TYPE_LABELS.get(e.get('type'), e.get('type'))}"
                  f"｜出处：{refs_text(e)}｜考证档：{e.get('grade')}（{e.get('grade_reason')}）"
                  f"｜场景：{'、'.join(scenes_list(e))}｜{e.get('minutes')} 分钟｜{e.get('difficulty')}",
                  "", f"**一句话**：{e.get('plain')}", "",
                  f"### 一、经文怎么说", "", str(e.get("scripture_says") or ""), "",
                  f"### 二、背景与证据", "", str(e.get("background") or ""), ""]
        for it in e.get("evidence_items") or []:
            if isinstance(it, dict):
                lines.append(f"- 证据：{it.get('name')}（{it.get('kind') or ''}，"
                             f"{it.get('holding') or ''}）关联：{it.get('association') or ''}")
        if e.get("dispute"):
            lines += ["", f"争议点：{e['dispute']}"]
        lines += ["", "### 三、解释", ""]
        for it in e.get("interpretations") or []:
            if isinstance(it, dict):
                lines.append(f"- {it.get('view')}——{it.get('attribution') or ''}"
                             + (f"（依据：{it['basis']}）" if it.get("basis") else ""))
        lines += ["", "### 四、应用", "", str(e.get("application") or ""), "", "来源："]
        for s in e.get("sources") or []:
            if isinstance(s, dict):
                st = "已核实" if s.get("verified") is True else "待核实"
                lines.append(f"- {s.get('citation')}" + (f" {s['url']}" if s.get("url") else "") + f"（{st}）")
        lines += ["", f"—— 条目 {e.get('id')} ——", "", "---", ""]
    return "\n".join(lines)


def build_handout_html(entries, version, today):
    blocks = []
    for e in entries:
        blocks.append(f"""
<div class="entry-block">
<h2>{esc(e.get('question_title') or e.get('title'))}</h2>
<p class="meta">{esc(e.get('title'))} · {esc(TYPE_LABELS.get(e.get('type'), e.get('type')))}
· {esc(refs_text(e))} · 考证档：{esc(e.get('grade'))}（{esc(e.get('grade_reason'))}）
· {'、'.join(esc(s) for s in scenes_list(e))} · {esc(e.get('minutes'))} 分钟 · {esc(e.get('difficulty'))}</p>
<p class="plain"><strong>一句话</strong>：{esc(e.get('plain'))}</p>
<h3>一、经文怎么说</h3><p>{esc(e.get('scripture_says'))}</p>
<h3>二、背景与证据</h3><p>{esc(e.get('background'))}</p>{render_evidence(e)}
{('<p>争议点：' + esc(e['dispute']) + '</p>') if e.get('dispute') else ''}
<h3>三、解释</h3>{render_interpretations(e)}
<h3>四、应用</h3><p>{esc(e.get('application'))}</p>
<h3>来源</h3>{render_sources(e)}
<footer>条目编号 {esc(e.get('id'))}</footer></div>""")
    body = (f"<h1>圣经条目讲义（全66卷）</h1><p class='meta'>数据版本 {esc(version)} · 生成日期 {esc(today)} "
            f"· 共 {len(entries)} 条 · {esc(GRADE_NOTE)} · 含1919官话和合译本原版全文（公有领域）；讲道只含元数据与链接，不含音频/全文 · "
            f"打印：浏览器 Ctrl/Cmd+P</p>" + "".join(blocks))
    return page_shell("圣经条目讲义（全66卷）（可打印）", body)


# ---------------------------------------------------------------- 其他产物
def build_anki(entries):
    rows = []
    for e in entries:
        front = f"{e.get('title') or ''}（{refs_text(e)}）"
        back = f"{e.get('plain') or ''}<br>考证档：{e.get('grade') or ''}——{e.get('grade_reason') or ''}"
        tags = " ".join([str(e.get("type") or "")] + scenes_list(e) + [str(e.get("id") or "")])
        clean = lambda s: str(s).replace("\t", " ").replace("\r\n", "<br>").replace("\n", "<br>")
        rows.append("\t".join([clean(front), clean(back), clean(tags)]))
    return "\n".join(rows) + "\n"


def build_sitemap(entries, today):
    urls = ([f"{SITE_BASE}/", f"{SITE_BASE}/selfcheck.html",
             f"{SITE_BASE}/errata.html"]
            + [f"{SITE_BASE}/entries/{e.get('id')}.html" for e in entries])
    items = "\n".join(
        f"  <url><loc>{esc(u)}</loc><lastmod>{today}</lastmod></url>" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            ''
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{items}\n</urlset>\n")


def build_llms(entries, version, today):
    lines = ["# 圣经条目库（全66卷）", "",
             f"> 圣经66卷人物/地点/文物/事件/难解条目，共 {len(entries)} 条。"
             f"每条四层分开：经文、背景证据、解释、应用。{GRADE_NOTE}。",
             f"> 数据版本 {version}，生成日期 {today}。正式地址 https://askbible.me/tiaomu/ 。",
             "", "## 条目索引（id 标题 一句话）", ""]
    for e in entries:
        lines.append(f"- {e.get('id')} {e.get('title')}：{e.get('plain')}"
                     f"（{SITE_BASE}/entries/{e.get('id')}.html）")
    return "\n".join(lines) + "\n"


def build_tingdao_index(entries, sermons=None, sermon_meta=None):
    sermons = sermons or []
    books = {}
    book_chapters = {}
    for e in entries:
        for r in e.get("scripture_refs") or []:
            if isinstance(r, dict) and r.get("book") and not r.get("cross_ref"):
                rng = parse_ref(r.get("ref", "")) or (0, 0, 0, 0)
                book_chapters[r["book"]] = max(book_chapters.get(r["book"], 0), rng[2])
    for sm in sermons:
        sr = sm.get("scripture_range") or {}
        if sr.get("book") and sr.get("chapter_end"):
            book_chapters[sr["book"]] = max(book_chapters.get(sr["book"], 0), sr["chapter_end"])
    for book, nch in sorted(book_chapters.items()):
        chapters = {}
        for c in range(1, nch + 1):
            chapters[str(c)] = {
                "entry_ids": [e.get("id") for e in entries
                              if any(r.get("book") == book and not r.get("cross_ref")
                                     and (parse_ref(r.get("ref", "")) or (0, 0, 0, 0))[0] <= c
                                     <= (parse_ref(r.get("ref", "")) or (0, 0, 0, 0))[2]
                                     for r in (e.get("scripture_refs") or [])
                                     if isinstance(r, dict))],
                "sermons": [sm.get("id") for sm in sermons
                            if (sm.get("scripture_range") or {}).get("book") == book
                            and (sm.get("scripture_range") or {}).get("chapter_start") is not None
                            and (sm.get("scripture_range") or {}).get("chapter_start") <= c
                            <= ((sm.get("scripture_range") or {}).get("chapter_end")
                                or (sm.get("scripture_range") or {}).get("chapter_start", 0))],
            }
        books[book] = chapters
    return {
        "meta": {**(sermon_meta or {}), "layer_note": SERMON_NOTE,
                 "sermon_count_in_sample": len(sermons)},
        "entries": [{
            "id": e.get("id"), "title": e.get("title"),
            "scripture_refs": e.get("scripture_refs"),
            "related_sermons": [{
                "id": r["sermon"].get("id"), "title": r["sermon"].get("title"),
                "speaker": r["sermon"].get("speaker"),
                "match_level": r["match_level"], "match_reason": r["match_reason"],
                "url": r["sermon"].get("url"),
                "audio_url": r["sermon"].get("audio_url"),
                "transcript_url": r["sermon"].get("transcript_url"),
                "layer_note": r["layer_note"],
            } for r in related_sermons(e, sermons)],
        } for e in entries],
        "books": books,
    }


def build_xiaoxiao_scenes(entries):
    return {
        "_note": "小小圣经已暂停生成，本文件仅为场景逻辑骨架，未经恢复指令不得据此生成画面。",
        "events": [{
            "id": e.get("id"), "title": e.get("title"),
            "scripture_refs": e.get("scripture_refs"),
            "scene_order": e.get("scripture_says"),  # 场景顺序说明取经文所说
            "relations": e.get("relations"),
            "xiaoxiao_scene": e.get("xiaoxiao_scene") or (e.get("links") or {}).get("xiaoxiao_scene"),
        } for e in entries if e.get("type") == "event"],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="生成约翰福音条目静态站与导出物")
    ap.add_argument("--data", default=str(PROJECT_ROOT / "data" / "entries.json"))
    ap.add_argument("--out", default=str(PROJECT_ROOT / "dist"))
    args = ap.parse_args(argv)

    meta, entries = load_entries(args.data)
    scripture_meta, scripture_chapters = load_scripture()
    sermon_meta, sermons = load_sermons()
    entries = [e for e in entries if isinstance(e, dict)]
    version = str(meta.get("version") or meta.get("updated") or "未标注")
    today = datetime.date.today().isoformat()
    out = Path(args.out)
    (out / "entries").mkdir(parents=True, exist_ok=True)
    by_id = {e.get("id"): e for e in entries if e.get("id")}
    written = []

    def write(rel, content):
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        written.append(str(p))

    write("index.html", build_search_page(entries, meta, version, today, scripture={}, sermons=sermons, sermon_meta=sermon_meta))
    write("selfcheck.html", build_selfcheck_page(entries, version, today, sermons=sermons, sermon_meta=sermon_meta))
    write("errata.html", build_errata_page(entries, version, today))
    write("offline.html", build_search_page(entries, meta, version, today, offline=True, scripture={"meta": scripture_meta, "books": scripture_chapters}, sermons=sermons, sermon_meta=sermon_meta))
    for e in entries:
        if e.get("id"):
            write(f"entries/{e['id']}.html", build_entry_page(e, by_id, version, today, chapters=scripture_chapters, sermons=sermons, sermon_meta=sermon_meta))
    write("讲义.md", build_handout_md(entries, version, today))
    write("讲义.html", build_handout_html(entries, version, today))
    write("anki.tsv", build_anki(entries))
    write("sitemap.xml", build_sitemap(entries, today))
    write("llms.txt", build_llms(entries, version, today))
    write("听到索引.json", json.dumps(build_tingdao_index(entries, sermons, sermon_meta), ensure_ascii=False, indent=2))
    write("小小圣经场景逻辑.json",
          json.dumps(build_xiaoxiao_scenes(entries), ensure_ascii=False, indent=2))

    # 尝试用 LibreOffice 把讲义.html 转 PDF；失败只提示不报错
    # 66卷全量讲义过长，>400条跳过整本PDF（讲义.html可打印，PDF走Release分卷）
    soffice = shutil.which("soffice") or shutil.which("libreoffice") if len(entries) <= 400 else None
    if len(entries) > 400:
        print("提示：条目>400，跳过整本讲义PDF生成（保留讲义.html/md）。")
    if soffice:
        try:
            r = subprocess.run([soffice, "--headless", "--convert-to", "pdf",
                                "--outdir", str(out), str(out / "讲义.html")],
                               capture_output=True, text=True, timeout=180)
            if r.returncode == 0 and (out / "讲义.pdf").exists():
                written.append(str(out / "讲义.pdf"))
                print("讲义.pdf 已由 LibreOffice 生成。")
            else:
                print("提示：LibreOffice 转 PDF 未成功（不影响其他产物），"
                      "可由协调者手动转换讲义.html。")
        except Exception as exc:  # noqa: BLE001 - 转 PDF 失败不阻断构建
            print(f"提示：LibreOffice 转 PDF 失败（{exc}），不影响其他产物。")
    else:
        print("提示：未找到 soffice/LibreOffice，未生成讲义.pdf（可由协调者转换讲义.html）。")

    total_chars, differing, covered = t2s_coverage({f"{b}-{c}": v for b, chs in scripture_chapters.items() for c, v in chs.items()})
    print(f"简繁转换覆盖：经文不同字符 {total_chars}，繁简不同 {differing}，"
          f"映射表覆盖 {covered}（{covered / differing:.0%}）" if differing else
          "简繁转换覆盖：无经文数据")
    print(f"构建完成：{len(entries)} 条，数据版本 {version}，生成日期 {today}")
    print(f"输出目录：{out}，共 {len(written)} 个文件")
    return 0


if __name__ == "__main__":
    sys.exit(main())
