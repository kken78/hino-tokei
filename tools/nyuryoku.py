"""3つの入力（会議録 hino-council-search、計画 shiga-hino-plans、町の資料 hino-town-docs）の本文を、
inputs.lock.json の sha の版から読む。

読むだけ。入力の clone の作業ツリーは見ず、`git cat-file --batch` で lock の sha のファイルを読む。
読むファイルは、inputs.lock.json の files のパターンにあるものだけ（無いものを読もうとしたら止める）。
記述の ID の形、段落の数え方、正規化は、hino-context の SCHEMA.md 2節・3節と同じ決まりを、このファイルに書いたもの
（hino-context のコードもデータも読み込まない）。

入力の clone の場所：
  環境変数 HINO_TOKEI_INPUT_<入力の名前>（大文字、「-」を「_」にする。例 HINO_TOKEI_INPUT_HINO_COUNCIL_SEARCH）があれば、その場所。
  無ければ、環境変数 HINO_TOKEI_INPUTS（clone を置いたフォルダ）の下の、入力の名前のフォルダ。
"""
import csv
import fnmatch
import io
import json
import os
import re
import subprocess
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HS = "hino-council-search"
SP = "shiga-hino-plans"
TD = "hino-town-docs"
NYURYOKU = (HS, SP, TD)


def lock():
    with open(os.path.join(ROOT, "inputs.lock.json"), encoding="utf-8") as f:
        return json.load(f)


def kankyo_hensu(name):
    return "HINO_TOKEI_INPUT_" + name.upper().replace("-", "_")


def clone_basho(name):
    p = os.environ.get(kankyo_hensu(name))
    if p:
        return p
    d = os.environ.get("HINO_TOKEI_INPUTS")
    return os.path.join(d, name) if d else None


def tarinai(names=NYURYOKU):
    """読めない入力の並び（入力の名前, 理由）。空なら全部読める。"""
    L = lock()
    out = []
    for n in names:
        p = clone_basho(n)
        if not p:
            out.append((n, f"clone の場所が無い（環境変数 {kankyo_hensu(n)} か HINO_TOKEI_INPUTS を指定する）"))
            continue
        if not os.path.isdir(p):
            out.append((n, f"フォルダが無い：{p}"))
            continue
        r = subprocess.run(["git", "-C", p, "cat-file", "-e", L[n]["sha"] + "^{commit}"], capture_output=True)
        if r.returncode != 0:
            out.append((n, f"{p} に lock の sha {L[n]['sha']} のコミットが無い（浅い clone なら、深さのある clone が要る）"))
    return out


class Repo:
    def __init__(self, name):
        L = lock()[name]
        self.name = name
        self.path = clone_basho(name)
        self.sha = L["sha"]
        self.files = L["files"]
        self._p = subprocess.Popen(["git", "-C", self.path, "cat-file", "--batch"], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE)

    def read(self, path):
        if not any(fnmatch.fnmatchcase(path, pat) for pat in self.files):
            raise ValueError(f"{self.name} の {path} は inputs.lock.json の files に無い")
        self._p.stdin.write(f"{self.sha}:{path}\n".encode("utf-8"))
        self._p.stdin.flush()
        head = self._p.stdout.readline().decode()
        if head.endswith("missing\n"):
            return None
        n = int(head.split()[2])
        b = self._p.stdout.read(n)
        self._p.stdout.read(1)
        return b

    def text(self, path):
        b = self.read(path)
        return None if b is None else b.decode("utf-8")

    def tsv(self, path):
        return list(csv.DictReader(io.StringIO(self.text(path)), delimiter="\t", quoting=csv.QUOTE_NONE))


def repos():
    return {n: Repo(n) for n in NYURYOKU}


# ---- 正規化（hino-context SCHEMA.md 3節） ----

def seiki(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = re.sub(r"\n[0-9]+-[0-9]+", "\n", s)
    s = re.sub(r"-[0-9]+-", "", s)
    return re.sub(r"\s+", "", s)


# ---- 会議録 ----

def statements(r):
    """sid → 索引の発言（index-manifest.json の shards の順）。"""
    im = json.loads(r.text("public/data/index-manifest.json"))
    out = {}
    for s in im["shards"]:
        for e in json.loads(r.text(f"public/data/{s['file']}")):
            out[e["sid"]] = e
    return out


def sp_danraku(text):
    """発言の段落（SCHEMA.md 2節）：LF で分け、空か空白だけの部分を除く。"""
    return [p for p in (text or "").split("\n") if p.strip()]


# ---- 計画と町の資料のページ ----

def pages(text):
    """改ページ \\f で分けたページ（1から。n 番目の区切りの前が n ページ目）。"""
    return (text or "").split("\f")


def pt_file(pid, name, layer):
    return f"data/{layer}/{pid}/{name}.txt"


def doc_file(did, layer):
    return f"data/{layer}/{did}.txt"


RE_ID = re.compile(r"^(?:sp:(?P<sid>[^/,:\s]+)/(?P<para>[1-9][0-9]*)"
                   r"|pt:(?P<pid>[a-z0-9][a-z0-9-]*)/(?P<name>[A-Za-z0-9_.-]+)/(?P<ppage>[1-9][0-9]*)"
                   r"|doc:(?P<did>[a-z0-9][a-z0-9-]*)/(?P<dpage>[1-9][0-9]*))$")
ATAMA = {"sp": HS, "pt": SP, "doc": TD}


def kijutsu(R):
    """記述の並び。(入力の名前, 記述の ID, 本文の並び, 発言の name)。
    本文の並びは、会議録は [段落]、計画と町の資料は [data/text_raw のページ, data/text のページ]（どちらも無ければ空の字）。
    字の無いページは出さない。会議録は索引の順、計画は sources_index.tsv の順、町の資料は sources.tsv の順。"""
    for sid, e in statements(R[HS]).items():
        for i, p in enumerate(sp_danraku(e.get("text")), 1):
            yield HS, f"sp:{sid}/{i}", [p], e.get("name") or ""
    for r in R[SP].tsv("data/sources_index.tsv"):
        name = r["file"].rsplit(".", 1)[0]
        if not name:
            continue
        a = R[SP].text(pt_file(r["id"], name, "text_raw")) or ""
        b = R[SP].text(pt_file(r["id"], name, "text")) or ""
        pa, pb = pages(a), pages(b)
        for i in range(max(len(pa), len(pb))):
            x, y = (pa[i] if i < len(pa) else ""), (pb[i] if i < len(pb) else "")
            if (x + "\n" + y).strip():
                yield SP, f"pt:{r['id']}/{name}/{i + 1}", [x, y], ""
    for r in R[TD].tsv("data/sources.tsv"):
        a = R[TD].text(doc_file(r["id"], "text_raw")) or ""
        b = R[TD].text(doc_file(r["id"], "text")) or ""
        pa, pb = pages(a), pages(b)
        for i in range(max(len(pa), len(pb))):
            x, y = (pa[i] if i < len(pa) else ""), (pb[i] if i < len(pb) else "")
            if (x + "\n" + y).strip():
                yield TD, f"doc:{r['id']}/{i + 1}", [x, y], ""
