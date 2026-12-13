# 巡回の結果（tools/watch.py --json）から、種類ごとに Issue を作る。同じ題の Issue が開いていれば作らない。
# 使い方：python3 -B tools/watch_issue.py <watch.json> [--dry]   （gh を使う。--dry は題と本文を出すだけ）
import sys, json, subprocess
KINDS = [
    ("atarashii", "新しい公表", "取り込みの対象の月・年が公表されていて、出典の台帳に無い。SCHEMA.md 5節の手順で取り込む。",
     lambda x: f"- {x['torikomi']} {x['nani']} {x['url']}\n  - 次にやること：{x['tsugi']}", lambda x: f"{x['torikomi']} {x['nani']}"),
    ("sashikae", "出典の差し替え", "台帳の URL のファイルが、台帳の sha256 と違う。値の表はいまの台帳の版から作っている。取り直して作り直し、差し替える前のファイルの値との違いを見る。差し替える前の行は消さずに、版を分けて持つ。",
     lambda x: f"- {x['id']} {x['url']}\n  - 台帳 {x['daicho']}\n  - いま {x['ima']}（{x['bytes']} バイト）", lambda x: x["id"]),
    ("torenai", "出典が取れない", "台帳の URL が取れない。掲載場所が変わっていないかを見て、台帳に注を書く。値の行は消さない。",
     lambda x: f"- {x['id']} {x['url']}（{x['jotai']}）", lambda x: x["id"]),
]
def issues(rep):
    out = []
    for key, name, setsumei, line, tag in KINDS:
        f = rep["findings"][key]
        if not f: continue
        title = f"{name} {len(f)}件（{'、'.join(sorted(tag(x) for x in f))[:120]}）"
        out.append((title, f"{setsumei}\n\n" + "\n".join(line(x) for x in f) + f"\n\n巡回の日：{rep['kyo']}"))
    return out
if __name__ == "__main__":
    rep = json.load(open(sys.argv[1], encoding="utf-8"))
    for title, body in issues(rep):
        if "--dry" in sys.argv: print("==", title); print(body); continue
        aru = subprocess.run(["gh", "issue", "list", "--state", "open", "--search", f'"{title}" in:title', "--json", "title", "--jq", ".[].title"], capture_output=True, text=True).stdout.splitlines()
        if title in aru: print("開いている Issue がある：", title); continue
        subprocess.run(["gh", "issue", "create", "--title", title, "--body", body], check=True)
