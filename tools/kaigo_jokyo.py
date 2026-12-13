# 介護保険事業状況報告（月報・暫定版）の各年9月分から、第1号被保険者数と、第1号被保険者の認定者数を取り出す。
# 使い方：python3 -I -B tools/kaigo_jokyo.py <取得したファイルのフォルダ> <リポジトリの data フォルダ> <取得した日> [計画ライブラリの kenko-shokuiku4.json]
# 取得は tools/kaigo_jokyo_shutoku.py。取得した日は、台帳に前からあるファイル（sha256 が同じ）では、前の日付を残す。
# 数値は表の欄の字のまま持つ。割合は、資料に書かれた数値（全国。結果の概要）を数値の表（data/atai/）に、
# 資料の数値2つからツールが割った数値を計算した数値の表（data/keisan/）に持つ。
# 数値の表の shurui は、もとの資料の一覧の han の頭の字（tools/shurui.py）。
import sys, os, re, csv, hashlib, subprocess, unicodedata, openpyxl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shurui
from decimal import Decimal, ROUND_HALF_UP
DL, OUT, TORI = sys.argv[1], sys.argv[2], sys.argv[3]
BASE = "https://www.mhlw.go.jp/topics/kaigo/osirase/jigyo/m{yy}/{sub}/{fn}"
PAGE = "https://www.mhlw.go.jp/topics/kaigo/osirase/jigyo/m{yy}/{ym}.html"
def gengo(y):  # 西暦の年 → 資料の書き方の年
    if y >= 2020: return f"令和{y - 2018}年"
    if y == 2019: return "令和元年"
    return f"平成{y - 1988}年"
# 取得したフォルダにある各年3月分と9月分（概要の PDF がある月）を全部取る
NEN = {}
for fn in sorted(os.listdir(DL)):
    m = re.fullmatch(r"(\d\d)(03|09)a\.pdf", fn)
    if m: NEN[m.group(1) + m.group(2)] = (gengo(2000 + int(m.group(1))) + f"{int(m.group(2))}月末", 2000 + int(m.group(1)))
if not NEN: sys.exit("止めた：取得したファイルが無い")
_g = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "teigi", "yomi-gazo.tsv")
GAZO = list(csv.DictReader(open(_g, encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)) if os.path.exists(_g) else []
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def rows(p):
    if p.endswith(".xls"):
        import xlrd
        ws = xlrd.open_workbook(p).sheet_by_index(0)
        out = []
        for i in range(ws.nrows):
            r = []
            for c in ws.row(i):
                v = c.value
                if c.ctype == 2 and float(v).is_integer(): v = int(v)
                r.append(None if c.ctype in (0, 6) else v)
            out.append(r)
        return ws.name, out
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    return ws.title, [list(r) for r in ws.iter_rows(values_only=True)]
def ext(ym, tail):
    for e in (".xlsx", ".xls"):
        if os.path.exists(os.path.join(DL, f"{ym}-{tail}{e}")): return f"{ym}-{tail}{e}"
    stop(f"ファイルが無い {ym}-{tail}")
def s(c): return "" if c is None else str(c).replace("\n", "").replace("　", "").replace(" ", "")
def stop(m): sys.exit("止めた：" + m)
def find(rs, c0, c1=None):
    hit = [(i, r) for i, r in enumerate(rs, 1) if s(r[0]) == c0 and (c1 is None or s(r[1]) == c1)]
    if len(hit) != 1: stop(f"行が1つに決まらない {c0} {c1} {len(hit)}")
    return hit[0]
shutten, atai, keisan = [], [], []
def add_src(sid, name, yy, sub, fn, ym):
    p = os.path.join(DL, fn)
    shutten.append(dict(id=sid, name=name, hakkou="厚生労働省", page=PAGE.format(yy=yy, ym=ym),
        url=BASE.format(yy=yy, sub=sub, fn=fn), file=fn, bytes=os.path.getsize(p), sha256=sha(p), shutoku=TORI,
        joken="公共データ利用規約（第1.0版）に準拠（厚生労働省ホームページ「利用規約・リンク・著作権等」。" + TORI + " に確認）", han="暫定版"))
    return p
def put(suji, chiiki, ym, v, sid, basho, inyo, chu=""):  # 数値の表の行。shurui は書き出す前に tools/shurui.py で書く
    jiten, nendo = NEN[ym]
    atai.append(dict(suji=suji, chiiki=chiiki, jiten=jiten, nendo=nendo, atai=v, shurui="", jotai="数値がある",
                     shiryo=sid, basho=basho, inyo=inyo, kakunin=TORI, chu=chu))
def put_keisan(suji, chiiki, ym, v, sid, inyo, chu):  # 計算した数値の表の行。列は数値の表と同じで、shurui を置かない
    jiten, nendo = NEN[ym]
    keisan.append(dict(suji=suji, chiiki=chiiki, jiten=jiten, nendo=nendo, atai=v, jotai="数値がある",
                       shiryo=sid, basho="", inyo=inyo, kakunin=TORI, chu=chu))
def wari(a, b):  # ツールが割った数値。小数第1位に四捨五入
    return str((Decimal(a) * 100 / Decimal(b)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
for ym in sorted(NEN):
    yy = ym[:2]; vals = {}
    for kind, lab in (("h", "保険者別"), ("t", "都道府県別")):
        # 第1表
        sid1 = f"kaigo-jokyo-{ym}-{kind}1"
        p = add_src(sid1, f"介護保険事業状況報告（暫定）{NEN[ym][0][:-1]}分 {lab} 第１表 第１号被保険者数", yy, "xls", ext(ym, f"{kind}1"), ym)
        title, rs = rows(p)
        hd = [i for i, r in enumerate(rs) if any(s(c) == "当月末現在" for c in r)]
        if len(hd) != 1: stop(f"{ym}{kind}1 見出し")
        col = [j for j, c in enumerate(rs[hd[0]]) if s(c) == "当月末現在"][0]
        if not any(f"{int(ym[2:])}月末現在" in unicodedata.normalize("NFKC", s(c)) for c in rs[0]): stop(f"{ym}{kind}1 時点の字")
        targets = [("全国", "全国計", None)] + ([("日野町", "滋賀県", "日野町")] if kind == "h" else [("滋賀県", "滋賀県", None)])
        for chiiki, c0, c1 in targets:
            i, r = find(rs, c0, c1)
            v = r[col]
            if not isinstance(v, int): stop(f"{ym}{kind}1 {chiiki} 数でない {v!r}")
            vals[(kind, chiiki, "hi")] = v
            if not (kind == "t" and chiiki == "全国"):
                put("hihokensha-1go", chiiki, ym, str(v), sid1, f"シート「{title}」{i}行 {col+1}列（当月末現在）", (f"{s(r[0])} {s(r[1])} {v}" if kind == "h" else f"{s(r[0])} {v}").replace("  ", " "))
        # 第2-1表
        sid2 = f"kaigo-jokyo-{ym}-{kind}2-1"
        p = add_src(sid2, f"介護保険事業状況報告（暫定）{NEN[ym][0][:-1]}分 {lab} 第２－１表 要介護（要支援）認定者数 男女計", yy, "xls", ext(ym, f"{kind}2-1"), ym)
        title, rs = rows(p)
        hd = [i for i, r in enumerate(rs) if any(s(c) == "（再掲）第１号被保険者" for c in r)]
        if len(hd) != 1: stop(f"{ym}{kind}2-1 見出し")
        st = [j for j, c in enumerate(rs[hd[0]]) if s(c) == "（再掲）第１号被保険者"][0]
        col = st + 7
        subs = [rs[hd[0] + d] for d in (1, 2) if s(rs[hd[0] + d][st]) == "要支援１" and s(rs[hd[0] + d][col]) == "計"]
        if len(subs) != 1: stop(f"{ym}{kind}2-1 列の見出し")
        # 総数（第2号被保険者を含む）の「合計」の列。「総数」の見出しと「（再掲）第１号被保険者」の見出しの間に1つだけある
        hs = [j for j, c in enumerate(rs[hd[0]]) if s(c) == "総数"]
        if len(hs) != 1 or not hs[0] < st: stop(f"{ym}{kind}2-1 総数の見出し")
        gk = [j for j in range(hs[0], st) if s(subs[0][j]) == "合計"]
        if len(gk) != 1 or s(subs[0][hs[0]]) != "要支援１": stop(f"{ym}{kind}2-1 合計の見出し")
        cs = gk[0]
        for chiiki, c0, c1 in targets:
            i, r = find(rs, c0, c1)
            w = r[cs]
            if not isinstance(w, int): stop(f"{ym}{kind}2-1 {chiiki} 合計が数でない")
            vals[(kind, chiiki, "sosu")] = w
            if not (kind == "t" and chiiki == "全国"):
                put("ninteisha-sosu", chiiki, ym, str(w), sid2, f"シート「{title}」{i}行 {cs+1}列（総数 合計）", (f"{s(r[0])} {s(r[1])} …合計 {w}" if kind == "h" else f"{s(r[0])} …合計 {w}").replace("  ", " "))
            v = r[col]
            if not isinstance(v, int): stop(f"{ym}{kind}2-1 {chiiki} 数でない")
            vals[(kind, chiiki, "nin")] = v
            if not (kind == "t" and chiiki == "全国"):
                put("ninteisha-1go", chiiki, ym, str(v), sid2, f"シート「{title}」{i}行 {col+1}列（（再掲）第１号被保険者 計）", (f"{s(r[0])} {s(r[1])} …計 {v}" if kind == "h" else f"{s(r[0])} …計 {v}").replace("  ", " "))
    # 全国の値が、保険者別と都道府県別の表で同じか
    for k in ("hi", "nin", "sosu"):
        if vals[("h", "全国", k)] != vals[("t", "全国", k)]: stop(f"{ym} 全国計が2つの表で違う {k}")
    # 結果の概要（全国の割合。資料に書かれた値）
    sida = f"kaigo-jokyo-{ym}-gaiyo"
    p = add_src(sida, f"介護保険事業状況報告の概要（{NEN[ym][0][:-1]}暫定版）", yy, "dl", f"{ym}a.pdf", ym)
    txt = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True).stdout
    m = re.findall(r"第１号被保険者に対する６５歳以上の認定者数の割合は、(約?)([０-９0-9.．]+)％となっている。", txt)
    if len(m) == 1:
        line = [l.strip() for l in txt.splitlines() if "認定者数の割合は" in l][0]
        put("ninteiritsu-1go", "全国", ym, unicodedata.normalize("NFKC", m[0][1]), sida, "1ページ「２．要介護（要支援）認定者数」", line, "資料の字は全角・「約」つき" if m[0][0] else "資料の字は全角・「約」なし")
    elif len(m) == 0 and "第１号被保険者数は" not in txt:
        # 文字が取れないページ。画像からの読みの表（teigi/yomi-gazo.tsv）に、2回の読みが一致した行があれば、その値を持つ
        g = [r for r in GAZO if r["shiryo"] == sida]
        if len(g) == 1 and g[0]["yomi1"] == g[0]["yomi2"] and re.fullmatch(r"約?[0-9.]+%", g[0]["yomi1"]):
            put("ninteiritsu-1go", "全国", ym, re.sub(r"[約%]", "", g[0]["yomi1"]), sida, "1ページ「２．要介護（要支援）認定者数」（画像）", g[0]["yomi1"], "文字が取れないページ。ページの画像から2回読み、一致した値（teigi/yomi-gazo.tsv）")
        else:
            put("ninteiritsu-1go", "全国", ym, "", sida, "1ページ", "", "pdftotext で1ページの文字が取れない。画像からの読みが無いか、2回の読みが分かれた")
            atai[-1]["jotai"] = "調べた範囲に見つからない"
    else: stop(f"{ym} 概要の割合の文")
    for chiiki, kind in (("全国", "h"), ("滋賀県", "t"), ("日野町", "h")):
        a, b = vals[(kind, chiiki, "nin")], vals[(kind, chiiki, "hi")]
        put_keisan("ninteiritsu-1go", chiiki, ym, wari(a, b), f"kaigo-jokyo-{ym}-{kind}2-1；kaigo-jokyo-{ym}-{kind}1", f"{a} ÷ {b} × 100", "資料に書かれた値ではない。小数第1位に四捨五入")
        c = vals[(kind, chiiki, "sosu")]
        put_keisan("ninteiritsu-sosu", chiiki, ym, wari(c, b), f"kaigo-jokyo-{ym}-{kind}2-1；kaigo-jokyo-{ym}-{kind}1", f"{c} ÷ {b} × 100", "資料に書かれた値ではない。小数第1位に四捨五入。分子は第2号被保険者を含む")
# 前からあるファイルは、取得した日と確認した日を残す
mae = {}
pm = os.path.join(OUT, "shutten", "kaigo-jokyo.tsv")
if os.path.exists(pm):
    for r in csv.DictReader(open(pm, encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE): mae[(r["id"], r["sha256"])] = r
furui = {}
for r in shutten:
    k = (r["id"], r["sha256"])
    if k in mae: r["shutoku"], r["joken"] = mae[k]["shutoku"], mae[k]["joken"]; furui[r["id"]] = r["shutoku"]
for r in atai + keisan:
    ids = r["shiryo"].split("；")
    if all(i in furui for i in ids): r["kakunin"] = max(furui[i] for i in ids)
shurui.tsukeru(atai, shutten)
for sub, data in (("atai", shurui.atai_retsu(atai)), ("keisan", shurui.keisan_retsu(keisan)), ("shutten", shutten)):
    os.makedirs(os.path.join(OUT, sub), exist_ok=True)
    with open(os.path.join(OUT, sub, "kaigo-jokyo.tsv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(data)
print("数値の行", len(atai), "計算した数値の行", len(keisan), "もとの資料の行", len(shutten))
# 検査：ツールが割った全国の数値が、結果の概要の数値と同じか
ng = 0
for yy in sorted(NEN):
    a = [r["atai"] for r in atai if r["suji"] == "ninteiritsu-1go" and r["chiiki"] == "全国" and r["jiten"] == NEN[yy][0]]
    k = [r["atai"] for r in keisan if r["suji"] == "ninteiritsu-1go" and r["chiiki"] == "全国" and r["jiten"] == NEN[yy][0]]
    if len(a) != 1 or len(k) != 1: stop(f"{NEN[yy][0]} 全国の行が1つに決まらない")
    if a[0] == "": print(NEN[yy][0], "全国 資料の数値なし ツール", k[0]); continue
    ok = a[0] == k[0]; ng += not ok
    print(NEN[yy][0], "全国 資料", a[0], "ツール", k[0], "同じ" if ok else "違う")
print("違う数", ng)

# 検査：計画ライブラリの表（健康づくり・食育計画（第4期）16ページ）と同じか。計画の JSON は読むだけ
if len(sys.argv) > 4:
    import json
    d = json.load(open(sys.argv[4], encoding="utf-8"))
    tb = [b for tab in d["tabs"] for b in tab["blocks"] if b.get("title", "").startswith("要介護認定率の推移")]
    if len(tb) != 1: stop("計画の表が1つに決まらない")
    chigai = 0; n = 0
    for row in tb[0]["rows"]:
        for chiiki, v in zip(tb[0]["head"][1:], row[1:]):
            mine = [r["atai"] for r in keisan if r["suji"] == "ninteiritsu-1go" and r["chiiki"] == chiiki and r["jiten"] == row[0] + "9月末"]
            if len(mine) != 1: stop(f"照合する相手が無い {row[0]} {chiiki}")
            n += 1; same = Decimal(mine[0]) == Decimal(str(v)); chigai += not same
            if not same: print("計画と違う", row[0], chiiki, "計画", v, "ツール", mine[0])
    print("計画の表と照合した数", n, "違う数", chigai)
