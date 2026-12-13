# 全数の調査の値（gyo2.tsv）の値の字から、その数が書かれている出どころの文（議会の発言、町の資料、町の計画）を探す。値の字のかけら（「／」区切り）が全部入っている文を当てる。
# 使い方：python3 -B tools/genbun.py <全数の調査の材料のフォルダ> <リポジトリを取得したフォルダ> <出力の genbun.tsv>
# 出力（前後の文つき）は、このリポジトリに入れない。会議録（hino-council-search）、町の公開資料（hino-town-docs）、計画（shiga-hino-plans）を読むだけで使う。
import csv, sys, json, os, glob, collections, re
Z, R, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
def rd(p): return list(csv.DictReader(open(p,encoding="utf-8",newline=""),delimiter="\t",quoting=csv.QUOTE_NONE))
docs=[]  # (種類, id, 見出し, 文)
for f in sorted(glob.glob(f"{R}/hino-council-search/public/data/index/*.json")):
    for e in json.load(open(f,encoding="utf-8")):
        if e.get("text"): docs.append(("会議録", e["sid"], f'{e.get("date") or e.get("era","")} {e.get("role","")} {e.get("name","")} {e.get("agendaRef","")}'.strip(), e["text"]))
n1=len(docs)
for f in sorted(glob.glob(f"{R}/hino-town-docs/data/text/*.txt")):
    docs.append(("町の資料の文字", os.path.basename(f), "", open(f,encoding="utf-8",errors="replace").read()))
n2=len(docs)
def walk(o, path, out):
    if isinstance(o, dict):
        s=" ".join(str(v) for v in o.values() if isinstance(v,(str,int,float)))
        if len(s)>0 and any(isinstance(v,(list,dict)) for v in o.values())==False: out.append((path,s))
        elif "title" in o or "rows" in o: out.append((path, json.dumps(o,ensure_ascii=False)))
        else:
            for k,v in o.items(): walk(v, f"{path}/{k}", out)
    elif isinstance(o, list):
        for i,v in enumerate(o): walk(v, f"{path}[{i}]", out)
for f in sorted(glob.glob(f"{R}/shiga-hino-plans/data/plans/*.json")):
    docs.append(("計画", os.path.basename(f), "", open(f,encoding="utf-8").read()))
print("文の数 会議録",n1,"町の資料",n2-n1,"計画",len(docs)-n2)
def norm(s): return re.sub(r"\s+","",s)
texts=[norm(d[3]) for d in docs]
g=[x for x in rd(f"{Z}/gyo2.tsv") if x["扱い"]=="項目"]
res=collections.Counter(); rows=[]
for x in g:
    best=None
    for col in ("値の字（原文から）","値の字（引用から）","値の字（要約から）"):
        v=x[col]
        if not v: continue
        fr=[norm(p) for p in re.split(r"[／]", v) if len(norm(p))>=2]
        if not fr: continue
        hit=[i for i,t in enumerate(texts) if all(p in t for p in fr)]
        if hit and (best is None or len(hit)<len(best[1])): best=(col,hit,fr)
        if best and len(best[1])==1: break
    if not (x["値の字（原文から）"] or x["値の字（引用から）"] or x["値の字（要約から）"]): res["値の字が無い"]+=1; rows.append((x,"値の字が無い",[],None)); continue
    if best is None: res["当たらない"]+=1; rows.append((x,"当たらない",[],None))
    elif len(best[1])==1: res["1つに決まる"]+=1; rows.append((x,"1つに決まる",best[1],best))
    else: res["複数に当たる"]+=1; rows.append((x,f"複数（{len(best[1])}）",best[1][:5],best))
print(dict(res))
print("種類", collections.Counter(docs[r[2][0]][0] for r in rows if r[1]=="1つに決まる"))
with open(OUT,"w",encoding="utf-8",newline="") as f:
    w=csv.writer(f,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_NONE,escapechar="\\")
    w.writerow(["行のid","項目のID","当たり方","もとの種類","もとのid","もとの見出し","値の字","出どころの字","前後の文"])
    for x,kind,hit,best in rows:
        v=x["値の字（原文から）"] or x["値の字（引用から）"] or x["値の字（要約から）"]
        s=x["出どころの字（原文から）"] or x["出どころの字（引用から）"] or x["出どころの字（要約から）"]
        ctx=""; d=("","","")
        if hit:
            d=docs[hit[0]]; t=re.sub(r"\s+"," ",d[3]); p=best[2][0]
            # 前後の文（1つに決まるときだけ、最初のかけらの前後300字）
            tn=texts[hit[0]]; i=tn.find(p)
            if kind=="1つに決まる" and d[0]!="計画": ctx=tn[max(0,i-300):i+len(p)+200]
        w.writerow([x["行のid"],x["項目のID"],kind,d[0],"；".join(docs[h][1] for h in hit),d[2],v.replace("\t"," "),s.replace("\t"," "),ctx.replace("\t"," ")])
