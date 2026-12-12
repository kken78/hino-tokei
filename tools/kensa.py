# 検査。失敗は、件数と該当の行を示して止める。
# 使い方：python3 -B tools/kensa.py [取得したファイルのフォルダ]
import sys, os, csv, hashlib
from decimal import Decimal, ROUND_HALF_UP
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
komoku, atai, shutten, torikomi = rd("teigi/komoku.tsv"), rd("data/atai.tsv"), rd("data/shutten.tsv"), rd("teigi/torikomi.tsv")
ng = []
def chk(name, bad):
    print(f"{name}：{'よい' if not bad else '失敗 ' + str(len(bad))}")
    for b in bad[:20]: print("   ", b)
    ng.extend(bad)
SHURUI = {"資料の値", "ツールが割った値", "発言された数"}
JOTAI = {"数値がある", "欄が空", "数値を示さない説明がある", "調べた範囲に見つからない"}
kid = [r["id"] for r in komoku]; sid = [r["id"] for r in shutten]
chk("項目の id が重ならない", sorted({i for i in kid if kid.count(i) > 1}))
chk("出典の id が重ならない", sorted({i for i in sid if sid.count(i) > 1}))
chk("項目の決定の欄", [r["id"] for r in komoku if r["kettei"] != "案" and not r["kettei"][:4].isdigit()])
chk("値の項目が項目の表にある", [r for r in atai if r["suji"] not in kid])
chk("値の出典が台帳にある", [(r["suji"], r["shiryo"]) for r in atai for s in r["shiryo"].split("；") if s not in sid])
chk("種類と状態の字", [r for r in atai if r["shurui"] not in SHURUI or r["jotai"] not in JOTAI])
chk("必ず書く列", [r for r in atai if not (r["suji"] and r["chiiki"] and r["jiten"] and r["jotai"] and r["shiryo"])])
chk("状態と値", [r for r in atai if (r["jotai"] == "数値がある") != (r["atai"] != "")])
key = [(r["suji"], r["chiiki"], r["jiten"], r["shurui"]) for r in atai]
chk("同じ項目・地域・時点・種類の行が1つ", sorted({k for k in key if key.count(k) > 1}))
chk("台帳の必ず書く列", [r["id"] for r in shutten if not all(r[c] for c in ("name", "hakkou", "url", "sha256", "shutoku", "joken", "han"))])
# ツールが割った値：もとの2つの値の行があり、割り直した結果が同じ
get = {(r["suji"], r["chiiki"], r["jiten"]): r["atai"] for r in atai if r["shurui"] == "資料の値" and r["atai"]}
bad = []
for r in atai:
    if r["shurui"] != "ツールが割った値": continue
    a, b = get.get(("ninteisha-1go", r["chiiki"], r["jiten"])), get.get(("hihokensha-1go", r["chiiki"], r["jiten"]))
    if a is None or b is None: bad.append(("もとの値が無い", r["chiiki"], r["jiten"])); continue
    v = str((Decimal(a) * 100 / Decimal(b)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    if v != r["atai"] or r["inyo"] != f"{a} ÷ {b} × 100": bad.append((r["chiiki"], r["jiten"], r["atai"], v))
chk("ツールが割った値の割り直し", bad)
# 止めずに出す：資料の値とツールが割った値の違い
d = {}
for r in atai:
    if r["suji"] == "ninteiritsu-1go" and r["atai"]: d.setdefault((r["chiiki"], r["jiten"]), {})[r["shurui"]] = r["atai"]
chigai = [(k, v) for k, v in d.items() if len(v) == 2 and len(set(v.values())) == 2]
print(f"資料の値とツールが割った値が違う所（止めない）：{len(chigai)}"); [print("   ", c) for c in chigai]
print(f"資料の値が空の行（止めない）：{sum(1 for r in atai if r['jotai'] != '数値がある')}")
if len(sys.argv) > 1:
    bad = []
    for r in shutten:
        p = os.path.join(sys.argv[1], r["file"])
        if not os.path.exists(p): bad.append(("ファイルが無い", r["file"])); continue
        b = open(p, "rb").read()
        if hashlib.sha256(b).hexdigest() != r["sha256"] or str(len(b)) != r["bytes"]: bad.append(("中身が違う", r["file"]))
    chk("取得したファイルが台帳と同じ", bad)
print(f"項目 {len(komoku)}、値の行 {len(atai)}、出典 {len(shutten)}、取り込みの手順 {len(torikomi)}")
sys.exit(1 if ng else 0)
