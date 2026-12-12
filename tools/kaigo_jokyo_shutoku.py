# 介護保険事業状況報告 月報（暫定版）の、指定した月の掲載ページから、使うファイルを取得する。標準ライブラリだけ。1秒に1件以内。
# 使い方：python3 -B tools/kaigo_jokyo_shutoku.py <保存するフォルダ> <年月 YYMM>...   例：2609（2026年9月分）
# すでにフォルダにあるファイルは取らない。
import sys, os, re, time, urllib.request
BASE = "https://www.mhlw.go.jp/topics/kaigo/osirase/jigyo/m{yy}/"
TAILS = ("t1", "t2-1", "h1", "h2-1")
def get(url):
    time.sleep(1)
    req = urllib.request.Request(url, headers={"User-Agent": "hino-tokei (https://github.com/kken78/hino-tokei)"})
    with urllib.request.urlopen(req, timeout=60) as r: return r.read()
def links(ym):
    """掲載ページのリンクから、使うファイルの相対パスを取る。見つからなければ止める。"""
    html = get(BASE.format(yy=ym[:2]) + ym + ".html").decode("cp932", "replace")
    hrefs = re.findall(r'href="([^"]+)"', html)
    want = [f"dl/{ym}a.pdf", f"dl/{ym}b.pdf"]
    for t in TAILS:
        hit = [h for h in hrefs if re.fullmatch(rf"xls/{ym}-{t}\.xlsx?", h)]
        if len(hit) != 1: sys.exit(f"止めた：{ym} の掲載ページに {t} のリンクが1つに決まらない（{len(hit)}）")
        want.append(hit[0])
    for w in want[:2]:
        if w not in hrefs: sys.exit(f"止めた：{ym} の掲載ページに {w} のリンクが無い")
    return want
if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for ym in sys.argv[2:]:
        if not re.fullmatch(r"\d{4}", ym): sys.exit(f"止めた：年月の形が違う {ym}")
        for rel in links(ym):
            p = os.path.join(out, os.path.basename(rel))
            if os.path.exists(p): continue
            b = get(BASE.format(yy=ym[:2]) + rel)
            open(p, "wb").write(b); print("取得", rel, len(b))
