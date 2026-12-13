# 国勢調査の人口（総数、年齢3区分）を、e-Stat の表から取り出して、値の表と出典の台帳を作る。
# 使い方：python3 -I tools/kokusei.py <取得したファイルのフォルダ> <出力の data フォルダ> <取得した日> [計画ライブラリの data/plans フォルダ] [照合の結果の TSV]
# 取得は tools/kokusei_shutoku.py。表の見出しの字を確認してから値を取る。行は都道府県と市区町村の両方（またはコード）で決め、1行に決まらなければ止める。
# 値は表の欄の字のまま持つ。計算はしない。違う表の同じ欄は照合して、違いを出す（どちらが正しいかは決めない）。
import sys, os, re, csv, json, glob, hashlib, zipfile, unicodedata
from defusedxml import ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shurui

DL, OUT, TORI = sys.argv[1], sys.argv[2], sys.argv[3]
PLANS = sys.argv[4] if len(sys.argv) > 4 else None
SHOGO = sys.argv[5] if len(sys.argv) > 5 else None
E = "https://www.e-stat.go.jp"
JOKEN = "政府統計の総合窓口（e-Stat）利用規約に準拠（政府標準利用規約（第2.0版）に準拠。CC BY 4.0 と互換。https://www.e-stat.go.jp/terms-of-use 。{d} に確認）"
LIST_JIKEI = E + "/stat-search/files?page=1&layout=datalist&toukei=00200521&tstat=000001011777&tclass1val=0&cycle=0&tclass1=000001011778&tclass2val=0"
LIST_SHUYO = E + "/stat-search/files?page=1&layout=datalist&toukei=00200521&tstat=000001049104&tclass1val=0&cycle=0&tclass1=000001049105&tclass2val=0"
# 出典：保存した名前、統計表ID、台帳の名前、一覧のページ、版、一覧のページの公開（更新）日（2026-12-13 に一覧のページで見た字）
SRC = {
    "jikei-01": ("000001085925", "国勢調査 時系列データ 第１表 男女別人口及び人口性比 － 全国，都道府県（大正9年～令和2年）", LIST_JIKEI, "時系列データ（令和2年調査まで）", "2022-03-31"),
    "jikei-05": ("000012993808", "国勢調査 時系列データ 第５表 年齢（3区分）別人口及び年齢別割合 － 全国，都道府県（大正9年～令和2年）", LIST_JIKEI, "時系列データ（令和2年調査まで）", "2022-03-31"),
    "jikei-06-25": ("000001085999", "国勢調査 時系列データ 第６表 年齢（3区分），男女別人口及び年齢別割合 － 都道府県，市区町村（昭和55年～令和2年） 滋賀県", LIST_JIKEI, "時系列データ（令和2年調査まで）", "2022-03-31"),
    "shuyo-2000": ("000012777575", "平成12年国勢調査 都道府県・市区町村別の主な結果", LIST_SHUYO, "各回の主な結果", "2017-01-30"),
    "shuyo-2005": ("000012777574", "平成17年国勢調査 都道府県・市区町村別の主な結果", LIST_SHUYO, "各回の主な結果", "2017-01-30"),
    "shuyo-2010": ("000012777573", "平成22年国勢調査 都道府県・市区町村別の主な結果", LIST_SHUYO, "各回の主な結果", "2017-01-30"),
    "shuyo-2015": ("000031594311", "平成27年国勢調査 都道府県・市区町村別の主な結果", LIST_SHUYO, "各回の主な結果", "2017-06-28"),
    "shuyo-2020": ("000032143614", "令和2年国勢調査 都道府県・市区町村別の主な結果", LIST_SHUYO, "各回の主な結果", "2022-07-22"),
    "shuyo-2025": ("000040507382", "令和7年国勢調査 都道府県・市区町村別の主な結果", LIST_SHUYO, "各回の主な結果", "2026-09-29"),
}
# 調査の時点（10月1日午前零時現在）を、統計局の各回の「国勢調査の概要」のページで確認した年
KIJITSU = {2000, 2005, 2010, 2015, 2020, 2025}
JIKEI_NEN = list(range(1980, 2021, 5))  # 町の時系列（第６表）の範囲
SOSU, U15, U64, O65 = "jinko-kokusei", "jinko-kokusei-15miman", "jinko-kokusei-15-64", "jinko-kokusei-65ijo"
HOKAN = {U15: U15 + "-hokan", U64: U64 + "-hokan", O65: O65 + "-hokan"}
NENREI = [U15, U64, O65]
# 年齢別割合（第６表の「割合 総数」の欄。日野町だけ。2026-12-14 の依頼 irai-008）
WARIAI = {k: k + "-wariai" for k in NENREI}
WARIAI_HOKAN = {k: k + "-wariai-hokan" for k in NENREI}

def stop(m): sys.exit("止めた：" + m)
def s(c): return "" if c is None else unicodedata.normalize("NFKC", str(c)).replace("\n", "").replace(" ", "").replace("　", "")
def gengo(y):
    if y >= 2019: return "令和元年" if y == 2019 else f"令和{y - 2018}年"
    if y >= 1989: return "平成元年" if y == 1989 else f"平成{y - 1988}年"
    if y >= 1926: return "昭和元年" if y == 1926 else f"昭和{y - 1925}年"
    return f"大正{y - 1911}年"
def jiten(y): return gengo(y) + ("10月1日" if y in KIJITSU else "")

# ---- 表を読む（xls は xlrd。xlsx は Strict 形式のものがあり openpyxl で読めないので、zip の中の XML を読む）
def col_no(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0): n = n * 26 + ord(ch) - 64
    return n - 1
def load_xlsx(p):
    z = zipfile.ZipFile(p); ln = lambda e: e.tag.split("}")[-1]
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")):
            parts = []
            for ch in si:
                if ln(ch) == "t": parts.append(ch.text or "")
                elif ln(ch) == "r": parts += [t.text or "" for t in ch if ln(t) == "t"]
            ss.append("".join(parts))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rmap = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    out = []
    for sh in [e for e in wb.iter() if ln(e) == "sheet"]:
        rid = [v for k, v in sh.attrib.items() if k.endswith("}id")][0]
        tgt = rmap[rid].lstrip("/"); tgt = tgt if tgt.startswith("xl/") else "xl/" + tgt
        cells = {}
        for c in ET.fromstring(z.read(tgt)).iter():
            if ln(c) != "c": continue
            ref = c.get("r"); t = c.get("t")
            v = [x for x in c if ln(x) == "v"]; isv = [x for x in c if ln(x) == "is"]
            if t == "s" and v: val = ss[int(v[0].text)]
            elif t == "inlineStr" and isv: val = "".join(x.text or "" for x in isv[0].iter() if ln(x) == "t")
            elif v: val = v[0].text
            else: continue
            if t in (None, "n") and val is not None and re.fullmatch(r"-?\d+", val): val = int(val)
            cells[(int(re.search(r"\d+", ref).group(0)), col_no(ref))] = val
        nr = max([r for r, _ in cells] or [0]); nc = max([c for _, c in cells] or [0]) + 1
        out.append((sh.get("name"), [[cells.get((r, c)) for c in range(nc)] for r in range(1, nr + 1)]))
    return out
def load_xls(p):
    import xlrd
    wb = xlrd.open_workbook(p)
    def cv(c):
        if c.ctype == 2 and float(c.value).is_integer(): return int(c.value)
        return None if c.ctype in (0, 6) else c.value
    return [(sh.name, [[cv(c) for c in sh.row(i)] for i in range(sh.nrows)]) for sh in wb.sheets()]
FILES = {}
def book(name):
    if name not in FILES:
        hit = [f for f in os.listdir(DL) if os.path.splitext(f)[0] == name]
        if len(hit) != 1: stop(f"ファイルが1つに決まらない {name} {hit}")
        p = os.path.join(DL, hit[0])
        FILES[name] = (hit[0], load_xls(p) if p.endswith(".xls") else load_xlsx(p))
    return FILES[name]
def one(lst, what):
    if len(lst) != 1: stop(f"{what} が1つに決まらない（{len(lst)}）")
    return lst[0]
def num(v, what):
    if not isinstance(v, int): stop(f"{what} 数でない {v!r}")
    return v

atai, shutten, kekka = [], [], []   # kekka：表どうしの照合の結果
def join(parts):
    out = ""
    for p in [p for p in parts if p]: out += p if not out else ("" if out.endswith("。") else "。") + p
    return out
def put(suji, chiiki, y, v, sid, basho, inyo, chu="", jotai="数値がある"):
    atai.append(dict(suji=suji, chiiki=chiiki, jiten=jiten(y), nendo=y, atai="" if v is None else str(v), shurui="", jotai=jotai,
                     shiryo="kokusei-" + sid, basho=basho, inyo=inyo, kakunin=TORI, chu=chu))

# ---- 時系列 第１表（全国・都道府県の総数）
fn, sheets = book("jikei-01")
title, rs = one([x for x in sheets if x[0] == "人口"], "第１表のシート「人口」")
if "第１表　男女別人口及び人口性比 － 全国，都道府県（大正9年～令和2年）：人口" not in str(rs[1][0]): stop("第１表 題の字")
hd = one([i for i, r in enumerate(rs) if r and s(r[0]) == "地域"], "第１表 見出しの行")
T1 = {}
for j, c in enumerate(rs[hd]):
    m = re.fullmatch(r"(\d{4})年", s(c))
    if not m: continue
    if s(rs[hd + 1][j]) != "総数": stop(f"第１表 {c} の下が総数でない")
    y = int(m.group(1)); wa = s(rs[hd][j + 1])
    if wa != gengo(y): stop(f"第１表 和暦の字 {y} {wa}")
    for chiiki, key in (("全国", "00000_全国"), ("滋賀県", "25000_滋賀県")):
        i = one([i for i, r in enumerate(rs) if r and s(r[0]) == key], f"第１表 {key} の行")
        T1[(chiiki, y)] = (num(rs[i][j], f"第１表 {key} {y}"), i + 1, j + 1, s(rs[i][0]))
notes1 = [str(r[0]).strip() for r in rs[:hd] if r and re.match(r"\d\)", s(r[0]))]
if not T1: stop("第１表 年の列が無い")

# ---- 時系列 第５表（全国・都道府県の年齢3区分。原数値と不詳補完値）
fn5, sheets = book("jikei-05")
_, rs5 = one(sheets, "第５表のシート")
if "第5表" not in s(rs5[1][0]): stop("第５表 題の字")
h5 = one([i for i, r in enumerate(rs5) if r and s(r[0]) == "年次(西暦)"], "第５表 見出しの行")
want5 = ["総数", "0~14歳", "15~64", "65歳以上"]
if [s(c) for c in rs5[h5 + 1][4:8]] != want5 or s(rs5[h5][3]) != "※": stop(f"第５表 列の見出し {[s(c) for c in rs5[h5+1][4:8]]}")
T5 = {}
for i, r in enumerate(rs5[h5 + 2:], h5 + 3):
    if not r or not re.fullmatch(r"\d{4}年", s(r[0])): continue
    y = int(s(r[0])[:4]); kubun = "補完" if s(r[3]) == "※" else ("原" if s(r[3]) == "" else stop(f"第５表 ※の欄 {r[3]!r}"))
    for chiiki, key in (("全国", "00000_全国"), ("滋賀県", "25000_滋賀県")):
        if s(r[2]) != key: continue
        if (chiiki, y, kubun) in T5: stop(f"第５表 {key} {y} {kubun} が2行")
        if s(r[1]) != gengo(y): stop(f"第５表 和暦 {y}")
        T5[(chiiki, y, kubun)] = ([num(v, f"第５表 {key} {y}") for v in r[4:8]], i, s(r[2]))
notes5 = [str(r[0]).strip() for r in rs5[:h5] if r and re.match(r"(\d\)|※)", s(r[0]))]

# ---- 時系列 第６表 滋賀県（県・市区町村の年齢3区分。各年のシート。平成27年・令和2年は原数値と不詳補完値）
fn6, sheets6 = book("jikei-06-25")
T6, SHEET6, T6W = {}, {}, {}
for name, rs in sheets6:
    m = re.fullmatch(r"(昭和|平成|令和)(\d+)年(_原数値|_不詳補完値)?", name)
    if not m: stop(f"第６表 シートの名前 {name}")
    kubun = "補完" if m.group(3) == "_不詳補完値" else "原"
    t2 = s(rs[1][0])
    if not (t2.startswith("第6表") and f"({m.group(1)}{m.group(2)}年):滋賀県" in t2): stop(f"第６表 題の字 {name} {t2}")
    if m.group(3) and ("【原数値】" if kubun == "原" else "【不詳補完値】") not in t2: stop(f"第６表 題の版の字 {name}")
    h = one([i for i, r in enumerate(rs) if r and s(r[0]) == "年次(西暦)"], f"第６表 {name} 見出し")
    if s(rs[h + 1][4]) != "総数" or [s(c) for c in rs[h + 2][4:8]] != ["総数", "15歳未満", "15~64歳", "65歳以上"]: stop(f"第６表 {name} 列の見出し")
    if s(rs[h][16]) != "割合" or s(rs[h + 1][16]) != "総数" or [s(c) for c in rs[h + 2][16:19]] != ["15歳未満", "15~64歳", "65歳以上"] or [s(c) for c in rs[h + 3][16:19]] != ["(%)"] * 3:
        stop(f"第６表 {name} 割合の列の見出し")
    names = set()
    for i, r in enumerate(rs[h + 3:], h + 4):
        if not r or not re.fullmatch(r"\d{4}年", s(r[0])): continue
        names.add(s(r[3]))
    y = None
    for chiiki, code, nm in (("滋賀県", "25000", "滋賀県"), ("日野町", "25383", "日野町")):
        i = one([i for i, r in enumerate(rs) if len(r) > 3 and s(r[2]) == code and s(r[3]) == nm], f"第６表 {name} {nm}")
        r = rs[i]; y = int(s(r[0])[:4])
        if s(r[1]) != gengo(y): stop(f"第６表 {name} 和暦")
        T6[(chiiki, y, kubun)] = ([num(v, f"第６表 {name} {nm}") for v in r[4:8]], i + 1, name, f"{s(r[2])} {s(r[3])}")
        if chiiki == "日野町":
            w = [str(v) for v in r[16:19]]
            if not all(re.fullmatch(r"\d+(\.\d+)?", x) for x in w): stop(f"第６表 {name} {nm} 割合が数でない {w}")
            T6W[(chiiki, y, kubun)] = (w, i + 1, name, f"{s(r[2])} {s(r[3])}")
    SHEET6[(y, kubun)] = (name, names, [str(r[0]).strip() for r in rs[2:h] if r and s(r[0]) and not s(r[0]).startswith("年次")])
# 各年のシートが当時の市町村の並びか（例：昭和55年に八日市市があり、令和2年に無い）
toji = "八日市市" in SHEET6[(1980, "原")][1] and "八日市市" not in SHEET6[(2020, "原")][1]
print("第６表 昭和55年のシートに八日市市があり、令和2年のシートに無い：", toji)

# ---- 各回の主な結果
def hdr_find(rs, text, rows=range(0, 14)):
    hit = [(i, j) for i in rows if i < len(rs) for j, c in enumerate(rs[i]) if s(c) == s(text)]
    return hit
SH = {}
def shuyo(y):
    name = f"shuyo-{y}"; f, sheets = book(name)
    rs = sheets[0][1]; title = sheets[0][0]
    head = "".join(s(c) for r in rs[:3] for c in r)
    if gengo(y) not in head and gengo(y).replace("年", "") not in head: stop(f"{name} 題に {gengo(y)} が無い")
    if y in (2000, 2005):
        cs = {k: one(hdr_find(rs, t), f"{name} {t}")[1] for k, t in ((SOSU, "人口総数(人)"), (U15, "【年齢】15歳未満人口(人)"), (U64, "【年齢】15～64歳人口(人)"), (O65, "【年齢】65歳以上人口(人)"), ("kumikae", f"{gengo(y-5)}組替人口(人)"))}
        find = lambda code, nm: one([i for i, r in enumerate(rs) if len(r) > 4 and s(r[0]) == code and s(r[4]) == nm], f"{name} {code} {nm}")
        label = lambda r: f"{s(r[0])} {s(r[4])}"
        hokan = False
    elif y in (2010, 2015):
        cs = {k: one(hdr_find(rs, t), f"{name} {t}")[1] for k, t in ((SOSU, "人口総数（人）"), (U15, "【年齢（総数）】15歳未満人口(人)"), (U64, "【年齢（総数）】15～64歳人口(人)"), (O65, "【年齢（総数）】65歳以上人口(人)"), ("kumikae", f"{gengo(y-5)}組替人口（人）"))}
        def find(code, nm):
            pref = {"00000": "全国", "25000": "滋賀県"}.get(code, "滋賀県")
            return one([i for i, r in enumerate(rs) if len(r) > 7 and s(r[1]) == code and s(r[6]) == pref and s(r[7]) == nm], f"{name} {code} {nm}")
        label = lambda r: f"{s(r[1])} {s(r[6])} {s(r[7])}"
        hokan = False
    else:
        r5 = one(hdr_find(rs, "総人口（男女別）"), f"{name} 総人口の見出し"); r5b = one(hdr_find(rs, "年齢別人口（男女「総数」）"), f"{name} 年齢別人口の見出し")
        r7 = one([(i, j) for i, j in hdr_find(rs, "総数") if j == r5[1]], f"{name} 総数の列")
        if [s(rs[r7[0]][r5b[1] + k]) for k in range(3)] != [s(x) for x in ("15歳未満", "15～64歳", "65歳以上")]: stop(f"{name} 年齢の列の見出し")
        mark = [s(rs[r7[0] + 1][r5b[1] + k]) for k in range(3)]
        if mark != ["※", "※", "※"] or "不詳補完" not in s(rs[1][0]): stop(f"{name} 年齢の列が不詳補完値であることを確認できない {mark}")
        kk = one(hdr_find(rs, f"{y-5}年（{gengo(y-5)}）の人口（組替）"), f"{name} 組替の列")
        cs = {SOSU: r5[1], U15: r5b[1], U64: r5b[1] + 1, O65: r5b[1] + 2, "kumikae": kk[1]}
        def find(code, nm):
            p = {"00000": "00_全国"}.get(code, "25_滋賀県")
            return one([i for i, r in enumerate(rs) if len(r) > 1 and s(r[0]) == p and s(r[1]) == f"{code}_{nm}"], f"{name} {code} {nm}")
        label = lambda r: f"{s(r[0])} {s(r[1])}"
        hokan = True
    out = {}
    for chiiki, code in (("全国", "00000"), ("滋賀県", "25000"), ("日野町", "25383")):
        i = find(code, chiiki); r = rs[i]
        out[chiiki] = {k: (num(r[c], f"{name} {chiiki} {k}"), i + 1, c + 1) for k, c in cs.items()}
        out[chiiki]["_label"] = label(r)
    # 日野町という名前の行の数（ほかの県にもある）
    hino = [label(r) for r in rs if any(s(c) in ("日野町", "25383_日野町", "31402_日野町") for c in r[:8])]
    SH[y] = dict(file=f, sheet=title, rows=out, hokan=hokan, hino=hino, chui=str(rs[1][0]).strip() if hokan else "")
for y in (2000, 2005, 2010, 2015, 2020, 2025): shuyo(y)
print("主な結果で日野町という名前の行：", {y: SH[y]["hino"] for y in SH})

# ---- 値の行を作る。表どうしを照合し、違いを kekka に出す
def cmp(what, a, b, where):
    same = a == b
    kekka.append(dict(naiyo=what, a=a, b=b, onaji="同じ" if same else "違う", basho=where))
    return same
NAME = {SOSU: "総数", U15: "15歳未満", U64: "15～64歳", O65: "65歳以上"}
# 総数
for chiiki in ("全国", "滋賀県"):
    for (c, y), (v, i, j, lab) in sorted(T1.items()):
        if c != chiiki: continue
        chu = []
        if y not in KIJITSU: chu.append("調査の期日（月日）はこの表に無く、確認していない")
        for n_ in notes1:
            if gengo(y) in s(n_) and (chiiki == "全国" or chiiki in n_): chu.append("第１表の注 " + n_)
        if (chiiki, y, "原") in T5 and not cmp(f"総数 {chiiki} {y} 第１表と第５表", v, T5[(chiiki, y, "原")][0][0], f"第５表 {T5[(chiiki, y, '原')][1]}行"):
            chu.append(f"第５表（年齢3区分の表）の総数は {T5[(chiiki, y, '原')][0][0]}" + "".join("。第５表の注 " + n_ for n_ in notes5 if gengo(y) in s(n_) and "外国人" in n_))
        if chiiki == "滋賀県" and (chiiki, y, "原") in T6: cmp(f"総数 滋賀県 {y} 第１表と第６表", v, T6[(chiiki, y, "原")][0][0], f"第６表 シート「{T6[(chiiki, y, '原')][2]}」")
        if y in SH:
            if cmp(f"総数 {chiiki} {y} 時系列と主な結果", v, SH[y]["rows"][chiiki][SOSU][0], SH[y]["file"]): chu.append(f"各回の主な結果（kokusei-shuyo-{y}）の人口総数と同じ数")
            else: chu.append(f"各回の主な結果（kokusei-shuyo-{y}）の人口総数は {SH[y]['rows'][chiiki][SOSU][0]}")
        if y + 5 in SH:
            k = SH[y + 5]["rows"][chiiki]["kumikae"][0]
            chu.append(f"{gengo(y+5)}の主な結果の{gengo(y)}組替人口と同じ数" if cmp(f"総数 {chiiki} {y} と次の回の組替人口", v, k, SH[y + 5]["file"]) else f"{gengo(y+5)}の主な結果の{gengo(y)}組替人口は {k}")
        put(SOSU, chiiki, y, v, "jikei-01", f"シート「人口」{i}行 {j}列（{y}年 {gengo(y)} 総数）", f"{lab} …{y}年 総数 {v}", join(chu))
for y in JIKEI_NEN:
    v, i, sh, lab = T6[("日野町", y, "原")][0][0], T6[("日野町", y, "原")][1], T6[("日野町", y, "原")][2], T6[("日野町", y, "原")][3]
    chu = ["第６表の注 " + n_ for n_ in SHEET6[(y, "原")][2] if "総数" in n_] + ["各年のシートは当時の市町村の表（昭和55年のシートに八日市市があり、令和2年のシートに無い）" if toji else ""]
    if y not in KIJITSU: chu.append("調査の期日（月日）はこの表に無く、確認していない")
    if (("日野町", y, "補完")) in T6: cmp(f"総数 日野町 {y} 原数値と不詳補完値のシート", v, T6[("日野町", y, "補完")][0][0], f"第６表 シート「{T6[('日野町', y, '補完')][2]}」")
    if y in SH:
        chu.append(f"各回の主な結果（kokusei-shuyo-{y}）の人口総数と同じ数" if cmp(f"総数 日野町 {y} 時系列と主な結果", v, SH[y]["rows"]["日野町"][SOSU][0], SH[y]["file"]) else f"各回の主な結果（kokusei-shuyo-{y}）の人口総数は {SH[y]['rows']['日野町'][SOSU][0]}")
    if y + 5 in SH:
        k = SH[y + 5]["rows"]["日野町"]["kumikae"][0]
        chu.append(f"{gengo(y+5)}の主な結果の{gengo(y)}組替人口と同じ数" if cmp(f"総数 日野町 {y} と次の回の組替人口", v, k, SH[y + 5]["file"]) else f"{gengo(y+5)}の主な結果の{gengo(y)}組替人口は {k}")
    put(SOSU, "日野町", y, v, "jikei-06-25", f"シート「{sh}」{i}行 5列（人口 総数 総数）", f"{lab} …総数 {v}", join(chu))
for chiiki in ("全国", "滋賀県", "日野町"):
    v, i, j = SH[2025]["rows"][chiiki][SOSU]
    put(SOSU, chiiki, 2025, v, "shuyo-2025", f"シート「{SH[2025]['sheet']}」{i}行 {j}列（総人口（男女別） 総数）", f"{SH[2025]['rows'][chiiki]['_label']} …総数 {v}", "時系列データは令和2年まで。令和7年は各回の主な結果の値")
# 年齢3区分（原数値）
for chiiki in ("全国", "滋賀県", "日野町"):
    for y in JIKEI_NEN:
        if chiiki == "全国":
            vals, i, lab = T5[(chiiki, y, "原")]; sid = "jikei-05"; basho = lambda k: f"シート「da05」{i}行 {6 + k}列（実数 {['0～14歳', '15～64', '65歳以上'][k]}）"
        else:
            vals, i, sh, lab = T6[(chiiki, y, "原")]; sid = "jikei-06-25"; basho = lambda k: f"シート「{sh}」{i}行 {6 + k}列（人口 総数 {['15歳未満', '15～64歳', '65歳以上'][k]}）"
            if chiiki == "滋賀県": cmp(f"年齢3区分 滋賀県 {y} 第５表と第６表", T5[(chiiki, y, "原")][0], vals, "第５表・第６表")
        for k, suji in enumerate(NENREI):
            v = vals[k + 1]; chu = ["原数値（シート「" + T6[("日野町", y, "原")][2] + "」）" if y in (2015, 2020) else "取得した表に、この年の不詳補完値は無い"]
            if y not in KIJITSU: chu.append("調査の期日（月日）はこの表に無く、確認していない")
            if y in SH and not SH[y]["hokan"]:
                chu.append(f"各回の主な結果（kokusei-shuyo-{y}）と同じ数" if cmp(f"{NAME[suji]} {chiiki} {y} 時系列と主な結果", v, SH[y]["rows"][chiiki][suji][0], SH[y]["file"]) else f"各回の主な結果（kokusei-shuyo-{y}）は {SH[y]['rows'][chiiki][suji][0]}")
            put(suji, chiiki, y, v, sid, basho(k), f"{lab} …{NAME[suji]} {v}", join(chu))
    for suji in NENREI:
        put(suji, chiiki, 2025, None, "shuyo-2025", f"シート「{SH[2025]['sheet']}」", "", "取得した表のうち令和7年の年齢別人口は、各回の主な結果の不詳補完値（※の列）だけ。原数値は取得した表に無い", jotai="調べた範囲に見つからない")
# 年齢3区分（不詳補完値）
for chiiki in ("全国", "滋賀県", "日野町"):
    for y in (2015, 2020):
        if chiiki == "全国":
            vals, i, lab = T5[(chiiki, y, "補完")]; sid = "jikei-05"; basho = lambda k: f"シート「da05」{i}行 {6 + k}列（※ 実数 {['0～14歳', '15～64', '65歳以上'][k]}）"
        else:
            vals, i, sh, lab = T6[(chiiki, y, "補完")]; sid = "jikei-06-25"; basho = lambda k: f"シート「{sh}」{i}行 {6 + k}列（人口 総数 {['15歳未満', '15～64歳', '65歳以上'][k]}）"
            if chiiki == "滋賀県": cmp(f"不詳補完値 滋賀県 {y} 第５表と第６表", T5[(chiiki, y, "補完")][0], vals, "第５表・第６表")
        for k, suji in enumerate(NENREI):
            v = vals[k + 1]; chu = ["不詳補完値。" + ("第５表の注 " + one([n_ for n_ in notes5 if n_.startswith("※")], "第５表の※の注") if chiiki == "全国" else "第６表の注 " + one([n_ for n_ in SHEET6[(y, "補完")][2] if "不詳補完" in n_], "第６表の不詳補完の注"))]
            if y in SH and SH[y]["hokan"]:
                chu.append(f"各回の主な結果（kokusei-shuyo-{y}）の※の列と同じ数" if cmp(f"{NAME[suji]}（補完） {chiiki} {y} 時系列と主な結果", v, SH[y]["rows"][chiiki][suji][0], SH[y]["file"]) else f"各回の主な結果（kokusei-shuyo-{y}）の※の列は {SH[y]['rows'][chiiki][suji][0]}")
            put(HOKAN[suji], chiiki, y, v, sid, basho(k), f"{lab} …{NAME[suji]} {v}", join(chu))
    for k, suji in enumerate(NENREI):
        v, i, j = SH[2025]["rows"][chiiki][suji]
        put(HOKAN[suji], chiiki, 2025, v, "shuyo-2025", f"シート「{SH[2025]['sheet']}」{i}行 {j}列（年齢別人口（男女「総数」） {NAME[suji]} ※）", f"{SH[2025]['rows'][chiiki]['_label']} …{NAME[suji]} {v}", "不詳補完値。表の " + SH[2025]["chui"])

# 年齢別割合（日野町。原数値と不詳補完値）。値は、資料の画面に表示される字にする（SCHEMA.md 2.5。2026-12-14 の依頼者の決定）。
# セルに付いている表示の形式を読み、「0.0_ 」なら、ファイルの中の字（シートの XML の <v> の字）を Decimal にして、小数第1位に
# ROUND_HALF_UP で丸めた字にする。ほかの表示の形式のセルがあれば止める。ファイルの中の字は直さずに ran に写す
from decimal import Decimal, ROUND_HALF_UP
HYOJI = "0.0_ "
FMT = {}
def cell_fmt(fname, sheet, row, col):
    """xlsx のセル（row は1から、col は0から）に付いている表示の形式の字。"""
    if fname not in FMT:
        z = zipfile.ZipFile(os.path.join(DL, fname)); ln = lambda e: e.tag.split("}")[-1]
        st = ET.fromstring(z.read("xl/styles.xml"))
        codes = {e.get("numFmtId"): e.get("formatCode") for e in st.iter() if ln(e) == "numFmt"}
        xf = [x.get("numFmtId") for x in one([e for e in st if ln(e) == "cellXfs"], "styles.xml の cellXfs")]
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rmap = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        out = {}
        for sh in [e for e in wb.iter() if ln(e) == "sheet"]:
            rid = [v for k, v in sh.attrib.items() if k.endswith("}id")][0]
            tgt = rmap[rid].lstrip("/"); tgt = tgt if tgt.startswith("xl/") else "xl/" + tgt
            out[sh.get("name")] = {c.get("r"): codes.get(xf[int(c.get("s") or 0)], "組み込みの形式 " + xf[int(c.get("s") or 0)])
                                   for c in ET.fromstring(z.read(tgt)).iter() if ln(c) == "c"}
        FMT[fname] = out
    ref = ""
    n = col + 1
    while n: n, m = divmod(n - 1, 26); ref = chr(65 + m) + ref
    return FMT[fname][sheet].get(f"{ref}{row}")
def hyoji(raw, fmt, what):
    if fmt != HYOJI: stop(f"{what} 表示の形式が「{HYOJI}」でない（{fmt!r}）")
    return str(Decimal(raw).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
for kubun, ys, kmap in (("原", JIKEI_NEN, WARIAI), ("補完", (2015, 2020), WARIAI_HOKAN)):
    for y in ys:
        w, i, sh, lab = T6W[("日野町", y, kubun)]
        notes = SHEET6[(y, kubun)][2]
        for k, suji in enumerate(NENREI):
            raw = w[k]; v = hyoji(raw, cell_fmt(fn6, sh, i, 16 + k), f"第６表 シート「{sh}」{i}行 {17 + k}列")
            if kubun == "原": chu = ["第６表の注 " + one([n_ for n_ in notes if "割合" in n_], f"第６表 {sh} 割合の注")]
            else: chu = ["不詳補完値。第６表の注 " + one([n_ for n_ in notes if "不詳補完" in n_], f"第６表 {sh} 不詳補完の注"), "このシートに割合の算出についての注は無い"]
            if y not in KIJITSU: chu.append("調査の期日（月日）はこの表に無く、確認していない")
            chu.append(f"atai は、セルの表示の形式「{HYOJI}」で画面に表示される字（ファイルの中の字は ran の数）")
            put(kmap[suji], "日野町", y, v, "jikei-06-25", f"シート「{sh}」{i}行 {17 + k}列（割合 総数 {NAME[suji]}）", f"{lab} …割合 総数 {NAME[suji]} {raw}", join(chu))

# ---- 出典の台帳
for name, (sid, nm, page, han, kokai) in SRC.items():
    f, _ = book(name); p = os.path.join(DL, f); b = open(p, "rb").read()
    shutten.append(dict(id="kokusei-" + name, name=nm, hakkou="総務省統計局", page=page, url=f"{E}/stat-search/file-download?statInfId={sid}&fileKind=0",
        file=f, bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), shutoku=TORI, joken=JOKEN.format(d=TORI), han=f"{han}。e-Stat の公開（更新）日 {kokai}"))
# 前からあるファイル（id と sha256 が同じ）は、取得した日と確認した日を残す
pm = os.path.join(OUT, "shutten", "kokusei.tsv"); mae = {}
if os.path.exists(pm):
    for r in csv.DictReader(open(pm, encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE): mae[(r["id"], r["sha256"])] = r
furui = {}
for r in shutten:
    if (r["id"], r["sha256"]) in mae: m = mae[(r["id"], r["sha256"])]; r["shutoku"], r["joken"] = m["shutoku"], m["joken"]; furui[r["id"]] = m["shutoku"]
for r in atai:
    if r["shiryo"] in furui: r["kakunin"] = furui[r["shiryo"]]
shurui.tsukeru(atai, shutten)
for sub, data in (("atai", shurui.atai_retsu(atai)), ("shutten", shutten)):
    os.makedirs(os.path.join(OUT, sub), exist_ok=True)
    with open(os.path.join(OUT, sub, "kokusei.tsv"), "w", encoding="utf-8", newline="") as f:
        for r in data:
            for k, v in r.items():
                if any(ch in str(v) for ch in "\t\n\r"): stop(f"値に区切りの字がある {k} {v!r}")
        w = csv.DictWriter(f, fieldnames=list(data[0].keys()), delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar=None); w.writeheader(); w.writerows(data)
print("値の行", len(atai), "出典の行", len(shutten))
from collections import Counter
print("項目ごとの行", dict(Counter(r["suji"] for r in atai)))
print("状態ごとの行", dict(Counter(r["jotai"] for r in atai)))
ng = [k for k in kekka if k["onaji"] == "違う"]
print(f"表どうしの照合：{len(kekka)}組、同じ {len(kekka) - len(ng)}、違う {len(ng)}")
for k in ng: print("   違う", k)

# ---- 計画ライブラリの値との照合（計画の JSON は読むだけ。国勢調査の字がある表・図・数値の欄だけ）
if PLANS:
    def seireki(lab):
        t = unicodedata.normalize("NFKC", str(lab))
        m = re.search(r"\((\d{4})\)", t)
        if m: return int(m.group(1))
        m = re.match(r"^(T|S|H|R|大正|昭和|平成|令和)(\d+|元)(年)?$", t.replace(" ", ""))
        if not m: return None
        n = 1 if m.group(2) == "元" else int(m.group(2))
        return {"T": 1911, "大正": 1911, "S": 1925, "昭和": 1925, "H": 1988, "平成": 1988, "R": 2018, "令和": 2018}[m.group(1)] + n
    def kind(name):
        t = unicodedata.normalize("NFKC", str(name)).replace("〜", "~").replace("～", "~")
        if "構成比" in t or "割合" in t or "世帯" in t or "推計" in t or "展望" in t: return None
        if re.search(r"0~14|14歳未満|15歳未満", t): return U15
        if re.search(r"15~64", t): return U64
        if re.search(r"65歳以上", t): return O65
        if re.fullmatch(r"(総人口|人口|人口\(人\)|総数|日野町の人口|人口\(国勢調査\)|人口\(年齢不詳を含む\)|総人口の推移\(年齢不詳を含む\))", t): return SOSU
        return None
    mine = {(r["suji"], r["nendo"]): r["atai"] for r in atai if r["chiiki"] == "日野町" and r["atai"]}
    rows, skip = [], Counter()
    for fp in sorted(glob.glob(os.path.join(PLANS, "*.json"))):
        d = json.load(open(fp, encoding="utf-8")); pid = os.path.basename(fp)
        for tab in d.get("tabs", []):
            sub = ""; midashi = ""
            for bi, b in enumerate(tab.get("blocks", [])):
                if b.get("type") == "heading": sub = str(b.get("sub", "")) + str(b.get("text", "")); midashi = str(b.get("text", ""))
                txt = " ".join(str(b.get(k, "")) for k in ("title", "note", "label")) + " " + sub
                if b.get("type") == "kpi_grid": txt += " ".join(str(it.get("label", "")) + str(it.get("asof", "")) for it in b.get("items", []))
                if "国勢調査" not in txt: continue
                if re.search(r"(地域|地区)$", midashi) and b.get("type") in ("table", "chart", "kpi_grid"):
                    skip[f"町の一部の地域の見出しの下の表（{pid}「{midashi}」）"] += 1; continue
                where = f"{pid} {tab.get('id')} ブロック{bi}（{b.get('type')}「{b.get('title', '')}」 {b.get('source', '')}）"
                cand = []  # (項目, 年のラベル, 計画の値, 系列の名前)
                if b.get("type") == "chart" and "xlabels" in b:
                    for ln_ in b.get("lines", []):
                        k = kind(ln_.get("k")) or (SOSU if kind(b.get("title", "")) is None and "人口" in str(b.get("title")) and ln_.get("k") in ("人口", "総人口") else None)
                        for lab, v in zip(b["xlabels"], ln_.get("vals", [])): cand.append((k, lab, v, ln_.get("k")))
                elif b.get("type") == "chart" and "years" in b and b.get("kind") == "bars":
                    for it in b["years"]:
                        if "推計" in str(it.get("sub", "")): skip["推計の欄"] += 1; continue
                        cand.append((SOSU if "人口" in str(b.get("title")) else None, it.get("label"), it.get("v"), b.get("title")))
                elif b.get("type") == "table":
                    head = b.get("head", []); body = b.get("rows", [])
                    if head and seireki(head[1] if len(head) > 1 else "") is not None:  # 年が列
                        for r in body:
                            for lab, v in zip(head[1:], r[1:]): cand.append((kind(r[0]), lab, v, r[0]))
                    else:  # 年が行
                        for r in body:
                            for hname, v in zip(head[1:], r[1:]): cand.append((kind(hname), r[0], v, hname))
                elif b.get("type") == "kpi_grid":
                    for it in b.get("items", []):
                        if "国勢調査" in str(it.get("label", "")) + str(it.get("asof", "")) and kind(re.sub(r"[（(]国勢調査[）)]", "", str(it.get("label", "")))) == SOSU:
                            m = re.search(r"(R|H|令和|平成)(\d+)", unicodedata.normalize("NFKC", str(it.get("asof", ""))))
                            cand.append((SOSU, m.group(0) if m else it.get("asof"), it.get("value"), it.get("label")))
                for k, lab, v, nm in cand:
                    if k is None: skip["項目に当たらない欄"] += 1; continue
                    y = seireki(lab)
                    if y is None or "推計" in str(lab): skip["年が読めない・推計の欄"] += 1; continue
                    if y >= 2025 and "推計" in txt: skip["推計の欄"] += 1; continue
                    m_ = mine.get((k, y))
                    if m_ is None: rows.append(dict(keikaku=where, keiretsu=nm, toshi=lab, keikaku_atai=v, komoku=k, kono_atai="", kekka="照合する相手が無い", chu=b.get("note", ""))); continue
                    same = str(v) == m_
                    alt = ""
                    if not same and k in HOKAN:
                        h = mine.get((HOKAN[k], y))
                        if h is not None and str(v) == h: alt = f"不詳補完値（{HOKAN[k]}）の {h} と同じ"
                    rows.append(dict(keikaku=where, keiretsu=nm, toshi=lab, keikaku_atai=v, komoku=k, kono_atai=m_, kekka="同じ" if same else "違う", chu=(alt + "。" if alt else "") + str(b.get("note", ""))))
    c = Counter(r["kekka"] for r in rows)
    print(f"計画ライブラリとの照合：{len(rows)}欄 {dict(c)}　除いた欄 {dict(skip)}")
    for r in rows:
        if r["kekka"] == "違う": print("   違う", r["keikaku"], r["keiretsu"], r["toshi"], "計画", r["keikaku_atai"], "この表", r["kono_atai"], r["chu"][:120])
    if SHOGO:
        os.makedirs(os.path.dirname(SHOGO), exist_ok=True)
        with open(SHOGO, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
        with open(os.path.splitext(SHOGO)[0] + "-hyo.tsv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(kekka[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(kekka)
