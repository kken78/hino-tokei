# 話題を指標（定義の決まった数の系列）に分けた結果を確かめて、表にする。
# もとは、生成AIの読み手が、話題ごとに値を読んで指標に分けた結果（kakunin/shihyo-yomi/ の shihyo*.tsv・atai*.tsv）。
# 確かめること：定義の次元を付けた値（data/jigen/bun.tsv、hyo-machi.tsv）の全部が、ちょうど1回、指標に入っている。指標の定義が次元の表の値である。
#               値の読めた次元と、指標の定義が食い違っていない（食い違う値は、指標から外さずに印を付けて数える）。
# 使い方：python3 -B tools/wadai_shihyo.py
import os, csv, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = ["toki", "shurui", "kako", "chiiki", "moto", "kaikei"]
BUN, MACHI = "文の中の数", "表のデータ（町）"
def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8", newline="") as f: return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
def wr(p, rows, cols):
    with open(os.path.join(ROOT, p), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar="\\", extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
kata = collections.defaultdict(set)
for r in rd("teigi/jigen.tsv"): kata[r["jigen"]].add(r["atai"])
gyo = {}
for r in rd("data/jigen/bun.tsv"): gyo[r["id"]] = dict(r, src=BUN)
for r in rd("data/jigen/hyo-machi.tsv"):
    if not r.get("jotai"): gyo[r["id"]] = dict(r, src=MACHI)
D = "kakunin/shihyo-yomi"
eda = {}; taio = []; mondai = []
for fn in sorted(os.listdir(os.path.join(ROOT, D))):
    if fn.startswith("shihyo"):
        for r in rd(f"{D}/{fn}"):
            r = {k: (v or "").strip() for k, v in r.items()}
            if r["shihyo"] in eda: mondai.append(("指標の id が重なる", r["shihyo"])); continue
            if not r["shihyo"].startswith(r["wadai"] + "#"): mondai.append(("指標の id と話題が合わない", r["shihyo"]))
            tokubetsu = r["shihyo"].endswith("#00") or r["shihyo"].endswith("#99")
            for j in KEY:
                if tokubetsu: r[j] = r[j] if r[j] in kata[j] else ""
                elif r[j] not in kata[j]: mondai.append((f"指標の定義が次元の表に無い（{j}）", r["shihyo"], r[j]))
            if tokubetsu:  # 読み手の付けた名前（決められない／別の数（1行だけ））を、言葉の整理（YOGO.md）の名前にする。読み手のもとの字は kakunin/shihyo-yomi/ に残る
                r["name"] = "指標が決められない" if r["shihyo"].endswith("#00") else "別の話題の数（1つだけ）"
            eda[r["shihyo"]] = r
    elif fn.startswith("atai"):
        for r in rd(f"{D}/{fn}"): taio.append({k: (v or "").strip() for k, v in r.items()})
mita = collections.Counter(r["id"] for r in taio)
for i in gyo:
    if mita[i] != 1: mondai.append(("値が指標に入っていない、または2回入っている", i, mita[i]))
for i in mita:
    if i not in gyo: mondai.append(("定義の次元の表に無い値", i))
def atai(v): return {x for x in v.split("；") if x not in ("分からない", "", "そのほか")}
out = []; kuichigai = collections.Counter()
for r in taio:
    g = gyo.get(r["id"])
    if g is None: continue
    es = [e for e in r["shihyo"].split("；") if e]
    if not es: mondai.append(("指標が空", r["id"])); continue
    for e in es:
        if e not in eda: mondai.append(("指標の表に無い指標", r["id"], e)); continue
        ed = eda[e]; tok = e.endswith("#00") or e.endswith("#99")
        if tok: soroi = "指標が決められない" if e.endswith("#00") else "別の話題の数"
        else:
            ch = [j for j in KEY if atai(g[j]) and ed[j] != "分からない" and ed[j] not in atai(g[j])]
            fumei = [j for j in KEY if not atai(g[j])]
            if ch:
                soroi = "定義が食い違う（" + "、".join(ch) + "）"
                for j in ch: kuichigai[j] += 1
            elif fumei: soroi = "読めない次元がある"
            else: soroi = "定義が全部読める"
        out.append({"id": r["id"], "wadai": g["wadai"], "shihyo": e, "mochikata": g["src"], "kankei": soroi, "yomite_kankei": r.get("yomite_kankei", ""), "riyu": r.get("riyu", "")})
cnt = collections.defaultdict(collections.Counter)
for o in out: cnt[o["shihyo"]][o["mochikata"]] += 1; cnt[o["shihyo"]][o["kankei"].split("（")[0]] += 1
rows = []
for e, ed in sorted(eda.items()):
    c = cnt[e]
    rows.append(dict(ed, bun=c[BUN], hyo_machi=c[MACHI], zenbu_yomeru=c["定義が全部読める"], yomenai=c["読めない次元がある"], kuichigai=c["定義が食い違う"]))
wr("teigi/wadai-shihyo.tsv", rows, ["shihyo", "wadai", "name", "nani", "tani"] + KEY + ["bun", "hyo_machi", "zenbu_yomeru", "yomenai", "kuichigai", "chu"])
wr("data/jigen/atai-shihyo.tsv", out, ["id", "wadai", "shihyo", "mochikata", "kankei", "riyu"])
wr("kakunin/shihyo-mondai.tsv", [{"nani": m[0], "doko": " ".join(str(x) for x in m[1:])} for m in mondai], ["nani", "doko"])
futsu = [r for r in rows if not (r["shihyo"].endswith("#00") or r["shihyo"].endswith("#99"))]
per = collections.Counter(r["wadai"] for r in futsu)
print("話題", len({r["wadai"] for r in rows}), "指標", len(futsu), "（ほかに「指標が決められない」", sum(1 for r in rows if r["shihyo"].endswith("#00")), "、「別の話題の数」", sum(1 for r in rows if r["shihyo"].endswith("#99")), "）")
print("指標が1つだけの話題", sum(1 for k, n in per.items() if n == 1), "／指標の多い話題", per.most_common(8))
print("値と指標の組", len(out), dict(collections.Counter(o["kankei"].split("（")[0] for o in out)))
print("定義が食い違う次元", dict(kuichigai))
ryoho = [r for r in futsu if r["bun"] and r["hyo_machi"]]
print("文の中の数と表のデータ（町）の両方がある指標", len(ryoho), "話題", len({r["wadai"] for r in ryoho}), "／文の中の数だけの指標", sum(1 for r in futsu if r["bun"] and not r["hyo_machi"]), "／表のデータ（町）だけの指標", sum(1 for r in futsu if r["hyo_machi"] and not r["bun"]))
print("確かめで見つかった問題", len(mondai), dict(collections.Counter(m[0] for m in mondai)))
