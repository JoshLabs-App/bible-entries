#!/usr/bin/env python3
"""合并 data/fragments/66/*.json 到 data/entries.json（保留JN/AC），逐卷门禁报告。
用法: python3 tools/merge_fragments.py [--check]  --check只报告不写。"""
import json,sys
from collections import Counter,defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
def main():
    check='--check' in sys.argv
    raw=json.loads((ROOT/'data/entries.json').read_text(encoding='utf-8'))
    existing=[e for e in raw['entries'] if e['id'].split('-')[0] in ('JN','AC')]
    frags=sorted((ROOT/'data/fragments/66').glob('*.json'))
    new=[];books={}
    for f in frags:
        d=json.loads(f.read_text(encoding='utf-8'))
        es=d['entries'] if isinstance(d,dict) else d
        books[f.stem]=len(es);new+=es
    all_e=existing+new
    ids=[e['id'] for e in all_e];dup=[k for k,c in Counter(ids).items() if c>1]
    idset=set(ids);pruned=0
    for e in all_e:
        rels=[]
        for r in e.get('relations') or []:
            if r.get('target_id') in idset and r['target_id']!=e['id']:rels.append(r)
            else:pruned+=1
        e['relations']=rels
    per=defaultdict(lambda:[0,0])
    for e in all_e:
        k=e['id'].split('-')[0];per[k][1]+=1
        if e.get('verification_status')=='source_checked':per[k][0]+=1
    print(f"现有JN/AC {len(existing)} + 碎片 {len(new)}（{len(frags)}卷）= {len(all_e)}；重复id {dup}；剪除无效relations {pruned}")
    bad=[]
    for k in sorted(per):
        ok,tot=per[k];flag='' if ok/tot>=0.8 else '  ⚠未达80%门禁'
        if flag:bad.append(k)
        print(f"  {k}: {ok}/{tot}={ok/tot:.0%}{flag}")
    print(f"总核实 {sum(v[0] for v in per.values())}/{len(all_e)}；未达门禁卷: {bad or '无'}")
    if check:return 0
    meta=dict(raw.get('meta') or {})
    meta.update({'title':'圣经条目库（全66卷）','version':'2.0.0','updated':'2026-12-27',
      'books_included':sorted(per.keys()),'entry_count':len(all_e)})
    (ROOT/'data/entries.json').write_text(json.dumps({'meta':meta,'entries':all_e},ensure_ascii=False,indent=1),encoding='utf-8')
    print('已写入 data/entries.json')
    return 0
if __name__=='__main__':sys.exit(main())
