# 数の1つ1つに付けた定義の次元を確かめて、表にする。
# もとは、生成AIの読み手が、値の1つ1つに定義の次元を付けた結果（kakunin/jigen-yomi/ の bun*.tsv・hyo-machi*.tsv・hyo-tokei.tsv）。
# このツールが機械で確かめる：次元の値が次元の表（teigi/jigen.tsv）にあること。根拠に写した字（konkyo）が、もとの文・ファイルにあること。
# 通った行を data/jigen/ に、通らない行を kakunin/jigen-hazure.tsv に出す。話題ごとのまとめを kakunin/jigen-matome.tsv に出す。
# 使い方：python3 -B tools/jigen.py <リポジトリを取得したフォルダ> <文の中の数の出どころの文の表（tools/genbun.py の出力）> <全数の調査の komoku2.tsv>
import sys, os, csv, re, json, glob, collections, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPOS, MOTO, KOMOKU2 = sys.argv[1], sys.argv[2], sys.argv[3]
JIGEN = ["toki", "shurui", "han", "kako", "gaisu", "moto", "kaikei", "chiiki"]
COLS = ["id", "wadai"] + JIGEN + ["nen", "taisho", "tani", "inyomoto", "konkyo", "wadai_to", "chu"]
BUN, MACHI, TOKEI = "文の中の数", "表のデータ（町）", "表のデータ（このリポジトリ）"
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
for r in rd(os.path.join(ROOT, "teigi", "jigen.tsv")): kata[r["jigen"]].add(r["atai"])
NAOSHI = rd(os.path.join(ROOT, "teigi", "jigen-naoshi.tsv")); naoshita = collections.Counter()
genbun = {r["行のid"]: r for r in rd(MOTO)}
k2 = {r["項目のID"]: r for r in rd(KOMOKU2)}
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
def jigen_ok(r):
    for j in JIGEN:
        for v in r[j].split("；"):
            if v not in kata[j] and v != "そのほか": return f"次元 {j} の値が次元の表に無い（{v}）"
    return ""
out = {"bun": [], "machi": [], "tokei": []}; hazure = []; sonohoka = collections.Counter()
D = os.path.join(ROOT, "kakunin", "jigen-yomi")
for fn in sorted(os.listdir(D)):
    if not fn.endswith(".tsv"): continue
    kind = "bun" if fn.startswith("bun") else "machi" if fn.startswith("hyo-machi") else "tokei"
    binfo = {}
    if kind == "machi":
        binfo = {r["ban"]: r for r in rd(os.path.join(ROOT, "kakunin", "jigen-in", fn))}
    for r in rd(os.path.join(D, fn)):
        r = {c: (r.get(c) or (r.get("shihyo") if c == "wadai" and kind == "tokei" else "") or "").strip() for c in COLS}
        for c in COLS:  # 読み手が CSV の書き方で引用符を付けたセルは、引用符を外す
            if len(r[c]) >= 2 and r[c][0] == '"' and r[c][-1] == '"': r[c] = r[c][1:-1].replace('""', '"')
            r[c] = r[c].replace('\\"', '"')
        def bad(riyu): hazure.append(dict(r, riyu=riyu, yomi=fn))
        if kind == "machi":
            b = binfo.get(r["id"])
            if b is None: bad("入力に無い id"); continue
            r.update(repo=b["repo"], path=b["path"], ji=b["ji"], hantei=b["hantei"])
            if b["hantei"] == "見つからない": r["jotai"] = "次元を付けない（見つからない行）"; out[kind].append(r); continue
        if r["wadai_to"] not in KT: bad("wadai_to の字が違う"); continue
        # 「そのほか」を、次元の表に足した値に置き直す（teigi/jigen-naoshi.tsv。注と対象の字に決まった字があるとき）。読み手のもとの値は kakunin/jigen-yomi/ に残る
        for j in JIGEN:
            if "そのほか" in r[j].split("；"):
                for n in NAOSHI:
                    if n["jigen"] == j and re.search(n["seiki"], r["chu"] + r["taisho"] + r["inyomoto"]):
                        r[j] = "；".join(dict.fromkeys(v2 for v in r[j].split("；") for v2 in (n["atai"].split("；") if v == "そのほか" else [v]))); naoshita[j] += 1; break
        e = jigen_ok(r)
        if e: bad(e); continue
        for j in JIGEN:
            if "そのほか" in r[j].split("；"): sonohoka[(j, r["chu"][:40])] += 1
        ks = [tsume(x) for x in r["konkyo"].split("；") if tsume(x)]
        if kind == "bun":
            m = genbun.get(r["id"])
            if m is None or m["項目のID"] != r["wadai"]: bad("入力に無い行"); continue
            src = tsume(m["値の字"] + "／" + m["出どころの字"] + "／" + m["前後の文"] + "／" + m["もとの見出し"])
            r.update(genbun_shurui=m["もとの種類"], genbun_id=m["もとのid"] if m["当たり方"] == "1つに決まる" else "", atarikata=m["当たり方"])
        elif kind == "machi":
            src = ftext(r["repo"], r["path"])
            if src is None: bad("ファイルが無い"); continue
            ks = [kanji(x) for x in ks]
        else:
            src = ttext()
        nai = [x for x in ks if x not in src]
        if nai: bad("根拠の字がもとに無い（" + nai[0][:30] + "）"); continue
        if not ks and any(r[j] not in ("分からない", "該当しない", "区別なし", "そのまま", "") for j in ("toki", "shurui", "moto", "kaikei")): r["konkyo_nashi"] = "根拠の字なし"
        out[kind].append(r)
wr(os.path.join(ROOT, "data", "jigen", "bun.tsv"), out["bun"], COLS + ["genbun_shurui", "genbun_id", "atarikata", "konkyo_nashi"])
wr(os.path.join(ROOT, "data", "jigen", "hyo-machi.tsv"), out["machi"], COLS[:2] + ["repo", "path", "ji", "hantei"] + COLS[2:] + ["jotai", "konkyo_nashi"])
wr(os.path.join(ROOT, "data", "jigen", "hyo-tokei.tsv"), [dict(r, shihyo=r["wadai"]) for r in out["tokei"]], ["id", "shihyo"] + COLS[2:] + ["konkyo_nashi"])
wr(os.path.join(ROOT, "kakunin", "jigen-hazure.tsv"), hazure, ["yomi", "id", "wadai", "riyu"] + JIGEN + ["konkyo"])
print("通った行：文の中の数", len(out["bun"]), "表のデータ（町）", len(out["machi"]), "表のデータ（このリポジトリ）", len(out["tokei"]), "／外した行", len(hazure))
print("外した理由", dict(collections.Counter(re.sub(r"（.*", "", h["riyu"]) for h in hazure)))
print("そのほかを置き直した数", dict(naoshita), "残った「そのほか」", sum(sonohoka.values()), [k for k in sonohoka][:8])
# 話題ごとのまとめ（全数の調査の話題の id でまとめる）
taio = collections.defaultdict(list)
for r in rd(os.path.join(ROOT, "teigi", "wadai-taio.tsv")):
    for t in r["shihyo"].split("；"): taio[t].append(r["wadai"])
rows = []
for r in out["bun"]: rows.append((r["wadai"], BUN, r))
for r in out["machi"]:
    if not r.get("jotai"): rows.append((r["wadai"], MACHI, r))
for r in out["tokei"]:
    for z in taio.get(r["wadai"], []): rows.append((z, TOKEI, r))
by = collections.defaultdict(list)
for z, src, r in rows: by[z].append((src, r))
FUMEI = {"分からない", "", "そのほか"}
matome = []; wakare = collections.Counter(); kumi = collections.Counter()
for z in sorted(by):
    rs = by[z]; m = {"wadai": z, "name": k2.get(z, {}).get("名前", ""), "gyo": len(rs)}
    for s in (BUN, MACHI, TOKEI): m[s] = sum(1 for a, _ in rs if a == s)
    m["wadai_to"] = "、".join(f"{k} {v}" for k, v in collections.Counter(r["wadai_to"] for _, r in rs).most_common())
    waka = []
    for j in JIGEN:
        if j == "gaisu": continue
        c = collections.Counter(v for _, r in rs for v in r[j].split("；") if v not in FUMEI and v not in ("該当しない", "区別なし"))
        m[j] = "、".join(f"{k} {v}" for k, v in c.most_common())
        m[j + "_fumei"] = sum(1 for _, r in rs if r[j] == "分からない")
        if len(c) >= 2:
            waka.append(j); wakare[j] += 1
            ks_ = sorted(c)
            for a in range(len(ks_)):
                for b in range(a + 1, len(ks_)): kumi[(j, ks_[a], ks_[b])] += 1
    m["wakareru_jigen"] = "、".join(waka)
    matome.append(m)
wr(os.path.join(ROOT, "kakunin", "jigen-matome.tsv"), matome, ["wadai", "name", "gyo", BUN, MACHI, TOKEI, "wakareru_jigen", "wadai_to"] + [x for j in JIGEN if j != "gaisu" for x in (j, j + "_fumei")])
wr(os.path.join(ROOT, "kakunin", "jigen-kumi.tsv"), [{"jigen": j, "atai1": a, "atai2": b, "wadai_no_kazu": n} for (j, a, b), n in kumi.most_common()], ["jigen", "atai1", "atai2", "wadai_no_kazu"])
print("話題", len(matome), "うち、どれかの次元で定義が分かれる話題", sum(1 for m in matome if m["wakareru_jigen"]))
print("次元ごとの、定義が分かれる話題の数", dict(wakare.most_common()))
print("分かれ方の多い組", [(j, a, b, n) for (j, a, b), n in kumi.most_common(12)])
allr = [r for _, _, r in rows]
for j in JIGEN:
    c = collections.Counter(v for r in allr for v in r[j].split("；"))
    print(j, dict(c.most_common(9)))

# 照らせる組：話題、時点の決め方、値の種類、加工、地域、もとの調査・記録、会計、年が全部読めて、全部同じ値の組。持ち方（文の中の数／表のデータ（町）／表のデータ（このリポジトリ））が2つ以上ある組だけが、値を照らす相手になる
def nen1(s):
    s = unicodedata.normalize("NFKC", s)
    m = re.fullmatch(r"\s*(令和|平成|R|H)\s*(元|\d+)\s*(年度|年|年産|年度課税)?.{0,12}", s)
    if m: 
        n = 1 if m.group(2) == "元" else int(m.group(2))
        return str((2018 if m.group(1) in ("令和", "R") else 1988) + n)
    m = re.fullmatch(r"\s*((?:19|20)\d\d)\s*(年度|年)?.{0,12}", s)
    return m.group(1) if m else ""
KEY = ["toki", "shurui", "kako", "chiiki", "moto", "kaikei"]
grp = collections.defaultdict(list); yomenai = collections.Counter(); n_all = 0
for z, src, r in rows:
    if src == TOKEI: continue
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
print("定義の次元と年が全部読める値", zenbu, "／", n_all, "（読めない次元ごとの値の数", dict(yomenai.most_common()), "）")
print("照らせる組（文の中の数と表のデータ（町）の両方がある）", len(futatsu), "値", sum(len(v) for v in futatsu.values()), "話題", len({k[0] for k in futatsu}))
print("同じ持ち方の中で値が2つ以上ある組", len(onaji_src), "値", sum(len(v) for v in onaji_src.values()))
wr(os.path.join(ROOT, "kakunin", "jigen-terasu.tsv"), [dict(zip(["wadai"] + KEY + ["nen"], k), bun="；".join(i for s, i in v if s == BUN), hyo_machi="；".join(i for s, i in v if s == MACHI)) for k, v in sorted(futatsu.items())], ["wadai"] + KEY + ["nen", "bun", "hyo_machi"])
# 話題の案と違う数
c = collections.Counter((src, r["wadai_to"]) for _, src, r in rows)
print("話題の案と同じ数か", {f"{a}／{b}": n for (a, b), n in sorted(c.items())})
# 持ち方の間の組（同じ話題の、文の中の数 × 表のデータ（町）の値、など）を、読めた次元で3つに分ける
#   定義が全部読めて同じ：比べる次元が全部読めて、全部同じ
#   食い違いなし：読めた次元に食い違いは無いが、読めない次元がある（定義が同じとは言えない）
#   定義が違う：読めた次元に食い違いがある（どの次元かを数える）
# 「；」でつないだ値は、1つでも重なれば食い違いなしとする。年は比べない（表のデータ（町）の年は範囲で書かれているため）
def atai(r, j): return {v for v in r[j].split("；") if v not in ("分からない", "", "そのほか")}
bysrc = collections.defaultdict(lambda: collections.defaultdict(list))
for z, src, r in rows:
    if r["wadai_to"] in ("別の数",): continue  # 話題の案と別の数とされた値は、組にしない
    bysrc[z][src].append(r)
kumi2 = []; tot = collections.Counter(); chigai_jigen = collections.Counter(); chigai_kumi = collections.Counter()
for z in sorted(bysrc):
    for a, b in ((BUN, MACHI), (BUN, TOKEI), (MACHI, TOKEI)):
        A, B = bysrc[z].get(a, []), bysrc[z].get(b, [])
        if not A or not B: continue
        c = collections.Counter(); cj = collections.Counter()
        for x in A:
            for y in B:
                ch = [j for j in KEY if atai(x, j) and atai(y, j) and not (atai(x, j) & atai(y, j))]
                if ch:
                    c["定義が違う"] += 1
                    for j in ch:
                        cj[j] += 1; chigai_jigen[(a, b, j)] += 1
                        chigai_kumi[(j, "、".join(sorted(atai(x, j))), "、".join(sorted(atai(y, j))))] += 1
                elif all(atai(x, j) and atai(y, j) for j in KEY): c["定義が全部読めて同じ"] += 1
                else: c["食い違いなし"] += 1
        for k, v in c.items(): tot[(a, b, k)] += v
        kumi2.append({"wadai": z, "name": k2.get(z, {}).get("名前", ""), "kumi": f"{a} × {b}", "atai_a": len(A), "atai_b": len(B), "zenbu_onaji": c["定義が全部読めて同じ"], "kuichigai_nashi": c["食い違いなし"], "teigi_ga_chigau": c["定義が違う"], "chigau_jigen": "、".join(f"{j} {n}" for j, n in cj.most_common())})
wr(os.path.join(ROOT, "kakunin", "jigen-kumi-aida.tsv"), kumi2, ["wadai", "name", "kumi", "atai_a", "atai_b", "zenbu_onaji", "kuichigai_nashi", "teigi_ga_chigau", "chigau_jigen"])
wr(os.path.join(ROOT, "kakunin", "jigen-chigai-kumi.tsv"), [{"jigen": j, "atai_a": x, "atai_b": y, "kumi_no_kazu": n} for (j, x, y), n in chigai_kumi.most_common()], ["jigen", "atai_a", "atai_b", "kumi_no_kazu"])
print("持ち方の間の組", {f"{a}×{b}／{k}": v for (a, b, k), v in sorted(tot.items())})
print("定義が違う組の、違う次元", {f"{a}×{b}／{j}": v for (a, b, j), v in chigai_jigen.most_common(18)})
print("違い方の多いもの", [(j, x, y, n) for (j, x, y), n in chigai_kumi.most_common(14)])
print("組のある話題", len({m["wadai"] for m in kumi2}), "うち「定義が全部読めて同じ」組が1つ以上ある話題", len({m["wadai"] for m in kumi2 if m["zenbu_onaji"]}), "全部の組が「定義が違う」話題", len({m["wadai"] for m in kumi2} - {m["wadai"] for m in kumi2 if m["zenbu_onaji"] or m["kuichigai_nashi"]}))
