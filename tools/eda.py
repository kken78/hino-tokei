# 項目を「同じ基準の数」の単位（枝）に分け直した結果を確かめて、表にする。
# もとは、生成AIの読み手が、項目ごとに行を読んで枝に分けた結果（kakunin/eda-yomi/ の eda*.tsv・gyo*.tsv）。
# 確かめること：型を付けた行（data/kata/hatsugen.tsv、basho.tsv）の全部が、ちょうど1回、枝に入っている。枝の型が型の表の値である。
#               行の読めた型と、枝の型が食い違っていない（食い違う行は、枝から外さずに印を付けて数える）。
# 使い方：python3 -B tools/eda.py
import os, csv, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = ["toki", "shurui", "kako", "chiiki", "daicho", "kaikei"]
def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8", newline="") as f: return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
def wr(p, rows, cols):
    with open(os.path.join(ROOT, p), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar="\\", extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
kata = collections.defaultdict(set)
for r in rd("teigi/kata.tsv"): kata[r["jiku"]].add(r["atai"])
gyo = {}
for r in rd("data/kata/hatsugen.tsv"): gyo[r["id"]] = dict(r, src="発言・資料")
for r in rd("data/kata/basho.tsv"):
    if not r.get("jotai"): gyo[r["id"]] = dict(r, src="値の場所")
D = "kakunin/eda-yomi"
eda = {}; taio = []; mondai = []
for fn in sorted(os.listdir(os.path.join(ROOT, D))):
    if fn.startswith("eda"):
        for r in rd(f"{D}/{fn}"):
            r = {k: (v or "").strip() for k, v in r.items()}
            if r["eda"] in eda: mondai.append(("枝の id が重なる", r["eda"])); continue
            if not r["eda"].startswith(r["komoku"] + "#"): mondai.append(("枝の id と項目が合わない", r["eda"]))
            tokubetsu = r["eda"].endswith("#00") or r["eda"].endswith("#99")
            for j in KEY:
                if tokubetsu: r[j] = r[j] if r[j] in kata[j] else ""
                elif r[j] not in kata[j]: mondai.append((f"枝の型が型の表に無い（{j}）", r["eda"], r[j]))
            eda[r["eda"]] = r
    elif fn.startswith("gyo"):
        for r in rd(f"{D}/{fn}"): taio.append({k: (v or "").strip() for k, v in r.items()})
mita = collections.Counter(r["id"] for r in taio)
for i in gyo:
    if mita[i] != 1: mondai.append(("行が枝に入っていない、または2回入っている", i, mita[i]))
for i in mita:
    if i not in gyo: mondai.append(("型の表に無い行", i))
def atai(v): return {x for x in v.split("；") if x not in ("分からない", "", "そのほか")}
out = []; kuichigai = collections.Counter()
for r in taio:
    g = gyo.get(r["id"])
    if g is None: continue
    es = [e for e in r["eda"].split("；") if e]
    if not es: mondai.append(("枝が空", r["id"])); continue
    for e in es:
        if e not in eda: mondai.append(("枝の表に無い枝", r["id"], e)); continue
        ed = eda[e]; tok = e.endswith("#00") or e.endswith("#99")
        if tok: soroi = "決められない" if e.endswith("#00") else "別の数"
        else:
            ch = [j for j in KEY if atai(g[j]) and ed[j] != "分からない" and ed[j] not in atai(g[j])]
            fumei = [j for j in KEY if not atai(g[j])]
            if ch:
                soroi = "型が食い違う（" + "、".join(ch) + "）"
                for j in ch: kuichigai[j] += 1
            elif fumei: soroi = "読めない軸がある"
            else: soroi = "そろう"
        out.append({"id": r["id"], "komoku": g["komoku"], "eda": e, "src": g["src"], "soroi": soroi, "yomite_soroi": r.get("soroi", ""), "riyu": r.get("riyu", "")})
cnt = collections.defaultdict(collections.Counter)
for o in out: cnt[o["eda"]][o["src"]] += 1; cnt[o["eda"]][o["soroi"].split("（")[0]] += 1
rows = []
for e, ed in sorted(eda.items()):
    c = cnt[e]
    rows.append(dict(ed, hatsugen=c["発言・資料"], basho=c["値の場所"], sorou=c["そろう"], yomenai=c["読めない軸がある"], kuichigai=c["型が食い違う"]))
wr("teigi/eda.tsv", rows, ["eda", "komoku", "name", "nani", "tani"] + KEY + ["hatsugen", "basho", "sorou", "yomenai", "kuichigai", "chu"])
wr("data/kata/gyo-eda.tsv", out, ["id", "komoku", "eda", "src", "soroi", "riyu"])
wr("kakunin/eda-mondai.tsv", [{"nani": m[0], "doko": " ".join(str(x) for x in m[1:])} for m in mondai], ["nani", "doko"])
futsu = [r for r in rows if not (r["eda"].endswith("#00") or r["eda"].endswith("#99"))]
per = collections.Counter(r["komoku"] for r in futsu)
print("項目", len({r["komoku"] for r in rows}), "枝", len(futsu), "（ほかに「決められない」", sum(1 for r in rows if r["eda"].endswith("#00")), "、「別の数（1行だけ）」", sum(1 for r in rows if r["eda"].endswith("#99")), "）")
print("枝が1つだけの項目", sum(1 for k, n in per.items() if n == 1), "／枝の多い項目", per.most_common(8))
print("行と枝の組", len(out), dict(collections.Counter(o["soroi"].split("（")[0] for o in out)))
print("型が食い違う軸", dict(kuichigai))
ryoho = [r for r in futsu if r["hatsugen"] and r["basho"]]
print("発言・資料と値の場所の両方がある枝", len(ryoho), "項目", len({r["komoku"] for r in ryoho}), "／発言・資料だけの枝", sum(1 for r in futsu if r["hatsugen"] and not r["basho"]), "／値の場所だけの枝", sum(1 for r in futsu if r["basho"] and not r["hatsugen"]))
print("確かめで見つかった問題", len(mondai), dict(collections.Counter(m[0] for m in mondai)))
