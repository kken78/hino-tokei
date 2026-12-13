# 数値の表の列 shurui（資料に書かれた種類の字）を、もとの資料の一覧（data/shutten/）の han の頭の字から決める。
# あわせて、数値の表と計算した数値の表を書き出すときの列（hino-context の列名に合わせたもの。SCHEMA.md 2.1）にする（atai_retsu、keisan_retsu）。
# 各統計のツールが読む（python3 -I で動かすので、ツールは sys.path にこのフォルダを足してから読む）。
# han の頭に種類の字が無い資料（資料の名前や時期を書いたもの）の数値は空にする。こちらで字を作らない。
# 「調べた範囲に見つからない」の行は、数値が書かれた資料が無いので空にする。
import re
# han の頭の、種類の字。字のあとが「。」「（」か、han の終わりのときだけ一致とする。
# 「確報の累年統計」は、種類の字「確報」とする（2026-12-13 の依頼者の決定。資料の字にあり、速報と区別できるため）
ATAMA = re.compile(r"(速報|確定数|確報|暫定版|概数（月報年計）|予想（[0-9０-９]+月[0-9０-９]+日現在）)(?=[。（]|の累年統計|$)")
def han_no_shurui(han):
    m = ATAMA.match(han)
    return m.group(1) if m else ""
def tsukeru(atai, shutten):
    """数値の表の行の shurui を、shiryo の資料の han から書く。資料が2つ以上で種類の字が違えば空にする。"""
    han = {r["id"]: r["han"] for r in shutten}
    for r in atai:
        if r["jotai"] == "調べた範囲に見つからない": r["shurui"] = ""; continue
        ji = {han_no_shurui(han[i]) for i in r["shiryo"].split("；")}
        r["shurui"] = ji.pop() if len(ji) == 1 else ""
# 書き出すときの列。ツールの中では nendo・inyo と、頭の字の無い資料の id で持ち、書き出すときだけ変える。
# nendo → nen（並べるための年）、inyo → ran（数値の表）・shiki（計算した数値の表）。
# shiryo は、もとの資料の一覧の id に「tk:」を付けた字。もとの資料の一覧の id は頭の字なしのまま。
# 「調べた範囲に見つからない」の行は、shiryo と basho を空にし、hani に「<資料の id>：<範囲>」を書く（範囲が空なら資料の id だけ）。
TK = "tk:"
ATAI_RETSU = ["suji", "chiiki", "jiten", "nen", "atai", "shurui", "jotai", "shiryo", "basho", "ran", "hani", "kakunin", "chu"]
KEISAN_RETSU = ["suji", "chiiki", "jiten", "nen", "atai", "jotai", "shiryo", "basho", "shiki", "kakunin", "chu"]
def tk(shiryo):
    return "；".join(TK + i for i in shiryo.split("；")) if shiryo else ""
def atai_retsu(atai):
    """数値の表の行を、書き出す列の行にする（もとの行は変えない）。"""
    out = []
    for r in atai:
        if set(r) != {c for c in ATAI_RETSU if c not in ("nen", "ran", "hani")} | {"nendo", "inyo"}: raise SystemExit(f"数値の表の行の列が違う {sorted(r)}")
        g = dict(r, nen=r["nendo"], ran=r["inyo"], shiryo=tk(r["shiryo"]), hani="")
        if r["jotai"] == "調べた範囲に見つからない":
            g["hani"] = g["shiryo"] + ("：" + r["basho"] if r["basho"] else ""); g["shiryo"] = ""; g["basho"] = ""
        out.append({c: g[c] for c in ATAI_RETSU})
    return out
def keisan_retsu(keisan):
    """計算した数値の表の行を、書き出す列の行にする（もとの行は変えない）。"""
    out = []
    for r in keisan:
        g = dict(r, nen=r["nendo"], shiki=r["inyo"], shiryo=tk(r["shiryo"]))
        out.append({c: g[c] for c in KEISAN_RETSU})
    return out
