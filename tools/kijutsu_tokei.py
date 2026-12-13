"""記述と統計の対応の表を作る（SCHEMA.md 8節）。

使い方：
  python3 -I -B tools/kijutsu_tokei.py --kouho
      名前の字（teigi/tokei-namae.tsv。統計の名前と項目の名前）のある記述と統計の組を全部出し、
      taio/yomi-kijutsu-tokei/in.tsv に足し書きする。in.tsv にいまある行は変えず、in.tsv にまだ無い組だけを、
      いまある行の番号に続けて足す。列は n、tokei、kijutsu、namae、inyo、zengo。
      あわせて、2回めの読み取りに渡す表 in-2.tsv（in.tsv の n が IN2_KARA からの行に列 shu を足した表）を書く。
      生成AIの読み手は、この表を読む。
  python3 -I -B tools/kijutsu_tokei.py [--yomi フォルダ] [--out フォルダ]
      読み取りのフォルダ（既定は taio/yomi-kijutsu-tokei/）の in.tsv と、yomi-a*.tsv・yomi-b*.tsv の全部を読み、
      2回とも toriageru の行を taio/kijutsu-tokei.tsv に、それ以外の行を kakunin/kijutsu-tokei-hazure.tsv に書く
      （--out を指定すると、そのフォルダの下の同じ場所に書く）。読み取りの無い行は、どちらの表にも入れず、その数を出す。

入力の clone の場所は tools/nyuryoku.py の説明のとおり（環境変数）。clone が無いときは、何もせずに、要る物を示して
終了コード 2 で終わる。表の形と決まりに合わないときは、終了コード 1 で止める。
"""
import argparse
import csv
import os
import re
import sys
import unicodedata
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nyuryoku as N  # noqa: E402

ROOT = N.ROOT
YOMI = os.path.join("taio", "yomi-kijutsu-tokei")
TAIO = os.path.join("taio", "kijutsu-tokei.tsv")
HAZURE = os.path.join("kakunin", "kijutsu-tokei-hazure.tsv")
IN_RETSU = ["n", "tokei", "kijutsu", "namae", "inyo", "zengo"]
IN2_RETSU = ["n", "tokei", "kijutsu", "namae", "shu", "inyo", "zengo"]
IN2_KARA = 164   # in-2.tsv に写す行の番号の始め（1〜163 は 2026-12-13 の1回めの読み取りの行）
YOMI_RETSU = ["n", "kubun", "riyu"]
RE_YOMI = re.compile(r"^yomi-([ab])(?:-([0-9]+))?\.tsv$")
KUBUN = ("toriageru", "chosa", "betsu", "fumei")
SHU = ("統計の名前", "項目の名前")
TAIO_RETSU = ["kijutsu", "tokei", "namae", "shu", "inyo", "yomi", "nyuryoku", "sha"]
HAZURE_RETSU = TAIO_RETSU + ["yomi_a", "yomi_b", "riyu_a", "riyu_b", "riyu"]
HATSUGEN_DENAI = ("（会議録情報）", "（本文）")   # 発言ではないもの（会議録の情報と目次）
ZENGO = 350      # 前後の本文の字数（名前の字の前と後）
INYO_NAGASA = 160  # 引用の1文がこれより長いときは、名前の字の前後60字にする


def rd(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def kaku(path, retsu, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(retsu) + "\n")
        for r in rows:
            f.write("\t".join(str(r[c]).replace("\t", " ").replace("\n", " ") for c in retsu) + "\n")


def owari(msg, code):
    print(msg)
    sys.exit(code)


def namae_hyo():
    """統計の id → 名前の字の並び（teigi/tokei-namae.tsv の順）と、(統計の id, 名前の字) → 字の種類（shu）。"""
    out, shu = {}, {}
    for r in rd(os.path.join(ROOT, "teigi", "tokei-namae.tsv")):
        if r.get("shu") not in SHU:
            owari(f"teigi/tokei-namae.tsv の shu が {SHU} のどれでもない：{r}", 1)
        out.setdefault(r["tokei"], []).append(r["namae"])
        shu[(r["tokei"], r["namae"])] = r["shu"]
    return out, shu


def bun(text, word):
    """本文の中の、word を含む1文（「。」で区切る。改行は除いてつなぐ）。長い文は word の前後60字。"""
    t = unicodedata.normalize("NFKC", text).replace("\f", "")
    t = re.sub(r"\s*\n\s*", "", t)
    i = t.find(word)
    if i < 0:
        t2 = re.sub(r"\s", "", t)
        i = t2.find(word)
        t = t2
    a = t.rfind("。", 0, i) + 1
    b = t.find("。", i)
    b = len(t) if b < 0 else b + 1
    if b - a > INYO_NAGASA:
        a, b = max(a, i - 60), min(b, i + len(word) + 60)
    return t[a:b].strip()


def zengo(text, word):
    """名前の字の前後の本文（前後 ZENGO 字まで。空白と改行は1字の空白にする。続きがあれば「…」を付ける）。"""
    z = re.sub(r"\s", " ", text.replace("\f", ""))
    i = z.find(word)
    if i < 0:
        i = 0
    a, b = max(0, i - ZENGO), min(len(z), i + len(word) + ZENGO)
    return ("…" if a > 0 else "") + z[a:b] + ("…" if b < len(z) else "")


def kouho(R, NM):
    """名前の字のある記述と統計の組の並び（記述の並びの順、組ごとに名前の字の表の順で最初の字の1行）。
    _found は、その記述にある、その統計の名前の字の全部（名前の字の表の順）。"""
    rows = []
    for nyu, kid, honbun, _ in N.kijutsu(R):
        t = "\n".join(honbun)
        s = N.seiki(t)
        for tk, names in NM.items():
            found = [x for x in names if x in s]
            if found:
                rows.append({"tokei": tk, "kijutsu": kid, "namae": found[0], "inyo": bun(t, found[0]),
                             "zengo": zengo(t, found[0]), "_nyu": nyu, "_found": found})
    return rows


def kumi(r):
    return (r["kijutsu"], r["tokei"])


def tsukiawase(inn, rows):
    """in.tsv の行と、作り直した組の並びを突き合わせる。
    返す物：(中身が違う行の n, 余分な組の n, 足りない組の並び)。
    余分な組は、in.tsv にあって作り直した並びに無い組。足りない組は、作り直した並びにあって in.tsv に無い組。"""
    d = {kumi(r): r for r in rows}
    chigau, yobun = [], []
    for r in inn:
        k = kumi(r)
        if k not in d:
            yobun.append(r["n"])
        elif tuple(r[c] for c in IN_RETSU[1:]) != tuple(d[k][c] for c in IN_RETSU[1:]):
            chigau.append(r["n"])
    aru = {kumi(r) for r in inn}
    tarinai = [r for r in rows if kumi(r) not in aru]
    return chigau, yobun, tarinai


def in2(inn, SH):
    """in.tsv の n が IN2_KARA からの行に、列 shu を足した行。"""
    return [dict(r, shu=SH[(r["tokei"], r["namae"])]) for r in inn if int(r["n"]) >= IN2_KARA]


def inyo_shogo(inyo, honbun):
    """引用の字を正規化した字が、記述の本文（会議録は段落、ページは data/text_raw か data/text のページ）を
    正規化した字に含まれるか。"""
    q = N.seiki(inyo)
    return bool(q) and any(q in N.seiki(h) for h in honbun)


def kirinaoshi(namae, honbun):
    """本文を正規化した字から、名前の字を含む1文を切り出し直す。照合に通る字が無ければ None。"""
    for h in honbun:
        s = N.seiki(h)
        if namae in s:
            q = bun(s, namae)
            if inyo_shogo(q, [h]) and namae in q:
                return q
    return None


def in_yomu(p):
    """in.tsv を読み、列と番号（1からの続き番号）を確認する。無ければ空。"""
    if not os.path.exists(p):
        return []
    inn = rd(p)
    with open(p, encoding="utf-8") as f:
        h = f.readline().rstrip("\n").split("\t")
    if h != IN_RETSU:
        owari(f"{p} の列が {IN_RETSU} でない", 1)
    bad = [r["n"] for i, r in enumerate(inn, 1) if r["n"] != str(i)]
    if bad:
        owari(f"{p} の n が1からの続き番号でない：{bad[:10]}", 1)
    return inn


def yomi_yomu(yd):
    """yomi-a*.tsv と yomi-b*.tsv を全部読む。{"a": {n: 行}, "b": {n: 行}} と、読んだファイルの名前。n が重なれば止める。"""
    yomi, files = {"a": {}, "b": {}}, {"a": [], "b": []}
    ms = [m for m in map(RE_YOMI.match, os.listdir(yd)) if m]
    for m in sorted(ms, key=lambda m: (m.group(1), int(m.group(2) or 1))):
        fn = m.group(0)
        k, p = m.group(1), os.path.join(yd, fn)
        files[k].append(fn)
        ys = rd(p)
        with open(p, encoding="utf-8") as f:
            h = f.readline().rstrip("\n").split("\t")
        if h != YOMI_RETSU:
            owari(f"{p} の列が {YOMI_RETSU} でない", 1)
        for y in ys:
            if y["kubun"] not in KUBUN:
                owari(f"{p} の kubun が {KUBUN} のどれでもない：{y}", 1)
            if y["n"] in yomi[k]:
                owari(f"yomi-{k}*.tsv の n が重なる（{yomi[k][y['n']]['_fn']} と {fn}）：{y['n']}", 1)
            yomi[k][y["n"]] = dict(y, _fn=fn)
    return yomi, files


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--kouho", action="store_true")
    ap.add_argument("--yomi", default=os.path.join(ROOT, YOMI))
    ap.add_argument("--out", default=ROOT)
    a = ap.parse_args(argv)

    nai = N.tarinai()
    if nai:
        print("入力の clone が無いので、何もしない。要る物：")
        for n, why in nai:
            print(f"  - {n}（inputs.lock.json の sha）：{why}")
        sys.exit(2)
    L = N.lock()
    NM, SH = namae_hyo()
    R = N.repos()
    rows = kouho(R, NM)

    if a.kouho:
        p = os.path.join(ROOT, YOMI, "in.tsv")
        inn = in_yomu(p)
        chigau, yobun, tarinai = tsukiawase(inn, rows)
        if chigau or yobun:
            owari(f"{p} にいまある行が、inputs.lock.json の版と teigi/tokei-namae.tsv から作り直した組と違う"
                  f"（中身が違う n {chigau[:10]}、作り直した組に無い n {yobun[:10]}）。足し書きしない。", 1)
        aru = {kumi(r) for r in inn}
        for i, r in enumerate(tarinai, len(inn) + 1):
            r["n"] = str(i)
        zen = inn + tarinai
        kaku(p, IN_RETSU, zen)
        p2 = os.path.join(ROOT, YOMI, "in-2.tsv")
        kaku(p2, IN2_RETSU, in2(zen, SH))
        print(f"{os.path.relpath(p, ROOT)}：{len(zen)} 行（いまあった行 {len(inn)}、足した行 {len(tarinai)}）")
        print(f"{os.path.relpath(p2, ROOT)}：{len(in2(zen, SH))} 行（in.tsv の n が {IN2_KARA} からの行）")
        print("名前の字ごと、入力ごとの組の数。足した：足した行の数。すでにある：その字のある組で、in.tsv にすでにあったので足さなかった数。"
              "前の字：その字のある組で、名前の字の表の順で前の字の行として足した数")
        tasu = Counter((r["tokei"], r["namae"], r["_nyu"]) for r in tarinai)
        sude = Counter((r["tokei"], x, r["_nyu"]) for r in rows if kumi(r) in aru for x in r["_found"])
        mae = Counter((r["tokei"], x, r["_nyu"]) for r in tarinai for x in r["_found"][1:])
        for tk, names in NM.items():
            for x in names:
                print(f"  {tk}「{x}」（{SH[(tk, x)]}）：" + "、".join(
                    f"{n} 足した {tasu[(tk, x, n)]}・すでにある {sude[(tk, x, n)]}・前の字 {mae[(tk, x, n)]}" for n in N.NYURYOKU))
        need = {r["kijutsu"] for r in zen}
        kj, nm = {}, {}
        for _, kid, honbun, name in N.kijutsu(R):
            if kid in need:
                kj[kid], nm[kid] = honbun, name
        for nmz, t in (("in.tsv の全部", zen), ("足した行", tarinai)):
            print(f"{nmz}：会議録の発言ではない記述（name が{'・'.join(HATSUGEN_DENAI)}）の行："
                  f"{sum(1 for r in t if nm[r['kijutsu']] in HATSUGEN_DENAI)}")
            awanai = [r for r in t if not inyo_shogo(r["inyo"], kj[r["kijutsu"]])]
            naosenai = [r for r in awanai if kirinaoshi(r["namae"], kj[r["kijutsu"]]) is None]
            print(f"{nmz}：引用の字が記述の本文に無い行：{len(awanai)}（対応の表では切り出し直す。切り出し直しても無い行 {len(naosenai)}）")
            for r in awanai:
                print(f"  {r['n']} {r['kijutsu']}" + ("（切り出し直しても無い）" if r in naosenai else ""))
        return 0

    # ---- 読み取りの結果から、対応の表と、外した行の表を作る ----
    yd = a.yomi
    if not os.path.exists(os.path.join(yd, "in.tsv")):
        owari(f"{os.path.join(yd, 'in.tsv')} が無い。", 1)
    inn = in_yomu(os.path.join(yd, "in.tsv"))
    chigau, yobun, tarinai = tsukiawase(inn, rows)
    if chigau or yobun or tarinai:
        owari("in.tsv が、inputs.lock.json の版と teigi/tokei-namae.tsv から作り直した組と合わない"
              f"（中身が違う n {chigau[:10]}、作り直した組に無い n {yobun[:10]}、in.tsv に無い組 {len(tarinai)}）。"
              "足りない組は --kouho で足す。いまある行が違うときは、in.tsv を作り直し、読み直す。", 1)
    p2 = os.path.join(yd, "in-2.tsv")
    if in2(inn, SH):
        if not os.path.exists(p2) or [tuple(r[c] for c in IN2_RETSU) for r in rd(p2)] != \
                [tuple(r[c] for c in IN2_RETSU) for r in in2(inn, SH)]:
            owari(f"{p2} が、in.tsv の n が {IN2_KARA} からの行と違う。--kouho で書き直す。", 1)
    yomi, files = yomi_yomu(yd)
    ban = {r["n"] for r in inn}
    for k in ("a", "b"):
        hoka = sorted((n for n in yomi[k] if n not in ban), key=int)
        if hoka:
            owari(f"yomi-{k}*.tsv に、in.tsv に無い n がある：{hoka[:10]}", 1)

    need = {r["kijutsu"] for r in inn}
    kj = {kid: (nyu, honbun, name) for nyu, kid, honbun, name in N.kijutsu(R) if kid in need}
    taio, hazure, minyomi = [], [], []
    n_kirinaoshi = 0
    for r in inn:
        if r["n"] not in yomi["a"] or r["n"] not in yomi["b"]:
            minyomi.append(r)
            continue
        nyu, honbun, name = kj[r["kijutsu"]]
        ya, yb = yomi["a"][r["n"]], yomi["b"][r["n"]]
        riyu = []
        if name in HATSUGEN_DENAI:
            riyu.append(f"会議録の発言ではない（name が{name}）")
        q = r["inyo"]
        if not inyo_shogo(q, honbun):
            q2 = kirinaoshi(r["namae"], honbun)
            if q2 is None:
                riyu.append("引用の字が本文に無い")
            else:
                q = q2
                n_kirinaoshi += 1
        if ya["kubun"] == yb["kubun"] == "toriageru":
            pass
        elif "fumei" in (ya["kubun"], yb["kubun"]):
            riyu.append("どちらかが fumei")
        elif ya["kubun"] != yb["kubun"]:
            riyu.append("2回の区分が違う")
        else:
            riyu.append(f"2回とも {ya['kubun']}")
        row = {"kijutsu": r["kijutsu"], "tokei": r["tokei"], "namae": r["namae"], "shu": SH[(r["tokei"], r["namae"])],
               "inyo": q, "yomi": "一致" if ya["kubun"] == yb["kubun"] else "不一致", "nyuryoku": nyu, "sha": L[nyu]["sha"]}
        if riyu:
            row.update({"yomi_a": ya["kubun"], "yomi_b": yb["kubun"], "riyu_a": ya["riyu"], "riyu_b": yb["riyu"],
                        "riyu": "、".join(riyu)})
            hazure.append(row)
        else:
            taio.append(row)
    kaku(os.path.join(a.out, TAIO), TAIO_RETSU, taio)
    kaku(os.path.join(a.out, HAZURE), HAZURE_RETSU, hazure)
    print(f"in.tsv：{len(inn)} 行")
    print(f"読んだ読み取りの結果：{'、'.join(files['a'] + files['b']) or '無し'}")
    print(f"読み取りの済んでいない行（2回のどちらかが無い。どちらの表にも入れない）：{len(minyomi)}"
          + (f"（n {minyomi[0]['n']}〜{minyomi[-1]['n']}）" if minyomi else ""))
    print(f"{TAIO}：{len(taio)} 行")
    print(f"{HAZURE}：{len(hazure)} 行")
    for k, v in sorted(Counter(h["riyu"] for h in hazure).items(), key=lambda x: -x[1]):
        print(f"  外した理由「{k}」：{v}")
    print(f"引用の字を本文の正規化した字から切り出し直した行：{n_kirinaoshi}")
    c = Counter((r["tokei"], r["shu"], r["nyuryoku"]) for r in taio)
    for tk in NM:
        for sh in SHU:
            if any(c[(tk, sh, n)] for n in N.NYURYOKU):
                print(f"  対応の表 {tk}（{sh}）：" + "、".join(f"{n} {c[(tk, sh, n)]}" for n in N.NYURYOKU))
    return 0


if __name__ == "__main__":
    sys.exit(main())
