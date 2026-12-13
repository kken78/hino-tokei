# 検査。失敗は、件数と該当の行を示して止める。
# 使い方：python3 -B tools/kensa.py [取得したファイルのフォルダ]
import sys, os, csv, hashlib
from decimal import Decimal, ROUND_HALF_UP
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
def rd_all(sub):
    out = []
    for fn in sorted(os.listdir(os.path.join(ROOT, "data", sub))):
        for r in rd(f"data/{sub}/{fn}"): r["_tori"] = fn[:-4]; out.append(r)
    return out
shihyo, atai, shutten, torikomi = rd("teigi/shihyo.tsv"), rd_all("atai"), rd_all("shutten"), rd("teigi/torikomi.tsv")
ng = []
tid = [r["id"] for r in torikomi]
def chk(name, bad):
    print(f"{name}：{'よい' if not bad else '失敗 ' + str(len(bad))}")
    for b in bad[:20]: print("   ", b)
    ng.extend(bad)
TSUKURIKATA = {"資料の値", "ツールが割った値", "発言された数"}
JOTAI = {"数値がある", "欄が空", "数値を示さない説明がある", "調べた範囲に見つからない"}
kid = [r["id"] for r in shihyo]; sid = [r["id"] for r in shutten]
chk("指標の id が重ならない", sorted({i for i in kid if kid.count(i) > 1}))
chk("出典の id が重ならない", sorted({i for i in sid if sid.count(i) > 1}))
chk("値と台帳のファイルの名前が取り込みの手順にある", sorted({r["_tori"] for r in atai + shutten if r["_tori"] not in tid}))
chk("指標の決定の欄", [r["id"] for r in shihyo if r["kettei"] != "案" and not r["kettei"][:4].isdigit()])
chk("値の指標が指標の表にある", [r for r in atai if r["shihyo"] not in kid])
chk("値の出典が台帳にある", [(r["shihyo"], r["shiryo"]) for r in atai for s in r["shiryo"].split("；") if s not in sid])
chk("作り方と状態の字", [r for r in atai if r["tsukurikata"] not in TSUKURIKATA or r["jotai"] not in JOTAI])
chk("必ず書く列", [r for r in atai if not (r["shihyo"] and r["chiiki"] and r["jiten"] and r["jotai"] and r["shiryo"])])
chk("状態と値", [r for r in atai if (r["jotai"] == "数値がある") != (r["atai"] != "")])
key = [(r["shihyo"], r["chiiki"], r["jiten"], r["tsukurikata"]) for r in atai]
chk("同じ指標・地域・時点・作り方の値が1つ", sorted({k for k in key if key.count(k) > 1}))
chk("台帳の必ず書く列", [r["id"] for r in shutten if not all(r[c] for c in ("name", "hakkou", "url", "sha256", "shutoku", "joken", "han"))])
# ツールが割った値：inyo の式「a ÷ b × 100」の a と b が、同じ地域・時点の資料の値の行にあり、割り直した結果が同じ
import re
have = {}
for r in atai:
    if r["tsukurikata"] == "資料の値" and r["atai"]: have.setdefault((r["_tori"], r["chiiki"], r["jiten"]), set()).add(r["atai"])
bad = []
for r in atai:
    if r["tsukurikata"] != "ツールが割った値": continue
    m = re.fullmatch(r"(\d+) ÷ (\d+) × 100", r["inyo"])
    if not m: bad.append(("式の形", r["shihyo"], r["chiiki"], r["jiten"])); continue
    a, b = m.groups(); h = have.get((r["_tori"], r["chiiki"], r["jiten"]), set())
    if a not in h or b not in h: bad.append(("もとの値が無い", r["shihyo"], r["chiiki"], r["jiten"])); continue
    v = str((Decimal(a) * 100 / Decimal(b)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    if v != r["atai"]: bad.append((r["chiiki"], r["jiten"], r["atai"], v))
chk("ツールが割った値の割り直し", bad)
# 依頼の表
irai = rd("teigi/irai.tsv")
IJ = {"受けた", "取り込みの案を作っている", "取り込んだ", "取得先が見つからない", "取り込まない"}
chk("依頼の表", [r["id"] for r in irai if r["jotai"] not in IJ or not (r["hiduke"] and r["moto"] and r["nani"]) or (r["jotai"] == "取り込んだ" and r["torikomi"] not in tid)])
# 表のデータ（町のほかのリポジトリ）の在りかの表
sashi, shan = rd("teigi/hyo-machi.tsv"), {r["repo"]: r["sha"] for r in rd("teigi/hyo-machi-han.tsv")}
SH = {"同じ数", "基準が違う数", "文字だけ", "見つからない", "ファイルが無い"}
chk("表のデータ（町）の在りかの表", [(r["wadai"], r["path"]) for r in sashi if r["hantei"] not in SH or r["repo"] not in shan or not shan[r["repo"]].startswith(r["han"]) or not (r["wadai"] and r["name"] and r["path"] and r["kakunin"]) or (r["hantei"] in ("同じ数", "基準が違う数", "文字だけ") and (not r["ji"] or r["shogo"] not in ("そのまま", "康熙部首の字を直して一致")))])
print(f"表のデータ（町）の在りかの表（止めない）：{len(sashi)}行、話題 {len({r['wadai'] for r in sashi})}、「同じ数」の在りかがある話題 {len({r['wadai'] for r in sashi if r['hantei'] == '同じ数'})}")
# 定義の次元：次元の値が次元の表にある
kt = {}
for r in rd("teigi/jigen.tsv"): kt.setdefault(r["jigen"], set()).add(r["atai"])
bad = []; nk = 0
for fn in ("bun", "hyo-machi", "hyo-tokei"):
    for r in rd(f"data/jigen/{fn}.tsv"):
        nk += 1
        if r.get("jotai"): continue
        for j in kt:
            if any(v not in kt[j] and v != "そのほか" for v in r[j].split("；")): bad.append((fn, r["id"], j, r[j]))
chk(f"定義の次元（{nk}行）の値が次元の表にある", bad)
# 値と指標の対応の指標が、話題を分けた指標の表にある
ed = {r["shihyo"] for r in rd("teigi/wadai-shihyo.tsv")}; ge = rd("data/jigen/atai-shihyo.tsv")
chk(f"値と指標の対応（{len(ge)}組）の指標が指標の表にある", [(r["id"], r["shihyo"]) for r in ge if r["shihyo"] not in ed])
# 話題と取り込んだ指標の対応：指標が指標の表にある
chk("話題と取り込んだ指標の対応", [(r["wadai"], x) for r in rd("teigi/wadai-taio.tsv") for x in r["shihyo"].split("；") if x and x not in kid])
# 画像からの読みの表：出典が台帳にあり、2回の読みが書かれている
gz = rd("teigi/yomi-gazo.tsv")
chk("画像からの読みの表", [r["shiryo"] for r in gz if r["shiryo"] not in sid or not r["yomi1"] or not r["yomi2"] or not r["hiduke"]])
print(f"画像からの読み（止めない）：{len(gz)}、2回の読みが分かれた {sum(1 for r in gz if r['yomi1'] != r['yomi2'])}")
# 別の文脈での読み直し（kakunin/<統計>-yomi2.tsv）と、資料の値が同じ
import unicodedata
def gengo(y): return f"令和{y - 2018}年" if y >= 2020 else ("令和元年" if y == 2019 else f"平成{y - 1988}年")
p2 = "kakunin/kaigo-jokyo-yomi2.tsv"
if os.path.exists(os.path.join(ROOT, p2)):
    S = {"hihokensha": "hihokensha-1go", "ninteisha": "ninteisha-1go", "wariai": "ninteiritsu-1go", "sosu": "ninteisha-sosu"}
    mine = {(r["shihyo"], r["chiiki"], r["jiten"]): r["atai"] for r in atai if r["tsukurikata"] == "資料の値"}
    bad = []; n = 0
    for y in rd(p2):
        k = (S[y["nani"]], y["chiiki"], gengo(2000 + int(y["nengetsu"][:2])) + f"{int(y['nengetsu'][2:])}月末")
        v = re.sub(r"[約%,]", "", unicodedata.normalize("NFKC", y["atai"])); n += 1
        if mine.get(k) != v: bad.append((k, mine.get(k), y["atai"]))
    chk(f"読み直し（{n}行）と資料の値が同じ", bad)
    yon = {(S[y["nani"]], y["chiiki"], gengo(2000 + int(y["nengetsu"][:2])) + f"{int(y['nengetsu'][2:])}月末") for y in rd(p2)}
    print(f"介護保険事業状況報告で読み直しがまだ無い資料の値の行（止めない）：{sum(1 for r in atai if r['_tori'] == 'kaigo-jokyo' and r['tsukurikata'] == '資料の値' and (r['shihyo'], r['chiiki'], r['jiten']) not in yon)}")
# 国勢調査の読み直し（kakunin/kokusei-yomi2.tsv）。組替人口と増減数は指標に無いので照らさない
p3 = "kakunin/kokusei-yomi2.tsv"
if os.path.exists(os.path.join(ROOT, p3)):
    NANI = {"sosu": "jinko-kokusei", "15miman": "jinko-kokusei-15miman", "15-64": "jinko-kokusei-15-64", "65ijo": "jinko-kokusei-65ijo"}
    mine = {(r["shihyo"], r["chiiki"], r["nendo"]): r["atai"] for r in atai if r["_tori"] == "kokusei" and r["tsukurikata"] == "資料の値" and r["atai"]}
    bad = []; n = 0; yon = set()
    for y in rd(p3):
        if y["nani"] not in NANI: continue
        s = NANI[y["nani"]] + ("-hokan" if y["kubun"] == "不詳補完値" and y["nani"] != "sosu" else "")
        k = (s, y["chiiki"], y["nen"])
        if k not in mine: continue
        n += 1; yon.add(k)
        if mine[k] != y["atai"]: bad.append((k, mine[k], y["atai"], y["hyo"]))
    chk(f"国勢調査の読み直し（照らした {n}行）と資料の値が同じ", bad)
    print(f"国勢調査で読み直しがまだ無い資料の値の行（止めない）：{len(mine) - len(yon)}")
# 別の文脈での読み直し（決まった形のもの。kakunin/<統計>-yomi2.tsv で、列に ban・shihyo・chiiki・jiten・atai・jotai があるもの）
def onaji(a, b):
    a, b = a.replace(",", "").strip(), b.replace(",", "").strip()
    if a == b: return True
    try: return float(a) == float(b) or "%.15g" % float(a) == "%.15g" % float(b)  # ファイルの中の字に出る2進数の端数は、15桁にそろえて比べる
    except ValueError: return False
def kakikomi(m, y):
    """値の表が表示の字を値にしていて、セルの中の字を inyo か chu に書いているとき、読み直しの字がそこにあれば同じとする"""
    try: f = "%.15g" % float(y)
    except ValueError: return False
    return any(s and (s in m["inyo"] or s in m["chu"]) for s in (y, f))
for t_ in sorted(tid):
    py = f"kakunin/{t_}-yomi2.tsv"
    if not os.path.exists(os.path.join(ROOT, py)): 
        if t_ not in ("kaigo-jokyo", "kokusei"): print(f"{t_}：読み直しがまだ無い（止めない）")
        continue
    ys = rd(py)
    if "ban" not in ys[0]: continue
    mine = {(r["shihyo"], r["chiiki"], r["jiten"]): r for r in atai if r["_tori"] == t_ and r["tsukurikata"] == "資料の値"}
    bad = []; yon = set(); hyoji = []
    for y in ys:
        k = (y["shihyo"], y["chiiki"], y["jiten"]); m = mine.get(k)
        if m is None: bad.append(("値の表に無い行", k)); continue
        yon.add(k)
        if m["atai"] == "":
            if y["jotai"] == "数値がある": bad.append((k, "値の表は空", y["atai"]))
        elif y["jotai"] != "数値がある": bad.append((k, m["atai"], y["atai"], y["jotai"]))
        elif onaji(m["atai"], y["atai"]): pass
        elif kakikomi(m, y["atai"]): hyoji.append(k)
        else: bad.append((k, m["atai"], y["atai"], y["jotai"]))
    chk(f"{t_} の読み直し（{len(ys)}行）と資料の値が同じ", bad)
    print(f"{t_} で読み直しがまだ無い資料の値の行（止めない）：{len(mine) - len(yon)}")
    if hyoji: print(f"{t_} で、値の表は表示の字、読み直しはセルの中の字だった行（止めない）：{len(hyoji)}")
# 止めずに出す：資料の値とツールが割った値の違い
d = {}
for r in atai:
    if r["atai"] and r["tsukurikata"] in ("資料の値", "ツールが割った値"): d.setdefault((r["shihyo"], r["chiiki"], r["jiten"]), {})[r["tsukurikata"]] = r["atai"]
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
print(f"指標 {len(shihyo)}、値 {len(atai)}、出典 {len(shutten)}、取り込みの手順 {len(torikomi)}")
sys.exit(1 if ng else 0)
