# 既存のリポジトリにある値の場所の表 teigi/sashi.tsv を作る。
# もとは、生成AIの読み手が場所を1つずつ開いて確認した結果（kakunin/sashi-yomi/bun*.tsv）。
# このツールが、読み手の結果を、手元に取得したリポジトリの版で機械で照合する：
#   ファイルがあること。読み手が写した字（ji）が、そのファイルの中にあること。
# 照合に通らない行は sashi.tsv に入れず、kakunin/sashi-hazure.tsv に理由つきで出す。
# 使い方：python3 -B tools/sashi.py <リポジトリを取得したフォルダ> <項目の一覧（材料の komoku2.tsv）> <確認した日>
import sys, os, csv, json, subprocess, collections, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPOS, KOMOKU, HI = sys.argv[1], sys.argv[2], sys.argv[3]
HANTEI = ["同じ数", "基準が違う数", "文字だけ", "見つからない", "ファイルが無い"]
def rd(p):
    with open(p, encoding="utf-8", newline="") as f: return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
def wr(p, rows, cols):
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar="\\", extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
namae = {r["項目のID"]: r for r in rd(KOMOKU)}
yomi = []
d = os.path.join(ROOT, "kakunin", "sashi-yomi")
for fn in sorted(os.listdir(d)):
    if fn.endswith(".tsv"): yomi += rd(os.path.join(d, fn))
han = {}
def sha(repo):
    if repo not in han:
        p = os.path.join(REPOS, repo)
        han[repo] = subprocess.run(["git", "-C", p, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() if os.path.isdir(p) else ""
    return han[repo]
def kanji(s):
    """康熙部首の字（U+2F00〜U+2FDF）と部首補助の字（U+2E80〜U+2EFF）だけを、普通の漢字に直す。もとのファイルは直さない。"""
    return "".join(unicodedata.normalize("NFKC", c) if 0x2E80 <= ord(c) <= 0x2FDF else c for c in s)
chui = rd(os.path.join(ROOT, "teigi", "sashi-chui.tsv"))
naka = {}
def text(repo, path):
    k = (repo, path)
    if k not in naka:
        t = open(os.path.join(REPOS, repo, path), "rb").read().decode("utf-8", "replace")
        if path.endswith(".json"):  # エスケープされた字（\uXXXX）にも当たるように、JSON として読み直した字も足す
            try: t += "\n" + json.dumps(json.loads(t), ensure_ascii=False)
            except Exception: pass
        naka[k] = t
    return naka[k]
ok, hazure = [], []
for r in yomi:
    r = {k: (v or "").strip() for k, v in r.items()}
    def out(riyu): hazure.append(dict(r, riyu=riyu))
    if r["komoku"] not in namae: out("項目の一覧に無い id"); continue
    if r["hantei"] not in HANTEI: out("判定の字が違う"); continue
    full = os.path.join(REPOS, r["repo"], r["path"])
    if ".." in r["path"] or not sha(r["repo"]): out("リポジトリが無い"); continue
    aru = os.path.isfile(full)
    if r["hantei"] == "ファイルが無い":
        if aru: out("ファイルが無いとされたが、ある"); continue
    elif not aru: out("ファイルが無い"); continue
    elif r["hantei"] != "見つからない":
        if not r["ji"]: out("写した字が空"); continue
        t = text(r["repo"], r["path"])
        if r["ji"] in t: r["shogo"] = "そのまま"
        elif kanji(r["ji"]) in kanji(t): r["shogo"] = "康熙部首の字を直して一致"
        else: out("写した字がファイルに無い"); continue
    # 依頼者からの注意（teigi/sashi-chui.tsv）。パスの始まりがいちばん長く合うものを1つ付ける
    c = sorted([x for x in chui if x["repo"] == r["repo"] and r["path"].startswith(x["path"])], key=lambda x: -len(x["path"]))
    r["chui"] = c[0]["chui"] if c else ""
    ok.append(dict(r, name=namae[r["komoku"]]["名前"], naigai=namae[r["komoku"]]["内部か外部か"], han=sha(r["repo"])[:7], kakunin=HI))
key = lambda r: (r["komoku"], r["repo"], r["path"], r["ji"])
ok.sort(key=key)
wr(os.path.join(ROOT, "teigi", "sashi.tsv"), ok, ["komoku", "name", "naigai", "repo", "path", "hantei", "ji", "doko", "nen", "shurui", "han", "kakunin", "shogo", "chui", "chu"])
wr(os.path.join(ROOT, "kakunin", "sashi-hazure.tsv"), hazure, ["komoku", "repo", "path", "hantei", "ji", "riyu"])
wr(os.path.join(ROOT, "teigi", "sashi-han.tsv"), [{"repo": k, "sha": v, "kakunin": HI} for k, v in sorted(han.items()) if v], ["repo", "sha", "kakunin"])
c = collections.Counter(r["hantei"] for r in ok)
print("読み手の行", len(yomi), "表に入れた行", len(ok), "外した行", len(hazure))
print("判定ごと", dict(c))
print("照合", dict(collections.Counter(r.get("shogo", "") for r in ok)), "注意つき", sum(1 for r in ok if r["chui"]))
print("外した理由", dict(collections.Counter(r["riyu"] for r in hazure)))
onaji = {r["komoku"] for r in ok if r["hantei"] == "同じ数"}
print("項目", len({r["komoku"] for r in ok}), "うち「同じ数」の場所が1つ以上ある項目", len(onaji))
