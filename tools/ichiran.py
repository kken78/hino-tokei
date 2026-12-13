# いまある統計の一覧 ICHIRAN.md を、表から作る（数を手で書かないため）。
# 使い方：python3 -B tools/ichiran.py
import os, csv, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8", newline="") as f: return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
tori, komoku = rd("teigi/torikomi.tsv"), {r["id"]: r for r in rd("teigi/shihyo.tsv")}
L = ["# いまある統計の一覧", "", "`tools/ichiran.py` が表から作る。手で直さない。", "",
     "| 取り込みの手順 | 統計 | 発行者 | 指標（うち決定） | 値（数値がある） | 地域 | 年の範囲 | 出典 | 読み直した値 |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
for t in tori:
    a = rd(f"data/atai/{t['id']}.tsv"); s = rd(f"data/shutten/{t['id']}.tsv")
    ks = sorted({r["shihyo"] for r in a})
    kettei = sum(1 for k in ks if komoku[k]["kettei"] != "案")
    nen = sorted(int(r["nendo"]) for r in a if r["nendo"].isdigit())
    chiiki = collections.Counter(r["chiiki"] for r in a)
    py = os.path.join(ROOT, "kakunin", f"{t['id']}-yomi2.tsv")
    yomi = len(rd(f"kakunin/{t['id']}-yomi2.tsv")) if os.path.exists(py) else 0
    L.append(f"| {t['id']} | {t['name']} | {t['hakkou']} | {len(ks)}（{kettei}） | {len(a)}（{sum(1 for r in a if r['jotai'] == '数値がある')}） | {'、'.join(k for k, _ in chiiki.most_common())} | {nen[0]}〜{nen[-1]} | {len(s)} | {yomi if yomi else 'まだ無い'} |")
L += ["", "## 指標", "", "| 指標 | 名前 | 単位 | 取り込みの手順 | 決定 |", "| --- | --- | --- | --- | --- |"]
doko = {}
for t in tori:
    for r in rd(f"data/atai/{t['id']}.tsv"): doko[r["shihyo"]] = t["id"]
for k, r in komoku.items():
    L.append(f"| {k} | {r['name']} | {r['tani']} | {doko.get(k, '')} | {'案' if r['kettei'] == '案' else r['kettei'][:10]} |")
open(os.path.join(ROOT, "ICHIRAN.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("統計", len(tori), "指標", len(komoku))
