"""数値ごとの対応の表を作る（SCHEMA.md 9節）。生成AIを使わない。

使い方：
  python3 -I -B tools/kijutsu_atai.py [--out フォルダ]
      照合の結果の6つの表（kakunin/ の furusato-shogo.tsv、jinko-dotai-shogo.tsv、kome-shogo.tsv、noka-shogo.tsv、
      shichomin-keizai-shogo.tsv、kokusei-keikaku.tsv）の行の全部を、対応の表 taio/kijutsu-atai.tsv か、
      まだ対応にできていない行の表 kakunin/kijutsu-atai-mada.tsv の、どちらか1つに書く
      （--out を指定すると、そのフォルダの下の同じ場所に書く）。

入力の clone の場所は tools/nyuryoku.py の説明のとおり（環境変数）。clone が無いときは、何もせずに、要る物を示して
終了コード 2 で終わる。決まり（SCHEMA.md 9節）に合わない行があったときは、終了コード 1 で止める。

作り方（SCHEMA.md 9.1）：
  1. 行の、町の資料の側の列の字から、記述の ID（pt・doc）を作る。計画の行は、印刷のページに、計画の JSON
     （data/plans/<id>.json）の出典の pdf_page_offset（pdf_page_offsets）を足して PDF のページにする。
  2. 行の、町の資料の側の数値から、照合する字の候補を作る（行の字のままと、整数の部分に3桁ごとの「,」を入れた字）。
  3. 候補の字が、記述の本文（data/text_raw か data/text のどちらか1つのページ）にあるかを照合する。
  4. 行の項目・地域・時点で、数値の表（data/atai/）の行を1つ引き、照合の結果の表の統計の側の値と同じかを確認する。
  5. 3と4の両方に通った行を対応の表に、それ以外を、まだ対応にできていない行の表に書く。
"""
import argparse
import csv
import io
import json
import os
import re
import sys
import unicodedata
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nyuryoku as N  # noqa: E402

ROOT = N.ROOT
TAIO = os.path.join("taio", "kijutsu-atai.tsv")
MADA = os.path.join("kakunin", "kijutsu-atai-mada.tsv")
TAIO_RETSU = ["kijutsu", "ji", "inyo", "toki", "suji", "chiiki", "jiten", "atai", "kekka", "chu", "moto", "nyuryoku", "sha"]
MADA_RETSU = ["moto", "kijutsu", "atai_ji", "riyu", "chu"]
INYO_ZENGO = 30   # 引用の字の、ji の前と後の字数
HINO = "日野町"

# 対応の表に入れない理由（SCHEMA.md 9.3）。2つ以上あたるときは、上にあるものを書く
R_KAIGIROKU = "相手が会議録の材料（発言の ID が無い）"
R_HOKA = "相手が入力に無いリポジトリ（hino-dashboard）"
R_AITE = "照合する相手が無い行"
R_HANI = "ページが1つに決まらない"
R_PAGE_NASHI = "資料とページの字が無い"
R_MOJI = "ページに文字が無い"
R_HONBUN = "数値の字がページの本文に無い"
R_ATAI = "数値の表の行が1つに決まらない（統計の側の値が無い行を含む）"
RIYU = [R_KAIGIROKU, R_HOKA, R_AITE, R_HANI, R_PAGE_NASHI, R_MOJI, R_HONBUN, R_ATAI]

# 照合の結果の6つの表ごとの列。
#   basho：町の資料の側の場所の字の列。atai：町の資料の側の数値の列（SCHEMA.md 9.1 の2）。kekka：結果の字の列。
#   toki：資料の時点の字の列。komoku：項目の列。kono：統計の側の値の列。chu：注に写す列（基準の違いと注）。
#   chiiki：地域の列。None の表は、照合の結果の表を書いたツールが、日野町の行だけを引いて照合している
#     （tools/furusato.py の add の HINO、tools/jinko-dotai.py の add の「日野町」、tools/noka.py の hino、
#     tools/kokusei.py の mine。会議録の材料の行は、この限りでない。材料の行は対応の表に入れない）。
#   jiten：数値の表の行を引く時点の列と、引き方（jiten は数値の表の jiten の字と同じ字、nen は数値の表の nen、
#     wareki は「R2」「平成7年」などの字を tools/kokusei.py の seireki と同じ決まりで西暦にして、数値の表の nen）。
HYO = {
    "furusato-shogo.tsv": dict(basho=["moto", "basho"], atai="aite_atai", kekka="kekka", toki="toshi", komoku="komoku",
                               kono="kono_atai", chu=["kijun", "chu"], chiiki=None, jiten=("jiten", "kono_jiten")),
    "jinko-dotai-shogo.tsv": dict(basho=["repo", "path", "doko"], atai="sono_atai", kekka="kekka", toki="toshi",
                                  komoku="komoku", kono="kono_atai", chu=["kijun", "chu"], chiiki=None, jiten=("nen", "nen")),
    "kome-shogo.tsv": dict(basho=["aite", "aite_basho"], atai=None, kekka="hantei", toki="nen", komoku="komoku",
                           kono="waga", chu=["chu"], chiiki="chiiki", jiten=("nen", "nen")),
    "noka-shogo.tsv": dict(basho=["saki", "basho"], atai="saki_atai", kekka="kekka", toki="toshi", komoku="komoku",
                           kono="kono_atai", chu=["chu"], chiiki=None, jiten=("nen", "nen")),
    "shichomin-keizai-shogo.tsv": dict(basho=["keikaku"], atai="keikaku_atai", kekka="kekka", toki="toshi",
                                       komoku="komoku", kono="kono_atai", chu=["chu"], chiiki="chiiki", jiten=("nen", "toshi")),
    "kokusei-keikaku.tsv": dict(basho=["keikaku"], atai="keikaku_atai", kekka="kekka", toki="toshi", komoku="komoku",
                                kono="kono_atai", chu=["chu"], chiiki=None, jiten=("wareki", "toshi")),
}
# noka-shogo.tsv の kono_atai は「<項目の名前> <値>」を「；」か「、」でつないだ字。名前は tools/noka.py の NAMAE と同じ
NOKA_NAMAE = {"noka-sonoka": "総農家数", "noka-hanbai": "販売農家数", "noka-jikyu": "自給的農家数",
              "noka-keieitai": "農業経営体数", "noka-keieitai-kojin": "個人経営体", "noka-keieitai-dantai": "団体経営体",
              "noka-kochi-sonoka": "総農家の経営耕地面積", "noka-kochi-hanbai": "販売農家の経営耕地面積",
              "noka-kochi-keieitai": "農業経営体の経営耕地面積"}

RE_PLAN = re.compile(r"(?:data/plans/)?([a-z0-9][a-z0-9-]*)\.json")
RE_SRC = re.compile(r"(?:^|[\s（(」])([A-Za-z0-9_.-]+) p\.([0-9]+)(?:-([0-9]+))?")
RE_DOCP = re.compile(r"(?:^|\s)([a-z0-9][a-z0-9-]*-[a-z0-9-]+) p\.?([0-9]+)(?:\s|$)")
RE_LINE = re.compile(r"^([0-9]+)(?:〜([0-9]+))?行")
RE_KOME = re.compile(r"^([a-z0-9][a-z0-9-]*) ([0-9]+) ")


class Tomaru(Exception):
    pass


def rd(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def kaku(path, retsu, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(retsu) + "\n")
        for r in rows:
            f.write("\t".join(re.sub(r"[\t\n\r\f]", " ", str(r[c])) for c in retsu) + "\n")


def seireki(lab):
    """「R2」「平成7年」「S22」「昭和60」などの字 → 西暦の年（tools/kokusei.py の seireki と同じ決まり）。読めなければ None。"""
    t = unicodedata.normalize("NFKC", str(lab))
    m = re.search(r"\((\d{4})\)", t)
    if m:
        return int(m.group(1))
    m = re.match(r"^(T|S|H|R|大正|昭和|平成|令和)(\d+|元)(年)?$", t.replace(" ", ""))
    if not m:
        return None
    n = 1 if m.group(2) == "元" else int(m.group(2))
    return {"T": 1911, "大正": 1911, "S": 1925, "昭和": 1925, "H": 1988, "平成": 1988, "R": 2018, "令和": 2018}[m.group(1)] + n


class Ctx:
    def __init__(self):
        self.R = {k: N.Repo(k) for k in (N.SP, N.TD)}
        self.plans = {}
        self.si = {(r["id"], r["file"].rsplit(".", 1)[0]) for r in self.R[N.SP].tsv("data/sources_index.tsv")}
        self.td_ids = {r["id"] for r in self.R[N.TD].tsv("data/sources.tsv")}
        self.pages = {}

    def plan(self, pid):
        if pid not in self.plans:
            t = self.R[N.SP].text(f"data/plans/{pid}.json")
            self.plans[pid] = json.loads(t.replace("｢", "").replace("｣", "")) if t else None
        return self.plans[pid]

    def pdf_page(self, pid, fid, printed):
        p = self.plan(pid)
        s = next((x for x in (p or {}).get("sources", []) if x["id"] == fid), None)
        if s is None:
            return None
        if s.get("pdf_page_offsets"):
            for e in s["pdf_page_offsets"]:
                if printed >= e["from"] and (e.get("to") is None or printed <= e["to"]):
                    return printed + e["offset"]
            return None
        return printed + (s.get("pdf_page_offset") or 0)

    def page(self, kid, layer):
        """記述の ID（pt・doc）→ そのページの字（layer は text_raw か text）。無ければ空の字。"""
        key = (kid, layer)
        if key not in self.pages:
            m = N.RE_ID.match(kid)
            if m.group("pid"):
                t = self.R[N.SP].text(N.pt_file(m.group("pid"), m.group("name"), layer)) or ""
                n = int(m.group("ppage"))
            else:
                t = self.R[N.TD].text(N.doc_file(m.group("did"), layer)) or ""
                n = int(m.group("dpage"))
            ps = N.pages(t)
            self.pages[key] = ps[n - 1] if n <= len(ps) else ""
        return self.pages[key]


def kijutsu_id(ctx, name, r):
    """行 → dict(kind, id, riyu, shosai)。kind は pt・doc・kaigiroku・hoka・nashi。
    id は記述の ID にできたとき。riyu は ID にできないときの理由（SCHEMA.md 9.3 の字）、shosai はその詳しい字。"""
    s = " ".join(r[c] for c in HYO[name]["basho"])
    if re.search(r"材料.*gyo[0-9]*\.tsv|gyo[0-9]*\.tsv.*材料|（材料）gyo", s):
        return dict(kind="kaigiroku", riyu=R_KAIGIROKU, shosai=s)
    if "hino-dashboard" in s:
        return dict(kind="hoka", riyu=R_HOKA, shosai=s)
    if "hino-town-docs" in s:
        m = RE_DOCP.search(s)
        if "data/struct/" in s and m and m.group(1) in ctx.td_ids:
            return dict(kind="doc", id=f"doc:{m.group(1)}/{m.group(2)}")
        mk = RE_KOME.match(r.get("aite", "")) if name == "kome-shogo.tsv" else None
        if mk and mk.group(1) in ctx.td_ids:
            return dict(kind="doc", id=f"doc:{mk.group(1)}/{mk.group(2)}")
        ml = re.search(r"data/text/([a-z0-9-]+)\.txt", s)
        ln = RE_LINE.match(r.get("basho", ""))
        if ml and ln and ml.group(1) in ctx.td_ids:
            t = ctx.R[N.TD].text(f"data/text/{ml.group(1)}.txt") or ""
            # 行の番号は、Python の splitlines の数え方（改ページ \f も行の区切りに数える）で書かれている
            lines = t.splitlines(keepends=True)
            a = int(ln.group(1))
            b = int(ln.group(2) or a)
            if 1 <= a <= b <= len(lines):
                pa = "".join(lines[:a - 1]).count("\f") + 1
                pb = "".join(lines[:b - 1]).count("\f") + 1
                if pa != pb:
                    return dict(kind="doc", riyu=R_HANI, shosai=f"data/text の {a}〜{b}行が2つのページにまたがる")
                return dict(kind="doc", id=f"doc:{ml.group(1)}/{pa}")
        return dict(kind="doc", riyu=R_PAGE_NASHI, shosai=s)
    if "shiga-hino-plans" in s or ".json" in s:
        m = RE_PLAN.search(s)
        if not m:
            return dict(kind="pt", riyu=R_PAGE_NASHI, shosai="計画の JSON の字が無い：" + s)
        pid = m.group(1)
        srcs = RE_SRC.findall(s)
        if not srcs:
            return dict(kind="pt", riyu=R_PAGE_NASHI, shosai="ページの字が無い：" + s)
        fid, a, b = srcs[0]
        if b and b != a:
            return dict(kind="pt", riyu=R_HANI, shosai=f"{fid} p.{a}-{b}")
        if (pid, fid) not in ctx.si:
            raise Tomaru(f"{name}：計画の資料の台帳（data/sources_index.tsv）に {pid}/{fid} が無い：{s}")
        pp = ctx.pdf_page(pid, fid, int(a))
        if pp is None:
            raise Tomaru(f"{name}：印刷のページ {fid} p.{a} を PDF のページにできない：{s}")
        return dict(kind="pt", id=f"pt:{pid}/{fid}/{pp}")
    return dict(kind="nashi", riyu=R_AITE, shosai=s)


def kouho(v):
    """町の資料の側の数値の字 → 照合する字の候補（行の字のまま、整数の部分に3桁ごとの「,」を入れた字）。"""
    v = (v or "").strip()
    out = [v] if v else []
    m = re.fullmatch(r"(-?)([0-9]+)(\.[0-9]+)?", v)
    if m and len(m.group(2)) > 3:
        out.append(m.group(1) + f"{int(m.group(2)):,}" + (m.group(3) or ""))
    return out


def seiki_map(s):
    """本文を、hino-context の SCHEMA.md 3節の正規化のうち、NFKC とページ番号の除去をかけた字にする（空白は残す）。
    返す物：(正規化した字, 正規化した字の1字ごとの、もとの字の位置)。"""
    cs, ix = [], []
    for i, ch in enumerate(s):
        for c in unicodedata.normalize("NFKC", ch):
            cs.append(c)
            ix.append(i)
    t = "".join(cs)
    for rx, nokosu in ((r"\n[0-9]+-[0-9]+", 1), (r"-[0-9]+-", 0)):
        keep = [True] * len(t)
        for m in re.finditer(rx, t):
            for k in range(m.start() + nokosu, m.end()):
                keep[k] = False
        t = "".join(c for c, k in zip(t, keep) if k)
        ix = [i for i, k in zip(ix, keep) if k]
    return t, ix


def sagasu(ji, honbun):
    """正規化した本文の中の、ji の場所の並び（前後に別の数字、「,」、「.」が続かないもの）。(はじめ, おわり) はもとの字の位置。"""
    t, ix = seiki_map(honbun)
    q = unicodedata.normalize("NFKC", ji)
    out = []
    for m in re.finditer(r"(?<![0-9,.])" + re.escape(q) + r"(?![0-9,.])", t):
        out.append((ix[m.start()], ix[m.end() - 1] + 1))
    return out


def honbun_shogo(ctx, kid, v):
    """数値の字の候補が、記述の本文にあるか。
    返す物：None（ページに文字が無い）か、False（無い）か、dict(ji, inyo, kazu)。"""
    hon = [ctx.page(kid, "text_raw"), ctx.page(kid, "text")]
    if not any(h.strip() for h in hon):
        return None
    for q in kouho(v):
        for h in hon:
            ba = sagasu(q, h)
            if not ba:
                continue
            a, b = ba[0]
            ji = h[a:b]
            inyo = ""
            if len(ba) == 1:
                inyo = re.sub(r"[\t\n\r\f]", " ", h[max(0, a - INYO_ZENGO):b + INYO_ZENGO])
                if not (N.seiki(ji) in N.seiki(inyo) and N.seiki(inyo) in N.seiki(h)):
                    raise Tomaru(f"{kid}：引用の字が本文と照合できない：{inyo}")
            return dict(ji=ji, inyo=inyo, kazu=len(ba))
    return False


def kono_atai(name, r):
    """照合の結果の表の、統計の側の値。noka-shogo.tsv は kono_atai の字から、komoku の項目の値を取り出す。
    取り出せないときは None。"""
    v = r[HYO[name]["kono"]].strip()
    if name != "noka-shogo.tsv":
        return v or None
    k = r["komoku"]
    if not k or "；" in k or k not in NOKA_NAMAE:
        return None
    for e in re.split(r"[；、]", v):
        m = re.fullmatch(r"(.+) (\S+)", e.strip())
        if m and m.group(1) == NOKA_NAMAE[k]:
            return m.group(2)
    return None


def atai_hiku(H, name, r):
    """行の項目・地域・時点で、数値の表の行を1つ引く。返す物：(数値の表の行か None, 詳しい字)。"""
    d = HYO[name]
    suji = r[d["komoku"]].strip()
    if not suji:
        return None, "項目の列が空"
    if "；" in suji:
        return None, f"項目が2つ以上（{suji}）"
    chiiki = r[d["chiiki"]].strip() if d["chiiki"] else HINO
    how, col = d["jiten"]
    t = r[col].strip()
    if how == "jiten":
        c = [x for x in H if x["suji"] == suji and x["chiiki"] == chiiki and x["jiten"] == t]
    else:
        y = seireki(t) if how == "wareki" else (int(t) if re.fullmatch(r"[0-9]{4}", t) else None)
        if y is None:
            return None, f"時点の字（{t}）を年にできない"
        c = [x for x in H if x["suji"] == suji and x["chiiki"] == chiiki and x["nen"] == str(y)]
    if len(c) != 1:
        return None, f"{suji}・{chiiki}・{t} の数値の表の行が {len(c)}"
    x = c[0]
    if not x["atai"]:
        return None, f"{suji}・{chiiki}・{x['jiten']} の数値の表の行の atai が空（{x['jotai']}）"
    k = kono_atai(name, r)
    if k is None:
        return None, f"照合の結果の表の統計の側の値が無い（{r[d['kono']]}）"
    if k != x["atai"]:
        return None, f"照合の結果の表の統計の側の値 {k} と、数値の表の行（{suji}・{chiiki}・{x['jiten']}）の atai {x['atai']} が違う"
    return x, ""


def chu_ji(name, r):
    return "。".join(x.rstrip("。") for x in (r[c].strip() for c in HYO[name]["chu"]) if x)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=ROOT)
    a = ap.parse_args(argv)

    nai = N.tarinai((N.SP, N.TD))
    if nai:
        print("入力の clone が無いので、何もしない。要る物：")
        for n, why in nai:
            print(f"  - {n}（inputs.lock.json の sha）：{why}")
        sys.exit(2)
    L = N.lock()
    H = [x for fn in sorted(os.listdir(os.path.join(ROOT, "data", "atai")))
         for x in rd(os.path.join(ROOT, "data", "atai", fn))]
    ctx = Ctx()
    taio, mada = [], []
    kazu = Counter()
    hiku_chigau = []
    try:
        for name, d in HYO.items():
            rs = rd(os.path.join(ROOT, "kakunin", name))
            for i, r in enumerate(rs, 2):
                moto = f"kakunin/{name}:{i}"
                kazu[name] += 1
                b = kijutsu_id(ctx, name, r)
                kid = b.get("id", "")
                v = r[d["atai"]] if d["atai"] else ""
                riyu, shosai = b.get("riyu"), b.get("shosai", "")
                # 9.3 の順：材料、入力に無いリポジトリ、照合する相手が無い行、ページ、本文、数値の表
                if riyu not in (R_KAIGIROKU, R_HOKA) and r[d["kekka"]].strip() == "照合する相手が無い":
                    riyu, shosai = R_AITE, chu_ji(name, r)
                if riyu is None:
                    if d["atai"] is None:
                        raise Tomaru(f"{moto}：町の資料の側の数値の列が無い表の行が、本文の照合まで来た（9.3 に合う理由の字が無い）")
                    sho = honbun_shogo(ctx, kid, v)
                    if sho is None:
                        riyu, shosai = R_MOJI, ""
                    elif sho is False:
                        riyu, shosai = R_HONBUN, "照合した字：" + "、".join(kouho(v))
                    else:
                        x, why = atai_hiku(H, name, r)
                        if x is None:
                            riyu, shosai = R_ATAI, why
                            if "が違う" in why:
                                hiku_chigau.append((moto, why))
                if riyu:
                    mada.append(dict(moto=moto, kijutsu=kid, atai_ji=v, riyu=riyu, chu=shosai))
                    continue
                chu = chu_ji(name, r)
                if sho["kazu"] > 1:
                    chu = "。".join(c for c in (chu, f"ji が本文に {sho['kazu']} つある") if c)
                nyu = N.SP if kid.startswith("pt:") else N.TD
                taio.append(dict(kijutsu=kid, ji=sho["ji"], inyo=sho["inyo"], toki=r[d["toki"]], suji=x["suji"],
                                 chiiki=x["chiiki"], jiten=x["jiten"], atai=x["atai"], kekka=r[d["kekka"]], chu=chu,
                                 moto=moto, nyuryoku=nyu, sha=L[nyu]["sha"]))
    except Tomaru as e:
        print(f"止めた：{e}")
        sys.exit(1)

    zen = sum(kazu.values())
    if len(taio) + len(mada) != zen:
        print(f"止めた：対応の表 {len(taio)} 行とまだの表 {len(mada)} 行の合計が、照合の結果の表の行 {zen} と違う")
        sys.exit(1)
    kaku(os.path.join(a.out, TAIO), TAIO_RETSU, taio)
    kaku(os.path.join(a.out, MADA), MADA_RETSU, mada)

    print(f"照合の結果の表：{zen} 行（" + "、".join(f"{k} {v}" for k, v in kazu.items()) + "）")
    print(f"{TAIO}：{len(taio)} 行")
    print("  相手ごと：" + "、".join(f"{n} {sum(1 for t in taio if t['nyuryoku'] == n)}" for n in (N.SP, N.TD)))
    print("  もとの表ごと：" + "、".join(f"{k} {sum(1 for t in taio if t['moto'].split(':')[0] == 'kakunin/' + k)}" for k in HYO))
    for k, v in Counter(t["kekka"] for t in taio).most_common():
        print(f"  kekka「{k}」：{v}")
    print(f"  inyo が空の行（ji が本文に2つ以上）：{sum(1 for t in taio if not t['inyo'])}")
    print(f"  ji に「,」がある行：{sum(1 for t in taio if ',' in unicodedata.normalize('NFKC', t['ji']))}")
    print(f"{MADA}：{len(mada)} 行")
    c = Counter(m["riyu"] for m in mada)
    for k in RIYU:
        if c[k]:
            print(f"  {k}：{c[k]}（" + "、".join(f"{h} {sum(1 for m in mada if m['riyu'] == k and m['moto'].split(':')[0] == 'kakunin/' + h)}"
                                              for h in HYO if any(m["riyu"] == k and m["moto"].split(":")[0] == "kakunin/" + h for m in mada)) + "）")
    print(f"  記述の ID にできた行：{sum(1 for m in mada if m['kijutsu'])}")
    print(f"数値の表の行を引けたが、照合の結果の表の統計の側の値と違った行：{len(hiku_chigau)}")
    for m, w in hiku_chigau[:10]:
        print(f"  {m} {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
