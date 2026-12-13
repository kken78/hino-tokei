"""記述と統計の対応の表を作る（SCHEMA.md 8節）。

使い方：
  python3 -I -B tools/kijutsu_tokei.py --kouho
      統計の名前の字（teigi/tokei-namae.tsv）のある記述を全部出し、taio/yomi-kijutsu-tokei/in.tsv に書く。
      列は n、tokei、kijutsu、namae、inyo、zengo。生成AIの読み手は、この表を読む。
  python3 -I -B tools/kijutsu_tokei.py [--yomi フォルダ] [--out フォルダ]
      読み取りのフォルダ（既定は taio/yomi-kijutsu-tokei/）の in.tsv・yomi-a.tsv・yomi-b.tsv を読み、
      2回とも toriageru の行を taio/kijutsu-tokei.tsv に、それ以外の行を kakunin/kijutsu-tokei-hazure.tsv に書く
      （--out を指定すると、そのフォルダの下の同じ場所に書く）。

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
YOMI_RETSU = ["n", "kubun", "riyu"]
KUBUN = ("toriageru", "chosa", "fumei")
TAIO_RETSU = ["kijutsu", "tokei", "namae", "inyo", "yomi", "nyuryoku", "sha"]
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


def namae_hyo():
    """統計の id → 名前の字の並び（teigi/tokei-namae.tsv の順）。"""
    out = {}
    for r in rd(os.path.join(ROOT, "teigi", "tokei-namae.tsv")):
        out.setdefault(r["tokei"], []).append(r["namae"])
    return out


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
    """名前の字のある記述と統計の組。(記述の ID, 統計の id) → 行。"""
    rows = []
    for nyu, kid, honbun, _ in N.kijutsu(R):
        t = "\n".join(honbun)
        s = N.seiki(t)
        for tk, names in NM.items():
            found = [x for x in names if x in s]
            if found:
                rows.append({"tokei": tk, "kijutsu": kid, "namae": found[0], "inyo": bun(t, found[0]),
                             "zengo": zengo(t, found[0]), "_nyu": nyu})
    for i, r in enumerate(rows, 1):
        r["n"] = str(i)
    return rows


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


def owari(msg, code):
    print(msg)
    sys.exit(code)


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
    NM = namae_hyo()
    R = N.repos()
    rows = kouho(R, NM)

    if a.kouho:
        p = os.path.join(ROOT, YOMI, "in.tsv")
        kaku(p, IN_RETSU, rows)
        print(f"{os.path.relpath(p, ROOT)}：{len(rows)} 行")
        c = Counter((r["tokei"], r["namae"], r["_nyu"]) for r in rows)
        for tk, names in NM.items():
            for x in names:
                print(f"  {tk}「{x}」：" + "、".join(f"{n} {c[(tk, x, n)]}" for n in N.NYURYOKU))
        need = {r["kijutsu"] for r in rows}
        kj, nm = {}, {}
        for _, kid, honbun, name in N.kijutsu(R):
            if kid in need:
                kj[kid], nm[kid] = honbun, name
        print(f"会議録の発言ではない記述（name が{'・'.join(HATSUGEN_DENAI)}）の行：{sum(1 for r in rows if nm[r['kijutsu']] in HATSUGEN_DENAI)}")
        awanai = [r for r in rows if not inyo_shogo(r["inyo"], kj[r["kijutsu"]])]
        naosenai = [r for r in awanai if kirinaoshi(r["namae"], kj[r["kijutsu"]]) is None]
        print(f"引用の字が記述の本文に無い行：{len(awanai)}（対応の表では切り出し直す。切り出し直しても無い行 {len(naosenai)}）")
        for r in awanai:
            print(f"  {r['n']} {r['kijutsu']}")
        return 0

    # ---- 読み取りの結果から、対応の表と、外した行の表を作る ----
    yd = a.yomi
    for fn in ("in.tsv", "yomi-a.tsv", "yomi-b.tsv"):
        if not os.path.exists(os.path.join(yd, fn)):
            owari(f"{os.path.join(yd, fn)} が無い。読み取りの結果がそろってから動かす。", 1)
    inn = rd(os.path.join(yd, "in.tsv"))
    if [(r["n"], r["tokei"], r["kijutsu"], r["namae"], r["inyo"], r["zengo"]) for r in inn] != \
            [(r["n"], r["tokei"], r["kijutsu"], r["namae"], r["inyo"], r["zengo"]) for r in rows]:
        owari("in.tsv が、inputs.lock.json の版と teigi/tokei-namae.tsv から作り直した表と違う。--kouho で作り直し、読み直す。", 1)
    yomi = {}
    for k in ("a", "b"):
        p = os.path.join(yd, f"yomi-{k}.tsv")
        ys = rd(p)
        if ys and list(ys[0].keys()) != YOMI_RETSU:
            owari(f"{p} の列が {YOMI_RETSU} でない", 1)
        d = {}
        for y in ys:
            if y["n"] in d or y["kubun"] not in KUBUN:
                owari(f"{p} の行の形が違う（n が重なるか、kubun が {KUBUN} のどれでもない）：{y}", 1)
            d[y["n"]] = y
        nashi = [r["n"] for r in inn if r["n"] not in d]
        hoka = [n for n in d if n not in {r["n"] for r in inn}]
        if nashi or hoka:
            owari(f"{p} の n が in.tsv と合わない（無い n {nashi[:10]}、in.tsv に無い n {hoka[:10]}）", 1)
        yomi[k] = d

    need = {r["kijutsu"] for r in inn}
    kj = {kid: (nyu, honbun, name) for nyu, kid, honbun, name in N.kijutsu(R) if kid in need}
    taio, hazure = [], []
    n_kirinaoshi = 0
    for r in inn:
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
            riyu.append("2回とも chosa")
        row = {"kijutsu": r["kijutsu"], "tokei": r["tokei"], "namae": r["namae"], "inyo": q,
               "yomi": "一致" if ya["kubun"] == yb["kubun"] else "不一致", "nyuryoku": nyu, "sha": L[nyu]["sha"]}
        if riyu:
            row.update({"yomi_a": ya["kubun"], "yomi_b": yb["kubun"], "riyu_a": ya["riyu"], "riyu_b": yb["riyu"],
                        "riyu": "、".join(riyu)})
            hazure.append(row)
        else:
            taio.append(row)
    kaku(os.path.join(a.out, TAIO), TAIO_RETSU, taio)
    kaku(os.path.join(a.out, HAZURE), HAZURE_RETSU, hazure)
    print(f"in.tsv：{len(inn)} 行")
    print(f"{TAIO}：{len(taio)} 行")
    print(f"{HAZURE}：{len(hazure)} 行")
    for k, v in sorted(Counter(h["riyu"] for h in hazure).items(), key=lambda x: -x[1]):
        print(f"  外した理由「{k}」：{v}")
    print(f"引用の字を本文の正規化した字から切り出し直した行：{n_kirinaoshi}")
    c = Counter((r["tokei"], r["nyuryoku"]) for r in taio)
    for tk in NM:
        if any(c[(tk, n)] for n in N.NYURYOKU):
            print(f"  対応の表 {tk}：" + "、".join(f"{n} {c[(tk, n)]}" for n in N.NYURYOKU))
    return 0


if __name__ == "__main__":
    sys.exit(main())
