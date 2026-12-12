# 介護保険事業状況報告（月報・暫定版）の各年9月分から、第1号被保険者数と、第1号被保険者の認定者数を取り出す。
# 使い方：python3 -B tools/kaigo_jokyo.py <取得したファイルのフォルダ> <出力のフォルダ> <取得した日> [計画ライブラリの kenko-shokuiku4.json]
# 取得するファイルの URL は data/shutten.tsv の url の列にある。
# 値は表の欄の字のまま持つ。割合は、資料に書かれた値（全国。結果の概要）と、ツールが割った値を、種類を分けて持つ。
import sys, os, re, csv, hashlib, subprocess, unicodedata, openpyxl
from decimal import Decimal, ROUND_HALF_UP
DL, OUT, TORI = sys.argv[1], sys.argv[2], sys.argv[3]
BASE = "https://www.mhlw.go.jp/topics/kaigo/osirase/jigyo/m{yy}/{sub}/{fn}"
PAGE = "https://www.mhlw.go.jp/topics/kaigo/osirase/jigyo/m{yy}/{ym}.html"
NEN = {"15": ("平成27年9月末", 2015), "16": ("平成28年9月末", 2016), "17": ("平成29年9月末", 2017), "18": ("平成30年9月末", 2018), "19": ("令和元年9月末", 2019),
       "20": ("令和2年9月末", 2020), "21": ("令和3年9月末", 2021), "22": ("令和4年9月末", 2022),
       "23": ("令和5年9月末", 2023), "24": ("令和6年9月末", 2024), "25": ("令和7年9月末", 2025)}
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
shutten, atai = [], []
def add_src(sid, name, yy, sub, fn, ym):
    p = os.path.join(DL, fn)
    shutten.append(dict(id=sid, name=name, hakkou="厚生労働省", page=PAGE.format(yy=yy, ym=ym),
        url=BASE.format(yy=yy, sub=sub, fn=fn), file=fn, bytes=os.path.getsize(p), sha256=sha(p), shutoku=TORI,
        joken="公共データ利用規約（第1.0版）に準拠（厚生労働省ホームページ「利用規約・リンク・著作権等」。" + TORI + " に確認）", han="暫定版"))
    return p
def put(suji, chiiki, yy, v, shurui, sid, basho, inyo, chu=""):
    jiten, nendo = NEN[yy]
    atai.append(dict(suji=suji, chiiki=chiiki, jiten=jiten, nendo=nendo, atai=v, shurui=shurui, jotai="数値がある",
                     shiryo=sid, basho=basho, inyo=inyo, kakunin=TORI, chu=chu))
def wari(a, b):  # ツールが割った値。小数第1位に四捨五入
    return str((Decimal(a) * 100 / Decimal(b)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
for yy in sorted(NEN):
    ym = yy + "09"; vals = {}
    for kind, lab in (("h", "保険者別"), ("t", "都道府県別")):
        # 第1表
        sid1 = f"kaigo-jokyo-{ym}-{kind}1"
        p = add_src(sid1, f"介護保険事業状況報告（暫定）{NEN[yy][0][:-1]}分 {lab} 第１表 第１号被保険者数", yy, "xls", ext(ym, f"{kind}1"), ym)
        title, rs = rows(p)
        hd = [i for i, r in enumerate(rs) if any(s(c) == "当月末現在" for c in r)]
        if len(hd) != 1: stop(f"{ym}{kind}1 見出し")
        col = [j for j, c in enumerate(rs[hd[0]]) if s(c) == "当月末現在"][0]
        if not any("9月末現在" in unicodedata.normalize("NFKC", s(c)) for c in rs[0]): stop(f"{ym}{kind}1 時点の字")
        targets = [("全国", "全国計", None)] + ([("日野町", "滋賀県", "日野町")] if kind == "h" else [("滋賀県", "滋賀県", None)])
        for chiiki, c0, c1 in targets:
            i, r = find(rs, c0, c1)
            v = r[col]
            if not isinstance(v, int): stop(f"{ym}{kind}1 {chiiki} 数でない {v!r}")
            vals[(kind, chiiki, "hi")] = v
            if not (kind == "t" and chiiki == "全国"):
                put("hihokensha-1go", chiiki, yy, str(v), "資料の値", sid1, f"シート「{title}」{i}行 {col+1}列（当月末現在）", (f"{s(r[0])} {s(r[1])} {v}" if kind == "h" else f"{s(r[0])} {v}").replace("  ", " "))
        # 第2-1表
        sid2 = f"kaigo-jokyo-{ym}-{kind}2-1"
        p = add_src(sid2, f"介護保険事業状況報告（暫定）{NEN[yy][0][:-1]}分 {lab} 第２－１表 要介護（要支援）認定者数 男女計", yy, "xls", ext(ym, f"{kind}2-1"), ym)
        title, rs = rows(p)
        hd = [i for i, r in enumerate(rs) if any(s(c) == "（再掲）第１号被保険者" for c in r)]
        if len(hd) != 1: stop(f"{ym}{kind}2-1 見出し")
        st = [j for j, c in enumerate(rs[hd[0]]) if s(c) == "（再掲）第１号被保険者"][0]
        col = st + 7
        subs = [rs[hd[0] + d] for d in (1, 2) if s(rs[hd[0] + d][st]) == "要支援１" and s(rs[hd[0] + d][col]) == "計"]
        if len(subs) != 1: stop(f"{ym}{kind}2-1 列の見出し")
        for chiiki, c0, c1 in targets:
            i, r = find(rs, c0, c1)
            v = r[col]
            if not isinstance(v, int): stop(f"{ym}{kind}2-1 {chiiki} 数でない")
            vals[(kind, chiiki, "nin")] = v
            if not (kind == "t" and chiiki == "全国"):
                put("ninteisha-1go", chiiki, yy, str(v), "資料の値", sid2, f"シート「{title}」{i}行 {col+1}列（（再掲）第１号被保険者 計）", (f"{s(r[0])} {s(r[1])} …計 {v}" if kind == "h" else f"{s(r[0])} …計 {v}").replace("  ", " "))
    # 全国の値が、保険者別と都道府県別の表で同じか
    for k in ("hi", "nin"):
        if vals[("h", "全国", k)] != vals[("t", "全国", k)]: stop(f"{ym} 全国計が2つの表で違う {k}")
    # 結果の概要（全国の割合。資料に書かれた値）
    sida = f"kaigo-jokyo-{ym}-gaiyo"
    p = add_src(sida, f"介護保険事業状況報告の概要（{NEN[yy][0][:-1]}暫定版）", yy, "dl", f"{ym}a.pdf", ym)
    txt = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True).stdout
    m = re.findall(r"第１号被保険者に対する６５歳以上の認定者数の割合は、約([０-９0-9.．]+)％となっている。", txt)
    if len(m) == 1:
        line = [l.strip() for l in txt.splitlines() if "認定者数の割合は" in l][0]
        put("ninteiritsu-1go", "全国", yy, unicodedata.normalize("NFKC", m[0]), "資料の値", sida, "1ページ「２．要介護（要支援）認定者数」", line, "資料の字は全角・「約」つき")
    elif len(m) == 0 and "第１号被保険者数は" not in txt:
        put("ninteiritsu-1go", "全国", yy, "", "資料の値", sida, "1ページ", "", "pdftotext で1ページの文字が取れない。画像は読んでいない")
        atai[-1]["jotai"] = "調べた範囲に見つからない"
    else: stop(f"{ym} 概要の割合の文")
    for chiiki, kind in (("全国", "h"), ("滋賀県", "t"), ("日野町", "h")):
        a, b = vals[(kind, chiiki, "nin")], vals[(kind, chiiki, "hi")]
        put("ninteiritsu-1go", chiiki, yy, wari(a, b), "ツールが割った値", f"kaigo-jokyo-{ym}-{kind}2-1；kaigo-jokyo-{ym}-{kind}1", "", f"{a} ÷ {b} × 100", "資料に書かれた値ではない。小数第1位に四捨五入")
os.makedirs(OUT, exist_ok=True)
for fn, data in (("atai.tsv", atai), ("shutten.tsv", shutten)):
    with open(os.path.join(OUT, fn), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(data)
print("値の行", len(atai), "出典の行", len(shutten))
# 検査：ツールが割った全国の値が、結果の概要の値と同じか
ng = 0
for yy in NEN:
    a = [r for r in atai if r["suji"] == "ninteiritsu-1go" and r["chiiki"] == "全国" and r["nendo"] == NEN[yy][1]]
    d = {r["shurui"]: r["atai"] for r in a}
    if d["資料の値"] == "": print(NEN[yy][0], "全国 資料の値なし ツール", d["ツールが割った値"]); continue
    ok = d["資料の値"] == d["ツールが割った値"]; ng += not ok
    print(NEN[yy][0], "全国 資料", d["資料の値"], "ツール", d["ツールが割った値"], "同じ" if ok else "違う")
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
            mine = [r["atai"] for r in atai if r["suji"] == "ninteiritsu-1go" and r["chiiki"] == chiiki and r["jiten"] == row[0] + "9月末" and r["shurui"] == "ツールが割った値"]
            if len(mine) != 1: stop(f"照らす相手が無い {row[0]} {chiiki}")
            n += 1; same = Decimal(mine[0]) == Decimal(str(v)); chigai += not same
            if not same: print("計画と違う", row[0], chiiki, "計画", v, "ツール", mine[0])
    print("計画の表と照らした数", n, "違う数", chigai)
