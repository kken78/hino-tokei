# ふるさと納税に関する現況調査結果（総務省）の団体別の表から、値の表と出典の台帳を作る。
# 使い方：python3 -I tools/furusato.py <取得したファイルのフォルダ> <出力のフォルダ> <取得した日> [<読むだけのリポジトリのフォルダ> <材料のフォルダ>]
#   出力：<出力のフォルダ>/data/atai/furusato.tsv、data/shutten/furusato.tsv、kakunin/furusato-han.tsv（令和7年度調査の表との照合）、
#         kakunin/furusato-hyo.tsv（表どうしの照合）、kakunin/furusato-shogo.tsv（既存のリポジトリ・材料との照合）
# 取得は tools/furusato_shutoku.py。表の見出しの字を確認してから値を取る。行は団体コードか、都道府県と市区町村名の両方で決め、1行に決まらなければ止める。
# 値は表の欄の字のまま持つ（数の字は 6節の fmt を参照）。計算はしない。表どうしや既存の値との照合は、違いを出すだけで、どちらが正しいかは決めない。
import sys, os, re, csv, json, glob, hashlib, zipfile, unicodedata, subprocess
from decimal import Decimal
from defusedxml import ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shurui

DL, OUT, TORI = sys.argv[1], sys.argv[2], sys.argv[3]
REPOS = sys.argv[4] if len(sys.argv) > 4 else None
ZAIRYO = sys.argv[5] if len(sys.argv) > 5 else None
S = "https://www.soumu.go.jp"
PAGE_NEW = S + "/main_sosiki/jichi_zeisei/czaisei/czaisei_seido/furusato/archive/"
PAGE_OLD = PAGE_NEW + "other_archives.html"
F = S + "/main_sosiki/jichi_zeisei/czaisei/czaisei_seido/furusato/file/"
M = S + "/main_content/"
JOKEN = "公共データ利用規約（第1.0版）に準拠（総務省ホームページ「当省ホームページについて」の「著作権について」 https://www.soumu.go.jp/menu_kyotsuu/policy/tyosaku.html 。{d} に確認）。加工して利用するときは、出典とは別に加工したことを記載する"
# 出典：保存した名前 → (URL、一覧のページ、リンクの字、調査の名前（ページの見出しの字）、版)
SRC = {
    "ukeire-jikei-r8": (M + "001084990.xlsx", PAGE_NEW, "各自治体のふるさと納税受入額及び受入件数（平成20年度〜令和7年度）", "ふるさと納税に関する現況調査（令和8年度調査）", "令和8年度調査の版。関連資料のページの「令和8年度調査結果（概要）」と同じ節"),
    "ukeire-jikei-r7": (M + "001022819.xlsx", PAGE_OLD, "各自治体のふるさと納税受入額及び受入件数（平成20年度〜令和6年度）", "令和7年度ふるさと納税に関する現況調査について", "令和7年度調査の版。令和8年度調査の版との照合だけに使い、値の表には入れない"),
    "ukeire-r7": (M + "001084989.xlsx", PAGE_NEW, "各自治体の令和7年度受入額等", "ふるさと納税に関する現況調査（令和8年度調査）", "令和8年度調査。令和7年度の決算見込"),
    "ukeire-r6": (M + "001022818.xlsx", PAGE_OLD, "各自治体の令和6年度受入額等", "令和7年度ふるさと納税に関する現況調査について", "令和7年度調査。令和6年度の決算見込"),
    "ukeire-r5": (M + "000972643.xlsx", PAGE_OLD, "各自治体の令和5年度受入額等", "令和6年度ふるさと納税に関する現況調査について", "令和6年度調査。令和5年度の決算見込"),
    "ukeire-r4": (M + "000894504.xlsx", PAGE_OLD, "各自治体の令和4年度受入額等", "令和5年度ふるさと納税に関する現況調査について", "令和5年度調査。令和4年度の決算見込"),
    "ukeire-r3": (F + "results20220729-01.xlsx", PAGE_OLD, "各自治体の令和3年度受入額等", "令和4年度ふるさと納税に関する現況調査について", "令和4年度調査。令和3年度の決算見込"),
    "ukeire-r2": (F + "results20210730-01.xlsx", PAGE_OLD, "各自治体の令和2年度受入額等", "令和3年度ふるさと納税に関する現況調査について", "令和3年度調査。令和2年度の決算見込"),
    "ukeire-r1": (F + "results20200804-01.xlsx", PAGE_OLD, "各自治体の令和元年度受入額等", "令和2年度ふるさと納税に関する現況調査について", "令和2年度調査。令和元年度の決算見込"),
    "ukeire-h30": (F + "results20190802-01.xlsx", PAGE_OLD, "各自治体の平成30年度受入額等", "令和元年度ふるさと納税に関する現況調査について", "令和元年度調査。平成30年度の決算見込"),
    "kojo-r8": (M + "001085012.xlsx", PAGE_NEW, "各自治体の令和8年度課税における住民税控除額等", "ふるさと納税に関する現況調査（令和8年度調査）", "令和8年度調査（令和8年6月1日時点）"),
    "kojo-r7": (M + "001022820.xlsx", PAGE_OLD, "各自治体の令和7年度課税における住民税控除額等", "令和7年度ふるさと納税に関する現況調査について", "令和7年度調査"),
    "kojo-r6": (M + "000960675.xlsx", PAGE_OLD, "各自治体の令和6年度課税における住民税控除額等", "令和6年度ふるさと納税に関する現況調査について", "令和6年度調査"),
    "kojo-r5": (M + "000897134.xlsx", PAGE_OLD, "各自治体の令和5年度課税における住民税控除額等", "令和5年度ふるさと納税に関する現況調査について", "令和5年度調査。同じ節に「※令和5年8月24日差替（訂正箇所）」の PDF がある。取得したのは 2026-12-13 に掲載されていたファイル"),
    "kojo-r4": (F + "results20220729-03.xlsx", PAGE_OLD, "各自治体の令和4年度課税における住民税控除額等", "令和4年度ふるさと納税に関する現況調査について", "令和4年度調査"),
    "kojo-r3": (F + "results20210730-03.xlsx", PAGE_OLD, "各自治体の令和3年度課税における住民税控除額等", "令和3年度ふるさと納税に関する現況調査について", "令和3年度調査"),
    "kojo-r2": (M + "000938818.xlsx", PAGE_OLD, "各自治体の令和2年度課税における住民税控除額等", "令和2年度ふるさと納税に関する現況調査について", "令和2年度調査"),
    "kojo-r1": (F + "results20190802-03.xlsx", PAGE_OLD, "各自治体の令和元年度課税における住民税控除額等", "令和元年度ふるさと納税に関する現況調査について", "令和元年度調査"),
    "kojo-h30": (F + "results20180727_true.xlsx", PAGE_OLD, "各自治体のふるさと納税に係る住民税控除額等", "平成30年度ふるさと納税に関する現況調査（住民税控除額の実績等）について", "平成30年度調査"),
    "kojo-h29": (F + "results20170728_true.xlsx", PAGE_OLD, "各自治体のふるさと納税に係る控除額等", "平成29年度ふるさと納税に関する現況調査（税額控除の実績等）について", "平成29年度調査"),
    "kojo-h28": (F + "results20160802_true.xlsx", PAGE_OLD, "各自治体のふるさと納税に係る控除額等", "平成28年度ふるさと納税に関する現況調査（税額控除の実績等）について", "平成28年度調査"),
    "gaiyo-r8": (M + "001085011.pdf", PAGE_NEW, "令和8年度調査結果（概要）", "ふるさと納税に関する現況調査（令和8年度調査）", "令和8年度調査。値は取らず、注の字だけを使う"),
}
UKEIRE_GAKU, UKEIRE_KENSU = "furusato-ukeire-gaku", "furusato-ukeire-kensu"
HIYO_GOKEI, HIYO_CHOTATSU, HIYO_WARIAI = "furusato-hiyo-gokei", "furusato-hiyo-chotatsu", "furusato-hiyo-wariai"
KOJO_SHI, KOJO_FU, KOJO_NIN, KOJO_KIFU = "furusato-kojo-shichoson", "furusato-kojo-dofuken", "furusato-kojo-ninzu", "furusato-kojo-kifukin"
HINO, KEN, KEN_SHI, KEN_GO, ZEN, KEN_SHUKEI = "日野町", "滋賀県（県分）", "滋賀県（市町村合計）", "滋賀県（合計）", "全国", "滋賀県（県内市町の集計）"

def stop(m): sys.exit("止めた：" + m)
def n(c):  # 見出しを比較するための正規化（値には使わない）
    return "" if c is None else re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(c)))
def one(lst, what):
    if len(lst) != 1: stop(f"{what} が1つに決まらない（{len(lst)}）{str(lst)[:300]}")
    return lst[0]
def seireki(wa):  # 「令和７年度」「令和元（平成31）年度課税」などから西暦の年
    t = n(wa)
    m = re.match(r"(平成|令和)(元|\d+)", t)
    if not m: stop(f"年が読めない {wa}")
    k = 1 if m.group(2) == "元" else int(m.group(2))
    return {"平成": 1988, "令和": 2018}[m.group(1)] + k

# ---- 6. 数の字。xlsx の中の字（<v>）を読む。整数はそのまま。小数は、Excel が数式バーに示すのと同じ15桁の字にする（ファイルの中の字は数値の表の ran に写す）
def fmt(raw):
    if raw is None: return ""
    s = str(raw)
    if re.fullmatch(r"-?\d+", s): return s
    try: d = Decimal(s)
    except Exception: stop(f"数でない {s!r}")
    t = format(float(s), ".15g")
    t = format(Decimal(t), "f")
    if "." in t: t = t.rstrip("0").rstrip(".")
    return t

# ---- 表を読む（zip の中の XML。セルの <v> の字をそのまま持つ）
def col_no(ref):
    k = 0
    for ch in re.match(r"[A-Z]+", ref).group(0): k = k * 26 + ord(ch) - 64
    return k - 1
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
            elif v and v[0].text is not None: val = v[0].text
            else: continue
            cells[(int(re.search(r"\d+", ref).group(0)), col_no(ref))] = (val, t)
        nr = max([r for r, _ in cells] or [0]); nc = max([c for _, c in cells] or [0]) + 1
        rows = [[None] * nc for _ in range(nr)]
        for (r, c), v in cells.items(): rows[r - 1][c] = v
        out.append((sh.get("name"), rows))
    return out
def txt(c): return None if c is None else c[0]
def isnum(c): return c is not None and c[1] in (None, "n") and re.fullmatch(r"-?\d+(\.\d+)?([eE][-+]?\d+)?", c[0] or "") is not None
FILES = {}
def book(name):
    if name not in FILES:
        p = os.path.join(DL, name + ".xlsx")
        if not os.path.exists(p): stop(f"ファイルが無い {p}")
        FILES[name] = load_xlsx(p)
    return FILES[name]
def cell(rows, i, j): return rows[i][j] if i < len(rows) and j < len(rows[i]) else None

atai, kekka_han, kekka_hyo, shogo = [], [], [], []
def put(suji, chiiki, jiten, nendo, c, sid, basho, inyo, chu=""):
    if c is None or txt(c) in (None, ""):
        jotai, v = "欄が空", ""
    elif isnum(c):
        jotai, v = "数値がある", fmt(txt(c))
        if v != txt(c): chu = join([chu, "atai は、ファイルの中の字（ran の数）を Excel が数式バーに示す15桁の字にしたもの"])
    else:
        jotai, v = "数値を示さない説明がある", ""
        inyo += f" 欄の字「{txt(c)}」"
    sp = lambda x: re.sub(r"[\t\r\n]+", " ", x)  # 資料の字の中の改行は空白1つにして持つ
    basho, inyo, chu = sp(basho), sp(inyo), sp(chu)
    atai.append(dict(suji=suji, chiiki=chiiki, jiten=jiten, nendo=nendo, atai=v, shurui="", jotai=jotai,
                     shiryo="furusato-" + sid, basho=basho, inyo=inyo, kakunin=TORI, chu=chu))
def join(parts): return "。".join(p.rstrip("。") for p in parts if p)

# ---- 1. 概要の PDF から注の字（値は取らない）
gtxt = subprocess.run(["pdftotext", "-layout", os.path.join(DL, "gaiyo-r8.pdf"), "-"], capture_output=True, text=True, check=True).stdout
def gline(pat):
    hit = [re.sub(r"\s+", " ", l).strip() for l in gtxt.splitlines() if re.search(pat, l)]
    return one(hit, f"概要の字 {pat}")
G_UKEIRE = gline(r"受入額及び受入件数については、地方団体が個人から受領した寄附金を計上")
G_GIEN = gline(r"東北地方太平洋沖地震に係る義援金等")
G_KOJO = gline(r"控除適用者数は市町村民税における計数")
G_KOJO_NEN = gline(r"各年度の計数は、前年中")

# ---- 2. 受入額・受入件数の時系列の表
def jikei(name):
    sheets = book(name)
    _, rs = one([s for s in sheets if s[0] == "各団体一覧"], f"{name} のシート「各団体一覧」")
    if not any(n(txt(c)) == n("（単位：千円、件）") for r in rs[:3] for c in r if c): stop(f"{name} 単位の字")
    hd = one([i for i, r in enumerate(rs) if r and n(txt(r[0])) == "団体名"], f"{name} 見出しの行")
    kr = one([i for i in range(hd + 1, hd + 4) if n(txt(cell(rs, i, 2))) == "金額"], f"{name} 金額・件数の行")
    years = {}
    for j, c in enumerate(rs[hd]):
        t = txt(c)
        if t and re.fullmatch(r"(平成|令和)(元|[0-9０-９]+)年度", n(t)):
            if n(txt(cell(rs, kr, j))) != "金額" or n(txt(cell(rs, kr, j + 1))) != "件数": stop(f"{name} {t} の下が金額・件数でない")
            years[t] = j
    def row(pred, what): return one([i for i, r in enumerate(rs) if pred([n(txt(x)) for x in r[:2]] + ["", ""])], f"{name} {what}")
    hino = row(lambda r: r[0] == "滋賀県" and r[1] == "日野町", "滋賀県 日野町の行")
    hinos = [f"{txt(r[0])} {txt(r[1])}" for r in rs if len(r) > 1 and n(txt(r[1])) == "日野町"]
    ken = row(lambda r: r[0] == "滋賀県" and r[1] == "", "滋賀県（県）の行")
    last = ken
    while n(txt(cell(rs, last + 1, 0))) == "滋賀県": last += 1
    if n(txt(cell(rs, last + 1, 0))) != "市町村合計" or n(txt(cell(rs, last + 2, 0))) != "合計": stop(f"{name} 滋賀県の市町村合計・合計の行")
    zen = row(lambda r: r[0] == "全国合計", "全国合計の行")
    rows = {HINO: (hino, "滋賀県 日野町"), KEN: (ken, "滋賀県"), KEN_SHI: (last + 1, "滋賀県の次の 市町村合計"), KEN_GO: (last + 2, "滋賀県の次の 合計"), ZEN: (zen, "全国合計")}
    return dict(rs=rs, years=years, rows=rows, hinos=hinos, nmachi=last - ken)
J = jikei("ukeire-jikei-r8"); J7 = jikei("ukeire-jikei-r7")
print("時系列の表で日野町という名前の行：", J["hinos"], "滋賀県の市町の行の数：", J["nmachi"])
CHU_J = {
    HINO: "",
    KEN: "表の「滋賀県」の行（市町村名の欄が空の行）。県が受け入れた分。県内市町の分を含まない",
    KEN_SHI: "表の、滋賀県の市町の行のすぐ下の「市町村合計」の行。滋賀県の県分を含まない",
    KEN_GO: "表の、滋賀県の「市町村合計」のすぐ下の「合計」の行",
    ZEN: "表の「全国合計」の行。都道府県分と市区町村分の合計",
}
for chiiki, (i, lab) in J["rows"].items():
    for yt, j in J["years"].items():
        y = seireki(yt)
        if y < 2008: continue
        for suji, jj, tani in ((UKEIRE_GAKU, j, "金額"), (UKEIRE_KENSU, j + 1, "件数")):
            c = cell(J["rs"], i, jj)
            ch = [CHU_J[chiiki], "単位は千円（表の字「（単位：千円、件）」）" if suji == UKEIRE_GAKU else "単位は件",
                  "表の表示の形式は「#,##0」で、画面では千円未満を四捨五入した字になる" if suji == UKEIRE_GAKU else "",
                  "概要の注 " + G_UKEIRE, "概要の注 " + G_GIEN]
            # 令和7年度調査の表と照合する
            if yt in J7["years"]:
                c7 = cell(J7["rs"], J7["rows"][chiiki][0], J7["years"][yt] + (0 if suji == UKEIRE_GAKU else 1))
                same = fmt(txt(c7)) == fmt(txt(c))
                kekka_han.append(dict(komoku=suji, chiiki=chiiki, jiten=yt, r8=fmt(txt(c)), r7=fmt(txt(c7)), kekka="同じ" if same else "違う"))
                if not same: ch.append(f"令和7年度調査の表（furusato-ukeire-jikei-r7）では {fmt(txt(c7))}")
            put(suji, chiiki, yt, y, c, "ukeire-jikei-r8", f"シート「各団体一覧」{i + 1}行 {jj + 1}列（{yt} {tani}）", f"{lab} …{yt} {tani} {txt(c)}", join(ch))

# ---- 3. 各年度の受入額等（募集に要した費用）
def ukeire(name):
    sheets = book(name)
    hdr = lambda rs: any(c and re.fullmatch(r"返礼品(等)?の調達に係る費用", n(txt(c))) for r in rs[:30] for c in r)
    sh, rs = one([s for s in sheets if any(r and n(txt(r[0])) == "253839" for r in s[1]) and hdr(s[1])], f"{name} 日野町の行と費用の見出しがあるシート")
    hr = one(sorted({i for i, r in enumerate(rs[:30]) for c in r if c and re.fullmatch(r"返礼品(等)?の調達に係る費用", n(txt(c)))}), f"{name} 費用の見出しの行")
    j0 = min(j for j, c in enumerate(rs[hr]) if c and re.fullmatch(r"返礼品(等)?の調達に係る費用", n(txt(c))))
    if n(txt(cell(rs, hr, j0 + 6))) != "合計": stop(f"{name} 費用の合計の列")
    grp = [txt(cell(rs, i, j0)) for i in range(hr) if txt(cell(rs, i, j0)) and "費用" in txt(cell(rs, i, j0))]
    if not grp or any("予算" in g for g in grp): stop(f"{name} 費用の列の上の見出し {grp}")
    wk = one([(i, j) for i in range(hr) for j, c in enumerate(rs[i]) if c and re.search(r"受入額(\(A\))?に占める(費用の割合)?$", n(txt(c)))], f"{name} 割合の見出し")
    if n(txt(cell(rs, hr, wk[1] + 6))) != "合計": stop(f"{name} 割合の合計の列")
    a = one([j for j, c in enumerate(rs[hr]) if c and txt(c).strip().startswith("①") and "受け入れた" in n(txt(c))], f"{name} ①の列")
    yt = re.search(r"(平成|令和)(元|[0-9０-９]+)年度", txt(rs[hr][a])).group(0)
    ken_r = one([i for i, r in enumerate(rs) if r and n(txt(r[0])) == "250007" and n(txt(cell(rs, i, 1))) == "滋賀県"], f"{name} 滋賀県の行")
    hino_r = one([i for i, r in enumerate(rs) if r and n(txt(r[0])) == "253839" and n(txt(cell(rs, i, 1))) == "滋賀県" and n(txt(cell(rs, i, 2))) == "日野町"], f"{name} 日野町の行")
    if txt(cell(rs, ken_r, 2)) not in (None, "0"): stop(f"{name} 滋賀県の行の市区町村の欄 {txt(cell(rs, ken_r, 2))}")
    notes = [txt(r[0]).strip() for r in rs[:12] if r and txt(r[0]) and txt(r[0]).strip().startswith("・")]
    unit = [txt(r[0]).strip() for r in rs[:12] if r and txt(r[0]) and "単位" in txt(r[0])]
    return dict(sh=sh, rs=rs, hr=hr, j0=j0, grp=grp, wk=wk[1], wkt=txt(cell(rs, wk[0], wk[1])), a=a, yt=yt, rows={KEN: ken_r, HINO: hino_r}, notes=notes, unit=unit)
for name in ("ukeire-h30", "ukeire-r1", "ukeire-r2", "ukeire-r3", "ukeire-r4", "ukeire-r5", "ukeire-r6", "ukeire-r7"):
    U = ukeire(name); rs = U["rs"]; y = seireki(U["yt"])
    kessan = [x for x in U["notes"] if "決算見込" in x]
    hiyo_notes = [x for x in rs[:12] for x in [txt(x[0]) if x and txt(x[0]) else ""] if "指定制度施行" in x]
    for chiiki, i in U["rows"].items():
        lab = f"{txt(rs[i][0])} {txt(cell(rs, i, 1))} {txt(cell(rs, i, 2)) or ''}".strip()
        base = [("日野町の行（団体コード 253839）" if chiiki == HINO else "表の「滋賀県」の行（団体コード 250007）。県が受け入れた分"),
                "表の上の注 " + kessan[0] if kessan else "", ("表の上の注 " + U["unit"][0]) if U["unit"] else "この表に単位の注は無い。円としたが、円であることを確認したのは受入の金額の欄だけ（時系列の表の千円の値と照合した。kakunin/furusato-hyo.tsv）"] + ["表の上の注 " + h.strip() for h in hiyo_notes]
        for suji, j, nm in ((HIYO_CHOTATSU, U["j0"], txt(rs[U["hr"]][U["j0"]])), (HIYO_GOKEI, U["j0"] + 6, "合計")):
            c = cell(rs, i, j)
            put(suji, chiiki, U["yt"], y, c, name, f"シート「{U['sh']}」{i + 1}行 {j + 1}列（{nm}）", f"{lab} …{nm} {txt(c) if c else ''}",
                join(base + [f"列の見出し「{n(U['grp'][-1])}」の下の「{n(nm)}」"]))
        c = cell(rs, i, U["wk"] + 6)
        put(HIYO_WARIAI, chiiki, U["yt"], y, c, name, f"シート「{U['sh']}」{i + 1}行 {U['wk'] + 7}列（合計）", f"{lab} …割合 合計 {txt(c) if c else ''}",
            join(base + [f"列の見出し「{n(U['wkt'])}」の下の「合計」。1を100％とする割合の字"]))
        # 時系列の表と、この表の①の件数・金額を照合する（時系列は千円、この表は円）
        jc = {UKEIRE_GAKU: None, UKEIRE_KENSU: None}
        jyt = [t for t in J["years"] if seireki(t) == y]
        if jyt:
            jj = J["years"][jyt[0]]; ji = J["rows"][chiiki][0]
            k1, g1 = cell(rs, i, U["a"]), cell(rs, i, U["a"] + 1)
            k2, g2 = cell(J["rs"], ji, jj + 1), cell(J["rs"], ji, jj)
            d = Decimal(txt(g1)) - Decimal(fmt(txt(g2))) * 1000
            kekka_hyo.append(dict(chiiki=chiiki, jiten=U["yt"], naiyo="件数", kono_hyo=txt(k1), jikei=txt(k2), kekka="同じ" if txt(k1) == txt(k2) else "違う", chu=name))
            kekka_hyo.append(dict(chiiki=chiiki, jiten=U["yt"], naiyo="金額（この表は円、時系列は千円）", kono_hyo=txt(g1), jikei=fmt(txt(g2)),
                                  kekka="同じ" if d == 0 else ("千円未満の違い" if abs(d) < 1000 else "違う"), chu=f"{name}。差（円）{d}"))

# ---- 4. 各年度課税における住民税控除額等
def kojo(name):
    sheets = book(name); sh, rs = sheets[0]
    tl = one([txt(c) for r in rs[:4] for c in r if c and re.search(r"年度課税におけるふるさと納税に係る寄附金税額控除の適用状況", n(txt(c)))], f"{name} 題")
    jt = re.match(r"\s*(.+?年度課税)における", tl).group(1)
    hx = one([(i, j) for i in range(25) for j, c in enumerate(rs[i] if i < len(rs) else []) if c and n(txt(c)) in (n("ふるさと納税に係る寄附金税額控除"), n("ふるさと納税に係る寄附金控除額（推計を含む。）"))], f"{name} ふるさと納税に係る寄附金税額控除の見出し")
    X = hx[1]
    sr = one([i for i in range(hx[0], hx[0] + 4) if n(txt(cell(rs, i, X))) == "市町村民税" and n(txt(cell(rs, i, X + 3))) == "道府県民税"], f"{name} 市町村民税・道府県民税の見出し")
    lr = one([i for i in range(sr, sr + 4) if n(txt(cell(rs, i, X))) == "人数(人)" and n(txt(cell(rs, i, X + 1))) == "寄附金額(円)" and n(txt(cell(rs, i, X + 2))).startswith("控除額(円)")], f"{name} 人数・寄附金額・控除額の見出し")
    kh = [txt(cell(rs, lr, X + 2)), txt(cell(rs, lr, X + 5))]
    if n(txt(cell(rs, lr, X + 3))) != "人数(人)" or not n(kh[1]).startswith("控除額(円)"): stop(f"{name} 道府県民税の列")
    pc = one([j for j in range(4) if any(n(txt(cell(rs, i, j))) == "都道府県" for i in range(hx[0] - 1, hx[0] + 3))], f"{name} 都道府県の列")
    hino = one([i for i, r in enumerate(rs) if n(txt(cell(rs, i, pc))) == "滋賀県" and n(txt(cell(rs, i, pc + 1))) == "日野町"], f"{name} 滋賀県 日野町の行")
    hinos = [f"{txt(cell(rs, i, pc))} {txt(cell(rs, i, pc + 1))}" for i in range(len(rs)) if n(txt(cell(rs, i, pc + 1))) == "日野町"]
    sk = [i for i in range(len(rs)) if any(n(txt(cell(rs, i, j))) == "滋賀県集計" for j in range(pc + 1))]
    if sk: ken = one(sk, f"{name} 滋賀県集計の行"); kenlab = n(txt(one([c for c in rs[ken][:pc + 1] if c and n(txt(c)) == "滋賀県集計"], "集計の字")))
    else:
        sh_rows = [i for i in range(len(rs)) if n(txt(cell(rs, i, pc))) == "滋賀県"]
        ken = max(sh_rows) + 1
        if n(txt(cell(rs, ken, pc))) != "合計" or n(txt(cell(rs, ken + 1, pc))) != "京都府": stop(f"{name} 滋賀県の合計の行")
        kenlab = "滋賀県の市町の行のすぐ下の「合計」"
    zen = one([i for i in range(len(rs)) if any(n(txt(cell(rs, i, j))) in ("総計", "全国合計") for j in range(pc + 2))], f"{name} 総計の行")
    zenlab = one([n(txt(c)) for c in rs[zen][:pc + 2] if c and n(txt(c)) in ("総計", "全国合計")], "総計の字")
    nmachi = len([i for i in range(len(rs)) if n(txt(cell(rs, i, pc))) == "滋賀県" and txt(cell(rs, i, pc + 1))])
    notes = [txt(r[j]).strip() for r in rs[:12] for j in range(2) if j < len(r) and r[j] and txt(r[j]) and "(5)" in n(txt(r[j]))]
    return dict(sh=sh, rs=rs, jt=jt, X=X, kh=kh, pc=pc, rows={HINO: (hino, "滋賀県 日野町"), KEN_SHUKEI: (ken, kenlab), ZEN: (zen, zenlab)}, hinos=hinos, nmachi=nmachi, notes=notes, hx=txt(cell(rs, hx[0], X)))
for name in ("kojo-h28", "kojo-h29", "kojo-h30", "kojo-r1", "kojo-r2", "kojo-r3", "kojo-r4", "kojo-r5", "kojo-r6", "kojo-r7", "kojo-r8"):
    K = kojo(name); rs = K["rs"]; X = K["X"]; y = seireki(K["jt"])
    print(name, K["jt"], "列", X + 1, "日野町という名前の行", K["hinos"], "滋賀県の市町の行", K["nmachi"], "集計", K["rows"][KEN_SHUKEI][1], K["rows"][ZEN][1])
    for chiiki, (i, lab) in K["rows"].items():
        rlab = " ".join(n(txt(c)) for c in rs[i][:K["pc"] + 2] if c and txt(c))
        base = [{HINO: "日野町の行。日野町の住民（課税の時点で日野町に住所がある人）に係る数",
                 KEN_SHUKEI: f"表の「{lab}」の行。滋賀県内の市町の行を合わせた数（表の中で集計された値）",
                 ZEN: f"表の「{lab}」の行。全国の市区町村の行を合わせた数（表の中で集計された値）"}[chiiki],
                f"見出し「{n(K['hx'])}」の下の欄", "表の上の注 " + K["notes"][0] if K["notes"] else "", "概要の注 " + G_KOJO_NEN]
        for suji, j, nm in ((KOJO_NIN, X, "市町村民税 人数（人）"), (KOJO_KIFU, X + 1, "市町村民税 寄附金額（円）"),
                            (KOJO_SHI, X + 2, "市町村民税 " + n(K["kh"][0])), (KOJO_FU, X + 5, "道府県民税 " + n(K["kh"][1]))):
            c = cell(rs, i, j)
            ex = []
            if suji == KOJO_NIN: ex.append("概要の注 " + G_KOJO)
            if suji == KOJO_FU and chiiki == HINO: ex.append("日野町の住民に係る道府県民税（滋賀県の県民税）の控除額。日野町の減収ではない")
            put(suji, chiiki, K["jt"], y, c, name, f"シート「{K['sh']}」{i + 1}行 {j + 1}列（{nm}）", f"{rlab} …{nm} {txt(c) if c else ''}", join(base + ex))

# ---- 5. 出典の台帳
shutten = []
for name, (url, page, dai, chosa, han) in SRC.items():
    p = os.path.join(DL, name + os.path.splitext(url)[1]); b = open(p, "rb").read()
    shutten.append(dict(id="furusato-" + name, name=f"ふるさと納税に関する現況調査結果 {dai}（{chosa}）", hakkou="総務省", page=page, url=url,
                        file=os.path.basename(p), bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), shutoku=TORI, joken=JOKEN.format(d=TORI), han=han))
pm = os.path.join(OUT, "data", "shutten", "furusato.tsv"); mae = {}
if os.path.exists(pm):
    for r in csv.DictReader(open(pm, encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE): mae[(r["id"], r["sha256"])] = r
furui = {}
for r in shutten:
    if (r["id"], r["sha256"]) in mae: m = mae[(r["id"], r["sha256"])]; r["shutoku"], r["joken"] = m["shutoku"], m["joken"]; furui[r["id"]] = m["shutoku"]
for r in atai:
    if r["shiryo"] in furui: r["kakunin"] = furui[r["shiryo"]]
def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for r in data:
        for k, v in r.items():
            if any(ch in str(v) for ch in "\t\n\r"): stop(f"値に区切りの字がある {k} {v!r}")
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0].keys()), delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar=None); w.writeheader(); w.writerows(data)
shurui.tsukeru(atai, shutten)
write(os.path.join(OUT, "data", "atai", "furusato.tsv"), shurui.atai_retsu(atai))
write(os.path.join(OUT, "data", "shutten", "furusato.tsv"), shutten)
write(os.path.join(OUT, "kakunin", "furusato-han.tsv"), kekka_han)
write(os.path.join(OUT, "kakunin", "furusato-hyo.tsv"), kekka_hyo)
from collections import Counter
print("値の行", len(atai), "出典の行", len(shutten))
print("項目ごとの行", dict(Counter(r["suji"] for r in atai)))
print("状態ごとの行", dict(Counter(r["jotai"] for r in atai)))
print("令和7年度調査の表との照合", dict(Counter(k["kekka"] for k in kekka_han)))
for k in kekka_han:
    if k["kekka"] != "同じ": print("   違う", k)
print("時系列の表と各年度の表の照合", dict(Counter(k["kekka"] for k in kekka_hyo)))
for k in kekka_hyo:
    if k["kekka"] != "同じ": print("  ", k)

# ---- 7. 既存のリポジトリ・材料との照合（読むだけ）
if REPOS:
    mine = {(r["suji"], r["chiiki"], r["nendo"]): r for r in atai if r["atai"]}
    def kangxi(s): return "".join(unicodedata.normalize("NFKC", ch) if 0x2F00 <= ord(ch) <= 0x2FDF or 0x2E80 <= ord(ch) <= 0x2EFF else ch for ch in s)
    def add(moto, basho, ji, toshi, nendo, aite, aite_tani, suji, kijun, chu=""):
        r = mine.get((suji, HINO, nendo))
        kono = r["atai"] if r else ""
        tani = {UKEIRE_GAKU: "千円", UKEIRE_KENSU: "件", HIYO_CHOTATSU: "円", HIYO_GOKEI: "円", KOJO_KIFU: "円", KOJO_SHI: "円"}[suji]
        if not r: kk = "照合する相手が無い"
        else:
            a = Decimal(str(aite)) * {"円": 1, "千円": 1000, "件": 1, "人": 1}[aite_tani]
            b = Decimal(kono) * {"円": 1, "千円": 1000, "件": 1}[tani]
            kk = "同じ" if a == b else ("千円未満の違い" if aite_tani == "千円" and abs(a - b) < 1000 else "違う")
            if kk != "同じ" and tani in ("円", "千円") and aite_tani in ("円", "千円"): chu = join([chu, f"差（円）{a - b}"])
        shogo.append(dict(moto=moto, basho=basho, ji=ji, toshi=toshi, aite_atai=aite, aite_tani=aite_tani, komoku=suji, kono_jiten=r["jiten"] if r else "", kono_atai=kono, kono_tani=tani, kekka=kk, kijun=kijun, chu=chu))
    # 7.1 町の公開資料の総合戦略の検証の KPI（第2期）
    p = os.path.join(REPOS, "hino-town-docs", "data", "struct", "senryaku-kpi.tsv")
    for r in csv.DictReader(open(p, encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["shu"] != "nendo" or r["shihyo"] not in ("ふるさと応援寄附の寄附者数", "ふるさと応援寄附の返礼品額"): continue
        t = n(r["nendo"])
        if not re.fullmatch(r"令和\d+年度", t): continue
        y = seireki(t)
        if (r["doc"], t) != (f"hyoka-r{y - 2018}-senryaku-kensho", t): continue  # その年度の検証の資料の行だけ（翌年度の資料の再掲を除く）
        v = r["jisseki"].replace(",", "")
        if r["shihyo"] == "ふるさと応援寄附の寄附者数":
            add("hino-town-docs:data/struct/senryaku-kpi.tsv", f"{r['doc']} p.{r['page']} 行 shu=nendo", r["shihyo"], r["nendo"], y, v, "人", UKEIRE_KENSU, "基準が違う数（寄附者の人数と、受け入れた寄附の件数）")
        else:
            add("hino-town-docs:data/struct/senryaku-kpi.tsv", f"{r['doc']} p.{r['page']} 行 shu=nendo", r["shihyo"], r["nendo"], y, v, "千円", HIYO_CHOTATSU, "基準が違うかもしれない数（町の KPI の「返礼品額」と、調査の「返礼品（等）の調達に係る費用」。定義は確認していない）")
    for r in csv.DictReader(open(p, encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["shu"] == "kijun" and r["shihyo"] in ("ふるさと応援寄附の寄附者数", "ふるさと応援寄附の返礼品額") and r["doc"] == "hyoka-r3-senryaku-kensho":
            v = re.sub(r"[^\d]", "", r["jisseki"])
            add("hino-town-docs:data/struct/senryaku-kpi.tsv", f"{r['doc']} p.{r['page']} 行 shu=kijun", r["shihyo"], r["nendo"], 2020, v, "人" if "者数" in r["shihyo"] else "千円",
                UKEIRE_KENSU if "者数" in r["shihyo"] else HIYO_CHOTATSU, "基準が違う数（寄附者の人数と、受け入れた寄附の件数）" if "者数" in r["shihyo"] else "基準が違うかもしれない数（定義は確認していない）")
    # 7.2 計画ライブラリの第2期総合戦略の目標（基準値）
    d = json.load(open(os.path.join(REPOS, "shiga-hino-plans", "data", "plans", "senryaku2.json"), encoding="utf-8"))
    for ti, tab in enumerate(d.get("tabs", [])):
        for bi, b in enumerate(tab.get("blocks", [])):
            if b.get("type") != "targets": continue
            for it in b.get("items", []):
                lab = kangxi(str(it.get("label", "")))
                if lab not in ("ふるさと応援寄附の寄附者数", "ふるさと応援寄附の返礼品額"): continue
                base = it["base"]; y = seireki(base["asof"].replace("R", "令和"))
                add("shiga-hino-plans:data/plans/senryaku2.json", f"tabs[{ti}] blocks[{bi}] targets（{b.get('source')}） base", lab, base["asof"], y, base["v"], kangxi(it["unit"]),
                    UKEIRE_KENSU if "者数" in lab else HIYO_CHOTATSU, "基準が違う数（寄附者の人数と、受け入れた寄附の件数）" if "者数" in lab else "基準が違うかもしれない数（定義は確認していない）")
    # 7.3 町の公開資料の文字（構造化されていない）。字がその行にあることを確認してから照合する
    def text_line(rel, pat):
        p = os.path.join(REPOS, rel); ls = open(p, encoding="utf-8").read().splitlines()
        hit = [(i, l) for i, l in enumerate(ls) if re.search(pat, l)]
        return one(hit, f"{rel} {pat}")
    i, l = text_line("hino-town-docs/data/text/jigyo-sogo6koki-keikakuan-202611.txt", r"122,337 千円（R7）")
    ctx = open(os.path.join(REPOS, "hino-town-docs/data/text/jigyo-sogo6koki-keikakuan-202611.txt"), encoding="utf-8").read().splitlines()[max(0, i - 6):i + 1]
    if "ふるさと納税の寄附金額" not in [x.strip() for x in ctx]: stop("計画案の KPI の名前の字が近くに無い")
    add("hino-town-docs:data/text/jigyo-sogo6koki-keikakuan-202611.txt", f"{i + 1}行（{i - 3}行に「ふるさと納税の寄附金額」）", "ふるさと納税の寄附金額 （KPI） " + l.strip(), "R7", 2025, 122337, "千円", UKEIRE_GAKU,
        "時点・範囲が違うかもしれない数（計画案の基準値と、調査の決算見込の受入額）", "文字だけの資料（構造化の前）")
    i, l = text_line("hino-town-docs/data/text/kessan-r7-ikensho.txt", r"まちづくり応援寄附金 122,337,000 円の増")
    add("hino-town-docs:data/text/kessan-r7-ikensho.txt", f"{i}〜{i + 1}行", "いわゆる“ふるさと納税”であるまちづくり応援寄附金 122,337,000 円の増が主な要因である。", "令和7年度決算", 2025, 122337000, "円", UKEIRE_GAKU,
        "時点・範囲が違う数（町の決算の寄附金と、調査の決算見込の受入額）。資料の字は「増」", "文字だけの資料（構造化の前）")
    i, l = text_line("hino-town-docs/data/text/kessan-r3-ikensho.txt", r"、ふるさと納税 30,194,000 円（皆増）")
    add("hino-town-docs:data/text/kessan-r3-ikensho.txt", f"{i + 1}行", "ふるさと納税 30,194,000 円（皆増）をまちづくり応援基金に積み立てた", "令和3年度決算", 2021, 30194000, "円", UKEIRE_GAKU,
        "範囲が違う数（基金への積立の額と、調査の受入額）", "文字だけの資料（構造化の前）")
    i, l = text_line("hino-town-docs/data/text/kessan-r3-ikensho.txt", r"品等に係る ふるさと応援寄附事業 4,117,029 円")
    add("hino-town-docs:data/text/kessan-r3-ikensho.txt", f"{i + 1}行", "返礼品等に係る ふるさと応援寄附事業 4,117,029 円（皆増）", "令和3年度決算", 2021, 4117029, "円", HIYO_GOKEI,
        "範囲が違うかもしれない数（町の決算の事業費と、調査の募集に要した費用の合計）", "文字だけの資料（構造化の前）")
# 7.4 材料（議会などの発言）の字。行の値の字にその字があることを確認してから照合する。発言の数はおおよその数のことがある
if ZAIRYO:
    g = {r["行のid"]: r for r in csv.DictReader(open(os.path.join(ZAIRYO, "gyo2.tsv"), encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)}
    HATSU = [  # 行のid、字、年度、照合する項目、字の中の数（円・件）
        ("c00464", "平成24年度が寄附件数10件で、寄附金額は753万円", 2012, [(UKEIRE_KENSU, 10, "件"), (UKEIRE_GAKU, 7530000, "円")]),
        ("c00464", "平成25年度が寄附件数９件で、寄附金額が349万5,000円", 2013, [(UKEIRE_KENSU, 9, "件"), (UKEIRE_GAKU, 3495000, "円")]),
        ("c00473", "平成27年度は寄附件数14件で、寄附金額が435万5,000円", 2015, [(UKEIRE_KENSU, 14, "件"), (UKEIRE_GAKU, 4355000, "円")]),
        ("c10110", "令和３年度は346件の約3,011万2,000円", 2021, [(UKEIRE_KENSU, 346, "件"), (UKEIRE_GAKU, 30112000, "円")]),
        ("c04687", "346件／3,011万2,000円", 2021, [(UKEIRE_KENSU, 346, "件"), (UKEIRE_GAKU, 30112000, "円")]),
        ("c05097", "令和４年度につきましては841件の寄附で、寄附額が約3,500万円", 2022, [(UKEIRE_KENSU, 841, "件"), (UKEIRE_GAKU, 35000000, "円")]),
        ("c10695", "令和４年度決算では歳入が3,400万円", 2022, [(UKEIRE_GAKU, 34000000, "円")]),
        ("c10695", "必要経費が1,200万", 2022, [(HIYO_GOKEI, 12000000, "円")]),
        ("c03120", "令和元年度、日野町で他の自治体にふるさと納税された額は3,465万円", 2020, [(KOJO_KIFU, 34650000, "円")]),
    ]
    mine = {(r["suji"], r["chiiki"], r["nendo"]): r for r in atai if r["atai"]}
    for gid, ji, y, items in HATSU:
        row = g.get(gid)
        if not row or ji not in "".join(row.get(k, "") for k in row if k.startswith("値の字")): stop(f"材料の行 {gid} に字が無い {ji}")
        for suji, v, tani in items:
            r = mine.get((suji, HINO, y))
            tn = {UKEIRE_GAKU: "千円", UKEIRE_KENSU: "件", HIYO_GOKEI: "円", KOJO_KIFU: "円"}[suji]
            b = Decimal(r["atai"]) * (1000 if tn == "千円" else 1)
            kk = "同じ" if Decimal(v) == b else ("万円未満の違い" if tani == "円" and abs(Decimal(v) - b) < 10000 else "違う")
            chu = "発言の字は万円の単位までのことがある（概数）。" + (f"差（円）{Decimal(v) - b}" if kk != "同じ" and tani == "円" else "")
            if suji == KOJO_KIFU: chu += "。照合したのは令和2年度課税（令和元年中の寄附）の日野町の住民の寄附金額（市町村民税の欄）。発言の「令和元年度」が暦年の令和元年か年度かは確認していない"
            shogo.append(dict(moto=f"材料 gyo2.tsv {gid}（{row['項目のID']}）", basho="値の字", ji=ji, toshi=str(y), aite_atai=v, aite_tani=tani, komoku=suji,
                              kono_jiten=r["jiten"], kono_atai=r["atai"], kono_tani=tn, kekka=kk, kijun="発言された数", chu=chu))
if shogo:
    write(os.path.join(OUT, "kakunin", "furusato-shogo.tsv"), shogo)
    print("既存の値・材料との照合", len(shogo), dict(Counter(r["kekka"] for r in shogo)))
    for r in shogo: print("  ", r["kekka"], r["moto"], r["toshi"], r["ji"][:40], r["aite_atai"], r["aite_tani"], "/", r["kono_atai"], r["kono_tani"])
