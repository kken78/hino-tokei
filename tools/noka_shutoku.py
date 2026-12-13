# 農林業センサス（農林水産省）の農家数・農業経営体数の表を、e-Stat（政府統計の総合窓口）のファイルの一覧のページから取得する。
# 標準ライブラリだけ。取得は1秒に1件以内。API（アプリケーションID が要るもの）は使わない。
# 使い方：python3 -I tools/noka_shutoku.py <保存するフォルダ>
# 一覧のページに、表の題の字と（ダウンロードのリンクがある項目のうち）、その表のダウンロードのリンク（統計表ID）が1組だけあることを確認してから取る。
# すでにフォルダにあるファイルは取らない。
import sys, os, re, time, html, urllib.request

E = "https://www.e-stat.go.jp"
# 一覧のページ（名前、URL の後半、ページの題に必ずある字）
LIST = {
    "ruinen": ("/stat-search/files?page=1&toukei=00500209&tstat=000001016170&cycle=0&tclass1=000001203320&tclass2=000001203321&layout=datalist&tclass3val=0",
               "農林業センサス累年統計－農業編－（明治37年～令和２年）"),
    "2025": ("/stat-search/files?page=1&toukei=00500209&tstat=000001032920&cycle=7&tclass1=000001234602&tclass2=000001245696&tclass3=000001245697&layout=datalist&tclass4val=0",
             "2025年農林業センサス 確報 第２ 総括編(農林業経営体調査)"),
    "2020": ("/stat-search/files?page=1&toukei=00500209&tstat=000001032920&cycle=7&tclass1=000001147146&tclass2=000001155386&tclass3=000001161326&layout=datalist&tclass4val=0",
             "2020年農林業センサス 確報 第１巻 都道府県別統計書（滋賀県）"),
    "2015": ("/stat-search/files?page=1&toukei=00500209&tstat=000001032920&cycle=0&tclass1=000001077437&tclass2=000001077396&tclass3=000001093235&tclass4=000001093516&layout=datalist&tclass5val=0",
             "2015年農林業センサス 確報 第１巻 都道府県別統計書 25 滋賀県"),
    "2010": ("/stat-search/files?page=1&toukei=00500209&tstat=000001032920&cycle=0&tclass1=000001038546&tclass2=000001045941&tclass3=000001047444&tclass4=000001047469&layout=datalist&tclass5val=0",
             "2010年世界農林業センサス 確報 第１巻 都道府県別統計書 25 滋賀県"),
    "2005": ("/stat-search/files?page=1&toukei=00500209&tstat=000001013499&cycle=0&tclass1=000001013500&tclass2=000001014914&layout=datalist&tclass3val=0",
             "2005年農林業センサス 第１巻 都道府県別統計書 25滋賀県"),
}
# 取るもの：保存する名前、一覧、統計表ID、ファイルの種類（0 は Excel、2 は PDF）、一覧の項目にある字（空白は1つにまとめて比較する）
HYO = [
    ("ruinen-0501", "ruinen", "000040038980", "0", "表番号 5 １ 総農家数及び土地持ち非農家数"),
    ("ruinen-0201", "ruinen", "000040038935", "0", "表番号 2 １ 組織形態別経営体数"),
    ("ruinen-0208", "ruinen", "000040038942", "0", "表番号 2 ８ 経営耕地の状況"),
    ("ruinen-0513", "ruinen", "000040038992", "0", "表番号 5 13 経営耕地の状況"),
    ("ruinen-gaiyo", "ruinen", "000040038932", "2", "調査の概要"),
    ("2025-0201", "2025", "000040483737", "0", "表番号 2 １ 農業経営体数"),
    ("2025-0202", "2025", "000040483738", "0", "表番号 2 ２ 組織形態別経営体数"),
    ("2025-0207", "2025", "000040483743", "0", "表番号 2 ７ 経営耕地の状況（経営耕地、借入耕地）"),
    ("2025-0401", "2025", "000040483814", "0", "表番号 4 １ 総農家数"),
    ("2025-0402", "2025", "000040483815", "0", "表番号 4 ２ 経営耕地のある農家数と経営耕地面積"),
    ("2025-riyo", "2025", "000040483732", "2", "利用者のために"),
    ("2020-0201", "2020", "000032154278", "0", "表番号 2 １ 農業経営体数"),
    ("2020-0202", "2020", "000032154279", "0", "表番号 2 ２ 組織形態別経営体数"),
    ("2020-0207", "2020", "000032154284", "0", "表番号 2 ７ 経営耕地の状況"),
    ("2020-0601", "2020", "000032154469", "0", "表番号 6 １ 総農家数"),
    ("2020-0602", "2020", "000032154470", "0", "表番号 6 ２ 経営耕地のある農家数と経営耕地面積"),
    ("2020-riyo", "2020", "000032154275", "2", "利用者のために"),
    ("2015-0202", "2015", "000031513195", "0", "表番号 2 ２ 組織形態別経営体数"),
    ("2015-0207", "2015", "000031513200", "0", "表番号 2 ７ 土地 (1) 経営耕地の状況"),
    ("2015-0501", "2015", "000031513247", "0", "表番号 5 １ 総農家数及び土地持ち非農家数"),
    ("2015-0502", "2015", "000031513248", "0", "表番号 5 ２ 耕地 (1) 経営耕地のある農家数と経営耕地面積"),
    ("2015-riyo", "2015", "000031513190", "2", "利用者のために"),
    ("2010-0201", "2010", "000012676200", "0", "表番号 2 農業経営体 １ 組織形態別経営体数"),
    ("2010-0205", "2010", "000012676204", "0", "表番号 2 農業経営体 ５ 土地 (1) 経営耕地の状況"),
    ("2010-0401", "2010", "000012676227", "0", "表番号 4 総農家等 １ 総農家数及び土地持ち非農家数"),
    ("2010-0402", "2010", "000012676228", "0", "表番号 4 総農家等 ２ 耕地 (1) 経営耕地のある農家数と経営耕地面積"),
    ("2010-riyo", "2010", "000012676196", "2", "利用者のために"),
    ("2005-0301", "2005", "000001184687", "0", "表番号 3 農業経営体 組織形態別経営体数"),
    ("2005-0305", "2005", "000001184691", "0", "表番号 3 農業経営体 土地 経営耕地の状況"),
    ("2005-0601", "2005", "000001184716", "0", "表番号 6 総農家 総農家数及び土地持ち非農家数"),
    ("2005-0602", "2005", "000001184717", "0", "表番号 6 総農家 耕地 経営耕地のある農家数と経営耕地面積"),
    ("2005-riyo", "2005", "000001184683", "2", "表番号 1 利用者のために"),
]
UA = {"User-Agent": "hino-tokei"}
def norm(s): return re.sub(r"\s+", " ", s).strip()

def get(url):
    time.sleep(1.1)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read(), r.headers.get("Content-Disposition", "")

def items(page):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    m = re.search(r"<title>(.*?)</title>", t, re.S)
    out = []
    for blk in t.split('class="stat-dataset_list-item"')[1:]:
        txt = norm(html.unescape(re.sub(r"<[^>]+>", " ", blk)))
        ids = set(re.findall(r"file-download\?statInfId=(\d+)&(?:amp;)?fileKind=(\d)", blk))
        out.append((txt, ids))
    return norm(html.unescape(m.group(1))) if m else "", out

def ext(b, cd):
    m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd)
    if m and "." in m.group(1): return os.path.splitext(m.group(1))[1].lower()
    if b[:4] == b"PK\x03\x04": return ".xlsx"
    if b[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1": return ".xls"
    if b[:5] == b"%PDF-": return ".pdf"
    sys.exit("止めた：ファイルの形がわからない")

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    pages = {}
    for name, lst, sid, kind, dai in HYO:
        if any(f.startswith(name + ".") for f in os.listdir(out)): continue
        if lst not in pages:
            title, its = items(get(E + LIST[lst][0])[0].decode("utf-8"))
            if norm(LIST[lst][1]) not in title: sys.exit(f"止めた：一覧のページの題が違う（{title}）")
            pages[lst] = its
        hit = [ids for txt, ids in pages[lst] if ids and (txt.startswith("> " + norm(dai) + " ") or txt.startswith(norm(dai) + " "))]
        if len(hit) != 1 or hit[0] != {(sid, kind)}:
            sys.exit(f"止めた：一覧のページで「{dai}」の項目と統計表ID {sid} が1組に決まらない（{len(hit)} {hit}）")
        b, cd = get(E + f"/stat-search/file-download?statInfId={sid}&fileKind={kind}")
        p = os.path.join(out, name + ext(b, cd))
        open(p, "wb").write(b); print("取得", name, sid, len(b), cd)
