# 滋賀県市町民経済計算の統計表と説明の資料を、滋賀県のホームページの掲載ページから取得する。標準ライブラリだけ。1秒に1件以内。
# 使い方：python3 -I tools/shichomin-keizai_shutoku.py <保存するフォルダ>
# 掲載ページに、推計の版の見出し（「令和○年度推計（令和○年○月○日公表）」）が1つだけあり、各ファイルのリンクの字が1つだけあることを確認してから取る。
# 保存する名前は「r<推計年度2桁>-<名前>.<拡張子>」。すでにフォルダにあるファイルは取らない。版の見出しと各ファイルの URL を版.tsv に書く。
import sys, os, re, time, html, urllib.request

PAGE = "https://www.pref.shiga.lg.jp/cv00/11138.html"
BASE = "https://www.pref.shiga.lg.jp"
# 掲載ページのリンクの字（「（XLSX：126KB）」などの大きさの字の前まで）、保存する名前
FILES = [
    ("経済活動別市町内総生産_年度別", "soseisan-nendo"),
    ("経済活動別市町内総生産_市町別", "soseisan-shicho"),
    ("市町民所得_年度別", "shotoku-nendo"),
    ("市町民所得_市町別", "shotoku-shicho"),
    ("総括表", "sokatsu"),
    ("推計結果概要", "gaiyo"),
    ("市町民経済計算の説明", "setsumei"),
    ("推計要領", "yoryo"),
]
UA = {"User-Agent": "hino-tokei"}

def stop(m): sys.exit("止めた：" + m)
def get(url):
    time.sleep(1.1)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    page = get(PAGE).decode("utf-8")
    body = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    txt = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)))
    han = re.findall(r"(令和|平成)(\d+|元)年度推計（(令和|平成)(\d+|元)年(\d+)月(\d+)日公表）", txt)
    if len(set(han)) != 1: stop(f"推計の版の見出しが1つに決まらない {han}")
    h = han[0]; n = 1 if h[1] == "元" else int(h[1]); nen = n + (2018 if h[0] == "令和" else 1988)
    han_ji = f"{h[0]}{h[1]}年度推計（{h[2]}{h[3]}年{h[4]}月{h[5]}日公表）"
    links = []
    for href, label in re.findall(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', body, re.S):
        links.append((href, html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", label))).strip()))
    rows = [("name", "ji", "url", "file", "han", "nen")]
    for ji, name in FILES:
        hit = [(href, lab) for href, lab in links if re.fullmatch(re.escape(ji) + r"（(XLSX|PDF)：[\d,.]+KB）", lab)]
        if len(hit) != 1: stop(f"リンク {ji} が1つに決まらない（{len(hit)}）")
        href, lab = hit[0]
        ext = os.path.splitext(href)[1].lower()
        if ext not in (".xlsx", ".pdf"): stop(f"拡張子 {href}")
        url = href if href.startswith("http") else BASE + href
        fn = f"r{nen - 2018:02d}-{name}{ext}" if nen >= 2019 else f"h{nen - 1988:02d}-{name}{ext}"
        rows.append((name, lab, url, fn, han_ji, str(nen)))
        p = os.path.join(out, fn)
        if os.path.exists(p): continue
        b = get(url)
        if ext == ".xlsx" and b[:4] != b"PK\x03\x04": stop(f"xlsx の形でない {url}")
        if ext == ".pdf" and b[:5] != b"%PDF-": stop(f"pdf の形でない {url}")
        open(p, "wb").write(b); print("取得", fn, len(b), url)
    with open(os.path.join(out, f"han-{rows[1][3].split('-')[0]}.tsv"), "w", encoding="utf-8", newline="") as f:
        for r in rows: f.write("\t".join(r) + "\n")
    print("版", han_ji)
