# 人口動態統計（厚生労働省）の出生数・死亡数・合計特殊出生率の表を取得する。標準ライブラリだけ。1秒に1件以内。
# 使い方：python3 -I tools/jinko-dotai_shutoku.py <保存するフォルダ> [--ichiran <一覧の結果の TSV>]
# e-Stat（政府統計の総合窓口）のファイルの一覧のページで、表の題の字と、その表のダウンロードのリンク（統計表ID）が
# 1組だけあることを確認してから取る。厚生労働省のページは、リンクの字と URL の形が1つだけあることを確認してから取る。
# API（アプリケーションID が要るもの）は使わない。すでにフォルダにあるファイルは取らない。
import sys, os, re, time, html, urllib.request

E = "https://www.e-stat.go.jp"
M = "https://www.mhlw.go.jp"
# 人口動態調査（確定数）の一覧。tclass3：000001053063 総覧、000001053064 出生
KAKUTEI = E + "/stat-search/files?page=1&layout=datalist&cycle=7&toukei=00450011&tstat=000001028897&tclass1=000001053058&tclass2=000001053061&tclass3={c3}&tclass4val=0&year={y}0&month=0&result_back=1"
# 人口動態統計特殊報告（人口動態保健所・市区町村別統計）の一覧
HOKEN = E + "/stat-search/files?page=1&layout=datalist&toukei=00450013&tstat={tstat}&cycle={cycle}&tclass1val=0"
NENGAI = M + "/toukei/saikin/hw/jinkou/geppo/nengai{yy}/index.html"

def wa(y):
    return f"令和{y - 2018}" if y >= 2019 else f"平成{y - 1988}"

# e-Stat：保存する名前、一覧のページ、一覧にある題の字（すべてを含むこと）、fileKind（0 Excel・1 CSV・2 PDF）
HYO = []
for nm, c3, dai in (
    ("k2025-4-1", "000001053064", ["4-1", "年次別にみた出生数・出生率（人口千対）・出生性比及び合計特殊出生率"]),
    ("k2025-4-3", "000001053064", ["4-3", "都道府県別にみた年次別出生数"]),
    ("k2025-4-5", "000001053064", ["4-5", "都道府県別にみた年次別合計特殊出生率"]),
    ("k2025-3-2-1", "000001053063", ["3-2-1", "年次別にみた人口動態総覧"]),
):
    HYO.append((nm, KAKUTEI.format(c3=c3, y=2025), dai, "1"))
for y in range(2015, 2026):
    # 中巻 総覧 第２表（滋賀県）。題の字は年によって違う（平成27〜29年「人口動態総覧,都道府県;保健所･市区町村別」、それ以後「人口動態総覧（件数），都道府県・市部－郡部－保健所－市区町村別」）
    HYO.append((f"k{y}-chu2-25", KAKUTEI.format(c3="000001053063", y=y), ["人口動態総覧", "市区町村別", "25 滋賀県"], "1"))
for nm, ts, cyc, dai in (
    ("hoken-h30r04-2", "000001217081", "7", ["合計特殊出生率・母の年齢階級別出生率，都道府県・保健所・市区町村別"]),
    ("hoken-h2529-2", "000001143831", "7", ["合計特殊出生率・母の年齢階級別出生率，都道府県・保健所・市区町村別"]),
    ("hoken-h2024-2", "000001063680", "0", ["合計特殊出生率・母の年齢階級別出生率, 都道府県・保健所・市区町村別"]),
):
    HYO.append((nm, HOKEN.format(tstat=ts, cycle=cyc), dai, "0"))
# 厚生労働省：保存する名前、ページ、ページの題に要る字、リンクの URL の形、リンクの字
MHLW = []
for y in range(2015, 2026):
    yy = f"{y % 100:02d}"
    MHLW.append((f"g{y}-toukeihyou", NENGAI.format(yy=yy), ["人口動態統計月報年計（概数）の概況"], r"[^\"]*toukeihyou[^\"]*\.xlsx?", "統計表"))
MHLW.append(("k2025-cho", M + "/toukei/saikin/hw/jinkou/kakutei25/index.html", ["人口動態統計（確定数）の概況"], r"dl/01_cho\.pdf", "調査の概要"))
MHLW.append(("g2025-tyousa", NENGAI.format(yy="25"), ["人口動態統計月報年計（概数）の概況"], r"dl/tyousa\.pdf", "調査の概要"))

UA = {"User-Agent": "hino-tokei"}

def get(url):
    time.sleep(1.1)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
        return r.read(), r.headers.get("Content-Disposition", "")

def norm(s):
    return re.sub(r"\s+", " ", s).strip()

def items(page):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    out = []
    for blk in re.split(r"(?=表番号)", html.unescape(t))[1:]:
        txt = norm(re.sub(r"<[^>]+>", " ", blk))
        ids = set(re.findall(r"file-download\?statInfId=(\d+)&(?:amp;)?fileKind=(\d)", blk))
        kokai = re.search(r"公開（更新）日 (\d{4}-\d{2}-\d{2})", txt)
        out.append((txt[:400], ids, kokai.group(1) if kokai else ""))
    return out

def dec(b):
    for enc in ("utf-8", "cp932"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    sys.exit("止めた：ページの字の形がわからない")

def ext(b, cd):
    m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd)
    if m and "." in m.group(1): return os.path.splitext(m.group(1))[1].lower(), m.group(1)
    if b[:4] == b"PK\x03\x04": return ".xlsx", ""
    if b[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1": return ".xls", ""
    if b[:4] == b"%PDF": return ".pdf", ""
    sys.exit("止めた：ファイルの形がわからない")

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    ichiran = sys.argv[sys.argv.index("--ichiran") + 1] if "--ichiran" in sys.argv else None
    rec = []  # 一覧で見た字：名前、一覧のページ、題、統計表ID、fileKind、公開（更新）日、保存した名前
    pages = {}
    for name, lst, dai, kind in HYO:
        if lst not in pages: pages[lst] = items(dec(get(lst)[0]))
        hit = [(txt, ids, k) for txt, ids, k in pages[lst] if all(d in txt for d in dai)]
        # 題の字の「4-1」などの表番号は、表番号の欄の字と同じであること
        hit = [h for h in hit if not re.match(r"\d", dai[0]) or h[0].startswith(f"表番号 {dai[0]} ")]
        if len(hit) != 1:
            sys.exit(f"止めた：一覧のページで {dai} の項目が1つに決まらない（{len(hit)}）{lst}")
        txt, ids, kokai = hit[0]
        sid = [i for i, k in ids if k == kind]
        if len(sid) != 1: sys.exit(f"止めた：{dai} の fileKind={kind} のリンクが1つに決まらない {ids}")
        sid = sid[0]
        have = [f for f in os.listdir(out) if os.path.splitext(f)[0] == name]
        if have:
            rec.append((name, lst, txt, sid, kind, kokai, have[0], "")); continue
        b, cd = get(E + f"/stat-search/file-download?statInfId={sid}&fileKind={kind}")
        e, orig = ext(b, cd)
        p = os.path.join(out, name + e); open(p, "wb").write(b)
        rec.append((name, lst, txt, sid, kind, kokai, name + e, orig)); print("取得", name, sid, len(b), orig)
    for name, page, need, pat, ji in MHLW:
        if page not in pages: pages[page] = dec(get(page)[0])
        t = pages[page]
        title = norm(html.unescape(re.search(r"<title>(.*?)</title>", t, re.S).group(1)))
        if not all(n in title for n in need): sys.exit(f"止めた：{page} の題に {need} が無い（{title}）")
        links = [(h, norm(html.unescape(re.sub(r"<[^>]+>", "", x)))) for h, x in re.findall(r"<a[^>]+href=\"(" + pat + r")\"[^>]*>(.*?)</a>", t, re.S)]
        links = sorted({(h, x) for h, x in links if ji in x})
        if len({h for h, _ in links}) != 1: sys.exit(f"止めた：{page} で {ji} のリンクが1つに決まらない {links}")
        href = links[0][0]
        url = href if href.startswith("http") else page.rsplit("/", 1)[0] + "/" + href
        have = [f for f in os.listdir(out) if os.path.splitext(f)[0] == name]
        if have:
            rec.append((name, page, title, url, "", "", have[0], "")); continue
        b, cd = get(url)
        e = os.path.splitext(href)[1].lower()
        p = os.path.join(out, name + e); open(p, "wb").write(b)
        rec.append((name, page, title, url, "", "", name + e, os.path.basename(href))); print("取得", name, url, len(b))
    if ichiran:
        with open(ichiran, "w", encoding="utf-8") as f:
            f.write("name\tpage\tdai\tid\tkind\tkokai\tfile\torig\n")
            for r in rec: f.write("\t".join(str(x).replace("\t", " ") for x in r) + "\n")
