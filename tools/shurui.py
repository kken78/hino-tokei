# 数値の表の列 shurui（資料に書かれた種類の字）を、もとの資料の一覧（data/shutten/）の han の頭の字から決める。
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
