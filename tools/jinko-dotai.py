# 人口動態統計（厚生労働省）の出生数・死亡数・合計特殊出生率を、取得した表から取り出して、値の表と出典の台帳を作る。
# 使い方：python3 -I tools/jinko-dotai.py <取得したファイルのフォルダ> <出力のフォルダ> <取得した日> <取得の一覧の TSV> [<読むだけのリポジトリの親フォルダ>]
#   出力のフォルダの下に data/atai/jinko-dotai.tsv、data/shutten/jinko-dotai.tsv、kakunin/jinko-dotai-hyo.tsv（表どうしの照合）、
#   kakunin/jinko-dotai-shogo.tsv（既存のリポジトリとの照合。5つ目の引数があるとき）を書く。
# 取得は tools/jinko-dotai_shutoku.py。表の題と見出しの字を確認してから値を取る。行は地域コードと名前の両方で決め、1行に決まらなければ止める。
# 値は表の欄の字のまま持つ（Excel の数は、セルの表示形式の小数の桁で字にする）。計算はしない。違う表の同じ欄は照合して、違いを出す。
import sys, os, re, csv, json, hashlib, unicodedata, subprocess
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shurui

DL, OUT, TORI, ICHIRAN = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
REPOS = sys.argv[5] if len(sys.argv) > 5 else None
ID = "jinko-dotai"
JOKEN_E = "政府統計の総合窓口（e-Stat）利用規約に準拠（政府標準利用規約（第2.0版）に準拠。CC BY 4.0 と互換。https://www.e-stat.go.jp/terms-of-use 。{d} に確認）"
JOKEN_M = "厚生労働省ホームページのコンテンツは、権利表記の記載がない限り公共データ利用規約（第1.0版）に準拠（https://www.mhlw.go.jp/chosakuken/index.html 。{d} に確認）"
KAKUTEI, GAISU = "確定数", "概数"

def stop(m): sys.exit("止めた：" + m)
def s(c): return "" if c is None else unicodedata.normalize("NFKC", str(c)).replace("\n", "").replace(" ", "").replace("　", "")
def gengo(y):
    if y >= 2019: return "令和元年" if y == 2019 else f"令和{y - 2018}年"
    if y >= 1989: return "平成元年" if y == 1989 else f"平成{y - 1988}年"
    if y >= 1926: return "昭和元年" if y == 1926 else f"昭和{y - 1925}年"
    if y >= 1912: return "大正元年" if y == 1912 else f"大正{y - 1911}年"
    return f"明治{y - 1867}年"
def one(lst, what):
    if len(lst) != 1: stop(f"{what} が1つに決まらない（{len(lst)}）")
    return lst[0]

# 記号（調査の概要「表章記号の規約」の字。dl/k2025-cho.pdf と dl/g2025-tyousa.pdf にあることを下で確認する）
KIGO = {"-": "計数のない場合", "－": "計数のない場合", "…": "計数不明又は計数を表章することが不適当な場合", "・": "統計項目のあり得ない場合"}

def pdftext(p):
    r = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True)
    return re.sub(r"\s+", "", r.stdout.decode("utf-8", "replace"))
CHO = pdftext(os.path.join(DL, "k2025-cho.pdf")); TYO = pdftext(os.path.join(DL, "g2025-tyousa.pdf"))
for t, nm in ((CHO, "確定数の調査の概要"), (TYO, "月報年計の調査の概要")):
    for ji in ("計数のない場合－", "計数不明又は計数を表章することが不適当な場合…", "統計項目のあり得ない場合・"):
        if ji not in t: stop(f"{nm} に「{ji}」の字が無い")
SHUKYAKU_K = "集計客体：日本における日本人"
for ji in ("数値：確定数", "数値：概数", SHUKYAKU_K, "(前年以前発生のものを除く)", "出生は子の住所、死亡は死亡者の住所"):
    if ji not in CHO: stop(f"確定数の調査の概要に「{ji}」の字が無い")

# ---- 読む
def rcsv(name):
    p = os.path.join(DL, name + ".csv"); b = open(p, "rb").read()
    try: t = b.decode("utf-8")
    except UnicodeDecodeError: t = b.decode("cp932")
    return list(csv.reader(t.splitlines()))
def fmt_num(v, f):
    if isinstance(v, str): return v.strip()
    if isinstance(v, bool) or v is None: return ""
    sec = (f or "General").split(";")[0]
    m = re.search(r"0\.(0+)", sec)
    if m: return f"{v:.{len(m.group(1))}f}"
    if isinstance(v, float) and v.is_integer(): return str(int(v))
    if re.search(r"(^|[^.])0(_|\)|$)", sec) and isinstance(v, float): return str(int(round(v)))
    return str(v)
def rxlsx(name):
    import openpyxl
    wb = openpyxl.load_workbook(os.path.join(DL, name + ".xlsx"), data_only=True)
    return [(ws.title, [[(c.value, c.number_format) for c in r] for r in ws.iter_rows()]) for ws in wb.worksheets]
def rxls(name):
    import xlrd
    wb = xlrd.open_workbook(os.path.join(DL, name + ".xls"), formatting_info=True)
    def cv(c):
        f = wb.format_map[wb.xf_list[c.xf_index].format_key].format_str
        if c.ctype in (0, 6): return (None, f)
        return (c.value, f)
    return [(sh.name, [[cv(c) for c in sh.row(i)] for i in range(sh.nrows)]) for sh in wb.sheets()]
def book(name): return rxls(name) if os.path.exists(os.path.join(DL, name + ".xls")) else rxlsx(name)

atai, kekka = [], []
def put(suji, chiiki, jiten, nendo, v, sid, basho, inyo, chu="", han=KAKUTEI):
    v = v.strip()
    if v in KIGO:
        jotai, a = "数値を示さない説明がある", ""
        chu = (chu + "。" if chu else "") + f"表の字「{v}」は、調査の概要の表章記号の規約で「{KIGO[v]}」"
    elif v == "":
        jotai, a = "欄が空", ""
    else:
        if not re.fullmatch(r"-?\d+(\.\d+)?", v): stop(f"数でない字 {suji} {chiiki} {jiten} {v!r}")
        jotai, a = "数値がある", v
    atai.append(dict(suji=suji, chiiki=chiiki, jiten=jiten, nendo=nendo, atai=a, shurui="", jotai=jotai,
                     shiryo=f"{ID}-{sid}", basho=basho, inyo=inyo, kakunin=TORI, chu=chu))
def cmp(naiyo, a, b, where):
    kekka.append(dict(naiyo=naiyo, a=a, b=b, onaji="同じ" if str(a) == str(b) else "違う", basho=where))
    return str(a) == str(b)

# ---- 確定数：上巻 出生 第4.1表（全国の出生数・合計特殊出生率の年次別）
rs = rcsv("k2025-4-1")
if "第４．１表　年次別にみた出生数・出生率（人口千対）・出生性比及び合計特殊出生率" not in rs[1][0]: stop("4-1 題の字")
if not rs[0][0].startswith("令和７年"): stop("4-1 年の字")
hd = one([i for i, r in enumerate(rs) if len(r) > 6 and s(r[1]) == "出生数" and s(r[6]) == "合計特殊"], "4-1 見出しの行")
if s(rs[hd + 1][1]) != "総数" or s(rs[hd + 1][6]) != "出生率": stop("4-1 見出しの2行目")
note41 = [r[0].strip() for r in rs[2:hd] if r and r[0].strip()]
T41 = {}
for i, r in enumerate(rs[hd + 2:], hd + 3):
    if r and re.match(r"\d{4}", r[0]):
        if not re.fullmatch(r"\d{4}", r[0].strip()): stop(f"4-1 年の欄の字 {r[0]!r}")
        T41[int(r[0].strip())] = (r[1], r[6], i)
for y, (b, tfr, i) in sorted(T41.items()):
    chu = []
    if 1947 <= y <= 1972: chu.append("表の注 1)1947年（昭和22年）～1972年（昭和47年）は沖縄県を含まない。")
    if y <= 2017: chu.append("表の注 4)2004・2006・2009～2017年（平成16・18・21～29年）の都道府県からの報告漏れ（2019年３月29日公表）による再集計を行ったことにより、2017年（平成29年）以前の報告書とは数値が一致しない箇所がある。" if y in (2004, 2006) or 2009 <= y <= 2017 else "")
    put("shussei-dotai", "全国", gengo(y), y, b, "k2025-4-1", f"{i}行 2列（{y} 出生数 総数）", f"{y},{b}", "".join(c for c in chu if c))
    put("tokushu-shussei-dotai", "全国", gengo(y), y, tfr, "k2025-4-1", f"{i}行 7列（{y} 合計特殊出生率）", f"{y},…,{tfr}",
        "".join(c for c in chu if c) + ("表の注 3)率算出に用いた分母人口は日本人人口である。" if tfr.strip() not in KIGO else ""))

# ---- 確定数：上巻 総覧 第3.2表-1（全国の死亡数の年次別。出生数は照合に使う）
rs = rcsv("k2025-3-2-1")
if "第３．２表－１　年次別にみた人口動態総覧" not in rs[1][0]: stop("3-2-1 題の字")
hd = one([i for i, r in enumerate(rs) if len(r) > 2 and s(r[1]) == "出生数" and s(r[2]) == "死亡数"], "3-2-1 見出しの行")
T321 = {}
for i, r in enumerate(rs[hd + 1:], hd + 2):
    if r and re.match(r"\d{4}", r[0]):
        if not re.fullmatch(r"\d{4}", r[0].strip()): stop(f"3-2-1 年の欄の字 {r[0]!r}")
        T321[int(r[0].strip())] = (r[1], r[2], i)
for y, (b, d, i) in sorted(T321.items()):
    chu = "表の注 1)1947年（昭和22年）～1972年（昭和47年）は沖縄県を含まない。" if 1947 <= y <= 1972 else ""
    if y in (2004, 2006) or 2009 <= y <= 2017: chu += "表の注 3)2004・2006・2009～2017年（平成16・18・21～29年）の都道府県からの報告漏れ（2019年３月29日公表）による再集計を行った"
    put("shibo-dotai", "全国", gengo(y), y, d, "k2025-3-2-1", f"{i}行 3列（{y} 死亡数）", f"{y},{b},{d}", chu)
    if y in T41: cmp(f"出生数 全国 {y} 第4.1表と第3.2表-1", T41[y][0], b, "k2025-4-1・k2025-3-2-1")

# ---- 確定数：上巻 出生 第4.3表（都道府県別の年次別出生数）と第4.5表（都道府県別の年次別合計特殊出生率）
def pref_series(name, tline, what):
    rs = rcsv(name)
    if tline not in rs[1][0]: stop(f"{name} 題の字")
    hd = one([i for i, r in enumerate(rs) if len(r) > 3 and r[0] == "" and all(re.fullmatch(r"\d{4}", c) for c in r[1:] if c) and r[1]], f"{name} 年の行")
    years = [int(c) for c in rs[hd][1:]]
    notes = [r[0].strip() for r in rs[2:hd] if r and r[0].strip()]
    rows = {}
    for key, ch in (("全国", "全国"), ("25滋賀県", "滋賀県")):
        i = one([i for i, r in enumerate(rs) if r and s(r[0]) == key], f"{name} {key} の行")
        if len(rs[i]) - 1 != len(years): stop(f"{name} {key} の欄の数")
        rows[ch] = (i + 1, rs[i][0], dict(zip(years, rs[i][1:])))
    return rows, notes
T43, n43 = pref_series("k2025-4-3", "第４．３表　都道府県別にみた年次別出生数", "出生数")
T45, n45 = pref_series("k2025-4-5", "第４．５表　都道府県別にみた年次別合計特殊出生率", "合計特殊出生率")
i, lab, vals = T43["滋賀県"]
for y, v in sorted(vals.items()):
    chu = [n for n in n43 if n.startswith("注：１)") or n.startswith("１)")]
    chu = "表の注 " + n43[0].replace("注：", "") if n43 else ""
    if y in (2004, 2006) or 2009 <= y <= 2017: chu += "。表の注 3)2017年（平成29年）以前の報告書とは数値が一致しない箇所がある（再集計）"
    put("shussei-dotai", "滋賀県", gengo(y), y, v, "k2025-4-3", f"{i}行（{lab.strip()}）{y}の列", f"{lab.strip()} …{y} {v}", chu)
for y, v in T43["全国"][2].items():
    if y in T41: cmp(f"出生数 全国 {y} 第4.1表と第4.3表", T41[y][0], v, "k2025-4-1・k2025-4-3")
i, lab, vals = T45["滋賀県"]
n45_1 = " ".join(n45[:4]).replace("注：", "")
for y, v in sorted(vals.items()):
    put("tokushu-shussei-dotai", "滋賀県", gengo(y), y, v, "k2025-4-5", f"{i}行（{lab.strip()}）{y}の列", f"{lab.strip()} …{y} {v}", "表の注 " + n45_1)
for y, v in T45["全国"][2].items():
    if y in T41: cmp(f"合計特殊出生率 全国 {y} 第4.1表と第4.5表", T41[y][1], v, "k2025-4-1・k2025-4-5")

# ---- 確定数：中巻 総覧 第2表（滋賀県。県・市区町村別の出生数・死亡数）各年
CHU2 = {}
for y in range(2015, 2026):
    nm = f"k{y}-chu2-25"; rs = rcsv(nm)
    if not s(rs[0][0]).startswith(s(gengo(y)).replace("元年", "元年")):
        if not (y == 2019 and s(rs[0][0]).startswith("令和元年")): stop(f"{nm} 年の字 {rs[0][0]}")
    t = s(rs[1][0])
    if not ("中巻総覧第2表" in t and "人口動態総覧" in t and "市区町村別" in t and "滋賀" in t): stop(f"{nm} 題の字 {rs[1][0]}")
    h2 = one([i for i, r in enumerate(rs[:6]) if len(r) > 3 and s(r[1]) == "出生数"], f"{nm} 見出しの行")
    if s(rs[h2][3]) != "死亡数": stop(f"{nm} 見出しの字 {rs[h2][:5]}")
    kome = " ".join(r[0].strip() for r in rs[2:h2] if r and r[0].strip().startswith("※"))
    pref = [i for i, r in enumerate(rs) if r and s(r[0]) in ("25滋賀県", "25滋賀")]
    if not pref: stop(f"{nm} 滋賀県の行が無い")
    if len({tuple(rs[i]) for i in pref}) != 1: stop(f"{nm} 滋賀県の行が2つあり、中身が違う")
    pi = pref[0]
    hino = one([i for i, r in enumerate(rs) if r and re.match(r"25383", s(r[0]))], f"{nm} 25383 の行")
    if s(rs[hino][0]) != "25383日野町": stop(f"{nm} 25383 の行の名前 {rs[hino][0]}")
    others = [r[0] for r in rs if r and "日野" in r[0] and not s(r[0]).startswith("25383")]
    CHU2[y] = dict(pref=(pi + 1, rs[pi]), hino=(hino + 1, rs[hino]), dup=len(pref), others=others, title=rs[1][0].strip(), kome=kome)
for y, d in CHU2.items():
    i, r = d["hino"]
    lab = r[0].strip()
    put("shussei-dotai", "日野町", gengo(y), y, r[1], f"k{y}-chu2-25", f"{i}行 2列（出生数）", f"{lab},{r[1]}",
        "調査の概要の字「出生は子の住所」による。各年の表に 25383日野町 の行がある" + ("。表の字 " + d["kome"] if d["kome"] else ""))
    put("shibo-dotai", "日野町", gengo(y), y, r[3], f"k{y}-chu2-25", f"{i}行 4列（死亡数）", f"{lab},{r[1]},{r[2]},{r[3]}",
        "調査の概要の字「死亡は死亡者の住所」による。各年の表に 25383日野町 の行がある" + ("。表の字 " + d["kome"] if d["kome"] else ""))
    i, r = d["pref"]
    lab = r[0].strip()
    chu = "表の行 " + lab + ("（同じ行が2つある）" if d["dup"] > 1 else "") + ("。表の字 " + d["kome"] if d["kome"] else "")
    put("shibo-dotai", "滋賀県", gengo(y), y, r[3], f"k{y}-chu2-25", f"{i}行 4列（死亡数）", f"{lab},{r[1]},{r[2]},{r[3]}", chu)
    v43 = T43["滋賀県"][2].get(y)
    if v43 is not None: cmp(f"出生数 滋賀県 {y} 第4.3表と中巻第2表", v43, r[1], f"k2025-4-3・k{y}-chu2-25")
    if y == 2025:
        pass

# ---- 概数：月報年計（概数）の統計表 第8表（件数）・第9表（率）・第2表（率の年次推移）
def sheets_of(nm): return book(nm)
def hdr_col(rows, word, upto=8):
    hit = [(i, j) for i, r in enumerate(rows[:upto]) for j, (v, f) in enumerate(r) if word in s(v)]
    return hit
def rowtxt(r): return [s(v) for v, f in r]
G = {}
for y in range(2015, 2026):
    nm = f"g{y}-toukeihyou"; sh = sheets_of(nm)
    def find_sheet(pat):
        return [(n, rows) for n, rows in sh if re.fullmatch(pat, s(n))]
    # 第8表（件数）
    s8 = find_sheet(r"第8表1?")
    n8, r8 = one(s8, f"{nm} 第8表のシート")
    t8 = "".join(s(v) for v, f in r8[0])
    if "第8表人口動態総覧,都道府県" not in t8: stop(f"{nm} 第8表の題 {t8}")
    def col(rows, word, sub="総数"):
        cand = [(i, j) for i, j in hdr_col(rows, word) if s(rows[i][j][0]) in (word, word + "(人)")]
        out = []
        for i, j in cand:
            for k in range(i + 1, i + 3):
                if j < len(rows[k]) and s(rows[k][j][0]) == sub: out.append(j)
        return one(sorted(set(out)), f"{nm} 「{word}」の「{sub}」の列")
    cb, cd = col(r8, "出生数"), col(r8, "死亡数")
    def prow(rows, which):
        if which == "全国": return one([i for i, r in enumerate(rows) if any(re.fullmatch(r"全国(2\))?", s(v)) for v, f in r[:3])], f"{nm} 全国の行")
        return one([i for i, r in enumerate(rows) if any(s(v) in ("滋賀", "滋賀県") for v, f in r[:3])], f"{nm} 滋賀の行")
    G[y] = {}
    for ch in ("全国", "滋賀県"):
        i = prow(r8, ch); r = r8[i]
        lab = " ".join(str(v).strip() for v, f in r[:3] if isinstance(v, str) and v.strip())
        G[y][(ch, "b")] = (fmt_num(*r[cb]), f"シート「{n8}」{i + 1}行 {cb + 1}列（出生数 総数）", lab)
        G[y][(ch, "d")] = (fmt_num(*r[cd]), f"シート「{n8}」{i + 1}行 {cd + 1}列（死亡数 総数）", lab)
    # 第9表（率）：合計特殊出生率の列があるシート
    s9 = [(n, rows) for n, rows in sh if re.fullmatch(r"第9表[12]?", s(n)) and any("合計特殊" in s(v) for r in rows[:8] for v, f in r)]
    if s9:
        n9, r9 = one(s9, f"{nm} 第9表の合計特殊出生率のシート")
        j = one(sorted({j for i, j in hdr_col(r9, "合計特殊")}), f"{nm} 第9表 合計特殊の列")
        for ch in ("全国", "滋賀県"):
            i = one([i for i, r in enumerate(r9) if any((re.fullmatch(r"全国(2\))?", s(v)) if ch == "全国" else s(v) in ("滋賀", "滋賀県")) for v, f in r)], f"{nm} 第9表 {ch} の行")
            G[y][(ch, "t9")] = (fmt_num(*r9[i][j]), f"シート「{n9}」{i + 1}行 {j + 1}列（合計特殊出生率）", ch)
    # 第2表（率の年次推移）：その年の行（＊印は概数）
    s2 = [(n, rows) for n, rows in sh if re.fullmatch(r"第2表[1-4]?", s(n)) and any("合計特殊" in s(v) for r in rows[:8] for v, f in r)]
    hit = []
    for n2, r2 in s2:
        j = one(sorted({j for i, j in hdr_col(r2, "合計特殊")}), f"{nm} {n2} 合計特殊の列")
        for i, r in enumerate(r2):
            vals = [v for v, f in r]
            if any(isinstance(v, (int, float)) and not isinstance(v, bool) and v == y for v in vals[:3]) and any(s(v).startswith("*") for v in vals[:4]):
                hit.append((n2, i, j, r))
    n2, i, j, r = one(hit, f"{nm} 第2表の {y} 年（＊印）の行")
    G[y][("全国", "t2")] = (fmt_num(*r[j]), f"シート「{n2}」{i + 1}行 {j + 1}列（{y}年＊ 合計特殊出生率）", "全国")
    note = [s(v) for n_, rr in s2 for row in rr for v, f in row if "＊印は概数" in s(v) or "*印は概数" in s(v)]
    if not note: stop(f"{nm} 第2表に「＊印は概数」の注が無い")
GAISU_CHU = "月報年計（概数）。集計客体は日本における日本人（前年以前発生のものを除く）（調査の概要の字）"
for y in sorted(G):
    for ch in ("全国", "滋賀県"):
        v, b, lab = G[y][(ch, "b")]
        put("shussei-dotai-gaisu", ch, gengo(y), y, v, f"g{y}-toukeihyou", b, f"{lab} …出生数 総数 {v}", GAISU_CHU, han=GAISU)
        v, b, lab = G[y][(ch, "d")]
        put("shibo-dotai-gaisu", ch, gengo(y), y, v, f"g{y}-toukeihyou", b, f"{lab} …死亡数 総数 {v}", GAISU_CHU, han=GAISU)
    v, b, lab = G[y][("全国", "t2")]
    put("tokushu-shussei-dotai-gaisu", "全国", gengo(y), y, v, f"g{y}-toukeihyou", b, f"{y} ＊ …合計特殊出生率 {v}", GAISU_CHU + "。第2表の注「＊印は概数である。」", han=GAISU)
    if ("全国", "t9") in G[y]: cmp(f"合計特殊出生率（概数） 全国 {y} 第2表と第9表", v, G[y][("全国", "t9")][0], f"g{y}-toukeihyou")
    if ("滋賀県", "t9") in G[y]:
        v, b, lab = G[y][("滋賀県", "t9")]
        put("tokushu-shussei-dotai-gaisu", "滋賀県", gengo(y), y, v, f"g{y}-toukeihyou", b, f"滋賀 …合計特殊出生率 {v}", GAISU_CHU, han=GAISU)
    else:
        atai.append(dict(suji="tokushu-shussei-dotai-gaisu", chiiki="滋賀県", jiten=gengo(y), nendo=y, atai="", shurui="", jotai="調べた範囲に見つからない",
                         shiryo=f"{ID}-g{y}-toukeihyou", basho="第9表（率）", inyo="", kakunin=TORI,
                         chu="この年の月報年計（概数）の統計表の第9表に合計特殊出生率の列が無い。概況の PDF のほかの表は調べていない"))
    # 概数と確定数の照合（違って当然の数。数を出すだけ）
    cmp(f"出生数 全国 {y} 概数と確定数", G[y][("全国", "b")][0], T41[y][0], f"g{y}-toukeihyou・k2025-4-1")
    cmp(f"出生数 滋賀県 {y} 概数と確定数", G[y][("滋賀県", "b")][0], T43["滋賀県"][2][y], f"g{y}-toukeihyou・k2025-4-3")
    cmp(f"死亡数 全国 {y} 概数と確定数", G[y][("全国", "d")][0], T321[y][1], f"g{y}-toukeihyou・k2025-3-2-1")
    cmp(f"死亡数 滋賀県 {y} 概数と確定数", G[y][("滋賀県", "d")][0], CHU2[y]["pref"][1][3], f"g{y}-toukeihyou・k{y}-chu2-25")
    cmp(f"合計特殊出生率 全国 {y} 概数と確定数", G[y][("全国", "t2")][0], T41[y][1], f"g{y}-toukeihyou・k2025-4-1")
    if ("滋賀県", "t9") in G[y]: cmp(f"合計特殊出生率 滋賀県 {y} 概数と確定数", G[y][("滋賀県", "t9")][0], T45["滋賀県"][2].get(y), f"g{y}-toukeihyou・k2025-4-5")

# ---- 人口動態保健所・市区町村別統計 第2表（5年間の合計特殊出生率。ベイズ推定値と、ベイズ推定でない値）
HOKEN = [("hoken-h2024-2", 2012), ("hoken-h2529-2", 2017), ("hoken-h30r04-2", 2022)]
for nm, end in HOKEN:
    n, rows = one(rxlsx(nm), f"{nm} のシート")
    kikan = str(rows[0][0][0]).strip()
    title = " ".join(str(v) for v, f in rows[1] if v)
    if "合計特殊出生率・母の年齢階級別出生率" not in title or "市区町村別" not in title: stop(f"{nm} 題の字 {title}")
    hd = one([i for i, r in enumerate(rows[:14]) if len(r) > 1 and s(r[1][0]) in ("合計特殊出生率", "合計特殊")], f"{nm} 見出しの行")
    jb = 1
    if "ベイ" not in "".join(s(r[1][0]) for r in rows[hd:hd + 3]): stop(f"{nm} B列がベイズ推定値であることを確認できない")
    jn = one([j for j, (v, f) in enumerate(rows[hd]) if j > 1 and s(v) in ("合計特殊出生率", "合計特殊")], f"{nm} ベイズ推定でない合計特殊出生率の列")
    mark = jn + 1 if jn + 1 < len(rows[hd]) and rows[hd][jn + 1][0] is None and nm == "hoken-h30r04-2" else None
    notes = [str(r[0][0]).strip() for r in rows[2:hd] if r and r[0][0] and str(r[0][0]).startswith(("注", "　", " "))]
    tn_ = " ".join(n_.replace("注：", "") for n_ in notes if "合計特殊出生率" in n_)
    tchu = ("表の注 " + tn_) if tn_ else "表に注の字は無い"
    def find(ch):
        if ch == "全国": return one([i for i, r in enumerate(rows) if s(r[0][0]) == "全国"], f"{nm} 全国の行")
        if ch == "滋賀県": return one([i for i, r in enumerate(rows) if s(r[0][0]) in ("25滋賀県", "25滋賀")], f"{nm} 滋賀県の行")
        return one([i for i, r in enumerate(rows) if s(r[0][0]).startswith("25383")], f"{nm} 25383 の行")
    hino_all = [s(r[0][0]) for r in rows if "日野町" in s(r[0][0])]
    for ch in ("全国", "滋賀県", "日野町"):
        i = find(ch); r = rows[i]; lab = str(r[0][0]).strip()
        if ch == "日野町" and s(lab) != "25383日野町": stop(f"{nm} 25383 の行の名前 {lab}")
        vb, fb = r[jb]; vn, fn = r[jn]
        tb, tn = fmt_num(vb, fb), fmt_num(vn, fn)
        cb = f"5年間（{kikan}）の値。nen は5年間の最後の年。" + tchu
        if isinstance(vb, float) and tb != str(vb): cb += f"。セルの値は {vb}（表示形式 {fb}）。表示の字を atai に持つ"
        put("tokushu-shussei-bayes", ch, kikan, end, tb, nm, f"{i + 1}行 {jb + 1}列（合計特殊出生率（ベイズ推定値））", f"{lab} …{tb}", cb)
        cn = f"5年間（{kikan}）の値。ベイズ推定値ではない。nen は5年間の最後の年。" + tchu
        mk = ""
        if mark is not None:
            mk = str(r[mark][0] or "").strip()
            cn += f"。右の欄（印の欄）の字は「{mk}」" if mk else "。右の欄（印の欄）は空白"
        put("tokushu-shussei-5nen", ch, kikan, end, tn, nm, f"{i + 1}行 {jn + 1}列（合計特殊出生率）", f"{lab} …{tn}{mk}", cn)
    print(nm, "日野町という名前の行：", hino_all)

# ---- 出典の台帳
ich = {r["name"]: r for r in csv.DictReader(open(ICHIRAN, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)}
NAME = {}
for y in range(2015, 2026):
    NAME[f"k{y}-chu2-25"] = (f"人口動態統計（確定数） {gengo(y)} 中巻 総覧 第2表 人口動態総覧，都道府県・市部－郡部－保健所－市区町村別 25 滋賀県", "確定数")
    NAME[f"g{y}-toukeihyou"] = (f"{gengo(y)}人口動態統計月報年計（概数） 統計表", "概数（月報年計）")
NAME.update({
    "k2025-4-1": ("人口動態統計（確定数） 令和7年 上巻 出生 第4.1表 年次別にみた出生数・出生率（人口千対）・出生性比及び合計特殊出生率", "確定数"),
    "k2025-4-3": ("人口動態統計（確定数） 令和7年 上巻 出生 第4.3表 都道府県別にみた年次別出生数", "確定数"),
    "k2025-4-5": ("人口動態統計（確定数） 令和7年 上巻 出生 第4.5表 都道府県別にみた年次別合計特殊出生率", "確定数"),
    "k2025-3-2-1": ("人口動態統計（確定数） 令和7年 上巻 総覧 第3.2表-1 年次別にみた人口動態総覧", "確定数"),
    "hoken-h30r04-2": ("平成30年～令和4年 人口動態保健所・市区町村別統計 第2表 合計特殊出生率・母の年齢階級別出生率，都道府県・保健所・市区町村別", "人口動態統計特殊報告（5年間）"),
    "hoken-h2529-2": ("平成25年～平成29年 人口動態保健所・市区町村別統計 第2表 合計特殊出生率・母の年齢階級別出生率，都道府県・保健所・市区町村別", "人口動態統計特殊報告（5年間）"),
    "hoken-h2024-2": ("平成20～24年 人口動態保健所・市区町村別統計 第2表 合計特殊出生率・母の年齢階級別出生率, 都道府県・保健所・市区町村別", "人口動態統計特殊報告（5年間）"),
    "k2025-cho": ("令和7年人口動態統計（確定数）の概況 調査の概要", "確定数（定義と表章記号の確認に使った）"),
    "g2025-tyousa": ("令和7年人口動態統計月報年計（概数）の概況 調査の概要", "概数（月報年計）（定義と表章記号の確認に使った）"),
})
shutten = []
for name, r in ich.items():
    p = os.path.join(DL, r["file"]); b = open(p, "rb").read()
    estat = name.startswith(("k20", "hoken")) and r["kind"] != ""
    nm, han = NAME[name]
    url = f"https://www.e-stat.go.jp/stat-search/file-download?statInfId={r['id']}&fileKind={r['kind']}" if estat else r["id"]
    shutten.append(dict(id=f"{ID}-{name}", name=nm, hakkou="厚生労働省", page=r["page"], url=url, file=r["file"], bytes=len(b),
                        sha256=hashlib.sha256(b).hexdigest(), shutoku=TORI, joken=(JOKEN_E if estat else JOKEN_M).format(d=TORI),
                        han=han + (f"。e-Stat の公開（更新）日 {r['kokai']}。一覧の題「{r['dai'][:120]}」" if estat else f"。掲載ページの題「{r['dai']}」")))
# 前からあるファイル（id と sha256 が同じ）は、取得した日と確認した日を残す
pm = os.path.join(OUT, "data", "shutten", f"{ID}.tsv"); mae = {}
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
write(os.path.join(OUT, "data", "atai", f"{ID}.tsv"), shurui.atai_retsu(atai))
write(os.path.join(OUT, "data", "shutten", f"{ID}.tsv"), shutten)
write(os.path.join(OUT, "kakunin", f"{ID}-hyo.tsv"), kekka)
print("値の行", len(atai), "出典の行", len(shutten))
print("項目・地域ごとの行", dict(Counter((r["suji"], r["chiiki"]) for r in atai)))
print("状態ごとの行", dict(Counter(r["jotai"] for r in atai)))
c = Counter((re.sub(r" \d{4} | \d{4}$", " ", k["naiyo"]).strip(), k["onaji"]) for k in kekka)
print("表どうしの照合：", len(kekka), "組"); [print("  ", k, n) for k, n in sorted(c.items())]

# ---- 既存のリポジトリとの照合（読むだけ）。どちらが正しいかは決めない
if REPOS:
    def kangxi(t): return "".join(unicodedata.normalize("NFKC", ch) if 0x2F00 <= ord(ch) <= 0x2FDF or 0x2E80 <= ord(ch) <= 0x2EFF else ch for ch in str(t))
    def seireki(lab):
        t = unicodedata.normalize("NFKC", kangxi(lab)).replace(" ", "")
        m = re.match(r"^(H|R|平成|令和)(\d+|元)(年|年度)?$", t)
        if not m: return None
        n = 1 if m.group(2) == "元" else int(m.group(2))
        return (1988 if m.group(1) in ("H", "平成") else 2018) + n
    mine = {(r["suji"], r["chiiki"], r["nendo"]): r["atai"] for r in atai if r["atai"]}
    rows = []
    def add(repo, path, doko, kijun, lab, v, suji, y, chu=""):
        m = mine.get((suji, "日野町", y))
        rows.append(dict(repo=repo, path=path, doko=doko, kijun=kijun, toshi=lab, sono_atai=v, komoku=suji, nen=y,
                         kono_atai=m or "", kekka=("照合する相手が無い" if m is None else ("同じ" if str(v) == m else "違う")), chu=chu))
    # hino-dashboard：人口動態（住民基本台帳、年次）
    p = os.path.join(REPOS, "hino-dashboard", "data", "hino_vital_stats.csv")
    for r in csv.DictReader(open(p, encoding="utf-8")):
        y = seireki(r["年次"])
        for col_, suji in (("出生数", "shussei-dotai"), ("死亡数", "shibo-dotai")):
            add("hino-dashboard", "data/hino_vital_stats.csv", f"行「{r['年次']}」列「{col_}」", "住民基本台帳（docs/koshin.md の表で出典は「住民課（住民基本台帳）」、周期「年次」）", r["年次"], r[col_], suji, y,
                "基準が違う数（住民基本台帳の数と人口動態統計の数）。docs/koshin.md の字による")
    # shiga-hino-plans：計画の JSON
    P = os.path.join(REPOS, "shiga-hino-plans", "data", "plans")
    d = json.load(open(os.path.join(P, "youho.json"), encoding="utf-8"))
    for t in d["tabs"]:
        for bi, b in enumerate(t.get("blocks", [])):
            if b.get("type") == "chart" and kangxi(b.get("title", "")) == "出生数の推移":
                for it in b["years"]:
                    add("shiga-hino-plans", "data/plans/youho.json", f"tabs id={t.get('id')} block{bi}（chart「出生数の推移」 {b.get('source')}）", "計画の図に出典・年か年度かの字が無い", it["label"], it["v"], "shussei-dotai", seireki(it["label"]))
    d = json.load(open(os.path.join(P, "senryaku2.json"), encoding="utf-8"))
    for t in d["tabs"]:
        for bi, b in enumerate(t.get("blocks", [])):
            fold = kangxi((b.get("fold") or {}).get("label", ""))
            if b.get("type") == "table" and fold in ("出生数（住民基本台帳）", "合計特殊出生率"):
                suji = "shussei-dotai" if fold.startswith("出生数") else None
                for lab, v in b["rows"]:
                    y = seireki(lab)
                    if suji:
                        add("shiga-hino-plans", "data/plans/senryaku2.json", f"tabs id={t.get('id')} block{bi}（table「{fold}」 {b.get('source')}）", "住民基本台帳・年度（表の見出し「年度」）", lab, v, suji, y,
                            "基準が違う数（住民基本台帳・年度と、人口動態統計・暦年）。kpi タブの注「出生数（住民基本台帳）は、住民基本台帳年報に基づく数値を年度に変換して集計したもの。」")
                    else:
                        rows.append(dict(repo="shiga-hino-plans", path="data/plans/senryaku2.json", doko=f"tabs id={t.get('id')} block{bi}（table「{fold}」 {b.get('source')}）",
                                         kijun="年度ごとの町の値。出典の字は表に無い", toshi=lab, sono_atai=v, komoku="", nen=y or "",
                                         kono_atai="", kekka="照合する相手が無い",
                                         chu="取得した人口動態統計の表に、日野町の年ごとの合計特殊出生率は無い（町の値は5年間の値だけ。平成20年～平成24年 ベイズ推定値 " + mine.get(("tokushu-shussei-bayes", "日野町", 2012), "") + "、平成25年～平成29年 ベイズ推定値 " + mine.get(("tokushu-shussei-bayes", "日野町", 2017), "") + "、平成30年～令和４年 ベイズ推定値 " + mine.get(("tokushu-shussei-bayes", "日野町", 2022), "") + "）"))
    # 健康づくり・食育計画（第4期）：低出生体重児の分母「141人」（人口動態統計（平成30年度）／（令和元年度）と書かれている）
    for y in (2018, 2019):
        add("shiga-hino-plans", "data/plans/kenko-shokuiku4.json", "tabs id=hyoka block4・mokuhyo block5 の note（低出生体重児の割合 141人中17人）", "出典の字「人口動態統計（平成30年度）」（p.44）・「人口動態統計（令和元年度）」（p.56）。年度の字", "141人中17人", 141, "shussei-dotai", y,
            "計画の 141 は低出生体重児の割合の分母（全出生数）。計画の出典の字は年度で、どの年のものかは計画の中で2つに分かれている")
    # 町の公開資料：第1期総合戦略の検証の読み（確認の前の表）
    p = os.path.join(REPOS, "hino-town-docs", "data", "struct", "yomi", "senryaku1", "c", "c1.tsv")
    for r in csv.DictReader(open(p, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
        if "合計特殊出生率" in r["basho"]:
            rows.append(dict(repo="hino-town-docs", path="data/struct/yomi/senryaku1/c/c1.tsv", doko=f"{r['doc']} p{r['page']} {r['basho']}", kijun="確認の前の表（第1期総合戦略の検証の読み）",
                             toshi=r["ji"], sono_atai=r["ji"], komoku="", nen="", kono_atai="", kekka="照合する相手が無い",
                             chu="基準値の時点の字は「H26」で、読みの字に「推計」がある。取得した表に日野町の年ごとの合計特殊出生率は無い"))
    # 材料（議会の発言の数）：全国の出生数
    rows.append(dict(repo="（材料）gyo2.tsv", path="c03186", doko="値の字（引用から）", kijun="発言された数", toshi="2019年", sono_atai="86万5,239人", komoku="shussei-dotai", nen=2019,
                     kono_atai=mine.get(("shussei-dotai", "全国", 2019), ""), kekka="同じ" if mine.get(("shussei-dotai", "全国", 2019)) == re.sub(r"\D", "", "86万5,239人") else "違う", chu="発言の字から数字だけを続けた字と比較した。全国の値"))
    write(os.path.join(OUT, "kakunin", f"{ID}-shogo.tsv"), rows)
    c = Counter((r["repo"], r["path"], r["kekka"]) for r in rows)
    print("既存のリポジトリとの照合："); [print("  ", k, n) for k, n in sorted(c.items())]
