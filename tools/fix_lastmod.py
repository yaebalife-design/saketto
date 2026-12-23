# -*- coding: utf-8 -*-
"""gen_seo.py・externalize_css.py の後に実行する。中身が HEAD と同じページの更新日を、元の日付に戻す。

gen_seo.py は CSS を外に出す前の HTML でハッシュを取るため、変わっていないページまで今日の日付にすることがある。
sitemap.xml と lastmod_state.json の両方を直す（片方だけだと次のビルドでまた今日の日付になる）。"""
import json, re, subprocess

def git(*a):
    return subprocess.run(["git", *a], capture_output=True, encoding="utf-8").stdout

NAV = re.compile(r'<nav class="masthead-nav".*?</nav>', re.S)

def body(s):
    """比べる中身。全ページ共通のメニューや検索JSの版だけが変わったページは、更新とみなさない。"""
    return re.sub(r"/assets/search\.v\d+\.js", "", NAV.sub("", s.replace("\r\n", "\n")))

changed = {x for x in git("diff", "HEAD", "--name-only", "--diff-filter=d").split("\n") if x.endswith(".html")
           and body(git("show", "HEAD:" + x)) != body(open(x, encoding="utf-8").read())}
old = dict(re.findall(r"<loc>https://saketto.com(/[^<]*)</loc>.*?<lastmod>([^<]*)", git("show", "HEAD:sitemap.xml")))
state = json.load(open("tools/lastmod_state.json", encoding="utf-8"))
back, kept = [], []

def fix(m):
    u, d = m[2], m[4]
    page = (u.strip("/") + "/index.html").lstrip("/") if u.endswith("/") else u.strip("/") + ".html"
    if u in old and page not in changed:
        if u in state:
            state[u]["date"] = old[u]
        if d != old[u]:
            back.append(u)
        return m[1] + u + m[3] + old[u]
    if d != old.get(u):
        kept.append(u)
    return m[0]

s = open("sitemap.xml", encoding="utf-8").read()
s = re.sub(r"(<loc>https://saketto.com)(/[^<]*)(</loc>.*?<lastmod>)([^<]*)", fix, s)
open("sitemap.xml", "w", encoding="utf-8", newline="").write(s)
raw = open("tools/lastmod_state.json", encoding="utf-8").read()
indent = 1 if raw.startswith('{\n "') else 2 if raw.startswith("{\n  ") else None
json.dump(state, open("tools/lastmod_state.json", "w", encoding="utf-8", newline=""), ensure_ascii=False, indent=indent)
print(f"元の日付に戻した {len(back)}ページ／更新日が変わる {len(kept)}ページ: {kept}")
