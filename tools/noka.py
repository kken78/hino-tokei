# 農林業センサス（農林水産省）の農家数・農業経営体数・経営耕地面積を、e-Stat の表から取り出して、値の表と出典の台帳を作る。
# 使い方：python3 -I tools/noka.py <取得したファイルのフォルダ> <出力の data フォルダ> <取得した日> [<リポジトリのフォルダ（/home/claude/repos）> <照合の結果の TSV> <材料の gyo2.tsv>]
# 取得は tools/noka_shutoku.py。表の見出しの字を確認してから値を取る。行は地域コードと名前の両方で決め、1行に決まらなければ止める。
# 値は表の欄の字のまま持つ（Excel の数値の 833.0 は 833 と書く）。計算はしない。違う表の同じ欄は照合して、違いを出す（どちらが正しいかは決めない）。
import sys, os, re, csv, json, glob, hashlib, zipfile, unicodedata
from collections import Counter
from defusedxml import ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shurui

DL, OUT, TORI = sys.argv[1], sys.argv[2], sys.argv[3]
REPOS = sys.argv[4] if len(sys.argv) > 4 else None
SHOGO = sys.argv[5] if len(sys.argv) > 5 else None
GYO2 = sys.argv[6] if len(sys.argv) > 6 else None
E = "https://www.e-stat.go.jp"
JOKEN = "政府統計の総合窓口（e-Stat）利用規約に準拠（政府標準利用規約（第2.0版）に準拠。CC BY 4.0 と互換。https://www.e-stat.go.jp/terms-of-use 。{d} に確認）"
JOKEN25 = "。統計表の「利用者のために」の利用上の注意に「この統計表に掲載された数値を他に転載する場合は、「2025 年農林業センサス」（農林水産省）による旨を記載してください。」とある"
L = {
    "ruinen": E + "/stat-search/files?page=1&toukei=00500209&tstat=000001016170&cycle=0&tclass1=000001203320&tclass2=000001203321&layout=datalist&tclass3val=0",
    "2025": E + "/stat-search/files?page=1&toukei=00500209&tstat=000001032920&cycle=7&tclass1=000001234602&tclass2=000001245696&tclass3=000001245697&layout=datalist&tclass4val=0",
    "2020": E + "/stat-search/files?page=1&toukei=00500209&tstat=000001032920&cycle=7&tclass1=000001147146&tclass2=000001155386&tclass3=000001161326&layout=datalist&tclass4val=0",
    "2015": E + "/stat-search/files?page=1&toukei=00500209&tstat=000001032920&cycle=0&tclass1=000001077437&tclass2=000001077396&tclass3=000001093235&tclass4=000001093516&layout=datalist&tclass5val=0",
    "2010": E + "/stat-search/files?page=1&toukei=00500209&tstat=000001032920&cycle=0&tclass1=000001038546&tclass2=000001045941&tclass3=000001047444&tclass4=000001047469&layout=datalist&tclass5val=0",
    "2005": E + "/stat-search/files?page=1&toukei=00500209&tstat=000001013499&cycle=0&tclass1=000001013500&tclass2=000001014914&layout=datalist&tclass3val=0",
}
BK = {
    "ruinen": "農林業センサス累年統計－農業編－（明治37年～令和２年）",
    "2025": "2025年農林業センサス 確報 第２ 総括編(農林業経営体調査)",
    "2020": "2020年農林業センサス 確報 第１巻 都道府県別統計書（滋賀県）",
    "2015": "2015年農林業センサス 確報 第１巻 都道府県別統計書 25 滋賀県",
    "2010": "2010年世界農林業センサス 確報 第１巻 都道府県別統計書 25 滋賀県",
    "2005": "2005年農林業センサス 第１巻 都道府県別統計書 25滋賀県",
}
# 出典：保存した名前 → 統計表ID、種類（0 Excel、2 PDF）、一覧の項目の字、一覧の公開（更新）日（2026-12-13 に一覧のページで見た字）
SRC = {
    "ruinen-0501": ("000040038980", "0", "表番号 5 １ 総農家数及び土地持ち非農家数", "2023-03-29"),
    "ruinen-0201": ("000040038935", "0", "表番号 2 １ 組織形態別経営体数", "2023-03-29"),
    "ruinen-0208": ("000040038942", "0", "表番号 2 ８ 経営耕地の状況", "2023-03-29"),
    "ruinen-0513": ("000040038992", "0", "表番号 5 13 経営耕地の状況", "2023-03-29"),
    "ruinen-gaiyo": ("000040038932", "2", "調査の概要", "2023-03-29"),
    "2025-0201": ("000040483737", "0", "表番号 2 １ 農業経営体数", "2026-08-07"),
    "2025-0202": ("000040483738", "0", "表番号 2 ２ 組織形態別経営体数", "2026-08-07"),
    "2025-0207": ("000040483743", "0", "表番号 2 ７ 経営耕地の状況（経営耕地、借入耕地）", "2026-08-07"),
    "2025-0401": ("000040483814", "0", "表番号 4 １ 総農家数", "2026-08-07"),
    "2025-0402": ("000040483815", "0", "表番号 4 ２ 経営耕地のある農家数と経営耕地面積", "2026-08-07"),
    "2025-riyo": ("000040483732", "2", "利用者のために", "2026-08-07"),
    "2020-0201": ("000032154278", "0", "表番号 2 １ 農業経営体数", "2021-12-24"),
    "2020-0202": ("000032154279", "0", "表番号 2 ２ 組織形態別経営体数", "2021-12-24"),
    "2020-0207": ("000032154284", "0", "表番号 2 ７ 経営耕地の状況", "2021-12-24"),
    "2020-0601": ("000032154469", "0", "表番号 6 １ 総農家数", "2021-12-24"),
    "2020-0602": ("000032154470", "0", "表番号 6 ２ 経営耕地のある農家数と経営耕地面積", "2021-12-24"),
    "2020-riyo": ("000032154275", "2", "利用者のために", "2021-12-24"),
    "2015-0202": ("000031513195", "0", "表番号 2 ２ 組織形態別経営体数", "2016-12-27"),
    "2015-0207": ("000031513200", "0", "表番号 2 ７ 土地 (1) 経営耕地の状況", "2016-12-27"),
    "2015-0501": ("000031513247", "0", "表番号 5 １ 総農家数及び土地持ち非農家数", "2016-12-27"),
    "2015-0502": ("000031513248", "0", "表番号 5 ２ 耕地 (1) 経営耕地のある農家数と経営耕地面積", "2016-12-27"),
    "2015-riyo": ("000031513190", "2", "利用者のために", "2017-01-24"),
    "2010-0201": ("000012676200", "0", "表番号 2 農業経営体 １ 組織形態別経営体数", "2012-01-31"),
    "2010-0205": ("000012676204", "0", "表番号 2 農業経営体 ５ 土地 (1) 経営耕地の状況", "2012-01-31"),
    "2010-0401": ("000012676227", "0", "表番号 4 総農家等 １ 総農家数及び土地持ち非農家数", "2012-01-31"),
    "2010-0402": ("000012676228", "0", "表番号 4 総農家等 ２ 耕地 (1) 経営耕地のある農家数と経営耕地面積", "2012-01-31"),
    "2010-riyo": ("000012676196", "2", "利用者のために", "2012-01-31"),
    "2005-0301": ("000001184687", "0", "表番号 3 農業経営体 組織形態別経営体数", "2008-03-03"),
    "2005-0305": ("000001184691", "0", "表番号 3 農業経営体 土地 経営耕地の状況", "2008-03-03"),
    "2005-0601": ("000001184716", "0", "表番号 6 総農家 総農家数及び土地持ち非農家数", "2008-03-03"),
    "2005-0602": ("000001184717", "0", "表番号 6 総農家 耕地 経営耕地のある農家数と経営耕地面積", "2008-03-03"),
    "2005-riyo": ("000001184683", "2", "表番号 1 利用者のために", "2008-03-03"),
}
SONOKA, HANBAI, JIKYU = "noka-sonoka", "noka-hanbai", "noka-jikyu"
KEI, KOJIN, DANTAI = "noka-keieitai", "noka-keieitai-kojin", "noka-keieitai-dantai"
K_SO, K_HA, K_KE = "noka-kochi-sonoka", "noka-kochi-hanbai", "noka-kochi-keieitai"
NEN = [2005, 2010, 2015, 2020, 2025]
WA = {2005: "平成17年", 2010: "平成22年", 2015: "平成27年", 2020: "令和２年", 2025: "令和７年"}
def jiten(y): return {2005: "平成17年2月1日", 2010: "平成22年2月1日", 2015: "平成27年2月1日", 2020: "令和2年2月1日", 2025: "令和7年2月1日"}[y]
KIJITSU = {2005: "調査期日は平成17年２月１日（noka-2005-riyo の調査の表。沖縄県は平成16年12月１日）", 2010: "調査期日は平成22年２月１日（noka-2010-riyo の調査の表）",
           2015: "調査期日は平成27年２月１日（noka-2015-riyo の調査の表）", 2020: "調査期日は令和２年２月１日現在（noka-2020-riyo の「６ 調査期日」）", 2025: "調査期日は令和７年２月１日現在（noka-2025-riyo の「６ 調査期日」）"}

def stop(m): sys.exit("止めた：" + m)
def s(c): return "" if c is None else re.sub(r"\s", "", unicodedata.normalize("NFKC", str(c)))
def one(lst, what):
    if len(lst) != 1: stop(f"{what} が1つに決まらない（{len(lst)}）")
    return lst[0]

# ---- 表を読む（xls は xlrd。xlsx は zip の中の XML を読む）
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
            elif t in (None, "n") and val is not None and re.fullmatch(r"-?\d+\.\d+", val): val = float(val)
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
def cell(rs, i, j): return rs[i][j] if i < len(rs) and j < len(rs[i]) else None
def need(rs, i, j, text, what):
    if s(cell(rs, i, j)) != s(text): stop(f"{what} 見出しの字が違う（{i + 1}行 {j + 1}列 {cell(rs, i, j)!r}、期待 {text!r}）")
KIGO = {"-", "－", "x", "X", "ｘ", "…", "..."}
def val(v, what):
    # 資料の欄の字。数は整数の字にする。記号はそのまま返す
    if isinstance(v, int): return str(v), "数値がある"
    if isinstance(v, float) and v.is_integer(): return str(int(v)), "数値がある"
    if isinstance(v, str) and s(v) in {s(k) for k in KIGO}: return v.strip(), "数値を示さない説明がある"
    stop(f"{what} 数でも記号でもない {v!r}")

atai, kekka = [], []
VAL = {}  # (項目, 地域, 年) → 値の字
def put(suji, chiiki, y, v, src, basho, inyo, chu=""):
    a, jt = val(v, f"{src} {suji} {chiiki} {y}")
    chus = [c for c in [chu, KIJITSU[y]] if c]
    if jt != "数値がある": chus.insert(0, "資料の欄の字は「" + a + "」。凡例は2005-riyo・noka-2010-riyo・noka-2015-riyo・noka-2020-riyo・noka-2025-riyo・noka-ruinen-gaiyo の利用上の注意（「－」は調査は行ったが事実のないもの、「…」は事実不詳又は調査を欠くもの、「ｘ」は秘密を保護するため統計数値を公表しないもの）")
    atai.append(dict(suji=suji, chiiki=chiiki, jiten=jiten(y), nendo=y, atai=a if jt == "数値がある" else "", shurui="", jotai=jt,
                     shiryo="noka-" + src, basho=basho, inyo=inyo if jt == "数値がある" else inyo + "（欄の字 " + a + "）", kakunin=TORI, chu="。".join(chus)))
    if jt == "数値がある": VAL[(suji, chiiki, y)] = a
def nashi(suji, chiiki, y, src, basho, chu):
    atai.append(dict(suji=suji, chiiki=chiiki, jiten=jiten(y), nendo=y, atai="", shurui="", jotai="調べた範囲に見つからない",
                     shiryo="noka-" + src, basho=basho, inyo="", kakunin=TORI, chu=chu + "。" + KIJITSU[y]))
def cmp(naiyo, a, b, where):
    a2 = val(a, naiyo)[0] if not isinstance(a, str) or not a.isdigit() else a
    b2 = val(b, naiyo)[0] if not isinstance(b, str) or not b.isdigit() else b
    kekka.append(dict(naiyo=naiyo, a=a2, b=b2, onaji="同じ" if a2 == b2 else "違う", basho=where))
    return a2 == b2

# ---- 滋賀県の都道府県別統計書（2005・2010・2015・2020）。行を地域コードと名前で決める
def shiga_rows(rs, y, what):
    if y == 2020:
        ken = one([i for i, r in enumerate(rs) if [s(c) for c in r[:5]] == ["25", "00", "000", "00", "滋賀県"] and s(cell(rs, i, 6)) == "" and s(cell(rs, i, 7)) == ""], f"{what} 滋賀県の行")
        hino = one([i for i, r in enumerate(rs) if [s(c) for c in r[:5]] == ["25", "00", "383", "00", "滋賀県"] and s(cell(rs, i, 6)) == "日野町" and s(cell(rs, i, 7)) == ""], f"{what} 日野町（旧市区町村コード00）の行")
        # 日野町という名前の旧村の行（383-06）があることも確認する
        kyu = [i for i, r in enumerate(rs) if s(cell(rs, i, 2)) == "383" and s(cell(rs, i, 7)) == "日野町"]
        lab = lambda i: " ".join(s(c) for c in rs[i][:8] if s(c))
    else:
        if y == 2015:
            ken = one([i for i, r in enumerate(rs) if r and s(r[0]) == "滋賀県" and s(cell(rs, i, 3)) == ""], f"{what} 滋賀県の行")
        else:
            ken = one([i for i, r in enumerate(rs) if r and s(r[0]) == "県計" and s(cell(rs, i, 3)) == "000-00"], f"{what} 県計の行")
        hino = one([i for i, r in enumerate(rs) if s(cell(rs, i, 3)) == "383-00" and s(cell(rs, i, 1)) == "日野町"], f"{what} 日野町（383-00）の行")
        kyu = [i for i, r in enumerate(rs) if s(cell(rs, i, 3)) == "383-06" and s(cell(rs, i, 2)) == "日野町"]
        one([i for i, r in enumerate(rs) if s(cell(rs, i, 3)) == "201-00" and s(cell(rs, i, 1)) == "大津市"], f"{what} 大津市（201-00）の行（滋賀県の表であることの確認）")
        lab = lambda i: " ".join(s(c) for c in rs[i][:4] if s(c))
    if len(kyu) != 1: stop(f"{what} 旧村の日野町（383-06）の行が1つでない（{len(kyu)}）")
    return {"滋賀県": ken, "日野町": hino}, lab
def sheet1(name, title_part=None):
    f, sheets = book(name)
    if title_part is None: return f, one(sheets, f"{name} のシート")
    return f, one([x for x in sheets if x[0] == title_part], f"{name} のシート「{title_part}」")
def find_head(rs, text, rows=range(0, 14)):
    return [(i, j) for i in rows if i < len(rs) for j in range(len(rs[i])) if s(rs[i][j]) == s(text)]
def bsh(sheet, i, j, desc): return f"シート「{sheet}」{i + 1}行 {j + 1}列（{desc}）"

CHU_NOKA = "農家は、調査期日現在で経営耕地面積が10ａ以上の農業を営む世帯又は経営耕地面積が10ａ未満であっても調査期日前１年間における農産物販売金額が15万円以上あった世帯（各回の利用者のための用語の解説）"
for y in (2005, 2010, 2015, 2020):
    # 総農家・販売農家・自給的農家
    nm = {2005: "2005-0601", 2010: "2010-0401", 2015: "2015-0501", 2020: "2020-0601"}[y]
    f, (sh, rs) = sheet1(nm)
    if y == 2005:
        need(rs, 1, 0, "１ 総農家数及び土地持ち非農家数", nm); need(rs, 7, 4, "総農家数", nm); need(rs, 9, 5, "販 売 農 家 数", nm); need(rs, 9, 6, "自 給 的 農 家 数", nm); need(rs, 6, 7, "単位：戸", nm)
        c = (4, 5, 6)
    elif y == 2010:
        need(rs, 1, 0, "１ 総農家数及び土地持ち非農家数", nm); need(rs, 7, 4, "総 農 家 数", nm); need(rs, 8, 4, "計", nm); need(rs, 8, 5, "販売農家数", nm); need(rs, 8, 6, "自給的農家数", nm); need(rs, 6, 7, "単位：戸", nm)
        c = (4, 5, 6)
    elif y == 2015:
        need(rs, 1, 0, "１ 総農家数及び土地持ち非農家数", nm); need(rs, 5, 4, "総 農 家 数", nm); need(rs, 6, 4, "計", nm); need(rs, 6, 6, "販売農家数", nm); need(rs, 6, 8, "自給的農家数", nm); need(rs, 4, 11, "単位：戸", nm)
        c = (4, 6, 8)
    else:
        need(rs, 1, 0, "１ 総農家数", nm); need(rs, 3, 8, "総農家数", nm); need(rs, 3, 9, "販売農家", nm); need(rs, 3, 10, "自給的農家", nm); need(rs, 2, 10, "単位：戸", nm)
        c = (8, 9, 10)
    rows, lab = shiga_rows(rs, y, nm)
    for chiiki, i in rows.items():
        for suji, j, hd in zip((SONOKA, HANBAI, JIKYU), c, ("総農家数 計", "販売農家", "自給的農家")):
            put(suji, chiiki, y, rs[i][j], nm, bsh(sh, i, j, hd), f"{lab(i)} …{hd} {val(rs[i][j], nm)[0]}")
    # 農業経営体（組織形態別の表の合計と、法人化していない個人経営体）
    nm = {2005: "2005-0301", 2010: "2010-0201", 2015: "2015-0202", 2020: "2020-0202"}[y]
    f, (sh, rs) = sheet1(nm)
    if y == 2005:
        need(rs, 1, 0, "１ 組織形態別経営体数", nm); need(rs, 7, 4, "計", nm); need(rs, 7, 16, "法 人 化\n\nしてない ", nm); need(rs, 9, 17, "個 人 経営体", nm); need(rs, 6, 17, "単位：経営体", nm)
        c, kj = (4, 17), "法人化してない 個人経営体"
    elif y == 2010:
        need(rs, 1, 0, "１ 組織形態別経営体数", nm); need(rs, 9, 4, "計", nm); need(rs, 7, 15, "法人化していない", nm); need(rs, 10, 16, "個人経営体", nm); need(rs, 6, 16, "単位：経営体", nm)
        c, kj = (4, 16), "法人化していない 個人経営体"
    elif y == 2015:
        need(rs, 1, 0, "２ 組織形態別経営体数", nm); need(rs, 7, 4, "計", nm); need(rs, 5, 15, "法人化していない", nm); need(rs, 8, 16, "家族経営体", nm); need(rs, 4, 16, "単位：経営体", nm)
        c, kj = (4, 16), "法人化していない 家族経営体"
    else:
        need(rs, 1, 0, "２ 組織形態別経営体数", nm); need(rs, 3, 8, "合計", nm); need(rs, 3, 22, "法人化していない", nm); need(rs, 4, 23, "個人経営体", nm); need(rs, 2, 23, "単位：経営体", nm)
        c, kj = (8, 23), "法人化していない 個人経営体"
    rows, lab = shiga_rows(rs, y, nm)
    for chiiki, i in rows.items():
        put(KEI, chiiki, y, rs[i][c[0]], nm, bsh(sh, i, c[0], "組織形態別経営体数 " + ("合計" if y == 2020 else "計")), f"{lab(i)} …{'合計' if y == 2020 else '計'} {val(rs[i][c[0]], nm)[0]}")
        put(KOJIN, chiiki, y, rs[i][c[1]], nm, bsh(sh, i, c[1], kj), f"{lab(i)} …{kj} {val(rs[i][c[1]], nm)[0]}", f"表の列の字は「{kj}」")
    if y == 2020:
        # 農業経営体数の表（計・個人経営体・団体経営体）
        nm2 = "2020-0201"; f, (sh2, rs2) = sheet1(nm2)
        need(rs2, 1, 0, "１ 農業経営体数", nm2); need(rs2, 4, 8, "計", nm2); need(rs2, 4, 9, "個 人 経営体", nm2); need(rs2, 4, 10, "団 体 経営体", nm2); need(rs2, 2, 11, "単位：経営体", nm2)
        rows2, lab2 = shiga_rows(rs2, y, nm2)
        for chiiki, i in rows2.items():
            put(DANTAI, chiiki, y, rs2[i][10], nm2, bsh(sh2, i, 10, "農業経営体 団体経営体"), f"{lab2(i)} …団体経営体 {val(rs2[i][10], nm2)[0]}")
            cmp(f"農業経営体数 {chiiki} 2020 組織形態別の表の合計と農業経営体数の表の計", rs[rows[chiiki]][8], rs2[i][8], "2020-0201・2020-0202")
            cmp(f"個人経営体 {chiiki} 2020 組織形態別の表と農業経営体数の表", rs[rows[chiiki]][23], rs2[i][9], "2020-0201・2020-0202")
    # 総農家・販売農家の経営耕地面積
    nm = {2005: "2005-0602", 2010: "2010-0402", 2015: "2015-0502", 2020: "2020-0602"}[y]
    f, (sh, rs) = sheet1(nm)
    if y == 2005:
        need(rs, 3, 4, "(１) 経営耕地のある農家数と経営耕地面積", nm); need(rs, 7, 4, "総 農 家", nm); need(rs, 8, 6, "販売農家", nm); need(rs, 9, 5, "面 積", nm); need(rs, 9, 7, "面 積", nm)
        c, tani = (5, 7), "表に単位の字が無い"
    elif y == 2010:
        need(rs, 2, 0, " (1)  経営耕地のある農家数と経営耕地面積", nm); need(rs, 7, 4, "総 農 家", nm); need(rs, 8, 4, "計", nm); need(rs, 8, 6, "販売農家", nm); need(rs, 10, 5, "面 積", nm); need(rs, 10, 7, "面 積", nm)
        c, tani = (5, 7), "表に単位の字が無い"
    elif y == 2015:
        need(rs, 2, 0, " (1) 経営耕地のある農家数と経営耕地面積", nm); need(rs, 5, 4, "総 農 家", nm); need(rs, 6, 4, "計", nm); need(rs, 6, 6, "販 売 農 家", nm); need(rs, 7, 5, "面 積", nm); need(rs, 7, 7, "面 積", nm); need(rs, 11, 5, "ha", nm); need(rs, 11, 7, "ha", nm)
        c, tani = (5, 7), "単位は表の字で ha"
    else:
        need(rs, 1, 0, "２ 経営耕地のある農家数と経営耕地面積", nm); need(rs, 3, 8, "総 農 家", nm); need(rs, 4, 8, "計", nm); need(rs, 4, 10, "販売農家", nm); need(rs, 5, 9, "面 積", nm); need(rs, 5, 11, "面 積", nm); need(rs, 8, 9, "ha", nm); need(rs, 8, 11, "ha", nm)
        c, tani = (9, 11), "単位は表の字で ha"
    rows, lab = shiga_rows(rs, y, nm)
    for chiiki, i in rows.items():
        put(K_SO, chiiki, y, rs[i][c[0]], nm, bsh(sh, i, c[0], "総農家 計 面積"), f"{lab(i)} …総農家 計 面積 {val(rs[i][c[0]], nm)[0]}", tani)
        put(K_HA, chiiki, y, rs[i][c[1]], nm, bsh(sh, i, c[1], "販売農家 面積"), f"{lab(i)} …販売農家 面積 {val(rs[i][c[1]], nm)[0]}", tani)
    # 農業経営体の経営耕地面積
    nm = {2005: "2005-0305", 2010: "2010-0205", 2015: "2015-0207", 2020: "2020-0207"}[y]
    f, (sh, rs) = sheet1(nm)
    if y == 2005:
        need(rs, 2, 4, "（１） 経営耕地の状況", nm); need(rs, 7, 4, "経営耕地\n\n総 面 積", nm); cc, tani = 4, "表に単位の字が無い"
    elif y == 2010:
        need(rs, 2, 0, " (1)  経営耕地の状況", nm); need(rs, 7, 5, "経営耕地\n総 面 積", nm); cc, tani = 5, "表に単位の字が無い"
    elif y == 2015:
        need(rs, 2, 0, " (1) 経営耕地の状況", nm); need(rs, 5, 5, "経営耕地\n総 面 積", nm); need(rs, 11, 5, "ha", nm); cc, tani = 5, "単位は表の字で ha"
    else:
        need(rs, 1, 0, "７ 経営耕地の状況", nm); need(rs, 3, 8, "計", nm); need(rs, 4, 9, "面 積", nm); need(rs, 8, 9, "ha", nm); cc, tani = 9, "単位は表の字で ha。「計」の「面積」の欄"
    rows, lab = shiga_rows(rs, y, nm)
    for chiiki, i in rows.items():
        put(K_KE, chiiki, y, rs[i][cc], nm, bsh(sh, i, cc, "農業経営体 経営耕地総面積" if y < 2020 else "農業経営体 計 面積"), f"{lab(i)} …経営耕地総面積 {val(rs[i][cc], nm)[0]}", tani)

# ---- 累年統計（全国。滋賀は照合するだけ）
def ruinen_row(rs, name, what):
    return one([i for i, r in enumerate(rs) if r and s(r[0]) == name], f"{what} {name} の行")
nm = "ruinen-0501"; f, sheets = book(nm); sh, rs = one([x for x in sheets if s(x[0]) == s("昭和30年～令和2年")], "ruinen-0501 のシート「昭和30年～令和2年」")
need(rs, 1, 0, "１ 総農家数及び土地持ち非農家数", nm); need(rs, 3, 43, "単位：戸", nm)
for y in (2005, 2010, 2015, 2020):
    j = one([j for j in range(len(rs[4])) if s(rs[4][j]) == s(WA[y])], f"{nm} {WA[y]} の列")
    need(rs, 5, j, "総農家", nm); need(rs, 6, j, "計", nm); need(rs, 6, j + 1, "販売農家", nm); need(rs, 6, j + 2, "自給的農家", nm)
    for chiiki, key in (("全国", "全国"), ("滋賀県", "滋賀")):
        i = ruinen_row(rs, key, nm)
        for k, suji in enumerate((SONOKA, HANBAI, JIKYU)):
            hd = ["総農家 計", "総農家 販売農家", "総農家 自給的農家"][k]
            if chiiki == "全国":
                put(suji, "全国", y, rs[i][j + k], nm, bsh(sh, i, j + k, f"{WA[y]} {hd}"), f"全国 …{WA[y]} {hd} {val(rs[i][j + k], nm)[0]}", "沖縄県は平成16年12月１日現在（noka-ruinen-gaiyo の調査期日）" if y == 2005 else "")
            else:
                cmp(f"{hd} 滋賀県 {y} 都道府県別統計書と累年統計", VAL[(suji, "滋賀県", y)], rs[i][j + k], f"{nm} {bsh(sh, i, j + k, '')}")
nm = "ruinen-0201"; f, sheets = book(nm)
for y, shn in ((2005, "平成17年"), (2010, "22年"), (2015, "27年"), (2020, "令和２年")):
    sh, rs = one([x for x in sheets if s(x[0]) == s(shn)], f"{nm} のシート「{shn}」")
    need(rs, 1, 0, "１ 組織形態別経営体数", nm); need(rs, 3, 3, WA[y], nm); need(rs, 4, 3, "合計", nm); need(rs, 4, 17, "法人化\nしていない", nm); need(rs, 5, 18, "個人\n経営体", nm); need(rs, 3, 18, "単位：経営体", nm)
    for chiiki, key in (("全国", "全国"), ("滋賀県", "滋賀")):
        i = ruinen_row(rs, key, nm)
        if chiiki == "全国":
            put(KEI, "全国", y, rs[i][3], nm, bsh(sh, i, 3, "組織形態別経営体数 合計"), f"全国 …合計 {val(rs[i][3], nm)[0]}", "沖縄県は平成16年12月１日現在（noka-ruinen-gaiyo の調査期日）" if y == 2005 else "")
            put(KOJIN, "全国", y, rs[i][18], nm, bsh(sh, i, 18, "法人化していない 個人経営体"), f"全国 …法人化していない 個人経営体 {val(rs[i][18], nm)[0]}", "累年統計の表の列の字は、どの年も「個人経営体」")
        else:
            cmp(f"農業経営体数 滋賀県 {y} 都道府県別統計書と累年統計", VAL[(KEI, "滋賀県", y)], rs[i][3], f"{nm} シート「{sh}」")
            cmp(f"個人経営体 滋賀県 {y} 都道府県別統計書と累年統計", VAL[(KOJIN, "滋賀県", y)], rs[i][18], f"{nm} シート「{sh}」")
nm = "ruinen-0513"; f, sheets = book(nm)
for y, shn in ((2005, "17年（販）"), (2010, "22年（販）"), (2015, "27年（販）"), (2020, "令和２年（販）")):
    sh, rs = one([x for x in sheets if s(x[0]) == s(shn)], f"{nm} のシート「{shn}」")
    need(rs, 1, 0, "13 経営耕地の状況", nm); need(rs, 3, 3, WA[y] + "（販売農家）", nm)
    if y < 2020: need(rs, 4, 4, "経営耕地\n総面積", nm); j = 4; hd = "経営耕地総面積"
    else: need(rs, 4, 3, "計", nm); need(rs, 5, 4, "面 積", nm); j = 4; hd = "計 面積"
    for chiiki, key in (("全国", "全国"), ("滋賀県", "滋賀")):
        i = ruinen_row(rs, key, nm)
        if chiiki == "全国":
            put(K_HA, "全国", y, rs[i][j], nm, bsh(sh, i, j, f"{WA[y]}（販売農家） {hd}"), f"全国 …{hd} {val(rs[i][j], nm)[0]}", "表に単位の字が無い。noka-ruinen-gaiyo の利用上の注意に「面積の単位は、昭和 40 年までは尺貫法を用いているが、本表では１町歩を１ha と読み替え」とある")
        else:
            cmp(f"販売農家の経営耕地面積 滋賀県 {y} 都道府県別統計書と累年統計", VAL[(K_HA, "滋賀県", y)], rs[i][j], f"{nm} シート「{sh}」")
nm = "ruinen-0208"; f, sheets = book(nm)
for y, shn in ((2005, "平成17年"), (2010, "22年"), (2015, "27年"), (2020, "令和2年")):
    sh, rs = one([x for x in sheets if s(x[0]) == s(shn)], f"{nm} のシート「{shn}」")
    need(rs, 1, 0, "８ 経営耕地の状況", nm); need(rs, 3, 3, WA[y], nm)
    if y < 2020: need(rs, 4, 4, "経営耕地\n総面積", nm); need(rs, 9, 4, "ha", nm); hd = "経営耕地総面積"
    else: need(rs, 4, 3, "計", nm); need(rs, 5, 4, "面 積", nm); need(rs, 9, 4, "ha", nm); hd = "計 面積"
    for chiiki, key in (("全国", "全国"), ("滋賀県", "滋賀")):
        i = ruinen_row(rs, key, nm)
        if chiiki == "全国":
            put(K_KE, "全国", y, rs[i][4], nm, bsh(sh, i, 4, f"{WA[y]} {hd}"), f"全国 …{hd} {val(rs[i][4], nm)[0]}", "単位は表の字で ha")
        else:
            cmp(f"農業経営体の経営耕地面積 滋賀県 {y} 都道府県別統計書と累年統計", VAL[(K_KE, "滋賀県", y)], rs[i][4], f"{nm} シート「{sh}」")

# ---- 2025年の総括編（全国・都道府県。令和２年の欄も照合する）
def k25(nm, titletext):
    f, (sh, rs) = sheet1(nm)
    need(rs, 1, 0, titletext, nm)
    j25 = one([j for j in range(len(rs[2])) if s(rs[2][j]) == "令和7年"], f"{nm} 令和７年の欄")
    j20 = one([j for j in range(len(rs[2])) if s(rs[2][j]) == "令和2年"], f"{nm} 令和２年の欄")
    return sh, rs, j25, j20
NOT_HINO = "2025年の市区町村別の表（農林水産省の2025年農林業センサス結果のページの「第1 市町村別統計編」）は、2026-12-13 の時点で掲載されていない（リンクが無い）。この表は全国・都道府県別"
nm = "2025-0401"; sh, rs, j25, j20 = k25(nm, "１ 総農家数")
for j0 in (j25, j20): need(rs, 3, j0, "総農家数", nm); need(rs, 3, j0 + 1, "販売農家", nm); need(rs, 3, j0 + 2, "自給的農家", nm)
for chiiki, key in (("全国", "全国"), ("滋賀県", "滋賀")):
    i = ruinen_row(rs, key, nm)
    for k, (suji, hd) in enumerate(((SONOKA, "総農家数"), (HANBAI, "販売農家"), (JIKYU, "自給的農家"))):
        put(suji, chiiki, 2025, rs[i][j25 + k], nm, bsh(sh, i, j25 + k, f"令和７年 {hd}"), f"{key} …令和７年 {hd} {val(rs[i][j25 + k], nm)[0]}")
        cmp(f"{hd} {chiiki} 2020 前の表と2025年の総括編の令和２年の欄", VAL[(suji, chiiki, 2020)], rs[i][j20 + k], f"{nm} {bsh(sh, i, j20 + k, '令和２年')}")
for suji in (SONOKA, HANBAI, JIKYU): nashi(suji, "日野町", 2025, nm, f"シート「{sh}」", NOT_HINO)
nm = "2025-0201"; sh, rs, j25, j20 = k25(nm, "１ 農業経営体数")
for j0 in (j25, j20): need(rs, 4, j0, "計", nm); need(rs, 4, j0 + 1, "個 人\n経営体", nm); need(rs, 4, j0 + 2, "団 体\n経営体", nm)
r21 = {}
for chiiki, key in (("全国", "全国"), ("滋賀県", "滋賀")):
    i = ruinen_row(rs, key, nm); r21[chiiki] = i
    put(DANTAI, chiiki, 2025, rs[i][j25 + 2], nm, bsh(sh, i, j25 + 2, "令和７年 団体経営体"), f"{key} …令和７年 団体経営体 {val(rs[i][j25 + 2], nm)[0]}")
    if chiiki == "全国":
        put(DANTAI, "全国", 2020, rs[i][j20 + 2], nm, bsh(sh, i, j20 + 2, "令和２年 団体経営体"), f"全国 …令和２年 団体経営体 {val(rs[i][j20 + 2], nm)[0]}", "2025年の総括編の表の令和２年の欄")
    else:
        cmp("団体経営体 滋賀県 2020 都道府県別統計書と2025年の総括編の令和２年の欄", VAL[(DANTAI, "滋賀県", 2020)], rs[i][j20 + 2], f"{nm} {bsh(sh, i, j20 + 2, '令和２年')}")
    cmp(f"農業経営体数 {chiiki} 2020 前の表と2025年の総括編の令和２年の欄", VAL[(KEI, chiiki, 2020)], rs[i][j20], f"{nm} {bsh(sh, i, j20, '令和２年 計')}")
    cmp(f"個人経営体 {chiiki} 2020 前の表と2025年の総括編の令和２年の欄", VAL[(KOJIN, chiiki, 2020)], rs[i][j20 + 1], f"{nm} {bsh(sh, i, j20 + 1, '令和２年 個人経営体')}")
nashi(DANTAI, "日野町", 2025, nm, f"シート「{sh}」", NOT_HINO)
nm = "2025-0202"; sh, rs, j25, j20 = k25(nm, "２ 組織形態別経営体数")
need(rs, 3, j25, "合 計", nm); need(rs, 3, j25 + 14, "法人化し\nていない", nm); need(rs, 6, j25 + 15, "個人経営体", nm)
for chiiki, key in (("全国", "全国"), ("滋賀県", "滋賀")):
    i = ruinen_row(rs, key, nm)
    put(KEI, chiiki, 2025, rs[i][j25], nm, bsh(sh, i, j25, "令和７年 合計"), f"{key} …令和７年 合計 {val(rs[i][j25], nm)[0]}")
    put(KOJIN, chiiki, 2025, rs[i][j25 + 15], nm, bsh(sh, i, j25 + 15, "令和７年 法人化していない 個人経営体"), f"{key} …令和７年 法人化していない 個人経営体 {val(rs[i][j25 + 15], nm)[0]}", "表の列の字は「法人化していない 個人経営体」")
    i1 = r21[chiiki]; _, rs1 = sheet1("2025-0201")[1]
    cmp(f"農業経営体数 {chiiki} 2025 組織形態別の表の合計と農業経営体数の表の計", rs[i][j25], rs1[i1][3], "2025-0201・2025-0202")
    cmp(f"個人経営体 {chiiki} 2025 組織形態別の表と農業経営体数の表", rs[i][j25 + 15], rs1[i1][4], "2025-0201・2025-0202")
for suji in (KEI, KOJIN): nashi(suji, "日野町", 2025, nm, f"シート「{sh}」", NOT_HINO)
nm = "2025-0402"; sh, rs, j25, j20 = k25(nm, "２ 経営耕地のある農家数と経営耕地面積")
for j0 in (j25, j20): need(rs, 3, j0, "総 農 家", nm); need(rs, 4, j0, "計", nm); need(rs, 4, j0 + 2, "販売農家", nm); need(rs, 5, j0 + 1, "面 積", nm); need(rs, 5, j0 + 3, "面 積", nm); need(rs, 8, j0 + 1, "ha", nm); need(rs, 8, j0 + 3, "ha", nm)
for chiiki, key in (("全国", "全国"), ("滋賀県", "滋賀")):
    i = ruinen_row(rs, key, nm)
    put(K_SO, chiiki, 2025, rs[i][j25 + 1], nm, bsh(sh, i, j25 + 1, "令和７年 総農家 計 面積"), f"{key} …令和７年 総農家 計 面積 {val(rs[i][j25 + 1], nm)[0]}", "単位は表の字で ha")
    put(K_HA, chiiki, 2025, rs[i][j25 + 3], nm, bsh(sh, i, j25 + 3, "令和７年 販売農家 面積"), f"{key} …令和７年 販売農家 面積 {val(rs[i][j25 + 3], nm)[0]}", "単位は表の字で ha")
    if chiiki == "全国":
        put(K_SO, "全国", 2020, rs[i][j20 + 1], nm, bsh(sh, i, j20 + 1, "令和２年 総農家 計 面積"), f"全国 …令和２年 総農家 計 面積 {val(rs[i][j20 + 1], nm)[0]}", "単位は表の字で ha。2025年の総括編の表の令和２年の欄")
    else:
        cmp("総農家の経営耕地面積 滋賀県 2020 都道府県別統計書と2025年の総括編の令和２年の欄", VAL[(K_SO, "滋賀県", 2020)], rs[i][j20 + 1], f"{nm} {bsh(sh, i, j20 + 1, '令和２年')}")
    cmp(f"販売農家の経営耕地面積 {chiiki} 2020 前の表と2025年の総括編の令和２年の欄", VAL[(K_HA, chiiki, 2020)], rs[i][j20 + 3], f"{nm} {bsh(sh, i, j20 + 3, '令和２年')}")
for suji in (K_SO, K_HA): nashi(suji, "日野町", 2025, nm, f"シート「{sh}」", NOT_HINO)
for y in (2005, 2010, 2015):
    nashi(K_SO, "全国", y, "ruinen-0513", "", "取得した表のうち、この年の全国の経営耕地面積は販売農家の値（累年統計 5-13、noka-kochi-hanbai）だけ。総農家の値は取得した表に無い")
nm = "2025-0207"; sh, rs, j25, j20 = k25(nm, "７ 経営耕地の状況（経営耕地、借入耕地）")
for j0 in (j25, j20): need(rs, 3, j0, "計", nm); need(rs, 4, j0 + 1, "面 積", nm); need(rs, 8, j0 + 1, "ha", nm)
for chiiki, key in (("全国", "全国"), ("滋賀県", "滋賀")):
    i = ruinen_row(rs, key, nm)
    put(K_KE, chiiki, 2025, rs[i][j25 + 1], nm, bsh(sh, i, j25 + 1, "令和７年 計 面積"), f"{key} …令和７年 計 面積 {val(rs[i][j25 + 1], nm)[0]}", "単位は表の字で ha")
    cmp(f"農業経営体の経営耕地面積 {chiiki} 2020 前の表と2025年の総括編の令和２年の欄", VAL[(K_KE, chiiki, 2020)], rs[i][j20 + 1], f"{nm} {bsh(sh, i, j20 + 1, '令和２年')}")
nashi(K_KE, "日野町", 2025, nm, f"シート「{sh}」", NOT_HINO)

# 2005・2010 の面積の表に単位の字が無いことについて、同じ欄が累年統計（ha）と同じかを照合した結果を注に足す
for r in atai:
    if r["suji"] in (K_HA, K_KE) and r["nendo"] in (2005, 2010) and r["chiiki"] in ("日野町", "滋賀県"):
        k = [x for x in kekka if x["naiyo"].startswith(("販売農家の経営耕地面積" if r["suji"] == K_HA else "農業経営体の経営耕地面積") + f" 滋賀県 {r['nendo']} 都道府県別統計書と累年統計")]
        if k and k[0]["onaji"] == "同じ": r["chu"] += "。同じ表の滋賀県の値は、累年統計（単位は ha）の滋賀の値と同じ"
    if r["suji"] == K_SO and r["nendo"] in (2005, 2010):
        r["chu"] += "。同じ表の販売農家の面積の欄（滋賀県）は、累年統計（単位は ha）の値と同じ"

# ---- 出典の台帳
shutten = []
def nm_of(name):
    lst = name.split("-")[0]
    sid, kind, dai, kokai = SRC[name]
    return lst, sid, kind, dai, kokai
for name in SRC:
    lst, sid, kind, dai, kokai = nm_of(name)
    f, = [x for x in os.listdir(DL) if os.path.splitext(x)[0] == name]
    b = open(os.path.join(DL, f), "rb").read()
    shutten.append(dict(id="noka-" + name, name=f"{BK[lst]} {dai}", hakkou="農林水産省", page=L[lst], url=f"{E}/stat-search/file-download?statInfId={sid}&fileKind={kind}",
                        file=f, bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), shutoku=TORI, joken=JOKEN.format(d=TORI) + (JOKEN25 if lst == "2025" else ""),
                        han=("確報。" if lst in ("2025", "2020", "2015", "2010") else "") + f"e-Stat の公開（更新）日 {kokai}" + ("。PDF。値は取らず、調査期日・用語の定義・記号の凡例を確認するために使った" if kind == "2" else "")))
pm = os.path.join(OUT, "shutten", "noka.tsv"); mae = {}
if os.path.exists(pm):
    for r in csv.DictReader(open(pm, encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE): mae[(r["id"], r["sha256"])] = r
furui = {}
for r in shutten:
    if (r["id"], r["sha256"]) in mae: m = mae[(r["id"], r["sha256"])]; r["shutoku"], r["joken"] = m["shutoku"], m["joken"]; furui[r["id"]] = m["shutoku"]
for r in atai:
    if r["shiryo"] in furui: r["kakunin"] = furui[r["shiryo"]]
order = {SONOKA: 0, HANBAI: 1, JIKYU: 2, KEI: 3, KOJIN: 4, DANTAI: 5, K_SO: 6, K_HA: 7, K_KE: 8}
atai.sort(key=lambda r: (order[r["suji"]], ["日野町", "滋賀県", "全国"].index(r["chiiki"]), r["nendo"]))
shurui.tsukeru(atai, shutten)
for sub, data in (("atai", shurui.atai_retsu(atai)), ("shutten", shutten)):
    os.makedirs(os.path.join(OUT, sub), exist_ok=True)
    for r in data:
        for k, v in r.items():
            if any(ch in str(v) for ch in "\t\n\r"): stop(f"値に区切りの字がある {k} {v!r}")
    with open(os.path.join(OUT, sub, "noka.tsv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0].keys()), delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar=None); w.writeheader(); w.writerows(data)
print("値の行", len(atai), "出典の行", len(shutten))
print("項目ごとの行", dict(Counter(r["suji"] for r in atai)))
print("状態ごとの行", dict(Counter(r["jotai"] for r in atai)))
ng = [k for k in kekka if k["onaji"] == "違う"]
print(f"表どうしの照合：{len(kekka)}組、同じ {len(kekka) - len(ng)}、違う {len(ng)}")
for k in ng: print("   違う", k)

# ---- 既存のリポジトリ（計画ライブラリ）と材料の発言の字との照合。どちらが正しいかは決めない
if REPOS and SHOGO:
    def kx(t):  # 康熙部首の字だけを普通の漢字に直す（もとのファイルは直さない）
        return "".join(unicodedata.normalize("NFKC", c) if (0x2F00 <= ord(c) <= 0x2FDF or 0x2E80 <= ord(c) <= 0x2EFF) else c for c in str(t))
    def seireki(lab):
        t = unicodedata.normalize("NFKC", kx(lab)).replace(" ", "")
        m = re.fullmatch(r"(\d{4})年?", t)
        if m: return int(m.group(1))
        m = re.fullmatch(r"(H|R|平成|令和)(\d+|元)年?", t)
        if not m: return None
        return {"H": 1988, "平成": 1988, "R": 2018, "令和": 2018}[m.group(1)] + (1 if m.group(2) == "元" else int(m.group(2)))
    hino = {(k[0], k[2]): v for k, v in VAL.items() if k[1] == "日野町"}
    NAMAE = {SONOKA: "総農家数", HANBAI: "販売農家数", JIKYU: "自給的農家数", KEI: "農業経営体数", KOJIN: "個人経営体", DANTAI: "団体経営体", K_SO: "総農家の経営耕地面積", K_HA: "販売農家の経営耕地面積", K_KE: "農業経営体の経営耕地面積"}
    rows = []
    def row(where, kei, lab, v, unit, cands, note, saki="計画ライブラリ"):
        y = seireki(lab)
        if y is None: stop(f"年が読めない {where} {lab}")
        base = dict(saki=saki, basho=where, keiretsu=kei, toshi=lab, nen=y, saki_atai=v, tani=unit)
        if y not in NEN:
            rows.append(dict(base, komoku="", kono_atai="", kekka="照合する相手が無い", chu=f"この表は {', '.join(map(str, NEN))} 年だけ。{note}")); return
        if unit == "a":
            # 計画は a、この表は ha。ツールで計画の値を100で割り、四捨五入した ha と、この表の3つの面積の項目を比較する（比較するためだけの計算で、値の表には入れない）
            from decimal import Decimal, ROUND_HALF_UP
            ha = str((Decimal(str(v)) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            hit = [k for k in (K_SO, K_HA, K_KE) if hino.get((k, y)) == ha]
            mine = "、".join(f"{NAMAE[k]} {hino.get((k, y), '無い')}" for k in (K_SO, K_HA, K_KE))
            rows.append(dict(base, komoku="；".join(hit) if hit else "", kono_atai=mine, kekka="単位が違う（計画は a、この表は ha）",
                             chu=f"ツールの計算で計画の値を100で割り四捨五入すると {ha} ha。" + (f"これと同じ数は {'、'.join(NAMAE[k] for k in hit)}" if hit else "これと同じ数はこの表の3つの面積の項目に無い") + "。" + note)); return
        mine = {k: hino.get((k, y)) for k in cands}
        same = [k for k, m in mine.items() if m is not None and m == str(v)]
        other = [k for k in hino if k[1] == y and hino[k] == str(v) and k[0] not in cands]
        kek = "同じ" if same else ("違う" if any(m is not None for m in mine.values()) else "照合する相手が無い")
        chu = ("" if same or not other else f"この表の {'、'.join(NAMAE[k[0]] for k in other)} と同じ数。") + note
        rows.append(dict(base, komoku="；".join(cands), kono_atai="；".join(f"{NAMAE[k]} {m}" for k, m in mine.items() if m is not None), kekka=kek, chu=chu))
    P = os.path.join(REPOS, "shiga-hino-plans", "data", "plans")
    for fn, tabid, bi in (("kokudoriyou.json", "kurashi", 16), ("toshimaster.json", "genjo", 41)):
        d = json.load(open(os.path.join(P, fn), encoding="utf-8"))
        tab = one([t for t in d["tabs"] if t.get("id") == tabid], f"{fn} タブ {tabid}")
        b = tab["blocks"][bi]
        if b.get("type") != "table" or "農林業センサス" not in kx(b.get("note", "")): stop(f"{fn} ブロック{bi} が農林業センサスの表でない")
        where = f"shiga-hino-plans:data/plans/{fn} tabs id={tabid} ブロック{bi}（表 {b.get('source', '')}。注「{kx(b.get('note', ''))}」）"
        head = [kx(h) for h in b["head"]]
        if fn == "kokudoriyou.json":
            if head[0] != "区分": stop(f"{fn} 表の見出し {head}")
            for r in b["rows"]:
                k = kx(r[0])
                for lab, v in zip(head[1:], r[1:]):
                    if k == "農家数（戸）": row(where, k, lab, v, "戸", [SONOKA], "計画の表に総農家か販売農家かの字は無い")
                    elif k == "経営耕地面積（a）": row(where, k, lab, v, "a", [], "計画の表に総農家・販売農家・農業経営体のどれの面積かの字は無い")
                    else: stop(f"{fn} 表の行 {k}")
        else:
            if head != ["年", "農家数(戸)", "経営耕地面積(a)"]: stop(f"{fn} 表の見出し {head}")
            for r in b["rows"]:
                row(where, head[1], kx(r[0]), r[1], "戸", [SONOKA], "計画の表に総農家か販売農家かの字は無い")
                row(where, head[2], kx(r[0]), r[2], "a", [], "計画の表に総農家・販売農家・農業経営体のどれの面積かの字は無い")
    d = json.load(open(os.path.join(P, "seibutsu.json"), encoding="utf-8"))
    for tabid, bi in (("summary", 1), ("genjo", 4)):
        tab = one([t for t in d["tabs"] if t.get("id") == tabid], f"seibutsu タブ {tabid}")
        b = tab["blocks"][bi]
        if b.get("type") != "kpi_grid": stop(f"seibutsu {tabid} ブロック{bi}")
        where = f"shiga-hino-plans:data/plans/seibutsu.json tabs id={tabid} ブロック{bi}（kpi_grid {b.get('source', '')}。見出し「農家と耕地」の副題「2010年世界農林業センサス結果による」）"
        for it in b["items"]:
            lab = kx(it["label"]); u = kx(it.get("unit", ""))
            c = {"農家総数": [SONOKA], "うち販売農家": [HANBAI], "農家の耕地面積": [K_SO], "販売農家の経営耕地面積": [K_HA]}.get(lab)
            if c is None: continue
            row(where, lab, kx(it["asof"]), it["value"], u, c, "")
    # 材料（議会の発言など）の値の字。年と「戸」の数の組を読み、町の値と照合する（発言された数。値の表には入れない）
    if GYO2:
        for r in csv.DictReader(open(GYO2, encoding="utf-8", newline=""), delimiter="\t"):
            if r["項目のID"] != "noka-su": continue
            for col in ("値の字（引用から）", "値の字（原文から）"):
                t = r.get(col, "")
                if "戸" not in t: continue
                y = None
                for tok in t.split("／"):
                    tt = unicodedata.normalize("NFKC", tok)
                    m = re.search(r"(平成|令和)(\d+|元)年|(\d{4})年", tt)
                    if m: y = int(m.group(3)) if m.group(3) else {"平成": 1988, "令和": 2018}[m.group(1)] + (1 if m.group(2) == "元" else int(m.group(2)))
                    m2 = re.search(r"([\d,]+)\s*戸", tt)
                    if not m2 or y is None: continue
                    v = m2.group(1).replace(",", "")
                    if "約" in tt or "減少" in tt or "も" in tt:
                        continue
                    hit = [k for k in (SONOKA, HANBAI, JIKYU) if hino.get((k, y)) == v]
                    rows.append(dict(saki="材料の発言の字（gyo2.tsv。発言された数）", basho=f"行のid {r['行のid']}（{col}）", keiretsu=t, toshi=str(y), nen=y, saki_atai=tok, tani="戸",
                                     komoku="；".join(hit), kono_atai="；".join(f"{NAMAE[k]} {hino.get((k, y))}" for k in (SONOKA, HANBAI, JIKYU) if hino.get((k, y))),
                                     kekka=("同じ" if hit else ("照合する相手が無い" if y not in NEN else "この表の町の農家数に同じ数が無い")),
                                     chu=(f"{'、'.join(NAMAE[k] for k in hit)} と同じ数" if hit else f"この表は {'・'.join(map(str, NEN))} 年だけ" if y not in NEN else "字だけでは何の数か決められないので、違う数とはしない（専業・兼業の農家数、減少した数などの可能性がある）")))
    c = Counter((r["saki"], r["kekka"]) for r in rows)
    print("既存のリポジトリ・材料との照合：", dict(c))
    for r in rows:
        if r["kekka"] not in ("同じ", "照合する相手が無い"): print("  ", r["kekka"], r["basho"][:60], r["keiretsu"], r["toshi"], r["saki_atai"], "|", r["kono_atai"], "|", r["chu"][:100])
    os.makedirs(os.path.dirname(SHOGO), exist_ok=True)
    with open(SHOGO, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
    with open(os.path.splitext(SHOGO)[0] + "-hyo.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(kekka[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(kekka)
