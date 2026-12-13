"""数値ごとの対応の表を作る（SCHEMA.md 9節）。生成AIを使わない。

使い方：
  python3 -I -B tools/kijutsu_atai.py [--out フォルダ]
      照合の結果の6つの表（kakunin/ の furusato-shogo.tsv、jinko-dotai-shogo.tsv、kome-shogo.tsv、noka-shogo.tsv、
      shichomin-keizai-shogo.tsv、kokusei-keikaku.tsv）の行の全部を、対応の表 taio/kijutsu-atai.tsv か、
      まだ対応にできていない行の表 kakunin/kijutsu-atai-mada.tsv の、どちらか1つに書く。
      会議録の発言を相手にした行（調査の材料 gyo2.tsv の行の番号を相手にした行）は、SCHEMA.md 9.5 のとおり、
      発言の字で会議録の段落を探し、段落が1つに決まる行だけを対応の表に入れる。
      図の中の数値と文字の無いページの数値の行（9.3 の「ページに文字が無い」「数値の字がページの本文に無い」の行）は、
      SCHEMA.md 9.6 のとおり、taio/yomi-kijutsu-atai/ の yomi-a.tsv と yomi-b.tsv（生成AIが画像を2回読んだ結果）が
      あるときだけ、2回の字が同じで、照合の結果の表の数値の字の候補と同じ行を対応の表に入れる。
  python3 -I -B tools/kijutsu_atai.py --gazo-kouho
      図の中の数値と文字の無いページの数値の行を、読み手に渡す表 taio/yomi-kijutsu-atai/in.tsv（列 n、kijutsu、zu、toki）
      に書く。行の並びは、まだ対応にできていない行の表の並びのまま。計画ライブラリの値と統計の数値は書かない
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
# 図の中の数値と文字の無いページの数値の、画像の読み取り（SCHEMA.md 9.6）
GAZO = os.path.join("taio", "yomi-kijutsu-atai")
GAZO_IN_RETSU = ["n", "kijutsu", "zu", "toki"]
GAZO_YOMI_RETSU = ["n", "ji", "chu"]
GAZO_HIDUKE = "2026-12-14"   # 2回の読み取りの日。対応の表の chu に書く（--hiduke で変えられる）
GAZO_NAI = ("無い", "読めない")
INYO_ZENGO = 30   # 引用の字の、ji の前と後の字数
HINO = "日野町"

# 対応の表に入れない理由（SCHEMA.md 9.3）。2つ以上あたるときは、上にあるものを書く
R_SP_FUKU = "発言の字が2つ以上の段落にある"   # SCHEMA.md 9.5。9.3 の「相手が会議録の材料（発言の ID が無い）」に代えた字
R_SP_NASHI = "発言の字が会議録に無い"
R_HOKA = "相手が入力に無いリポジトリ（hino-dashboard）"
R_AITE = "照合する相手が無い行"
R_HANI = "ページが1つに決まらない"
R_PAGE_NASHI = "資料とページの字が無い"
R_MOJI = "ページに文字が無い"
R_HONBUN = "数値の字がページの本文に無い"
R_ATAI = "数値の表の行が1つに決まらない（統計の側の値が無い行を含む）"
R_GAZO_FUICCHI = "2回の読み取りが一致しない（どちらかが「無い」「読めない」の行を含む）"   # SCHEMA.md 9.6
R_GAZO_CHIGAU = "読み取った字が計画ライブラリの値と違う"
RIYU = [R_SP_FUKU, R_SP_NASHI, R_HOKA, R_AITE, R_HANI, R_PAGE_NASHI, R_MOJI, R_HONBUN, R_GAZO_FUICCHI, R_GAZO_CHIGAU, R_ATAI]
# 会議録の発言を相手にした行の、発言の字の列（SCHEMA.md 9.5 の1）
HATSUGEN_RETSU = {"furusato-shogo.tsv": "ji", "noka-shogo.tsv": "keiretsu", "kome-shogo.tsv": "aite", "jinko-dotai-shogo.tsv": "sono_atai"}
# 発言ではないもの（会議録の情報と目次。SCHEMA.md 8.3。tools/kijutsu_tokei.py と同じ字）
HATSUGEN_DENAI = ("（会議録情報）", "（本文）")
# 会議録の発言を相手にした行のうち、照合の結果の表を書いたツールが日野町でない地域の行を引いていた表。
# tools/jinko-dotai.py の「材料（議会の発言の数）：全国の出生数」の行は、全国の行を引いている
CHIIKI_HATSUGEN = {"jinko-dotai-shogo.tsv": "全国"}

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
        return dict(kind="kaigiroku", shosai=s)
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


def danraku_hyo(R):
    """会議録の発言の段落の並び。(記述の ID, 段落の字, 正規化した段落の字)。会議録の情報と目次は除く
    （tools/nyuryoku.py の kijutsu と、tools/kijutsu_tokei.py と同じ読み方）。"""
    out = []
    for sid, e in N.statements(R).items():
        if (e.get("name") or "") in HATSUGEN_DENAI:
            continue
        for i, p in enumerate(N.sp_danraku(e.get("text")), 1):
            out.append((f"sp:{sid}/{i}", p, N.seiki(p)))
    return out


def hatsugen_sagasu(DR, name, r):
    """発言の字を「／」で分け、分けた字の全部がある段落を探す（SCHEMA.md 9.5 の1）。返す物：(分けた字の並び, 当たった段落の ID の並び)。"""
    parts = [x.strip() for x in r[HATSUGEN_RETSU[name]].split("／") if x.strip()]
    q = [N.seiki(x) for x in parts]
    if not q or not all(q):
        return parts, []
    return parts, [kid for kid, _, t in DR if all(x in t for x in q)]


def atai_hiku(H, name, r, chiiki_kae=None):
    """行の項目・地域・時点で、数値の表の行を1つ引く。返す物：(数値の表の行か None, 詳しい字)。
    chiiki_kae は、表に地域の列が無いときに日野町に代えて使う地域。"""
    d = HYO[name]
    suji = r[d["komoku"]].strip()
    if not suji:
        return None, "項目の列が空"
    if "；" in suji:
        return None, f"項目が2つ以上（{suji}）"
    if not any(x["suji"] == suji for x in H):
        return None, f"項目 {suji} の行が数値の表に無い"
    chiiki = r[d["chiiki"]].strip() if d["chiiki"] else (chiiki_kae or HINO)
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


RE_TANI = re.compile(r"^(.*?[0-9,.])[^0-9,.]*$")


def hatsugen_kouho(v):
    """会議録の発言の行の、数値の字の候補（SCHEMA.md 9.5 の3）。終わりの単位の字を除いた字が、数字と「,」と「.」だけのときに、
    9.1の2の候補を作る。そうでないときは空。"""
    m = RE_TANI.match((v or "").strip())
    if not m or not re.fullmatch(r"[0-9,.]+", m.group(1)):
        return []
    return kouho(m.group(1))


def seiki_map2(s):
    """seiki_map に、空白の除去を足した字（8.4の正規化）と、1字ごとの、もとの字の位置。"""
    t, ix = seiki_map(s)
    keep = [not c.isspace() for c in t]
    return "".join(c for c, k in zip(t, keep) if k), [i for i, k in zip(ix, keep) if k]


def inyo_ji(parts, v, para, moto, ji_ari_fuku):
    """inyo と ji と、chu に書く選ばなかった字を決める（SCHEMA.md 9.5 の4）。para は段落の本文。"""
    q = hatsugen_kouho(v)
    ataru = [i for i, x in enumerate(parts) if any(sagasu(c, x) for c in q)]
    if len(ataru) != 1:
        inyo, ji, sel = parts[0], "", 0
    else:
        sel = ataru[0]
        x = parts[sel]
        t, ix = seiki_map2(para)
        if t != N.seiki(para):
            raise Tomaru(f"{moto}：段落の正規化した字が、8.4の正規化と合わない")
        nx = N.seiki(x)
        ba = [m.start() for m in re.finditer("(?=" + re.escape(nx) + ")", t)]
        if len(ba) == 1:
            a, b = ix[ba[0]], ix[ba[0] + len(nx) - 1] + 1
            moto_ji = para[a:b]
            inyo = re.sub(r"[\t\n\r\f]", " ", para[max(0, a - INYO_ZENGO):b + INYO_ZENGO])
            if not N.seiki(inyo) or N.seiki(inyo) not in t or nx not in N.seiki(inyo):
                raise Tomaru(f"{moto}：切り出した引用の字が段落の本文と照合できない：{inyo}")
        else:
            moto_ji = inyo = x
        ji = ""
        for c in q:
            hb = sagasu(c, moto_ji)
            if hb:
                ji = moto_ji[hb[0][0]:hb[0][1]]
                if len(hb) > 1:
                    ji_ari_fuku.append((moto, c, len(hb)))
                break
        if not ji or ji not in inyo:
            raise Tomaru(f"{moto}：選んだ字の中に数値の字を取り出せない：{x}")
    hoka = [x for i, x in enumerate(parts) if i != sel]
    chu = ("「／」で分けた発言の字のうち選ばなかった字：" + "／".join(hoka)) if hoka else ""
    return inyo, ji, chu


def hatsugen(name, d, r, moto, v, DR, DD, H, L, taio, mada, hiku_chigau, ji_ari_fuku):
    """会議録の発言を相手にした行（SCHEMA.md 9.5）。対応の表か、まだの表の、どちらかに1行を足す。"""
    parts, hits = hatsugen_sagasu(DR, name, r)
    if len(hits) != 1:
        riyu = R_SP_NASHI if not hits else R_SP_FUKU
        shosai = "発言の字：" + "／".join(parts) + (f"。当たった段落 {len(hits)}：" + "、".join(hits[:5]) + ("…" if len(hits) > 5 else "") if hits else "")
        mada.append(dict(moto=moto, kijutsu="", atai_ji=v, riyu=riyu, chu=shosai))
        return
    kid = hits[0]
    if r[d["kekka"]].strip() == "照合する相手が無い":
        mada.append(dict(moto=moto, kijutsu=kid, atai_ji=v, riyu=R_AITE, chu=chu_ji(name, r)))
        return
    x, why = atai_hiku(H, name, r, CHIIKI_HATSUGEN.get(name))
    if x is None:
        if "が違う" in why:
            hiku_chigau.append((moto, why))
        mada.append(dict(moto=moto, kijutsu=kid, atai_ji=v, riyu=R_ATAI, chu=why))
        return
    inyo, ji, chu_hoka = inyo_ji(parts, v, DD[kid], moto, ji_ari_fuku)
    chu = "。".join(c for c in (chu_ji(name, r), chu_hoka) if c)
    taio.append(dict(kijutsu=kid, ji=ji, inyo=inyo, toki=r[d["toki"]], suji=x["suji"], chiiki=x["chiiki"], jiten=x["jiten"],
                     atai=x["atai"], kekka=r[d["kekka"]], chu=chu, moto=moto, nyuryoku=N.HS, sha=L[N.HS]["sha"]))


RE_ZU = re.compile(r"（(chart|table|kpi_grid)「([^」]*)」")


def zu_ji(name, r, moto):
    """読み手に渡す、図や表の名前と系列の字（SCHEMA.md 9.6 の3）。照合の結果の表の、場所の字の中の図か表の種類と題、
    系列（表は行の見出し）の字だけを使う。計画の JSON のブロックの番号と、値の字は入れない。"""
    if name == "kokusei-keikaku.tsv":
        m = RE_ZU.search(r["keikaku"])
        if not m:
            raise Tomaru(f"{moto}：図や表の種類と題を取り出せない：{r['keikaku']}")
        shu, dai = m.groups()
    elif name == "noka-shogo.tsv":
        if "（表 " not in r["basho"]:
            raise Tomaru(f"{moto}：図や表の種類を取り出せない：{r['basho']}")
        shu, dai = "table", ""
    else:
        raise Tomaru(f"{moto}：{name} の行の図や表の名前の作り方が決まっていない")
    kei = r["keiretsu"].strip()
    if shu == "chart":
        return f"図「{dai}」の系列「{kei}」" if dai else f"図（題の字が無い）の系列「{kei}」"
    if shu == "table":
        return (f"表「{dai}」" if dai else "表（題の字が無い）") + f"の行の見出し「{kei}」"
    raise Tomaru(f"{moto}：図や表の種類が chart・table でない（{shu}）")


def gazo_yomu(gd):
    """yomi-a.tsv と yomi-b.tsv を読む。両方あれば ({n: ji}, {n: ji})、どちらも無ければ None。片方だけなら止める。"""
    ps = [os.path.join(gd, f"yomi-{k}.tsv") for k in "ab"]
    ari = [os.path.exists(x) for x in ps]
    if not any(ari):
        return None
    if not all(ari):
        raise Tomaru(f"{gd} に yomi-a.tsv と yomi-b.tsv の片方しか無い")
    out = []
    for x in ps:
        with open(x, encoding="utf-8") as f:
            h = f.readline().rstrip("\n").split("\t")
        if h != GAZO_YOMI_RETSU:
            raise Tomaru(f"{x} の列が {GAZO_YOMI_RETSU} でない")
        d = {}
        for y in rd(x):
            if y["n"] in d:
                raise Tomaru(f"{x} の n が重なる：{y['n']}")
            d[y["n"]] = y["ji"]
        out.append(d)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=ROOT)
    ap.add_argument("--gazo-kouho", action="store_true")
    ap.add_argument("--hiduke", default=GAZO_HIDUKE)
    a = ap.parse_args(argv)

    nai = N.tarinai()
    if nai:
        print("入力の clone が無いので、何もしない。要る物：")
        for n, why in nai:
            print(f"  - {n}（inputs.lock.json の sha）：{why}")
        sys.exit(2)
    L = N.lock()
    H = [x for fn in sorted(os.listdir(os.path.join(ROOT, "data", "atai")))
         for x in rd(os.path.join(ROOT, "data", "atai", fn))]
    ctx = Ctx()
    DR = danraku_hyo(N.Repo(N.HS))
    DD = {k: p for k, p, _ in DR}
    taio, mada = [], []
    ji_ari_fuku = []
    kazu = Counter()
    hiku_chigau = []
    gazo_in = []
    gd = os.path.join(ROOT, GAZO)
    try:
        YA = None if a.gazo_kouho else gazo_yomu(gd)
        for name, d in HYO.items():
            rs = rd(os.path.join(ROOT, "kakunin", name))
            for i, r in enumerate(rs, 2):
                moto = f"kakunin/{name}:{i}"
                kazu[name] += 1
                b = kijutsu_id(ctx, name, r)
                kid = b.get("id", "")
                v = r[d["atai"]] if d["atai"] else ""
                riyu, shosai = b.get("riyu"), b.get("shosai", "")
                if b["kind"] == "kaigiroku":
                    hatsugen(name, d, r, moto, v, DR, DD, H, L, taio, mada, hiku_chigau, ji_ari_fuku)
                    continue
                # 9.3 の順：入力に無いリポジトリ、照合する相手が無い行、ページ、本文、数値の表
                if riyu != R_HOKA and r[d["kekka"]].strip() == "照合する相手が無い":
                    riyu, shosai = R_AITE, chu_ji(name, r)
                if riyu is None:
                    if d["atai"] is None:
                        raise Tomaru(f"{moto}：町の資料の側の数値の列が無い表の行が、本文の照合まで来た（9.3 に合う理由の字が無い）")
                    sho = honbun_shogo(ctx, kid, v)
                    if sho is None:
                        riyu, shosai = R_MOJI, ""
                    elif sho is False:
                        riyu, shosai = R_HONBUN, "照合した字：" + "、".join(kouho(v))
                    if sho is None or sho is False:
                        n = str(len(gazo_in) + 1)
                        gazo_in.append(dict(n=n, kijutsu=kid, zu=zu_ji(name, r, moto), toki=r[d["toki"]]))
                        if YA is not None and n in YA[0] and n in YA[1]:
                            ja, jb = (unicodedata.normalize("NFKC", y[n]).strip() for y in YA)
                            if ja != jb or ja in GAZO_NAI or not ja:
                                riyu, shosai = R_GAZO_FUICCHI, f"in.tsv の {n}。yomi-a「{YA[0][n]}」、yomi-b「{YA[1][n]}」"
                            elif ja not in [unicodedata.normalize("NFKC", c) for c in kouho(v)]:
                                riyu, shosai = R_GAZO_CHIGAU, f"in.tsv の {n}。読み取った字「{YA[0][n]}」、照合した字：" + "、".join(kouho(v))
                            else:
                                x, why = atai_hiku(H, name, r)
                                if x is None:
                                    riyu, shosai = R_ATAI, why
                                    if "が違う" in why:
                                        hiku_chigau.append((moto, why))
                                else:
                                    riyu = None
                                    sho = dict(ji=YA[0][n], inyo="", kazu=1,
                                               chu=f"生成AIが画像を2回読んで一致（{a.hiduke}）")
                    else:
                        x, why = atai_hiku(H, name, r)
                        if x is None:
                            riyu, shosai = R_ATAI, why
                            if "が違う" in why:
                                hiku_chigau.append((moto, why))
                if riyu:
                    mada.append(dict(moto=moto, kijutsu=kid, atai_ji=v, riyu=riyu, chu=shosai))
                    continue
                chu = "。".join(c for c in (chu_ji(name, r), sho.get("chu", "")) if c)
                if sho["kazu"] > 1:
                    chu = "。".join(c for c in (chu, f"ji が本文に {sho['kazu']} つある") if c)
                nyu = N.SP if kid.startswith("pt:") else N.TD
                taio.append(dict(kijutsu=kid, ji=sho["ji"], inyo=sho["inyo"], toki=r[d["toki"]], suji=x["suji"],
                                 chiiki=x["chiiki"], jiten=x["jiten"], atai=x["atai"], kekka=r[d["kekka"]], chu=chu,
                                 moto=moto, nyuryoku=nyu, sha=L[nyu]["sha"]))
    except Tomaru as e:
        print(f"止めた：{e}")
        sys.exit(1)

    if a.gazo_kouho:
        p = os.path.join(gd, "in.tsv")
        kaku(p, GAZO_IN_RETSU, gazo_in)
        print(f"{os.path.relpath(p, ROOT)}：{len(gazo_in)} 行")
        for k, v in Counter(g["kijutsu"] for g in gazo_in).items():
            print(f"  {k}：{v}")
        dup = Counter((g["kijutsu"], g["zu"], g["toki"]) for g in gazo_in)
        print(f"  記述・zu・toki が同じ行が2つ以上ある組：{sum(1 for v in dup.values() if v > 1)}")
        for k, v in dup.items():
            if v > 1:
                print(f"    {v} 行：{k}")
        return 0
    if YA is not None:
        p = os.path.join(gd, "in.tsv")
        inn = rd(p) if os.path.exists(p) else None
        if inn is None or [tuple(r[c] for c in GAZO_IN_RETSU) for r in inn] != [tuple(g[c] for c in GAZO_IN_RETSU) for g in gazo_in]:
            print(f"止めた：{p} が、いまの表から作り直した行と違う（--gazo-kouho で作り直し、読み直す）")
            sys.exit(1)
        hoka = sorted({n for y in YA for n in y if not any(g["n"] == n for g in gazo_in)})
        if hoka:
            print(f"止めた：yomi-a.tsv・yomi-b.tsv に、in.tsv に無い n がある：{hoka[:10]}")
            sys.exit(1)
    zen = sum(kazu.values())
    if len(taio) + len(mada) != zen:
        print(f"止めた：対応の表 {len(taio)} 行とまだの表 {len(mada)} 行の合計が、照合の結果の表の行 {zen} と違う")
        sys.exit(1)
    kaku(os.path.join(a.out, TAIO), TAIO_RETSU, taio)
    kaku(os.path.join(a.out, MADA), MADA_RETSU, mada)

    print(f"照合の結果の表：{zen} 行（" + "、".join(f"{k} {v}" for k, v in kazu.items()) + "）")
    print(f"{TAIO}：{len(taio)} 行")
    print("  相手ごと：" + "、".join(f"{n} {sum(1 for t in taio if t['nyuryoku'] == n)}" for n in N.NYURYOKU))
    print("  もとの表ごと：" + "、".join(f"{k} {sum(1 for t in taio if t['moto'].split(':')[0] == 'kakunin/' + k)}" for k in HYO))
    for k, v in Counter(t["kekka"] for t in taio).most_common():
        print(f"  kekka「{k}」：{v}")
    print(f"  inyo が空の行（ji が本文に2つ以上）：{sum(1 for t in taio if not t['inyo'] and '生成AIが画像を2回読んで一致' not in t['chu'])}")
    sp = [t for t in taio if t["kijutsu"].startswith("sp:")]
    print(f"  会議録の発言の行：{len(sp)}（ji が空 {sum(1 for t in sp if not t['ji'])}。もとの表ごとに、"
          + "、".join(f"{k} {sum(1 for t in sp if t['moto'].split(':')[0] == 'kakunin/' + k)}" for k in HATSUGEN_RETSU) + "）")
    print(f"  会議録の発言の行で、ji の候補の字が引用の字に2つ以上ある行：{len(ji_ari_fuku)}")
    for m in ji_ari_fuku[:10]:
        print(f"    {m}")
    print(f"  ji に「,」がある行：{sum(1 for t in taio if ',' in unicodedata.normalize('NFKC', t['ji']))}")
    print(f"{MADA}：{len(mada)} 行")
    c = Counter(m["riyu"] for m in mada)
    for k in RIYU:
        if c[k]:
            print(f"  {k}：{c[k]}（" + "、".join(f"{h} {sum(1 for m in mada if m['riyu'] == k and m['moto'].split(':')[0] == 'kakunin/' + h)}"
                                              for h in HYO if any(m["riyu"] == k and m["moto"].split(":")[0] == "kakunin/" + h for m in mada)) + "）")
    print(f"  記述の ID にできた行：{sum(1 for m in mada if m['kijutsu'])}")
    if YA is None:
        print(f"画像の読み取り（{GAZO}/yomi-a.tsv・yomi-b.tsv）：まだ無い（対象の行 {len(gazo_in)}）")
    else:
        sumi = sum(1 for g in gazo_in if g["n"] in YA[0] and g["n"] in YA[1])
        print(f"画像の読み取り：対象の行 {len(gazo_in)}、2回の読み取りが済んだ行 {sumi}、対応の表に入れた行 "
              f"{sum(1 for t in taio if '生成AIが画像を2回読んで一致' in t['chu'])}")
    print(f"数値の表の行を引けたが、照合の結果の表の統計の側の値と違った行：{len(hiku_chigau)}")
    for m, w in hiku_chigau[:10]:
        print(f"  {m} {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
