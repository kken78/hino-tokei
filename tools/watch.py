# 巡回。発行者の掲載ページを見て、台帳（data/shutten/）との違いを見つける。見つけるだけで、表は変えない。
# 標準ライブラリだけ。取得は1秒に1件以内。
# 使い方：python3 -B tools/watch.py [--only new] [--json 出力のファイル] [--kyo YYYY-MM-DD]
#   --only new：新しい月・年の公表だけを見る（台帳のファイルの取り直しをしない）
# 終わり方：0＝巡回できた（見つけたものがあっても0）。2＝巡回に失敗した（通信の失敗が2割以上）。
# 見つけるもの
#   atarashii：取り込みの対象の月・年が公表されていて、台帳に無い
#   sashikae ：台帳の URL のファイルが、台帳の sha256 と違う
#   torenai  ：台帳の URL が取れない
import sys, os, csv, json, time, hashlib, datetime, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {"User-Agent": "hino-tokei watch (https://github.com/kken78/hino-tokei)"}
kazu = {"get": 0, "shippai": 0}
def get(url):
    """(状態, 中身)。状態は HTTP の番号。通信の失敗は 0。"""
    time.sleep(1); kazu["get"] += 1
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, b""
    except Exception: kazu["shippai"] += 1; return 0, b""
def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
def daicho(tid):
    p = f"data/shutten/{tid}.tsv"
    return rd(p) if os.path.exists(os.path.join(ROOT, p)) else []
def tsugi(yy, mm):
    return (yy + 1, 1) if mm == 12 else (yy, mm + 1)
# 統計ごとの、新しい公表の見つけ方 ----------------------------------------
def atarashii_kaigo_jokyo(rows, kyo):
    """月報は月ごとにページがある。台帳のいちばん新しい月の次から今月までのページがあるかを見る。取り込むのは各年9月分。"""
    out, hoka = [], 0
    tsuki = sorted({r["file"][:4] for r in rows if r["file"][:4].isdigit()})
    if not tsuki: return out, ["台帳が空"]
    yy, mm = int(tsuki[-1][:2]), int(tsuki[-1][2:])
    while True:
        yy, mm = tsugi(yy, mm)
        if (2000 + yy, mm) > (kyo.year, kyo.month): break
        ym = f"{yy:02d}{mm:02d}"
        url = f"https://www.mhlw.go.jp/topics/kaigo/osirase/jigyo/m{yy:02d}/{ym}.html"
        st, _ = get(url)
        if st == 200:
            if mm == 9: out.append({"torikomi": "kaigo-jokyo", "nani": f"20{yy:02d}年9月分", "url": url, "tsugi": f"python3 -B tools/kaigo_jokyo_shutoku.py <フォルダ> {ym} のあと tools/kaigo_jokyo.py と tools/kensa.py"})
            else: hoka += 1
    return out, [f"取り込みの対象でない月（9月分以外）で公表されているページ：{hoka}"]
ATARASHII = {"kaigo-jokyo": atarashii_kaigo_jokyo}
# ---------------------------------------------------------------------------
def main():
    a = sys.argv[1:]
    only_new = "--only" in a and a[a.index("--only") + 1] == "new"
    kyo = datetime.date.fromisoformat(a[a.index("--kyo") + 1]) if "--kyo" in a else datetime.date.today()
    rep = {"kyo": kyo.isoformat(), "findings": {"atarashii": [], "sashikae": [], "torenai": []}, "memo": [], "minai": []}
    for t in rd("teigi/torikomi.tsv"):
        rows = daicho(t["id"])
        if t["id"] in ATARASHII:
            f, memo = ATARASHII[t["id"]](rows, kyo)
            rep["findings"]["atarashii"] += f; rep["memo"] += [f"{t['id']}：{m}" for m in memo]
        else:
            rep["minai"].append(t["id"])  # 新しい公表の見つけ方が、まだ書かれていない統計
        if only_new: continue
        for r in rows:
            st, b = get(r["url"])
            if st != 200: rep["findings"]["torenai"].append({"torikomi": t["id"], "id": r["id"], "url": r["url"], "jotai": st})
            elif hashlib.sha256(b).hexdigest() != r["sha256"]:
                rep["findings"]["sashikae"].append({"torikomi": t["id"], "id": r["id"], "url": r["url"], "daicho": r["sha256"], "ima": hashlib.sha256(b).hexdigest(), "bytes": len(b)})
    rep["kazu"] = kazu
    f = rep["findings"]
    print(f"# 巡回の結果（{rep['kyo']}）\n")
    print(f"- 取得した数：{kazu['get']}（通信の失敗 {kazu['shippai']}）")
    print(f"- 取り込みの対象で、台帳に無い公表：{len(f['atarashii'])}")
    for x in f["atarashii"]: print(f"  - {x['torikomi']} {x['nani']} {x['url']}")
    print(f"- 差し替え（sha256 が台帳と違う）：{len(f['sashikae'])}" + ("（見ていない）" if only_new else ""))
    for x in f["sashikae"]: print(f"  - {x['id']} {x['url']}")
    print(f"- 取れない：{len(f['torenai'])}" + ("（見ていない）" if only_new else ""))
    for x in f["torenai"]: print(f"  - {x['id']} {x['url']}（{x['jotai']}）")
    for m in rep["memo"]: print(f"- {m}")
    if rep["minai"]: print(f"- 新しい公表の見つけ方が書かれていない統計：{'、'.join(rep['minai'])}")
    if "--json" in a: json.dump(rep, open(a[a.index("--json") + 1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if kazu["get"] and kazu["shippai"] * 5 >= kazu["get"]: sys.exit(2)
if __name__ == "__main__": main()
