# 検査。失敗は、件数と該当の行を示して止める。
# 使い方：python3 -I -B tools/kensa.py [取得したファイルのフォルダ]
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
komoku, atai, keisan, shutten, torikomi = rd("teigi/komoku.tsv"), rd_all("atai"), rd_all("keisan"), rd_all("shutten"), rd("teigi/torikomi.tsv")
ng = []
tid = [r["id"] for r in torikomi]
def chk(name, bad):
    print(f"{name}：{'よい' if not bad else '失敗 ' + str(len(bad))}")
    for b in bad[:20]: print("   ", b)
    ng.extend(bad)
JOTAI = {"数値がある", "欄が空", "数値を示さない説明がある", "調べた範囲に見つからない"}
kid = [r["id"] for r in komoku]; sid = [r["id"] for r in shutten]
chk("項目の id が重ならない", sorted({i for i in kid if kid.count(i) > 1}))
chk("もとの資料の id が重ならない", sorted({i for i in sid if sid.count(i) > 1}))
chk("数値の表・計算した数値の表・もとの資料の一覧のファイルの名前が取り込みの手順にある", sorted({r["_tori"] for r in atai + keisan + shutten if r["_tori"] not in tid}))
import re
# 項目の表の列（hino-context の teigi/suji.tsv の列のうち、このリポジトリで持つもの）
KOMOKU_RETSU = ["id", "name", "nani", "tani", "iikata", "toki", "chiiki", "chui", "kettei"]
with open(os.path.join(ROOT, "teigi", "komoku.tsv"), encoding="utf-8", newline="") as f: h = f.readline().rstrip("\n").split("\t")
chk("項目の表の列", [] if h == KOMOKU_RETSU else [h])
chk("項目の表の id・name・nani が空でない", [r["id"] for r in komoku if not (r["id"] and r["name"] and r["nani"])])
chk("項目の決定の欄が「YYYY-MM-DD」か「案」", [(r["id"], r["kettei"]) for r in komoku if r["kettei"] != "案" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["kettei"])])
# 数値の表（data/atai/）と計算した数値の表（data/keisan/）の列（SCHEMA.md 2.1）
RETSU = {"atai": ["suji", "chiiki", "jiten", "nen", "atai", "shurui", "jotai", "shiryo", "basho", "ran", "hani", "kakunin", "chu"],
         "keisan": ["suji", "chiiki", "jiten", "nen", "atai", "jotai", "shiryo", "basho", "shiki", "kakunin", "chu"]}
def retsu(sub):
    out = []
    for fn in sorted(os.listdir(os.path.join(ROOT, "data", sub))):
        with open(os.path.join(ROOT, "data", sub, fn), encoding="utf-8", newline="") as f: h = f.readline().rstrip("\n").split("\t")
        if h != RETSU[sub]: out.append((fn, h))
    return out
chk("数値の表の列", retsu("atai"))
chk("計算した数値の表の列", retsu("keisan"))
# shiryo は、もとの資料の一覧の id に「tk:」を付けた字。複数は「；」でつなぐ（数値の表は1つ）
TK = "tk:"
def ids(v): return [s[len(TK):] if s.startswith(TK) else s for s in v.split("；")] if v else []
def tk_ng(v): return [s for s in v.split("；") if not s.startswith(TK) or sid.count(s[len(TK):]) != 1] if v else []
NAI = "調べた範囲に見つからない"
for nm, t in (("数値の表", atai), ("計算した数値の表", keisan)):
    chk(f"{nm}の項目が項目の表にある", [r for r in t if r["suji"] not in kid])
    chk(f"{nm}の shiryo が「tk:」で始まり、頭の字を除いた id がもとの資料の一覧に1つある", [(r["suji"], r["chiiki"], r["jiten"], s) for r in t for s in tk_ng(r["shiryo"])])
    chk(f"{nm}の状態の字", [r for r in t if r["jotai"] not in JOTAI])
    chk(f"{nm}の必ず書く列", [r for r in t if not (r["suji"] and r["chiiki"] and r["jiten"] and r["jotai"] and r["kakunin"] and (r["shiryo"] or r["jotai"] == NAI))])
    chk(f"{nm}の状態と数値", [r for r in t if (r["jotai"] == "数値がある") != (r["atai"] != "")])
    key = [(r["suji"], r["chiiki"], r["jiten"]) for r in t]
    chk(f"{nm}で同じ項目・地域・時点の行が1つ", sorted({k for k in key if key.count(k) > 1}))
chk("数値の表の shiryo が1行に1つ", [(r["suji"], r["chiiki"], r["jiten"], r["shiryo"]) for r in atai if "；" in r["shiryo"]])
# 「調べた範囲に見つからない」の行は、shiryo と atai が空で、hani がある。hani の頭は「tk:」の付いた資料の id（「；」でつなぐ）で、「：」のあとが範囲。ほかの行は hani が空
chk("数値の表の「調べた範囲に見つからない」の行は shiryo・atai が空で hani がある", [(r["suji"], r["chiiki"], r["jiten"]) for r in atai if r["jotai"] == NAI and (r["shiryo"] or r["atai"] or not r["hani"])])
chk("数値の表の hani の資料の id がもとの資料の一覧にある", [(r["suji"], r["chiiki"], r["jiten"], s) for r in atai if r["hani"] for s in tk_ng(r["hani"].split("：")[0])])
chk("数値の表の「調べた範囲に見つからない」でない行は hani が空", [(r["suji"], r["chiiki"], r["jiten"]) for r in atai if r["jotai"] != NAI and r["hani"]])
# 数値の表の shurui は、資料に書かれた種類の字。空でなければ、その字が、もとの資料の一覧の han の頭にある
han = {r["id"]: r["han"] for r in shutten}
chk("数値の表の shurui の字が、もとの資料の han の頭にある", [(r["suji"], r["chiiki"], r["jiten"], r["shurui"]) for r in atai if r["shurui"] and not all(han.get(s, "").startswith(r["shurui"]) for s in ids(r["shiryo"]))])
chk("もとの資料の一覧の必ず書く列", [r["id"] for r in shutten if not all(r[c] for c in ("name", "hakkou", "url", "sha256", "shutoku", "joken", "han"))])
# 計算した数値の表：shiki の式「a ÷ b × 100」の a と b が、同じ取り込みの手順・地域・時点の数値の表の行にあり、割り直した結果が同じ
have = {}
for r in atai:
    if r["atai"]: have.setdefault((r["_tori"], r["chiiki"], r["jiten"]), set()).add(r["atai"])
bad = []
for r in keisan:
    m = re.fullmatch(r"(\d+) ÷ (\d+) × 100", r["shiki"])
    if not m: bad.append(("式が shiki に無い", r["suji"], r["chiiki"], r["jiten"])); continue
    a, b = m.groups(); h = have.get((r["_tori"], r["chiiki"], r["jiten"]), set())
    if a not in h or b not in h: bad.append(("もとの2つの数値が数値の表に無い", r["suji"], r["chiiki"], r["jiten"])); continue
    v = str((Decimal(a) * 100 / Decimal(b)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    if v != r["atai"]: bad.append((r["chiiki"], r["jiten"], r["atai"], v))
chk("計算した数値の割り直し", bad)
# 依頼の表
irai = rd("teigi/irai.tsv")
IJ = {"受けた", "取り込みの案を作っている", "取り込んだ", "取得先が見つからない", "取り込まない"}
chk("依頼の表", [r["id"] for r in irai if r["jotai"] not in IJ or not (r["hiduke"] and r["moto"] and r["nani"]) or (r["jotai"] == "取り込んだ" and r["torikomi"] not in tid)])
# 既存のリポジトリを指す表
sashi, shan = rd("teigi/sashi.tsv"), {r["repo"]: r["sha"] for r in rd("teigi/sashi-han.tsv")}
SH = {"同じ数", "基準が違う数", "文字だけ", "見つからない", "ファイルが無い"}
chk("指す表", [(r["komoku"], r["path"]) for r in sashi if r["hantei"] not in SH or r["repo"] not in shan or not shan[r["repo"]].startswith(r["han"]) or not (r["komoku"] and r["name"] and r["path"] and r["kakunin"]) or (r["hantei"] in ("同じ数", "基準が違う数", "文字だけ") and (not r["ji"] or r["shogo"] not in ("そのまま", "康熙部首の字を直して一致")))])
print(f"指す表（止めない）：{len(sashi)}行、項目 {len({r['komoku'] for r in sashi})}、「同じ数」の場所がある項目 {len({r['komoku'] for r in sashi if r['hantei'] == '同じ数'})}")
# 画像からの読みの表：出典が台帳にあり、2回の読みが書かれている
gz = rd("teigi/yomi-gazo.tsv")
chk("画像からの読みの表", [r["shiryo"] for r in gz if r["shiryo"] not in sid or not r["yomi1"] or not r["yomi2"] or not r["hiduke"]])
print(f"画像からの読み（止めない）：{len(gz)}、2回の読みが分かれた {sum(1 for r in gz if r['yomi1'] != r['yomi2'])}")
# 別の文脈での読み直し（kakunin/<統計>-yomi2.tsv）と、数値の表の数値が同じ
import unicodedata
def gengo(y): return f"令和{y - 2018}年" if y >= 2020 else ("令和元年" if y == 2019 else f"平成{y - 1988}年")
p2 = "kakunin/kaigo-jokyo-yomi2.tsv"
if os.path.exists(os.path.join(ROOT, p2)):
    S = {"hihokensha": "hihokensha-1go", "ninteisha": "ninteisha-1go", "wariai": "ninteiritsu-1go", "sosu": "ninteisha-sosu"}
    mine = {(r["suji"], r["chiiki"], r["jiten"]): r["atai"] for r in atai}
    bad = []; n = 0
    for y in rd(p2):
        k = (S[y["nani"]], y["chiiki"], gengo(2000 + int(y["nengetsu"][:2])) + f"{int(y['nengetsu'][2:])}月末")
        v = re.sub(r"[約%,]", "", unicodedata.normalize("NFKC", y["atai"])); n += 1
        if mine.get(k) != v: bad.append((k, mine.get(k), y["atai"]))
    chk(f"読み直し（{n}行）と数値の表の数値が同じ", bad)
    yon = {(S[y["nani"]], y["chiiki"], gengo(2000 + int(y["nengetsu"][:2])) + f"{int(y['nengetsu'][2:])}月末") for y in rd(p2)}
    print(f"介護保険事業状況報告で読み直しがまだ無い数値の表の行（止めない）：{sum(1 for r in atai if r['_tori'] == 'kaigo-jokyo' and (r['suji'], r['chiiki'], r['jiten']) not in yon)}")
# 国勢調査の読み直し（kakunin/kokusei-yomi2.tsv）。組替人口と増減数は項目に無いので照合しない
p3 = "kakunin/kokusei-yomi2.tsv"
if os.path.exists(os.path.join(ROOT, p3)):
    NANI = {"sosu": "jinko-kokusei", "15miman": "jinko-kokusei-15miman", "15-64": "jinko-kokusei-15-64", "65ijo": "jinko-kokusei-65ijo"}
    mine = {(r["suji"], r["chiiki"], r["nen"]): r["atai"] for r in atai if r["_tori"] == "kokusei" and r["atai"] and "-wariai" not in r["suji"]}  # 年齢別割合は下の別のファイルで照合する
    bad = []; n = 0; yon = set()
    for y in rd(p3):
        if y["nani"] not in NANI: continue
        s = NANI[y["nani"]] + ("-hokan" if y["kubun"] == "不詳補完値" and y["nani"] != "sosu" else "")
        k = (s, y["chiiki"], y["nen"])
        if k not in mine: continue
        n += 1; yon.add(k)
        if mine[k] != y["atai"]: bad.append((k, mine[k], y["atai"], y["hyo"]))
    chk(f"国勢調査の読み直し（照合した {n}行）と数値の表の数値が同じ", bad)
    print(f"国勢調査で読み直しがまだ無い数値の表の行（止めない）：{len(mine) - len(yon)}")
# 別の文脈での読み直し（決まった形のもの。kakunin/<統計>-yomi2.tsv で、列に ban・suji・chiiki・jiten・atai・jotai があるもの）
def onaji(a, b):
    a, b = a.replace(",", "").strip(), b.replace(",", "").strip()
    if a == b: return True
    try: return float(a) == float(b) or "%.15g" % float(a) == "%.15g" % float(b)  # ファイルの中の字に出る2進数の端数は、15桁にそろえて比較する
    except ValueError: return False
def kakikomi(m, y):
    """数値の表が表示の字を数値にしていて、セルの中の字を ran か chu に書いているとき、読み直しの字がそこにあれば同じとする"""
    try: f = "%.15g" % float(y)
    except ValueError: return False
    return any(s and (s in m["ran"] or s in m["chu"]) for s in (y, f))
for t_ in sorted(tid):
    py = f"kakunin/{t_}-yomi2.tsv"
    if not os.path.exists(os.path.join(ROOT, py)): 
        if t_ not in ("kaigo-jokyo", "kokusei"): print(f"{t_}：読み直しがまだ無い（止めない）")
        continue
    ys = rd(py)
    if "ban" not in ys[0]: continue
    mine = {(r["suji"], r["chiiki"], r["jiten"]): r for r in atai if r["_tori"] == t_}
    bad = []; yon = set(); hyoji = []
    for y in ys:
        k = (y["suji"], y["chiiki"], y["jiten"]); m = mine.get(k)
        if m is None: bad.append(("数値の表に無い行", k)); continue
        yon.add(k)
        if m["atai"] == "":
            if y["jotai"] == "数値がある": bad.append((k, "数値の表は空", y["atai"]))
        elif y["jotai"] != "数値がある": bad.append((k, m["atai"], y["atai"], y["jotai"]))
        elif onaji(m["atai"], y["atai"]): pass
        elif kakikomi(m, y["atai"]): hyoji.append(k)
        else: bad.append((k, m["atai"], y["atai"], y["jotai"]))
    chk(f"{t_} の読み直し（{len(ys)}行）と数値の表の数値が同じ", bad)
    print(f"{t_} で読み直しがまだ無い数値の表の行（止めない）：{len(mine) - len(yon)}")
    if hyoji: print(f"{t_} で、数値の表は表示の字、読み直しはセルの中の字だった行（止めない）：{len(hyoji)}")
# 国勢調査の年齢別割合の読み直し（kakunin/kokusei-wariai-yomi2.tsv。決まった形。SCHEMA.md 2.5）。
# kokusei-yomi2.tsv は列の形が違うので、別のファイルにした。読み手は画面に表示される字を書いている
p4 = "kakunin/kokusei-wariai-yomi2.tsv"
wr = {(r["suji"], r["chiiki"], r["jiten"]): r for r in atai if r["_tori"] == "kokusei" and "-wariai" in r["suji"]}
if os.path.exists(os.path.join(ROOT, p4)):
    ys = rd(p4); bad = []; yon = set()
    for y in ys:
        k = (y["suji"], y["chiiki"], y["jiten"]); m = wr.get(k)
        if m is None: bad.append(("数値の表の割合の行に無い", k)); continue
        yon.add(k)
        if y["jotai"] != "数値がある" or y["atai"] != m["atai"]: bad.append((k, m["atai"], y["atai"], y["jotai"]))
    chk(f"国勢調査の年齢別割合の読み直し（{len(ys)}行）と数値の表の数値が同じ（字が同じ）", bad)
    print(f"国勢調査の年齢別割合で読み直しがまだ無い数値の表の行（止めない）：{len(wr) - len(yon)}")
else:
    print(f"国勢調査の年齢別割合：読み直しがまだ無い（止めない）。数値の表の行 {len(wr)}")
# 止めずに出す：数値の表と計算した数値の表で、同じ項目・地域・時点の数値が違う所
d = {(r["suji"], r["chiiki"], r["jiten"]): r["atai"] for r in atai if r["atai"]}
chigai = [((r["suji"], r["chiiki"], r["jiten"]), d[(r["suji"], r["chiiki"], r["jiten"])], r["atai"]) for r in keisan if r["atai"] and d.get((r["suji"], r["chiiki"], r["jiten"]), r["atai"]) != r["atai"]]
print(f"数値の表と計算した数値の表で数値が違う所（止めない）：{len(chigai)}"); [print("   ", c) for c in chigai]
print(f"数値の表で数値が空の行（止めない）：{sum(1 for r in atai if r['jotai'] != '数値がある')}")
# 記述と統計の対応の表（SCHEMA.md 8節）。入力の clone を読まずにできる検査だけ
import json
YD = "taio/yomi-kijutsu-tokei"
RE_KIJUTSU = re.compile(r"^(?:sp:[^/,:\s]+/[1-9][0-9]*|pt:[a-z0-9][a-z0-9-]*/[A-Za-z0-9_.-]+/[1-9][0-9]*|doc:[a-z0-9][a-z0-9-]*/[1-9][0-9]*)$")
ATAMA_NYU = {"sp": "hino-council-search", "pt": "shiga-hino-plans", "doc": "hino-town-docs"}
lk = json.load(open(os.path.join(ROOT, "inputs.lock.json"), encoding="utf-8"))
chk("inputs.lock.json の形（入力ごとに sha と files）", [k for k, v in lk.items() if set(v) != {"sha", "files"} or not re.fullmatch(r"[0-9a-f]{40}", v["sha"]) or not v["files"]] + [k for k in ATAMA_NYU.values() if k not in lk])
tn = rd("teigi/tokei-namae.tsv")
with open(os.path.join(ROOT, "teigi/tokei-namae.tsv"), encoding="utf-8") as f: h_tn = f.readline().rstrip("\n").split("\t")
SHU = ("統計の名前", "項目の名前")
chk("統計の名前の字の表の列と行", ([("列", h_tn)] if h_tn != ["tokei", "namae", "shu", "chu"] else []) + [r for r in tn if r["tokei"] not in tid or not r["namae"] or r["shu"] not in SHU] + sorted({(r["tokei"], r["namae"]) for r in tn if sum(1 for x in tn if (x["tokei"], x["namae"]) == (r["tokei"], r["namae"])) > 1}))
nm_set = {(r["tokei"], r["namae"]) for r in tn}
nm_shu = {(r["tokei"], r["namae"]): r["shu"] for r in tn}
inn = rd(f"{YD}/in.tsv")
with open(os.path.join(ROOT, YD, "in.tsv"), encoding="utf-8") as f: h_in = f.readline().rstrip("\n").split("\t")
chk("読み手に渡した表（in.tsv）の列と番号", ([("列", h_in)] if h_in != ["n", "tokei", "kijutsu", "namae", "inyo", "zengo"] else []) + [r["n"] for i, r in enumerate(inn, 1) if r["n"] != str(i)])
chk("読み手に渡した表（in.tsv）の記述の ID・統計・名前の字", [(r["n"], r["kijutsu"]) for r in inn if not RE_KIJUTSU.match(r["kijutsu"]) or (r["tokei"], r["namae"]) not in nm_set or r["namae"] not in r["inyo"]])
k_in = [(r["kijutsu"], r["tokei"]) for r in inn]
chk("読み手に渡した表（in.tsv）の同じ記述と統計の行が1つ", sorted({k for k in k_in if k_in.count(k) > 1}))
# 2回めの読み取りに渡した表（in-2.tsv）は、in.tsv の n が 164 からの行に列 shu を足した表
IN2_KARA = 164
IN2_RETSU = ["n", "tokei", "kijutsu", "namae", "shu", "inyo", "zengo"]
in2_hoshii = [dict(r, shu=nm_shu.get((r["tokei"], r["namae"]), "")) for r in inn if int(r["n"]) >= IN2_KARA]
if os.path.exists(os.path.join(ROOT, YD, "in-2.tsv")):
    with open(os.path.join(ROOT, YD, "in-2.tsv"), encoding="utf-8") as f: h_in2 = f.readline().rstrip("\n").split("\t")
    in2_ = rd(f"{YD}/in-2.tsv")
    chk("2回めの読み取りに渡した表（in-2.tsv）が、in.tsv の n が 164 からの行に列 shu を足した表と同じ", ([("列", h_in2)] if h_in2 != IN2_RETSU else []) + ([] if [tuple(r.get(c) for c in IN2_RETSU) for r in in2_] == [tuple(r[c] for c in IN2_RETSU) for r in in2_hoshii] else [f"in-2.tsv {len(in2_)} 行、in.tsv の n が 164 からの行 {len(in2_hoshii)}"]))
else:
    chk("2回めの読み取りに渡した表（in-2.tsv）が、in.tsv の n が 164 からの行に列 shu を足した表と同じ", [f"in-2.tsv が無い（in.tsv の n が 164 からの行 {len(in2_hoshii)}）"] if in2_hoshii else [])
# 読み取りの結果のファイル：yomi-a.tsv・yomi-a-<回>.tsv と yomi-b.tsv・yomi-b-<回>.tsv
RE_YOMI = re.compile(r"^yomi-([ab])(?:-([0-9]+))?\.tsv$")
yomi_fn = {"a": [], "b": []}
for fn in os.listdir(os.path.join(ROOT, YD)):
    m = RE_YOMI.match(fn)
    if m: yomi_fn[m.group(1)].append((int(m.group(2) or 1), fn))
yomi_ari = [bool(yomi_fn[k]) for k in ("a", "b")]
hyo_ari = [os.path.exists(os.path.join(ROOT, p)) for p in ("taio/kijutsu-tokei.tsv", "kakunin/kijutsu-tokei-hazure.tsv")]
if not any(yomi_ari) and not any(hyo_ari):
    print(f"記述と統計の対応の表（止めない）：{YD}/yomi-a*.tsv・yomi-b*.tsv がまだ無いので、対応の表の検査を飛ばした（in.tsv {len(inn)} 行）")
else:
    TR = ["kijutsu", "tokei", "namae", "shu", "inyo", "yomi", "nyuryoku", "sha"]
    HR = TR + ["yomi_a", "yomi_b", "riyu_a", "riyu_b", "riyu"]
    bad = [f"{YD}/yomi-{k}*.tsv が無い" for k, x in zip("ab", yomi_ari) if not x] + [f"{p} が無い" for p, x in zip(("taio/kijutsu-tokei.tsv", "kakunin/kijutsu-tokei-hazure.tsv"), hyo_ari) if not x]
    chk("記述と統計の対応の表と、読み取りの結果のファイルがそろっている", bad)
    if all(yomi_ari) and all(hyo_ari):
        def midashi(p):
            with open(os.path.join(ROOT, p), encoding="utf-8") as f: return f.readline().rstrip("\n").split("\t")
        chk("記述と統計の対応の表の列", [] if midashi("taio/kijutsu-tokei.tsv") == TR else [midashi("taio/kijutsu-tokei.tsv")])
        chk("外した行の表の列", [] if midashi("kakunin/kijutsu-tokei-hazure.tsv") == HR else [midashi("kakunin/kijutsu-tokei-hazure.tsv")])
        kt, hz = rd("taio/kijutsu-tokei.tsv"), rd("kakunin/kijutsu-tokei-hazure.tsv")
        for nm, t in (("記述と統計の対応の表", kt), ("外した行の表", hz)):
            chk(f"{nm}の記述の ID の形（sp・pt・doc）", [r["kijutsu"] for r in t if not RE_KIJUTSU.match(r["kijutsu"])])
            chk(f"{nm}の tokei が取り込みの手順の表にある", [(r["kijutsu"], r["tokei"]) for r in t if r["tokei"] not in tid])
            chk(f"{nm}の namae が統計の名前の字の表にある", [(r["kijutsu"], r["tokei"], r["namae"]) for r in t if (r["tokei"], r["namae"]) not in nm_set])
            chk(f"{nm}の shu が統計の名前の字の表の shu と同じ", [(r["kijutsu"], r["tokei"], r["namae"], r["shu"]) for r in t if nm_shu.get((r["tokei"], r["namae"])) != r["shu"]])
            chk(f"{nm}の inyo に namae がある", [(r["kijutsu"], r["tokei"]) for r in t if r["namae"] not in r["inyo"]])
            chk(f"{nm}の入力と sha が inputs.lock.json と同じ", [(r["kijutsu"], r["nyuryoku"], r["sha"]) for r in t if ATAMA_NYU.get(r["kijutsu"].split(":")[0]) != r["nyuryoku"] or lk.get(r["nyuryoku"], {}).get("sha") != r["sha"]])
        chk("記述と統計の対応の表の行は、2回の読み取りが一致", [(r["kijutsu"], r["tokei"]) for r in kt if r["yomi"] != "一致"])
        chk("外した行の表に、外した理由がある", [(r["kijutsu"], r["tokei"]) for r in hz if not r["riyu"]])
        key = [(r["kijutsu"], r["tokei"]) for r in kt + hz]
        chk("同じ記述と統計の行が1つ（対応の表と外した行の表をあわせて）", sorted({k for k in key if key.count(k) > 1}))
        ks = set(key)
        yomi, kasanari = {"a": {}, "b": {}}, []
        for k in ("a", "b"):
            for _, fn in sorted(yomi_fn[k]):
                for y in rd(f"{YD}/{fn}"):
                    if y["n"] in yomi[k]: kasanari.append((fn, y["n"]))
                    yomi[k][y["n"]] = y["kubun"]
        chk("読み取りの結果のファイルの n が重ならない（yomi-a*.tsv どうし、yomi-b*.tsv どうし）", kasanari)
        chk("読み取りの結果の n が in.tsv にある", sorted({(k, n) for k in ("a", "b") for n in yomi[k] if n not in {r["n"] for r in inn}}))
        chk("読み取りの結果の kubun が toriageru・chosa・betsu・fumei のどれか", sorted({(k, n, v) for k in ("a", "b") for n, v in yomi[k].items() if v not in ("toriageru", "chosa", "betsu", "fumei")}))
        sumi = [r for r in inn if r["n"] in yomi["a"] and r["n"] in yomi["b"]]
        chk("in.tsv の、読み取りの済んだ行の全部が、対応の表か外した行の表にある", [(r["n"], r["kijutsu"], r["tokei"]) for r in sumi if (r["kijutsu"], r["tokei"]) not in ks])
        chk("対応の表と外した行の表の行が、in.tsv の読み取りの済んだ行にある", sorted(ks - {(r["kijutsu"], r["tokei"]) for r in sumi}))
        ya, yb = yomi["a"], yomi["b"]
        ban = {(r["kijutsu"], r["tokei"]): r["n"] for r in inn}
        chk("対応の表の行は、yomi-a*.tsv と yomi-b*.tsv の両方で toriageru", [(r["kijutsu"], r["tokei"]) for r in kt if not (ya.get(ban.get((r["kijutsu"], r["tokei"]))) == yb.get(ban.get((r["kijutsu"], r["tokei"]))) == "toriageru")])
        chk("外した行の表の yomi_a・yomi_b が、yomi-a*.tsv・yomi-b*.tsv と同じ", [(r["kijutsu"], r["tokei"]) for r in hz if (r["yomi_a"], r["yomi_b"]) != (ya.get(ban.get((r["kijutsu"], r["tokei"]))), yb.get(ban.get((r["kijutsu"], r["tokei"]))))])
        print(f"記述と統計の対応の表（止めない）：対応の表 {len(kt)} 行、外した行 {len(hz)} 行、in.tsv の読み取りの済んでいない行 {len(inn) - len(sumi)}")
# 数値ごとの対応の表（SCHEMA.md 9節）。入力の clone を読まずにできる検査だけ
SHOGO6 = ["furusato-shogo.tsv", "jinko-dotai-shogo.tsv", "kome-shogo.tsv", "noka-shogo.tsv", "shichomin-keizai-shogo.tsv", "kokusei-keikaku.tsv"]
KA_P, KM_P = "taio/kijutsu-atai.tsv", "kakunin/kijutsu-atai-mada.tsv"
KA_R = ["kijutsu", "ji", "inyo", "toki", "suji", "chiiki", "jiten", "atai", "kekka", "chu", "moto", "nyuryoku", "sha"]
KM_R = ["moto", "kijutsu", "atai_ji", "riyu", "chu"]
# 9.3 の字。「相手が会議録の材料（発言の ID が無い）」は、9.5 の2つの字に代えた
RIYU_93 = ("発言の字が2つ以上の段落にある", "発言の字が会議録に無い", "相手が入力に無いリポジトリ（hino-dashboard）", "照合する相手が無い行", "ページが1つに決まらない",
           "資料とページの字が無い", "ページに文字が無い", "数値の字がページの本文に無い",
           "2回の読み取りが一致しない（どちらかが「無い」「読めない」の行を含む）", "読み取った字が計画ライブラリの値と違う",   # 9.6
           "数値の表の行が1つに決まらない（統計の側の値が無い行を含む）")
RE_PTDOC = re.compile(r"^(?:sp:[^/,:\s]+/[1-9][0-9]*|pt:[a-z0-9][a-z0-9-]*/[A-Za-z0-9_.-]+/[1-9][0-9]*|doc:[a-z0-9][a-z0-9-]*/[1-9][0-9]*)$")
n_ka = n_km = None
if not any(os.path.exists(os.path.join(ROOT, p)) for p in (KA_P, KM_P)):
    print(f"数値ごとの対応の表（止めない）：{KA_P}・{KM_P} がまだ無いので、検査を飛ばした")
else:
    chk("数値ごとの対応の表と、まだ対応にできていない行の表がそろっている", [f"{p} が無い" for p in (KA_P, KM_P) if not os.path.exists(os.path.join(ROOT, p))])
    if all(os.path.exists(os.path.join(ROOT, p)) for p in (KA_P, KM_P)):
        def midashi2(p):
            with open(os.path.join(ROOT, p), encoding="utf-8") as f: return f.readline().rstrip("\n").split("\t")
        chk("数値ごとの対応の表の列", [] if midashi2(KA_P) == KA_R else [midashi2(KA_P)])
        chk("まだ対応にできていない行の表の列", [] if midashi2(KM_P) == KM_R else [midashi2(KM_P)])
        ka, km = rd(KA_P), rd(KM_P)
        n_ka, n_km = len(ka), len(km)
        chk("数値ごとの対応の表の記述の ID の形（sp・pt・doc）", [(r["moto"], r["kijutsu"]) for r in ka if not RE_PTDOC.match(r["kijutsu"])])
        chk("まだ対応にできていない行の表の記述の ID の形（空か sp・pt・doc）", [(r["moto"], r["kijutsu"]) for r in km if r["kijutsu"] and not RE_PTDOC.match(r["kijutsu"])])
        chk("数値ごとの対応の表の suji が項目の表にある", [(r["moto"], r["suji"]) for r in ka if r["suji"] not in kid])
        atai_k = {(r["suji"], r["chiiki"], r["jiten"]): r["atai"] for r in atai}
        chk("数値ごとの対応の表の suji・chiiki・jiten・atai が数値の表の行と同じ", [(r["moto"], r["suji"], r["chiiki"], r["jiten"], r["atai"]) for r in ka if (r["suji"], r["chiiki"], r["jiten"]) not in atai_k or atai_k[(r["suji"], r["chiiki"], r["jiten"])] != r["atai"] or not r["atai"]])
        chk("数値ごとの対応の表の ji が空でない（会議録の発言の行は空でよい）", [(r["moto"], r["kijutsu"]) for r in ka if not r["ji"] and not r["kijutsu"].startswith("sp:")])
        chk("数値ごとの対応の表の会議録の発言の行は inyo が空でない", [(r["moto"], r["kijutsu"]) for r in ka if r["kijutsu"].startswith("sp:") and not r["inyo"]])
        chk("数値ごとの対応の表の ji と inyo が空でない行は、ji が inyo に含まれる", [(r["moto"], r["ji"]) for r in ka if r["ji"] and r["inyo"] and r["ji"] not in r["inyo"]])
        chk("数値ごとの対応の表の入力と sha が inputs.lock.json と同じ", [(r["moto"], r["kijutsu"], r["nyuryoku"], r["sha"]) for r in ka if ATAMA_NYU.get(r["kijutsu"].split(":")[0]) != r["nyuryoku"] or lk.get(r["nyuryoku"], {}).get("sha") != r["sha"]])
        chk("まだ対応にできていない行の表の riyu が SCHEMA.md 9.3・9.5・9.6 の字のどれか", [(r["moto"], r["riyu"]) for r in km if r["riyu"] not in RIYU_93])
        gyo = {f"kakunin/{fn}:{i}" for fn in SHOGO6 for i in range(2, len(rd(f"kakunin/{fn}")) + 2)}
        moto_ = [r["moto"] for r in ka + km]
        chk("moto が照合の結果の6つの表の行を指す", sorted({m for m in moto_ if m not in gyo}))
        chk("moto が重ならない（2つの表をあわせて）", sorted({m for m in moto_ if moto_.count(m) > 1}))
        chk("2つの表の行の合計が、照合の結果の6つの表の行の合計（470）と同じ", [] if len(moto_) == len(gyo) == 470 else [f"2つの表 {len(moto_)} 行、6つの表 {len(gyo)} 行"])
        # 図の中の数値と文字の無いページの数値の、画像の読み取り（SCHEMA.md 9.6）
        GD = "taio/yomi-kijutsu-atai"
        GAZO_RIYU = ("ページに文字が無い", "数値の字がページの本文に無い", "2回の読み取りが一致しない（どちらかが「無い」「読めない」の行を含む）", "読み取った字が計画ライブラリの値と違う")
        GAZO_CHU = "生成AIが画像を2回読んで一致"
        if os.path.exists(os.path.join(ROOT, GD, "in.tsv")):
            with open(os.path.join(ROOT, GD, "in.tsv"), encoding="utf-8") as f: h_g = f.readline().rstrip("\n").split("\t")
            gin = rd(f"{GD}/in.tsv")
            chk("画像の読み手に渡した表（in.tsv）の列と番号", ([("列", h_g)] if h_g != ["n", "kijutsu", "zu", "toki"] else []) + [r["n"] for i, r in enumerate(gin, 1) if r["n"] != str(i)])
            chk("画像の読み手に渡した表（in.tsv）の記述の ID が pt で、zu と toki が空でない", [r["n"] for r in gin if not r["kijutsu"].startswith("pt:") or not RE_PTDOC.match(r["kijutsu"]) or not r["zu"] or not r["toki"]])
            gazo_gyo = [r for r in km if r["riyu"] in GAZO_RIYU] + [r for r in ka if GAZO_CHU in r["chu"]]
            chk("画像の読み手に渡した表（in.tsv）の行の数が、画像を読む対象の行の数と同じ", [] if len(gin) == len(gazo_gyo) else [f"in.tsv {len(gin)} 行、対象の行 {len(gazo_gyo)}"])
            for k in "ab":
                py = f"{GD}/yomi-{k}.tsv"
                if not os.path.exists(os.path.join(ROOT, py)): continue
                with open(os.path.join(ROOT, py), encoding="utf-8") as f: h_y = f.readline().rstrip("\n").split("\t")
                ys = rd(py); ny = [y["n"] for y in ys]
                chk(f"画像の読み取りの結果（yomi-{k}.tsv）の列と n", ([("列", h_y)] if h_y != ["n", "ji", "chu"] else []) + sorted({n for n in ny if ny.count(n) > 1 or n not in {r["n"] for r in gin}}))
            chk("画像を2回読んで入れた行は inyo が空", [r["moto"] for r in ka if GAZO_CHU in r["chu"] and r["inyo"]])
            print(f"画像の読み取り（止めない）：in.tsv {len(gin)} 行、yomi-a.tsv {'ある' if os.path.exists(os.path.join(ROOT, GD, 'yomi-a.tsv')) else 'まだ無い'}、yomi-b.tsv {'ある' if os.path.exists(os.path.join(ROOT, GD, 'yomi-b.tsv')) else 'まだ無い'}、画像を2回読んで対応の表に入れた行 {sum(1 for r in ka if GAZO_CHU in r['chu'])}")
        print(f"数値ごとの対応の表（止めない）：対応の表 {n_ka} 行、まだ対応にできていない行 {n_km} 行（" + "、".join(f"{x} {sum(1 for r in km if r['riyu'] == x)}" for x in RIYU_93 if any(r["riyu"] == x for r in km)) + "）")
if len(sys.argv) > 1:
    bad = []
    for r in shutten:
        p = os.path.join(sys.argv[1], r["file"])
        if not os.path.exists(p): bad.append(("ファイルが無い", r["file"])); continue
        b = open(p, "rb").read()
        if hashlib.sha256(b).hexdigest() != r["sha256"] or str(len(b)) != r["bytes"]: bad.append(("中身が違う", r["file"]))
    chk("取得したファイルがもとの資料の一覧と同じ", bad)
print(f"項目 {len(komoku)}、数値の表の行 {len(atai)}、計算した数値の表の行 {len(keisan)}、もとの資料 {len(shutten)}、取り込みの手順 {len(torikomi)}"
      + (f"、数値ごとの対応の表の行 {n_ka}、まだ対応にできていない行 {n_km}" if n_ka is not None else "") + f"、失敗 {len(ng)}")
sys.exit(1 if ng else 0)
