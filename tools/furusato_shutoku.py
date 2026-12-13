# ふるさと納税に関する現況調査結果（総務省）の団体別の表を、ふるさと納税ポータルサイトの関連資料のページから取得する。標準ライブラリだけ。1秒に1件以内。
# 使い方：python3 -I tools/furusato_shutoku.py <保存するフォルダ>
# 関連資料のページ（最新の調査）と、その他の過去の関連資料のページ（前の年の調査）に、表の題の字とそのリンクが1組だけあることを確認してから取る。
# すでにフォルダにあるファイルは取らない。
import sys, os, re, time, html, urllib.request

S = "https://www.soumu.go.jp"
P = S + "/main_sosiki/jichi_zeisei/czaisei/czaisei_seido/furusato/archive/"
PAGES = {"archive": P, "other": P + "other_archives.html"}
F = S + "/main_sosiki/jichi_zeisei/czaisei/czaisei_seido/furusato/file/"
M = S + "/main_content/"
# 保存する名前、ファイルの URL、一覧にあるリンクの字（この字のリンクが、その URL を指すことを確認する）
HYO = [
    ("ukeire-jikei-r8", M + "001084990.xlsx", "各自治体のふるさと納税受入額及び受入件数（平成20年度〜令和7年度）"),
    ("ukeire-jikei-r7", M + "001022819.xlsx", "各自治体のふるさと納税受入額及び受入件数（平成20年度〜令和6年度）"),
    ("ukeire-r7", M + "001084989.xlsx", "各自治体の令和7年度受入額等"),
    ("ukeire-r6", M + "001022818.xlsx", "各自治体の令和6年度受入額等"),
    ("ukeire-r5", M + "000972643.xlsx", "各自治体の令和5年度受入額等"),
    ("ukeire-r4", M + "000894504.xlsx", "各自治体の令和4年度受入額等"),
    ("ukeire-r3", F + "results20220729-01.xlsx", "各自治体の令和3年度受入額等"),
    ("ukeire-r2", F + "results20210730-01.xlsx", "各自治体の令和2年度受入額等"),
    ("ukeire-r1", F + "results20200804-01.xlsx", "各自治体の令和元年度受入額等"),
    ("ukeire-h30", F + "results20190802-01.xlsx", "各自治体の平成30年度受入額等"),
    ("kojo-r8", M + "001085012.xlsx", "各自治体の令和8年度課税における住民税控除額等"),
    ("kojo-r7", M + "001022820.xlsx", "各自治体の令和7年度課税における住民税控除額等"),
    ("kojo-r6", M + "000960675.xlsx", "各自治体の令和6年度課税における住民税控除額等"),
    ("kojo-r5", M + "000897134.xlsx", "各自治体の令和5年度課税における住民税控除額等"),
    ("kojo-r4", F + "results20220729-03.xlsx", "各自治体の令和4年度課税における住民税控除額等"),
    ("kojo-r3", F + "results20210730-03.xlsx", "各自治体の令和3年度課税における住民税控除額等"),
    ("kojo-r2", M + "000938818.xlsx", "各自治体の令和2年度課税における住民税控除額等"),
    ("kojo-r1", F + "results20190802-03.xlsx", "各自治体の令和元年度課税における住民税控除額等"),
    ("kojo-h30", F + "results20180727_true.xlsx", "各自治体のふるさと納税に係る住民税控除額等"),
    ("kojo-h29", F + "results20170728_true.xlsx", "各自治体のふるさと納税に係る控除額等"),
    ("kojo-h28", F + "results20160802_true.xlsx", "各自治体のふるさと納税に係る控除額等"),
    ("gaiyo-r8", M + "001085011.pdf", "令和8年度調査結果（概要）"),
]
UA = {"User-Agent": "hino-tokei"}

def get(url):
    time.sleep(1.1)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()

def links(b):
    t = b.decode("shift_jis", "replace")
    out = []
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S):
        u = html.unescape(m.group(1)).strip()
        u = S + u if u.startswith("/") else u
        u = re.sub(r"(?<!:)//+", "/", u)
        out.append((u, html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(2)))).strip()))
    return out

def norm(s): return re.sub(r"\s+", "", s).replace("〜", "～")

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    pages = {}
    for name, url, dai in HYO:
        ext = os.path.splitext(url)[1]
        if os.path.exists(os.path.join(out, name + ext)): continue
        if not pages:
            for k, u in PAGES.items(): pages[k] = links(get(u))
        hit = [(k, u) for k, ls in pages.items() for u, t in ls if norm(t) == norm(dai)]
        on = [h for h in hit if h[1] == url]
        if len(on) != 1:
            sys.exit(f"止めた：一覧のページで「{dai}」のリンクが {url} を指す1組に決まらない（{hit}）")
        b = get(url)
        if ext == ".xlsx" and b[:4] != b"PK\x03\x04": sys.exit(f"止めた：xlsx の形でない {url}")
        if ext == ".pdf" and b[:5] != b"%PDF-": sys.exit(f"止めた：PDF の形でない {url}")
        open(os.path.join(out, name + ext), "wb").write(b); print("取得", name, on[0][0], url, len(b))
