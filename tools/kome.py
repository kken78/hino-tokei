# 米の生産（作物統計調査の水稲）と価格（米の相対取引価格の年産別平均価格）を、取得したファイルから取り出して、値の表・出典の台帳・項目の表を作る。
# 使い方：python3 -I tools/kome.py <取得したファイルのフォルダ> <出力のフォルダ> <取得した日>
#   出力：<出力>/data/atai/kome.tsv、<出力>/data/shutten/kome.tsv、<出力>/teigi/komoku-kome.tsv、<出力>/kakunin/kome-hyo.tsv（表どうしの照合）
# 取得は tools/kome_shutoku.py。表の題と見出しの字を確認してから値を取る。行は地域コードと名前（市町村は都道府県コード・市町村コード・名前）で決め、1行に決まらなければ止める。
# 値は表の欄の字のまま持つ（数の欄は Excel の数を整数の字にする）。計算はしない。
import sys, os, re, csv, hashlib, zipfile, subprocess, unicodedata
from defusedxml import ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shurui

DL, OUT, TORI = sys.argv[1], sys.argv[2], sys.argv[3]
E = "https://www.e-stat.go.jp"
ESL = E + "/stat-search/files?page=1&toukei=00500215&tstat=000001013427&"
L_RUINEN = ESL + "cycle=0&tclass1=000001032288&tclass2=000001034728&layout=datalist&tclass3val=0"
L_SOKU = ESL + "cycle=7&tclass1=000001032288&tclass2=000001032292&tclass3={c}&layout=datalist&tclass4val=0"
L_MUNI = ESL + "cycle=7&tclass1=000001033085&tclass2={c}&layout=datalist&tclass3val=0"
M_KAKO = "https://www.maff.go.jp/j/seisan/keikaku/soukatu/kakaku.html"
J_ESTAT = "政府統計の総合窓口（e-Stat）利用規約に準拠（政府標準利用規約（第2.0版）に準拠。CC BY 4.0 と互換。https://www.e-stat.go.jp/terms-of-use 。{d} に確認）"
J_MAFF = "農林水産省ウェブサイトのコンテンツは、権利表記の記載がない限り公共データ利用規約（第1.0版）（PDL1.0）に準拠（農林水産省「リンクについて・著作権」 https://www.maff.go.jp/j/use/link.html 。{d} に確認）"
MUNI = {2015: ("000001079196", "000031374720", "000031362595", "2016-02-19", "2016-12-21"), 2016: ("000001095775", "000031569020", "000031568906", "2017-04-18", "2018-03-02"),
        2017: ("000001112376", "000031676965", "000031673322", "2018-02-28", "2018-05-16"), 2018: ("000001125855", "000031799150", "000031799076", "2019-02-22", "2020-03-27"),
        2019: ("000001137546", "000031914027", "000031914001", "2020-02-28", "2023-06-20"), 2020: ("000001150752", "000032060376", "000032060282", "2021-03-01", "2023-06-20"),
        2021: ("000001163026", "000032172548", "000032172474", "2022-04-20", "2023-06-20"), 2022: ("000001201820", "000040022274", "000040022200", "2023-02-28", "2023-02-28"),
        2023: ("000001214642", "000040145083", "000040145009", "2024-02-29", "2024-08-30"), 2024: ("000001226161", "000040250227", "000040250113", "2025-02-28", "2025-05-09"),
        2025: ("000001241317", "000040423038", "000040423012", "2026-03-13", "2026-03-13")}
SEIGO = {2016, 2017, 2018, 2019, 2020, 2021}  # 一覧で概要の PDF の項目に「正誤情報」の字があった年（2026-12-13 に見た。中身は確認していない）
KAKAKU_URL = {2015: ("kakaku-10.pdf", "kakaku-10.xls"), 2016: ("kakaku-9.pdf", "kakaku-8.xls"), 2017: ("kakaku-13.pdf", "kakaku-12.xls"), 2018: ("kakaku-15.pdf", "kakaku-14.xls"),
              2019: ("kakaku-21.pdf", "kakaku-19.xls"), 2020: ("kakaku-18.pdf", "kakaku-17.xls"), 2021: ("kakaku-20.pdf", "kakaku-18.xls"), 2022: ("kakaku-16.pdf", "kakaku-15.xls"),
              2023: ("kakaku-23.pdf", "kakaku-20.xls"), 2024: ("kakaku-25.pdf", "kakaku-21.xls"), 2025: ("kakaku-62.pdf", "kakaku-40.xlsx")}

def stop(m): sys.exit("止めた：" + m)
def n(c):  # 見出しの字を比較するための形（NFKC、空白と改行を除く）
    return "" if c is None else re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(c)))
def gengo(y):
    if y >= 2019: return "令和元年" if y == 2019 else f"令和{y - 2018}年"
    if y >= 1989: return "平成元年" if y == 1989 else f"平成{y - 1988}年"
    return f"昭和{y - 1925}年"
def n0(c):  # 空白と改行だけを除いた字（資料の字を注に写すとき）
    return "" if c is None else re.sub(r"\s+", "", str(c))
def ji(v):  # 欄の字。Excel の数は整数なら整数の字
    if v is None: return ""
    if isinstance(v, float) and v.is_integer(): return str(int(v))
    if isinstance(v, int): return str(v)
    return str(v).strip()
def isnum(v): return isinstance(v, (int, float)) or bool(re.fullmatch(r"-?\d+(\.\d+)?", str(v).strip()))
def one(lst, what):
    if len(lst) != 1: stop(f"{what} が1つに決まらない（{len(lst)}）")
    return lst[0]

# ---- 表を読む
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
            elif v: val = v[0].text
            else: continue
            if t in (None, "n") and val is not None and re.fullmatch(r"-?\d+(\.\d+)?(E-?\d+)?", val): val = float(val)
            cells[(int(re.search(r"\d+", ref).group(0)), col_no(ref))] = val
        nr = max([r for r, _ in cells] or [0]); nc = max([c for _, c in cells] or [0]) + 1
        out.append((sh.get("name"), [[cells.get((r, c)) for c in range(nc)] for r in range(1, nr + 1)]))
    return out
def load_xls(p):
    import xlrd
    wb = xlrd.open_workbook(p, logfile=open(os.devnull, "w"))
    def cv(c): return None if c.ctype in (0, 6) else c.value
    return [(sh.name, [[cv(c) for c in sh.row(i)] for i in range(sh.nrows)]) for sh in wb.sheets()]
FILES = {}
def book(name):
    if name not in FILES:
        hit = [f for f in os.listdir(DL) if os.path.splitext(f)[0] == name]
        if len(hit) != 1: stop(f"ファイルが1つに決まらない {name} {hit}")
        p = os.path.join(DL, hit[0])
        FILES[name] = (hit[0], load_xls(p) if p.endswith(".xls") else load_xlsx(p))
    return FILES[name]
def pdftext(name):
    hit = [f for f in os.listdir(DL) if os.path.splitext(f)[0] == name]
    p = os.path.join(DL, one(hit, f"PDF {name}"))
    r = subprocess.run(["pdftotext", p, "-"], capture_output=True)
    return re.sub(r"\s+", "", r.stdout.decode("utf-8", "replace"))
def sentence(text, key):  # key を含む文（。まで）。前の文の終わり、または「注：」から
    i = text.find(key)
    if i < 0: return None
    s = max(text.rfind("。", 0, i), text.rfind("注：", 0, i) + 1)
    e = text.find("。", i)
    return text[s + 1:e + 1] if e >= 0 else None

def label(rs, r, c):  # 見出しの行で、その列か左にある、いちばん近い字（結合した欄の字）
    for k in range(c, -1, -1):
        if k < len(rs[r]) and n(rs[r][k]): return n(rs[r][k])
    return ""

atai, shutten, komoku, hyo = [], [], [], []
def put(suji, chiiki, y, jiten, v, sid, basho, inyo, chu=""):
    v = ji(v)
    if v == "": jotai, a = "欄が空", ""
    elif isnum(v): jotai, a = "数値がある", v
    else: jotai, a = "数値を示さない説明がある", ""
    atai.append(dict(suji=suji, chiiki=chiiki, jiten=jiten, nendo=y, atai=a, shurui="", jotai=jotai,
                     shiryo="kome-" + sid, basho=basho, inyo=inyo, kakunin=TORI, chu=chu))
def cmp(naiyo, a, b, where):
    hyo.append(dict(naiyo=naiyo, a=a, b=b, onaji="同じ" if a == b else "違う", basho=where))
    return a == b
def join(parts):
    out = ""
    for p in [p for p in parts if p]: out += p if not out else ("" if out.endswith("。") else "。") + p
    return out

# =====================================================================
# (1) 作物統計調査 水稲：収穫量累年統計（全国・滋賀）
RU = {}  # (地域, 年, 項目) -> 値の字
RNOTE = {}
def ruinen(name, chiiki, ken_ji, y0):
    f, sheets = book(name); sh, rs = one(sheets, f"{name} のシート")
    head = [n(rs[i][0]) for i in range(4)]
    if head[:3] != ["作物統計", "収穫量累年統計", "水稲"] or head[3] != ken_ji: stop(f"{name} 題の字 {head}")
    h = one([i for i, r in enumerate(rs) if r and n(r[0]) == "年次"], f"{name} 見出しの行")
    path = lambda c: tuple(label(rs, r, c) for r in range(h, h + 3))
    def col(*want):
        hit = [c for c in range(1, len(rs[h])) if tuple(x for x in path(c) if x)[:len(want)] == tuple(n(w) for w in want)]
        return one(hit, f"{name} 列 {want}")
    # 列の見出し（上から：見出しの行、その下の行…）。結合した欄は左の字を使う
    C = {
        "kome-sakuzuke": (col("作付面積（子実用）"), 1958, "作付面積（子実用）"),
        "kome-sakuzuke-shushoku": (col("主食用作付面積"), 2008, "主食用作付面積"),
        "kome-tanshu": (col("収穫期", "ふるい目幅1.70mmで選別", "10a当たり収量"), 1958, "収穫期 ふるい目幅1.70mmで選別 10a当たり収量"),
        "kome-shukaku": (col("収穫期", "ふるい目幅1.70mmで選別", "収穫量（子実用）"), 1958, "収穫期 ふるい目幅1.70mmで選別 収穫量（子実用）"),
        "kome-shukaku-shushoku": (col("収穫期", "ふるい目幅1.70mmで選別", "収穫量（主食用（生産者ふるい下米含む））"), 2008, "収穫期 ふるい目幅1.70mmで選別 収穫量（主食用（生産者ふるい下米含む））"),
        "kome-sakkyo": (col("収穫期", "作況指数"), 1958, "収穫期 作況指数"),
    }
    unit = {k: n(rs[h + 3][c]) for k, (c, _, _) in C.items()}
    if [unit[k] for k in ("kome-sakuzuke", "kome-sakuzuke-shushoku", "kome-tanshu", "kome-shukaku", "kome-shukaku-shushoku", "kome-sakkyo")] != ["ha", "ha", "kg", "t", "t", ""]: stop(f"{name} 単位 {unit}")
    notes = [str(r[0]).strip() for r in rs[h + 4:] if r and r[0] and not re.match(r"\S+\.\S+\(\d{4}\)", str(r[0]).strip())]
    RNOTE[chiiki] = notes
    def note(key): return one([x.strip() for x in notes if key in x], f"{name} 注 {key}")
    for i, r in enumerate(rs[h + 4:], h + 5):
        m = re.fullmatch(r"(明|大|昭|平|令)\.(\d+|元)\((\d{4})\)", n(r[0]) if r else "")
        if not m: continue
        y = int(m.group(3))
        if y < y0: continue
        for suji, (c, start, midashi) in C.items():
            if y < start: continue
            s2 = suji if not (suji == "kome-sakkyo" and y <= 2014) else "kome-sakkyo-170"
            v = r[c]; chu = []
            if chiiki == "全国" and y <= 1973: chu.append("表の注 " + note("沖縄県を含まない"))
            if suji == "kome-sakkyo":
                chu.append("表の注 " + note("作況指数は、10ａ当たり平年収量に対する"))
                if chiiki == "全国": chu.append(note("昭和23年産から平成26年産まで"))
                if y >= 2020: chu.append("生産者が使用しているふるい目幅の決め方が令和２年産から変わっている。表の注 " + note("生産者が使用しているふるい目幅とは"))
            if suji in ("kome-sakuzuke-shushoku", "kome-shukaku-shushoku"): chu.append("表の注 " + note("平成20年産以降の主食用作付面積は"))
            if suji == "kome-sakuzuke": chu.append("表の注 " + note("作付面積（子実用）とは"))
            if ji(v) == "…": chu.append("この表に凡例は無い。同じ調査の令和８年産水陸稲の収穫量（kome-sokuho-2612）の凡例では「…」は事実不詳又は調査を欠くもの")
            RU[(chiiki, y, s2)] = ji(v)
            put(s2, chiiki, y, gengo(y) + "産", v, name, f"シート「{sh}」{i}行 {c + 1}列（{midashi}）", f"{n(r[0])} {midashi} {ji(v)}", join(chu))
ruinen("ruinen-zenkoku", "全国", "全国", 1958)
ruinen("ruinen-shiga", "滋賀県", "滋賀", 1958)

# ---- 市町村別データ（日野町。各年産）
for y, (tc, sid, gid, kokai, gkokai) in sorted(MUNI.items()):
    name = f"muni-{y}"; f, sheets = book(name); sh, rs = one(sheets, f"{name} のシート")
    head = [n(rs[i][0]) for i in range(4)]
    if head != ["農林水産関係市町村別統計", n(gengo(y) + "産"), "水稲", "滋賀県"]: stop(f"{name} 題の字 {head}")
    hh = "".join(n(c) for r in rs[4:8] for c in r[:3])
    if "市町村名" not in hh or "コード" not in hh: stop(f"{name} 見出し {hh}")
    cols = {}
    for k, want in (("kome-sakuzuke", "作付面積"), ("kome-tanshu", "10a当たり収量"), ("kome-shukaku", "収穫量")):
        cols[k] = one([c for c in range(3, len(rs[4])) if "".join(n(rs[r][c]) for r in range(4, 7)) == n(want)], f"{name} 列 {want}")
    u = one([i for i in range(4, 10) if n(rs[i][cols["kome-sakuzuke"]]) == "ha"], f"{name} 単位の行")
    if [n(rs[u][cols[k]]) for k in ("kome-sakuzuke", "kome-tanshu", "kome-shukaku")] != ["ha", "kg", "t"]: stop(f"{name} 単位")
    hino = [i for i, r in enumerate(rs) if len(r) > 2 and n(r[2]) == "日野町"]
    i = one([i for i in hino if ji(rs[i][0]) == "25" and ji(rs[i][1]) == "383"], f"{name} 25 383 日野町")
    if len(hino) != 1: stop(f"{name} 日野町の行が {len(hino)}")
    kei = one([i for i, r in enumerate(rs) if len(r) > 2 and n(r[2]) == "計"], f"{name} 計の行")
    chui = [n0(r[0]) for r in rs[kei + 1:] if r and n0(r[0])]
    if not chui or chui[0] != "利用上の注意": stop(f"{name} 利用上の注意")
    zokuchi = "".join(chui[1:])
    zokuchi = sentence(zokuchi, "属地統計") or stop(f"{name} 属地統計の字")
    g = pdftext(f"muni-gaiyo-{y}")
    hani = sentence(g, "市町村の範囲")
    hani = ("概要の PDF の注 " + hani) if hani else "概要の PDF（kome-muni-gaiyo-%d）の文字が取れず、市町村の範囲（いつの区域か）は確認していない" % y
    for k, c in cols.items():
        midashi = {"kome-sakuzuke": "作付面積", "kome-tanshu": "10a当たり収量", "kome-shukaku": "収穫量"}[k]
        v = rs[i][c]; kv = rs[kei][c]
        chu = ["市町村別統計（都道府県計値の内訳として市町村別に配分した加工統計。利用上の注意１）", "利用上の注意 " + zokuchi, hani]
        same = cmp(f"{midashi} 滋賀県 {y} 市町村別データの計と累年統計の子実用", ji(kv), RU.get(("滋賀県", y, k)), f"{f} {kei + 1}行")
        if k == "kome-sakuzuke":
            cmp(f"作付面積 滋賀県 {y} 市町村別データの計と累年統計の主食用作付面積", ji(kv), RU.get(("滋賀県", y, "kome-sakuzuke-shushoku")), f"{f} {kei + 1}行")
        chu.append(f"同じ表の滋賀県の計 {ji(kv)} は、累年統計の滋賀の" + {"kome-sakuzuke": "作付面積（子実用）", "kome-tanshu": "10a当たり収量（ふるい目幅1.70mm）", "kome-shukaku": "収穫量（子実用）"}[k] + ("と同じ数" if same else f"（{RU.get(('滋賀県', y, k))}）と違う数"))
        put(k, "日野町", y, gengo(y) + "産", v, name, f"シート「{sh}」{i + 1}行 {c + 1}列（{midashi}）", f"{ji(rs[i][0])} {ji(rs[i][1])} {n(rs[i][2])} {midashi} {ji(v)}", join(chu))

# ---- 令和８年産：予想収穫量（9月25日現在、10月25日現在）と収穫量（速報）
def soku(name, kind):
    f, sheets = book(name)
    title = {"yoso-2609": "令和８年産水稲の作付面積及び９月25日現在の予想収穫量", "yoso-2610": "１　令和８年産水稲の作付面積及び10月25日現在の予想収穫量",
             "sokuho-2612": "１　令和８年産水稲の作付面積及び収穫量"}[name]
    cand = [(s, rs) for s, rs in sheets if any(n(c) == n(title) for r in rs[:4] for c in r) and any(n0(c).startswith("実数①") for r in rs[:12] for c in r)]
    sh, rs = one(cand, f"{name} 題 {title} のシート")
    mk = one([i for i, r in enumerate(rs[:12]) if any(n0(c).startswith("実数①") for c in r)], f"{name} ①の行")
    def colm(mark, *want):
        hit = [c for c in range(len(rs[mk])) if re.fullmatch(r"実数" + mark + r"(＝.*)?", n0(rs[mk][c]))]
        c = one(hit, f"{name} {mark}")
        ups = [label(rs, r, c) for r in range(mk - 1, mk - 4, -1)]
        for w in want:
            if n(w) not in ups: stop(f"{name} {mark} の見出しに {w} が無い {ups}")
        return c

    yoso = "予想" if kind == "yoso" else ""
    C = {"kome-tanshu": (colm("⑤", "ふるい目幅1.70mmで選別", f"10ａ当たり{yoso}収量"), f"ふるい目幅1.70mmで選別 10ａ当たり{yoso}収量"),
         "kome-shukaku-shushoku": (colm("⑥", "ふるい目幅1.70mmで選別", f"Ｃ＝Ａ＋Ｂ　{yoso}収穫量（主食用(生産者ふるい下米含む)）"), f"ふるい目幅1.70mmで選別 Ｃ＝Ａ＋Ｂ　{yoso}収穫量（主食用(生産者ふるい下米含む)）")}
    if name != "yoso-2609":
        C["kome-shukaku"] = (colm("⑧", f"{yoso}収穫量（子実用）"), f"{yoso}収穫量（子実用）")
    if kind == "sokuho":
        C["kome-sakuzuke"] = (colm("⑦", "作付面積（子実用）"), "作付面積（子実用）")
        C["kome-sakuzuke-shushoku"] = (colm("①", "作付面積（主食用）"), "作付面積（主食用）")
    notes = [n0(r[0]) for r in rs if r and re.match(r"(注：)?[0-9０-９]+", n0(r[0])) and len(n0(r[0])) > 20]
    mokuji = "".join(n0(c) for s, r2 in sheets if s == "目次" for r in r2 for c in r)
    out = {}
    for chiiki, key in (("全国", "全国"), ("滋賀県", "滋賀")):
        i = one([i for i, r in enumerate(rs) if r and n(r[0]) == key], f"{name} {key} の行")
        for k, (c, midashi) in C.items():
            v = rs[i][c]; suji = k + ("-sokuho" if kind == "sokuho" else "-yoso")
            if kind == "sokuho": jiten = "令和8年産"
            else: jiten = "令和8年産 " + ("9月25日現在" if name == "yoso-2609" else "10月25日現在")
            chu = []
            key2 = {"kome-tanshu": "10ａ当たり" + yoso + "収量（⑤）", "kome-shukaku-shushoku": "は、1.70mmのふるい目幅", "kome-shukaku": yoso + "収穫量（子実用）（⑧）は", "kome-sakuzuke": "作付面積（子実用）", "kome-sakuzuke-shushoku": "作付面積（主食用）（①）とは"}[k]
            hit = [x for x in notes if n(key2) in n(x)]
            if hit: chu.append("表の注 " + hit[0])
            if kind == "sokuho":
                s = sentence(mokuji, "確定した詳細な数値は")
                if s: chu.append("目次の利用上の注意 " + s)
            else:
                for key in ("10ａ当たり予想収量は", "今後の気象条"):
                    s = sentence(mokuji, key)
                    if not s: stop(f"{name} 目次の利用上の注意 {key}")
                    chu.append("目次の利用上の注意 " + s)
            out[(chiiki, k)] = ji(v)
            put(suji, chiiki, 2026, jiten, v, name, f"シート「{sh}」{i + 1}行 {c + 1}列（{midashi}）", f"{key} {midashi} {ji(v)}", join(chu))
    return out
Y9 = soku("yoso-2609", "yoso"); Y10 = soku("yoso-2610", "yoso"); SK = soku("sokuho-2612", "sokuho")

# =====================================================================
# (2) 米の相対取引価格（年産別平均価格。全銘柄平均と滋賀の銘柄）
MEIGARA = {"コシヒカリ": "koshihikari", "みずかがみ": "mizukagami", "キヌヒカリ": "kinuhikari", "日本晴": "nihonbare"}
SEEN = {}
for y in range(2015, 2026):
    name = f"kakaku-xls-{y}"; f, sheets = book(name); sh, rs = one(sheets, f"{name} のシート")
    t2 = one([n(c) for r in rs[:4] for c in r if "相対取引価格" in n(c)], f"{name} 題")
    if not t2.startswith(n(gengo(y) + "産米の相対取引価格")) or "通年平均" not in t2: stop(f"{name} 題 {t2}")
    tani = one([n(c) for r in rs[:6] for c in r if "円/玄米60Kg" in n(c)], f"{name} 単位")
    if tani != n("（主食用１等、円／玄米60Kg（税込））"): stop(f"{name} 単位 {tani}")
    h = one([i for i, r in enumerate(rs[:8]) if [n(c) for c in r].count("産地") == 2], f"{name} 見出しの行")
    blocks = []
    for c, v in enumerate(rs[h]):
        if n(v) == "産地":
            if [n(x) for x in rs[h][c:c + 4]] != ["産地", "品種銘柄", "地域区分", "価格"]: stop(f"{name} 見出し {rs[h][c:c + 4]}")
            blocks.append(c)
    pdf = pdftext(f"kakaku-pdf-{y}")
    ok = "相対取引価格" in pdf
    def pn(key):
        s = sentence(pdf, key) if ok else None
        return s
    base = []
    if ok:
        for key in ("消費税は", "通年平均価格は", "政府備蓄米"):
            s = pn(key)
            if s: base.append("PDF の注 " + s)
    else:
        base.append(f"同じ年産の PDF（kome-kakaku-pdf-{y}）は文字が取れず、注を確認していない")
    t2raw = one([n0(c) for r in rs[:4] for c in r if "相対取引価格" in n(c)], f"{name} 題")
    if "出荷業者" in t2: base.append(f"題の字は「{t2raw}」")
    m = re.search(r"(\d+|元)年産", n(sh))
    if not m or (1 if m.group(1) == "元" else int(m.group(1))) != (y - 1988 if y < 2019 else y - 2018): base.append(f"シートの名前は「{sh}」で、題の年産と違う")
    # 全銘柄平均
    hit = [(i, c) for i, r in enumerate(rs) for c in blocks if c < len(r) and n(r[c]) == "全銘柄平均"]
    i, c = one(hit, f"{name} 全銘柄平均")
    v = rs[i][c + 3]
    chu = list(base)
    if ok:
        s = pn("全銘柄平均価格は")
        if s: chu.append("PDF の注 " + s)
    put("kome-kakaku-zen", "全国", y, gengo(y) + "産", v, name, f"シート「{sh}」{i + 1}行 {c + 4}列（全銘柄平均 価格）", f"全銘柄平均 {ji(v)}", join(chu))
    # 滋賀の銘柄
    rows = [(i, c) for i, r in enumerate(rs) for c in blocks if c < len(r) and n(r[c]) == "滋賀"]
    got = {}
    for i, c in rows:
        mg = n(rs[i][c + 1]); kubun = n(rs[i][c + 2])
        if mg not in MEIGARA: stop(f"{name} 滋賀の知らない銘柄 {mg}（項目を足すか決める）")
        if kubun: stop(f"{name} 滋賀 {mg} に地域区分 {kubun}")
        if mg in got: stop(f"{name} 滋賀 {mg} が2行")
        got[mg] = (i, c)
    for mg, k in MEIGARA.items():
        suji = f"kome-kakaku-shiga-{k}"
        if mg not in got:
            put(suji, "滋賀県", y, gengo(y) + "産", None, name, f"シート「{sh}」", "", f"この年産の表に、産地「滋賀」・品種銘柄「{mg}」の行が無い")
            atai[-1]["jotai"] = "調べた範囲に見つからない"
            continue
        i, c = got[mg]; v = rs[i][c + 3]; chu = list(base)
        if ji(v) == "-":
            s = pn("「－」は") if ok else None
            chu.append(("PDF の注 " + s) if s else "「-」の意味は、この年産の PDF の注で確認できなかった")
        put(suji, "滋賀県", y, gengo(y) + "産", v, name, f"シート「{sh}」{i + 1}行 {c + 4}列（産地 滋賀 品種銘柄 {mg} 価格）", f"滋賀 {mg} {ji(v)}", join(chu))
        SEEN.setdefault(mg, []).append(y)

# =====================================================================
# 出典の台帳
def sha(name):
    f = one([x for x in os.listdir(DL) if os.path.splitext(x)[0] == name], name); b = open(os.path.join(DL, f), "rb").read()
    return f, len(b), hashlib.sha256(b).hexdigest()
def add(name, nm, hakkou, page, url, joken, han):
    f, b, h = sha(name)
    shutten.append(dict(id="kome-" + name, name=nm, hakkou=hakkou, page=page, url=url, file=f, bytes=b, sha256=h, shutoku=TORI, joken=joken.format(d=TORI), han=han))
add("ruinen-zenkoku", "作物統計調査 作況調査（水陸稲…） 長期累年 表番号1 収穫量累年統計 水稲 全国(明治16年～令和7年)", "農林水産省", L_RUINEN,
    E + "/stat-search/file-download?statInfId=000040433903&fileKind=0", J_ESTAT, "確報の累年統計。e-Stat の公開（更新）日 2026-03-30")
add("ruinen-shiga", "作物統計調査 作況調査（水陸稲…） 長期累年 表番号1 収穫量累年統計 水稲 滋賀(昭和33年～令和7年)", "農林水産省", L_RUINEN,
    E + "/stat-search/file-download?statInfId=000040434158&fileKind=0", J_ESTAT, "確報の累年統計。e-Stat の公開（更新）日 2026-03-30")
for name, c, sid, nm, han, d in (("yoso-2609", "000001244318", "000040463685", "令和８年産水稲の作付面積及び９月25日現在の予想収穫量 統計表（速報）", "予想（9月25日現在）。e-Stat の項目の字は「統計表（速報）」", "2026-10-13"),
                                 ("yoso-2610", "000001244319", "000040463686", "令和８年産水稲の作付面積及び10月25日現在の予想収穫量 統計表（速報）", "予想（10月25日現在）。e-Stat の項目の字は「統計表（速報）」", "2026-11-20"),
                                 ("sokuho-2612", "000001244320", "000040463687", "令和８年産水陸稲の収穫量 統計表（速報）", "速報。確定値は令和９年２月に掲載の予定（目次の利用上の注意）", "2026-12-11")):
    add(name, "作物統計調査 " + nm, "農林水産省", L_SOKU.format(c=c), E + f"/stat-search/file-download?statInfId={sid}&fileKind=0", J_ESTAT, f"{han}。e-Stat の公開（更新）日 {d}")
for y, (tc, sid, gid, kokai, gkokai) in sorted(MUNI.items()):
    add(f"muni-{y}", f"作物統計調査 市町村別データ {gengo(y)}産 表番号2 水稲 滋賀県", "農林水産省", L_MUNI.format(c=tc), E + f"/stat-search/file-download?statInfId={sid}&fileKind=0", J_ESTAT,
        f"市町村別データ（加工統計）。e-Stat の公開（更新）日 {kokai}")
    add(f"muni-gaiyo-{y}", f"作物統計調査 市町村別データ {gengo(y)}産 " + ("利用者のために" if y == 2015 else "調査の概要") + "（PDF）", "農林水産省", L_MUNI.format(c=tc),
        E + f"/stat-search/file-download?statInfId={gid}&fileKind=2", J_ESTAT, f"注を確認するために取得。e-Stat の公開（更新）日 {gkokai}" + ("。一覧のこの項目に「正誤情報」の字がある（中身は確認していない）" if y in SEIGO else ""))
for y, (p, x) in sorted(KAKAKU_URL.items()):
    for suf, fn, what in (("xls", x, "Excel版"), ("pdf", p, "PDF")):
        add(f"kakaku-{suf}-{y}", f"米の相対取引価格 年産別平均価格 {gengo(y)}産（{what}）", "農林水産省", M_KAKO, "https://www.maff.go.jp/j/seisan/keikaku/soukatu/attach/" + ("pdf/" if suf == "pdf" else "xls/") + fn, J_MAFF,
            "年産別平均価格（通年平均）。掲載ページ「過去に公表した米の相対取引価格・数量」の見出し「年産別平均価格」の下" + ("。注を確認するために取得" if suf == "pdf" else ""))
# 使っていない出典の行が無いか
used = {r["shiryo"] for r in atai}
for r in shutten:
    if r["id"] not in used and "gaiyo" not in r["id"] and "pdf" not in r["id"]: stop(f"台帳の {r['id']} を値が使っていない")

# =====================================================================
# 項目の表の案（teigi/komoku-kome.tsv）。列は teigi/komoku.tsv と同じ。iikata と chui は空で書き、
# nani の中の資料での言い方と注意の字は、teigi/komoku.tsv（手で持つ項目の表）で iikata と chui に移している
K = []
def kk(id, name, nani, tani, toki, chiiki): K.append(dict(id=id, name=name, nani=nani, tani=tani, iikata="", toki=toki, chiiki=chiiki, chui="", kettei="案"))
TOKI = "年産（その年に作付けし収穫したもの）"
kk("kome-sakuzuke", "水稲の作付面積（子実用）", "作物統計調査の水稲の作付面積（子実用）。「青刈り面積を含めた水稲全体の作付面積から青刈り面積（飼料用米・WCS用稲等を含む。）を除いた面積」（累年統計の注）。全国・滋賀県は収穫量累年統計（確報）、日野町は市町村別データ（加工統計）の「作付面積」。市町村別データの滋賀県の計は、毎年、累年統計の子実用と同じ数（kakunin/kome-hyo.tsv）。主食用の作付面積とは別の数", "ha", TOKI, "日野町（平成27年産～令和7年産）、滋賀県・全国（昭和33年産～令和7年産）")
kk("kome-sakuzuke-shushoku", "水稲の主食用作付面積", "作物統計調査の主食用作付面積。「青刈り面積を含めた水稲全体の作付面積から、備蓄米、加工用米、新規需要米等の作付面積を除いた面積」（平成20年産以降。累年統計の注）。全国の平成16～19年産は資料の出どころが違う（注）ので持たない。市町村別は無い", "ha", TOKI, "滋賀県・全国（平成20年産～令和7年産）")
kk("kome-tanshu", "水稲の10a当たり収量（ふるい目幅1.70mm）", "作物統計調査の収穫期の10a当たり収量。ふるい目幅1.70mmで選別した玄米の重量。日野町は市町村別データの「10a当たり収量」（滋賀県の計が累年統計の1.70mmの値と同じ数）。生産者が使用しているふるい目幅の10a当たり収量（平成27年産から）とは別の数で、持っていない", "kg", TOKI, "日野町（平成27年産～令和7年産）、滋賀県・全国（昭和33年産～令和7年産）")
kk("kome-shukaku", "水稲の収穫量（子実用）", "作物統計調査の収穫量（子実用）。ふるい目幅1.70mmで選別した玄米の重量。日野町は市町村別データの「収穫量」。主食用の収穫量とは別の数", "t", TOKI, "日野町（平成27年産～令和7年産）、滋賀県・全国（昭和33年産～令和7年産）")
kk("kome-shukaku-shushoku", "水稲の収穫量（主食用（生産者ふるい下米含む））", "作物統計調査の収穫量（主食用（生産者ふるい下米含む））。ふるい目幅1.70mmで選別。主食用作付面積に10a当たり収量を掛けたもの（速報の表の⑥＝①×⑤）。累年統計の平成20～26年産は同じ列にある", "t", TOKI, "滋賀県・全国（平成20年産～令和7年産）")
kk("kome-sakkyo", "水稲の作況指数（収穫期。生産者ふるい目幅ベース）", "作況指数（10a当たり平年収量に対する10a当たり収量の比率）。平成27年産以降は生産者が使用しているふるい目幅ベース（累年統計の注）。生産者が使用しているふるい目幅の決め方は令和2年産から変わった（全国農業地域ごと→都道府県ごと）。令和7年産は欄が「…」。令和8年産の速報には作況指数の欄が無く、作況単収指数がある（持っていない）", "", TOKI, "滋賀県・全国（平成27年産～令和7年産）")
kk("kome-sakkyo-170", "水稲の作況指数（収穫期。1.70mmベース）", "作況指数のうち、1.70mmのふるい目幅で選別された玄米を基に算出したもの（昭和33年産～平成26年産。全国の注では昭和23年産から）。平成27年産以降の作況指数とは基準が違う", "", TOKI, "滋賀県・全国（昭和33年産～平成26年産）")
for k, nm, src in (("kome-sakuzuke-sokuho", "水稲の作付面積（子実用）（速報）", "⑦"), ("kome-sakuzuke-shushoku-sokuho", "水稲の作付面積（主食用）（速報）", "①"),
                   ("kome-tanshu-sokuho", "水稲の10ａ当たり収量（ふるい目幅1.70mm）（速報）", "⑤"), ("kome-shukaku-sokuho", "水稲の収穫量（子実用）（速報）", "⑧"),
                   ("kome-shukaku-shushoku-sokuho", "水稲の収穫量（主食用（生産者ふるい下米含む））（速報）", "⑥")):
    kk(k, nm, f"「令和８年産水陸稲の収穫量」（e-Stat の項目の字は「統計表（速報）」）の統計表１の{src}の欄。確定した数値は令和９年２月に掲載の予定（利用上の注意）で、確定したら累年統計の項目（-sokuho の無い id）に入る。確定値とは別の項目として持つ",
       {"⑦": "ha", "①": "ha", "⑤": "kg", "⑧": "t", "⑥": "t"}[src], "年産。最新の年産だけ", "滋賀県・全国（令和8年産）")
for k, nm, src, hani in (("kome-tanshu-yoso", "水稲の10ａ当たり予想収量（ふるい目幅1.70mm）", "⑤", "9月25日現在・10月25日現在"),
                         ("kome-shukaku-shushoku-yoso", "水稲の予想収穫量（主食用（生産者ふるい下米含む））", "⑥", "9月25日現在・10月25日現在"),
                         ("kome-shukaku-yoso", "水稲の予想収穫量（子実用）", "⑧", "10月25日現在（9月25日現在の表には欄が無い）")):
    kk(k, nm, f"「令和８年産水稲の作付面積及び○月○日現在の予想収穫量」の統計表の{src}の欄。収穫を終えていない地域は推定を含む（利用上の注意）。時点（jiten）に「○月○日現在」を書く", {"⑤": "kg", "⑥": "t", "⑧": "t"}[src], "年産と予想の時点", f"滋賀県・全国（令和8年産 {hani}）")
kk("kome-kakaku-zen", "米の相対取引価格 全銘柄平均（年産の通年平均）", "農林水産省「米の相対取引価格」の年産別平均価格（通年平均）の「全銘柄平均」。主食用１等、円／玄米60Kg（税込）。出荷業者と卸売業者等との主食用の相対取引契約の価格（運賃、包装代、消費税を含む）。通年平均は出回りから生産年の翌年10月まで。全銘柄平均は前年産検査数量ウェイトで加重平均（平成29年産以降の PDF の注。平成27・28年産は注を確認していない）。消費税の率の扱いが年産で違う（注３）", "円／玄米60kg", "年産（通年平均）", "全国（平成27年産～令和7年産）")
for mg, k in MEIGARA.items():
    yy = SEEN.get(mg, [])
    kk(f"kome-kakaku-shiga-{k}", f"米の相対取引価格 滋賀 {mg}（年産の通年平均）", f"同じ表の産地「滋賀」・品種銘柄「{mg}」の価格。主食用１等、円／玄米60Kg（税込）。報告の対象の銘柄は年産で違い、表に行の無い年産がある", "円／玄米60kg", "年産（通年平均）",
       f"滋賀県産（表に行がある年産：{gengo(min(yy))}産～{gengo(max(yy))}産のうち {len(yy)} 年産）" if yy else "滋賀県産（行が無い）")
ids = {r["suji"] for r in atai}
for r in K:
    if r["id"] not in ids: stop(f"項目 {r['id']} に値の行が無い")
for s in ids:
    if s not in {r["id"] for r in K}: stop(f"値の項目 {s} が項目の表に無い")

# =====================================================================
def write(path, data, cols=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for r in data:
        for k, v in r.items():
            if any(ch in str(v) for ch in "\t\n\r"): stop(f"値に区切りの字がある {k} {v!r}")
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols or list(data[0].keys()), delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar=None)
        w.writeheader(); w.writerows(data)
# 前からあるファイル（id と sha256 が同じ）は、取得した日と確認した日を残す
pm = os.path.join(OUT, "data", "shutten", "kome.tsv"); mae = {}
if os.path.exists(pm):
    for r in csv.DictReader(open(pm, encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE): mae[(r["id"], r["sha256"])] = r
furui = {}
for r in shutten:
    if (r["id"], r["sha256"]) in mae: m = mae[(r["id"], r["sha256"])]; r["shutoku"], r["joken"] = m["shutoku"], m["joken"]; furui[r["id"]] = m["shutoku"]
for r in atai:
    if r["shiryo"] in furui: r["kakunin"] = furui[r["shiryo"]]
shurui.tsukeru(atai, shutten)
write(os.path.join(OUT, "data", "atai", "kome.tsv"), shurui.atai_retsu(atai))
write(os.path.join(OUT, "data", "shutten", "kome.tsv"), shutten)
write(os.path.join(OUT, "teigi", "komoku-kome.tsv"), K)
write(os.path.join(OUT, "kakunin", "kome-hyo.tsv"), hyo)
from collections import Counter
print("値の行", len(atai), "出典の行", len(shutten), "項目", len(K))
print("項目ごとの行", dict(Counter(r["suji"] for r in atai)))
print("地域ごとの行", dict(Counter(r["chiiki"] for r in atai)))
print("状態ごとの行", dict(Counter(r["jotai"] for r in atai)))
ng = [k for k in hyo if k["onaji"] == "違う"]
print(f"表どうしの照合：{len(hyo)}組、同じ {len(hyo) - len(ng)}、違う {len(ng)}")
for k in ng: print("   違う", k)
print("滋賀の銘柄が表にある年産", SEEN)
