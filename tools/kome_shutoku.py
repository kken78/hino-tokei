# 米の生産（作物統計調査の水稲）と価格（米の相対取引価格）のファイルを取得する。標準ライブラリだけ。1秒に1件以内。
# 使い方：python3 -I tools/kome_shutoku.py <保存するフォルダ>
# e-Stat：ファイルの一覧のページに、題の字とその統計表ID が1組だけあることを確かめてから取る。API（アプリケーションID が要るもの）は使わない。
# 農林水産省：掲載ページに、年産の字のリンクと、そのすぐ後の Excel のリンクが1組だけあることを確かめてから取る。
# すでにフォルダにあるファイルは取らない。
import sys, os, re, time, html, urllib.request

E = "https://www.e-stat.go.jp"
ES = E + "/stat-search/files?page={p}&toukei=00500215&tstat=000001013427&{q}"
Q_RUINEN = "cycle=0&tclass1=000001032288&tclass2=000001034728&layout=datalist&tclass3val=0"
Q_MUNI = "cycle=7&tclass1=000001033085&tclass2={c}&layout=datalist&tclass3val=0"
Q_SOKU = "cycle=7&tclass1=000001032288&tclass2=000001032292&tclass3={c}&layout=datalist&tclass4val=0"
M = "https://www.maff.go.jp/j/seisan/keikaku/soukatu/"
M_KAKO = M + "kakaku.html"

# e-Stat：保存する名前、統計表ID、fileKind、一覧のページの条件、一覧の中の字（すべてが1つの項目の中にあること）
ESTAT = [
    ("ruinen-zenkoku", "000040433903", 0, Q_RUINEN, ["収穫量累年統計 水稲 全国(明治16年～令和7年)"]),
    ("ruinen-shiga", "000040434158", 0, Q_RUINEN, ["収穫量累年統計 水稲 滋賀(昭和33年～令和7年)"]),
    ("yoso-2609", "000040463685", 0, Q_SOKU.format(c="000001244318"), ["統計表（速報）"]),
    ("yoso-2610", "000040463686", 0, Q_SOKU.format(c="000001244319"), ["統計表（速報）"]),
    ("sokuho-2612", "000040463687", 0, Q_SOKU.format(c="000001244320"), ["統計表（速報）"]),
]
# 一覧のページの題（R8 の3つは、項目の字が「統計表（速報）」だけなので、ページの中の題の字も確かめる）
PAGE_DAI = {
    "yoso-2609": "令和８年産水稲の作付面積及び９月25日現在の予想収穫量",
    "yoso-2610": "令和８年産水稲の作付面積及び10月25日現在の予想収穫量",
    "sokuho-2612": "令和８年産水陸稲の収穫量",
}
# 市町村別データ（各年産）：年、一覧の tclass2、水稲 滋賀県の統計表ID、概要（利用者のために）の PDF の統計表ID と字
MUNI = [
    (2015, "000001079196", "000031374720", "000031362595", "利用者のために"),
    (2016, "000001095775", "000031569020", "000031568906", "調査の概要"),
    (2017, "000001112376", "000031676965", "000031673322", "調査の概要"),
    (2018, "000001125855", "000031799150", "000031799076", "調査の概要"),
    (2019, "000001137546", "000031914027", "000031914001", "調査の概要"),
    (2020, "000001150752", "000032060376", "000032060282", "調査の概要"),
    (2021, "000001163026", "000032172548", "000032172474", "調査の概要"),
    (2022, "000001201820", "000040022274", "000040022200", "調査の概要"),
    (2023, "000001214642", "000040145083", "000040145009", "調査の概要"),
    (2024, "000001226161", "000040250227", "000040250113", "調査の概要"),
    (2025, "000001241317", "000040423038", "000040423012", "調査の概要"),
]
for y, c, sid, gid, gji in MUNI:
    ESTAT.append((f"muni-{y}", sid, 0, Q_MUNI.format(c=c), ["表番号 2 水稲", "滋賀県", f"調査年月 {y}年"]))
    ESTAT.append((f"muni-gaiyo-{y}", gid, 2, Q_MUNI.format(c=c), [gji, f"調査年月 {y}年", "PDF"]))
# 農林水産省「過去に公表した米の相対取引価格・数量」の、年産ごとの通年平均：保存する名前、リンクの字の始まり、PDF のパス、Excel のパス
NENSAN = [("平成27年産", 2015), ("平成28年産", 2016), ("平成29年産", 2017), ("平成30年産", 2018), ("令和元年産", 2019),
          ("令和2年産", 2020), ("令和3年産", 2021), ("令和4年産", 2022), ("令和5年産", 2023), ("令和6年産", 2024), ("令和7年産", 2025)]
UA = {"User-Agent": "hino-tokei"}

def get(url):
    time.sleep(1.1)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read(), r.headers.get("Content-Disposition", "")

def items(page):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    out = []
    for blk in t.split('class="stat-dataset_list-item"')[1:]:
        txt = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", blk)))
        ids = set(re.findall(r"file-download\?statInfId=(\d+)&(?:amp;)?fileKind=\d", blk))
        out.append((txt, ids))
    return t, out

def ext(b, cd):
    m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd)
    if m and "." in m.group(1): return os.path.splitext(m.group(1))[1].lower()
    if b[:4] == b"PK\x03\x04": return ".xlsx"
    if b[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1": return ".xls"
    if b[:5] == b"%PDF-": return ".pdf"
    sys.exit("止めた：ファイルの形がわからない")

def have(out, name): return any(os.path.splitext(f)[0] == name for f in os.listdir(out))

def save(out, name, b, cd, url):
    p = os.path.join(out, name + ext(b, cd))
    open(p, "wb").write(b); print("取得", name, len(b), url, cd)

def anchors(page):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    # 「年産別平均価格」の見出しから「月別価格・数量」の見出しまでの間だけを見る
    hs = [m.end() for m in re.finditer(r"<h2>.*?</h2>", t, re.S) if re.sub(r"<[^>]+>", "", m.group(0)).strip() == "年産別平均価格"]
    if len(hs) != 1: sys.exit("止めた：見出し「年産別平均価格」が1つに決まらない")
    t = t[hs[0]:]; e = re.search(r"<h2>.*?月別価格・数量", t, re.S)
    if not e: sys.exit("止めた：見出し「月別価格・数量」が無い")
    t = t[:e.start()]
    return [(html.unescape(m.group(1)), re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.group(2)))).strip())
            for m in re.finditer(r'<a\s[^>]*href="([^"]*)"[^>]*>(.*?)</a>', t, re.S)]

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    norm = lambda s: re.sub(r"\s+", " ", s)
    cache = {}
    for name, sid, kind, q, ji in ESTAT:
        if have(out, name): continue
        hit, dai_ok = [], name not in PAGE_DAI
        for p in range(1, 8):
            key = (q, p)
            if key not in cache: cache[key] = items(get(ES.format(p=p, q=q))[0].decode("utf-8"))
            t, its = cache[key]
            if not its: break
            if name in PAGE_DAI and PAGE_DAI[name] in html.unescape(t): dai_ok = True
            hit += [ids for txt, ids in its if all(norm(j) in norm(txt) for j in ji)]
            if any(sid in ids for txt, ids in its) or len(its) < 100: break
        if not dai_ok: sys.exit(f"止めた：一覧のページに題 {PAGE_DAI[name]} が無い")
        if len(hit) != 1 or hit[0] != {sid}:
            sys.exit(f"止めた：一覧のページで {ji} の項目と統計表ID {sid} が1組に決まらない（{hit}）")
        url = E + f"/stat-search/file-download?statInfId={sid}&fileKind={kind}"
        b, cd = get(url); save(out, name, b, cd, url)
    page = None
    for ji, y in NENSAN:
        for suf, want in (("pdf", ".pdf"), ("xls", ".xls")):
            name = f"kakaku-{suf}-{y}"
            if have(out, name): continue
            if page is None: page = anchors(get(M_KAKO)[0].decode("utf-8"))
            idx = [i for i, (u, x) in enumerate(page) if re.match(re.escape(ji) + r"[(（]PDF", x)]
            if len(idx) != 1: sys.exit(f"止めた：{ji} の PDF のリンクが1つに決まらない（{len(idx)}）")
            i = idx[0]; u = page[i][0] if suf == "pdf" else page[i + 1][0]
            if suf == "xls" and not ("Excel" in page[i + 1][1] and re.search(r"\.xlsx?$", u)): sys.exit(f"止めた：{ji} の次のリンクが Excel でない {page[i + 1]}")
            url = urllib.request.urljoin(M_KAKO, u)
            b, cd = get(url); save(out, name, b, cd, url)
