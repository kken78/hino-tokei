# 国勢調査の人口の表を、e-Stat（政府統計の総合窓口）のファイルの一覧のページから取得する。標準ライブラリだけ。1秒に1件以内。
# 使い方：python3 -I tools/kokusei_shutoku.py <保存するフォルダ>
# 一覧のページに、表の題の字と、その表のダウンロードのリンク（統計表ID）が1組だけあることを確認してから取る。
# API（アプリケーションID が要るもの）は使わない。すでにフォルダにあるファイルは取らない。
import sys, os, re, time, html, urllib.request

E = "https://www.e-stat.go.jp"
L = E + "/stat-search/files?page=1&layout=datalist&toukei=00200521&tstat={tstat}&tclass1val=0&cycle=0&tclass1={tclass1}&tclass2val=0"
# 取るもの：統計表ID、一覧のページ（tstat, tclass1）、一覧にある題の字（この字がその項目の中にあることを確認する）、保存する名前
HYO = [
    ("000001085925", "000001011777", "000001011778", "男女別人口及び人口性比 － 全国，都道府県（大正9年～令和2年）", "jikei-01"),
    ("000012993808", "000001011777", "000001011778", "年齢（3区分）別人口及び年齢別割合 － 全国，都道府県（大正9年～令和2年）", "jikei-05"),
    ("000001085999", "000001011777", "000001011778", "年齢（3区分），男女別人口及び年齢別割合 － 都道府県，市区町村（昭和55年～令和2年） 滋賀県", "jikei-06-25"),
    ("000040507382", "000001049104", "000001049105", "都道府県・市区町村別の主な結果 調査年月 2025年10月", "shuyo-2025"),
    ("000032143614", "000001049104", "000001049105", "都道府県・市区町村別の主な結果 調査年月 2020年10月", "shuyo-2020"),
    ("000031594311", "000001049104", "000001049105", "都道府県・市区町村別の主な結果 調査年月 2015年10月", "shuyo-2015"),
    ("000012777573", "000001049104", "000001049105", "都道府県・市区町村別の主な結果 調査年月 2010年10月", "shuyo-2010"),
    ("000012777574", "000001049104", "000001049105", "都道府県・市区町村別の主な結果 調査年月 2005年10月", "shuyo-2005"),
    ("000012777575", "000001049104", "000001049105", "都道府県・市区町村別の主な結果 調査年月 2000年10月", "shuyo-2000"),
]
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
        ids = set(re.findall(r"file-download\?statInfId=(\d+)&(?:amp;)?fileKind=0", blk))
        out.append((txt, ids))
    return out

def ext(b, cd):
    m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd)
    if m and "." in m.group(1): return os.path.splitext(m.group(1))[1].lower()
    if b[:4] == b"PK\x03\x04": return ".xlsx"
    if b[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1": return ".xls"
    sys.exit("止めた：ファイルの形がわからない")

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    pages = {}
    for sid, tstat, tc1, dai, name in HYO:
        if any(f.startswith(name + ".") for f in os.listdir(out)): continue
        key = (tstat, tc1)
        if key not in pages: pages[key] = items(get(L.format(tstat=tstat, tclass1=tc1))[0].decode("utf-8"))
        norm = lambda s: re.sub(r"\s+", " ", s)
        hit = [ids for txt, ids in pages[key] if norm(dai) in norm(txt)]
        if len(hit) != 1 or hit[0] != {sid}:
            sys.exit(f"止めた：一覧のページで {dai} の項目と統計表ID {sid} が1組に決まらない（{len(hit)}）")
        b, cd = get(E + f"/stat-search/file-download?statInfId={sid}&fileKind=0")
        p = os.path.join(out, name + ext(b, cd))
        open(p, "wb").write(b); print("取得", name, sid, len(b), cd)
