# 基準の型の表を作る。
# もとは、生成AIの読み手が、数の1つ1つに型を付けた結果（kakunin/kata-yomi/ の gyo*.tsv・basho*.tsv・komoku.tsv）。
# このツールが機械で確かめる：軸の値が型の表（teigi/kata.tsv）にあること。根拠に写した字（konkyo）が、もとの文・ファイルにあること。
# 通った行を data/kata/ に、通らない行を kakunin/kata-hazure.tsv に出す。項目ごとのまとめを kakunin/kata-matome.tsv に出す。
# 使い方：python3 -B tools/kata.py <リポジトリを取得したフォルダ> <発言・資料の行のもとの文の表（moto.tsv）> <全数の調査の komoku2.tsv>
import sys, os, csv, re, json, glob, collections, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPOS, MOTO, KOMOKU2 = sys.argv[1], sys.argv[2], sys.argv[3]
JIKU = ["toki", "shurui", "han", "kako", "gaisu", "daicho", "kaikei", "chiiki"]
COLS = ["id", "komoku"] + JIKU + ["nen", "taisho", "tani", "dedokoro", "konkyo", "komoku_to", "chu"]
KT = {"同じ", "基準が違う", "別の数", "決められない"}
def rd(p):
    with open(p, encoding="utf-8", newline="") as f: return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
def wr(p, rows, cols):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar="\\", extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
def tsume(s): return re.sub(r"\s+", "", s)
def kanji(s): return "".join(unicodedata.normalize("NFKC", c) if 0x2E80 <= ord(c) <= 0x2FDF else c for c in s)
kata = collections.defaultdict(set)
for r in rd(os.path.join(ROOT, "teigi", "kata.tsv")): kata[r["jiku"]].add(r["atai"])
NAOSHI = rd(os.path.join(ROOT, "teigi", "kata-naoshi.tsv")); naoshita = collections.Counter()
moto = {r["行のid"]: r for r in rd(MOTO)}
k2 = {r["項目のID"]: r for r in rd(KOMOKU2)}
basho_in = {}
sashi = rd(os.path.join(ROOT, "teigi", "sashi.tsv"))
naka = {}
def ftext(repo, path):
    k = (repo, path)
    if k not in naka:
        p = os.path.join(REPOS, repo, path)
        if not os.path.isfile(p): naka[k] = None
        else:
            t = open(p, "rb").read().decode("utf-8", "replace")
            if path.endswith(".json"):
                try: t += "\n" + json.dumps(json.loads(t), ensure_ascii=False)
                except Exception: pass
            naka[k] = tsume(kanji(t))
    return naka[k]
tokei_text = None
def ttext():
    global tokei_text
    if tokei_text is None:
        tokei_text = tsume("".join(open(p, encoding="utf-8").read() for p in sorted(glob.glob(os.path.join(ROOT, "teigi", "*.tsv")) + glob.glob(os.path.join(ROOT, "data", "atai", "*.tsv")) + glob.glob(os.path.join(ROOT, "data", "shutten", "*.tsv")))))
    return tokei_text
def jiku_ok(r):
    for j in JIKU:
        for v in r[j].split("；"):
            if v not in kata[j] and v != "そのほか": return f"軸 {j} の値が型の表に無い（{v}）"
    return ""
out = {"gyo": [], "basho": [], "komoku": []}; hazure = []; sonohoka = collections.Counter()
D = os.path.join(ROOT, "kakunin", "kata-yomi")
for fn in sorted(os.listdir(D)):
    if not fn.endswith(".tsv"): continue
    kind = "gyo" if fn.startswith("gyo") else "basho" if fn.startswith("basho") else "komoku"
    binfo = {}
    if kind == "basho":
        binfo = {r["ban"]: r for r in rd(os.path.join(ROOT, "kakunin", "kata-in", fn))}
    for r in rd(os.path.join(D, fn)):
        r = {c: (r.get(c) or "").strip() for c in COLS}
        for c in COLS:  # 読み手が CSV の書き方で引用符を付けたセルは、引用符を外す
            if len(r[c]) >= 2 and r[c][0] == '"' and r[c][-1] == '"': r[c] = r[c][1:-1].replace('""', '"')
            r[c] = r[c].replace('\\"', '"')
        def bad(riyu): hazure.append(dict(r, riyu=riyu, moto=fn))
        if kind == "basho":
            b = binfo.get(r["id"])
            if b is None: bad("入力に無い id"); continue
            r.update(repo=b["repo"], path=b["path"], ji=b["ji"], hantei=b["hantei"])
            if b["hantei"] == "見つからない": r["jotai"] = "型を付けない（見つからない行）"; out[kind].append(r); continue
        if r["komoku_to"] not in KT: bad("komoku_to の字が違う"); continue
        # 「そのほか」を、型の表に足した値に置き直す（teigi/kata-naoshi.tsv。注と対象の字に決まった字があるとき）。読み手のもとの値は kakunin/kata-yomi/ に残る
        for j in JIKU:
            if "そのほか" in r[j].split("；"):
                for n in NAOSHI:
                    if n["jiku"] == j and re.search(n["seiki"], r["chu"] + r["taisho"] + r["dedokoro"]):
                        r[j] = "；".join(dict.fromkeys(v2 for v in r[j].split("；") for v2 in (n["atai"].split("；") if v == "そのほか" else [v]))); naoshita[j] += 1; break
        e = jiku_ok(r)
        if e: bad(e); continue
        for j in JIKU:
            if "そのほか" in r[j].split("；"): sonohoka[(j, r["chu"][:40])] += 1
        ks = [tsume(x) for x in r["konkyo"].split("；") if tsume(x)]
        if kind == "gyo":
            m = moto.get(r["id"])
            if m is None or m["項目のID"] != r["komoku"]: bad("入力に無い行"); continue
            src = tsume(m["値の字"] + "／" + m["出どころの字"] + "／" + m["前後の文"] + "／" + m["もとの見出し"])
            r.update(moto_shurui=m["もとの種類"], moto_id=m["もとのid"] if m["当たり方"] == "1つに決まる" else "", atarikata=m["当たり方"])
        elif kind == "basho":
            src = ftext(r["repo"], r["path"])
            if src is None: bad("ファイルが無い"); continue
            ks = [kanji(x) for x in ks]
        else:
            src = ttext()
        nai = [x for x in ks if x not in src]
        if nai: bad("根拠の字がもとに無い（" + nai[0][:30] + "）"); continue
        if not ks and any(r[j] not in ("分からない", "該当しない", "区別なし", "そのまま", "") for j in ("toki", "shurui", "daicho", "kaikei")): r["konkyo_nashi"] = "根拠の字なし"
        out[kind].append(r)
wr(os.path.join(ROOT, "data", "kata", "hatsugen.tsv"), out["gyo"], COLS + ["moto_shurui", "moto_id", "atarikata", "konkyo_nashi"])
wr(os.path.join(ROOT, "data", "kata", "basho.tsv"), out["basho"], COLS[:2] + ["repo", "path", "ji", "hantei"] + COLS[2:] + ["jotai", "konkyo_nashi"])
wr(os.path.join(ROOT, "data", "kata", "komoku.tsv"), out["komoku"], COLS + ["konkyo_nashi"])
wr(os.path.join(ROOT, "kakunin", "kata-hazure.tsv"), hazure, ["moto", "id", "komoku", "riyu"] + JIKU + ["konkyo"])
print("通った行：発言・資料", len(out["gyo"]), "値の場所", len(out["basho"]), "取り込んだ項目", len(out["komoku"]), "／外した行", len(hazure))
print("外した理由", dict(collections.Counter(re.sub(r"（.*", "", h["riyu"]) for h in hazure)))
print("そのほかを置き直した数", dict(naoshita), "残った「そのほか」", sum(sonohoka.values()), [k for k in sonohoka][:8])
# 項目ごとのまとめ（全数の調査の項目の id でまとめる）
taio = collections.defaultdict(list)
for r in rd(os.path.join(ROOT, "teigi", "komoku-taio.tsv")):
    for t in r["tokei"].split("；"): taio[t].append(r["zenchosa"])
rows = []
for r in out["gyo"]: rows.append((r["komoku"], "発言・資料", r))
for r in out["basho"]:
    if not r.get("jotai"): rows.append((r["komoku"], "値の場所", r))
for r in out["komoku"]:
    for z in taio.get(r["komoku"], []): rows.append((z, "取り込んだ統計", r))
by = collections.defaultdict(list)
for z, src, r in rows: by[z].append((src, r))
FUMEI = {"分からない", "", "そのほか"}
matome = []; wakare = collections.Counter(); kumi = collections.Counter()
for z in sorted(by):
    rs = by[z]; m = {"komoku": z, "name": k2.get(z, {}).get("名前", ""), "gyo": len(rs)}
    for s in ("発言・資料", "値の場所", "取り込んだ統計"): m[s] = sum(1 for a, _ in rs if a == s)
    m["komoku_to"] = "、".join(f"{k} {v}" for k, v in collections.Counter(r["komoku_to"] for _, r in rs).most_common())
    waka = []
    for j in JIKU:
        if j == "gaisu": continue
        c = collections.Counter(v for _, r in rs for v in r[j].split("；") if v not in FUMEI and v not in ("該当しない", "区別なし"))
        m[j] = "、".join(f"{k} {v}" for k, v in c.most_common())
        m[j + "_fumei"] = sum(1 for _, r in rs if r[j] == "分からない")
        if len(c) >= 2:
            waka.append(j); wakare[j] += 1
            ks_ = sorted(c)
            for a in range(len(ks_)):
                for b in range(a + 1, len(ks_)): kumi[(j, ks_[a], ks_[b])] += 1
    m["wakareru_jiku"] = "、".join(waka)
    matome.append(m)
wr(os.path.join(ROOT, "kakunin", "kata-matome.tsv"), matome, ["komoku", "name", "gyo", "発言・資料", "値の場所", "取り込んだ統計", "wakareru_jiku", "komoku_to"] + [x for j in JIKU if j != "gaisu" for x in (j, j + "_fumei")])
wr(os.path.join(ROOT, "kakunin", "kata-kumi.tsv"), [{"jiku": j, "atai1": a, "atai2": b, "komoku_no_kazu": n} for (j, a, b), n in kumi.most_common()], ["jiku", "atai1", "atai2", "komoku_no_kazu"])
print("項目", len(matome), "うち、どれかの軸で型が分かれる項目", sum(1 for m in matome if m["wakareru_jiku"]))
print("軸ごとの、型が分かれる項目の数", dict(wakare.most_common()))
print("分かれ方の多い組", [(j, a, b, n) for (j, a, b), n in kumi.most_common(12)])
allr = [r for _, _, r in rows]
for j in JIKU:
    c = collections.Counter(v for r in allr for v in r[j].split("；"))
    print(j, dict(c.most_common(9)))

# 照らせる組：項目、時点の決め方、値の種類、加工、地域、台帳、会計、年が全部読めて、全部同じ行の組。出どころの種類（発言・資料／値の場所／取り込んだ統計）が2つ以上ある組だけが、値を照らす相手になる
def nen1(s):
    s = unicodedata.normalize("NFKC", s)
    m = re.fullmatch(r"\s*(令和|平成|R|H)\s*(元|\d+)\s*(年度|年|年産|年度課税)?.{0,12}", s)
    if m: 
        n = 1 if m.group(2) == "元" else int(m.group(2))
        return str((2018 if m.group(1) in ("令和", "R") else 1988) + n)
    m = re.fullmatch(r"\s*((?:19|20)\d\d)\s*(年度|年)?.{0,12}", s)
    return m.group(1) if m else ""
KEY = ["toki", "shurui", "kako", "chiiki", "daicho", "kaikei"]
grp = collections.defaultdict(list); yomenai = collections.Counter(); n_all = 0
for z, src, r in rows:
    if src == "取り込んだ統計": continue
    n_all += 1
    fumei = [j for j in KEY if r[j] in ("分からない", "", "そのほか") or "；" in r[j]]
    y = nen1(r["nen"])
    if not y: fumei.append("nen")
    if fumei:
        for j in fumei: yomenai[j] += 1
        continue
    grp[(z,) + tuple(r[j] for j in KEY) + (y,)].append((src, r["id"]))
zenbu = sum(len(v) for v in grp.values())
futatsu = {k: v for k, v in grp.items() if len({s for s, _ in v}) >= 2}
onaji_src = {k: v for k, v in grp.items() if len(v) >= 2 and len({s for s, _ in v}) == 1}
print("型と年が全部読める行", zenbu, "／", n_all, "（読めない軸ごとの行の数", dict(yomenai.most_common()), "）")
print("照らせる組（発言・資料と値の場所の両方がある）", len(futatsu), "行", sum(len(v) for v in futatsu.values()), "項目", len({k[0] for k in futatsu}))
print("同じ種類の出どころの中で2行以上ある組", len(onaji_src), "行", sum(len(v) for v in onaji_src.values()))
wr(os.path.join(ROOT, "kakunin", "kata-terasu.tsv"), [dict(zip(["komoku"] + KEY + ["nen"], k), hatsugen="；".join(i for s, i in v if s == "発言・資料"), basho="；".join(i for s, i in v if s == "値の場所")) for k, v in sorted(futatsu.items())], ["komoku"] + KEY + ["nen", "hatsugen", "basho"])
# 項目の案と違う数
c = collections.Counter((src, r["komoku_to"]) for _, src, r in rows)
print("項目の案と同じ数か", {f"{a}／{b}": n for (a, b), n in sorted(c.items())})
# 出どころの種類の間の組（同じ項目の、発言・資料の行 × 値の場所の行、など）を、読めた軸で3つに分ける
#   そろう：比べる軸が全部読めて、全部同じ
#   食い違いなし：読めた軸に食い違いは無いが、読めない軸がある（基準が同じとは言えない）
#   基準が違う：読めた軸に食い違いがある（どの軸かを数える）
# 「；」でつないだ値は、1つでも重なれば食い違いなしとする。年は比べない（値の場所の年は範囲で書かれているため）
def atai(r, j): return {v for v in r[j].split("；") if v not in ("分からない", "", "そのほか")}
bysrc = collections.defaultdict(lambda: collections.defaultdict(list))
for z, src, r in rows:
    if r["komoku_to"] in ("別の数",): continue  # 項目の案と別の数とされた行は、組にしない
    bysrc[z][src].append(r)
kumi2 = []; tot = collections.Counter(); chigai_jiku = collections.Counter(); chigai_kumi = collections.Counter()
for z in sorted(bysrc):
    for a, b in (("発言・資料", "値の場所"), ("発言・資料", "取り込んだ統計"), ("値の場所", "取り込んだ統計")):
        A, B = bysrc[z].get(a, []), bysrc[z].get(b, [])
        if not A or not B: continue
        c = collections.Counter(); cj = collections.Counter()
        for x in A:
            for y in B:
                ch = [j for j in KEY if atai(x, j) and atai(y, j) and not (atai(x, j) & atai(y, j))]
                if ch:
                    c["基準が違う"] += 1
                    for j in ch:
                        cj[j] += 1; chigai_jiku[(a, b, j)] += 1
                        chigai_kumi[(j, "、".join(sorted(atai(x, j))), "、".join(sorted(atai(y, j))))] += 1
                elif all(atai(x, j) and atai(y, j) for j in KEY): c["そろう"] += 1
                else: c["食い違いなし"] += 1
        for k, v in c.items(): tot[(a, b, k)] += v
        kumi2.append({"komoku": z, "name": k2.get(z, {}).get("名前", ""), "kumi": f"{a} × {b}", "gyo_a": len(A), "gyo_b": len(B), "sorou": c["そろう"], "kuichigai_nashi": c["食い違いなし"], "kijun_ga_chigau": c["基準が違う"], "chigau_jiku": "、".join(f"{j} {n}" for j, n in cj.most_common())})
wr(os.path.join(ROOT, "kakunin", "kata-kumi-aida.tsv"), kumi2, ["komoku", "name", "kumi", "gyo_a", "gyo_b", "sorou", "kuichigai_nashi", "kijun_ga_chigau", "chigau_jiku"])
wr(os.path.join(ROOT, "kakunin", "kata-chigai-kumi.tsv"), [{"jiku": j, "atai_a": x, "atai_b": y, "kumi_no_kazu": n} for (j, x, y), n in chigai_kumi.most_common()], ["jiku", "atai_a", "atai_b", "kumi_no_kazu"])
print("出どころの種類の間の組", {f"{a}×{b}／{k}": v for (a, b, k), v in sorted(tot.items())})
print("基準が違う組の、違う軸", {f"{a}×{b}／{j}": v for (a, b, j), v in chigai_jiku.most_common(18)})
print("違い方の多いもの", [(j, x, y, n) for (j, x, y), n in chigai_kumi.most_common(14)])
print("組のある項目", len({m["komoku"] for m in kumi2}), "うち「そろう」組が1つ以上ある項目", len({m["komoku"] for m in kumi2 if m["sorou"]}), "全部の組が「基準が違う」項目", len({m["komoku"] for m in kumi2} - {m["komoku"] for m in kumi2 if m["sorou"] or m["kuichigai_nashi"]}))
