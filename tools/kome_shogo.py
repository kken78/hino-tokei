# 取った値と、既存のリポジトリ・引き継ぎの材料にある数を照らす。どちらが正しいかは決めない。
# 使い方：python3 -I tools/kome_shogo.py <値の表 kome.tsv> <hino-tokei の teigi/hyo-machi.tsv> <材料のフォルダ> <repos のフォルダ> <出力の TSV>
# 計画ライブラリ・町の公開資料の字は、康熙部首の字（U+2F00～U+2FDF、U+2E80～U+2EFF）だけを NFKC で普通の漢字に直してから比べる。もとのファイルは直さない。
import sys, os, re, csv, glob, unicodedata
ATAI, SASHI, ZAIRYO, REPOS, OUTP = sys.argv[1:6]
def rd(p): return list(csv.DictReader(open(p, encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE))
def kx(s): return "".join(unicodedata.normalize("NFKC", c) if 0x2F00 <= ord(c) <= 0x2FDF or 0x2E80 <= ord(c) <= 0x2EFF else c for c in s)
atai = rd(ATAI)
mine = {(r["shihyo"], r["chiiki"], r["nendo"]): r for r in atai}
out = []
def row(komoku, chiiki, nendo, waga, aite, aite_basho, hantei, chu):
    out.append(dict(shihyo=komoku, chiiki=chiiki, nendo=nendo, waga=waga, aite=aite, aite_basho=aite_basho, hantei=hantei, chu=chu))

# 1) 既存のリポジトリを指す表（hyo-machi.tsv）
s = [r for r in rd(SASHI) if r["wadai"] in ("kome", "kome@soto")]
row("kome・kome@soto", "", "", "", "", "hino-tokei teigi/hyo-machi.tsv", "照らす相手が無い", f"hyo-machi.tsv に kome・kome@soto の行は {len(s)} 行")
# 2) 材料の basho.tsv の判定
for r in rd(os.path.join(ZAIRYO, "basho.tsv")):
    if r["項目のID"] in ("kome", "kome@soto"):
        row(r["項目のID"], "", "", "", "", "材料 basho.tsv", "照らす相手が無い", f"判定 {r['判定']}。{r['値の例との一致']}。{r['注']}")
# 3) 構造化したデータを、米の語で探す（数を含む行だけ）
GO = re.compile(r"水稲|作付面積|収穫量|作況|相対取引|米価|概算金|主食用米|10a当たり収量|10ａ当たり収量")
paths = sorted(glob.glob(os.path.join(REPOS, "shiga-hino-plans/data/plans/*.json")) + glob.glob(os.path.join(REPOS, "shiga-hino-plans/data/hyo/**/*.*"), recursive=True)
               + glob.glob(os.path.join(REPOS, "hino-town-docs/data/struct/*.tsv")) + glob.glob(os.path.join(REPOS, "hino-dashboard/**/*.csv"), recursive=True)
               + glob.glob(os.path.join(REPOS, "choisoko-hino-dashboard/**/*.csv"), recursive=True) + [os.path.join(REPOS, "hino-context/teigi/atai.tsv")])
hits = []
for p in paths:
    if not os.path.isfile(p) or not p.endswith((".json", ".tsv", ".csv")): continue
    t = kx(open(p, encoding="utf-8", errors="replace").read())
    for i, line in enumerate(t.split("\n"), 1):
        if GO.search(line) and re.search(r"\d{2,}", re.sub(r"(hyoka|senryaku|kensho|r\d|h\d)[-\w]*", "", line)):
            hits.append((os.path.relpath(p, REPOS), i, line.strip()[:160]))
cnt = {}
for p, i, line in hits:
    note = "senryaku1 の表は確認の前の表" if "senryaku1-" in p else ""
    # 米の数そのものか：取った値の字（3桁区切りあり・なし）が同じ行にあるか
    vals = {r["atai"] for r in atai if r["atai"]}
    found = [v for v in vals if len(v) >= 3 and (re.search(r"(?<![\d,])" + re.escape(v) + r"(?![\d,])", line) or re.search(r"(?<![\d,])" + re.escape(f"{int(v):,}") + r"(?![\d,])", line))] if line else []
    row("kome", "", "", "", line.replace("\t", " "), f"{p} {i}行", "照らす相手が無い" if not found else "要確認", ("同じ行に取った値の字 " + "、".join(sorted(found)) if found else "米の語と数字はあるが、生産量・価格の数ではない（作業者が行を見て判断）") + ("。" + note if note else ""))
if not hits:
    row("kome", "", "", "", "", "shiga-hino-plans data/plans・data/hyo、hino-town-docs data/struct/*.tsv、hino-dashboard、choisoko-hino-dashboard、hino-context teigi/atai.tsv", "照らす相手が無い", "米の語（" + GO.pattern + "）と2桁以上の数字を含む行が無い")
# 4) 材料（gyo2.tsv）の値の字のうち、取った値と照らせるもの
g = [r for r in rd(os.path.join(ZAIRYO, "gyo2.tsv")) if r["項目のID"] in ("kome", "kome@soto")]
for r in g:
    v = " ".join(x for x in (r["値の字（引用から）"], r["値の字（原文から）"], r["値の字（要約から）"]) if x)
    if not v: continue
    m = re.search(r"作況指数は(\d+)", v)
    if m:
        # 材料の komoku2.tsv の値の字の例で、この字の年は 2024
        for chiiki in ("全国", "滋賀県"):
            w = mine.get(("kome-sakkyo", chiiki, "2024"))
            row(r["項目のID"], chiiki, "2024", w["atai"] if w else "", m.group(1), f"材料 gyo2.tsv {r['行のid']}（出どころの字：{r['出どころの字（原文から）'] or r['出どころの字（引用から）']}）",
                "同じ数" if w and w["atai"] == m.group(1) else "違う数",
                "発言された数。年は komoku2.tsv の値の字の例「作況指数は101（2024）」による。発言がどの地域の作況指数かは材料の字からは決められない。取った値は令和6年産の収穫期の作況指数（生産者ふるい目幅ベース）")
    else:
        row(r["項目のID"], "", "", "", v, f"材料 gyo2.tsv {r['行のid']}（判定 {r['判定（読み手）']}）", "照らしていない",
            "取った表に同じ基準の欄が無い（JA の概算金、一等米比率、小売の価格、在庫・隔離の量、差や比率など）か、どの価格・年産の数か材料の字から決められない")
with open(OUTP, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()), delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar="\\")
    w.writeheader(); w.writerows(out)
from collections import Counter
print("照合の行", len(out), dict(Counter(r["hantei"] for r in out)))
