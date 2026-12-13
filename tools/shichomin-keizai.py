# 滋賀県市町民経済計算（滋賀県統計課）の統計表から、日野町と滋賀県の市町内総生産（名目）、産業別の総生産、市町民所得を取り出し、値の表と出典の台帳を作る。
# 使い方：python3 -I tools/shichomin-keizai.py <取得したファイルのフォルダ> <出力の data フォルダ> <取得した日> [計画ライブラリの data/text フォルダ] [照合の結果の TSV]
# 取得は tools/shichomin-keizai_shutoku.py。表の題・単位・年度の見出し・行の見出しの字を確認してから値を取る。行は名前で決め、1行に決まらなければ止める。
# 値は表の欄の字のまま持つ。計算はしない。同じ数が載っている別の表（年度別・市町別・総括表・推計結果概要）と照合し、違いを出す（どちらが正しいかは決めない）。
import sys, os, re, csv, glob, hashlib, subprocess, unicodedata
from collections import Counter
import openpyxl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shurui

DL, OUT, TORI = sys.argv[1], sys.argv[2], sys.argv[3]
TEXT = sys.argv[4] if len(sys.argv) > 4 else None
SHOGO = sys.argv[5] if len(sys.argv) > 5 else None
ID = "shichomin-keizai"
PAGE = "https://www.pref.shiga.lg.jp/cv00/11138.html"
JOKEN = ("滋賀県オープンデータカタログ利用規約による（CC BY 4.0。https://www.pref.shiga.lg.jp/ce00/2113.html）。"
         "掲載ページ（市町民経済計算）は「滋賀県オープンデータカタログ掲載データリスト」（https://www.pref.shiga.lg.jp/ce00/2114.html のCSV、ファイル名 20261207092141.csv）に、掲載先「県HP」「滋賀県オープンデータカタログサイト」の両方に○として載っている。"
         "県のホームページ全体の「著作権・リンクの方針と免責事項について」（https://www.pref.shiga.lg.jp/ab00/9916.html）は、私的使用その他法律で認める範囲を超える複製は、個別の利用条件が示されていればそれに従うとしている。{d} に確認")
TEN = "各産業とも輸入品に課される税･関税等を含みません"
CHUI = "説明の資料「利用上の注意」の字：推計の基礎資料である県民経済計算の改定に加え、推計方法の改善や最新資料の利用等にあたり、すでに公表した推計値についても過去に遡って再計算し、推計値を改定しています。このため、ご利用にあたっては常に最新版の数値を使用してください。"

S_SOU, S_1, S_2, S_3, S_SEI = "sou-seisan", "sou-seisan-1ji", "sou-seisan-2ji", "sou-seisan-3ji", "sou-seisan-seizo"
S_SHO, S_HITORI = "shichomin-shotoku", "shichomin-shotoku-hitori"

def stop(m): sys.exit("止めた：" + m)
def s(c): return "" if c is None else unicodedata.normalize("NFKC", str(c)).replace("\n", "").replace(" ", "").replace("　", "")
def one(lst, what):
    if len(lst) != 1: stop(f"{what} が1つに決まらない（{len(lst)}）")
    return lst[0]
def num(v, what):
    if not isinstance(v, int) or isinstance(v, bool): stop(f"{what} 整数でない {v!r}")
    return v
def gengo(y):
    if y == 2019: return "令和元年度"
    return f"令和{y - 2018}年度" if y > 2019 else f"平成{y - 1988}年度"

# ---- 版（取得のツールが書いた版.tsv）
hanf = one(sorted(glob.glob(os.path.join(DL, "han-*.tsv"))), "版.tsv")
HAN = list(csv.DictReader(open(hanf, encoding="utf-8"), delimiter="\t"))
HAN_JI = one(sorted({r["han"] for r in HAN}), "版の字")
PFX = os.path.basename(hanf)[4:-4]
F = {r["name"]: r for r in HAN}
def path(name): return os.path.join(DL, F[name]["file"])
def sheets(name):
    wb = openpyxl.load_workbook(path(name), read_only=True, data_only=True)
    out = {ws.title: [list(r) for r in ws.iter_rows(values_only=True)] for ws in wb.worksheets}
    wb.close(); return out

def years(row, start, what):
    # 年度の見出しの下の行の西暦。和暦の見出しの字（「平成23年度」「24年度」…「令和元年度」「2年度」）も確認する
    ys = {}
    for j, c in enumerate(row):
        if j < start or c is None: continue
        ys[j] = num(c, f"{what} 西暦の行")
    return ys
def check_wareki(hrow, ys, what):
    for j, y in ys.items():
        h = s(hrow[j]); g = gengo(y)
        ok = h == g or (h == g.replace("平成", "").replace("令和", "") and y not in (2011, 2019))
        if not ok: stop(f"{what} 年度の見出し {h} と西暦 {y}")

atai, kekka = [], []
def put(suji, chiiki, y, v, shiryo, basho, inyo, chu="", jotai="数値がある", jiten=None):
    atai.append(dict(suji=suji, chiiki=chiiki, jiten=jiten or gengo(y), nendo=y, atai="" if v is None else str(v), shurui="", jotai=jotai,
                     shiryo=shiryo, basho=basho, inyo=inyo, kakunin=TORI, chu=chu))
def cmp(what, a, b, where):
    kekka.append(dict(naiyo=what, a=a, b=b, onaji="同じ" if a == b else "違う", basho=where)); return a == b

# ---- 経済活動別市町内総生産_市町別（日野町のシート）
sh = sheets("soseisan-shicho")
rs = sh[one([k for k in sh if s(k) == "日野町"], "総生産_市町別 日野町のシート")]
if s(rs[0][0]) != s("主系列表－１　経済活動別市町内総生産（実数）"): stop(f"総生産_市町別 題 {rs[0][0]!r}")
if s(rs[1][1]) != "日野町" or s(rs[1][15]) != "(単位:百万円)": stop(f"総生産_市町別 市町名・単位 {rs[1]}")
YS = years(rs[3], 3, "総生産_市町別"); check_wareki(rs[2], YS, "総生産_市町別")
if sorted(YS.values()) != list(range(2011, max(YS.values()) + 1)): stop("総生産_市町別 年度が続いていない")
def rowi(rs, col, label, what): return one([i for i, r in enumerate(rs) if len(r) > col and s(r[col]) == s(label)], what)
SH_ROWS = {S_SEI: (1, "製造業"), S_SOU: (1, "経済活動別市町内総生産額（17＋18-19）"),
           S_1: (2, "(参考)　第一次産業"), S_2: (2, "第二次産業"), S_3: (2, "第三次産業")}
HINO_S = {}
for suji, (col, lab) in SH_ROWS.items():
    i = rowi(rs, col, lab, f"総生産_市町別 日野町 {lab}")
    for j, y in YS.items(): HINO_S[(suji, y)] = (num(rs[i][j], f"総生産_市町別 日野町 {lab} {y}"), i + 1, j + 1, str(rs[i][col]).strip(), str(rs[2][j]))
NOTE_SH = [str(c).strip() for r in rs[27:] for c in r if c is not None and isinstance(c, str) and ("次産業" in c or "含みません" in c)]
if not any(s(TEN) in s(n) for n in NOTE_SH): stop("総生産_市町別 注「各産業とも輸入品に課される税･関税等を含みません」が無い")

# ---- 経済活動別市町内総生産_年度別（各年度のシート。滋賀県と日野町の行）
sh = sheets("soseisan-nendo")
NENDO_S = {}
COLS_N = {S_SEI: ("製造業", 3), S_SOU: ("経済活動別市町内総生産", 3), S_1: ("第一次産業", 4), S_2: ("第二次産業", 4), S_3: ("第三次産業", 4)}
NOTE_N = {}
for name, rs in sh.items():
    y = None
    for yy in YS.values():
        if s(name) == gengo(yy): y = yy
    if y is None: stop(f"総生産_年度別 シートの名前 {name}")
    if s(rs[0][0]) != s("主系列表－１　経済活動別市町内総生産（実数）"): stop(f"総生産_年度別 {name} 題")
    if s(rs[1][0]) != gengo(y) or "(単位:百万円)" not in [s(c) for c in rs[1]]: stop(f"総生産_年度別 {name} 年度・単位 {rs[1]}")
    cols = {}
    for suji, (lab, hr) in COLS_N.items():
        cols[suji] = one([j for j, c in enumerate(rs[hr - 1]) if s(c) == s(lab)], f"総生産_年度別 {name} 列 {lab}")
    if s(rs[2][cols[S_1]]) != "(参考)": stop(f"総生産_年度別 {name} (参考) の見出し")
    for chiiki in ("滋賀県", "日野町"):
        i = rowi(rs, 0, chiiki, f"総生産_年度別 {name} {chiiki}")
        for suji, j in cols.items():
            NENDO_S[(chiiki, suji, y)] = (num(rs[i][j], f"総生産_年度別 {name} {chiiki} {suji}"), i + 1, j + 1, name, " ".join(str(c) for c in (rs[2][j], rs[3][j]) if c).replace("\n", ""))
    NOTE_N[y] = [str(r[0]).strip() for r in rs[30:] if r and r[0]]
if sorted({k[2] for k in NENDO_S}) != sorted(YS.values()): stop("総生産_年度別 シートの年度が市町別と違う")

# ---- 市町民所得_市町別（日野町のシート）・年度別
sh = sheets("shotoku-shicho")
rs = sh[one([k for k in sh if s(k) == "日野町"], "所得_市町別 日野町のシート")]
if s(rs[0][0]) != s("主系列表－２　　市町民所得（実数）"): stop(f"所得_市町別 題 {rs[0][0]!r}")
if s(rs[1][0]) != "日野町" or "(単位:百万円)" not in [s(c) for c in rs[1]]: stop("所得_市町別 市町名・単位")
YS2 = years(rs[3], 1, "所得_市町別"); check_wareki(rs[2], YS2, "所得_市町別")
if sorted(YS2.values()) != sorted(YS.values()): stop("所得_市町別 年度が総生産と違う")
i = rowi(rs, 0, "４．市町民所得(要素費用表示)（1＋2＋3）", "所得_市町別 日野町 市町民所得の行")
HINO_I = {y: (num(rs[i][j], f"所得_市町別 {y}"), i + 1, j + 1, str(rs[i][0]).strip(), str(rs[2][j])) for j, y in YS2.items()}
sh = sheets("shotoku-nendo")
NENDO_I = {}
for name, rs in sh.items():
    y = one([yy for yy in YS.values() if s(name) == gengo(yy)], f"所得_年度別 シート {name}")
    if s(rs[0][0]) != s("主系列表－２　　市町民所得（実数）"): stop(f"所得_年度別 {name} 題")
    if s(rs[2][0]) != gengo(y) or "(単位:百万円)" not in [s(c) for c in rs[2]]: stop(f"所得_年度別 {name} 年度・単位")
    j = one([j for j, c in enumerate(rs[3]) if s(c) == "市町民所得"], f"所得_年度別 {name} 市町民所得の列")
    for chiiki in ("滋賀県", "日野町"):
        i = rowi(rs, 0, chiiki, f"所得_年度別 {name} {chiiki}")
        NENDO_I[(chiiki, y)] = (num(rs[i][j], f"所得_年度別 {name} {chiiki}"), i + 1, j + 1, name)
if sorted({k[1] for k in NENDO_I}) != sorted(YS.values()): stop("所得_年度別 シートの年度")

# ---- 総括表
sh = sheets("sokatsu")
SOK = {}
for key, sname, title in ((S_SOU, "市町内総生産（実数）", "総括表－１　市町内総生産（実数）"), (S_SHO, "市町民所得（実数）", "総括表－２　市町民所得（要素費用表示）（実数）")):
    rs = sh[one([k for k in sh if s(k) == s(sname)], f"総括表 シート {sname}")]
    if s(rs[0][0]) != s(title): stop(f"総括表 題 {rs[0][0]!r}")
    if "(単位:百万円)" not in [s(c) for c in rs[1]]: stop("総括表 単位")
    ys = years(rs[3], 1, "総括表"); check_wareki(rs[2], ys, "総括表")
    for chiiki in ("滋賀県", "日野町"):
        i = rowi(rs, 0, chiiki, f"総括表 {sname} {chiiki}")
        for j, y in ys.items(): SOK[(key, chiiki, y)] = num(rs[i][j], f"総括表 {chiiki} {y}")

# ---- 推計結果概要（PDF）。資料３・資料４の行と、5ページの県1人当たり県民所得
def pdftext(name, layout=True, f=None, l=None):
    cmd = ["pdftotext"] + (["-layout"] if layout else []) + (["-f", str(f), "-l", str(l)] if f else []) + [path(name), "-"]
    return subprocess.run(cmd, capture_output=True, check=True).stdout.decode("utf-8")
G = pdftext("gaiyo")
GP = {}
for key, head, nxt in ((S_SOU, "資料３", "資料４"), (S_SHO, "資料４", "用語解説")):
    a = one([m.start() for m in re.finditer(head + r"\s+(市町内総生産|市町民所得)（実数）（平成23年度～令和５年度）", G)], f"概要 {head} の見出し")
    b = G.find(nxt, a + 1); blk = G[a:b]
    hl = one([ln for ln in blk.splitlines() if ln.strip().startswith("平成23年度")], f"概要 {head} 年度の行")
    if len(hl.split()) != len(YS): stop(f"概要 {head} 年度の数")
    for chiiki in ("滋賀県", "日野町"):
        ln = one([ln for ln in blk.splitlines() if ln.split() and ln.split()[0] == chiiki], f"概要 {head} {chiiki}")
        vs = ln.split()[1:]
        if len(vs) != len(YS): stop(f"概要 {head} {chiiki} 値の数")
        for y, v in zip(sorted(YS.values()), vs): GP[(key, chiiki, y)] = v
pg = None
NP = int(one(re.findall(r"^Pages:\s+(\d+)$", subprocess.run(["pdfinfo", path("gaiyo")], capture_output=True, check=True).stdout.decode(), re.M), "概要のページ数"))
for p in range(1, NP + 1):
    t = pdftext("gaiyo", True, p, p)
    if "県1人当たり県民所得" in t and "令和５年度地域別１人当たり市町民所得" in t: pg = (p, t) if pg is None else stop("概要 1人当たりのページが2つ")
if pg is None: stop("概要 1人当たりのページが無い")
ls_ = pg[1].splitlines(); k = one([i for i, ln in enumerate(ls_) if "県1人当たり県民所得" in ln], "概要 県1人当たり県民所得の字")
KEN1 = one(re.findall(r"([\d,]+)千円", ls_[k + 1]), "概要 県1人当たり県民所得の値")
if "千円" not in pg[1] or "（千円）" not in pg[1]: stop("概要 1人当たりの単位")
# 用語解説の1人当たりの字
GT = pdftext("gaiyo", False)
YOGO = re.sub(r"\s+", "", GT[GT.find("*3 地域別市町民所得／１人当たり地域別市町民所得"):])
YOGO = YOGO[:YOGO.find("ではありません。") + len("ではありません。")]
if "滋賀県推計人口年報" not in YOGO: stop("概要 用語解説の1人当たりの字")
# 市町ごとの1人当たり市町民所得の欄が無いことを確認する（統計表と概要に「1人当たり」「一人当たり」の字がどこにあるか）
hitori = []
for name in ("soseisan-shicho", "soseisan-nendo", "shotoku-shicho", "shotoku-nendo", "sokatsu"):
    for sn, rs in sheets(name).items():
        for r in rs:
            for c in r:
                if c is not None and re.search(r"(1|１|一)人当", str(c)): hitori.append((name, sn, str(c).strip()))
HITORI_SHOTOKU = [h for h in hitori if "所得" in h[2]]
print("統計表の「1人当たり」の字：", Counter((h[0], h[2]) for h in hitori))
if HITORI_SHOTOKU: stop(f"統計表に1人当たりの所得の欄がある。ツールを直す {HITORI_SHOTOKU[:3]}")
# 説明の資料の「利用上の注意」
SETSU = re.sub(r"\s+", "", pdftext("setsumei", False))
if re.sub(r"\s+", "", CHUI.split("：", 1)[1]) not in SETSU: stop("説明の資料 利用上の注意の字")
m = re.search(r"令和５年度市町民経済計算では、平成23年度から令和５年度について推計しています。", SETSU)
if not m: stop("説明の資料 推計の範囲の字")

# ---- 値の行
NM = {S_SOU: "経済活動別市町内総生産", S_1: "第一次産業", S_2: "第二次産業", S_3: "第三次産業", S_SEI: "製造業"}
note3 = "。".join(f"市町別の表の注「{n}」" for n in NOTE_SH if "第三次産業" in n)
for y in sorted(YS.values()):
    for suji in (S_SOU, S_1, S_2, S_3, S_SEI):
        # 日野町：市町別の表
        v, i, j, lab, hd = HINO_S[(suji, y)]; chu = []
        if cmp(f"{NM[suji]} 日野町 {y} 市町別と年度別", v, NENDO_S[("日野町", suji, y)][0], f"年度別 シート「{NENDO_S[('日野町', suji, y)][3]}」"): chu.append("年度別の表と同じ数")
        else: chu.append(f"年度別の表は {NENDO_S[('日野町', suji, y)][0]}")
        if suji == S_SOU:
            chu.append("総括表と同じ数" if cmp(f"総生産 日野町 {y} 市町別と総括表", v, SOK[(S_SOU, '日野町', y)], "総括表－１") else f"総括表は {SOK[(S_SOU, '日野町', y)]}")
            g = GP[(S_SOU, "日野町", y)]
            chu.append(f"推計結果概要の資料３の字「{g}」と同じ数" if cmp(f"総生産 日野町 {y} 市町別と概要", str(v), g.replace(",", ""), "推計結果概要 資料３") else f"推計結果概要の資料３の字は「{g}」")
        if suji in (S_1, S_2, S_3):
            chu.append(f"市町別の表の注「{TEN}」")
            if suji == S_3: chu.append(note3)
        put(suji, "日野町", y, v, f"{ID}-{PFX}-soseisan-shicho", f"シート「日野町」{i}行 {j}列（{hd}）", f"{lab} …{hd} {v}", "。".join(chu))
        # 滋賀県：年度別の表
        v, i, j, name, hd = NENDO_S[("滋賀県", suji, y)]; chu = []
        if suji == S_SOU:
            chu.append("総括表と同じ数" if cmp(f"総生産 滋賀県 {y} 年度別と総括表", v, SOK[(S_SOU, '滋賀県', y)], "総括表－１") else f"総括表は {SOK[(S_SOU, '滋賀県', y)]}")
            g = GP[(S_SOU, "滋賀県", y)]
            chu.append(f"推計結果概要の資料３の字「{g}」と同じ数" if cmp(f"総生産 滋賀県 {y} 年度別と概要", str(v), g.replace(",", ""), "推計結果概要 資料３") else f"推計結果概要の資料３の字は「{g}」")
        if suji in (S_1, S_2, S_3):
            chu.append("年度別の表の注「" + one([n for n in NOTE_N[y] if "含みません" in n], "年度別の注") + "」")
        put(suji, "滋賀県", y, v, f"{ID}-{PFX}-soseisan-nendo", f"シート「{name}」{i}行 {j}列（{hd}）", f"滋賀県 …{hd} {v}", "。".join(chu))
    # 市町民所得
    v, i, j, lab, hd = HINO_I[y]; chu = []
    chu.append("年度別の表と同じ数" if cmp(f"所得 日野町 {y} 市町別と年度別", v, NENDO_I[('日野町', y)][0], "所得_年度別") else f"年度別の表は {NENDO_I[('日野町', y)][0]}")
    chu.append("総括表と同じ数" if cmp(f"所得 日野町 {y} 市町別と総括表", v, SOK[(S_SHO, '日野町', y)], "総括表－２") else f"総括表は {SOK[(S_SHO, '日野町', y)]}")
    g = GP[(S_SHO, "日野町", y)]
    chu.append(f"推計結果概要の資料４の字「{g}」と同じ数" if cmp(f"所得 日野町 {y} 市町別と概要", str(v), g.replace(",", ""), "推計結果概要 資料４") else f"推計結果概要の資料４の字は「{g}」")
    put(S_SHO, "日野町", y, v, f"{ID}-{PFX}-shotoku-shicho", f"シート「日野町」{i}行 {j}列（{hd}）", f"{lab} …{hd} {v}", "。".join(chu))
    v, i, j, name = NENDO_I[("滋賀県", y)]; chu = []
    chu.append("総括表と同じ数" if cmp(f"所得 滋賀県 {y} 年度別と総括表", v, SOK[(S_SHO, '滋賀県', y)], "総括表－２") else f"総括表は {SOK[(S_SHO, '滋賀県', y)]}")
    g = GP[(S_SHO, "滋賀県", y)]
    chu.append(f"推計結果概要の資料４の字「{g}」と同じ数" if cmp(f"所得 滋賀県 {y} 年度別と概要", str(v), g.replace(",", ""), "推計結果概要 資料４") else f"推計結果概要の資料４の字は「{g}」")
    put(S_SHO, "滋賀県", y, v, f"{ID}-{PFX}-shotoku-nendo", f"シート「{name}」{i}行 {j}列（市町民所得）", f"滋賀県 …市町民所得 {v}", "。".join(chu))
# 1人当たり市町民所得
y0, y1 = min(YS.values()), max(YS.values())
put(S_HITORI, "日野町", y0, None, f"{ID}-{PFX}-shotoku-shicho；{ID}-{PFX}-sokatsu；{ID}-{PFX}-gaiyo", "統計表の5ファイルと推計結果概要の全ページ", "",
    f"{HAN_JI}の統計表と推計結果概要に、市町ごとの1人当たり市町民所得の欄・字は無い（統計表の「1人当たり」の字は、市町別の総生産の表の「(参考)　一人当たり総生産」だけ）。推計結果概要には地域別（7地域）の1人当たり市町民所得（{gengo(y1)}）だけがある。以前の推計の資料は掲載ページに無い",
    jotai="調べた範囲に見つからない", jiten=f"{gengo(y0)}～{gengo(y1)}")
put(S_HITORI, "滋賀県", y1, KEN1.replace(",", ""), f"{ID}-{PFX}-gaiyo", f"{pg[0]}ページ 図「令和５年度地域別１人当たり市町民所得」の県の値（単位は図の「（千円）」）", f"県1人当たり県民所得 {KEN1}千円",
    f"資料の字は「{KEN1}千円」。図の中の字は「県1人当たり県民所得」で、県民経済計算の値。用語解説の字：{YOGO}")
put(S_HITORI, "滋賀県", y0, None, f"{ID}-{PFX}-gaiyo", "推計結果概要の全ページ", "",
    f"推計結果概要の県1人当たり県民所得は{gengo(y1)}だけ。ほかの年度は、この統計の資料に無い（滋賀県民経済計算の年報にある可能性があるが、確認していない）",
    jotai="調べた範囲に見つからない", jiten=f"{gengo(y0)}～{gengo(y1 - 1)}")

# ---- 出典の台帳
NAMES = {"soseisan-shicho": "経済活動別市町内総生産_市町別（主系列表－１ 経済活動別市町内総生産（実数））",
         "soseisan-nendo": "経済活動別市町内総生産_年度別（主系列表－１ 経済活動別市町内総生産（実数））",
         "shotoku-shicho": "市町民所得_市町別（主系列表－２ 市町民所得（実数））",
         "shotoku-nendo": "市町民所得_年度別（主系列表－２ 市町民所得（実数））",
         "sokatsu": "総括表（総括表－１ 市町内総生産（実数）、総括表－２ 市町民所得（要素費用表示）（実数））",
         "gaiyo": "推計結果概要（令和５年度（2023年度）滋賀県市町民経済計算の推計結果について）",
         "setsumei": "市町民経済計算の説明"}
shutten = []
for name, nm in NAMES.items():
    b = open(path(name), "rb").read()
    shutten.append(dict(id=f"{ID}-{PFX}-{name}", name="滋賀県市町民経済計算 " + nm, hakkou="滋賀県（総合企画部 統計課）", page=PAGE, url=F[name]["url"],
                        file=F[name]["file"], bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), shutoku=TORI, joken=JOKEN.format(d=TORI),
                        han=f"{HAN_JI}。{gengo(y0)}～{gengo(y1)}の推計（説明の資料「利用上の注意」）。過去の年度の値は版ごとに遡及改定される。以前の推計の資料は掲載ページに無い"))
# 前からあるファイル（id と sha256 が同じ）は、取得した日と確認した日を残す
pm = os.path.join(OUT, "shutten", ID + ".tsv"); mae = {}
if os.path.exists(pm):
    for r in csv.DictReader(open(pm, encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE): mae[(r["id"], r["sha256"])] = r
furui = {}
for r in shutten:
    if (r["id"], r["sha256"]) in mae: m_ = mae[(r["id"], r["sha256"])]; r["shutoku"], r["joken"] = m_["shutoku"], m_["joken"]; furui[r["id"]] = m_["shutoku"]
for r in atai:
    if r["shiryo"] in furui: r["kakunin"] = furui[r["shiryo"]]
shurui.tsukeru(atai, shutten)
for sub, data in (("atai", shurui.atai_retsu(atai)), ("shutten", shutten)):
    os.makedirs(os.path.join(OUT, sub), exist_ok=True)
    for r in data:
        for k_, v_ in r.items():
            if any(ch in str(v_) for ch in "\t\n\r"): stop(f"値に区切りの字がある {k_} {v_!r}")
    with open(os.path.join(OUT, sub, ID + ".tsv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0].keys()), delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar=None); w.writeheader(); w.writerows(data)
print("版", HAN_JI, "年度", y0, "～", y1)
print("値の行", len(atai), "出典の行", len(shutten))
print("項目ごとの行", dict(Counter(r["suji"] for r in atai)))
print("状態ごとの行", dict(Counter(r["jotai"] for r in atai)))
ng = [k_ for k_ in kekka if k_["onaji"] == "違う"]
print(f"表どうしの照合：{len(kekka)}組、同じ {len(kekka) - len(ng)}、違う {len(ng)}")
for k_ in ng: print("   違う", k_)

# ---- 計画ライブラリの文字との照合（読むだけ）。康熙部首の字は、比較するときだけ普通の漢字に直す
def kangxi(t): return "".join(unicodedata.normalize("NFKC", c) if 0x2F00 <= ord(c) <= 0x2FDF or 0x2E80 <= ord(c) <= 0x2EFF else c for c in t)
if TEXT:
    rows = []
    mine = {(r["suji"], r["chiiki"], r["nendo"]): r["atai"] for r in atai if r["atai"]}
    for fp in sorted(glob.glob(os.path.join(TEXT, "*", "*.txt"))):
        t = kangxi(open(fp, encoding="utf-8").read()); rel = os.path.relpath(fp, TEXT)
        for m in re.finditer(r"産業類型別町内総生産の推移", t):
            end = t.find("資料：滋賀県市町民経済計算", m.end())
            if end < 0 or end - m.end() > 2000: stop(f"{rel} 図の資料の字が見つからない")
            blk = t[m.end():end]
            unit = one(re.findall(r"^\((円|千円|百万円)\)$", blk, re.M), f"{rel} 図の単位の字")
            vals = [v for v in re.findall(r"^（?([\d,]{5,})）?$", blk, re.M) if int(v.replace(",", "")) % 20000 != 0]
            yrs = re.findall(r"^(\d{4})(年)?$", blk, re.M)
            sanko = "(参考）滋賀県" in blk
            if len(vals) != len(yrs): stop(f"{rel} 図の値と年の数が合わない {vals} {yrs}")
            for v, (yy, nen) in zip(vals, yrs):
                chiiki = "滋賀県" if nen and sanko else "日野町"
                kono = mine.get((S_SOU, chiiki, int(yy)), "")
                rows.append(dict(keikaku=f"shiga-hino-plans data/text/{rel}（図「産業類型別町内総生産の推移」。資料：滋賀県市町民経済計算）", keiretsu=f"町内総生産（{chiiki}）",
                                 toshi=yy + (nen or ""), keikaku_atai=v, komoku=S_SOU, chiiki=chiiki, kono_atai=kono,
                                 kekka="照合する相手が無い" if not kono else ("同じ" if v.replace(",", "") == kono else "違う"),
                                 chu=f"図の縦軸の単位の字は「({unit})」（計画ライブラリの source_issues では百万円の誤りとみている）。図の年は西暦4桁で「年度」の字は無く、この表の同じ西暦の年度と照合した。図の値と年の組は、テキストの並びの順で決め、もとの資料の PDF の -layout のテキストで同じ組であることを見た。図が使った推計の版は図に書かれていない"))
    print(f"計画ライブラリとの照合：{len(rows)}欄 {dict(Counter(r['kekka'] for r in rows))}")
    for r in rows: print("   ", r["keiretsu"], r["toshi"], "計画", r["keikaku_atai"], "この表", r["kono_atai"], r["kekka"])
    if SHOGO:
        os.makedirs(os.path.dirname(SHOGO), exist_ok=True)
        with open(SHOGO, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
        with open(os.path.splitext(SHOGO)[0] + "-hyo.tsv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(kekka[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(kekka)
