# -*- coding: utf-8 -*-
"""saketto / ガイド記事（読みもの）生成スクリプト

2本のガイド記事を生成する。
  guide/craftsake-towa.html … 「クラフトサケとは」
  guide/nomikata.html       … 「クラフトサケの飲み方・楽しみ方」

世界観CSSは gen_axes_pages.py から流用し、記事用タイポを追加。
嘘ゼロ: 事実は一次ソース（国税庁基本通達・酒税法／クラフトサケブリュワリー協会公式・
各蔵プレスリリース・日本酒造組合中央会・厚労省・月桂冠総合研究所 等）で確認したもののみ。
数値は出典明記のうえ概数で、温度・比率は「目安」、飲み方は「蔵推奨を優先」を明記。

実行: cd ツール/saketto_repo/tools && python gen_guides.py
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
from gen_axes_pages import CSS as BASE_CSS  # 世界観CSSを流用
from site_common import head_extra, seo_head, breadcrumb, website_node, SITE_URL, pr_notice
from breweries_brands import BRANDS          # おすすめ記事：スペックを一次ソースDBから直接引く
from breweries_master import by_slug
from bottle_images import thumb_tag
from moshimo_link import resolve_rakuten, resolve_amazon
from gen_sample_v2 import RAKUTEN_ENABLED, AMAZON_ENABLED

REPO_ROOT = Path(__file__).resolve().parent.parent  # saketto_repo/
OUT_DIR = REPO_ROOT / "guide"

# 読みものの構造化データ用 日付（ISO8601）。内容を大きく更新したら dateModified を更新する。
# 記事中の統計値。直書きすると銘柄追加のたびに実データとズレるので必ずここから引く
from site_stats import STATS as S, buy_stats
import furusato_data as FD

B = buy_stats() or {"buyable": 0, "not_buyable": 0, "breweries_without_shop": 0}


def _brewery_link(slug, with_pref=False):
    import breweries_master as _bm
    import re as _re
    b = _bm.by_slug(slug)
    pref = _re.sub(r"[都府県]$", "", b["prefecture"]) + "の" if with_pref else ""
    return f'{pref}<a href="../brewery/{slug}.html">{b["name"]}</a>'


def _no_shop_examples(n=5):
    """通販モールで取扱いを確認できなかった蔵（購入ボタンが1つも無い蔵）を生成済みページから挙げる"""
    import breweries_master as _bm
    order = [b["slug"] for b in _bm.BREWERIES]
    slugs = sorted(B.get("without_shop_slugs") or [], key=order.index)[:n]
    return "、".join(_brewery_link(s, True) for s in slugs)


def _amazon_todo_note():
    """Amazon をまだ調べていない銘柄があるあいだ、その数を本文で断る（affiliate_overrides の記録から数える）"""
    import json as _json
    from pathlib import Path as _P
    ov = _json.load(open(_P(__file__).resolve().parent / "affiliate_overrides.json", encoding="utf-8"))
    n = sum(1 for v in ov.values() if isinstance(v, dict)
            and any("未調査" in str(c.get("amazon", "")) for k, c in v.items() if k.startswith("_check") and isinstance(c, dict)))
    return f"（2026年12月に加えた{n}銘柄は、楽天市場とYahoo!ショッピングの2つ）" if n else ""


def _furusato_gift_summary():
    """ギフト記事のふるさと納税の段落。furusato_data から、いま申し込める返礼品のある蔵と最少額を出す。
    （以前は本文に直書きで、終了した返礼品や古い寄附額が残っていた。2026-10-11）"""
    import breweries_master as _bm
    from furusato_data import FURUSATO as _F, CHECKED_LABEL as CHECKED
    rows = []
    for b in _bm.BREWERIES:
        d = _F.get(b["slug"])
        if not d:
            continue
        live = [i for i in d["items"] if i.get("accepting", True) and i.get("yen")]
        if not live:
            continue
        lo = min(live, key=lambda i: i["yen"])
        rows.append(f'<a href="../brewery/{b["slug"]}.html">{b["name"]}</a>'
                    f'（{d.get("city", "")}・{lo["yen"]:,}円から・{lo["brand"]}）')
    return (f"saketto が各ポータルの返礼品ページで確認した範囲では（{CHECKED}時点）、申し込める返礼品があるのは"
            f"<strong>{len(rows)}蔵</strong>です。" + "、".join(rows) + "。")


def _many_shop_examples(n=3):
    """購入ボタンのある銘柄が多い蔵の上位"""
    cnt = B.get("buyable_by_brewery") or {}
    top = sorted(cnt, key=lambda s: -cnt[s])[:n]
    links = [_brewery_link(s) for s in top]
    if len(links) < 2:
        return "".join(links)
    return links[0] + "や" + "、".join(links[1:])
if not B["buyable"]:
    raise SystemExit(
        "銘柄ページが未生成のため購入導線の統計を計算できません。\n"
        "  先に python tools/gen_brand_pages_v2.py を実行してください。")

ARTICLE_PUBLISHED = "2026-05-31"
ARTICLE_MODIFIED = "2026-06-03"

# 記事ごとの公開日の上書き（あとから追加した記事はここに入れる）。
# 全記事で同じ日付を配信すると、新しい記事も旧日付で公開されたとGoogleに伝わるため。
ARTICLE_DATES = {
    "/guide/furusato.html": ("2026-09-02", "2026-12-26"),  # 12-23 期限の説明を追加・寄附額を更新
    "/guide/craftsake-towa.html": ("2026-05-31", "2026-12-29"),  # 12-24 用語「花酛」の説明を訂正
    "/guide/doburoku.html": ("2026-08-10", "2026-12-29"),  # 12-10 税関の事前教示を差し替え・マッコリ記事へのリンク
    "/guide/doko-de-kaeru.html": ("2026-08-10", "2026-12-27"),
    "/guide/zenkoji.html": ("2026-08-10", "2026-10-29"),
    "/guide/kioke.html": ("2026-05-31", "2026-10-29"),
    "/guide/new-breweries.html": ("2026-08-10", "2026-12-26"),
    "/guide/nomeru-kura.html": ("2026-10-28", "2026-12-29"),  # 10-28 夜に解説型へ全面改稿・12-10 天郷の蔵開きを過去形に
    "/guide/hanamoto.html": ("2026-05-31", "2026-12-29"),  # 12-24 「花酛は haccoba だけ」の誤りを訂正（ぷくぷく醸造・WAKAZE）
    "/guide/doburoku-hozon.html": ("2026-12-10", "2026-12-23"),  # 12-23 開封後の日数に上代の目安を追加
    "/guide/doburoku-jikasei.html": ("2026-12-10", "2026-12-23"),  # 12-23 特区の製造場数を令和6年度末に更新
    "/guide/doburoku-tokku.html": ("2026-12-23", "2026-12-29"),
    "/guide/doburoku-dosuu.html": ("2026-12-23", "2026-12-29"),
    "/guide/doburoku-nomikata.html": ("2026-12-23", "2026-12-23"),
    "/guide/sonota-no-jozoshu.html": ("2026-12-23", "2026-12-23"),
    "/guide/doburoku-matsuri.html": ("2026-12-23", "2026-12-29"),
    "/guide/craft-sake-week.html": ("2026-12-23", "2026-12-29"),
    "/guide/makkori-amazake.html": ("2026-12-10", "2026-12-10"),
    "/guide/craftsake-award.html": ("2026-12-10", "2026-12-29"),
    "/guide/doburoku-osusume.html": ("2026-12-10", "2026-12-10"),
    "/guide/osusume.html": ("2026-05-31", "2026-12-29"),  # 12-29 Yahoo!・公式ショップのボタンを追加
    "/guide/gift.html": ("2026-05-31", "2026-12-29"),  # 12-29 同上
}


# ────────────── 記事用 追加CSS ──────────────

EXTRA_CSS = """
.article { max-width:1100px; margin:0 auto; padding:0 2rem 2rem; }
.prose { max-width:760px; }
.prose p { font-size:1.02rem; color:var(--ink-soft); line-height:1.95; margin-bottom:1.4rem; }
.prose strong { color:var(--ink); font-weight:600; }
.prose a { color:var(--accent); text-decoration:none; border-bottom:1px solid var(--line-soft); transition:border-color .25s; }
.prose a:hover { border-bottom-color:var(--accent); }
.lead {
  font-family:'Shippori Mincho', serif; font-size:1.22rem; line-height:1.95;
  color:var(--ink); margin-bottom:1.8rem; font-weight:500;
}
.lead .accent { color:var(--accent); }

/* 用語・区分グリッド */
.term-grid { display:grid; grid-template-columns:1fr; border:1px solid var(--line); margin:1rem 0 2.5rem; max-width:860px; }
@media (min-width:680px){ .term-grid { grid-template-columns:1fr 1fr; } }
.term { padding:1.2rem 1.4rem; border-bottom:1px solid var(--line); background:var(--bg); }
@media (min-width:680px){ .term { border-right:1px solid var(--line); } .term:nth-child(2n){ border-right:none; } }
.term:last-child{ border-bottom:none; }
.term__name { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.12rem; color:var(--ink); margin-bottom:.4rem; }
.term__name .en { font-family:'Cormorant Garamond',serif; font-style:italic; font-size:.82rem; color:var(--accent); margin-left:.5rem; letter-spacing:.05em; }
.term__desc { font-size:.92rem; color:var(--ink-soft); line-height:1.8; }

/* 温度テーブル */
.temp-table { width:100%; max-width:760px; border-collapse:collapse; margin:1rem 0 1rem; font-size:.92rem; }
.temp-table th, .temp-table td { text-align:left; padding:.7rem 1rem; border-bottom:1px solid var(--line-soft); }
.temp-table thead th {
  font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; letter-spacing:.1em;
  font-size:.75rem; text-transform:uppercase; color:var(--ink); border-bottom:1px solid var(--line);
}
.temp-table td.t { font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; font-style:normal; color:var(--accent); white-space:nowrap; font-size:1rem; letter-spacing:.01em; }
.temp-table tr.grp td { background:var(--bg-alt); font-family:'Shippori Mincho',serif; font-weight: 700; color:var(--ink); letter-spacing:.04em; }
.temp-note { font-size:.82rem; color:var(--ink-mute); margin:0 0 2.2rem; max-width:760px; line-height:1.7; }

/* 注意ボックス */
.callout { background:var(--bg-alt); border-left:3px solid var(--accent); padding:1.3rem 1.5rem; margin:1.6rem 0 2.2rem; max-width:760px; }
.callout__label {
  font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; letter-spacing:.12em;
  font-size:.74rem; color:var(--accent); text-transform:uppercase; margin-bottom:.5rem;
}
.callout p { font-size:.9rem; color:var(--ink-soft); line-height:1.85; margin:0; }
.callout a { color:var(--accent); text-decoration:none; border-bottom:1px solid var(--line-soft); }

/* ハブへのリンク行 */
.pill-links { display:flex; flex-wrap:wrap; gap:.6rem; margin:1rem 0 2.5rem; }
.pill-links a {
  font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:500; font-size:.9rem;
  letter-spacing:.03em; color:var(--ink); text-decoration:none;
  border:1px solid var(--line); padding:.55rem 1.1rem; transition:border-color .25s,color .25s;
}
.pill-links a:hover { border-color:var(--accent); color:var(--accent); }
.pill-links a .arr { color:var(--accent); margin-left:.45rem; }

/* 蔵リンクのインライン群 */
.kura-links { display:flex; flex-wrap:wrap; gap:.55rem 1rem; margin:.2rem 0 2rem; max-width:760px; }
.kura-links a { font-family:'Shippori Mincho',serif; font-size:.98rem; color:var(--ink); text-decoration:none; border-bottom:1px solid var(--line); padding-bottom:1px; transition:color .25s,border-color .25s; }
.kura-links a:hover { color:var(--accent); border-bottom-color:var(--accent); }

/* 次に読む */
.readmore { display:grid; grid-template-columns:1fr; gap:1rem; margin:1.5rem 0 0; max-width:860px; }
@media (min-width:680px){ .readmore { grid-template-columns:1fr 1fr; } }
.readmore a { display:block; border:1px solid var(--line); padding:1.4rem 1.5rem; text-decoration:none; background:var(--bg); transition:background .3s,padding-left .3s; }
.readmore a:hover { background:var(--paper); padding-left:1.75rem; }
.readmore__k { font-family:'Cormorant Garamond',serif; font-style:italic; font-size:.8rem; color:var(--accent); letter-spacing:.08em; }
.readmore__t { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.18rem; color:var(--ink); margin-top:.3rem; line-height:1.4; }

.sub-h { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.3rem; color:var(--ink); margin:.4rem 0 .9rem; letter-spacing:.02em; line-height:1.5; word-break:auto-phrase; text-wrap:pretty; }
.sub-h.tight { margin-top:1.8rem; }
.sub-h .accent { color:var(--accent); }

/* 読みもの一覧（ガイドのハブ） */
.guide-list { border-top:1px solid var(--line); max-width:980px; margin:0 auto; }
.guide-card {
  display:grid; grid-template-columns:auto 1fr auto; gap:1.5rem; align-items:center;
  padding:1.9rem 1rem; border-bottom:1px solid var(--line);
  text-decoration:none; color:var(--ink); transition:background .3s,padding-left .3s;
}
.guide-card:hover { background:var(--paper); padding-left:1.5rem; }
.guide-card__mark { width:10px; height:10px; background:var(--line); transform:rotate(45deg); transition:background .3s; }
.guide-card:hover .guide-card__mark { background:var(--accent); }
.guide-card__eyebrow { font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.72rem; letter-spacing:.16em; text-transform:uppercase; color:var(--accent); margin-bottom:.4rem; }
.guide-card__title { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.5rem; color:var(--ink); margin-bottom:.5rem; line-height:1.4; }
.guide-card__sum { font-size:.92rem; color:var(--ink-soft); line-height:1.8; }
.guide-card__arr { font-family:'Cormorant Garamond',serif; font-style:italic; color:var(--accent); font-size:1rem; white-space:nowrap; letter-spacing:.08em; }
@media (max-width:680px){ .guide-card { grid-template-columns:auto 1fr; } .guide-card__arr{ display:none; } }
.cat-lead { max-width:760px; font-size:.95rem; color:var(--ink-soft); line-height:1.85; margin:-.4rem 0 1.2rem; }
.guide-foot { max-width:760px; margin:2.6rem auto 0; font-size:.95rem; color:var(--ink-soft); line-height:1.9; }
.guide-foot a { color:var(--accent); text-decoration:none; border-bottom:1px solid var(--line-soft); }

/* おすすめ（ランキング）カード */
.pick-group { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.18rem; color:var(--ink); max-width:820px; margin:2.6rem 0 1.1rem; padding-bottom:.5rem; border-bottom:1px solid var(--line); letter-spacing:.03em; }
.pick-group:first-of-type { margin-top:.6rem; }
.pick-group .en { font-family:'Cormorant Garamond',serif; font-style:italic; font-size:.8rem; color:var(--accent); margin-left:.6rem; letter-spacing:.06em; }
.pick { display:grid; grid-template-columns:auto 1fr 96px; gap:1.1rem 1.3rem; max-width:820px; padding:1.5rem 0; border-bottom:1px solid var(--line-soft); }
.pick__no { font-family:'Cormorant Garamond',serif; font-style:italic; font-size:2rem; line-height:1; color:var(--line); padding-top:.1rem; }
.pick__head { display:flex; flex-wrap:wrap; align-items:baseline; gap:.5rem .9rem; margin-bottom:.5rem; }
.pick__kura { font-size:.82rem; color:var(--ink-mute); letter-spacing:.04em; }
.pick__kura a { color:var(--warm); text-decoration:none; border-bottom:1px solid var(--line-soft); }
.pick__kura a:hover { color:var(--accent); }
.pick__name { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.24rem; color:var(--ink); line-height:1.4; width:100%; }
.pick__tags { display:flex; flex-wrap:wrap; gap:.4rem; margin:.1rem 0 .55rem; }
.pick__tag { font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.72rem; letter-spacing:.04em; color:var(--ink-soft); border:1px solid var(--line); padding:.16rem .6rem; }
.pick__spec { font-size:.84rem; color:var(--ink-mute); letter-spacing:.02em; margin-bottom:.6rem; }
.pick__spec b { color:var(--ink-soft); font-weight:600; }
.pick__note { font-size:.95rem; color:var(--ink-soft); line-height:1.85; margin-bottom:.9rem; }
.pick__links { display:flex; flex-wrap:wrap; gap:.6rem .9rem; align-items:center; }
.pick__detail { font-family:'Shippori Mincho',serif; font-size:.92rem; color:var(--ink); text-decoration:none; border-bottom:1px solid var(--line); padding-bottom:1px; }
.pick__detail:hover { color:var(--accent); border-bottom-color:var(--accent); }
.pick__btn { font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:500; font-size:.9rem; letter-spacing:.03em; color:var(--paper); background:var(--accent); border:1px solid var(--accent); padding:.5rem 1.1rem; text-decoration:none; }
.pick__btn:hover { background:var(--accent-deep); border-color:var(--accent-deep); }
.pick__btn--amazon { color:var(--accent); background:transparent; border:1px solid var(--accent); margin-left:.5rem; }
.pick__btn--amazon:hover { color:var(--paper); background:var(--accent); }
.pick__btn--line { color:var(--accent); background:transparent; border:1px solid var(--accent); }
.pick__btn--line:hover { color:var(--paper); background:var(--accent); }
.pick__pr { font-size:.72rem; color:var(--ink-mute); letter-spacing:.04em; }
/* 銘柄のボトル（画像の無い銘柄は同じ大きさの線画） */
.pick__fig { display:block; align-self:start; }
.pick__thumb { display:block; width:96px; height:206px; background:var(--bg-alt); }
.pick__thumb img { display:block; width:100%; height:100%; object-fit:cover; }
.pick__thumb--none { background:var(--bg-alt) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 90' fill='none' stroke='%23D9CDB8' stroke-width='1.6' stroke-linejoin='round'%3E%3Cpath d='M16 4h8v5h-8z'/%3E%3Cpath d='M16.5 9v13c0 4-8.5 8-8.5 16v44a4 4 0 0 0 4 4h16a4 4 0 0 0 4-4V38c0-8-8.5-12-8.5-16V9'/%3E%3C/svg%3E") center/34px auto no-repeat; }
.pick-imgnote { font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.78rem; color:var(--ink-mute); max-width:820px; margin:.2rem 0 0; }
.pick-imgnote a { color:inherit; }
@media (max-width:600px){ .pick { grid-template-columns:1fr 64px; gap:.2rem .9rem; } .pick__no { font-size:1.4rem; grid-column:1/-1; }
  .pick__thumb { width:64px; height:137px; } .pick__thumb--none { background-size:24px auto; } }

/* スペック比較表 */
.cmp-wrap { max-width:820px; overflow-x:auto; margin:1rem 0 1rem; }
.cmp.cmp--compare td { white-space:normal; min-width:8rem; line-height:1.7; vertical-align:top; }
.cmp.cmp--compare td.nm { min-width:6.5rem; font-weight:700; }
.answer-list { list-style:none; padding:0; margin:.8rem 0 0; max-width:720px; }
.answer-list li { padding:.6rem 0; border-top:1px solid var(--line-soft); line-height:1.85; }
.answer-list li:last-child { border-bottom:1px solid var(--line-soft); }
.answer-list strong { color:var(--accent); margin-right:.4rem; }
@media (max-width:600px){ .cmp.cmp--compare thead { display:none; } .cmp.cmp--compare, .cmp.cmp--compare tbody, .cmp.cmp--compare tr, .cmp.cmp--compare td { display:block; width:100%; } .cmp.cmp--compare tr { border-bottom:1px solid var(--line-soft); padding:.7rem 0; } .cmp.cmp--compare td { border:0; padding:.15rem 0; min-width:0; } .cmp.cmp--compare td[data-label] { padding-left:calc(6.5 * .72rem); text-indent:calc(-6.5 * .72rem); } .cmp.cmp--compare td[data-label]::before { text-indent:0; } .cmp.cmp--compare td.nm { font-size:1rem; padding-bottom:.3rem; } .cmp.cmp--compare td[data-label]::before { content:attr(data-label); display:inline-block; width:6.5em; font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.72rem; font-weight:700; letter-spacing:.04em; color:var(--accent); } }
.cmp { width:100%; border-collapse:collapse; font-size:.84rem; white-space:nowrap; }
.cmp th, .cmp td { text-align:left; padding:.6rem .8rem; border-bottom:1px solid var(--line-soft); }
.cmp thead th { font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; letter-spacing:.06em; font-size:.72rem; color:var(--ink); border-bottom:1px solid var(--line); }
.cmp td.nm { font-family:'Shippori Mincho',serif; color:var(--ink); white-space:normal; min-width:11rem; }
.cmp td.p { font-family:'Zen Kaku Gothic Antique',sans-serif; color:var(--accent); font-weight:700; }
.cmp a { color:inherit; text-decoration:none; border-bottom:1px solid var(--line-soft); }
/* 飲める醸造所：蔵ごとのカード（全カード同じ枠線） */
.vcard { max-width:820px; border:1px solid var(--line); background:var(--bg); padding:1.3rem 1.5rem 1.1rem; margin:0 0 1.1rem; }
.vcard__head { display:flex; flex-wrap:wrap; align-items:baseline; gap:.3rem .9rem; margin-bottom:.8rem; }
.vcard__name { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.2rem; color:var(--ink); text-decoration:none; }
.vcard__name:hover { color:var(--accent); }
.vcard__h { margin:0; font-size:inherit; font-weight:inherit; }
.vcard__story p { margin:0 0 .8rem; font-size:.95rem; line-height:1.95; color:var(--ink-soft); }
.vcard__story { margin-bottom:.4rem; }
.vcard dl { border-top:1px solid var(--line-soft); padding-top:.75rem; }
h3.sub-h { font-size:1.08rem; }
.vcard__pref { font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.8rem; color:var(--ink-mute); letter-spacing:.04em; }
.vcard dl { display:grid; grid-template-columns:7.5em 1fr; gap:.45rem 1rem; margin:0; }
.vcard dt { font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; font-size:.74rem; letter-spacing:.08em; color:var(--accent); padding-top:.2rem; }
.vcard dd { margin:0; font-size:.93rem; color:var(--ink-soft); line-height:1.8; }
.vcard__links { display:flex; flex-wrap:wrap; gap:.4rem 1.2rem; margin-top:.8rem; font-size:.86rem; }
.vcard__links a { color:var(--accent); text-decoration:none; border-bottom:1px solid var(--line-soft); }
@media (max-width:600px){ .cmp--visit .pf { display:none; } .cmp--visit th, .cmp--visit td { padding:.55rem .45rem; } .cmp--visit td.nm { min-width:0; } .cmp--visit th:not(:first-child), .cmp--visit td:not(.nm) { white-space:nowrap; font-size:.78rem; } .vcard { padding:1.1rem 1.1rem 1rem; } .vcard dl { grid-template-columns:1fr; gap:.1rem; } .vcard dd { margin-bottom:.5rem; } }
.cmp a:hover { color:var(--accent); }
/* どぶろくの開け方：手順（answer-list と同じ線） */
.steps { list-style:none; counter-reset:step; padding:0; margin:.8rem 0 1.2rem; max-width:720px; }
.steps li { counter-increment:step; position:relative; padding:.65rem 0 .65rem 2.4rem; border-top:1px solid var(--line-soft); line-height:1.85; }
.steps li:last-child { border-bottom:1px solid var(--line-soft); }
.steps li::before { content:counter(step,decimal-leading-zero); position:absolute; left:0; top:.6rem; font-family:'Cormorant Garamond',serif; font-style:italic; font-size:1.15rem; color:var(--accent); }
.steps strong { color:var(--accent); margin-right:.4rem; }
.cmp-sub { display:block; font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:400; font-size:.76rem; color:var(--ink-mute); margin-top:.15rem; }
.cmp--hozon td { font-size:.82rem; }
/* 自家醸造：判定 */
.verdict { font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; white-space:nowrap; }
.verdict--ok { color:var(--ink); }
.verdict--ng { color:var(--accent); }
.verdict--warn { color:var(--warm); }
.cmp--verdict td.nm { min-width:9rem; }
blockquote.quote { max-width:720px; margin:1rem 0 1.2rem; padding:1rem 1.3rem; background:var(--paper); font-family:'Shippori Mincho',serif; line-height:1.9; color:var(--ink); }
"""


# ────────────── ページ骨格 ──────────────

def page_head(title, description, path="/guide/", og_type="website"):
    short = title.split(" — ")[0].split("【")[0].strip()  # パンくず/headline用の短縮名
    published, modified = ARTICLE_DATES.get(path, (ARTICLE_PUBLISHED, ARTICLE_MODIFIED))
    if og_type == "article":
        jsonld = [
            {"@context": "https://schema.org/", "@type": "Article",
             "headline": short, "description": description, "inLanguage": "ja",
             "datePublished": published, "dateModified": modified,
             "author": {"@type": "Organization", "name": "saketto 編集部"},
             "publisher": {"@type": "Organization", "name": "saketto", "url": SITE_URL + "/",
                           "logo": {"@type": "ImageObject", "url": SITE_URL + "/apple-touch-icon.png"}},
             "image": SITE_URL + "/assets/images/og.png",
             "mainEntityOfPage": SITE_URL + path},
            breadcrumb([("トップ", "/"), ("読みもの", "/guide/"), (short, path)]),
        ]
    else:
        crumb = [("トップ", "/")] + ([] if path == "/guide/" else [("読みもの", "/guide/")]) + [("読みもの" if path == "/guide/" else short, path)]
        jsonld = [
            {"@context": "https://schema.org/", "@type": "CollectionPage",
             "name": f"{title} — saketto.", "description": description,
             "url": SITE_URL + path, "isPartOf": website_node()},
            breadcrumb(crumb),
        ]
    seo = seo_head(path, title, description, og_type=og_type, jsonld=jsonld)
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — saketto.</title>
<meta name="description" content="{description}">
{seo}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@400;500;700&family=Zen+Kaku+Gothic+Antique:wght@400;500;700&family=Noto+Sans+JP:wght@400;500&family=Cormorant+Garamond:ital,wght@0,400;1,400&display=swap">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@400;500;700&family=Zen+Kaku+Gothic+Antique:wght@400;500;700&family=Noto+Sans+JP:wght@400;500&family=Cormorant+Garamond:ital,wght@0,400;1,400&display=swap" media="print" onload="this.media=&#39;all&#39;">
<noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@400;500;700&family=Zen+Kaku+Gothic+Antique:wght@400;500;700&family=Noto+Sans+JP:wght@400;500&family=Cormorant+Garamond:ital,wght@0,400;1,400&display=swap"></noscript>
<style>{BASE_CSS}{EXTRA_CSS}</style>
{head_extra()}
</head>
<body>
<main>
"""


def article_crumbs(slug):
    """現在地パンくず。brand/breweryページの .crumbs と同じ見た目・区切り（／）で統一。"""
    a, _ = article_meta(slug)
    return f"""
  <nav class="crumbs" aria-label="現在地">
    <a href="../index.html">トップ</a><span class="crumbs__sep">／</span>
    <a href="../guide/">読みもの</a><span class="crumbs__sep">／</span>
    <span aria-current="page">{a["title"]}</span>
  </nav>"""


def masthead(label, right_text=""):
    return f"""
  <div class="masthead">
    <div class="left">
      <a class="brand-link" href="../index.html"><span class="accent-dot"></span>SAKETTO</a>
      <span>{label}</span>
    </div>
    <nav class="masthead-nav" aria-label="ナビ">
      <a href="../brand/">銘柄</a>
      <a href="../subingredients/">副原料</a>
      <a href="../brewery/">蔵</a>
      <a href="../region/">地域</a>
      <a href="../genre/">ジャンル</a>
      <a href="../furusato/">ふるさと納税</a>
      <a href="../awards/">受賞</a>
      <a href="../guide/">読みもの</a>
    </nav>
  </div>
"""


def hero(eyebrow, title_html, lede):
    return f"""
  <section class="hero">
    <div class="hero__eyebrow">{eyebrow}</div>
    <h1 class="hero__title">{title_html}</h1>
    <p class="hero__lede">{lede}</p>
  </section>

  <div class="divider">
    <div class="rule"></div>
    <div class="ornament outer"></div>
    <div class="ornament"></div>
    <div class="ornament outer"></div>
    <div class="rule"></div>
  </div>
"""


def section_meta(num, label_en):
    return f"""    <div class="section-meta">
      <span class="section-meta__num">No. {num}</span>
      <span class="section-meta__label">{label_en}</span>
      <span class="section-meta__rule"></span>
    </div>"""


def divider():
    return """
  <div class="divider">
    <div class="rule"></div>
    <div class="ornament outer"></div>
    <div class="ornament"></div>
    <div class="ornament outer"></div>
    <div class="rule"></div>
  </div>
"""


def footer():
    return f"""
  <footer>
    <div class="colophon">
      <div class="colophon__brand">
        <a href="../index.html">saketto<span class="dot">.</span></a>
        <small>— クラフトサケの図鑑</small>
      </div>
      <div class="colophon__notes">
        <a href="/about.html">運営者情報</a><span class="colophon__sep">／</span>
        <a href="/privacy.html">プライバシーポリシー</a><span class="colophon__sep">／</span>
        <a href="/disclaimer.html">免責事項・広告表記</a><span class="colophon__sep">／</span>
        <a href="/contact.html">お問い合わせ</a><span class="colophon__sep">／</span>
        20歳未満の飲酒は法律で禁じられています<span class="colophon__sep">／</span>
        {pr_notice()}<span class="colophon__sep">／</span>
        © 2026 saketto.
      </div>
    </div>
  </footer>

</main>
</body>
</html>
"""


def term_grid(items):
    """items: list of (name, en, desc)"""
    return '<div class="term-grid">' + "".join(
        f'<div class="term"><div class="term__name">{n}<span class="en">{en}</span></div>'
        f'<div class="term__desc">{d}</div></div>' for n, en, d in items) + "</div>"


# 協会加盟蔵（saketto収録分）。直書きすると加盟蔵の追加時に記事が古いまま残るので
# breweries_master の association フラグ（一次ソース確認済み）から導出する
from breweries_master import BREWERIES as _BREWERIES
KURA = {b["slug"]: b["name"] for b in _BREWERIES if b.get("association")}


def kura_link(slug):
    return f'<a href="../brewery/{slug}.html">{KURA.get(slug) or by_slug(slug)["name"]}</a>'


# ────────────── 記事メタ（一覧の元データ。記事を増やすときはここに1件追加） ──────────────

# 分類（カテゴリ）。表示はこの順。記事の無いカテゴリは一覧に出さない。
CATEGORIES = [
    {"key": "know", "en": "KNOW", "ja": "基礎を知る",
     "desc": "クラフトサケを初めて知る人へ。まず読んでおきたい入門。"},
    {"key": "choose", "en": "CHOOSE", "ja": "選ぶ・探す",
     "desc": "副原料やふるさと納税から、自分にぴったりの一本を見つける。"},
    {"key": "deep", "en": "DEEP", "ja": "深く味わう",
     "desc": "製法や文化を掘り下げ、クラフトサケをもっと深く楽しむ。"},
]
CAT_BY_KEY = {c["key"]: c for c in CATEGORIES}

# 記事メタ（記事を増やすときはここに1件追加し、build関数を1つ書く）
ARTICLES = [
    {
        "slug": "craftsake-towa",
        "category": "know",
        "eyebrow_en": "WHAT IS CRAFT SAKE",
        "title": "クラフトサケとは",
        "summary": "日本酒の技術で米を醸しながら、日本酒には使えない副原料や工程を取り入れた新しいジャンルの酒。日本酒との違いを表で整理し、ラベルの見分け方、7つの種類、なぜ増えているのかまで。",
    },
    {
        "slug": "nomikata",
        "category": "know",
        "eyebrow_en": "HOW TO ENJOY",
        "title": "クラフトサケの飲み方・楽しみ方",
        "summary": "温度で変わる味わい、生酒・にごりの保存、活性タイプの開け方、器の選び方、ソーダ割りなどのスタイル、料理とのペアリング、和らぎ水まで。自由な酒の楽しみ方。",
    },
    {
        "slug": "osusume",
        "category": "choose",
        "eyebrow_en": "EDITORS' PICKS",
        "title": "クラフトサケ おすすめ12選",
        "summary": "「はじめの一本」から通好みまで、saketto編集部がタイプ別に選んだ12本。稲とアガベ・haccoba・LAGOON・ぷくぷく醸造ほか、収録DBの確認済みスペックとともに紹介。各銘柄から探せます。",
    },
    {
        "slug": "kioke",
        "category": "deep",
        "eyebrow_en": "KIOKE BREWING",
        "title": "木桶仕込みとは",
        "summary": "金属のタンクではなく、杉の木桶で発酵させる造り。タンクとの違い、樽酒との違い、昭和に消えかけて戻ってきた歴史、木桶に棲む微生物の話、saketto で買える木桶の酒まで。",
    },
    {
        "slug": "gift",
        "category": "choose",
        "eyebrow_en": "GIFT GUIDE",
        "title": "ギフトに贈るクラフトサケ",
        "summary": "手土産・誕生日・お祝い・自分へのご褒美。シーンと予算別に、贈って喜ばれるクラフトサケを編集部が厳選。話題性や華やかさ、物語のある一本を、確認済みスペックと贈るときの注意点とともに。",
    },
    {
        "slug": "hanamoto",
        "category": "deep",
        "eyebrow_en": "HANAMOTO",
        "title": "花酛（はなもと）とは",
        "summary": "唐花草（カラハナソウ）を使う、東北に伝わるとされるどぶろくの製法。唐花草はホップと同じ種の変種。『諸国ドブロク宝典』に残った記録、haccobaやぷくぷく醸造の花酛の酒まで、資料をたどって。",
    },
    {
        "slug": "sonota-no-jozoshu",
        "category": "know",
        "eyebrow_en": "OTHER BREWED LIQUOR",
        "title": "その他の醸造酒とは",
        "summary": "ラベルで見かける「その他の醸造酒」は、どぶろくや紹興酒、クラフトサケなどが入るお酒の区分。公式表示で確かめた商品の例、日本酒・リキュール・発泡酒との境目、第三のビールとの関係、2026年10月からの税率まで。",
    },
    {
        "slug": "doburoku",
        "category": "know",
        "eyebrow_en": "WHAT IS DOBUROKU",
        "title": "どぶろくとは",
        "summary": "白く濁った米の酒、どぶろく。にごり酒・甘酒・マッコリとはどう違うのか。酒税法や公的資料をもとに表で整理し、ラベルの見分け方、味わい、造り方、選び方・飲み方まで。",
    },
    {
        "slug": "doburoku-hozon",
        "category": "know",
        "eyebrow_en": "OPEN & KEEP",
        "title": "どぶろくの開け方・保存方法・賞味期限",
        "summary": "瓶の中で発酵が続く生のどぶろくは、噴き出さない開け方にコツがいる。冷蔵の目安、常温・冷凍の可否、賞味期限が書いていない理由、開封後の扱いを、公的資料と蔵の公式表示の一覧で。",
    },
    {
        "slug": "doburoku-jikasei",
        "category": "know",
        "eyebrow_en": "HOMEBREWING & THE LAW",
        "title": "どぶろくを家で作ると違法？",
        "summary": "自分で飲むだけでも、少しだけでも、免許なしのどぶろく造りは酒税法違反。梅酒は作れてどぶろくはだめな理由、甘酒、どぶろく特区、最高裁の判決、合法に楽しむ方法まで、条文と国税庁資料で。",
    },
    {
        "slug": "doburoku-nomikata",
        "category": "know",
        "eyebrow_en": "HOW TO DRINK DOBUROKU",
        "title": "どぶろくの飲み方",
        "summary": "まずは冷やしてそのまま。噴き出さない開け方と混ぜ方、上澄みの楽しみ方、燗の温度と手順、炭酸水・ビール・牛乳で割る割合、合うつまみまで。造り手や産地がすすめる飲み方の一覧つき。",
    },
    {
        "slug": "doburoku-dosuu",
        "category": "know",
        "eyebrow_en": "HOW STRONG",
        "title": "どぶろくの度数は何度？",
        "summary": "どぶろくの度数は3度から17度、多いのは11〜14度。公式の表示で確かめた銘柄を低い順に一覧に。幅がある理由、度数別のカロリーの目安、甘さの見分け方、場面別の選び方まで。",
    },
    {
        "slug": "doburoku-tokku",
        "category": "know",
        "eyebrow_en": "DOBUROKU ZONES",
        "title": "どぶろく特区とは・全国一覧",
        "summary": "農家民宿などを営む農家が、少しの量からどぶろくを造れる地域。国税庁の一覧と内閣府の発表から全国193件を都道府県別に並べ、造れる人の条件、特区の外でも買える理由、遠野の第1号、白川郷との違い、飲める・買える場所まで。",
    },
    {
        "slug": "doburoku-matsuri",
        "category": "know",
        "eyebrow_en": "DOBUROKU FESTIVALS",
        "title": "どぶろく祭りとは・全国の日程一覧",
        "summary": "神前に供えたどぶろくを、参拝者にも振る舞う祭り。白川郷、東京、大分など、参拝者が飲める祭りを日付順の表に。2027年の曜日、盃の代金、持ち帰りのきまり、この冬に行ける催しまで。",
    },
    {
        "slug": "makkori-amazake",
        "category": "know",
        "eyebrow_en": "MAKGEOLLI VS AMAZAKE",
        "title": "マッコリと甘酒の違い",
        "summary": "いちばんの違いはアルコール。マッコリは韓国の濁り酒、米麹の甘酒は1%未満でお酒ではない。酒粕の甘酒、ヌルクと米麹、甘味料、日本で「リキュール」になる理由まで、公的資料とメーカー表示で表に。",
    },
    {
        "slug": "craft-sake-week",
        "category": "know",
        "eyebrow_en": "CRAFT SAKE WEEK",
        "title": "クラフトサケウィークとは",
        "summary": "六本木ヒルズで4月に開かれている、日本酒が中心のイベント。グラスとコインの料金、2027年の発表状況、名前の似た「クラフトサケ」との違い、クラフトサケの蔵が出た日、専門の祭典「猩猩宴」まで。",
    },
    {
        "slug": "craftsake-award",
        "category": "choose",
        "eyebrow_en": "WORLD CRAFT SAKE AWARD 2026",
        "title": "クラフトサケアワード2026の結果",
        "summary": "第1回 WORLD CRAFT SAKE AWARD の総合グランプリは稲とアガベ「ASIAN WISDOM SAKE」。サケ・どぶろく・プレミアムの部門優勝と決勝6銘柄、受賞酒の入手の手がかり、審査のしくみ、ICC SAKE AWARDとの違いまで。",
    },
    {
        "slug": "doburoku-osusume",
        "category": "choose",
        "eyebrow_en": "DOBUROKU PICKS",
        "title": "どぶろくのおすすめ12選",
        "summary": "公式に「どぶろく」と書かれ、通販で在庫を確かめた12本。米と麹だけの古典どぶろく、遠野の酒母違い、ホップ・果実・ハーブの副原料どぶろくに分けて、度数・価格の比較と選び方、店で飲めるどぶろくまで。",
    },
    {
        "slug": "doko-de-kaeru",
        "category": "choose",
        "eyebrow_en": "WHERE TO BUY",
        "title": "クラフトサケはどこで買える？",
        "summary": "少量生産のクラフトサケは、探し方にコツがいる。蔵の公式オンラインショップ、通販モール、ふるさと納税、店頭限定——4つの入口の違いと、要冷蔵・季節限定という壁の越え方を、収録蔵の公式情報をもとに。",
    },
    {
        "slug": "furusato",
        "category": "choose",
        "eyebrow_en": "FURUSATO TAX",
        "title": "ふるさと納税でクラフトサケを手に入れる",
        "summary": f"寄附で蔵の地元を応援しながら、返礼品としてクラフトサケを受け取る。制度のきほんと申し込みの流れ、saketto が一次ソースで確認した{len(FD.all_confirmed_slugs())}蔵の返礼品、品切れ・要冷蔵の注意点まで。",
    },
    {
        "slug": "zenkoji",
        "category": "deep",
        "eyebrow_en": "FULL KOJI",
        "title": "全麹仕込み（全麹酒）とは",
        "summary": "仕込む米をすべて麹にする、全麹仕込み。ふつうの日本酒との違いを表で整理し、麹99%なら日本酒、100%なら「その他の醸造酒」になる理由、味、泡盛との関係まで。",
    },
    {
        "slug": "nomeru-kura",
        "category": "choose",
        "eyebrow_en": "VISIT THE BREWERY",
        "title": "クラフトサケが飲める醸造所",
        "summary": "醸造所で飲むと何が違うのか。搾りたての生の酒、そこでしか買えない一本、ガラス越しの発酵。併設バーやパブ、見学ができる蔵を、目的別の選び方と地域ごとの紹介で。一人・子ども連れ・車で行くときの注意も、各蔵の公式情報をもとに。",
    },
    {
        "slug": "new-breweries",
        "category": "deep",
        "eyebrow_en": "NEW BREWERIES",
        "title": "いま生まれている、新しい蔵",
        "summary": f"駅のホーム、商店街のアーケード、島、団地の一角。2024年以降に生まれたクラフトサケの蔵は、これまで酒蔵がなかった場所に立つ。saketto収録{S['breweries']}蔵の開業年から、いま何が起きているのかを読む。",
    },
]


def article_meta(slug):
    """slug から (article, category) を返す。"""
    art = next(a for a in ARTICLES if a["slug"] == slug)
    return art, CAT_BY_KEY[art["category"]]


def article_eyebrow(slug):
    """記事ページのアイブロウ（分類 ／ 分類名）。番号は使わない。"""
    art, cat = article_meta(slug)
    return f'{cat["en"]} ／ {cat["ja"]}'


def article_masthead_label(slug):
    art, cat = article_meta(slug)
    return f'{cat["en"]} — {art["eyebrow_en"]}'


def build_index():
    blocks = ""
    for cat in CATEGORIES:
        arts = [a for a in ARTICLES if a["category"] == cat["key"]]
        if not arts:
            continue  # 記事の無い分類は出さない
        cards = ""
        for a in arts:
            cards += f"""        <a class="guide-card" href="{a['slug']}.html">
          <div class="guide-card__mark"></div>
          <div class="guide-card__body">
            <div class="guide-card__eyebrow">{a['eyebrow_en']}</div>
            <div class="guide-card__title">{a['title']}</div>
            <div class="guide-card__sum">{a['summary']}</div>
          </div>
          <div class="guide-card__arr">READ →</div>
        </a>
"""
        blocks += f"""
    <section class="section">
      <div class="section-meta">
        <span class="section-meta__num">{cat['en']}</span>
        <h2 class="section-meta__label" style="margin:0">{cat['ja']}</h2>
        <span class="section-meta__rule"></span>
      </div>
      <p class="cat-lead">{cat['desc']}</p>
      <div class="guide-list">
{cards}      </div>
    </section>
"""
    body = f"""
  <div class="article">
{blocks}    <p class="guide-foot">クラフトサケの世界を、知って・選んで・深く味わうための読みもの。基礎から製法まで{len(ARTICLES)}本を揃えています。まず一本に出会いたい方は、<a href="../index.html">トップ</a>の4つの軸からどうぞ。</p>
  </div>
"""
    html = page_head("読みもの — クラフトサケのガイド",
                     "クラフトサケを知り、選び、楽しむためのガイド記事の一覧。基礎を知る・選ぶ・深く味わうの分類で、米から生まれた自由な酒を味わうための読みものをまとめています。")
    html += masthead("READING — 読みもの", "A Field Guide")
    html += """
  <nav class="crumbs" aria-label="現在地">
    <a href="../index.html">トップ</a><span class="crumbs__sep">／</span>
    <span aria-current="page">読みもの</span>
  </nav>"""
    html += hero(
        "READING — 読みもの",
        'クラフトサケを、<span class="accent">もっと知る</span>。',
        "そもそもクラフトサケとは何か。どう飲めば、もっとおいしいのか。基礎を知り、選び、深く味わう——saketto のガイド記事を、分類でまとめています。")
    html += body
    html += footer()
    return html


# ────────────── 記事①：クラフトサケとは ──────────────

def build_towa():
    # 🔴 嘘ゼロ：定義・制度は一次資料から（2026-10-29 確認）
    #   協会の定義・設立日・目的・会員一覧・商標の注記：https://craftsakebreweries.com/
    #   設立メンバー6社・「自由を、醸そう。」：協会の Makuake https://www.makuake.com/project/craft_sake_breweries/
    #   酒税法 第3条第7号（清酒）・第19号（その他の醸造酒）・第7条第2項（最低製造数量）・第10条第11号（需給調整）
    #     https://laws.e-gov.go.jp/law/328AC0000000006
    #   品目表示の義務：酒類業組合法 第86条の5 ／「日本酒」は地理的表示を満たす清酒の例外表示：
    #     国税庁「酒類の表示に関する説明事項」https://www.nta.go.jp/taxes/sake/qa/11/pdf/012.pdf
    #   清酒は「長年、新規参入が制限されている」・輸出用清酒製造免許（令和3年4月1日から申請受付）：
    #     税務大学校論叢107号 https://www.nta.go.jp/about/organization/ntc/kenkyu/ronsou/107/01/index.htm
    #   どぶろく特区：構造改革特別区域法 第25条 https://laws.e-gov.go.jp/law/414AC0000000189
    #   需給調整の対象は清酒・合成清酒・焼酎・みりん等で、その他の醸造酒は対象外：国税庁 法令解釈通達 第10条第11号関係 https://www.nta.go.jp/law/tsutatsu/kihon/sake/2-08.htm
    #   SAKENOVA の輸出用清酒＋その他の醸造酒：日本経済新聞 https://www.nikkei.com/article/DGXZQOCC232GM0T21C24A0000000/
    #   800 米＝品目 清酒・800 蕎麦＝品目 雑酒：SAKETIMES 掲載の公式リリース https://jp.sake-times.com/special/press/p_202504_linne-sales-start
    #   「クラフト日本酒」：協会・国税庁・日本酒造組合中央会のどれにも定義なし（書かない）
    #   書かないこと：協会の「10年で47都道府県」目標（公式の文言が見つからない）／「クラフトサケは生酒が多い」の一般論（DBの数字だけ）
    from gen_axes_pages import GENRES as _GENRES, brands_in_genre as _in_genre, BRAND_DETAILS as _DET
    from breweries_brands import BRANDS as _BR, is_alias as _is_alias

    def _ratio_ja(n, d):  # 統計は曖昧化して書く（○割ほど）
        t = round(n / d * 10)
        return "およそ半数" if t == 5 else ("ほぼすべて" if t >= 10 else f"{t}割ほど")

    # ジャンル別の銘柄数（ジャンル一覧ページと同じ判定）
    g_n = {}
    for k, *_ in _GENRES:
        g_n[k] = sum(len(_in_genre(b, k)) for b in _BREWERIES)

    # 火入れの有無を公開している銘柄のうち、火入れしていない（生）の割合
    _past = [(_DET.get(s) or [{}] * len(bs))[i].get("pasteurized") if i < len(_DET.get(s) or []) else None
             for s, bs in _BR.items() for i, _b in enumerate(bs) if not _is_alias(s, i)]
    _known = [p for p in _past if p is not None]
    nama_ja = _ratio_ja(sum(1 for p in _known if p is False), len(_known))

    rice_only_ja = _ratio_ja(S["rice_only"], S["brands"] - S["undisclosed"])
    n_1800 = sum(1 for s, bs in _BR.items() for i, b in enumerate(bs) if not _is_alias(s, i) and b.get("volume_ml") == 1800)
    new_ja = "半数を超える" if S["since2024"] * 2 > S["breweries"] else _ratio_ja(S["since2024"], S["breweries"]) + "を占める"
    members = [b for b in _BREWERIES if b.get("association")]
    kura_row = '<div class="kura-links">' + "".join(kura_link(b["slug"]) for b in members) + "</div>"

    cmp_rows = [
        ("原料", "米・米麹・水。加えてよい副原料は政令で決められたものだけで、重さは米の半分まで", "米・米麹・水に、ホップ・果実・ハーブなどを<strong>自由に</strong>加えられる（何も加えない銘柄もある）"),
        ("こすか", "<strong>必ずこす</strong>", "こすものも、<strong>こさないもの</strong>（どぶろく）もある"),
        ("ラベルの品目", "清酒（条件を満たせば「日本酒」）", "多くは<strong>「その他の醸造酒」</strong>。造りによってはリキュール・発泡酒・雑酒など"),
        ("度数", "22度未満", f"その他の醸造酒は20度未満（saketto 収録の銘柄で{S['abv_min']:g}〜{S['abv_max']:g}度ほど）"),
        ("製造免許", "新規の免許はほとんど出ない。最低でも年<strong>60kL</strong>造る必要がある", "「その他の醸造酒」の免許で造る。最低製造数量は年<strong>6kL</strong>"),
    ]
    cmp_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="日本酒（清酒）">{b}</td><td data-label="クラフトサケ">{c}</td></tr>\n'
                       for a, b, c in cmp_rows)

    type_rows = [
        ("hop-sake", "ホップサケ", "ビールの香りづけに使うホップを加える", "柑橘やハーブを思わせる香りと、軽い苦み"),
        ("fruit-sake", "果実サケ", "いちご・洋梨・りんごなどの果実や果汁を一緒に醸す", "果実の香りと甘酸っぱさ。ワインに近い印象のものも"),
        ("doburoku", "古典どぶろく", "副原料を使わず、米と米麹だけで、こさずに仕上げる", "米の甘みと旨み、乳酸のような酸。とろりと濃い"),
        ("tea-herb-sake", "茶葉・ハーブサケ", "茶葉、山椒、黒文字、紫蘇などを加える", "お茶やハーブ、スパイスの香り"),
        ("full-koji", "全麹酒", "仕込む米をすべて麹にする", "酸や旨みの濃い濃醇な味になりやすいとされる。軽やかなものもある"),
        ("kioke", "木桶仕込み", "金属のタンクではなく、木の桶で発酵させる", "蔵ごとに個性が分かれる。saketto 収録では生酛・水もとと組む銘柄が多い"),
        ("foreign-koji", "異素材麹", "大麦・蕎麦・芋など、米以外の麹を使う", "麹の素材によって、香ばしさや穀物の風味が出る"),
    ]
    types_html = "".join(
        f'            <tr><td class="nm"><a href="../genre/#g-{k}">{jp}</a></td><td data-label="どんな酒か">{what}</td>'
        f'<td data-label="味の方向">{taste}</td><td data-label="収録">{g_n.get(k, 0)}銘柄</td></tr>\n'
        for k, jp, what, taste in type_rows if g_n.get(k))

    terms = term_grid([
        ("酒母（しゅぼ）", "SHUBO", "酵母を増やすための、いわば酒の種。乳酸を加えて造る速醸のほか、生酛・山廃・水もと（菩提酛）・花酛など、自然の乳酸菌や植物の力を借りる古い造りがある。"),
        ("花酛（はなもと）", "HANAMOTO", "ホップと同じ仲間のカラハナソウ（唐花草）の煎じ汁を使う、東北に伝わったどぶろくの酒母。haccoba やぷくぷく醸造が現代の酒に生かしている。"),
        ("水もと・菩提酛", "MIZUMOTO", "生米を水に漬けて乳酸発酵させた「そやし水」を仕込みに使う酒母。室町時代に奈良の正暦寺で生まれたとされる。"),
        ("生酛（きもと）", "KIMOTO", "自然界の乳酸菌を取り込んで乳酸をつくらせる、伝統的な酒母の造り方。手間と日数がかかる。"),
        ("白麹", "SHIRO-KOJI", "主に焼酎づくりに使われる麹。クエン酸を多くつくるので、酒にレモンのような酸味が出る。"),
        ("全麹", "ZEN-KOJI", "仕込みに使う米を、すべて（またはほぼすべて）麹にして醸す造り。麹100%だと清酒にはならず「その他の醸造酒」になる。"),
        ("木桶仕込み", "KIOKE", "木の桶を発酵の容器に使う、昔ながらの仕込み。"),
        ("ドライホッピング", "DRY HOPPING", "ビールづくりの技法。発酵の後半や発酵後にホップを加え、苦みより香りを引き出す。"),
    ])

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "WHAT IS / クラフトサケとは")}
      <div class="prose">
        <p class="lead">クラフトサケとは、<span class="accent">日本酒の造り方</span>をもとに米で醸しながら、日本酒には法律上使えない副原料や工程を取り入れた、新しいジャンルの酒。ホップや果実を加えた酒も、もろみをこさない<a href="doburoku.html">どぶろく</a>も含まれる。</p>
        <p>この呼び名を掲げるクラフトサケブリュワリー協会は、クラフトサケを「日本酒（清酒）の製造技術をベースとして、お米を原料としながら従来の『日本酒』では法的に採用できないプロセスを取り入れた、新しいジャンルのお酒」と定義し、「例えば、『どぶろく』もクラフトサケのひとつ」と書いている。つまり<strong>米の酒であることは日本酒と同じで、日本酒のルールの外で造っているところが違う</strong>。</p>
        <p>はじめて聞いた人がまず気になりそうなことに、先に答えておく。</p>
        <ul class="answer-list">
          <li><strong>日本酒なの？</strong>　法律上は日本酒（清酒）ではない。ラベルの品目は多くが「その他の醸造酒」になる。</li>
          <li><strong>どんな味？</strong>　加える素材しだいで、ビールのような香りのものから、ワインのような甘酸っぱいもの、米だけの濃いどぶろくまで幅が広い。</li>
          <li><strong>なぜ日本酒にしない？</strong>　日本酒の製造免許は新しく取るのがとても難しく、「その他の醸造酒」の免許なら小さな規模でも始められる。そこで日本酒の外で造る道を選んだ造り手たちが、2022年に協会をつくった。</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "COMPARE / 日本酒との違い")}
      <div class="prose">
        <h2 class="sub-h">日本酒とクラフトサケの<span class="accent">違い</span>を表で。</h2>
        <p>原料も造り方の土台もほぼ同じで、違うのは<strong>「何を加えてよいか」「こすかどうか」</strong>と、その結果として決まる法律上の区分だ。味の上下ではない。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>項目</th><th>日本酒（清酒）</th><th>クラフトサケ</th></tr></thead>
          <tbody>
{cmp_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：酒税法 第3条・第7条・第10条、国税庁「酒類の表示に関する説明事項」、クラフトサケブリュワリー協会 公式サイト。</p>
      <div class="prose">
        <p>酒税法は清酒を「米、米こうじ及び水を原料として発酵させて、こしたもの」などと定め、アルコール分は22度未満としている。副原料を加えるときも、使える品目と量（米の重さの半分まで）が決まっている。<strong>ホップや果実を加える、もろみをこさない</strong>——どちらか一つでもすれば清酒の定義から外れ、多くは「その他の醸造酒」の区分に入る。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="label">
{section_meta("03", "LABEL / ラベルで見分ける")}
      <div class="prose">
        <h2 class="sub-h">迷ったら、ラベルの<span class="accent">「品目」</span>を見る。</h2>
        <p>お酒のラベルには、酒税法の区分である<strong>「品目」</strong>を書くことが法律で義務づけられている（酒類業組合法 第86条の5）。見た目では区別しにくくても、ここを見ればどの区分の酒かがわかる。</p>
        <ul class="answer-list">
          <li><strong>清酒・日本酒</strong>　日本酒。国税庁の説明では、「日本酒」と書けるのは、地理的表示「日本酒」の条件を満たした清酒だけだ。</li>
          <li><strong>その他の醸造酒</strong>　クラフトサケの多くはここ。どぶろくもこの品目になる。紹興酒なども入る区分で、くわしくは<a href="sonota-no-jozoshu.html">その他の醸造酒とは</a>で説明している。</li>
          <li><strong>リキュール・発泡酒・雑酒 など</strong>　副原料の使い方や発泡性などによっては、別の品目になる。LINNÉ の「<a href="../brand/linne-1.html">800 蕎麦</a>」は、公式発表で品目が「雑酒」だ。</li>
        </ul>
        <p>店頭やネットでは「クラフト日本酒」という言葉も見かけるが、協会や国税庁、日本酒造組合中央会に、この言葉の定義は見当たらない。<strong>品目が「清酒」なら日本酒、「その他の醸造酒」ならクラフトサケやどぶろくの仲間</strong>と覚えておくと迷わない。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="types">
{section_meta("04", "TYPES / どんな種類がある？")}
      <div class="prose">
        <h2 class="sub-h">加える素材と造り方で、<span class="accent">7つ</span>に分けてみる。</h2>
        <p>クラフトサケに公式の分類はない。saketto では、収録する{S['brands']}銘柄を「何を加えたか」「どう造ったか」で、次のジャンルに分けている。1つの銘柄が2つのジャンルに入ることもある（ホップを使った木桶仕込み、など）。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>ジャンル</th><th>どんな酒か</th><th>味の方向</th><th>収録</th></tr></thead>
          <tbody>
{types_html}          </tbody>
        </table>
      </div>
      <div class="prose">
        <p>味の方向は、ジャンルの大まかな傾向にすぎない。同じジャンルでも蔵や銘柄によってかなり違うので、気になったら銘柄ページの公式の説明も読んでほしい。副原料ひとつから探したいときは<a href="../subingredients/">副原料から探す</a>が便利だ。</p>
        <p>なお、木桶仕込みや生酛は日本酒でも使われる造りで、それだけで日本酒の枠を外れるわけではない。saketto に収録した木桶仕込みの銘柄も、どれもこさないどぶろくや、副原料・麹だけで造る酒だ。</p>
        <p>副原料を使わない、米と米麹だけの銘柄も<strong>{rice_only_ja}</strong>ある（{S['rice_only']}銘柄）。その多くは、こさずに仕上げたどぶろくや、麹だけで造った酒で、<strong>造り方の違いで日本酒の定義から外れている</strong>。ただし saketto は蔵ごとに銘柄を収録しているので、白鶴 SAKE CRAFT の純米大吟醸や LINNÉ の「<a href="../brand/linne-2.html">800 米</a>」のように、品目が清酒（日本酒）の銘柄も一部含んでいる。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("05", "WHY / なぜ日本酒の外で造るのか")}
      <div class="prose">
        <h2 class="sub-h">日本酒の免許は、<span class="accent">新しくはほぼ取れない</span>。</h2>
        <p>造り手たちがわざわざ「日本酒ではない酒」を造る大きな理由は、<strong>製造免許</strong>にある。酒税法には、酒税を守るために需給の均衡を保つ必要があるときは製造免許を与えないことができる、という決まりがある（第10条第11号）。国税庁の税務大学校の論文も、清酒は「長年、新規参入が制限されている」と書いている。</p>
        <p>そのうえ清酒の免許には、年に<strong>60キロリットル</strong>以上造るという最低製造数量の基準がある。一升瓶（1.8リットル）にすると3万本を超える量で、小さく始めたい人にはまず届かない。いっぽう<strong>「その他の醸造酒」</strong>は需給調整の対象ではなく、最低製造数量も年<strong>6キロリットル</strong>だ。この免許なら、小さな醸造所でも酒造りを始められる。</p>
        <p>ほかの道もある。2021年4月からは<strong>輸出用の清酒</strong>に限って新しい製造免許の申請ができるようになったが、造った酒は国内では売れない。日本経済新聞によると、saketto 収録の{kura_link("sakenova")}は、この輸出用清酒の免許と「その他の醸造酒」の免許を組み合わせている。また<a href="doburoku.html#faq">どぶろく特区</a>は、特区内で農家民宿などを営む農業者が、自ら育てた米などを原料にこさない酒（濁酒）を造る場合に、最低製造数量の基準を外す特例だ（構造改革特別区域法 第25条）。原料は米・米こうじ・水と、麦など財務省令で決められたものに限られる。</p>
        <p>こうして「その他の醸造酒」の免許を取った造り手たちは、日本酒では使えない素材や工程を、逆に<strong>自分たちの個性</strong>として打ち出した。収録する{S['breweries']}蔵を見ても、創業（開業）が2024年以降の蔵が{new_ja}。まだ生まれて間もないジャンルだ。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("06", "THE ASSOCIATION / 協会と名前")}
      <div class="prose">
        <h2 class="sub-h">合言葉は、<span class="accent">「自由を、醸そう。」</span></h2>
        <p>2022年6月27日、6つの醸造所——WAKAZE・木花之醸造所・haccoba・LIBROM・稲とアガベ・LAGOON BREWERY——が<strong>クラフトサケブリュワリー協会</strong>を立ち上げた。テーマに掲げたのは「自由を、醸そう。」。公式サイトは目的を「クラフトサケの醸造所を増やす」「クラフトサケの知名度を高める」「日本酒とクラフトサケが共存できる未来をつくる」の3つとしている。<strong>日本酒と競うのではなく、並んで広がっていく</strong>ことを目指す団体だ。</p>
        <p>じつは<strong>「クラフトサケ」という名前は、株式会社モトックスの商標</strong>だ。協会の会員は同社の許諾を得てこの名前を使っていて、協会は、会員以外が名乗る「クラフトサケ」とは無関係だとしている。六本木ヒルズで開かれている「CRAFT SAKE WEEK」も名前は似ているが、日本酒が中心のイベントだ（<a href="craft-sake-week.html">クラフトサケウィークとは</a>）。</p>
        <p>saketto は、協会の定義にあたる酒——日本酒の技術をもとに米で醸し、日本酒では使えない素材や工程を取り入れた酒——を、加盟しているかどうかにかかわらず、ひとつのジャンルとして集めている。各蔵のページには加盟・非加盟を明記した。収録蔵のうち、協会の会員一覧に載っているのは次の{len(members)}蔵だ。</p>
        {kura_row}
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("07", "BY THE NUMBERS / 数字で見る")}
      <div class="prose">
        <h2 class="sub-h">値段・度数・容量の<span class="accent">目安</span>。</h2>
        <p>収録する{S['brands']}銘柄の、公式サイトや取扱店の情報から、買う前に気になる数字をまとめた。</p>
        <ul class="answer-list">
          <li><strong>値段</strong>　価格がわかる{S['price_known']}銘柄の中央値は{S['price_median']:,}円。2,000円台がいちばん多く、5,000円を超えるものは一部だ。</li>
          <li><strong>度数</strong>　ノンアルコールの甘酒を除くと{S['abv_min']:g}〜{S['abv_max']:g}度で、真ん中は{S['abv_median']:g}度ほど。</li>
          <li><strong>容量</strong>　500mlと720ml（四合瓶）が中心。{'saketto の収録には一升瓶の銘柄はない' if n_1800 == 0 else '一升瓶は一部だけ'}。</li>
          <li><strong>火入れ</strong>　火入れの有無を公開している銘柄のうち、{nama_ja}が火入れをしていない生の酒だ。</li>
        </ul>
        <p>どこで買えるか、送料などを含めた買い方の違いは<a href="doko-de-kaeru.html">どこで買える？</a>にまとめている。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("08", "FIRST BOTTLE / 最初の一本")}
      <div class="prose">
        <h2 class="sub-h">ふだん好きなお酒から、<span class="accent">入り口</span>を選ぶ。</h2>
        <p>幅が広いぶん、最初の一本は「味の想像がつくもの」を選ぶと外しにくい。</p>
        <ul class="answer-list">
          <li><strong>ビールが好き</strong>　ホップサケから。香りの方向がビールに近い。</li>
          <li><strong>ワインが好き</strong>　果実サケや、酸のきいた銘柄から。</li>
          <li><strong>日本酒が好き</strong>　副原料を使わない古典どぶろくや全麹酒から。米の旨みの違いがわかりやすい。</li>
          <li><strong>お酒に強くない</strong>　度数が10度未満の銘柄を。ラベルや銘柄ページの度数を確かめてから選ぶといい。</li>
        </ul>
        <p>具体的な銘柄は<a href="osusume.html">おすすめ12選</a>で、タイプ別に選んでいる。生の酒が多いので、<strong>ラベルに「要冷蔵」とあれば、届いたらすぐ冷蔵庫へ</strong>。温度や割り方は<a href="nomikata.html">飲み方・楽しみ方</a>に詳しく書いた。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("09", "VOCABULARY / 醸造のことば")}
      <div class="prose">
        <p>クラフトサケのラベルや蔵の説明によく出てくることばをまとめた。造りの背景がわかると、同じ一杯でも見え方が変わる。</p>
      </div>
      {terms}
      <div class="prose">
        <p>とくに奥が深い<a href="hanamoto.html">花酛</a>・<a href="kioke.html">木桶仕込み</a>・<a href="zenkoji.html">全麹</a>は、それぞれ一本の記事で掘り下げている。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("10", "FAQ / よくある質問")}
      <div class="prose">
        <h3 class="sub-h tight">クラフトサケは日本酒の一種ですか？</h3>
        <p>造り方の土台は日本酒と同じですが、法律上は日本酒（清酒）ではありません。副原料を加えたり、もろみをこさなかったりして清酒の定義から外れるため、多くは「その他の醸造酒」になります。ラベルの品目で確かめられます。</p>
        <h3 class="sub-h tight">「クラフト日本酒」とは違うのですか？</h3>
        <p>「クラフト日本酒」には、協会や国税庁などの公式な定義が見当たりません。品目が「清酒」の酒なら、どう呼ばれていても日本酒です。クラフトサケは、清酒の定義の外で造る米の酒を指します。</p>
        <h3 class="sub-h tight">「クラフトサケ」という名前は、誰でも使えるのですか？</h3>
        <p>「クラフトサケ」は株式会社モトックスの商標で、クラフトサケブリュワリー協会の会員は同社の許諾を得て使っています。協会は、会員以外が名乗る「クラフトサケ」とは無関係だとしています。</p>
        <h3 class="sub-h tight">甘いお酒ですか？</h3>
        <p>銘柄によります。甘いものもあれば、白麹のクエン酸で酸をきかせたものや、ホップの苦みが効いたものもあります。銘柄ページで公式の味の説明を確かめてください。</p>
        <h3 class="sub-h tight">度数はどのくらいですか？</h3>
        <p>saketto に収録している範囲では{S['abv_min']:g}〜{S['abv_max']:g}度ほどで、真ん中は{S['abv_median']:g}度前後です。「その他の醸造酒」は法律上20度未満と決まっています。</p>
        <h3 class="sub-h tight">保存は冷蔵庫ですか？</h3>
        <p>火入れをしていない生の酒が多いので、ラベルに「要冷蔵」とあれば冷蔵庫で立てて保存します。活性にごりなど発泡するものは、開けるときに吹き出すことがあるので、冷やしてからゆっくり開けてください。</p>
        <h3 class="sub-h tight">どこで買えますか？</h3>
        <p>蔵の公式オンラインショップ、通販モール、ふるさと納税、醸造所に併設した店が主な入口です。詳しくは<a href="doko-de-kaeru.html">どこで買える？</a>に、蔵で飲める場所は<a href="nomeru-kura.html">飲める醸造所</a>にまとめました。</p>
        <h3 class="sub-h tight">自分で造ってもいいですか？</h3>
        <p>できません。酒税法では、アルコール分1度以上の酒を免許なしで造ることは禁じられていて、罰則もあります。詳しくは<a href="doburoku.html#faq">どぶろくとは</a>のよくある質問で説明しています。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("11", "READ ON / 次に読む")}
      <div class="prose">
        <p>saketto では、{S['breweries']}の蔵と{S['brands']}の銘柄を、副原料・蔵・地域・ジャンルの4つの軸から探せる。</p>
        <div class="pill-links">
          <a href="../subingredients/">副原料から<span class="arr">→</span></a>
          <a href="../region/">地域から<span class="arr">→</span></a>
          <a href="../genre/">ジャンルから<span class="arr">→</span></a>
          <a href="../furusato/">ふるさと納税から<span class="arr">→</span></a>
        </div>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="osusume.html">
            <div class="readmore__k">つづけて読む</div>
            <div class="readmore__t">クラフトサケ おすすめ12選</div>
          </a>
          <a href="doburoku.html">
            <div class="readmore__k">KNOW</div>
            <div class="readmore__t">どぶろくとは</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("クラフトサケとは？日本酒との違い・種類・ラベルの見分け方",
                     "クラフトサケとは、日本酒の技術で米を醸しながら、日本酒には使えない副原料や工程を取り入れた新しいジャンルの酒。日本酒との違いを表で整理し、ラベルの「品目」での見分け方、7つの種類、なぜ増えているのか、値段・度数の目安まで解説します。",
                     "/guide/craftsake-towa.html", "article")
    html += masthead(article_masthead_label("craftsake-towa"), "A Field Guide")
    html += article_crumbs("craftsake-towa")
    html += hero(
        article_eyebrow("craftsake-towa"),
        'クラフトサケとは。<br>米から生まれた、<span class="accent">自由な酒</span>。',
        "日本酒の技術を土台に、あえて日本酒の枠の外へ。日本酒との違い、種類、ラベルの見分け方、なぜ増えているのかを、法律と公式情報からわかりやすく。")
    html += body
    html += footer()
    return html


# ────────────── 記事②：飲み方・楽しみ方 ──────────────

def build_nomikata():
    # グラス: Amazon の商品ページで形・容量・価格・在庫を確認（2026-12-27。はなやか ¥1,021・つややか ¥1,236、販売元 Amazon.co.jp）
    from moshimo_link import amazon_product as _ap
    glass_hana, glass_tsuya = _ap("https://www.amazon.co.jp/dp/B07L55V6Q9"), _ap("https://www.amazon.co.jp/dp/B07ZJ4D498")
    temp_rows = [
        ("grp", "冷やして — COLD", ""),
        ("", "雪冷え", "5℃", "香りは控えめ、きりりと締まった口当たり"),
        ("", "花冷え", "10℃", "繊細な味わい、香りが少しずつ開く"),
        ("", "涼冷え", "15℃", "はっきりした冷たさに、華やかな香り"),
        ("grp", "常温で — ROOM", ""),
        ("", "冷や（常温）", "15-20℃", "「冷や」は本来この常温のこと。酒の素の表情が出る"),
        ("grp", "温めて — WARM", ""),
        ("", "人肌燗", "35℃", "米と麹の香り、さらりとやわらかく"),
        ("", "ぬる燗", "40℃", "香りがもっとも豊かにふくらむ"),
        ("", "あつ燗", "50℃", "シャープに引き締まり、キレのある辛口に"),
    ]
    trows = ""
    for r in temp_rows:
        if r[0] == "grp":
            trows += f'        <tr class="grp"><td colspan="3">{r[1]}</td></tr>\n'
        else:
            trows += f'        <tr><td>{r[1]}</td><td class="t">{r[2]}</td><td>{r[3]}</td></tr>\n'

    pair_html = term_grid([
        ("果実サケ", "FRUIT", "生ハム、フレッシュチーズ、サーモンの香草焼き、サラダ。華やかな香りと果実の甘酸っぱさが、前菜や軽い一皿に寄り添う。"),
        ("ホップサケ", "HOP", "揚げ物、スパイス料理、エスニック。ホップのほろ苦さと柑橘のような香りが、油やスパイスをすっきり受け止める。"),
        ("古典どぶろく", "DOBUROKU", "味噌・漬物などの発酵食品、鍋もの、焼き魚。米の濃い旨みと酸が、滋味深い和の食卓と響き合う。"),
        ("全麹・濃醇タイプ", "FULL-BODIED", "おでん、ぶり大根、熟成チーズ、グラタン。とろりと濃い甘旨味は、こっくりした料理やデザート感覚でも。"),
        ("白麹・酸の効いた酒", "ACIDIC", "揚げ物や脂ののった肉を、さっぱりと。クエン酸由来の爽やかな酸が、後味を軽やかに切り替える。"),
    ])

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "TEMPERATURE / 温度")}
      <div class="prose">
        <p class="lead">クラフトサケは、低アルコールのものから濃厚な原酒まで、<span class="accent">味わいの幅</span>がとても広い。まずは「冷や」で、その個性を確かめるのがおすすめ。</p>
        <p>クラフトサケの多くは、加熱処理をしない<strong>生酒</strong>や、澱を残した<strong>にごり</strong>。発酵の余韻が生きた、繊細で変化に富む酒だ。だから保存も飲み方も、基本は日本酒の生酒に準じて考えるとうまくいく。</p>
        <h2 class="sub-h tight">温度で、酒の<span class="accent">表情</span>が変わる。</h2>
        <p>日本酒には、温度帯ごとに風流な呼び名がある。クラフトサケも基本は同じ。一般に、<strong>冷やすと</strong>酸味がはっきりして香りは控えめになり、きりっとシャープな印象に。<strong>温めると</strong>甘味と旨味、そして香りがふくらみ、口当たりがまろやかになる。同じ一本でも、温度しだいで驚くほど表情が変わる。</p>
      </div>
      <table class="temp-table">
        <thead><tr><th>呼び名</th><th>目安</th><th>表情</th></tr></thead>
        <tbody>
{trows}        </tbody>
      </table>
      <p class="temp-note">※ 温度帯の呼称は日本酒造組合中央会による。温度はおおよその目安です。最適な温度は銘柄ごとに異なるため、各蔵のおすすめがあればそれを優先してください。</p>
      <div class="prose">
        <p>ただし、温めすぎるとせっかくの香りが飛んでしまうことも。まずは冷やで個性を確かめ、そこから少しずつ温度を上げて、自分の好みの表情を探してみてほしい。</p>
        <p>収録銘柄にも、蔵自身が燗を勧める酒がある。足立農醸の<a href="../brand/adachi-noujo-3.html">MIYOI 燗酒専用酒</a>は、その名のとおり燗のために造られた一本で、公式の推奨温度は「50℃〜」。天郷醸造所の<a href="../brand/amanosato-2.html">在る 寒夜</a>や、でじま芳扇堂の<a href="../brand/dejima-hosendo-7.html">芳扇 友</a>も、冷酒から燗まで幅広い温度で楽しむことを蔵が勧めている。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "STORAGE / 保存")}
      <div class="prose">
        <h2 class="sub-h">生酒・にごりは、<span class="accent">冷蔵</span>が基本。</h2>
        <p>日本酒には、加熱処理（火入れ）を2回・1回・0回と行う段階があり、火入れが少ないほど酵母や酵素が生きていて、味が変わりやすい。クラフトサケに多い<strong>生酒（火入れなし）</strong>や<strong>にごり</strong>は、まさにその変わりやすいタイプ。酒類総合研究所は、生酒や発泡性の清酒を<strong>4℃以下</strong>で、原則として冷蔵庫に保管するよう勧めている。火入れされたものも、品質を保つなら涼しく暗い場所が安心だ。</p>
        <p>大敵は、高温・光・時間。温度が高いと「老香（ひねか）」と呼ばれる劣化した香りが出やすく、紫外線（日光や蛍光灯の光）に当たると「日光臭」という玉ねぎのような匂いがつくことがある（酒類総合研究所）。<strong>冷蔵庫に、立てて、光を遮って</strong>保管するのがいい。</p>
        <p>開栓したあとは風味が変わりやすい。クラフトサケの蔵の多くは、開栓後の日数を決めずに「お早めに」と案内している。栓をしっかり閉めて立てて冷蔵し、早めに飲み切りたい。賞味期限の読み方や、蔵ごとの公式の保存表示は<a href="doburoku-hozon.html">どぶろくの開け方・保存方法・賞味期限</a>にまとめた。</p>
        <div class="callout">
          <div class="callout__label">ボトルの表示を確認</div>
          <p>「要冷蔵」「開栓注意」といった表示は、その酒の個性そのもの。ラベルや蔵の案内に従うのが、いちばんおいしく楽しむ近道です。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("03", "NIGORI / 濁りと澱")}
      <div class="prose">
        <h2 class="sub-h">澱（おり）は、<span class="accent">味のうち</span>。</h2>
        <p>ひと口に「濁った酒」といっても、いくつか種類がある。もろみを搾らずそのまま味わうのが<strong>どぶろく</strong>、粗く漉して米の固形分を多めに残すのが<strong>にごり酒</strong>、搾ったあとの澱をあえて少し残したのが<strong>おりがらみ</strong>。濁りの濃さも、とろみも口当たりも、それぞれに違う。</p>
        <p>瓶の底に沈んだ澱は、二通りに楽しめる。立てたまま上澄みだけを注いで<strong>すっきりと飲み、後から濃い澱を味わう</strong>「分けて飲む」スタイル。もしくは、瓶をゆっくり傾けて<strong>澱を均一に混ぜ、クリーミーな口当たり</strong>を楽しむスタイル。ひと瓶で二度おいしい。</p>
        <h2 class="sub-h tight">活性タイプは、<span class="accent">ゆっくり</span>開ける。</h2>
        <p>火入れをしていない<strong>活性（発泡）にごり</strong>は、瓶の中で炭酸ガスが生きている。勢いよく開けると噴き出すので、手順が大切だ。まず<strong>冷蔵庫でよく冷やし、立てて</strong>落ち着かせる。栓は一気に開けず、<strong>少し開けてはガスを逃がし、また閉める</strong>——これを何度も繰り返す。落ち着くまで時間がかかることもあるので、こぼれてもいい場所で、あせらず、ゆっくりと。</p>
        <div class="callout">
          <div class="callout__label">開け方は商品の案内を優先</div>
          <p>活性タイプは、商品ごとに開栓の注意書きや専用の手順が指定されていることがあります。安全のため、まずはボトルの表示と蔵の案内を最優先にしてください。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("04", "GLASS / 器")}
      <div class="prose">
        <h2 class="sub-h">器で、<span class="accent">香り</span>が立つ。</h2>
        <p>同じ酒でも、注ぐ器で印象が変わる。口の広い<strong>ワイングラス</strong>は、グラスの中で香りがふわりと広がり、フルーティーな果実サケや華やかなホップサケの魅力を引き出す。香りを楽しみたいなら、まずはワイングラスがおすすめだ。</p>
        <p>小ぶりな<strong>おちょこ</strong>は、温度が変わる前に飲み切れるので冷酒や燗に向く。少し深い<strong>ぐい呑み</strong>は、温度や香りの移ろいを味わえる。木の<strong>升</strong>は、木の香りが移って爽やかさが加わる。器を替えるだけで、一本の酒がいくつもの顔を見せてくれる。</p>
        <p>ちなみに、ワイングラスで香りが引き立つのには理由がある。ワインを対象にしたある研究では、グラスの中でアルコールの蒸気がリング状に分布し、中央では刺激が抑えられて香りだけを感じやすくなることが示された。口のすぼまった形が、立ちのぼる香りをやさしくまとめてくれるのだ。</p>
        <p>専用のグラスを一つ持つなら、アデリアの<strong>クラフトサケグラス</strong>がある。日本酒向けに作られた日本製のグラスで、下がふくらみ口がすぼまった形。食洗機にも対応している。形ちがいのシリーズで、香りを引き立てる「はなやか」（約230ml）や、旨味を引き立てる「つややか」（約210ml）などがある。Amazonではこの2つがどちらも1,000円台だ（2026年12月27日確認）。</p>
        <p style="display:flex;flex-wrap:wrap;gap:.6rem"><a class="pick__btn pick__btn--amazon" style="margin-left:0" href="{glass_hana}" target="_blank" rel="nofollow sponsored noopener">「はなやか」をAmazonで見る →</a> <a class="pick__btn pick__btn--amazon" style="margin-left:0" href="{glass_tsuya}" target="_blank" rel="nofollow sponsored noopener">「つややか」をAmazonで見る →</a></p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("05", "STYLE / 割り方とアレンジ")}
      <div class="prose">
        <h2 class="sub-h">ロックも、<span class="accent">ソーダ割り</span>も。</h2>
        <p>クラフトサケは、自由な酒。味のしっかりした銘柄なら、ストレートだけでなくアレンジも楽しい。<strong>ソーダ割り</strong>は、まず<strong>酒1：炭酸1</strong>を基準に、好みで炭酸を増やして軽やかに。よく冷やして、冷えたグラスでつくるのがコツだ。</p>
        <p>度数の高い原酒は<strong>ロック</strong>で、冷やしながらゆっくりと。寒い日には<strong>お湯割り</strong>で、米の甘みをふっくらと。柑橘やミント、ジンジャーを添えれば、カクテルのようにも遊べる。低アルコールのタイプは、お酒に飲み慣れていない人の入り口にもなる。</p>
        <p>もっとも、どんな飲み方が合うかは、銘柄ごとに蔵がおすすめを示していることも多い。収録銘柄では、<a href="../brand/dejima-hosendo-4.html">芳扇 雷雲</a>が「冷酒・ロック・ソーダ割り・燗酒」、ハッピー太郎醸造所の<a href="../brand/happy-taro-12.html">やまのかみさん 大原の赤紫蘇</a>が「ロック・ソーダ割りも可」、ぷくぷく醸造の<a href="../brand/pukupuku-2.html">KiKiKi Hopped Sour</a>が「キンキンに冷やして。ロックも可」と、蔵自身がアレンジを勧めている。割って楽しんでほしい酒、そのまま味わってほしい酒——迷ったら、<strong>蔵の推奨に従う</strong>のがいちばんだ。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("06", "PAIRING / 料理と合わせる")}
      <div class="prose">
        <h2 class="sub-h">料理と、<span class="accent">響き合わせる</span>。</h2>
        <p>ペアリングの基本は、<strong>味の強さを合わせる</strong>こと。軽やかな酒には淡白な料理、濃厚な酒にはしっかりした味つけ。香りや酸味の方向性を料理と揃えると、互いに引き立て合う。脂の多い料理には、酸でさっぱり流すか、旨味で受け止めるか——その選び方も楽しい。下は、ジャンル別の相性の目安。あくまで出発点として、自由に組み合わせてみてほしい。</p>
      </div>
      {pair_html}
      <div class="prose">
        <p>こうしたジャンルは、saketto の<a href="../genre/">ジャンル</a>や<a href="../subingredients/">副原料</a>の軸から探せる。今夜の食卓に合わせて、一本を選んでみてほしい。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("07", "SEASON / 季節で楽しむ")}
      <div class="prose">
        <h2 class="sub-h">一年を、<span class="accent">四つの顔</span>で。</h2>
        <p>クラフトサケは季節限定の銘柄が多い（その理由は<a href="doko-de-kaeru.html">どこで買える？</a>で扱っている）。ここで見たいのは、季節ごとにどう<strong>飲む</strong>かだ。</p>
        <p><strong>春</strong>は苺や柑橘を使った果実サケが並ぶ時期。搾りたての生酒も出まわる。よく冷やして、ワイングラスで香りごと楽しみたい。<strong>夏</strong>は炭酸の効いた活性タイプやホップサケの季節。キンと冷やしてソーダで割れば、ビールのような感覚で飲める。低アルコールのタイプも夏向きだ。</p>
        <p><strong>秋</strong>は新米の季節。その年に穫れた米で仕込んだ酒が出はじめ、ひやおろしのように少し落ち着いた味わいが楽しめる。ぶどうや梨を使った果実サケもこの時期だ。<strong>冬</strong>は燗が似合う。蔵が燗をすすめているどぶろくなら、ぬるめに温めて甘みを楽しめる。<a href="zenkoji.html">全麹酒</a>のような濃密なタイプは体を温める一杯になる。柑橘の季節でもあるので、八朔やレモンを使った銘柄も出てくる。</p>
        <p><strong>同じ蔵の酒を季節ごとに追う</strong>のは、クラフトサケならではの楽しみ方だ。造り手が何を考え、どこへ向かっているのかが、一年の流れのなかに見えてくる。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("08", "LEFTOVER / 飲み切れなかったら")}
      <div class="prose">
        <h2 class="sub-h">残った酒は、<span class="accent">育てる</span>。</h2>
        <p>四合瓶（720ml）を一度で飲み切るのは、なかなか難しい。だがクラフトサケの場合、<strong>残すことが必ずしもマイナスではない</strong>。とくに生タイプは、日が経つにつれて味が動いていく。</p>
        <p>保管の基本は前の節のとおりだが、飲み残しでとくに効くのは<strong>栓をしっかり閉めて、立てたまま冷蔵庫へ</strong>という一点だ。横に寝かせると、キャップの内側から風味が抜けやすくなる。</p>
        <p>おもしろいのは<strong>味の変化</strong>だ。開けた直後はガスが強く尖って感じられた酒が、二日目には落ち着いて甘みが出てくる。三日目には酸が前に出る——そんなふうに表情が変わっていく。<strong>「変わってしまった」ではなく「変わっていく」と捉える</strong>と、一本を数日かけて飲む楽しみが生まれる。</p>
        <p>それでも余ってしまったら、料理に使う手もある。米と麹の甘みは、煮物やドレッシング、肉を漬け込む下ごしらえによく合う。加熱してもアルコールが残ることはあるので、飲めない人や子どもには出さないこと。<strong>捨てるくらいなら、台所へ</strong>。もともと米からできた調味料のような存在なのだから、相性が悪いはずがない。</p>
        <p>もうひとつ、<strong>凍らせる</strong>という手もある。度数が低めのものなら、製氷皿に注いで凍らせておけば、次に同じ酒を飲むときの氷になる。溶けても薄まらないので、ロックで飲むときに重宝する。シャーベット状にしてデザート代わりにするのも、度数の低いにごりタイプなら楽しい。<strong>一本を最後まで使い切る工夫は、そのまま楽しみ方の幅になる</strong>。</p>
        <p>ただし、どの方法にも共通する前提がひとつ。<strong>その酒がいま「おいしい」かどうかは、自分の舌で確かめる</strong>ということだ。目安の日数を過ぎていても良い状態のこともあれば、その逆もある。香りに違和感があれば無理をしない——それだけ守れば、あとは自由に楽しんでいい。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("09", "MAKER'S NOTE / 造り手の推奨に従う")}
      <div class="prose">
        <h2 class="sub-h">迷ったら、<span class="accent">蔵の言葉</span>を読む。</h2>
        <p>ここまで温度や器の話をしてきたが、じつはもっと確実な指針がある。<strong>造り手自身が示している飲み方</strong>だ。saketto が収録する銘柄のうち、<strong>50件で蔵の推奨する温度帯が公開されている</strong>。</p>
        <p>並べてみると、いちばん多いのは<strong>「冷やして」</strong>。生酒や果実を使った銘柄が多いクラフトサケでは、これが基本になる。だが注目したいのは、<strong>「冷酒から燗まで」「常温15度から42度のお燗酒まで」「ひやからぬる燗」</strong>といった、<strong>幅で示す蔵が少なくない</strong>ことだ。</p>
        <p>幅で示すというのは、<strong>どこで飲んでも成立するように設計している</strong>という宣言でもある。温度を変えて何度も表情を確かめてほしい——そういう意図が読み取れる。逆に「50〜60度」と狭く指定する銘柄もあり、これは燗酒専用として設計された一本だ。ここを外すと、造り手が意図した味に届かない。</p>
        <p>ラベルや商品ページに書かれた一行は、<strong>その酒を誰よりも知っている人が残した最短の攻略法</strong>である。ネットで見つけた一般論より、まずそちらを試したい。saketto の各銘柄ページにも、公式で確認できた推奨温度を掲載している。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("10", "FAQ / よくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">グラスは<span class="accent">何を</span>使えばいいですか？</h2>
        <p>迷ったらワイングラスです。口が広く上がすぼまった形は香りをまとめてくれるので、果実サケやホップサケの華やかさがよく出ます。冷酒や燗を少しずつ飲むならおちょこ、温度の移ろいまで味わうならぐい呑み——器を替えるだけで同じ酒が違う顔を見せます。詳しくは本文の「器」の節をご覧ください。</p>
        <h2 class="sub-h tight">どぶろくを<span class="accent">温めても</span>いいですか？</h2>
        <p>銘柄によります。40〜60度ほどの燗をすすめる蔵がある一方で、発泡する生のどぶろくには、温めるのを避けるよう案内している蔵もあります。瓶の表示や蔵の案内で燗をすすめているものを、ぬるめ（40度前後）から試すのがおすすめです。温める手順や、蔵ごとのすすめ方は<a href="doburoku-nomikata.html">どぶろくの飲み方</a>にまとめています。</p>
        <h2 class="sub-h tight">開けたら<span class="accent">吹き出して</span>しまいました。</h2>
        <p>瓶内で発酵が続く活性タイプによくあることです。次回は<strong>しっかり冷やし、瓶を立てたまま、栓を少し開けてはガスを逃がす</strong>のを数回くり返してください。シンクの上で、ボウルにグラスを置いて開けると安心です。振ってしまった場合は、半日ほど冷蔵庫で落ち着かせてから開けます。</p>
        <h2 class="sub-h tight">お酒が<span class="accent">強くない</span>のですが、楽しめますか？</h2>
        <p>低アルコールに設計された銘柄や、ソーダで割って飲めるタイプがあります。度数5〜8度ほどのものはビールに近い感覚で飲めます。無理のない量で、水（和らぎ水）を挟みながらお楽しみください。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("11", "ENJOY WELL / 心地よく楽しむ")}
      <div class="prose">
        <h2 class="sub-h">水を飲みながら、<span class="accent">自分のペース</span>で。</h2>
        <p>おいしいお酒ほど、つい杯が進んでしまう。合間に飲む水「<strong>和らぎ水（やわらぎみず）</strong>」を用意しておくと、酔いがゆるやかになり、口の中もリフレッシュされて、次の一杯と料理がいっそう鮮やかに感じられる。お酒と同じくらいの量の水を飲むのを、目安に。</p>
        <p>厚生労働省は、節度ある適度な飲酒の目安を「1日あたり純アルコールで約20グラム程度」としている。日本酒なら、おおよそ1合（180ml）にあたる量だ（あくまで一般的な目安で、お酒の強さには個人差がある）。自分のペースを大切に、休む日もつくりながら、この自由な酒と長く付き合っていきたい。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　お酒を飲んだら運転はできません（飲酒運転は法律で禁止されています）。妊娠中・授乳期の飲酒は、おなかの赤ちゃんに影響することがあります。適量を守り、自分のペースで楽しんでください。</p>
        </div>
        <div class="readmore">
          <a href="craftsake-towa.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">そもそもクラフトサケとは？</div>
          </a>
          <a href="index.html">
            <div class="readmore__k">INDEX</div>
            <div class="readmore__t">読みもの一覧へ</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("クラフトサケの飲み方・楽しみ方",
                     "クラフトサケをもっとおいしく。温度帯による味の変化、生酒・にごりの保存、活性タイプの開け方、ワイングラスやソーダ割りといったスタイル、料理とのペアリング、和らぎ水まで、自由な酒の楽しみ方を解説します。",
                     "/guide/nomikata.html", "article")
    html += masthead(article_masthead_label("nomikata"), "A Field Guide")
    html += article_crumbs("nomikata")
    html += hero(
        article_eyebrow("nomikata"),
        'クラフトサケの<span class="accent">飲み方</span>。<br>自由だから、おいしい。',
        "冷やでも燗でも、グラスでもソーダ割りでも。温度・保存・濁りの扱い・器・ペアリングのちょっとしたコツで、クラフトサケはもっと豊かに楽しめます。")
    html += body
    html += footer()
    return html


# ────────────── 記事③：おすすめ12選（編集部セレクト） ──────────────

# 編集部セレクト。番号は人気・売上順ではなく、タイプ別に並べた見取り図。
# スペックは BRANDS[slug][idx] から直接引くため転記ミス（＝嘘）が出ない。
# コメントの事実部分（蔵の哲学・特徴・製法・受賞）は breweries_master / breweries_brands /
# awards の確認済みデータに基づく。味の表現・「こんな人に」は編集部の評価。
GROUP_INTROS = {
    "はじめの一本に":
        "クラフトサケが初めてなら、まずは“代表格”から。ジャンルを切り拓いた蔵の看板銘柄は、奇をてらわずに「日本酒とは違う」と一口でわかる。アルコール度数も穏やかなものが多く、入門にいちばん向いている。",
    "ホップサケ — ビール好きに":
        "ビールの香りづけに使うホップを、米の酒に効かせた一群。柑橘や白い花を思わせる華やかなアロマとほろ苦さが特徴で、クラフトビール好きが「サケ」へ踏み出す入り口になりやすい。よく冷やして、できれば香りの立つグラスで。",
    "果実サケ — 華やかに":
        "果実を絡めて醸す、華やかなグループ。甘酸っぱく香り高い味わいは、ワインやナチュールが好きな人と相性がいい。食前酒として、あるいは軽い前菜と合わせて楽しみたい。",
    "古典どぶろく・純米 — 米の旨み":
        "副原料を使わず、米と米麹だけで醸す原点の酒。とろりと濃い米の旨みと、製法ごとに表情を変える酸が魅力だ。味噌や漬物などの発酵食品、和の食卓と深く響き合う、滋味のある一群。",
    "通好み・受賞蔵・特別な一本":
        "もう何本か飲んだ人へ。受賞した蔵の酒や、木桶仕込み・長期発酵といった手間のかかる造りから、特別な一本を選んだ。自分へのご褒美にも、贈り物にも。",
}

OSUSUME_PICKS = [
    ("はじめの一本に", "FIRST BOTTLE", "ine-to-agave", 0,
     "クラフトサケというジャンルそのものを切り拓いた、秋田・男鹿の稲とアガベ醸造所。その代名詞がこのCRAFTシリーズだ。テキーラの原料として知られるアガベのシロップを副原料に用い、白ブドウや白桃を思わせる柔らかな香りをまとう。全量を無肥料・無農薬の自然栽培米で仕込み、精米歩合は90%に統一——米をあえて削りすぎず、その個性をふくよかな旨みとして残す思想が貫かれている。「日本酒ともワインとも違う」第一印象を確かめる、まさに最初の一本。"),
    ("はじめの一本に", "FIRST BOTTLE", "haccoba", 0,
     "「自由を、醸そう。」を体現する先駆者、福島・小高のhaccoba。看板の“はなうたホップス”は、東北に伝わる幻のどぶろく製法「花酛（はなもと）」に、クラフトビールのドライホッピングを掛け合わせた一本だ。ホップ由来の華やかな香りと、米のやさしい甘みが軽やかに溶け合う。アルコールはロットにより11〜13%と程よく、するすると飲めてしまう親しみやすさ。クラフトサケの“はじまりの味”を知るなら、外せない蔵の代表作。"),
    ("はじめの一本に", "FIRST BOTTLE", "konohanano", 0,
     "浅草でどぶろくを醸す木花之醸造所の看板が、この“ハナグモリ”。本格純米のにごりに、瓶の中で生まれたシュワッとした微発泡が心地よく弾ける。米だけで仕込むやさしい甘酸っぱさは、にごり酒が初めての人にもすっと入っていく。バーを併設し、若い蔵人の“新しい修行の場”としても知られる蔵の顔。価格も手に取りやすく、微発泡のにごりから始めたい人にうってつけだ。"),
    ("ホップサケ — ビール好きに", "HOP SAKE", "lagoon", 0,
     "新潟・福島潟のほとりで、極小規模と持続可能性にこだわって醸すLAGOON BREWERY。ブランド名は「翔空（しょうくう）」。この“HOP SAKE ほっぺ”は、ホップ品種シトラ由来の柑橘香と、米の旨みが同居する爽快な一本だ。果実からトマト＋バジルまで副原料の幅が驚くほど広い蔵だが、その分かりやすい入り口がこのホップサケ。クラフトビール党が「サケ」に踏み出す、最初の一杯にちょうどいい。"),
    ("ホップサケ — ビール好きに", "HOP SAKE", "librom", 4,
     "「自由な醸造にロマンを」を掲げる福岡・LIBROM（社名はLIBERTA〔自由〕＋ROMANZO〔ロマン〕）。バーを併設する醸造所が放つこの一本は、ホップ品種“Hallertau Blanc”をはっきり打ち出した香り重視の設計だ。白ワインを思わせる華やかなアロマで、「米の酒」という先入観がやわらかくほどけていく。九州の素材で自由に遊ぶ蔵の個性が、香りに素直に表れている。"),
    ("果実サケ — 華やかに", "FRUIT SAKE", "librom", 3,
     "福岡が誇るブランドいちご「あまおう」を絡めた、LIBROMの果実サケ。いちごの甘酸っぱさと香りがそのまま立ち上がり、グラスの中まで華やかだ。日本酒が得意でない人や、ふだんワインを好む人への一本としても喜ばれる。地元・福岡の果実を主役に据えるところに、九州の蔵らしい土地への眼差しがある。記念日や手土産にも映える、贈って嬉しい一本。"),
    ("果実サケ — 華やかに", "FRUIT SAKE", "lagoon", 2,
     "新潟のブランド洋梨「ル・レクチェ」を使った、LAGOONの季節銘柄。洋梨のみずみずしく、とろりとした香りと、純米の旨みが静かに重なり合う。槽（ふね）でやさしく搾った生酒で、フレッシュさそのものが身上だ。地域の旬の果実を映すこの蔵らしく、季節限定で巡ってくる——見かけたら逃したくない、出会いの一本。"),
    ("古典どぶろく・純米 — 米の旨み", "DOBUROKU", "happy-taro", 0,
     "滋賀・長浜の糀屋（発酵食品店）が営む、ハッピー太郎醸造所の定番どぶろく。完熟糀ならではの旨みを生かし、伊吹山の伏流水で醸す。米だけの濃い旨みとやさしい甘みは、味噌や漬物などの発酵食品、和の食卓にぴたりと寄り添う。「醗酵でつなぐ、しあわせ」を掲げる発酵のプロが造る、毎日に寄り添う一本。480mlで手頃な価格も、普段づかいに嬉しい。"),
    ("古典どぶろく・純米 — 米の旨み", "DOBUROKU", "nondo", 5,
     "岩手・遠野で、自然栽培米「遠野1号」を醸すnondo。この一本は、室町期に生まれた古い酒母づくり「水もと」で、酵母も加えずに仕込んだ生のどぶろくだ。乳酸由来のきれいな酸が、米の濃い旨みをきりりと引き締める。四代目が長年取り組んできた遠野の風土の酒で、要冷蔵で味わう生きた発酵の余韻は格別。古典製法の奥行きを知りたい人に。"),
    ("通好み・受賞蔵・特別な一本", "CONNOISSEUR", "pukupuku", 4,
     "haccobaで醸造責任者を務めた造り手が独立して立ち上げた、福島・小高のぷくぷく醸造。全量“酵母無添加”の自然発酵に、ビールの技法を掛け合わせる蔵だ。この“#ODAKA”は、蔵に棲みつく蔵付き酵母を使い、木桶で醸したどぶろく。ICC SAKE AWARD（2025年京都大会）で蔵が優勝したとき、決勝で出したのがこの酒。発酵そのものの力強さを味わえる、通好みの一杯。"),
    ("通好み・受賞蔵・特別な一本", "CONNOISSEUR", "nondo", 0,
     "nondoの上級シリーズ「権化（ごんげ）」。水もと × 木桶 × 150日を超える長期発酵という、手間を惜しまない造りで生まれる。米糠まで活かし、柑橘を思わせる香りと軽やかな甘みをまとった、複雑で奥行きのある味わい。一本一本に蔵の思想が宿る、特別な酒だ。じっくり時間をかけて向き合いたい、贈り物にもふさわしい一本。"),
    ("通好み・受賞蔵・特別な一本", "CONNOISSEUR", "adachi-noujo", 3,
     "大阪・高槻の富田団地の中、8坪の「団地酒蔵」で足立農醸が醸す、燗酒専用のクラフトサケ。鰹節と昆布でとった出汁を醪に仕込み、酒そのものの旨味を深めたと蔵は説明する。15度で、公式の推奨温度は「50℃〜」。冷やして飲むことの多いクラフトサケで、あえて燗のために造られた一本を確かめたい人に。"),
]


def _osusume_spec(b):
    parts = []
    parts.append(f"度数 <b>{b['abv']}%</b>" if b.get("abv") is not None else "度数 <b>非公開</b>")
    parts.append(f"容量 <b>{b['volume_ml']}ml</b>" if b.get("volume_ml") else "容量 <b>—</b>")
    parts.append(f"参考価格 <b>¥{b['price']:,}</b>" if b.get("price") else "価格 <b>公式非開示</b>")
    return " ／ ".join(parts)


def _osusume_tags(b):
    subs = b.get("sub_ingredients") or []
    if not subs:
        return '<span class="pick__tag">副原料 非開示</span>'
    return "".join(f'<span class="pick__tag">{s}</span>' for s in subs)


# おすすめ・ギフトの銘柄カードに添えるボトル画像の注記（ページに1回）
PICK_IMGNOTE = ('    <p class="pick-imgnote">ボトルの画像は、商品写真をもとに作り直したイメージです'
                '（線画は画像の無い銘柄）。</p>\n')


def _pick_buttons(slug, idx, name):
    """おすすめ・ギフトのカードのボタン。モール（楽天・Yahoo!・Amazon）があればそれだけ。
    無ければ公式ショップの商品ページ、それも無ければ蔵の公式サイト（売り切れ・掲載終了の銘柄には出さない）。
    返り値: (html, Yahoo!のボタンを出したか)"""
    from moshimo_link import resolve_yahoo
    rk = resolve_rakuten(slug, idx, name) if RAKUTEN_ENABLED else None
    yh = resolve_yahoo(slug, idx, name)
    az = resolve_amazon(slug, idx, name) if AMAZON_ENABLED else None
    malls = [(rk, "楽天市場で探す"), (yh, "Yahoo!で探す"), (az, "Amazonで探す")]
    btns = [f'<a class="pick__btn{{CLS}}" href="{u}" target="_blank" rel="nofollow sponsored noopener">{t} →</a>' for u, t in malls if u]
    if btns:
        out = "".join(x.replace("{CLS}", "" if i == 0 else " pick__btn--line") for i, x in enumerate(btns))
        return out + '<span class="pick__pr">PR</span>', bool(yh)
    data = json.loads((Path(__file__).parent / "brand_data" / f"{slug}.json").read_text(encoding="utf-8"))["brands"]
    d = list(data.values())[idx]
    if d.get("sold_out_text"):
        return "", False
    url, label = (d["shop_url"], "公式ショップの商品ページへ") if d.get("shop_url") else (by_slug(slug).get("official_url"), "蔵の公式サイトで探す")
    return (f'<a class="pick__btn pick__btn--line" href="{url}" target="_blank" rel="noopener">{label} →</a>' if url else ""), False


def build_osusume():
    from moshimo_link import yahoo_impression_tag
    any_yahoo = False
    cards = PICK_IMGNOTE
    cur_group = None
    for i, (group, group_en, slug, idx, comment) in enumerate(OSUSUME_PICKS, start=1):
        if group != cur_group:
            cur_group = group
            cards += f'    <div class="pick-group">{group}<span class="en">{group_en}</span></div>\n'
            cards += f'    <p class="cat-lead" style="max-width:820px;">{GROUP_INTROS[group]}</p>\n'
        kura = by_slug(slug)
        b = BRANDS[slug][idx]
        btn, _yh = _pick_buttons(slug, idx, b["name"])
        any_yahoo = any_yahoo or _yh
        cards += f"""    <div class="pick">
      <div class="pick__no">{i:02d}</div>
      <div class="pick__body">
        <div class="pick__head">
          <span class="pick__kura"><a href="../brewery/{slug}.html">{kura['name']}</a>　{kura['prefecture']}</span>
          <span class="pick__name">{b['name']}</span>
        </div>
        <div class="pick__tags">{_osusume_tags(b)}</div>
        <div class="pick__spec">{_osusume_spec(b)}</div>
        <p class="pick__note">{comment}</p>
        <div class="pick__links">
          <a class="pick__detail" href="../brand/{slug}-{idx}.html">銘柄の詳細を見る →</a>
          {btn}
        </div>
      </div>
      <a class="pick__fig" href="../brand/{slug}-{idx}.html" tabindex="-1" aria-hidden="true">{thumb_tag(slug, idx, cls="pick__thumb")}</a>
    </div>
"""

    # スペック比較表
    rows = ""
    for i, (group, group_en, slug, idx, comment) in enumerate(OSUSUME_PICKS, start=1):
        kura = by_slug(slug)
        b = BRANDS[slug][idx]
        subs = b.get("sub_ingredients") or []
        typ = subs[0] if subs else "—"
        abv = f"{b['abv']}%" if b.get("abv") is not None else "—"
        vol = f"{b['volume_ml']}ml" if b.get("volume_ml") else "—"
        price = f"¥{b['price']:,}" if b.get("price") else "—"
        rows += (f'<tr><td class="nm"><a href="../brand/{slug}-{idx}.html">{b["name"]}</a></td>'
                 f'<td>{kura["name"]}</td><td>{typ}</td><td>{abv}</td><td>{vol}</td>'
                 f'<td class="p">{price}</td></tr>\n')

    # 「好きなお酒から逆算する」選び方の早見表
    choose_grid = term_grid([
        ("ビール・クラフトビールが好き", "HOP", "ホップサケから。柑橘や白い花のような華やかな香りと、心地よいほろ苦さ。〈はなうたホップス／翔空 HOP SAKE ほっぺ〉"),
        ("ワイン・ナチュールが好き", "FRUIT", "果実サケや、酸の効いた一本へ。甘酸っぱく華やかで、食前にも。〈あまおうのおさけ／翔空 酔いどれ洋梨／KOYOI〉"),
        ("日本酒の旨みが好き", "DOBUROKU", "米だけで醸す古典どぶろく・純米へ。とろりと濃い旨みと、製法ごとの酸。〈ハッピーどぶろく／とおの どぶろく〉"),
        ("お酒が強くない・初めて", "LIGHT", "度数が穏やかで、微発泡のにごりから。口当たりがやさしい。〈ハナグモリ〉。低アルコールの銘柄も多い。"),
        ("贈り物・特別な日に", "GIFT", "受賞した蔵の酒や、木桶・長期発酵の上級銘柄を。物語のある一本は記憶に残る。〈#ODAKA（ICC優勝蔵の決勝出品酒）／権化〉"),
        ("とにかく自由に開拓したい", "EXPLORE", "saketto の4軸（副原料・蔵・地域・ジャンル）から横断検索。気になった入り口から辿るのがいちばん。"),
    ])

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "EDITORS' PICKS / 選び方の地図")}
      <div class="prose">
        <p class="lead">クラフトサケは、<span class="accent">自由</span>な酒。ホップ、果実、ハーブ、米だけの濃いどぶろく——幅が広いぶん、最初の一本に迷う。そこで saketto 編集部が、収録する{S['breweries']}の蔵・{S['brands']}の銘柄から、<span class="accent">タイプ別に12本</span>を選びました。</p>
        <p>「日本酒は知っているけれど、クラフトサケは初めて」という人も、「もう何本か飲んだから、次の一本を」という人も。下のグループを入り口に、自分に合いそうな一本を見つけてください。各銘柄のスペックは、saketto が一次ソース（各蔵の公式情報）で確認したものです。</p>
        <div class="callout">
          <div class="callout__label">この12選について</div>
          <p>このリストは、収録銘柄の中から「タイプの代表性・はじめての入りやすさ・話題性・入手のしやすさ」を目安に編集部が選んだものです。<strong>番号は人気や売上の順位ではなく</strong>、タイプ別に読みやすく並べた見取り図です。価格・度数などは2026年12月までに確認した値（発売時の価格を含みます）で、ロットや時期によって変わります。最新の価格・在庫は各リンク先でご確認ください。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "THE 12 / 12本")}
      <div class="prose">
        <p>気になった一本は、銘柄ページから味わいの詳細や蔵の物語を辿れます。購入ボタンは、その銘柄の取扱いを実際に確認できたモールにだけ表示し、モールに無い銘柄は蔵の公式ショップか公式サイトへつないでいます。売り切れや掲載終了の銘柄には、ボタンを出していません（在庫・価格は時期により変動します）。</p>
      </div>
{cards}    </section>
{divider()}
    <section class="section">
{section_meta("03", "COMPARISON / スペック比較")}
      <div class="prose">
        <h2 class="sub-h">12本を、<span class="accent">ひと目</span>で。</h2>
        <p>度数・容量・参考価格を一覧で。「—」は公式に非開示、またはロットで変動するものです。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp">
          <thead><tr><th>銘柄</th><th>蔵</th><th>タイプ</th><th>度数</th><th>容量</th><th>参考価格</th></tr></thead>
          <tbody>
{rows}          </tbody>
        </table>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("04", "HOW TO CHOOSE / 選び方")}
      <div class="prose">
        <h2 class="sub-h">迷ったら、<span class="accent">好きなお酒</span>から逆算する。</h2>
        <p>クラフトサケ選びに正解はありません。でも、迷ったときの目安はあります。いちばん簡単なのは、<strong>ふだん好きなお酒</strong>から逆算すること。下の早見表を入り口に、自分に近いタイプから試してみてください。</p>
      </div>
      {choose_grid}
      <div class="prose">
        <p>もうひとつ知っておきたいのが、クラフトサケは<strong>少量生産・限定流通</strong>のものが多いということ。同じ銘柄でも<strong>仕込み（ロット）ごとに度数や味わいが少しずつ変わる</strong>のも、この酒ならではの面白さです。だからこそ「定番の一本」を決めるより、<strong>巡り合った一本を、その時々で楽しむ</strong>のがいちばん。気になる銘柄は、見かけたときが買いどきです。</p>
        <p>もっと自由に探したいときは、saketto の4つの軸が役立ちます。香りの素材から辿る<a href="../subingredients/">副原料</a>、造りや個性で選ぶ<a href="../genre/">ジャンル</a>、旅するように探す<a href="../region/">地域</a>、お得に試す<a href="../furusato/">ふるさと納税</a>。</p>
        <div class="pill-links">
          <a href="../subingredients/">副原料から<span class="arr">→</span></a>
          <a href="../genre/">ジャンルから<span class="arr">→</span></a>
          <a href="../region/">地域から<span class="arr">→</span></a>
          <a href="../furusato/">ふるさと納税から<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("05", "FIRST BOTTLE / はじめの一本の選び方")}
      <div class="prose">
        <h2 class="sub-h">最初の一本は、<span class="accent">失敗しない</span>ように。</h2>
        <p>12本を眺めても決めきれない——そんなときのために、もう少し実際的な指針を置いておきます。<strong>はじめの一本は「冒険しない」のがコツ</strong>です。クラフトサケの幅広さは魅力ですが、いきなり尖った一本に当たると「自分には合わない酒」という印象で終わってしまいます。</p>
        <p>おすすめの入り方は<strong>ホップサケか、果実サケ</strong>。どちらも普段ビールやワイン、チューハイを飲む人にとって、味の想像がつきやすいカテゴリです。ホップサケなら柑橘やハーブを思わせる香り、果実サケなら素材そのものの甘みと酸——<strong>飲む前に味が予想できることが、最初の一本ではとても大事</strong>です。</p>
        <p>容量は<strong>500mlか、それ以下</strong>を選ぶと気楽です。四合瓶（720ml）は飲み切るのに数日かかるので、まずは小さいサイズで数種類を試すほうが、自分の好みの方向をつかみやすくなります。</p>
        <p>そしてもう一つ。<strong>火入れしてある（要冷蔵でない）銘柄</strong>から入ると、保管や配送で気を使う場面が減ります。生酒は確かにおいしいのですが、クール便の受け取りや開栓後の管理という手間がついてきます。慣れてから進むので十分です。</p>
        <div class="callout">
          <div class="callout__label">2本目からの広げ方</div>
          <p>1本目が気に入ったら、<strong>同じ蔵の別銘柄</strong>へ進むのがおすすめです。造り手の考え方が一貫しているので、好みに当たる確率が高くなります。逆に「違う方向を試したい」なら、<strong>同じ副原料で別の蔵</strong>へ。同じホップでも蔵によって解釈がまるで違うことに驚くはずです。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("06", "BEYOND THE 12 / 12本の、その先へ")}
      <div class="prose">
        <h2 class="sub-h">選ばれなかった<span class="accent">{S['brands'] - 12}本</span>のほうへ。</h2>
        <p>ここで挙げた12本は、あくまで入り口です。saketto が収録している銘柄は<strong>{S['brands']}にのぼります</strong>。編集部が12本に絞った時点で、その大半は選から漏れているわけですが、それは「劣る」という意味ではまったくありません。<strong>入手しやすさや、はじめての人にとっての分かりやすさを優先した結果</strong>にすぎません。</p>
        <p>むしろ面白いのは、選ばれなかったほうにあります。年に一度しか仕込まれない酒、蔵の店舗でしか出さない酒、地震で被災した蔵と共同で醸した酒、地元の農家や農園と組んで生まれた酒——<strong>数字に表れない背景を持つ銘柄が、まだいくつも眠っています</strong>。</p>
        <p>そうした一本にたどり着くには、リストを追うより<strong>軸で掘る</strong>ほうが早い。ホップが好きだと分かったなら副原料の軸から、造りの物語に惹かれるならジャンルの軸から、旅の予定に合わせるなら地域の軸から。<strong>12本はあくまで地図の入り口で、その先の道はご自身で選んでほしい</strong>——それが saketto の考える楽しみ方です。</p>
        <div class="pill-links">
          <a href="../subingredients/">副原料から掘る<span class="arr">→</span></a>
          <a href="../genre/">ジャンルから掘る<span class="arr">→</span></a>
          <a href="../brewery/">{S['breweries']}の蔵を見る<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("07", "AWARDED / 外から評価された一本")}
      <div class="prose">
        <h2 class="sub-h">好みの前に、<span class="accent">実績</span>で選ぶ。</h2>
        <p>「編集部が選んだ」と言われても、どこまで信用していいか分からない——そう感じる方には、<strong>第三者の評価という物差し</strong>があります。クラフトサケにも、審査を経て評価された蔵と酒があります。</p>
        <p>クラフトサケ専門の賞としては、2026年に始まった<strong>WORLD CRAFT SAKE AWARD</strong>があります。第1回の総合グランプリは<a href="../brewery/ine-to-agave.html">稲とアガベ</a>の「ASIAN WISDOM SAKE」、どぶろく部門の優勝は<a href="../brewery/pukupuku.html">ぷくぷく醸造</a>の「ぷくぷくホップ VaVaVa -DDH Doburoku-」でした（<a href="craftsake-award.html">結果と決勝6銘柄の解説</a>）。</p>
        <p>酒の種類を問わない勝ち抜き戦が<strong>ICC SAKE AWARD</strong>です。順位は<strong>蔵（酒造）に贈られ</strong>、試合ごとに酒を替えて出します。2023年京都大会の初代優勝は稲とアガベ（決勝で出したのは「稲とアガベ OGAラベル」）、2025年京都大会の優勝はぷくぷく醸造（決勝は木桶どぶろく「#ODAKA」）。準優勝には<a href="../brewery/happy-taro.html">ハッピー太郎醸造所</a>（2024年京都）、<a href="../brewery/haccoba.html">haccoba</a>（2025年福岡）、<a href="../brewery/linne.html">LINNÉ</a>（2025年京都）が入っています。稲とアガベとぷくぷく醸造は別の大会でも勝ち上がっており、<strong>くり返し評価されている蔵</strong>と言えます。</p>
        <p>ほかにも、長崎の<a href="../brewery/dejima-hosendo.html">でじま芳扇堂</a>「<a href="../brand/dejima-hosendo-2.html">芳扇 吟雲</a>」が2025年のTokyo酒チャレンジで金賞を受賞。九州で初めて作付け・収穫された美山錦を100%使ったどぶろくです。<a href="../brewery/haccoba.html">haccoba</a>は2025年、日本パッケージデザイン大賞の銀賞（酒類カテゴリ）を「水を編む」シリーズで受賞しました。<strong>味だけでなく、瓶に立つ姿まで評価されている</strong>という点で、贈りものを探す方には見逃せない一本です。</p>
        <p>視点を海外に移すと、評価はさらに鮮明です。岩手・遠野の<a href="../brewery/nondo.html">nondo</a>は、世界ベストレストラン2024年1位に選ばれたバルセロナの「Disfrutar」と、スペインの旧3つ星「Mugaritz」で提供されました。<strong>世界最高峰の料理人が、日本のどぶろくを自分たちの皿に合わせている</strong>——これ以上の評価はそうありません。</p>
        <div class="callout">
          <div class="callout__label">賞との付き合い方</div>
          <p>受賞歴は選ぶときの手がかりになりますが、<strong>賞を取っていない銘柄が劣るわけではありません</strong>。少量生産で出品自体をしない蔵も多く、コンテストに出る・出ないは造り手の方針です。迷ったときの入り口として使うのが、いちばん健全な向き合い方だと思います。</p>
        </div>
        <div class="pill-links">
          <a href="../awards/">受賞から探す<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("08", "BY SCENE / 場面で使い分ける")}
      <div class="prose">
        <h2 class="sub-h">誰と飲むかで、<span class="accent">正解は変わる</span>。</h2>
        <p>同じ12本でも、飲む場面によって向き不向きがあります。味の好みとは別の軸で、実際に選ぶときの目安をまとめておきます。</p>
        <p><strong>ひとりで、じっくり</strong>味わうなら、濃度の高いタイプが向きます。<a href="zenkoji.html">全麹酒</a>や熟成させた銘柄は、少量をゆっくり飲むほど表情が変わっていきます。500ml以下の小さめの瓶を選べば、数日かけて変化を追えます。</p>
        <p><strong>誰かと分けあう</strong>なら、四合瓶（720ml）でホップサケや果実サケを。香りが華やかな銘柄は、開けた瞬間に場の空気が変わります。飲み慣れていない人がいるときは、度数が低めのものやソーダで割れるタイプを選ぶと、全員が楽しめます。</p>
        <p><strong>食事に合わせる</strong>なら、酸のしっかりしたタイプが便利です。白麹由来の酸は料理の脂を切ってくれるので、和食に限らず洋食や中華にも寄り添います。逆に甘みの強い銘柄は、食中よりも食前・食後に単体で楽しむほうが持ち味が出ます。</p>
        <p><strong>贈りものにする</strong>なら、味の良さと同じくらい「話せる背景があるか」が効きます。被災した蔵との共同醸造、地元の農家と組んだ副原料、途絶えかけた製法の復活——<strong>一本の後ろにある物語は、そのまま贈る言葉になります</strong>。選び方は<a href="gift.html">ギフトガイド</a>で詳しく扱っています。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("09", "KEEP / 届いてからのこと")}
      <div class="prose">
        <h2 class="sub-h">買ったあとが、<span class="accent">半分</span>。</h2>
        <p>せっかく選んだ一本も、扱いを誤ると本来の味に届きません。とくにクラフトサケは生タイプが多く、<strong>届いてからの数時間で印象が変わる</strong>ことがあります。</p>
        <p>まず<strong>受け取ったらすぐ冷蔵庫へ</strong>。クール便で届いた瓶を、玄関に置いたまま数時間——これがいちばんもったいない扱いです。立てて、光を避けて保管します（詳しい保管方法は<a href="nomikata.html">飲み方・楽しみ方</a>に）。</p>
        <p>そして<strong>飲む直前に、瓶をゆっくり回してください</strong>。にごりタイプは澱が底に沈んでいるので、静かに転がすように混ぜると全体が均一になります。激しく振ると、活性タイプでは吹き出しの原因になるので禁物です。温度帯や器の選び方は<a href="nomikata.html">飲み方・楽しみ方</a>で詳しく扱っています。</p>
        <p>飲み比べをするなら、<strong>順番にもコツ</strong>があります。基本は<strong>軽いものから重いものへ</strong>。度数の低いもの、酸のきれいなものから始めて、甘みや旨みの濃いものへ進むと、それぞれの個性が分かりやすくなります。逆に濃厚な一本から入ると、そのあとの繊細な酒がぼやけて感じられてしまいます。</p>
        <p>グラスは、できれば<strong>銘柄ごとに替える</strong>のが理想です。難しければ、間に水を挟んで軽くすすぐだけでも違います。そして<strong>和らぎ水</strong>——酒と同量くらいの水を交互に飲むことは、体への負担を減らすだけでなく、舌をリセットして次の一杯を正しく味わうためにも効きます。</p>
        <p>もうひとつ、<strong>メモを取ること</strong>をおすすめします。銘柄名と、ひと言の感想だけで十分です。「甘い」「酸っぱい」でもいい。数本ためると、自分がどの方向を好むのかが見えてきます。<strong>好みが言語化できると、次の一本を選ぶのが格段に楽になります</strong>。saketto の各銘柄ページには副原料や造りの情報をまとめてあるので、感想と照らし合わせてみてください。</p>
        <p>そして、<strong>合わなかった一本も記録しておく</strong>価値があります。「自分には甘すぎた」「酸が強すぎた」——それは失敗ではなく、好みの輪郭が一本ぶんはっきりしたということです。クラフトサケは幅が広いぶん、全部が好みに合うほうがおかしいくらいです。<strong>合わないものを知ることは、合うものを探す作業の半分</strong>を占めています。</p>
        <p>もし一本目でうまく出会えなくても、それだけで見切らないでください。同じ「クラフトサケ」の三文字でも、蔵が変われば別の飲みものと言っていいほど違います。<strong>方向を変えてもう一本</strong>——ホップが強すぎたなら果実へ、甘すぎたならすっきりした古典どぶろくへ。棚の広さは、そのまま可能性の広さです。</p>
        <p>そして忘れがちなのが、<strong>体調と場所</strong>の影響です。同じ酒でも、疲れているとき、暑い部屋、急いで飲んだとき——条件が違えば印象は変わります。「あのとき苦手だった一本」が、季節を変えて飲んだら好きになった、ということは珍しくありません。<strong>一度の評価を固定しない</strong>ほうが、この酒とは長く付き合えます。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("10", "FAQ / よくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">クラフトサケは、どこで買えますか。</h2>
        <p>多くは各蔵の公式オンラインショップや取扱酒販店、楽天市場などのECで手に入ります。少量生産・限定流通の銘柄も多く、季節や入荷のタイミングで在庫は変わります。気になる一本は、見かけたときが買いどきです。チャネルごとの違いは<a href="doko-de-kaeru.html">どこで買える？</a>で詳しく扱っています。</p>
        <h2 class="sub-h tight">日本酒とどう違うのですか。</h2>
        <p>ざっくり言えば、クラフトサケは「日本酒（清酒）の定義の<strong>外</strong>」で自由に醸された米の酒。副原料を加えたり、もろみを濾さなかったりするため、酒税法上は多くが「その他の醸造酒」に分類されます。詳しくは<a href="craftsake-towa.html">クラフトサケとは</a>をご覧ください。</p>
        <h2 class="sub-h tight">どう飲むのがおいしいですか。</h2>
        <p>まずは冷やして、その個性を確かめるのがおすすめ。温度・保存・濁りの扱い・器・割り方のコツは<a href="nomikata.html">飲み方・楽しみ方</a>でまとめています。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="craftsake-towa.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">そもそもクラフトサケとは？</div>
          </a>
          <a href="index.html">
            <div class="readmore__k">INDEX</div>
            <div class="readmore__t">読みもの一覧へ</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("クラフトサケ おすすめ12選 — はじめの一本から通好みまで【編集部セレクト】",
                     "クラフトサケのおすすめを、saketto編集部がタイプ別に12本厳選。稲とアガベ・haccoba・LAGOON・ぷくぷく醸造など、収録DBの確認済みスペック（度数・容量・参考価格）とともに、はじめての一本から、受賞した蔵の通好みの一本までを紹介します。",
                     "/guide/osusume.html", "article")
    html += masthead(article_masthead_label("osusume"), "A Field Guide")
    html += article_crumbs("osusume")
    html += hero(
        article_eyebrow("osusume"),
        'クラフトサケ、<br><span class="accent">最初の12本</span>。',
        "ホップ、果実、米だけの濃いどぶろく——自由な酒だから、入り口も自由。編集部がタイプ別に選んだ12本を、確認済みのスペックとともに。")
    html += body + (yahoo_impression_tag() if any_yahoo else "")
    html += footer()
    return html


# ────────────── 記事④：木桶仕込みとは（DEEP） ──────────────

def build_kioke():
    # 🔴 嘘ゼロ（2026-10-29 確認・別Agentで照合）
    #   古くから醸造に木桶・2018年時点で大桶を造れるのは大阪の1社：林野庁 近畿中国森林管理局 https://www.rinya.maff.go.jp/kinki/press/kiaku/attach/pdf/181015_3-1.pdf
    #   昭和初期にホーローのタンクが登場：国税庁 租税史料 https://www.nta.go.jp/about/organization/ntc/sozei/tokubetsu/h22shiryoukan/04.htm
    #   戦後タンクへ・2023年2月に山武杉の新桶・桶は醤油や味噌の蔵へ譲られる：寺田本家 https://www.teradahonke.co.jp/products/kioke/
    #   寿命100〜150年・木桶職人復活プロジェクト（2011年秋〜／2012年1月弟子入り／2013年9月新桶）：ヤマロク醤油 https://yama-roku.net/kioke
    #   甲付：白鹿記念酒造博物館 https://sake-museum.jp/saketalk/1101/ ／竹釘・釘も接着剤も使わない・20石桶 約3600L：職人醤油 https://s-shoyu.com/kioke-knowledge/kioke-tsukuru/
    #   人気酒造「全てが、木桶造り。」・7尺桶6500L：https://www.ninki.co.jp/ ／今代司 平成22年に約60年ぶり復活（蔵の Makuake）
    #   半切桶に乳酸菌：菊正宗 https://www.kikumasamune.co.jp/rd/special/vol02.html ／生酛蔵の設備表面に乳酸菌・酵母：Bokulich ほか 2014 https://pmc.ncbi.nlm.nih.gov/articles/PMC4136118
    #   樽酒＝木製の樽で貯蔵し木香のついた清酒：国税庁 清酒の製法品質表示基準 https://www.nta.go.jp/taxes/sake/hyoji/seishu/gaiyo/02.htm
    #   書かないこと：東北森林管理局の「木材に棲みつく微生物が…」（原文未確認）／権化生酛の木桶（公式ページ404で再確認できず）／「大正期」「1960年頃」「行政が後押し」「欠減が大きい」「呼吸する」「竹の箍は呼吸に合わせて伸縮」「新しい桶ほど木香」「3,000L前後が多い」（いずれも出典なし）
    from gen_axes_pages import brands_in_genre as _in_genre, BRAND_DETAILS as _DET
    from breweries_brands import BRANDS as _BR
    import re as _re
    import statistics as _st

    rows, prices, classic = [], [], 0
    for b in _BREWERIES:
        for nm, href in _in_genre(b, "kioke"):
            i = int(href.rsplit("-", 1)[1].split(".")[0])
            d = (_DET.get(b["slug"]) or [])[i] if i < len(_DET.get(b["slug"]) or []) else {}
            br = _BR[b["slug"]][i]
            shubo = d.get("shubo") or ""
            if _re.search("生酛|水もと|水酛|菩提|花酛", shubo):
                classic += 1
            if br.get("price"):
                prices.append(br["price"])
            shubo_ja = "生酛" if "生酛" in shubo else ("水もと" if _re.search("水もと|水酛", shubo) else "—")
            rows.append(f'            <tr><td class="nm"><a href="{href}">{nm}</a></td><td data-label="蔵"><a href="../brewery/{b["slug"]}.html">{b["name"]}</a></td>'
                        f'<td data-label="酒母">{shubo_ja}</td><td data-label="参考価格">{"¥{:,}".format(br["price"]) if br.get("price") else "—"}</td></tr>\n')
    n_kioke = len(rows)
    n_kura = len({r.split("../brewery/")[1].split(".html")[0] for r in rows})
    _t = round(classic / n_kioke * 10)
    classic_ja = "およそ半数" if _t == 5 else f"{_t}割ほど"
    kioke_median = int(_st.median(prices)) if prices else 0

    cmp_rows = [
        ("素材", "杉の板を竹の釘でつなぎ、竹の箍（たが）で締める。金属の釘も接着剤も使わない", "鉄にガラス質を焼き付けたホーロー、ステンレス"),
        ("管理", "木に棲みつく微生物ごと使う、と蔵元は説明する", "温度や微生物を<strong>管理しやすい</strong>"),
        ("使われ方", "昔から醸造に使われてきた。大きな桶を造れる製造所は、2018年時点で大阪の1社", "昭和初期に登場し、戦後、酒蔵で使われるようになった"),
    ]
    cmp_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="木桶">{b}</td><td data-label="金属のタンク">{c}</td></tr>\n'
                       for a, b, c in cmp_rows)

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "WHAT IS / 木桶仕込みとは")}
      <div class="prose">
        <p class="lead">木桶仕込みとは、ステンレスやホーローの金属タンクではなく、<span class="accent">杉の木桶</span>で酒を発酵させる（仕込む）こと。昔から醸造に使われてきた器で、いま一部の日本酒蔵とクラフトサケの蔵が、あえてこの器に戻っている。</p>
        <p>木桶は、杉の板を並べて竹の「箍（たが）」で締めた大きな桶だ。林野庁の資料も「日本では昔から、味噌や醤油、酒などの醸造に木桶が使われてきました」と書いている。それが昭和に入ると金属のタンクに取って代わられ、木桶の需要は減っていった。</p>
        <p>まず、よく聞かれる3つの疑問に短く答えておく。</p>
        <ul class="answer-list">
          <li><strong>何が違う？</strong>　発酵させる器の素材。木に棲みつく微生物が発酵や風味に関わる、と蔵元は説明している。</li>
          <li><strong>なぜ減った？</strong>　昭和初期に温度や微生物を管理しやすいホーローのタンクが登場し、戦後は酒蔵で扱いの簡単なタンクが使われるようになったからだ。</li>
          <li><strong>樽酒と同じ？</strong>　違う。樽酒は木の樽で<strong>貯蔵</strong>して木の香りをつけた酒。木桶仕込みは木の桶で<strong>発酵</strong>させた酒だ。</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "COMPARE / 金属タンクとの違い")}
      <div class="prose">
        <h2 class="sub-h">木桶と金属タンクの<span class="accent">違い</span>。</h2>
        <p>どちらが上という話ではない。管理のしやすさを取るか、木と微生物にまかせる部分を残すか——造り手の考え方で器が選ばれている。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>項目</th><th>木桶</th><th>金属のタンク</th></tr></thead>
          <tbody>
{cmp_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：国税庁 租税史料、林野庁 近畿中国森林管理局、寺田本家、職人醤油。</p>
    </section>
{divider()}
    <section class="section">
{section_meta("03", "MICROBES / 木桶の中で起きていること")}
      <div class="prose">
        <h2 class="sub-h">木に、<span class="accent">微生物</span>が棲みつく。</h2>
        <p>木桶で造る理由として、蔵元がまず挙げるのが微生物だ。木の表面や細かな隙間に酵母や乳酸菌が棲みつき、毎年の仕込みに加わる——蔵元はそう説明している。</p>
        <p>関連する調べもある。菊正宗酒造の研究所は、生酛づくりの乳酸菌を探して酒造りの道具を調べ、<strong>酛（もと）づくりに使う「半切桶」に菌が潜んでいた</strong>ことを紹介している。北米の生酛造りの蔵1か所を調べた研究（Bokulich ほか、2014年）でも、乳酸菌や酵母が設備の表面から見つかった。ただ、仕込み用の大桶の内側に絞った研究は saketto では確認できておらず、<strong>木桶がどれだけ味を変えるかは、はっきりしていない</strong>。</p>
        <h3 class="sub-h tight">では、木桶の酒は<span class="accent">どんな味</span>？</h3>
        <p>saketto に収録した木桶の銘柄について、蔵や販売店の味の説明を並べると、多くに<strong>「酸」</strong>ということばが出てくる。「心地よい酸味」「引き締まった酸」「酸度が高く」といった具合だ。ただ、これらの多くは生酛や水もとの酒母で造られていて、その酸が木桶によるものかどうかはわからない。<strong>木桶の酒の味は、米・麹・酒母・蔵の微生物の組み合わせで決まる</strong>と考えたほうがいい。銘柄ごとの説明は、下の「saketto で出会える木桶の酒」で紹介している。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("04", "HISTORY / なぜ消え、なぜ戻ってきたか")}
      <div class="prose">
        <h2 class="sub-h">消えかけた桶と、<span class="accent">桶を造る人</span>。</h2>
        <p>国税庁の租税史料によると、<strong>昭和初期</strong>に、旧来の木製の容器に替わって、温度管理・微生物管理に優れるホーローのタンクが登場した。千葉の寺田本家も、戦後、酒蔵では扱いが簡単なホーローなどのタンクを使うようになったと書いている。林野庁の資料も、木桶は鉄製やステンレス製の容器に取って代わられ、需要が減ったとしている。</p>
        <p>需要が減れば、桶を造る仕事も減る。林野庁の2018年の資料では、<strong>大きな木桶を造れる製造所は大阪の1社</strong>だけになっていた。</p>
        <p>この流れに抗ったのが、醤油の造り手だ。香川・小豆島のヤマロク醤油は2011年秋に「木桶職人復活プロジェクト」を始め、同級生の大工たちと最後の桶屋に弟子入りして、2013年に新しい桶を完成させた。いまは毎年1月に小豆島で新しい桶を組んでいる。造れる人ごと増やしていく取り組みだ。</p>
        <p>酒蔵にも、木桶に戻る動きがある。寺田本家は2023年2月に山武杉の新しい桶を完成させて仕込みに使い、福島・二本松の人気酒造は「全てが、木桶造り。」を掲げる（日本酒のみ。鑑評会への出品酒を除く）。新潟の今代司は、蔵の Makuake ページで、平成22年（2010年）に木桶仕込みの純米酒を約60年ぶりに復活させたと説明している。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("05", "HOW MADE / 木桶のつくり")}
      <div class="prose">
        <h2 class="sub-h">杉の板を、<span class="accent">竹</span>で締める。</h2>
        <p>木桶の材料は主に杉だ。樽の材について、白鹿記念酒造博物館は、杉の白い部分（白味）と赤い部分（赤味）の両方を含む部位がもっとも好まれ、「甲付（こうつき）」と呼ばれると説明している。</p>
        <p>醤油の木桶を紹介する「職人醤油」によると、桶には<strong>金属の釘も接着剤も使わず</strong>、板と板を<strong>竹の釘</strong>でつなぐ。外側を竹で編んだ箍で締めて形を保つ。</p>
        <p>大きさはさまざまで、人気酒造は蔵によると日本最大級の7尺桶（6,500リットル）を使っている。醤油の世界では「20石桶」と呼ばれる約3,600リットルの桶が使われてきた。ヤマロク醤油は「一般的に木桶の寿命は100～150年くらいと言われています」と書き、寺田本家によると、酒蔵で使い終えた桶を醤油屋や味噌屋が譲り受けることもある。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="in-saketto">
{section_meta("06", "IN SAKETTO / saketto で出会える木桶の酒")}
      <div class="prose">
        <h2 class="sub-h">{n_kura}蔵・{n_kioke}銘柄の<span class="accent">木桶の酒</span>。</h2>
        <p>saketto に収録した銘柄のうち、公式情報などで木桶仕込みと確認できたのは{n_kioke}銘柄。目立つのは、<strong>{classic_ja}が生酛や水もとといった古い酒母で造られている</strong>ことだ。とくに{kura_link("nondo")}と{kura_link("cultiva")}は、乳酸を加えない古い酒母と木桶を組み合わせている。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>銘柄</th><th>蔵</th><th>酒母</th><th>参考価格</th></tr></thead>
          <tbody>
{"".join(rows)}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">酒母の「—」は、公式情報に記載がないもの。</p>
      <div class="prose">
        <p>岩手・遠野の{kura_link("nondo")}は、「権化」シリーズを水もとと木桶で醸してきた。公式の説明では、「権化 Rafters」は「お米由来の軽やかな甘みと心地よい酸味。グレープフルーツや柑橘系の香りも感じられる味わいです。」。福岡の{kura_link("cultiva")}は生酛と木桶で仕込み、福岡産ヒノヒカリについて「製法は山田錦のときと変わらず、生酛造りと木桶での仕込み」と説明している。味は、ヒノヒカリが「酸度が高く、全体としてすっきりとした印象」、山田錦が「とろみのあるテクスチャーとともに濃厚な甘味」だという。</p>
        <p>福島・小高の{kura_link("pukupuku")}は、福島県産の杉と竹で組んだ木桶を使う。ICC SAKE AWARD（2025年京都大会）で蔵が優勝したとき、決勝で出したのは蔵付き酵母で造る木桶どぶろく「#ODAKA」だった。埼玉・飯能の{kura_link("yamane")}は、地元・西川材の道具と木桶で仕込んでいる。</p>
        <div class="pill-links">
          <a href="../genre/#g-kioke">ジャンル「木桶仕込み」から探す<span class="arr">→</span></a>
          <a href="zenkoji.html">全麹仕込みとは<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("07", "FAQ / よくある質問")}
      <div class="prose">
        <h3 class="sub-h tight">木桶仕込みと樽酒は、どう違いますか？</h3>
        <p>使う段階が違います。国税庁の表示基準では、樽酒は「木製の樽で貯蔵し、木香の付いた清酒」です。木桶仕込みは、木の桶で<strong>発酵</strong>させること。木桶仕込みの酒が、必ずしも木の香りがするわけではありません。</p>
        <h3 class="sub-h tight">木桶仕込みのお酒は、味が違いますか？</h3>
        <p>蔵や販売店の説明には「酸」に触れたものが多いですが、生酛や水もとで造った銘柄が多いため、木桶だけの効果かはわかりません。銘柄ごとの公式の説明を参考にしてください。</p>
        <h3 class="sub-h tight">木桶で仕込めば、クラフトサケになりますか？</h3>
        <p>なりません。木桶は日本酒でも使う器で、法律上の区分は原料と「こすかどうか」で決まります。寺田本家や人気酒造のように、木桶で仕込む日本酒蔵もあります。区分の違いは<a href="craftsake-towa.html">クラフトサケとは</a>で説明しています。</p>
        <h3 class="sub-h tight">木桶仕込みのお酒は高いですか？</h3>
        <p>saketto に収録した木桶仕込みの銘柄は、価格がわかるものの中央値が{round(kioke_median, -2):,}円ほどで、収録全体の中央値（{S['price_median']:,}円）より{"高め" if kioke_median > S['price_median'] else "低め"}です。2,000円を切るものから、1万円を超えるものまであります。</p>
        <h3 class="sub-h tight">どうやって見分けますか？</h3>
        <p>ラベルや蔵の商品説明に「木桶仕込み」「木桶発酵」と書かれていることが多いです。saketto では<a href="../genre/#g-kioke">ジャンル「木桶仕込み」</a>からまとめて探せます。</p>
        <h3 class="sub-h tight">木桶は何年くらい使えるのですか？</h3>
        <p>ヤマロク醤油は「一般的に木桶の寿命は100～150年くらいと言われています」と書いています。箍の締め直しなどの手入れをしながら、長く使い続ける器です。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("08", "READ ON / もっと味わう")}
      <div class="prose">
        <p>木桶は、クラフトサケの造りを彩る技法のひとつ。花酛・水もと・生酛・全麹といったほかの造りのことばは、<a href="craftsake-towa.html">クラフトサケとは</a>でまとめて紹介している。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="hanamoto.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">花酛（はなもと）とは</div>
          </a>
          <a href="zenkoji.html">
            <div class="readmore__k">DEEP</div>
            <div class="readmore__t">全麹仕込みとは</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("木桶仕込みとは？金属タンクとの違い・樽酒との違い・味を解説",
                     "木桶仕込みとは、ステンレスやホーローのタンクではなく杉の木桶で酒を発酵させること。金属タンクとの違いを表で整理し、樽酒との違い、木桶が消えて戻ってきた歴史、木桶に棲む微生物の話、saketto で買える木桶仕込みの酒まで解説します。",
                     "/guide/kioke.html", "article")
    html += masthead(article_masthead_label("kioke"), "A Field Guide")
    html += article_crumbs("kioke")
    html += hero(
        article_eyebrow("kioke"),
        '木桶仕込みとは。<br>木が醸す、<span class="accent">時間の酒</span>。',
        "金属のタンクではなく、杉の桶で発酵させる。昭和に消えかけた木桶に、なぜ造り手は戻るのか。違い・歴史・微生物・銘柄を、公式情報から。")
    html += body
    html += footer()
    return html


# ────────────── 記事⑤：ギフトに贈るクラフトサケ（CHOOSE） ──────────────

GIFT_SCENE_INTROS = {
    "手土産・ちょっとしたお礼に":
        "気負わず渡せて、それでいて「お、いいね」と思わせる。2,000〜2,500円ほどの、ちょっとした手土産やお礼にちょうどいい一群。話題性や見た目の華やかさで選ぶと喜ばれる。",
    "誕生日・記念日に":
        "大切な人の特別な日に。香りや見た目が華やかで、食卓を彩る一本を。お酒が得意でない相手にも、果実やお茶の香りの一本なら喜ばれやすい。",
    "お祝い・改まった贈り物に":
        "昇進・結婚・長寿のお祝いなど、改まった贈り物に。受賞歴や手間のかかる造り、特別仕込みなど“物語”のある一本は記憶に残る。熨斗や化粧箱の対応は各蔵に確認を。",
    "自分へのご褒美に":
        "誰かにではなく、自分に。頑張った日の夜、特別な一本をゆっくりと。受賞した蔵の酒や最高峰の仕込みで、クラフトサケの奥深さを心ゆくまで味わいたい。",
}

# シーン別ギフトセレクト。スペックは BRANDS から直接引く。コメントの事実部分は
# breweries_master / breweries_brands / awards の確認済データに基づく（味/贈答の所感は編集部）。
GIFT_PICKS = [
    ("手土産・ちょっとしたお礼に", "CASUAL", "konohanano", 0,
     "微発泡のにごりは、開けた瞬間の華やぎで場を和ませる。浅草・木花之醸造所の看板で、2,000円台前半の手頃さも気軽な手土産にぴったり。日本酒好きにも、にごり初心者にも喜ばれる、外さない一本。"),
    ("手土産・ちょっとしたお礼に", "CASUAL", "haccoba", 0,
     "「クラフトサケって何？」から会話が弾む、話題性のある一本。ジャンルを切り拓いたhaccobaの看板で、ホップの華やかな香りは贈った相手の記憶に残る。物語ごと渡せるのが、ギフトとして嬉しい。"),
    ("手土産・ちょっとしたお礼に", "CASUAL", "lagoon", 4,
     "新潟産いちご「越後姫」をたっぷり使った、見た目も味も華やかな果実サケ。LAGOONの季節仕込みで、フルーツ好きへの手土産や、お酒が得意でない人へのプレゼントにも向く。"),
    ("誕生日・記念日に", "BIRTHDAY", "ine-to-agave", 0,
     "迷ったらこれ、という安心感。クラフトサケの代名詞で、白ブドウや白桃を思わせる上品な香りは誕生日の食卓に映える。「いま話題のクラフトサケ」を贈りたいときの、王道の一本。"),
    ("誕生日・記念日に", "BIRTHDAY", "librom", 3,
     "福岡の高級いちご「あまおう」の甘酸っぱさが華やかに香る、記念日にふさわしい一本。ワインのように楽しめるので、お祝いの乾杯にも。LIBROMの遊び心が、贈り物に彩りを添える。"),
    ("誕生日・記念日に", "BIRTHDAY", "ine-to-agave", 3,
     "麹の糖と白麹の酸に、青森・奥入瀬のトチの蜂蜜を融合させた実験的な一本。蜂蜜酒（ミード）とも日本酒とも違う複雑な甘み。少し背伸びした誕生日プレゼントや、甘口好きへの贈り物に。クラフトサケの先駆者・稲とアガベが見せる“特別な顔”。"),
    ("お祝い・改まった贈り物に", "CELEBRATION", "nondo", 0,
     "水もと × 木桶 × 150日超の長期発酵という、手間の結晶。一本に蔵の思想が宿る物語性は、昇進祝いや大切な節目の贈り物にふさわしい。じっくり味わう時間ごと、贈りたい一本。"),
    ("お祝い・改まった贈り物に", "CELEBRATION", "ine-to-agave", 4,
     "稲とアガベが特別な機会に放つ、スペシャルエディション。りんごを纏わせた贅沢な果実表現で、ハレの日の贈り物に。価格帯にも、改まった贈答にふさわしい特別感がある。"),
    ("お祝い・改まった贈り物に", "CELEBRATION", "pukupuku", 5,
     "木桶仕込み × 全麹という、クラフトサケの技を凝縮したぷくぷく醸造のハイエンド。甘みと旨みが濃密で、酒通へのとっておきの贈り物に。一万円を超える、まさに特別な一本。"),
    ("お祝い・改まった贈り物に", "CELEBRATION", "heiroku", 2,
     "「百年の眠りから目覚めた酵母」で醸す平六醸造の最高峰。発芽玄米ベースの奥行きある味わいは、忘れられない記念の贈り物に。古民家を改装した蔵から生まれる、物語のある一本。"),
    ("自分へのご褒美に", "FOR YOURSELF", "pukupuku", 4,
     "ICC SAKE AWARD（2025年京都大会）で優勝したぷくぷく醸造が、決勝の舞台に選んだ一本。頑張った自分へのご褒美に、頂点を決めた味を確かめてみては。蔵付き酵母と木桶が生む、発酵の力を存分に味わえる。"),
    ("自分へのご褒美に", "FOR YOURSELF", "nondo", 2,
     "nondoが水もと・木桶で醸す、権化シリーズの無濾過生原酒。米糠まで活かした濃密で複雑な味わいは、特別な夜にゆっくり向き合いたい。誰かにではなく、頑張った自分へ贈る一本。"),
]


def build_gift():
    from moshimo_link import yahoo_impression_tag
    any_yahoo = False
    cards = PICK_IMGNOTE
    cur = None
    for i, (scene, scene_en, slug, idx, comment) in enumerate(GIFT_PICKS, start=1):
        if scene != cur:
            cur = scene
            cards += f'    <div class="pick-group">{scene}<span class="en">{scene_en}</span></div>\n'
            cards += f'    <p class="cat-lead" style="max-width:820px;">{GIFT_SCENE_INTROS[scene]}</p>\n'
        kura = by_slug(slug)
        b = BRANDS[slug][idx]
        btn, _yh = _pick_buttons(slug, idx, b["name"])
        any_yahoo = any_yahoo or _yh
        cards += f"""    <div class="pick">
      <div class="pick__no">{i:02d}</div>
      <div class="pick__body">
        <div class="pick__head">
          <span class="pick__kura"><a href="../brewery/{slug}.html">{kura['name']}</a>　{kura['prefecture']}</span>
          <span class="pick__name">{b['name']}</span>
        </div>
        <div class="pick__tags">{_osusume_tags(b)}</div>
        <div class="pick__spec">{_osusume_spec(b)}</div>
        <p class="pick__note">{comment}</p>
        <div class="pick__links">
          <a class="pick__detail" href="../brand/{slug}-{idx}.html">銘柄の詳細を見る →</a>
          {btn}
        </div>
      </div>
      <a class="pick__fig" href="../brand/{slug}-{idx}.html" tabindex="-1" aria-hidden="true">{thumb_tag(slug, idx, cls="pick__thumb")}</a>
    </div>
"""

    # 予算で並べた比較表
    rows = ""
    ordered = sorted(GIFT_PICKS, key=lambda p: (BRANDS[p[2]][p[3]].get("price") or 10**9))
    for scene, scene_en, slug, idx, comment in ordered:
        kura = by_slug(slug)
        b = BRANDS[slug][idx]
        price = f"¥{b['price']:,}" if b.get("price") else "—"
        vol = f"{b['volume_ml']}ml" if b.get("volume_ml") else "—"
        rows += (f'<tr><td class="p">{price}</td>'
                 f'<td class="nm"><a href="../brand/{slug}-{idx}.html">{b["name"]}</a></td>'
                 f'<td>{kura["name"]}</td><td>{vol}</td><td>{scene}</td></tr>\n')

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "GIFT GUIDE / 贈りものに")}
      <div class="prose">
        <p class="lead">米と副原料で醸す、<span class="accent">自由</span>な酒。話題性があって、見た目も華やか、しかも“物語”がついてくる——クラフトサケは、実は<span class="accent">贈りもの</span>にとても向いている。</p>
        <p>少量生産で、ほかではなかなか手に入らない特別感。蔵ごとの背景や、ホップ・果実・木桶といった造りのストーリー。渡しながら「これはね」と一言添えられるのが、クラフトサケのギフトの楽しさだ。この記事では、saketto 編集部が<strong>シーンと予算</strong>に分けて、贈って喜ばれる一本を選びました。スペックは、すべて一次ソースで確認した値です。</p>
        <div class="callout">
          <div class="callout__label">この選びかたについて</div>
          <p>収録銘柄の中から「贈り物としての華やかさ・話題性・物語性・予算帯のバランス」を目安に編集部が選びました。<strong>番号は順位ではなく、シーン別の並び</strong>です。価格は2026年12月までに確認した値（発売時の価格を含みます）で、ロットや時期により変わります。最新の価格・在庫・ギフト対応は各リンク先でご確認ください。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "BY SCENE / シーンで選ぶ")}
      <div class="prose">
        <p>気になった一本は、銘柄ページから味わいや蔵の物語を辿れます。購入ボタンは、その銘柄の取扱いを実際に確認できたモールにだけ表示し、モールに無い銘柄は蔵の公式ショップか公式サイトへつないでいます。売り切れや掲載終了の銘柄には、ボタンを出していません（在庫・価格・ギフト対応は時期や販売店により異なります）。</p>
      </div>
{cards}    </section>
{divider()}
    <section class="section">
{section_meta("03", "BY BUDGET / 予算で選ぶ")}
      <div class="prose">
        <h2 class="sub-h">予算から、<span class="accent">ひと目</span>で。</h2>
        <p>手頃な手土産から、改まったお祝いまで。価格の安い順に並べました。「—」は公式に非開示、またはロットで変動するものです。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp">
          <thead><tr><th>参考価格</th><th>銘柄</th><th>蔵</th><th>容量</th><th>シーン</th></tr></thead>
          <tbody>
{rows}          </tbody>
        </table>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("04", "BEFORE YOU SEND / 贈るときに")}
      <div class="prose">
        <h2 class="sub-h">贈る前に、<span class="accent">確認したいこと</span>。</h2>
        <p>クラフトサケをギフトに選ぶときは、いくつか気をつけたい点があります。せっかくの贈り物を、いちばんいい状態で届けるために。</p>
        <ul>
          <li><strong>年齢の確認を</strong>　酒類は、20歳未満の方へ贈ることはできません。贈る相手が20歳以上かどうか、必ず確認してください。</li>
          <li><strong>多くは「要冷蔵」</strong>　クラフトサケは火入れをしない生酒・にごりが多く、冷蔵保管が基本です。配送はクール便で、相手が受け取れるタイミングに合わせて。手渡しのときも保冷を心がけて。</li>
          <li><strong>熨斗・ラッピングは要確認</strong>　熨斗・化粧箱・ギフト包装に対応しているかは、蔵や販売店によって異なります。注文の前に、各蔵の公式サイトや販売ページで確認しておくと安心です。</li>
          <li><strong>早めの手配を</strong>　少量生産・限定流通のものが多く、人気銘柄や季節限定品は売り切れることもあります。余裕をもって用意するのがおすすめです。</li>
        </ul>
        <div class="callout">
          <div class="callout__label">活性タイプはとくに注意</div>
          <p>発泡する「活性にごり」は、輸送・開栓に注意が必要な場合があります。贈る相手に開け方を一言添えるか、商品ページの案内を確認しておくと親切です。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("05", "HOW TO PRESENT / 渡し方と、添えることば")}
      <div class="prose">
        <h2 class="sub-h">酒より先に、<span class="accent">物語</span>を渡す。</h2>
        <p>クラフトサケが贈りものとして強いのは、味だけが理由ではありません。<strong>一本ごとに、話せる背景がある</strong>からです。ここを伝えるかどうかで、同じ酒でも受け取られ方がまるで変わります。</p>
        <p>たとえば、震災後に立ち上がった蔵の酒。地震で被災した蔵と共同で醸した一本。途絶えかけた製法を復活させた酒。地元の農家が作った果実を使った酒。<strong>「なぜこの一本を選んだのか」を一言添えるだけで、贈りものは記念になります</strong>。長い説明は要りません。「この蔵、駅の構内で醸してるらしいよ」——それだけで会話が生まれます。</p>
        <p>添えるカードに書くなら、<strong>味の説明より、選んだ理由</strong>を。「甘口です」より「あなたが好きなグレープフルーツの香りがすると思って」のほうが届きます。saketto の各銘柄ページには、蔵の背景や副原料の由来をまとめてあるので、書くことに困ったら覗いてみてください。</p>
        <p><strong>手渡しできるなら、それがいちばん</strong>です。要冷蔵の生酒は特に、受け取り手が家にいるかどうかが品質に直結します。配送する場合は、相手の在宅時間を確認するか、日時指定ができる販売ページを選ぶと安心です。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("06", "CAUTION / 避けたほうがいいこと")}
      <div class="prose">
        <h2 class="sub-h">よかれと思って、<span class="accent">外す</span>前に。</h2>
        <p>お酒の贈りものには、気をつけたい場面があります。相手を思っての一本が、かえって負担になってしまうことは避けたいところです。</p>
        <p>まず<strong>相手が飲めるかどうか</strong>。体質的にお酒を受けつけない人、健康上の理由で控えている人、妊娠中・授乳期の方、信仰上飲まない方——確信が持てないときは、お酒以外を選ぶか、事前にそれとなく確かめるのが安全です。</p>
        <p>次に<strong>保管の負担</strong>。要冷蔵の生酒は、受け取った側が冷蔵庫の場所を空けなければなりません。四合瓶が何本も届けば、それだけで一苦労です。ひとり暮らしの方や冷蔵庫が小さい家庭には、<strong>常温保存できる火入れタイプか、500ml以下の小さめ</strong>を選ぶ配慮が効きます。</p>
        <p>そして<strong>開け方の難しい酒</strong>。慣れていない相手には、落ち着いたタイプを選ぶほうが安心です。</p>
        <p>最後に、<strong>相手の好みを外した「通好み」</strong>。珍しさや希少性で選んだ一本が、飲み慣れない相手には難解に映ることがあります。贈りものは自分の趣味を伝える場ではなく、相手が心地よく飲める一本を届ける場——<strong>迷ったら、分かりやすくおいしいものを</strong>。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("07", "PACKAGING / 見た目という贈りもの")}
      <div class="prose">
        <h2 class="sub-h">瓶とラベルも、<span class="accent">贈りもの</span>のうち。</h2>
        <p>贈りものでは、味と同じくらい<strong>見た目が働きます</strong>。手渡した瞬間に相手が受け取るのは、まずラベルの印象だからです。</p>
        <p>クラフトサケは、この点でかなり強いお酒です。<strong>新しい造り手たちはラベルのデザインに力を入れており</strong>、日本酒の伝統的な意匠とは違う、モダンで洗練されたものが多く並びます。ワインボトルに近い形の瓶を使う蔵もあり、食卓に置いたときの佇まいが華やかです。お酒に詳しくない相手ほど、この第一印象が効きます。</p>
        <p>ただし注意したいのが<strong>化粧箱の有無</strong>です。少量生産の蔵では、箱を用意していない銘柄も少なくありません。フォーマルな場面で贈るなら、購入前に<strong>箱・熨斗・ラッピングに対応しているか</strong>を確認してください。対応していない場合でも、酒販店によっては別途包装を受けてくれることがあります。</p>
        <p>複数本を贈るなら、<strong>色や表情の違う銘柄を組み合わせる</strong>と喜ばれます。にごりの白、果実の淡い桃色、澄んだ琥珀——並べたときに絵になるセットは、開ける前から楽しめます。飲み比べの話題にもなります。</p>
        <p>季節感を意識するのも効きます。<strong>いま贈るからこの一本</strong>という理由があると、贈りものの意味がひとつ増えます。相手にとっても、季節の記憶と結びついて残りやすくなります。</p>
        <p>逆に、<strong>あえて定番を選ぶ</strong>という判断もあります。限定品は確かに希少ですが、相手が気に入ったときに二本目が手に入りません。<strong>「また飲みたい」と思ってもらえたときに買える一本</strong>のほうが、長い目で見れば喜ばれることもあります。贈る相手との関係や、その後の会話まで想像して選んでみてください。</p>
        <p>最後に、<strong>自分でも一本買っておく</strong>ことをすすめます。同じ銘柄を手元に置いておけば、相手が飲んだときに話が通じます。「あの酸っぱさ、驚いたでしょう」——贈ったあとに会話が生まれるかどうかで、贈りものの価値はずいぶん変わります。<strong>味を共有できる相手がいることが、酒のいちばんの贅沢</strong>かもしれません。</p>
        <p>配送で贈るなら、<strong>届く日を相手と合わせておく</strong>のが親切です。要冷蔵の生酒は、受け取りが遅れるほど状態が変わります。とくに夏場の再配達は避けたいところ。日時指定ができる販売ページを選ぶか、事前に「この日に届くよ」と一言伝えておくだけで、贈りものの状態がまるで変わります。</p>
        <p>のしを付けるなら、<strong>表書きは場面に合わせて</strong>。お祝いなら「御祝」、手土産や日頃の感謝なら「御礼」が無難です。クラフトサケは新しいジャンルなので形式にこだわりすぎる必要はありませんが、フォーマルな場面ではここを外すと惜しい。対応の可否は購入前に確認してください。</p>
        <p>なお、<strong>お酒を贈れない相手</strong>のことも頭の隅に置いておいてください。飲まない人、飲めない人にとっては、どんな名酒も置き場所に困る品物になります。そういうときは、同じ蔵が出している甘酒やノンアルコールの発酵飲料という選択肢もあります。<strong>「その蔵の物語を贈る」と考えれば、中身がお酒である必要は必ずしもありません</strong>。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("08", "FURUSATO / ふるさと納税という選択肢")}
      <div class="prose">
        <h2 class="sub-h">自分への<span class="accent">贈りもの</span>なら。</h2>
        <p>人に贈る話を続けてきましたが、<strong>自分へのご褒美</strong>という用途なら、ふるさと納税という手があります。蔵のある自治体に寄附すると、返礼品としてクラフトサケが届く仕組みです。</p>
        <p>{_furusato_gift_summary()}</p>
        <p>注意したいのは、<strong>ふるさと納税は「割引」ではない</strong>ということ。寄附に対する税の控除であり、手続きも必要です。ただ<strong>通販モールには出ていない銘柄が、ここでだけ手に入る</strong>ことがあります。返礼品の内容は変わることがあるので、寄附の前に各ポータルで最新の情報を確認してください。仕組みと流れは<a href="furusato.html">ふるさと納税の解説記事</a>で詳しく読めます。</p>
        <div class="pill-links">
          <a href="../furusato/">ふるさと納税で探す<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("09", "FAQ / よくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">予算は、どのくらいが<span class="accent">目安</span>？</h2>
        <p>ちょっとした手土産なら2,000円前後、誕生日・記念日は2,500〜3,500円ほど、改まったお祝いには5,000円から一万円を超えるものまで。相手との関係性やシーンに合わせて選べます。上の「予算で選ぶ」表も参考にしてください。</p>
        <h2 class="sub-h tight">お酒が強くない人へは？</h2>
        <p>果実やお茶の香りの一本、度数が穏やかなものや、微発泡のにごりが喜ばれやすいです。ジュース感覚で楽しめる果実サケや、低アルコールの銘柄も多くあります。</p>
        <h2 class="sub-h tight">どこで買えますか？</h2>
        <p>各蔵の公式オンラインショップ・取扱酒販店・楽天市場などで購入できます。ギフト対応や在庫の有無は、各販売ページでご確認ください。</p>
        <div class="callout">
          <div class="callout__label">贈る前に</div>
          <p><strong>20歳未満の方への酒類の贈与はできません。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。贈る相手にも、適量で楽しんでもらえますように。</p>
        </div>
        <div class="readmore">
          <a href="osusume.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">クラフトサケ おすすめ12選</div>
          </a>
          <a href="nomikata.html">
            <div class="readmore__k">KNOW</div>
            <div class="readmore__t">飲み方・楽しみ方</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("ギフトに贈るクラフトサケ — シーンと予算で選ぶ贈りもの【編集部セレクト】",
                     "クラフトサケのギフト・贈り物を、saketto編集部がシーンと予算別に厳選。手土産・誕生日・お祝い・自分へのご褒美まで、稲とアガベ・haccoba・権化ほか話題の銘柄を、確認済みスペックと贈るときの注意点（年齢確認・要冷蔵・熨斗対応）とともに紹介します。",
                     "/guide/gift.html", "article")
    html += masthead(article_masthead_label("gift"), "A Field Guide")
    html += article_crumbs("gift")
    html += hero(
        article_eyebrow("gift"),
        'クラフトサケを、<br><span class="accent">贈る</span>。',
        "話題性も、華やかさも、物語も。シーンと予算で選ぶ、贈って喜ばれるクラフトサケ。贈るときに気をつけたいことまで。")
    html += body + (yahoo_impression_tag() if any_yahoo else "")
    html += footer()
    return html


# ────────────── 記事⑥：花酛（はなもと）とは（DEEP） ──────────────

def build_hanamoto():
    # 🔴 嘘ゼロ：2026-12-09 に一次資料で全面改稿（調査メモ: ナレッジ/記事調査_20261209/hanamoto.md）
    #   haccoba 公式トップ https://haccoba.com/ （「東北の一部地域に伝わるドブロク製法「花酛」」「明治時代に酒づくりが免許制となり」）
    #   はなうたホップス https://haccoba.com/products/hanauta-hops23 ／はなうたドロップス（2021・売り切れ）https://haccoba.com/products/hanauta-drops
    #   haccoba note: 2021-05-07 n714b31f3513a（幻のどぶろく製法・東洋のホップ）／2021-06-25 nd4c9a31b57b6（唐花草を発酵初期に使用）／
    #     2024-12-14 n7526b61a5ee1（諸国どぶろく宝典・各家庭で酒づくりを楽しんでいた時代の製法）／2026-02-14 na93b1c87ed61（唐花草で酒母）／
    #     2026-06-11 nb1aaeb51f0cc（水を編む＝花酛の素朴な復刻）／2025-11-07 n86097989d032（唐花草のみ）／2024-06-07 nc6af258d437a（hanamoto bretta）／
    #     2023-08-29 n83d41194f91a（2021年2月に小高で開始・浪江に2つ目）
    #   佐藤太亮氏「法的な規制によって廃れました」MONOist 2025-01-14 https://monoist.itmedia.co.jp/mn/articles/2501/14/news002_2.html
    #   『諸国ドブロク宝典』NDLサーチ https://ndlsearch.ndl.go.jp/books/R100000002-I000001975729 ・2020年合本 R100000002-I030270960（目次「岩手　幻のはなモトでつくってみる」）
    #   カラハナソウ YList pass=1770 / ホップ pass=5851（別名セイヨウカラハナソウ）／石川県RDB（ホップの変種・北海道・本州中部以北）
    #   ホップの抗菌：ビール酒造組合 https://brewers.or.jp/contents/koyo/koyo04.html ／生物工学 88(11) 鈴木康司（耐性を持つ乳酸菌）
    #   野生ホップのビール試験：北海道立食品加工研究センター報告 No.2（1996）https://www.hro.or.jp/upload/43514/0220.pdf
    #   稲とアガベ 花風：公式EC（原材料 米・米麹・ホップ）／「海と」2024-02-21 n0cb560c18f23・2026-05-12 ncbca8525ea34（寵深花風は唐花草）
    #   【2026-12-24 訂正】読者の指摘（12/16）で「花酛を名乗るのは haccoba だけ」が誤りと判明。ぷくぷく醸造と WAKAZE を追加
    #   ぷくぷく醸造: PR TIMES 2022-09 000000001.000107087（花酛を現代的に解き直した酒）／SAKETIMES NEWS 2025-01-20 p_202501_pukupukubrewing-the-first-from-odaka
    #     （水酛×花酛・酵母と乳酸は無添加・原料に唐花草）／ICC news/115481（VaVaVa は花酛をアレンジ）／Sakenomy TST0000051171・TST0000051328（#hanamoto。副原料は唐花草だけ・7%）／
    #     ワダヤ https://ameblo.jp/sakewadaya/entry-12968635933.html （ホップを使う全てのどぶろくで花酛がベース）・https://sake-wadaya.com/18165/ （#plot）
    #     立川氏が haccoba の醸造長だったこと: ダイヤモンド・オンライン https://diamond.jp/articles/-/316638
    #   WAKAZE: 今井翔也氏 2019-07-23 https://medium.com/@shoya.imai/ 「世界酒に向けた技術的道筋」（FONIA SALT prototype 〜花酛〜。宝典の製法＝毬花を煮出した汁を仕込水に。唐花草が手に入らずホップで代用）
    #   🔴 「この蔵だけ」「初めて」は書かない（同じ誤りをくり返さない。酵母無添加の花酛はぷくぷくだけ、という指摘も裏付けなし）
    #   🔴 書かないこと：唐花草自体の抗菌作用・花酛で唐花草を使った理由（資料なし）／唐花草を「別種」「近縁種」と書く（同じ種の変種）／
    #     ホップの和名＝セイヨウカラハナソウ（標準和名は「ホップ」で、これは別名）／「華もと」表記／ホップサケ全体が花酛から始まったという因果／
    #     「水を編む」が花酛の名を冠している（花酛の名を冠したのは zairai [花酛 hanamoto]）／『諸国ドブロク宝典』の本文の中身（未読。書誌と目次のみ）
    import re as _re, collections as _col
    from breweries_brands import BRANDS as _BR, is_alias as _is_alias
    # 副原料の素材別の数（括弧の中の品種名などは外して数える）。ホップがいちばん多いときだけ、そう書く
    _ing = _col.Counter()
    for _s, _bs in _BR.items():
        for _i, _b in enumerate(_bs):
            if _is_alias(_s, _i):
                continue
            for _x in {_re.sub(r"[（(].*", "", x).strip() for x in (_b.get("sub_ingredients") or [])}:
                if _x and not _x.startswith("米のみ"):
                    _ing[_x] += 1
    _top = _ing.most_common(2)
    hop_is_top = bool(_top) and _top[0][0] == "ホップ"
    hop_n = _ing.get("ホップ", 0)
    second_name, second_n = (_top[1] if len(_top) > 1 else ("", 0))
    hop_rank_ja = (f"副原料を素材ごとに数えると、<strong>ホップがいちばん多い</strong>（次に多いのは{second_name}）。"
                   if hop_is_top else "")
    # 統計数字は曖昧化（27→20以上）
    _fl = lambda n: f"{n // 10 * 10}以上" if n >= 10 else f"{n}"
    hop_brands_ja, hop_breweries_ja = _fl(S['hop_any']), _fl(S['hop_any_breweries'])

    facts = [
        ("読み", "はなもと。haccoba は「花酛（はなもと）」と表記。『諸国ドブロク宝典』の目次では「はなモト」"),
        ("何の製法か", "どぶろくの製法。haccoba は、唐花草を<strong>発酵初期・酒母（もと）の段階</strong>で使う製法と説明している"),
        ("使う植物", "唐花草（カラハナソウ）。ビールに使うホップと<strong>同じ種の変種</strong>で、日本に自生する"),
        ("伝わる地域", "haccoba は「東北に伝わる」「東北の一部地域に伝わる」と説明。県名は書いていない"),
        ("記録", "『諸国ドブロク宝典』（貝原浩ほか、農山漁村文化協会、1989年）。haccoba によれば、この本に載っているレシピのひとつ"),
        ("いま造っている蔵", "haccoba（福島県）の「はなうたホップス」「水を編む」など。ぷくぷく醸造（福島県）の「#hanamoto」やホップどぶろく"),
    ]
    facts_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="内容">{b}</td></tr>\n' for a, b in facts)

    plants = [
        ("学名", "<i>Humulus lupulus</i> var. <i>cordifolius</i>", "<i>Humulus lupulus</i> var. <i>lupulus</i>"),
        ("和名", "カラハナソウ（唐花草）", "ホップ（別名 セイヨウカラハナソウ）"),
        ("生えている場所", "国内では北海道・本州中部以北に自生", "日本では栽培されるもの"),
        ("酒との関わり", "花酛で使われる。haccoba・ぷくぷく醸造・稲とアガベの一部の酒で使用", "ビールの苦味・香り。クラフトサケの副原料としても多い"),
    ]
    plants_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="唐花草">{b}</td><td data-label="ホップ">{c}</td></tr>\n' for a, b, c in plants)

    hana_terms = term_grid([
        ("花酛", "HANAMOTO", "唐花草を使うどぶろくの製法。haccoba は「東北に伝わる幻のどぶろく製法」と紹介している。"),
        ("唐花草", "KARAHANASOU", "カラハナソウ。ビールに使うホップと同じ種の変種で、日本に自生するつる草。haccoba は「日本在来のホップ」「東洋のホップ」と呼ぶ。"),
        ("酒母（もと）", "SHUBO", "酒づくりのはじめに、酵母を健全にたくさん育てておくための仕込み。「酛（もと）」とも書く。花酛の「酛」はこれ。"),
        ("ドライホップ", "DRY HOPPING", "ビールの技法で、香りを付けるためにホップを加えること。haccoba は「はなうたホップス」で花酛にこれを掛け合わせている。"),
    ])

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "WHAT IS / 花酛とは")}
      <div class="prose">
        <p class="lead">花酛（はなもと）とは、<span class="accent">唐花草（からはなそう）</span>という植物を使う、どぶろくの製法。唐花草は、ビールに使うホップと同じ種の変種で、日本に自生している。福島の蔵 <a href="../brewery/haccoba.html">haccoba</a> が「東北に伝わる幻のどぶろく製法」と紹介し、看板の酒に使っている。同じ南相馬市小高の<a href="../brewery/pukupuku.html">ぷくぷく醸造</a>も、花酛をもとにしたどぶろくを造る。</p>
        <p>クラフトサケには、ホップを使った酒が多い。ビールの原料を米の酒に入れるのは新しい発想に見えるが、haccoba は公式サイトで「一見新しいつくり方にも見えますが、じつは東北の一部地域に伝わるドブロク製法「花酛（はなもと）」に基づいたもの」と書いている。haccoba の説明に従えば、<strong>米の酒とホップの仲間の植物は、日本の古いどぶろくの中で、すでに出会っていた</strong>ことになる。</p>
        <p>先に要点を3つ書いておく。</p>
        <ul class="answer-list">
          <li><strong>何の製法か</strong>　唐花草を、発酵のはじめ（酒母の段階）に使うどぶろくの造り。haccoba はそう説明している。</li>
          <li><strong>唐花草とは</strong>　カラハナソウ。ホップと同じ種の変種で、国内では北海道・本州中部以北に自生する。</li>
          <li><strong>記録</strong>　haccoba によれば、1989年の本『諸国ドブロク宝典』に載るレシピ。同書の2020年合本版の目次には「岩手　幻のはなモトでつくってみる」という章がある。</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "FACTS / 花酛の基本")}
      <div class="prose">
        <h2 class="sub-h">花酛を、<span class="accent">表</span>で整理する。</h2>
        <p>花酛について、確かめられることは多くない。ここでは、花酛の酒を造る蔵の発表と、国立国会図書館で確かめられる書誌情報をもとに、言えることだけを並べた。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>項目</th><th>内容</th></tr></thead>
          <tbody>
{facts_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：haccoba 公式サイト・公式 note、ぷくぷく醸造の発表（PR TIMES・SAKETIMES）、Sakenomy の商品ページ、取扱店ワダヤの紹介、国立国会図書館サーチ（『諸国ドブロク宝典』1989年版・2020年合本の書誌と目次）。</p>
      {hana_terms}
    </section>
{divider()}
    <section class="section" id="karahanasou">
{section_meta("03", "KARAHANASOU / 唐花草とホップ")}
      <div class="prose">
        <h2 class="sub-h">唐花草は、日本に生える<span class="accent">ホップの変種</span>。</h2>
        <p>花酛の鍵をにぎる唐花草（カラハナソウ）は、アサ科のつる草だ。植物の和名と学名をまとめた「YList」では、カラハナソウの学名は <i>Humulus lupulus</i> var. <i>cordifolius</i>、ビールに使うホップは <i>Humulus lupulus</i> var. <i>lupulus</i>。<strong>どちらも同じ種 <i>Humulus lupulus</i> の変種</strong>で、石川県のレッドデータブックも「本種はホップの変種である」と書いている。別の種ではなく、同じ種の中の変種どうしで、日本では唐花草が自生し、ホップは栽培されるもの、という関係だ。</p>
        <p>名前も入り組んでいる。ホップの標準の和名は「ホップ」で、<strong>「セイヨウカラハナソウ（西洋唐花草）」は別名</strong>にあたる。「西洋の唐花草」という別名があるほど、両者は近い。</p>
        <p>カラハナソウは、国内では北海道と本州の中部より北に分布する（石川県レッドデータブック）。北海道では野生のものがよく見られ、北海道立食品加工研究センターが野生のカラハナソウを使ってビールを試験醸造したところ、加える量に応じてビールの苦味の指標（苦味価）が上がり、香りにも特色が出たと報告している。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>項目</th><th>唐花草（カラハナソウ）</th><th>ホップ</th></tr></thead>
          <tbody>
{plants_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：YList（米倉浩司・梶田忠「植物和名－学名インデックス」）、石川県レッドデータブック（2010）、北海道立食品加工研究センター報告 No.2（1996）。唐花草とホップは、同じ種 <i>Humulus lupulus</i> の変種どうし。</p>
      <div class="prose">
        <h3 class="sub-h tight">ホップの<span class="accent">抗菌作用</span>は、唐花草にもある？</h3>
        <p>ビールでは、ホップに「雑菌の繁殖を抑え、ビールの保存性を高める働き」があるとされる（ビール酒造組合）。ただし、ホップの成分に強い耐性を持つ乳酸菌もいて、すべての菌を抑えるわけではない（生物工学会誌の解説）。</p>
        <p>では、昔の人は保存のために唐花草を入れたのか。<strong>唐花草そのものの働きや、花酛で唐花草を使った理由を示す資料は、saketto では確認できなかった</strong>。取扱店のワダヤは「唐花草の抗菌性を活用したと考えられる技法」と紹介しているが、これも推測として読んでおきたい。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="record">
{section_meta("04", "RECORD / 『諸国ドブロク宝典』と「幻」")}
      <div class="prose">
        <h2 class="sub-h">本に記された、<span class="accent">はなモト</span>。</h2>
        <p>花酛の出どころとして haccoba が挙げるのが、<strong>『諸国ドブロク宝典』</strong>という本だ。国立国会図書館の書誌によれば、貝原浩ほか著、農山漁村文化協会、1989年3月刊。2020年には『世界手づくり酒宝典』（1998年）と合わせて一冊になり、再び刊行された。紹介文には「全国各地に伝わるドブロクつくりの秘伝を訪ねて3年」とある。</p>
        <p>2020年版の目次には、「秋田　くされもとを使った伝統的ドブロクづくり」などと並んで、<strong>「岩手　幻のはなモトでつくってみる」</strong>という章がある。花酛を「幻」と呼ぶ言い方は、この本の章名で確かめられる（1989年版の目次は未確認）。</p>
        <p>haccoba は公式 note で、この本を「私たちのバイブル」と呼び、花酛を「『諸国ドブロク宝典』の幻のレシピ」と紹介している。代表の佐藤太亮氏は、MONOist のインタビュー（2025年1月）で、同書を「民間で伝承されてきた全国各地のお酒造りの話を収めた書籍」と説明している。</p>
        <h3 class="sub-h tight">なぜ、<span class="accent">廃れた</span>のか</h3>
        <p>佐藤氏は同じインタビューで、花酛について「残念ながら現在では法的な規制によって廃れました」と話している。haccoba は、花酛を「その昔、各家庭で酒づくりを楽しんでいた時代の製法」と位置づけ、公式サイトでは「明治時代に酒づくりが免許制となり、自由な酒づくりが難しくなってしまいました」と書く。</p>
        <p>いまの日本では、家でどぶろくを造ることは、自分で飲むためでも酒税法で禁じられている。家庭のどぶろくに伝わってきた製法は、法律の上で受け継ぐ場所を失ったことになる。この法律がどういう仕組みなのかは、<a href="doburoku-jikasei.html">どぶろくを家で作ると違法？</a>で詳しく書いた。</p>
        <div class="callout">
          <div class="callout__label">編集部より</div>
          <p>saketto が確かめたのは『諸国ドブロク宝典』の書誌と目次までで、本文は読めていません（国立国会図書館のデジタル版は館内での閲覧に限られます）。本に載る造り方については、同書を手元に置いて酒を造った今井翔也氏の説明を、<a href="#others">ほかの蔵と花酛</a>で紹介しています。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section" id="haccoba">
{section_meta("05", "REVIVAL / haccoba の花酛")}
      <div class="prose">
        <h2 class="sub-h">小高と浪江で、<span class="accent">もう一度</span>。</h2>
        <p>花酛を看板の酒に育てたのが <a href="../brewery/haccoba.html">haccoba</a> だ。2021年2月、福島県南相馬市小高区で酒づくりを始め、2023年には隣の浪江町に2つ目の醸造所をつくった（公式 note）。日本酒の免許ではなく「その他の醸造酒」の製造免許で、ホップや在来植物を使った酒を造っている。</p>
        <p>haccoba は、花酛を「唐花草を発酵初期に使用する製法」と説明し、いまも<strong>唐花草を使って酒母をつくるところから</strong>仕込む酒がある。花酛の製法を使う主な酒は、次のとおり。</p>
        <ul class="answer-list">
          <li><a href="../brand/haccoba-0.html"><strong>はなうたホップス</strong></a>　創業当初からの看板銘柄。公式の説明は「日本在来のホップ “唐花草” による東北秘伝のドブロク製法「花酛」」に、ビールの技法ドライホップを掛け合わせたもの。</li>
          <li><a href="../brand/haccoba-4.html"><strong>水を編む</strong></a>　2022BY（2022醸造年度）から続くシリーズ。公式は「花酛 (はなもと)」を「素朴に復刻させるシリーズ」と呼び、副原料は唐花草だけ。</li>
          <li><strong>hanamoto bretta</strong>　花酛と、野生酵母ブレタノマイセスを掛け合わせた酒。Far Yeast Brewing との協業で、オーク樽で熟成させる。</li>
          <li><strong>zairai [花酛 hanamoto]</strong>　2025年に出た、花酛の名前をそのまま冠した一本。</li>
        </ul>
        <p>創業期の2021年には、花酛を再現した「<strong>はなうたドロップス</strong>」も出している。公式の説明は「いまや幻とされる花酛で実際に使われていた東洋のホップ “唐花草” の軽やかな苦味を加えることで、お米と麹のやさしい味わいを際立たせたどぶろく」。いまは公式ショップで売り切れになっている。</p>
        <p>はなうたホップスは、現行（2026BY）の商品ページで、ホップの品種としてソラチエースとシトラを使うと書かれている。<strong>日本在来の唐花草と、西洋のアロマホップを重ねる</strong>——佐藤氏の言葉を借りれば「在来、外来のホップのハイブリット」だ。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="others">
{section_meta("06", "ELSEWHERE / ほかの蔵と花酛")}
      <div class="prose">
        <h2 class="sub-h">小高の、<span class="accent">もうひとつ</span>の花酛。</h2>
        <p>haccoba と同じ福島県南相馬市小高に、花酛を造りの土台にしている蔵がもうひとつある。<a href="../brewery/pukupuku.html">ぷくぷく醸造</a>だ。代表の立川哲之氏は、独立する前に haccoba の醸造長を務め、花酛造りをヒントにホップを使った酒を商品にした（ダイヤモンド・オンライン）。</p>
        <p>2022年9月、最初の「ホップサケ」の発表で、蔵はこの酒を「東北に伝わる東洋のホップ（唐花草）を用いたどぶろく製法"花酛"を現代的に解き直したお酒」と説明している。取扱店ワダヤによれば、いまは<strong>ホップを使うすべてのどぶろくで、花酛をベースにしている</strong>という。</p>
        <ul class="answer-list">
          <li><strong>#hanamoto Fresh Karahanaso ver.</strong>　生の唐花草を使った花酛のどぶろく。原材料は米・米麹・唐花草で、7度（Sakenomy）。掲載の商品は完売している（2026年12月確認）。</li>
          <li><strong>ホップどぶろく The First from Odaka</strong>　2024年12月に出た、自社の蔵での最初の酒。「水酛」と花酛を組み合わせ、酵母も乳酸も加えずに醸した（SAKETIMES 掲載の蔵の発表）。</li>
          <li><a href="../brand/pukupuku-0.html"><strong>#plot 酵母無添加 ホップサケ</strong></a>　水酛と花酛を合わせた酒母に、ビールの設備でつくった米の汁を掛け合わせた一本（ワダヤ）。</li>
          <li><a href="../brand/pukupuku-1.html"><strong>VaVaVa</strong></a>　花酛を現代的にアレンジし、ダブルドライホップの技術も使うどぶろく（ICC SAKE AWARD 2025年の紹介文）。</li>
        </ul>
        <h3 class="sub-h tight">2019年、<span class="accent">三軒茶屋</span>でも</h3>
        <p>haccoba が酒づくりを始める前の2019年には、東京・三軒茶屋の WAKAZE が「FONIA SALT prototype 〜花酛〜」という酒を造っている。設計した今井翔也氏は、『諸国ドブロク宝典』にある花酛を、<strong>唐花草の毬花（まりばな）を煮出し、その煮汁を仕込み水に使う</strong>製法だと説明する。ただし唐花草は手に入りにくく、このときはビール用のホップで代用したという（今井氏の Medium、2019年7月）。</p>
        <h3 class="sub-h tight">秋田でも、<span class="accent">伝承</span>されてきた</h3>
        <p>花酛の名前は、秋田の<a href="../brewery/ine-to-agave.html">稲とアガベ</a>の話にも出てくる。定番酒「<a href="../brand/ine-to-agave-8.html">交酒 花風</a>」の名前について、代表の岡住修兵氏は、同社の WEB メディアで「「花」は、ホップの和名である「西洋唐花草」から来ています」と話し、続けて「古くから、唐花草を使用したどぶろくは「花酛（はなもと）」と呼ばれていて、秋田の農村でも伝承されてきました」と語っている。</p>
        <p>ただし、ふつうの「交酒 花風」の原材料は「米・米麹・ホップ」（公式ショップ）で、使っているのはホップだ。同社の WEB メディアによれば、唐花草を使っているのは花風の中でも最も高級なラインの「寵深花風（ちょうしんかふう）」だという。</p>
        <p>伝わる地域については、haccoba は「東北」、本の目次は「岩手」、岡住氏は「秋田の農村でも」と、語る人によって少しずつ違う。<strong>確かなのは「東北に伝わるとされる」というところまで</strong>だ。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("07", "HOP SAKE / ホップを使うクラフトサケ")}
      <div class="prose">
        <h2 class="sub-h">ホップを使う、<span class="accent">米の酒</span>。</h2>
        <p>花酛から離れて、いまのクラフトサケ全体を見てみる。saketto の収録銘柄のうち、副原料にホップを使うのは<strong>{hop_brands_ja}の銘柄</strong>で、{hop_breweries_ja}の蔵が手がけている。{hop_rank_ja}</p>
        <p>ホップを使うクラフトサケのすべてが花酛から生まれたわけではなく、理由は蔵ごとにさまざまだ。それでも、haccoba などが伝える<strong>米の酒にホップの仲間の植物を入れる古い造り</strong>は、この酒を「どこか遠くから来た新しいもの」とだけ見ないための手がかりになる。</p>
        <p>ホップの使い方も蔵ごとに違う。品種名をラベルや公式の説明に載せる蔵もあり、saketto のデータにはシトラ、ソラチエース、ネルソンソーヴィン、ハラタウ系の名前が出てくる。クラフトビールでおなじみの品種名が、米の酒の説明に並んでいる。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("08", "IN SAKETTO / ホップの酒を探す")}
      <div class="prose">
        <h2 class="sub-h">花酛から、<span class="accent">いまの一本</span>へ。</h2>
        <p>花酛の酒を飲むなら、まずは <a href="../brewery/haccoba.html">haccoba</a> の<a href="../brand/haccoba-0.html">はなうたホップス</a>と<a href="../brand/haccoba-4.html">水を編む</a>。副原料が唐花草だけの「水を編む」と、西洋ホップも重ねた「はなうたホップス」を飲み比べると、花酛の土台と、そこに足したものの違いがわかりやすい。酵母を加えない花酛なら、<a href="../brewery/pukupuku.html">ぷくぷく醸造</a>の<a href="../brand/pukupuku-0.html">#plot 酵母無添加 ホップサケ</a>がある。</p>
        <p>ホップを使うクラフトサケは、ほかの蔵にも多い。新潟・福島潟のほとりの <a href="../brewery/lagoon.html">LAGOON BREWERY</a>、福岡の <a href="../brewery/librom.html">LIBROM</a>、滋賀の糀屋が営む<a href="../brewery/happy-taro.html">ハッピー太郎醸造所</a>、そしてホップの「交酒 花風」を定番にする秋田の<a href="../brewery/ine-to-agave.html">稲とアガベ</a>。副原料やジャンルから、まとめてたどれる。</p>
        <div class="pill-links">
          <a href="../subingredients/">副原料「ホップ」から<span class="arr">→</span></a>
          <a href="../genre/">ジャンル「ホップサケ」から<span class="arr">→</span></a>
          <a href="../brewery/haccoba.html">haccoba の銘柄<span class="arr">→</span></a>
          <a href="../brewery/pukupuku.html">ぷくぷく醸造の銘柄<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("09", "FAQ / よくある質問")}
      <div class="prose">
        <h3 class="sub-h tight">花酛は、<span class="accent">何と読む</span>？</h3>
        <p>「はなもと」と読みます。「酛（もと）」は酒母のことで、生酛（きもと）や山廃酛の「酛」と同じ字です。『諸国ドブロク宝典』の目次では「はなモト」と書かれています。</p>
        <h3 class="sub-h tight">唐花草とビールのホップは、<span class="accent">同じもの</span>？</h3>
        <p>同じ種の、別の変種です。学名はどちらも <i>Humulus lupulus</i> で、唐花草（カラハナソウ）は日本に自生する変種、ビールのホップは日本では栽培される変種です。ホップには「セイヨウカラハナソウ」という別名もあります。くわしくは<a href="#karahanasou">唐花草とホップ</a>へ。</p>
        <h3 class="sub-h tight">唐花草は、どこに<span class="accent">生えて</span>いる？</h3>
        <p>国内では北海道と本州の中部より北に分布します。石川県レッドデータブック（2010）では、準絶滅危惧とされています。</p>
        <h3 class="sub-h tight">花酛のお酒は、どんな<span class="accent">味</span>？</h3>
        <p>酒によって違います。haccoba の公式の説明では、はなうたドロップスは「唐花草の軽やかな苦味」で「お米と麹のやさしい味わい」を際立たせたどぶろく、「水を編む」は唐花草が「通常の日本酒より少しだけフルーティーさやハーバルなニュアンス」を添える酒です。はなうたホップスは、そこに西洋のアロマホップの香りが加わります。ぷくぷく醸造の「#hanamoto」は、「柑橘やライチを思わせるホップ香」と米の甘み、酸味が重なる酒と紹介されています（Sakenomy）。</p>
        <h3 class="sub-h tight">なぜ「<span class="accent">幻</span>」と呼ばれる？</h3>
        <p>『諸国ドブロク宝典』の目次に「幻のはなモト」という章があり、haccoba も「幻のどぶろく製法」と紹介しています。くわしくは<a href="#record">『諸国ドブロク宝典』と「幻」</a>へ。</p>
        <h3 class="sub-h tight">花酛は、日本酒の<span class="accent">製法</span>？</h3>
        <p>どぶろくの製法として伝わってきたものです。haccoba は清酒（日本酒）の製造免許を持っておらず、花酛の酒は「その他の醸造酒」として造っています。</p>
        <h3 class="sub-h tight">花酛のどぶろくを、<span class="accent">家で造って</span>もいい？</h3>
        <p>いいえ。製造免許を受けずにアルコール分1度以上の酒を造ることは、自分で飲むためでも酒税法で禁じられています。くわしくは<a href="doburoku-jikasei.html">どぶろくを家で作ると違法？</a>へ。</p>
        <h3 class="sub-h tight">花酛のお酒は、<span class="accent">どこで買える</span>？</h3>
        <p>haccoba の酒は公式オンラインショップや取扱店で、ぷくぷく醸造の酒は特約店で買えます。売り切れや入れ替わりがあるので、最新の在庫は販売店で確かめてください。<a href="../brewery/haccoba.html">haccoba</a>と<a href="../brewery/pukupuku.html">ぷくぷく醸造</a>のページに、収録している銘柄と買える場所をまとめています。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("10", "READ ON / もっと味わう")}
      <div class="prose">
        <p>花酛は、どぶろくの古い製法のひとつ。どぶろくそのものや、ほかの造りのことばも知れば、一杯の背景がさらに立体的になる。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="doburoku.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">どぶろくとは</div>
          </a>
          <a href="kioke.html">
            <div class="readmore__k">DEEP</div>
            <div class="readmore__t">木桶仕込みとは</div>
          </a>
          <a href="osusume.html">
            <div class="readmore__k">CHOOSE</div>
            <div class="readmore__t">おすすめ12選から探す</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("花酛（はなもと）とは — 唐花草で醸す“幻”のどぶろく製法とhaccoba",
                     "花酛（はなもと）とは、ホップと同じ種の変種「唐花草（カラハナソウ）」を使うどぶろくの製法。『諸国ドブロク宝典』に残り、いまはhaccobaやぷくぷく醸造が酒に生かしている。唐花草とホップの違い、記録、花酛の酒を資料をたどって解説します。",
                     "/guide/hanamoto.html", "article")
    html += masthead(article_masthead_label("hanamoto"), "A Field Guide")
    html += article_crumbs("hanamoto")
    html += hero(
        article_eyebrow("hanamoto"),
        '花酛とは。<br>米とホップの、<span class="accent">古い出会い</span>。',
        "唐花草を使う、東北に伝わるとされるどぶろくの製法。本に記された「はなモト」を、福島の蔵などが今の酒にした。")
    html += body
    html += footer()
    return html


def build_doburoku():
    # 🔴 嘘ゼロ：法律・定義は一次資料から（2026-10-29 確認・別Agent 2体で照合済み）
    #   酒税法 第2条（酒類＝1度以上）・第3条第7号（清酒＝こしたもの・22度未満）・第19号（その他の醸造酒＝20度未満）・
    #     第7条（最低製造数量 清酒60kL／その他の醸造酒6kL／輸出用清酒の例外）・第10条第11号（需給調整）・第54条（無免許製造）
    #     https://laws.e-gov.go.jp/law/328AC0000000006
    #   「こす」の解釈：国税庁 法令解釈通達 第3条 共通事項11 https://www.nta.go.jp/law/tsutatsu/kihon/sake/2-02.htm
    #   上澄みの取り分けも「こす」：国税庁 特区の手引 https://www.nta.go.jp/taxes/sake/menkyo/tebiki/menkyo2.pdf
    #   どぶろく＝その他の醸造酒・こす工程が無い：国税庁 酒類販売管理研修モデルテキスト https://www.nta.go.jp/taxes/sake/hambai/moderutekisuto/pdf/r04_04_07.pdf
    #   にごり酒・活性清酒・並行複発酵：日本酒造組合中央会 用語集 https://japansake.or.jp/sake/about-sake/glossary-of-sake/
    #   「にごり」は表示基準の用語ではない：https://www.nta.go.jp/taxes/sake/hyoji/seishu/kokuji891122/03.htm
    #   甘酒・白酒：農林水産省 https://www.maff.go.jp/j/heya/sodan/1201/a02.html ／森永製菓 FAQ https://www.morinaga.co.jp/faq/faq_detail.html?id=4249
    #     酒かすのアルコール 8.2g/100g：日本食品標準成分表（八訂）増補2023 17053 https://fooddb.mext.go.jp/details/details.pl?ITEM_NO=17_17053_7
    #   マッコリ：韓国 주세법 별표 2.가（탁주）https://www.law.go.kr/법령/주세법 ／韓国民族文化大百科「탁주」E0058756「막걸리 빚기」E0079922「누룩」E0013237
    #     JINRO マッコリ https://www.jinro.co.jp/goods/makkori/ ／東京税関 事前教示 https://www.customs.go.jp/tetsuzuki_search/bunrui/J1/23/J12301297.htm ・J12301298.htm（J12301186 は2026-12に削除を確認・使わない）
    #   餅こうじ（小泉武夫氏の述として）・1899年の自家醸造禁止（監修者論評）・沖縄の一部は大正期まで：国税庁 https://www.nta.go.jp/taxes/sake/koujikin/pdf/0021012-102_01.pdf
    #   自家醸造・梅酒の例外：国税庁 Q&A https://www.nta.go.jp/taxes/sake/qa/06/32.htm ・35.htm ／どぶろく特区：構造改革特別区域法 第25条 https://laws.e-gov.go.jp/law/414AC0000000189
    import re as _re
    from breweries_brands import BRANDS as _BR, is_alias as _is_alias
    # 度数の幅：名前に「どぶろく・ドブロク・濁酒・DOBUROKU」が入る銘柄だけで数える（メモに濁酒とあるだけの澄んだ酒を拾わない）
    #   名前に入っていないが公式が「どぶろく」と書く銘柄は個別に足す（芳扇 桜雲・波 目黒米雄町＝
    #   公式「ニュークラシックなどぶろく」 https://shop.djm-hosendo.co.jp/products/detail/164 ・/148 2026-12-10確認）
    _named_doburoku = {("dejima-hosendo", 3), ("dejima-hosendo", 11)}
    #   東京駅のフルーツどぶろく（5度）は原材料が「清酒、果汁」なので数えない（2026-12-23・度数記事とそろえた）
    _abv = sorted(b["abv"] for s, bs in _BR.items() for i, b in enumerate(bs)
                  if not _is_alias(s, i) and not (s == "tokyo-station" and "フルーツ" in b["name"]) and isinstance(b.get("abv"), (int, float))
                  and (_re.search("どぶろく|ドブロク|濁酒|DOBUROKU", b["name"]) or (s, i) in _named_doburoku))
    abv_lo, abv_hi = _abv[0], _abv[-1]

    cmp_rows = [
        ("どぶろく", "米・米麹・水", "<strong>こさない</strong>", f"あり（saketto 収録の銘柄で{abv_lo}〜{abv_hi}度ほど）", "その他の醸造酒"),
        ("にごり酒", "米・米麹・水", "目の粗い網や布で<strong>粗くこす</strong>", "あり（清酒なので22度未満）", "清酒（日本酒）"),
        ("清酒（日本酒）", "米・米麹・水 など", "<strong>こす</strong>", "あり（22度未満）", "清酒"),
        ("甘酒（米麹）", "米・米麹", "—", "ほぼ無い（<strong>1%未満</strong>）", "お酒ではない"),
        ("甘酒（酒粕）", "酒粕・砂糖 など", "—", "酒粕のアルコールが残ることがある", "1%未満の市販品は清涼飲料水"),
        ("マッコリ", "穀物・麹（ヌルクなど）・水", "ふるいで<strong>粗くこし</strong>、水で割るのが伝統的", "販売品は6〜8%ほどが一般的", "日本では「リキュール」として売られる例がある"),
    ]
    cmp_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="主な原料">{b}</td><td data-label="こすか">{c}</td><td data-label="度数">{d}</td><td data-label="日本での区分">{e}</td></tr>\n'
                       for a, b, c, d, e in cmp_rows)

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "WHAT IS / どぶろくとは")}
      <div class="prose">
        <p class="lead">どぶろくとは、米・米麹・水を発酵させたもろみを、<span class="accent">こさずに</span>そのまま仕上げた酒。米粒や麹が溶け残って白く濁り、とろりとした口当たりになる。漢字では「濁酒」と書き、酒税法では日本酒（清酒）ではなく<strong>「その他の醸造酒」</strong>にあたる。</p>
        <p>国税庁の研修用テキストも、どぶろくを「その他の醸造酒」の例に挙げ、「清酒と同様に米、米麹、水を原料として発酵させて造りますが、清酒と異なり『こす』工程がありません」と説明している。<strong>原料も造りも日本酒とほとんど同じで、大きな違いは最後に「こす」かどうか</strong>だ。味は甘口から、ヨーグルトのような酸味のあるもの、しゅわしゅわと発泡するものまで幅広く、度数も{abv_lo}〜{abv_hi}度ほどとさまざまだ。</p>
        <p>見た目が似ているせいで、どぶろくはよく、にごり酒・甘酒・マッコリと混同される。先に答えを書いておく。</p>
        <ul class="answer-list">
          <li><strong>にごり酒</strong>　粗くこした日本酒。一度もこさないどぶろくとは、法律上の区分が違う。</li>
          <li><strong>甘酒（米麹）</strong>　アルコール発酵をしていない、お酒ではない飲みもの。</li>
          <li><strong>マッコリ</strong>　韓国の濁り酒。麹の種類、こし方、日本での区分が違う。</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "COMPARE / 違いが一目でわかる表")}
      <div class="prose">
        <h2 class="sub-h">どぶろく・にごり酒・甘酒・マッコリの<span class="accent">違い</span>。</h2>
        <p>分かれ目は、<strong>こすかどうか</strong>と、<strong>アルコール発酵をしているかどうか</strong>の2つだ。酒税法でいう「度」は、％と同じ意味で使っている。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>種類</th><th>主な原料</th><th>こすか</th><th>アルコール度数</th><th>日本での区分</th></tr></thead>
          <tbody>
{cmp_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：酒税法（第2条・第3条）、国税庁「酒類販売管理研修モデルテキスト」、日本酒造組合中央会「日本酒用語集」、農林水産省「消費者の部屋」、森永製菓 よくある質問、韓国・酒税法（주세법）別表、韓国民族文化大百科事典、JINRO マッコリ公式ページ。度数は商品によって異なります。</p>
    </section>
{divider()}
    <section class="section" id="nigori">
{section_meta("03", "VS NIGORI / にごり酒との違い")}
      <div class="prose">
        <h2 class="sub-h">にごり酒は、粗くこした<span class="accent">日本酒</span>。</h2>
        <p>違いは、<strong>こしているかどうか</strong>。にごり酒は一度こした日本酒で、どぶろくは一度もこさない。日本酒造組合中央会の用語集は、にごり酒を「清酒醪を上槽するときに、ある程度目の粗い網あるいは布などで濾過した白濁した清酒」と説明している。目の粗い布を通すので、細かな米や麹の粒が液に残って濁る。こしてあり、清酒の原料と度数の条件も満たすので、<strong>にごり酒は法律上も清酒、つまり日本酒の仲間</strong>だ。</p>
        <p>ここで知っておきたいのは、法律でいう「こす」の範囲がとても広いことだ。国税庁の通達は、「こす」を「その方法のいかんを問わず酒類のもろみを液状部分とかす部分とに分離する全ての行為」としている。どぶろく特区の手引には、<strong>上澄みを別の容器に取り分けるだけでも「こす」にあたる</strong>とまで書かれている。どぶろくは、もろみを少しも分けずに、まるごと瓶に詰めた酒なのだ。</p>
        <p>だから口当たりも違ってくる。どぶろくは、溶け残った米粒のざらりとした感触や、もったりとした重さを楽しめるものが多い。にごり酒は布を通したぶん、どぶろくよりさらりとしたものが多い。もっとも、どちらも造り方しだいで幅がある。</p>
        <h3 class="sub-h tight">見分けるなら、ラベルの<span class="accent">「品目」</span></h3>
        <p>店頭で迷ったら、ラベルの<strong>品目</strong>を見るのが確実だ。白く濁った米の酒で、<strong>品目が「清酒」ならにごり酒</strong>（粗くこした日本酒）、<strong>「その他の醸造酒」ならどぶろく</strong>か、副原料を使ったクラフトサケである。「にごり」という言葉は、国税庁の清酒の表示基準で定められた用語ではないので、商品名よりも品目のほうが頼りになる。どぶろく以外にどんな酒が入るかは、<a href="sonota-no-jozoshu.html">その他の醸造酒とは</a>にまとめた。</p>
        <h3 class="sub-h tight">活性にごり・おりがらみとは</h3>
        <p><strong>活性にごり</strong>（活性清酒）は、清酒のもろみを粗くこした濁ったままの酒で、微弱な発酵が続いてガスを含むことからこの名が付いた。ただし、酒質を安定させるために火入れしたものが多い（日本酒造組合中央会）。火入れをせず、瓶の中で酵母が生きているものもある。<strong>おりがらみ</strong>には公的な定義がなく、搾った酒に沈む白い滓（おり）を少し絡ませて出すものを、蔵ごとにそう呼んでいる。どちらも、品目が「清酒」なら日本酒の側の酒だ。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="amazake">
{section_meta("04", "VS AMAZAKE / 甘酒との違い")}
      <div class="prose">
        <h2 class="sub-h">米麹の甘酒は、<span class="accent">お酒ではない</span>。</h2>
        <p>甘酒とどぶろくを分けるのは、<strong>アルコール発酵をしているかどうか</strong>だ。米麹の甘酒は、麹の酵素が米のでんぷんを糖に変えただけの飲みもので、酵母によるアルコール発酵をしていない。農林水産省は、米麹の甘酒のアルコール度数を1%未満としている。酒税法でいう「酒類」はアルコール分1度以上の飲料なので、<strong>米麹の甘酒はお酒ではない</strong>。</p>
        <p>どぶろくは、その先まで進んだ酒だ。米麹が米を糖に変えるのと同時に、酵母がその糖をアルコールに変えていく。日本酒と同じこの<strong>並行複発酵</strong>を経ているので、甘口のどぶろくでも、れっきとしたお酒である。<strong>甘くて甘酒のように見えても、子どもや運転する人は飲めない</strong>。</p>
        <h3 class="sub-h tight">酒粕の甘酒は、<span class="accent">少し別もの</span></h3>
        <p>酒粕を溶いて作る甘酒もある。酒粕は日本酒を搾ったあとの粕で、アルコールが残っている（日本食品標準成分表では、酒かす100gあたり8.2g）。市販の甘酒には、アルコールが1%未満含まれるものもある。森永製菓は、同社の「甘酒」にはアルコールが1%未満含まれ、法律上は清涼飲料水だとしたうえで、子どもに飲ませるかは保護者の判断としている。家で酒粕を溶いて作るときは、加熱の具合や酒粕の量でアルコールの残り方が変わる。<strong>アルコールを避けたいときは、原材料に酒粕を含まない米麹の甘酒を選ぶ</strong>のが安心だ。</p>
        <p>なお、ひな祭りの<strong>白酒</strong>は甘酒とは別もので、アルコール度数は10%前後ある（農林水産省）。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="makgeolli">
{section_meta("05", "VS MAKGEOLLI / マッコリとの違い")}
      <div class="prose">
        <h2 class="sub-h">マッコリは、<span class="accent">韓国の濁り酒</span>。似ているが、同じではない。</h2>
        <p>マッコリは、韓国の酒税法で<strong>탁주（濁酒）</strong>にあたる酒だ。法律は「でん粉を含む材料（発芽させた穀類を除く）、麹（국）及び水を原料として発酵させたもろみを、濾過せずに濁った状態に仕上げたもの」と定めている（糖分や果物・野菜を加えたものなども탁주に含まれる）。穀物と麹と水を発酵させ、濁ったまま飲む——発想はどぶろくとよく似ている。違いは3つある。</p>
        <h3 class="sub-h tight">違い1　<span class="accent">麹</span>がちがう</h3>
        <p>日本の麹は、蒸した米などに麹菌を生やした、粒がばらばらの「散（ばら）こうじ」。韓国の伝統的な麹<strong>ヌルク（누룩）</strong>は、小麦・米・大麦などの穀物にカビを繁殖させたもので、主に餅状に固めたものが使われてきた（韓国民族文化大百科事典）。国税庁の調査報告でも、発酵学者の小泉武夫氏が、日本以外の国々では穀物を練り固めた「餅こうじ」が使われると述べている。もっとも、いまの韓国の醸造所では、白麹菌で作った粒の麹が主に使われているという（同事典）。</p>
        <h3 class="sub-h tight">違い2　<span class="accent">こし方と度数</span>がちがう</h3>
        <p>マッコリは、もろみをふるいで<strong>粗くこし</strong>、水を加えて、<strong>アルコール度数6〜8%ほどに整える</strong>のが一般的だ（同事典）。名前も「粗く（あるいは、たった今）こした酒」という意味から来たとされる。韓国の法律は「濾過せずに」と書くが、日本の酒税法では、こうした粗い分離も「こす」にあたる。<strong>同じ「濁った酒」でも、両国で「こす」という言葉の範囲は同じではない</strong>。どぶろくは、もろみをまったく分けずに瓶に詰める。水で割って仕上げるぶん、マッコリには軽く飲みやすいものが多い。</p>
        <h3 class="sub-h tight">違い3　日本での<span class="accent">区分</span>がちがう</h3>
        <p>日本で売られている韓国のマッコリには、<strong>「リキュール」として売られているもの</strong>がある。たとえば JINRO のマッコリは、公式ページで区分をリキュール、アルコール度数を6%としている。東京税関の事前教示回答（2023年）でも、発酵させたあとに甘味料と水を加えたマッコリは、酒税の区分がリキュールとされている。どぶろくは「その他の醸造酒」なので、ここでも分類が分かれる。</p>
        <p>まとめると、マッコリは<strong>麹の種類、こし方（と販売時の加水）、日本での区分</strong>で、どぶろくとは別の酒になる。どちらも「穀物を濁ったまま楽しむ酒」という、同じ根っこを持つ親戚のような関係だ。</p>
        <p>マッコリと甘酒の違いは、<a href="makkori-amazake.html">マッコリと甘酒の違い</a>で、アルコールや麹、甘味料まで表にしている。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("06", "TASTE &amp; MAKING / 味わいと造り")}
      <div class="prose">
        <h2 class="sub-h">甘い、酸っぱい、<span class="accent">しゅわしゅわ</span>。</h2>
        <p>どぶろくの造りの工程は、清酒とほとんど変わらない。<strong>米を洗って蒸し、麹をつくり、酒母を立て、もろみを発酵させる</strong>。そして最後に、こさずに瓶へ詰める。清酒なら搾りの工程で粕を分けられるが、どぶろくは仕込んだものがそのまま製品になる。米の溶け具合、麹の出来、発酵の進み方——すべてが飲み口に直結する。</p>
        <p>味を大きく分けるのは、<strong>発酵をどこで止めるか</strong>だ。糖が残っているうちに瓶詰めすれば甘口に、発酵を進めればすっきりと辛口に寄る。白麹を使えば柑橘のようなクエン酸の酸が、乳酸系の酒母ならヨーグルトを思わせる酸が立つ。<strong>米の溶かし方</strong>でも口当たりは変わり、粒を残せばざらりと、溶かし込めばなめらかに、ムースのように空気を含むものもある。</p>
        <p>火入れをしない生タイプは、瓶詰め後も酵母が生きていて、瓶の中で発酵が続くことがある。<strong>店頭で、冷蔵庫で、少しずつ味が変わっていく</strong>。開けたときにガスが上がるのはそのためだ。どぶろくが「生きている酒」と呼ばれるゆえんである。</p>
        <h3 class="sub-h tight">酒母という、<span class="accent">見えない出発点</span></h3>
        <p>飲み手にいちばん見えにくいのが<strong>酒母（しゅぼ）</strong>だ。酵母を安全に増やすための最初の仕込みで、ここで何を使うかで、酸の出方も香りの方向も変わる。saketto の収録銘柄では、単独でいちばん多い表記は現代的な高温糖化だが、生酛・水酛・菩提酛・<a href="hanamoto.html">花酛</a>といった古典的な酒母を合わせると、それを上回る。生米を水に漬けて乳酸発酵させ、その酸っぱい水を仕込みに使う水酛のように、<strong>雑菌を寄せつけない環境を微生物の力だけでつくる</strong>古い知恵が、いまのどぶろくで現役で使われている。ラベルに酒母の表記があったら、読み飛ばさないでほしい。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("07", "HOW TO ENJOY / 選び方・飲み方・保存")}
      <div class="prose">
        <h2 class="sub-h">初めての一本は、<span class="accent">ラベル</span>で選ぶ。</h2>
        <p>どぶろくを選ぶときに見ておきたいのは、3つの表示だ。<strong>ひとつめは「要冷蔵」</strong>。要冷蔵の表示があるものは、生タイプなど味が動きやすいものが多く、買ったらすぐ冷蔵庫へ入れる。<strong>ふたつめは「活性」「発泡」「開栓注意」</strong>といった表示。瓶の中でガスが生きているので、開け方に気をつけたい。<strong>みっつめは度数</strong>。どぶろくは{abv_lo}度ほどの軽いものから、日本酒並みの度数のものまである。</p>
        <p>米と麹だけの味を知りたいなら、副原料を使わない<a href="../genre/">「古典どぶろく」</a>から。慣れてきたら、ホップや果実を使ったものに進むと、違いがよくわかる。いま通販で買える銘柄は<a href="doburoku-osusume.html">どぶろくのおすすめ12選</a>にまとめた。</p>
        <h3 class="sub-h tight">飲む前に、<span class="accent">そっと混ぜる</span></h3>
        <p>どぶろくは、瓶の底に米や麹の粒が沈んでいることが多い。飲む前に<strong>瓶をゆっくり回すように傾けて</strong>、全体をなじませる。上澄みだけをまず飲んで、あとから混ぜて味の変化を楽しむ人もいる。活性タイプは振ると噴き出すので、混ぜるときもやさしく。よく冷やして飲むのが基本だが、ぬる燗にすると甘みがふくらむものもある。温め方や割る割合、合うつまみは<a href="doburoku-nomikata.html">どぶろくの飲み方</a>へ。</p>
        <h3 class="sub-h tight">保存は、<span class="accent">冷蔵・立てて・早めに</span></h3>
        <p>生タイプは冷蔵庫で、瓶を立てて保存する。開けたあとも冷蔵し、なるべく早く飲みきりたい。ボトルの表示や蔵の案内があれば、それがいちばんのガイドになる。温度や器の選び方、保存のコツは<a href="nomikata.html">飲み方・楽しみ方</a>にくわしく書いた。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("08", "HISTORY / 家の酒から、新しい蔵の酒へ")}
      <div class="prose">
        <h2 class="sub-h">かつて、酒は<span class="accent">台所</span>で生まれた。</h2>
        <p>どぶろくは、古くは家々で造られる酒だった。収穫した米と麹を仕込み、その家、その土地の味に育てる。神事として酒造りを伝える神社は、いまも50数社あるとされる（国税庁の調査報告）。</p>
        <p>しかし1899年（明治32年）に自家用の酒造りが原則として禁じられると（国税庁の調査報告所収の論評による。沖縄の一部では大正期まで認められていたとされる）、どぶろくは日常から遠ざかった。造り手が減れば、レシピも技も途絶える。<a href="hanamoto.html">花酛（はなもと）</a>のように、長く忘れられていた製法もある。</p>
        <h3 class="sub-h tight">なぜ、いま<span class="accent">増えている</span>のか</h3>
        <p>国内向けの清酒の新しい製造免許は、需給調整の規定（酒税法第10条第11号）があるため、取得がきわめて難しいとされる（輸出用に限った清酒の製造免許は別にある）。清酒には年60キロリットルという最低製造数量の基準もある。いっぽう「その他の醸造酒」の最低製造数量は年6キロリットル（酒税法第7条）で、条件を満たせば新しく免許を得る道がある。<strong>「その他の醸造酒」の免許を取ることが、新しい造り手の現実的な入口だった</strong>。こさないどぶろくも、副原料を使って清酒の定義から外れる酒も、ここに入る。</p>
        <p>そしてこの枠には、もうひとつの自由がついてくる。清酒の定義から外れる以上、<strong>米と米麹以外のものを使ってもかまわない</strong>。ホップ、果実、茶葉、ハーブ、スパイス——副原料を自由に選べる。制度上の制約から始まった選択が、結果として表現の幅を一気に押し広げた。成り立ちの全体像は<a href="craftsake-towa.html">クラフトサケとは</a>で紹介している。農家民宿などの「どぶろく特区」については、下のよくある質問で触れる。</p>
        <div class="callout">
          <div class="callout__label">編集部より</div>
          <p>どぶろくの歴史や地域の慣習には、文献・伝承にもとづく部分が多く、細部には諸説あります。本記事は公的資料と、収録蔵の公式情報をもとに構成しています。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("09", "IN SAKETTO / どぶろくを探す")}
      <div class="prose">
        <h2 class="sub-h">米と麹だけの、<span class="accent">まっすぐな一杯</span>。</h2>
        <p>saketto では、副原料を使わず米と麹だけで醸したものを「<strong>古典どぶろく</strong>」として分類している。ここには、東京駅のエキナカで醸す<a href="../brewery/tokyo-station.html">東京駅酒造場</a>、大阪の<a href="../brewery/heiwa-namba.html">平和どぶろく難波醸造所</a>と日本橋の<a href="../brewery/heiwa-kabutocho.html">兜町醸造所</a>、岩手・遠野の<a href="../brewery/nondo.html">nondo</a>、福島・小高の<a href="../brewery/pukupuku.html">ぷくぷく醸造</a>、滋賀の糀屋<a href="../brewery/happy-taro.html">ハッピー太郎醸造所</a>などが並ぶ。</p>
        <p>いっぽうで、ホップや果実を使ったどぶろくも数多い。<a href="../brewery/ine-to-agave.html">稲とアガベ</a>の「<a href="../brand/ine-to-agave-12.html">DOBUROKU ホップ</a>」、<a href="../brewery/lagoon.html">LAGOON BREWERY</a>の「<a href="../brand/lagoon-3.html">酔いどれメロン ドブロク</a>」などがその例だ。<strong>こさないことだけが共通で、あとは自由</strong>——どぶろくというジャンルの広さが、そのまま棚に並んでいる。買える場所は<a href="doko-de-kaeru.html">どこで買える？</a>に、造っている蔵で飲める店は<a href="nomeru-kura.html">クラフトサケが飲める醸造所</a>にまとめている。</p>
        <div class="pill-links">
          <a href="../genre/">ジャンル「古典どぶろく」から<span class="arr">→</span></a>
          <a href="../subingredients/">副原料から探す<span class="arr">→</span></a>
          <a href="../brewery/">蔵から探す<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("10", "FAQ / よくある質問")}
      <div class="prose">
        <h3 class="sub-h tight">どぶろくとにごり酒、<span class="accent">日本酒</span>なのはどっち？</h3>
        <p>にごり酒です。にごり酒はもろみを目の粗い布などで粗くこした清酒（日本酒）で、どぶろくはこす工程が無いため、酒税法上は「その他の醸造酒」に分類されます。ラベルの品目で見分けられます。くわしくは<a href="#nigori">にごり酒との違い</a>へ。</p>
        <h3 class="sub-h tight">どぶろくと甘酒は、<span class="accent">違うもの</span>？</h3>
        <p>別のものです。米麹の甘酒は、麹で米を糖化しただけでアルコール度数1%未満（農林水産省）の飲みもの。どぶろくは酵母がアルコール発酵まで進めたお酒です。酒粕の甘酒には、酒粕のアルコールが残ることがあります。くわしくは<a href="#amazake">甘酒との違い</a>へ。</p>
        <h3 class="sub-h tight">どぶろくとマッコリは、<span class="accent">同じ</span>？</h3>
        <p>似ていますが、同じではありません。マッコリは韓国の濁り酒で、麹（ヌルクなど）の種類、もろみを粗くこして水で割る造り、日本での区分（リキュールとして売られるものがある）が、どぶろくと違います。くわしくは<a href="#makgeolli">マッコリとの違い</a>へ。</p>
        <h3 class="sub-h tight">どぶろくは、日本酒より<span class="accent">強い</span>？</h3>
        <p>商品によります。多いのは11〜14度で、日本酒より少し軽めです。7〜9度の軽いものもあり、saketto に収録しているどぶろくでいちばん高いものは{abv_hi}度です。なお「その他の醸造酒」は、酒税法上アルコール分20度未満と決められています。銘柄ごとの度数は<a href="doburoku-dosuu.html">どぶろくの度数は何度？</a>に低い順で並べています。</p>
        <h3 class="sub-h tight">どんな<span class="accent">味</span>がする？</h3>
        <p>甘酒のような甘口から、ヨーグルトのような酸味のあるもの、発泡するものまでさまざまです。米粒が残る、とろりとした口当たりが共通点です。くわしくは上の「味わいと造り」へ。</p>
        <h3 class="sub-h tight">どぶろくを<span class="accent">家で造って</span>もいい？</h3>
        <p>いいえ。家庭で造ることは法律で禁じられています。製造免許を受けずに、アルコール分1度以上の酒や、酒母・もろみを造ると、酒税法違反になります（10年以下の拘禁刑または100万円以下の罰金）。梅酒づくりのような例外は、自分で飲むために、課税済みのアルコール分20度以上の酒に梅などを漬ける場合に限られます。米・麦などの穀類やそのこうじ、ぶどうなどは混ぜられず、漬けたあとに発酵させることも、販売することもできません（国税庁）。くわしくは<a href="doburoku-jikasei.html">どぶろくを家で作ると違法？</a>へ。</p>
        <h3 class="sub-h tight">どぶろく特区とは？</h3>
        <p>構造改革特別区域法の特例です。国の認定を受けた特区の中で、農家民宿などを営む農業者が、自ら生産した米（これに準ずるものを含む）でこさない濁酒を自分の製造場で造る場合に、年6キロリットルの最低製造数量が適用されません。製造免許は必要です。全国の一覧は<a href="doburoku-tokku.html">どぶろく特区とは</a>へ。</p>
        <h3 class="sub-h tight">開けるときに<span class="accent">吹きこぼれ</span>ませんか？</h3>
        <p>生タイプや活性タイプは瓶内で発酵が続いていることがあり、勢いよく噴き出すことがあります。<strong>よく冷やし、瓶を立てたまま、栓を少しずつ開けてはガスを逃がす</strong>——これを数回くり返すのが基本です。シンクの上で開けると安心です。商品に開け方の案内があれば、それに従ってください。くわしくは<a href="doburoku-hozon.html">どぶろくの開け方・保存方法・賞味期限</a>へ。</p>
        <h3 class="sub-h tight">どこで<span class="accent">買え</span>ますか？</h3>
        <p>酒販店、蔵の直売所や公式の通販、ネット通販、ふるさと納税などで買えます。入口ごとの違いは<a href="doko-de-kaeru.html">クラフトサケはどこで買える？</a>にまとめています。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("11", "READ ON / もっと味わう")}
      <div class="prose">
        <p>どぶろくの原点にある製法や、麹だけで醸す酒、クラフトサケという枠組みそのものも知れば、一杯の奥行きがさらに増す。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="hanamoto.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">花酛（はなもと）とは</div>
          </a>
          <a href="zenkoji.html">
            <div class="readmore__k">DEEP</div>
            <div class="readmore__t">全麹酒とは</div>
          </a>
          <a href="craftsake-towa.html">
            <div class="readmore__k">KNOW</div>
            <div class="readmore__t">クラフトサケとは</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("どぶろくとは？にごり酒・甘酒・マッコリとの違いを表で解説",
                     "どぶろくは、もろみをこさずに仕上げた米の酒（酒税法上は「その他の醸造酒」）。にごり酒は粗くこした日本酒、米麹の甘酒はアルコール1%未満でお酒ではなく、マッコリは韓国の濁り酒。違いを比較表とラベルの見分け方で解説します。",
                     "/guide/doburoku.html", "article")
    html += masthead(article_masthead_label("doburoku"), "A Field Guide")
    html += article_crumbs("doburoku")
    html += hero(
        article_eyebrow("doburoku"),
        'どぶろくとは。<br><span class="accent">こさない</span>という選択。',
        "白く濁った米の酒。にごり酒や甘酒、マッコリとはどう違う？「こさない」一工程から、味わい、造り方、飲み方まで。")
    html += body
    html += footer()
    return html


def build_doko_de_kaeru():
    # ふるさと納税の確認済み蔵。直書きすると furusato_data の更新から取り残されるので導出する
    import furusato_data
    _fur_slugs = furusato_data.all_confirmed_slugs()
    _fur_links = "、".join(
        f'{by_slug(s)["prefecture"]}{by_slug(s)["city"]}の<a href="../brewery/{s}.html">{by_slug(s)["name"]}</a>'
        for s in _fur_slugs[:5])
    _fur_n = len(_fur_slugs)

    ch_terms = term_grid([
        ("蔵の公式オンラインショップ", "OFFICIAL EC", "いちばん確実で、品揃えも最新。Shopify・BASE・STORES などで蔵が直接運営する。限定品はここにしか出ないことが多い。"),
        ("通販モール", "ONLINE MALL", "楽天市場やYahoo!ショッピング、Amazonに出店する酒販店経由。ポイントが使え、まとめ買いしやすい。ただし取扱いは蔵によって大きく差があり、同じ銘柄でもモールによって扱いが違う。"),
        ("ふるさと納税", "FURUSATO", "蔵のある自治体への寄附の返礼品。実質負担を抑えて手に入る。数量限定・季節限定が多く、通年で出ているとは限らない。"),
        ("店頭・蔵併設", "IN STORE", "醸造所併設のタップルームや酒販店。搾りたての生など、輸送に向かない酒はここでしか飲めない・買えない。"),
    ])

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "THE PROBLEM / なぜ見つからないのか")}
      <div class="prose">
        <p class="lead">クラフトサケは、<span class="accent">探し方にコツがいる</span>。多くの蔵は大量生産を前提としない小さな仕込みを重ね、要冷蔵の生酒が主流で、季節限定も多い。<strong>全国のスーパーに並べるための酒ではない</strong>のだ。</p>
        <p>だから、経路ごとの性格を知っているかどうかで、目当ての一本に届く確率がはっきり変わる。どこを見れば出会えて、どこには最初から並ばないのか——その地図さえ持っていれば、探すこと自体が楽しくなる。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "FOUR CHANNELS / 4つの入口")}
      <div class="prose">
        <h2 class="sub-h">買える場所は、<span class="accent">大きく4つ</span>。</h2>
        <p>クラフトサケの入手経路は、性格の違う4つに整理できる。どれが優れているという話ではなく、<strong>探しているものによって正解が変わる</strong>。</p>
      </div>
      {ch_terms}
      <div class="prose">
        <p>ざっくり言えば、<strong>確実さと品揃えなら公式ショップ、手軽さとポイントなら通販モール、お得さならふるさと納税、そこでしか出会えない一杯なら店頭</strong>。以下、それぞれの使いどころを見ていく。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("03", "OFFICIAL / 蔵の公式ショップ")}
      <div class="prose">
        <h2 class="sub-h">迷ったら、<span class="accent">蔵に直接</span>。</h2>
        <p>もっとも確実なのが、蔵が自分で運営するオンラインショップだ。<strong>新商品・限定ロットは真っ先にここへ出る</strong>。造り手が書いた原材料や仕込みの説明を読めるのも、公式ならではの価値だ。</p>
        <p>saketto が収録{S['breweries']}蔵の全銘柄を実際に検索して調べたところ、<strong>通販モールでの取扱いを確認できなかった蔵が{B['breweries_without_shop']}あった</strong>。{_no_shop_examples()}などがそうだ。<strong>「モールで見つからない＝手に入らない」ではない</strong>。蔵の名前で公式サイトを開くのが近道になる。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("04", "MALL / 通販モールという近道")}
      <div class="prose">
        <h2 class="sub-h">出ている蔵は、<span class="accent">かなり出ている</span>。</h2>
        <p>楽天市場などのモールには、クラフトサケを積極的に扱う酒販店がいる。ポイントが使え、他の買いものとまとめられるのが利点だ。ただし<strong>取扱いの濃淡が激しい</strong>。{_many_shop_examples()}のように多数の銘柄が並ぶ蔵がある一方、1本も出ていない蔵も珍しくない。</p>
        <p>検索でつまずきやすいのが<strong>商品名の表記ゆれ</strong>だ。蔵の公式名と販売店のつけ方が違うことがよくある。語順や英字・かなが入れ替わっていたり、醸造年度やロット番号が足されていたりする。<strong>銘柄名だけで出てこないときは、蔵の名前と組み合わせて検索し直す</strong>——これだけで見つかることが多い。</p>
        <div class="callout">
          <div class="callout__label">saketto の使い方</div>
          <p>収録している各銘柄のページには、実際に購入できることを確認できたものだけ購入リンクを置いています。<strong>買えない銘柄にボタンは出しません</strong>。リンクが無い銘柄は、公式ショップか店頭を当たるのが確実です。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("05", "FURUSATO / ふるさと納税で手に入れる")}
      <div class="prose">
        <h2 class="sub-h">寄附という、<span class="accent">もうひとつの買い方</span>。</h2>
        <p>意外と知られていないのが、ふるさと納税の返礼品にクラフトサケが並んでいることだ。蔵のある自治体に寄附すると、返礼品として届く。<strong>新しい蔵ほど地域と結びついて立ち上がっているため、この経路と相性がいい</strong>。</p>
        <p>saketto が公式に確認できた範囲では、{_fur_links}をはじめ、<strong>計{_fur_n}蔵</strong>の返礼品の出品を確認できている。<strong>通販モールには出ていないのに、ふるさと納税でだけ買える銘柄もある</strong>ので、見落とさないでほしい。制度のきほんや申し込みの流れは<a href="furusato.html">ふるさと納税の解説記事</a>にまとめた。</p>
        <div class="pill-links">
          <a href="../furusato/">ふるさと納税で探す<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("06", "IN STORE / そこでしか飲めない酒")}
      <div class="prose">
        <h2 class="sub-h">運ばない、という<span class="accent">選択</span>。</h2>
        <p>クラフトサケには、<strong>意図的に流通させない酒</strong>がある。搾ったばかりの生、瓶内で発酵が進む活性タイプ——輸送や保管で品質が変わってしまうものは、醸造所併設の店やタップルームでしか出さない蔵がある。</p>
        <p>たとえば東京駅のエキナカで醸す<a href="../brewery/tokyo-station.html">東京駅酒造場</a>、大阪タカシマヤ地下の<a href="../brewery/heiwa-namba.html">平和どぶろく難波醸造所</a>と日本橋兜町の<a href="../brewery/heiwa-kabutocho.html">兜町醸造所</a>、仙台駅構内の約3.4坪で、8Lタンクの超小仕込みを毎日重ねる<a href="../brewery/fermenteria.html">Fermenteria</a>。神戸の<a href="../brewery/hakutsuru-sakecraft.html">HAKUTSURU SAKE CRAFT</a>は、ナンバリングされたシリーズが各回本数限定で、公式の発表では白鶴酒造資料館で販売される。<strong>「買えない」のではなく、「その場所へ行って出会う酒」として設計されている</strong>。旅の目的地にする価値がある。訪ねて飲める蔵の一覧は<a href="nomeru-kura.html">クラフトサケが飲める醸造所</a>へ。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("07", "TIMING / 出会うタイミング")}
      <div class="prose">
        <h2 class="sub-h">買える場所より、<span class="accent">買える時期</span>。</h2>
        <p>チャネルを押さえても、まだ半分だ。クラフトサケには<strong>「いつ出るか」という軸</strong>がある。ここを知らないと、目当ての銘柄をいつまでも追いかけることになる。</p>
        <p>多くの蔵は<strong>年に一度だけ仕込む銘柄</strong>を持っている。副原料が農産物である以上、原料が採れる時期にしか造れないからだ。苺の酒は春、ぶどうや梨の酒は秋、柑橘の酒は冬——旬を外すと、次は一年後になる。「売り切れ」の表示は、その年の分が終わったという意味であることが多い。</p>
        <p>そして<strong>発売の告知は、たいてい蔵のSNSが最速</strong>だ。オンラインショップに並ぶ前に予告が出て、公開と同時に売り切れる銘柄もある。人気の蔵ほどこの傾向が強い。<strong>気になる蔵ができたら、まずSNSと入荷通知の登録</strong>——これが遠回りに見えていちばん近い。</p>
        <p>逆に、<strong>通年で手に入る定番銘柄</strong>もある。蔵が年間を通して仕込む看板の一本は、比較的いつでも買える。まずは定番で蔵の味を知り、限定品はタイミングが合ったときに——という付き合い方なら、追いかける気疲れがない。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("08", "SHOPS / 街の酒屋という近道")}
      <div class="prose">
        <h2 class="sub-h">くわしい<span class="accent">一軒</span>を見つける。</h2>
        <p>オンラインの話が続いたが、<strong>街の酒販店</strong>という入口を忘れてはいけない。むしろ慣れてくるほど、この経路の価値がわかってくる。</p>
        <p>クラフトサケを扱うのは、たいてい<strong>地酒やクラフトビールに強い個人経営の酒屋</strong>だ。大型店やスーパーではまず見かけない。こうした店は蔵と直接つながっていることが多く、<strong>限定ロットが少量だけ入る</strong>ことがある。オンラインに出る前に店頭で売り切れる銘柄も珍しくない。</p>
        <p>実店舗の最大の利点は<strong>相談できること</strong>だ。「ビールが好きなんですが」「甘くないものを」——そう伝えれば、棚から一本選んでくれる。ラベルの情報だけでは分からない、開けたときの印象や飲み頃を教えてもらえる。<strong>好みを覚えてもらえれば、入荷時に声をかけてもらえる</strong>こともある。</p>
        <p>探し方は単純で、<strong>蔵の公式サイトの「取扱店」ページを見る</strong>のが確実だ。蔵によっては取扱店の一覧を公開している。自分の生活圏に一軒あるかどうかで、クラフトサケとの付き合い方はかなり変わる。</p>
        <p>もうひとつの入口が<strong>飲食店</strong>だ。クラフトサケを置く居酒屋やバー、レストランが少しずつ増えている。買う前に飲んで確かめられるのは大きな利点で、しかも一杯単位なら気軽に何種類も試せる。<strong>店で気に入った銘柄を、あとから瓶で買う</strong>——この順番なら失敗がない。醸造所に併設された店なら、その場でしか出さない搾りたてに出会えることもある。</p>
        <p>イベントという手もある。クラフトサケの造り手が集まる催しが各地で開かれており、<strong>複数の蔵を一度に飲み比べられる</strong>。造り手本人が注いでくれることも多く、その場で疑問を聞ける。「どの蔵から入ればいいか分からない」という段階の人にとって、これ以上効率のいい入口はない。開催情報は各蔵や協会の告知で流れる。</p>
        <p>結局のところ、探し方に唯一の正解はない。大事なのは、見つからなかったときに「売っていない」と結論しないことだ。<strong>経路を変えれば、たいていの酒はどこかで買える</strong>。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("09", "REALITY / 実際に、どれだけ買えるのか")}
      <div class="prose">
        <h2 class="sub-h">{S['brands']}銘柄を、<span class="accent">全部検索</span>してみた。</h2>
        <p>「クラフトサケは手に入りにくい」とよく言われる。では実際どれくらいなのか。saketto では収録している<strong>{S['brands']}銘柄すべてを通販モールで実際に検索し、購入できる出品があるかを一件ずつ確認</strong>している。見るのは楽天市場・Yahoo!ショッピング・Amazonの3つ{_amazon_todo_note()}。銘柄名だけでなく蔵名でも検索し、その蔵の出品を一覧して突き合わせる方法をとっている。</p>
        <p>結果は、<strong>購入リンクを出せたのが{B['buyable']}銘柄</strong>。全体の約{round(B['buyable'] * 10 / S['brands'])}割である。残る{B['not_buyable']}銘柄については、確認した時点で取扱いが見つからなかった。<strong>収録の半分以上は、通販モールでは買えない</strong>——これがこのジャンルの現実だ。</p>
        <p>蔵の単位で見ると、さらにはっきりする。<strong>{S['breweries']}蔵のうち{B['breweries_without_shop']}蔵は、通販モールでの取扱いを一件も確認できなかった</strong>。自社ECと店頭だけで売る方針の蔵、要冷蔵の生酒しか造っていない蔵、そもそも醸造所併設の店でしか出さない蔵。<strong>買えないのではなく、売り方がそういう設計になっている</strong>のだ。</p>
        <p>だからこそ、この記事で挙げた入口を使い分ける意味がある。<strong>モールで見つからないことは、その酒が手に入らないことを意味しない</strong>。公式ショップへ回り、ふるさと納税を調べ、取扱店を探す。経路を変えれば道は開ける。</p>
        <div class="callout">
          <div class="callout__label">saketto の方針</div>
          <p>各銘柄ページには、<strong>実際に購入できる出品を確認できたものだけ</strong>購入リンクを置いています。「たぶん買えるだろう」で表示することはしません。リンクのない銘柄は、公式ショップか店頭を当たってください。調査は定期的にやり直しており、出品が復活すればリンクも戻ります。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("10", "TIPS / 買うときの注意点")}
      <div class="prose">
        <h2 class="sub-h tight">要冷蔵かどうかを、<span class="accent">必ず確認</span>する。</h2>
        <p>生タイプはクール便が前提です。常温便しか選べない販売ページでは、火入れ版かどうかを確かめてください。届いたらすぐ冷蔵庫へ。夏場の再配達は品質にひびきます。</p>
        <h2 class="sub-h tight">「売り切れ」は<span class="accent">終わり</span>ではない。</h2>
        <p>少量生産なので、公式ショップが品切れでも次のロットが仕込まれていることがよくあります。季節限定は翌年また登場します。入荷通知の登録や、蔵のSNSを追うのがいちばん早い方法です。</p>
        <h2 class="sub-h tight">見つけたときが、<span class="accent">買いどき</span>。</h2>
        <p>同じ銘柄でも醸造年度やロットで中身が変わります。「次でいいか」と思った一本が、次はもう別の設計になっていることも。気になったら、その場で確保するのが後悔しないコツです。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("11", "READ ON / 次の一本へ")}
      <div class="prose">
        <p>買い方がわかったら、あとは選ぶだけ。タイプ別のおすすめや、贈りものとしての選び方もあわせてどうぞ。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="osusume.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">おすすめ12選</div>
          </a>
          <a href="gift.html">
            <div class="readmore__k">CHOOSE</div>
            <div class="readmore__t">ギフトに贈るクラフトサケ</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("クラフトサケはどこで買える？ — 公式EC・通販・ふるさと納税・店頭の探し方",
                     "少量生産のクラフトサケを確実に手に入れるには。蔵の公式オンラインショップ、通販モール、ふるさと納税、店頭限定という4つの入口の違いと、要冷蔵・表記ゆれ・季節限定という壁の越え方を、収録蔵の公式情報をもとに解説します。",
                     "/guide/doko-de-kaeru.html", "article")
    html += masthead(article_masthead_label("doko-de-kaeru"), "A Field Guide")
    html += article_crumbs("doko-de-kaeru")
    html += hero(
        article_eyebrow("doko-de-kaeru"),
        'どこで買える？<br><span class="accent">4つの入口</span>を知る。',
        "近所の酒屋で見かけないのは、人気がないからではない。流通の量と経路が、そもそも違うからだ。")
    html += body
    html += footer()
    return html


def build_furusato_guide():
    """ふるさと納税×クラフトサケの解説記事。
    蔵の一覧・件数・寄附額はすべて furusato_data から導出する（直書きしない）。
    制度の説明は総務省の公表基準に基づく一般的な内容に留め、詳細は公的情報の確認を促す。"""
    slugs = FD.all_confirmed_slugs()
    n_kura = len(slugs)
    items_all = [i for s in slugs for i in FD.items_of(s)]
    live = [i for i in items_all if i.get("accepting", True)]
    yens = sorted(y for i in live if (y := i.get("yen")))
    yen_min, yen_max = (yens[0], yens[-1]) if yens else (0, 0)

    # ポータル別の取扱蔵数（受付中のみ）
    portal_rows = ""
    for p in FD.PORTAL_ORDER:
        cnt = sum(1 for s in slugs if p in FD.portals_of(s))
        if cnt:
            portal_rows += (f'<tr><td class="nm">{FD.PORTAL_NAMES[p]}</td>'
                            f'<td class="p">{cnt}蔵</td></tr>\n')

    # 蔵ごとの一覧（受付中の額帯・ポータル数・状況）
    kura_rows = ""
    for s in slugs:
        b = by_slug(s)
        band = FD.price_range(s)
        band_txt = (f"{band[0]:,}円" if band and band[0] == band[1]
                    else f"{band[0]:,}〜{band[1]:,}円" if band else "—")
        n_portal = len(FD.portals_of(s))
        status = "受付中" if FD.is_accepting(s) else "品切れ中"
        kura_rows += (
            f'<tr><td class="nm"><a href="../brewery/{s}.html">{b["name"]}</a></td>'
            f'<td>{FD.FURUSATO[s].get("city") or b["prefecture"]}</td>'
            f'<td class="p">{band_txt}</td>'
            f'<td>{f"{n_portal}ポータル" if n_portal else "—"}</td><td>{status}</td></tr>\n')

    ch_terms = term_grid([
        ("控除の仕組み", "TAX CREDIT", "寄附額のうち2,000円を超える部分が、収入や家族構成に応じた上限の範囲内で所得税・住民税から控除される制度。上限は総務省や各ポータルの目安表・シミュレーションで確認できる。"),
        ("ワンストップ特例", "ONE-STOP", "もともと確定申告が不要な給与所得者などで、1年の寄附先が5自治体以内なら、申請書の提出だけで確定申告なしに控除を受けられる仕組み。"),
        ("返礼品の基準", "STANDARD", "返礼品は「調達費が寄附額の3割以下」「地場産品」という総務省の基準の下で提供される。蔵の地元自治体だからこそ、その蔵の酒が返礼品に並ぶ。"),
        ("受付の変動", "AVAILABILITY", "クラフトサケは少量生産のため、返礼品も数量限定・季節限定が多い。品切れと再開がひんぱんに入れ替わる。"),
    ])

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "WHY / 寄附という買い方")}
      <div class="prose">
        <p class="lead">通販モールに出ていない酒が、<span class="accent">ふるさと納税</span>でだけ手に入ることがある。クラフトサケの蔵の多くは地域と結びついて立ち上がっており、蔵の地元自治体の返礼品にその酒が並ぶからだ。</p>
        <p>saketto が収録{S['breweries']}蔵の返礼品を一次ソースで確認したところ、<strong>{n_kura}蔵</strong>で返礼品の出品を確認できた。寄附額の目安は<strong>{yen_min:,}円から{yen_max:,}円</strong>。寄附は蔵の地元への直接の応援にもなる——飲み手にとっても造り手にとっても、うれしい買い方だ。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "SYSTEM / 制度のきほん")}
      <div class="prose">
        <h2 class="sub-h">2,000円の自己負担で、<span class="accent">地元の酒</span>が届く。</h2>
        <p>ふるさと納税は、応援したい自治体に寄附をすると、<strong>寄附額のうち2,000円を超える部分が所得税・住民税から控除される</strong>制度だ（収入・家族構成に応じた上限あり）。返礼品として地場産品を受け取れるため、上限の範囲内なら実質2,000円の負担で蔵の酒が手に入る計算になる。</p>
        <p>大切なのは<strong>自分の控除上限を先に知っておく</strong>こと。上限を超えた分は純粋な寄附（自己負担）になる。上限額は総務省のふるさと納税ポータルサイトや、各ポータルのシミュレーションで確認できる。</p>
      </div>
      {ch_terms}
      <div class="prose">
        <div class="callout">
          <div class="callout__label">制度の詳細は公的情報で</div>
          <p>ここに書いた仕組みは2026年12月時点の一般的な説明です。控除の条件・手続き・期限の詳細は、総務省のふるさと納税ポータルサイトと各自治体の案内を必ずご確認ください。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("03", "HOW / 申し込みの流れ")}
      <div class="prose">
        <h2 class="sub-h">流れは、<span class="accent">4ステップ</span>。</h2>
        <p><strong>① 控除上限を確認する</strong>——シミュレーションで自分の目安額を知る。<strong>② ポータルで申し込む</strong>——蔵のページから辿るか、ポータルで蔵名・銘柄名を検索して寄附する。<strong>③ 控除の手続き</strong>——ワンストップ特例の申請書を出すか、確定申告で寄附金控除を申告する。<strong>④ 返礼品を受け取る</strong>——クラフトサケは要冷蔵の生酒が多いので、受け取れる時期に申し込むのがコツだ。</p>
        <p>なお、<strong>酒類の返礼品は20歳以上のみ</strong>申し込める。ポータルの申込画面でも確認される。</p>
        <h2 class="sub-h">覚えておく期限は、<span class="accent">3つ</span>。</h2>
        <ul class="answer-list">
          <li><strong>12月31日まで — 支払いを終える</strong>　その年の控除に入るかどうかは、申し込んだ日ではなく、支払いが済んだ日で決まる。クレジットカードならその場で終わるが、払込票や現金書留は日数がかかることがある。</li>
          <li><strong>翌年1月10日まで — ワンストップ特例の申請書</strong>　寄附した自治体すべてに、この日までに届いている必要がある（必着）。間に合わなければ、確定申告で控除を受けられる。</li>
          <li><strong>翌年3月15日まで — 確定申告</strong>　ワンストップ特例を使わない人はこちら。寄附先が6自治体以上になった人も確定申告になる。</li>
        </ul>
        <p style="margin-top:1.4rem">間に合わせるのは支払いだけでよく、<strong>酒が届くのは年が明けてからでもかまわない</strong>。年末は発送が混み合い、受付を早めに締める自治体もある。年内に飲みたいなら、返礼品ページの発送時期を先に見ておくといい。</p>
        <p class="pick-imgnote">出典：<a href="https://www.soumu.go.jp/main_sosiki/jichi_zeisei/czaisei/czaisei_seido/furusato/mechanism/procedure.html" target="_blank" rel="noopener">総務省「ふるさと納税の流れ」</a>、<a href="https://www.furusato-tax.jp/about/due_date" target="_blank" rel="noopener">ふるさとチョイス「ふるさと納税の申込期限はいつまで？」</a>（2026年12月23日確認）</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("04", "DATA / 確認できている蔵")}
      <div class="prose">
        <h2 class="sub-h">一次ソース確認済み、<span class="accent">{n_kura}蔵</span>。</h2>
        <p>saketto では、返礼品ページのURLまで実際に開いて確認できたものだけを掲載している。現在確認できているのは次の{n_kura}蔵。寄附額は{yen_min:,}円からで、2万円未満の返礼品もある（額・受付状況は{FD.CHECKED_LABEL}の確認。さとふる・ANAのふるさと納税の受付状況は、それ以前の確認。変動が早いので、最新はリンク先で確かめてほしい）。</p>
      </div>
      <div style="overflow-x:auto">
      <table class="cmp">
        <thead><tr><th>蔵</th><th>出品自治体</th><th>寄附額の目安</th><th>申し込めるポータル</th><th>状況</th></tr></thead>
        <tbody>
{kura_rows}        </tbody>
      </table>
      </div>
      <div class="prose">
        <div class="pill-links">
          <a href="../furusato/">ふるさと納税の返礼品を一覧で見る<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("05", "PORTAL / どのポータルで探すか")}
      <div class="prose">
        <h2 class="sub-h">同じ返礼品でも、<span class="accent">入口</span>はいくつもある。</h2>
        <p>ふるさと納税のポータルは複数あり、<strong>同じ蔵の返礼品が複数のポータルに並んでいる</strong>ことも多い。使い慣れた画面で選べばいい。いま申し込める蔵の数は次のとおり。</p>
      </div>
      <div style="overflow-x:auto">
      <table class="cmp">
        <thead><tr><th>ポータル</th><th>申し込める蔵</th></tr></thead>
        <tbody>
{portal_rows}        </tbody>
      </table>
      </div>
      <div class="prose">
        <p>どのポータルにどの返礼品があるかは、<a href="../furusato/">ふるさと納税ハブ</a>で蔵ごとにまとめている。ポータルを横断して見比べてから申し込むのが確実だ。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("06", "CAUTION / つまずきやすいところ")}
      <div class="prose">
        <h2 class="sub-h">品切れは、<span class="accent">ひんぱんに動く</span>。</h2>
        <p>クラフトサケの返礼品でいちばん多いつまずきは<strong>品切れ</strong>だ。少量生産ゆえに数量限定が基本で、受付と品切れが短いサイクルで入れ替わる。品切れでも受付が戻ることは珍しくないので、気になる蔵はときどき見に行ってほしい。</p>
        <p>もうひとつは<strong>受け取りのタイミング</strong>。多くが要冷蔵の生酒で、長期の不在にはあわせにくい。発送時期の記載を確認し、受け取れる時期に申し込むこと。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("07", "FAQ / よくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">実質2,000円って、<span class="accent">本当</span>ですか？</h2>
        <p>控除上限の範囲内で寄附した場合、自己負担は2,000円になります。ただし上限は収入や家族構成で大きく変わるため、先にシミュレーションで確認するのが前提です。上限を超えた分は控除されません。</p>
        <h2 class="sub-h tight">返礼品はどれくらいで<span class="accent">届き</span>ますか？</h2>
        <p>自治体・返礼品によってさまざまです。数量限定の酒は仕込みや瓶詰めのタイミングに合わせた発送になることもあります。各返礼品ページの発送時期の記載を確認してください。</p>
        <h2 class="sub-h tight">品切れの返礼品は、<span class="accent">もう買えない</span>のですか？</h2>
        <p>受付が再開されることは珍しくありません。saketto では品切れ中の返礼品も「品切れ中」と明記して掲載を続けています。再開を待つ間に、<a href="doko-de-kaeru.html">ほかの入手経路</a>を当たるのも手です。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("08", "NEXT / 次に読む")}
      <div class="prose">
        <h2 class="sub-h">寄附の先に、<span class="accent">蔵の物語</span>がある。</h2>
        <p>ふるさと納税は、蔵の地元とのつながりをいちばん感じられる買い方だ。寄附した蔵のページで、その土地でなぜ酒を醸すのかを読んでから開栓すると、一杯の味わいが変わってくる。</p>
        <div class="pill-links">
          <a href="../furusato/">返礼品の一覧を見る<span class="arr">→</span></a>
          <a href="../brewery/">蔵の物語を読む<span class="arr">→</span></a>
          <a href="doko-de-kaeru.html">ほかの買い方を知る<span class="arr">→</span></a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("ふるさと納税でクラフトサケを手に入れる — 確認済みの蔵と申し込みの流れ",
                     f"ふるさと納税の返礼品としてクラフトサケを受け取る方法。制度のきほん・申し込みの流れから、saketto が一次ソースで確認した{n_kura}蔵の返礼品、ポータル別の取扱、品切れ・要冷蔵の注意点まで。",
                     "/guide/furusato.html", "article")
    html += masthead(article_masthead_label("furusato"), "A Field Guide")
    html += article_crumbs("furusato")
    html += hero(
        article_eyebrow("furusato"),
        '寄附して、<br><span class="accent">蔵の地元</span>から届く。',
        f"通販モールに出ていない酒が、ふるさと納税でだけ手に入ることがある。saketto が一次ソースで確認できた{n_kura}蔵の返礼品と、制度のきほんをまとめた。")
    html += body
    html += footer()
    return html


def build_zenkoji():
    # 🔴 嘘ゼロ（2026-10-29 確認）
    #   酒税法 第3条第7号（清酒＝米、米こうじ及び水…こしたもの）https://laws.e-gov.go.jp/law/328AC0000000006
    #   麹100%だと日本酒と認められない・一般的な麹割合は約20%前後・「麴99%」：土田酒造 公式 https://tsuchidasake.jp/news/kouji992026/
    #   清酒の全麹は蒸米をほんの少量使う・麹歩合を上げると発酵が旺盛で酸が高く糖化が進みやすい：SAKE Street（専門メディア）
    #     https://sakestreet.com/ja/media/how-does-the-amount-of-rice-koji-and-water-affect-flavor-of-sake
    #   「十割麹」の呼び名・米麹だけの酒は「その他の醸造酒」の免許で造る（弥栄醸造 代表）：SAKE Street
    #     https://sakestreet.com/ja/media/pioneers-iyasaka-brewery-niigata ／代表の note https://note.com/ikko2535/n/n1c7b3b38e1e9
    #   特定名称の清酒は こうじ米の使用割合15%以上（上限の定めは見当たらない）：国税庁 https://www.nta.go.jp/taxes/sake/hyoji/seishu/gaiyo/02.htm
    #   泡盛は黒麹の全麹仕込み：JETRO https://www.jetro.go.jp/agriportal/pickup/awamori.html ／国税庁「酒類の表示に関する説明事項」（泡盛＝米こうじ〔黒こうじ菌〕及び水）
    #   国菌（2006年10月 日本醸造学会）：https://www.jozo.or.jp/gakkai/kokkin20/
    #   書かないこと：「磨きすぎると麹菌が繁殖しにくい」（出典なし）／精米歩合の件数の直書き／「全量麹仕込み」が全麹と同義という断定
    from gen_axes_pages import brands_in_genre as _in_genre
    fk = [(b, nm, href) for b in _BREWERIES for nm, href in _in_genre(b, "full-koji")]
    fk_html = "".join(f'<li><a href="{href}">{nm}</a>（<a href="../brewery/{b["slug"]}.html">{b["name"]}</a>・{b["prefecture"]}）</li>'
                      for b, nm, href in fk)

    cmp_rows = [
        ("ふつうの日本酒", "約2割前後", "使う（米の大半）", "清酒（日本酒）"),
        ("全麹仕込みの日本酒", "ほぼすべて（例：99%）", "<strong>ほんの少し使う</strong>", "清酒（日本酒）"),
        ("全麹酒・十割麹酒", "<strong>100%</strong>", "使わない", "その他の醸造酒"),
    ]
    cmp_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="麹の割合">{b}</td><td data-label="麹にしない米（掛米）">{c}</td><td data-label="ラベルの品目">{d}</td></tr>\n'
                       for a, b, c, d in cmp_rows)

    koji_terms = term_grid([
        ("麹（こうじ）", "KOJI", "蒸した米に麹菌を生やしたもの。米のでんぷんを糖に変える酵素をつくる。"),
        ("掛米（かけまい）", "KAKEMAI", "麹にせず、蒸しただけで仕込みに加える米。ふつうの日本酒では米の大半がこれ。"),
        ("麹歩合（こうじぶあい）", "KOJI RATIO", "使う米のうち、麹にした米の割合。ふつうの日本酒は約2割前後。"),
        ("全麹・十割麹", "FULL KOJI", "麹歩合をほぼ、または完全に100%にする造り。弥栄醸造は十割そばにならって「十割麹」と呼ぶ。"),
    ])

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "WHAT IS / 全麹仕込みとは")}
      <div class="prose">
        <p class="lead">全麹仕込み（ぜんこうじじこみ）とは、酒の仕込みに使う米を、<span class="accent">すべて、またはほぼすべて麹にして</span>醸す造り方。ふつうの日本酒では麹にする米は全体の2割前後で、残りは蒸しただけの「掛米」だ。全麹では、この掛米をほとんど、あるいはまったく使わない。</p>
        <p>麹は、米のでんぷんを糖に変える酵素をつくる、酒造りの要だ。それを何倍も使うのだから、できる酒の性格も大きく変わる。専門メディアの SAKE Street は、麹の割合を増やすと発酵が旺盛になり、酸が高く、糖化も進みやすくなると解説している。<strong>酸や旨みの濃い、濃醇な酒になりやすい</strong>造りだ。</p>
        <p>よく聞かれることに、先に答えておく。</p>
        <ul class="answer-list">
          <li><strong>日本酒なの？</strong>　麹が<strong>100%</strong>だと日本酒（清酒）にはならず、「その他の醸造酒」になる。日本酒として売られている全麹仕込みは、掛米をほんの少しだけ使っている。</li>
          <li><strong>十割麹とは違う？</strong>　十割麹は、麹100%をはっきり示す呼び方。新潟の弥栄醸造が「十割そば」にならって使っている。「全麹」は、99%のように掛米をわずかに使うものにも使われる、少し広い言葉だ。</li>
          <li><strong>どんな味？</strong>　酸や旨みの濃い、濃醇な味になりやすいとされる。ただし軽やかに仕上げた銘柄もある。</li>
        </ul>
      </div>
      {koji_terms}
    </section>
{divider()}
    <section class="section">
{section_meta("02", "COMPARE / ふつうの日本酒との違い")}
      <div class="prose">
        <h2 class="sub-h">麹の割合で、<span class="accent">3つ</span>に分かれる。</h2>
        <p>同じ「全麹」でも、麹が99%か100%かで、法律上の区分が変わる。ふつうの日本酒と並べるとわかりやすい。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>種類</th><th>麹の割合</th><th>麹にしない米（掛米）</th><th>ラベルの品目</th></tr></thead>
          <tbody>
{cmp_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：酒税法 第3条第7号、土田酒造 公式ニュース（2026年10月16日）、SAKE Street。麹の割合は蔵や銘柄によって違います。</p>
    </section>
{divider()}
    <section class="section" id="seishu">
{section_meta("03", "THE LINE / なぜ100%だと日本酒にならない？")}
      <div class="prose">
        <h2 class="sub-h">99%なら日本酒、100%なら<span class="accent">その他の醸造酒</span>。</h2>
        <p>酒税法は清酒を「米、米こうじ及び水を原料として発酵させて、こしたもの」と定めている。<strong>「米」と「米こうじ」が別々の原料として並んでいる</strong>のがポイントだ。麹ももとは米だが、蔵や専門メディアは、麹にしない米を使わず麹だけで造った酒は、この定義にあたらないと説明している。</p>
        <p>たとえば群馬の土田酒造は、麹の割合を99%にした「Tsuchida 麴99%」について、公式サイトで「なぜ100％使わず99％に留めるのかというと、麹を100％にすると酒税法上の規制により日本酒として認められなくなるためです」と書いている。SAKE Street も、清酒と表示するには米を原料に含める必要があるため、全麹仕込みでも麹ではない蒸米を少しだけ使う、と解説している。</p>
        <p>逆に、麹100%を選んだ蔵は、日本酒ではなく<strong>「その他の醸造酒」</strong>の免許で造る。新潟・柏崎の{kura_link("iyasaka")}の代表は、米麹だけの酒は日本酒（清酒）を名乗れない代わりに「その他の醸造酒」の免許で造ることができる、と話している（SAKE Street）。日本酒の免許との関係は<a href="craftsake-towa.html">クラフトサケとは</a>で説明している。</p>
        <h3 class="sub-h tight">純米酒の条件にも、麹の<span class="accent">上限はない</span></h3>
        <p>国税庁の表示基準では、純米酒や吟醸酒などの「特定名称」を名乗るには、麹にした米の割合が<strong>15%以上</strong>であることが条件だ。上限は定められていない。麹を増やすこと自体は日本酒の造りの範囲で、ぶつかるのは「米を原料に含める」という定義のほうだ。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("04", "TASTE / 味と、手間")}
      <div class="prose">
        <h2 class="sub-h">濃くなりやすいが、<span class="accent">重いとは限らない</span>。</h2>
        <p>麹の割合を増やすと、酵素や麹由来の成分がそれだけ多く仕込みに入る。弥栄醸造を紹介した SAKE Street の記事は、麹の割合が多いと酸味や旨みの強い濃醇な酒になると書いている。土田酒造も「麴99%」の味を「麹由来の旨味ある甘酸っぱさ」と説明している。</p>
        <p>ただ、全部が重い酒というわけではない。弥栄醸造の「ITTEKI」について、販売店の長谷川屋は「十割麹酒というと、重たく濃醇な酒を連想する方も多いかと思われますが、むしろ味わいには軽めの印象を受けます。」と紹介している。<strong>麹の割合は味の方向を決める要素のひとつで、仕上がりは蔵の設計しだい</strong>だ。</p>
        <h3 class="sub-h tight">麹づくりの量が、<span class="accent">5倍</span>になる</h3>
        <p>麹づくり（製麹）は、蒸した米に麹菌を生やし、温度と湿度を細かく見ながら育てる、手のかかる工程だ。ふつうの日本酒が米の2割ほどを麹にするところを全量麹にすれば、<strong>麹にする米は単純に計算して5倍</strong>になる。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("05", "AWAMORI / 泡盛も全麹")}
      <div class="prose">
        <h2 class="sub-h">沖縄の泡盛は、昔から<span class="accent">全麹仕込み</span>。</h2>
        <p>全麹は新しい発明ではない。沖縄の<strong>泡盛</strong>は、黒麹菌でつくった米麹と水だけで仕込み、蒸留する酒で、JETRO も泡盛の製法を「全麹仕込み」と説明している。国税庁の表示の資料でも、泡盛は「米こうじ（黒こうじ菌を用いたものに限る。）及び水を原料として」造るものとされている。</p>
        <p>麹菌には、日本酒によく使う<strong>黄麹</strong>、焼酎に多い<strong>白麹</strong>、泡盛の<strong>黒麹</strong>がある。白麹と黒麹はクエン酸を多くつくるので、酒に酸味が出る。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("06", "IN SAKETTO / 全麹の一本を探す")}
      <div class="prose">
        <h2 class="sub-h">saketto で出会える、<span class="accent">麹だけの酒</span>。</h2>
        <p>saketto に収録しているクラフトサケのうち、全麹・十割麹の銘柄は{len(fk)}本。どれも日本酒（清酒）ではなく、多くは「その他の醸造酒」として造られている。</p>
        <ul class="answer-list">
          {fk_html}
        </ul>
        <p>{kura_link("iyasaka")}の「ITTEKI」は、代表の坂本さんが阿部酒造で委託醸造した最初の酒で、白米を使わず米麹だけで造っている（代表の note より）。{kura_link("pukupuku")}の「木桶発酵 全麹酒 雫取り」は、全麹に<a href="kioke.html">木桶仕込み</a>を重ねた高価格帯の一本だ（販売店の表示では品目は「その他醸造酒」）。滋賀の{kura_link("happy-taro")}は、公式に「全糀仕込み」と書く「やまのかみさん 大原の赤紫蘇」のほか、原材料が米麹と副原料だけのどぶろくを造っている。日本酒として造られた全麹仕込みなら、土田酒造の「Tsuchida 麴99%」のような例もある（saketto には未収録）。</p>
        <div class="pill-links">
          <a href="../genre/#g-full-koji">ジャンル「全麹酒」から<span class="arr">→</span></a>
          <a href="../brewery/iyasaka.html">弥栄醸造の銘柄<span class="arr">→</span></a>
          <a href="../brewery/pukupuku.html">ぷくぷく醸造の銘柄<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("07", "HOW TO DRINK / 飲み方")}
      <div class="prose">
        <h2 class="sub-h">濃いから、<span class="accent">少しずつ</span>。</h2>
        <p>甘みと酸の強い全麹の酒は、小さめのグラスで少しずつ飲むと味の変化を追いやすい。冷やして飲みはじめ、グラスの中で温度が上がるにつれて甘みや香りがどう開くかを見るのもいい。生の酒は要冷蔵のものが多いので、ラベルの保存方法を確かめておこう。温度や器の選び方は<a href="nomikata.html">飲み方・楽しみ方</a>にまとめている。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("08", "FAQ / よくある質問")}
      <div class="prose">
        <h3 class="sub-h tight">全麹仕込みのお酒は、日本酒ですか？</h3>
        <p>ラベルの品目が「清酒」なら日本酒です。麹を100%にすると清酒の定義にあたらず「その他の醸造酒」になるため、日本酒として売られている全麹仕込みは、掛米をほんの少し使っています（例：土田酒造「Tsuchida 麴99%」）。</p>
        <h3 class="sub-h tight">全麹・十割麹・麹100%は同じ意味ですか？</h3>
        <p>ほぼ同じ造りを指しますが、「全麹」は99%のように掛米をわずかに使う日本酒にも使われます。「十割麹」「麹100%」は、掛米をまったく使わないことをはっきり示す言い方です。100%かどうかは、ラベルの品目や蔵の説明で確かめてください。</p>
        <h3 class="sub-h tight">甘酒とは違うのですか？</h3>
        <p>違います。米麹の甘酒は、麹の酵素ででんぷんを糖に変えただけの飲みもので、アルコール発酵をしていません。全麹の酒は、麹でつくった糖を酵母がアルコールに変えたお酒です。詳しくは<a href="doburoku.html#amazake">どぶろくと甘酒の違い</a>で説明しています。</p>
        <h3 class="sub-h tight">全麹の酒は甘口ばかりですか？</h3>
        <p>麹の割合が多いと酸や旨みの濃い、濃醇な酒になりやすいとされますが、軽やかに仕上げた銘柄もあります。銘柄ページの公式の味の説明を参考にしてください。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("09", "READ ON / もっと味わう")}
      <div class="prose">
        <p>麹の力を突き詰めたのが全麹なら、器の力を借りるのが木桶仕込み、植物の力を借りるのが花酛だ。造りのことばを知るほど、一本の設計が読めるようになる。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="kioke.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">木桶仕込みとは</div>
          </a>
          <a href="craftsake-towa.html">
            <div class="readmore__k">KNOW</div>
            <div class="readmore__t">クラフトサケとは</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("全麹仕込みとは？日本酒との違い・麹100%が清酒にならない理由",
                     "全麹仕込みとは、仕込みに使う米をすべて（またはほぼすべて）麹にして醸す造り。ふつうの日本酒（麹は2割前後）との違いを表で整理し、麹100%だと日本酒にならない理由、味の特徴、泡盛との関係、saketto で買える全麹酒まで解説します。",
                     "/guide/zenkoji.html", "article")
    html += masthead(article_masthead_label("zenkoji"), "A Field Guide")
    html += article_crumbs("zenkoji")
    html += hero(
        article_eyebrow("zenkoji"),
        '全麹仕込みとは。<br>米を、<span class="accent">すべて麹に</span>。',
        "ふつうの日本酒なら2割ほどの麹を、ほぼ全量に。99%なら日本酒、100%なら「その他の醸造酒」。麹だけで醸す酒の仕組みと味を、公式情報から。")
    html += body
    html += footer()
    return html


def build_new_breweries():
    nb_terms = term_grid([
        ("その他の醸造酒免許", "OTHER BREWED LICENSE", "清酒の製造免許は新規取得がきわめて困難だが、こちらは条件を満たせば新設の道がある。新しい蔵の多くがこの免許で立ち上がる。"),
        ("マイクロ醸造所", "MICRO BREWERY", "小さな仕込みを重ねる醸造所。設備がコンパクトなぶん、街なかや駅構内にも設置できる。"),
        ("委託醸造", "CONTRACT BREWING", "自前の設備を持つ前に、既存の蔵に委託して醸す方式。ブランドを先に立ち上げ、のちに自社醸造へ移る蔵もある。"),
        ("クラフトサケブリュワリー協会", "ASSOCIATION", "2022年に発足した造り手の団体。「クラフトサケ」という呼称そのものを、造り手たちが定義した。"),
    ])

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "NOW / いま、何が起きているか")}
      <div class="prose">
        <p class="lead"><span class="accent">酒蔵が立つはずのなかった場所</span>に、いま次々と醸造所が生まれている。saketto が収録する蔵の開業年をならべると、その速さがはっきり見えてくる。</p>
        <p>収録{S['breweries']}蔵のうち、<strong>2024年以降に立ち上がった蔵が{S['since2024']}</strong>{('（うち開業準備中が' + str(S['pending_breweries']) + '）') if S['pending_breweries'] else ''}。半数以上が、ここ2〜3年に集中している計算になる。<strong>これは一過性のブームというより、酒づくりの入口が構造的に変わったということだ</strong>。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "WHY / なぜ増えているのか")}
      <div class="prose">
        <h2 class="sub-h">閉じた扉の、<span class="accent">横にあった扉</span>。</h2>
        <p>理由の中心にあるのは免許制度だ。清酒の新規免許がほぼ下りない一方、<strong>「その他の醸造酒」には新設の道が残されている</strong>——この一点の差が、参入の地図を書き換えた。制度の詳しい仕組みは<a href="craftsake-towa.html">クラフトサケとは</a>、こさない造りについては<a href="doburoku.html">どぶろくとは</a>で扱っている。</p>
        <p>ここで見たいのは、その扉をくぐった蔵が<strong>どこに立ったか</strong>だ。清酒の枠を出るという選択は、造りの自由と引き換えに、既存の酒蔵が積み上げてきた前提——広い敷地、大きなタンク、長い歴史——からも自由になることを意味した。<strong>身軽になった蔵は、これまで酒が生まれるはずのなかった場所へ降りていく</strong>。</p>
      </div>
      {nb_terms}
    </section>
{divider()}
    <section class="section">
{section_meta("03", "PLACE / 蔵が立つ場所が変わった")}
      <div class="prose">
        <h2 class="sub-h">酒蔵は、<span class="accent">街の中</span>へ。</h2>
        <p>設備が小さくて済むということは、立地の自由度が上がるということでもある。新しい蔵のリストを見ると、<strong>従来の酒蔵の常識からすると意外な場所</strong>が並ぶ。</p>
        <p>宮城の<a href="../brewery/fermenteria.html">Fermenteria</a>は仙台駅のエキナカで、東京の<a href="../brewery/tokyo-station.html">東京駅酒造場</a>は東京駅のエキナカで醸す。沖縄の<a href="../brewery/nomu.html">NOMU醸造所</a>はコザ一番街の商店街に、大阪の<a href="../brewery/adachi-noujo.html">足立農醸</a>は高槻の団地内に立つ。<a href="../brewery/heiwa-namba.html">平和どぶろく難波醸造所</a>が構えるのは、大阪タカシマヤの地下だ。<strong>造る場所と飲む場所が同じ</strong>——搾りたてをその場で出すという、これまでできなかった体験が成立している。訪ねて飲める蔵は<a href="nomeru-kura.html">クラフトサケが飲める醸造所</a>にまとめた。</p>
        <p>いっぽうで、地域に根ざす動きも強い。福岡県福智町の<a href="../brewery/amanosato.html">天郷醸造所</a>は町のクラフトサケ醸造者募集をきっかけに生まれ、佐渡島の<a href="../brewery/sakenova.html">SAKENOVA BREWERY</a>、新潟県柏崎市の集落に立つ<a href="../brewery/iyasaka.html">弥栄醸造</a>のように、<strong>土地の米と風景を前提にした蔵</strong>も続々と現れている。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("04", "TIMELINE / 開業年で読む")}
      <div class="prose">
        <h2 class="sub-h">2020年からの、<span class="accent">5年間</span>。</h2>
        <p>ここからは、生まれた順に並べ直してみる。世代の輪郭がはっきりする。山形のどぶろく専門の蔵元<a href="../brewery/sakata-hakko.html">酒田醗酵</a>（2007年）、滋賀の<a href="../brewery/happy-taro.html">ハッピー太郎醸造所</a>（2017年）や埼玉の<a href="../brewery/yamane.html">やまね酒造</a>（2019年）のような先行例はあるものの、収録蔵の多くは2020年以降に集まっている。なかでも<strong>2020〜2021年</strong>には、いまジャンルを牽引する蔵が集中して生まれた。福島・小高の<a href="../brewery/haccoba.html">haccoba</a>、秋田・男鹿の<a href="../brewery/ine-to-agave.html">稲とアガベ</a>、新潟・福島潟の<a href="../brewery/lagoon.html">LAGOON BREWERY</a>、福岡の<a href="../brewery/librom.html">LIBROM</a>、東京・浅草の<a href="../brewery/konohanano.html">木花之醸造所</a>——第一世代というべき蔵たちだ。</p>
        <p><strong>2022〜2023年</strong>は、その背中を追う世代。<a href="../brewery/pukupuku.html">ぷくぷく醸造</a>、岩手・遠野の<a href="../brewery/nondo.html">nondo</a>、岩手・紫波の<a href="../brewery/heiroku.html">平六醸造</a>、長崎・出島の<a href="../brewery/dejima-hosendo.html">でじま芳扇堂</a>。そして<strong>2024年以降</strong>になると、大手の参入（神戸の<a href="../brewery/hakutsuru-sakecraft.html">HAKUTSURU SAKE CRAFT</a>）や、駅・商店街・離島といった新しい立地が一気に増える。</p>
        <p>この5年で、<strong>クラフトサケは「一部の先進的な蔵の試み」から「毎年新しい蔵が生まれる領域」へ変わった</strong>。saketto が横断検索のデータベースをつくっているのも、追いかけきれない速さで銘柄が増えているからにほかならない。</p>
        <div class="pill-links">
          <a href="../brewery/">収録{S['breweries']}蔵を一覧で見る<span class="arr">→</span></a>
          <a href="../region/">地域から探す<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("05", "MAP / 地図で見る")}
      <div class="prose">
        <h2 class="sub-h">{S['prefectures']}の都道府県に、<span class="accent">散らばっている</span>。</h2>
        <p>saketto 収録の{S['breweries']}蔵{('（開業準備中の' + str(S['pending_breweries']) + '蔵を含む）') if S['pending_breweries'] else ''}を地域で数えると、分布に特徴が見えてくる。<strong>{S['region_breakdown']}</strong>。日本酒どころに偏るでもなく、都市に集まるでもなく、<strong>全国に薄く広がっている</strong>のがクラフトサケの特徴だ。</p>
        <p>複数の蔵がある都道府県は{S['multi_prefectures']}つ。<strong>{S['multi_pref_breakdown']}</strong>で、残りは1県1蔵。全体で{S['prefectures']}の都道府県にまたがっている計算になる。<strong>まだ空白の県のほうが多い</strong>ということでもあり、この地図はこれから埋まっていく余地が大きい。</p>
        <p>興味深いのは、既存の日本酒の勢力図とずれていることだ。酒どころとして知られる新潟に{S['pref_counts'].get('新潟県', 0)}蔵あるのは順当だが、<strong>東京に{S['pref_counts'].get('東京都', 0)}蔵</strong>というのは従来の酒蔵の分布では考えにくい。駅ナカや商店街に置ける小さな設備だからこそ、都心にも蔵が立つ。<strong>沖縄にクラフトサケの蔵がある</strong>のも、泡盛の島という前提を思えば新しい動きだ。</p>
        <p>そして福島に2蔵。どちらも震災の被害を受けた南相馬市小高区にある。<strong>地域の再生と酒づくりが結びついた例</strong>で、ここから始まった蔵がジャンル全体を牽引してきた。地図の上の点は、それぞれに理由を持って打たれている。</p>
        <div class="pill-links">
          <a href="../region/">地域から蔵を探す<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("06", "ASSOCIATION / 造り手たちの協会")}
      <div class="prose">
        <h2 class="sub-h">ばらばらではなく、<span class="accent">ジャンルとして</span>。</h2>
        <p>個々の蔵が別々に試行錯誤していた段階から、ひとつのジャンルとして名乗る段階へ——その転換点になったのが<strong>クラフトサケブリュワリー協会</strong>の発足だ。「クラフトサケ」という呼び名そのものが、造り手たち自身の手で定義されたことに意味がある。</p>
        <p>saketto が収録する{S['breweries']}蔵のうち、協会に加盟しているのは{S['assoc_breweries']}蔵。<strong>加盟していない蔵のほうが多い</strong>のは、この領域がまだ広がり続けている証拠でもある。大手酒造の実験的ブランドから、地域おこしとして始まった蔵、駅のエキナカに立つ小さな醸造所まで——出自も規模も動機もばらばらな造り手が、「米で自由に醸す」という一点でゆるやかにつながっている。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("07", "PROCESS / 蔵ができるまで")}
      <div class="prose">
        <h2 class="sub-h">思い立ってから、<span class="accent">一本目</span>まで。</h2>
        <p>新しい蔵はどうやって生まれるのか。収録蔵の歩みをたどると、いくつか共通する道筋が見えてくる。</p>
        <p>多くの造り手は、まず<strong>どこかで酒造りを学ぶ</strong>。既存の酒蔵で働く人もいれば、醸造を学べる学校に通う人、先行するクラフトサケの蔵で修業する人もいる。実際、先発の蔵で経験を積んだ人が独立して次の蔵を立ち上げる——という連鎖が、この数年で起きている。<strong>ジャンルそのものが人を育てはじめている</strong>ということだ。</p>
        <p>次が<strong>免許と場所</strong>。「その他の醸造酒」の免許を取り、設備を置ける物件を探す。ここで自治体が関わる例もある。福岡県福智町のように<strong>醸造者を公募した町</strong>があり、ふるさと納税の返礼品として販路が用意される例もある。<strong>酒蔵の誘致を地域おこしに結びつける動きが出てきている</strong>。</p>
        <p>設備が整うまでのあいだ、<strong>既存の蔵に委託して醸す</strong>造り手もいる。京都の<a href="../brewery/linne.html">LINNÉ</a>は複数の蔵に委託して銘柄を世に出し、新潟の<a href="../brewery/iyasaka.html">弥栄醸造</a>も阿部酒造への委託から始まった。大阪の<a href="../brewery/adachi-noujo.html">足立農醸</a>の「KOYOI」も委託醸造だ。<strong>回り道に見えて、資金と経験の両方を確保できる現実的な進め方</strong>である。</p>
        <p>そして一本目が出る。多くの場合、それは<strong>蔵の店頭と公式オンラインショップだけ</strong>で売られる。ここから評判が広がり、取扱う酒販店が増え、やがて通販モールにも並ぶようになる。<strong>saketto に載っている蔵にも、この道を通ってきたところが多い</strong>。</p>
        <p>この道のりを知っていると、<strong>新しい蔵の酒が「どこにも売っていない」理由</strong>も腑に落ちる。まだ流通に乗る段階まで来ていないだけで、隠しているわけでも品薄商法でもない。公式サイトを直接訪ねれば、たいてい買える。<strong>できたばかりの蔵ほど、造り手との距離が近い</strong>——それは新しさの不便ではなく、この時期にしか味わえない特権かもしれない。</p>
        <p>そしてこの近さは、長くは続かない。蔵が育ち、流通が広がれば、造り手は忙しくなる。いま公式サイトのメッセージに直接返信をくれる造り手も、数年後には同じようにはいかないだろう。<strong>ジャンルが立ち上がっていく途中に居合わせている</strong>——飲み手にとって、それ自体がひとつの体験だと言っていい。</p>
        <p>もっとも、すべての蔵が続くとは限らない。小さな醸造所の経営は楽ではなく、設備投資も人手も重くのしかかる。<strong>いま飲める一本が、来年も同じように買えるとは限らない</strong>。だからこそ、気になる蔵があるなら早めに一本。飲むことが、いちばん直接的な応援になる。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("08", "OUTBOUND / 国境を越えはじめた")}
      <div class="prose">
        <h2 class="sub-h">日本で生まれて、<span class="accent">世界へ</span>。</h2>
        <p>新しい蔵の動きは、国内だけにとどまっていない。<strong>立ち上がってまだ数年の蔵が、すでに海を渡っている</strong>。これは従来の酒蔵の歩みからすると、異例の速さだ。</p>
        <p>福島・小高の<a href="../brewery/haccoba.html">haccoba</a>は2025年に欧米への進出を開始した。米国ポートランドの「Sunflower Sake」、アムステルダムの「Restaurant Flore」、そしてベルリンの「Enter Sake Berlin」——アジア圏でもタイ、香港、シンガポール、台湾へ輸出している。<strong>創業2021年の蔵が、四年ほどで欧米の食卓に並んでいる</strong>。</p>
        <p>福岡の<a href="../brewery/librom.html">LIBROM</a>はさらに踏み込んだ。2023年にイタリア法人「LIBROM ITALY」を設立し、バルバレスコ地区で<strong>現地の米を使ったテスト醸造</strong>に取り組んでいる。日本の酒を輸出するのではなく、<strong>その土地の米でその土地の酒を醸す</strong>——ワインの産地でクラフトサケを造るという発想は、この酒が「日本の酒」という枠すら越えはじめていることを示している。</p>
        <p>岩手・遠野の<a href="../brewery/nondo.html">nondo</a>のように、世界最高峰のレストランに採用される例もある。そして新潟・佐渡の<a href="../brewery/sakenova.html">SAKENOVA BREWERY</a>は2025年、日本アカデミー賞のアフターパーティーで唯一の日本酒ブランドとして提供された。約500名が口にした計算になる。</p>
        <p><strong>なぜこれほど早く外へ出られるのか</strong>。ひとつには、クラフトサケが「日本酒」という既存カテゴリの外にあるからだろう。海外の飲み手にとって、これは比較対象のない新しい飲みものだ。ホップや果実を使った造りは、ワインやクラフトビールに親しんだ舌にも入りやすい。<strong>国内で「規格外」だったことが、国外では「新しい」に変わる</strong>——制度の外に出た酒が、そのまま国境の外へ出ていく構図になっている。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("09", "NEXT / これから")}
      <div class="prose">
        <h2 class="sub-h">まだ、<span class="accent">増えつづける</span>。</h2>
        <p>2026年に入っても新しい蔵の名前は増えている。茨城の<a href="../brewery/tsuchiura.html">土浦醸造</a>、愛媛の<a href="../brewery/kumakogen.html">久万高原醸造所</a>、大阪の<a href="../brewery/nikkoniko-taiyo.html">にっこにこ太陽酒造</a>、福岡の<a href="../brewery/tanjo.html">鍛醸</a>が加わった。<strong>この記事が古びるのは速い</strong>。saketto はそのつど一次ソースを確認して収録を更新している。</p>
        <p>新しい蔵の酒は、<strong>まず蔵の公式オンラインショップや店頭に出る</strong>ことが多い。通販モールに並ぶのは、そのあとになる。気になる蔵ができたら、公式サイトとSNSを直接追うのがいちばん早い。買い方のコツは<a href="doko-de-kaeru.html">どこで買える？</a>にまとめている。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("10", "FAQ / よくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">クラフトサケの蔵は、全国に<span class="accent">いくつ</span>ありますか？</h2>
        <p>明確な統計はありません。協会加盟蔵のほか、加盟せずに醸す蔵、大手酒造の実験ブランド、準備中の蔵まで含めると、線の引き方で数が変わるためです。saketto では一次ソースで確認できた蔵を収録しており、現在{S['breweries']}蔵を掲載しています。</p>
        <h2 class="sub-h tight">新しい蔵の酒は、<span class="accent">品質</span>が心配ではないですか？</h2>
        <p>多くの造り手は、既存の酒蔵での修業歴や醸造の専門教育を経て独立しています。また設備が小さいぶん一仕込みごとに細かく設計を変えられるため、むしろ攻めた造りに挑戦しやすいという利点があります。</p>
        <h2 class="sub-h tight">どの蔵から<span class="accent">飲めば</span>いいですか？</h2>
        <p>まずは入手しやすい第一世代の定番から入り、気に入った方向性（ホップ系・果実系・どぶろく系）を決めてから新しい蔵へ広げるのがおすすめです。タイプ別の入口は<a href="osusume.html">おすすめ12選</a>にまとめています。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("11", "READ ON / もっと知る")}
      <div class="prose">
        <p>新しい蔵が生まれる背景を知ると、一本の酒の後ろにある選択が見えてくる。ジャンルの成り立ちそのものも、あわせてどうぞ。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="craftsake-towa.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">クラフトサケとは</div>
          </a>
          <a href="doko-de-kaeru.html">
            <div class="readmore__k">CHOOSE</div>
            <div class="readmore__t">どこで買える？</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("いま生まれている、新しい蔵 — クラフトサケ醸造所が増えている理由",
                     f"駅構内、商店街、団地、離島。これまで酒蔵がなかった場所にクラフトサケの醸造所が次々と生まれている。saketto収録{S['breweries']}蔵の開業年から、免許制度・立地・協会という3つの視点でいま何が起きているのかを読み解きます。",
                     "/guide/new-breweries.html", "article")
    html += masthead(article_masthead_label("new-breweries"), "A Field Guide")
    html += article_crumbs("new-breweries")
    html += hero(
        article_eyebrow("new-breweries"),
        '新しい蔵が、<br><span class="accent">街の中</span>に立つ。',
        "駅のエキナカ、商店街のアーケード、団地の一角。酒蔵の常識が、この5年で書き換わった。")
    html += body
    html += footer()
    return html


# ────────────── 記事：クラフトサケが飲める醸造所 ──────────────
# 🔴 嘘ゼロ：本文の事実は visit_info（2026-10-28 に出典と突き合わせ済み）・breweries_master・breweries_brands にあるものだけ。
#    蔵の情報を直したら、visit_info と下の NOMERU_STORY の両方を見直すこと。

# 早見表の「場所」の列（どんな場所にあるか）
NOMERU_PLACE = {
    "konohanano": "浅草", "heiwa-kabutocho": "日本橋兜町", "tokyo-station": "東京駅 改札内",
    "ubu": "新橋 ニュー新橋ビル地下", "heiwa-namba": "大阪高島屋 地下1階", "adachi-noujo": "高槻 富田団地",
    "hakutsuru-sakecraft": "神戸 白鶴酒造資料館", "happy-taro": "長浜 湖のスコーレ",
    "haccoba": "南相馬 小高", "pukupuku": "南相馬 小高", "heiroku": "紫波 日詰平井邸",
    "mingura": "大船渡", "fermenteria": "仙台駅 1階", "ine-to-agave": "男鹿",
    "tsuchiura": "土浦駅そば", "yamane": "飯能 赤沢", "lagoon": "新潟 福島潟", "iyasaka": "柏崎",
    "librom": "福岡 高砂", "dejima-hosendo": "長崎 出島", "amanosato": "福智町",
    "tanjo": "久留米 中央町", "kofune": "大阪 大淀中", "hermitage-valley": "上勝町",
}

# 蔵ごとの紹介文（所在地・アクセスはカードの下に別に出すので、ここには書かない）
NOMERU_STORY = {
    "kofune": [
        "大阪市北区の大淀中に、2025年11月に開いた醸造所。ひとつの蔵の味を造るのではなく、<strong>複数の醸造家が設備を分け合い、それぞれの酒を造る</strong>。ハーブや香木、果実、コーヒーかすなど、日本酒では使わない素材の酒が並ぶ。",
        "併設の立ち呑みパブでは、<strong>タップから注ぐできたてのSAKE</strong>を飲める。昼は会社員、夜は醸造家というメンバーもいるため、酒場がにぎわう時間に、ガラス越しに麹造りや仕込みの様子を見られることがある（開業時の公式リリース）。",
    ],
    "tanjo": [
        "2026年11月、久留米市の中央町に開いた新しい蔵。体を鍛えるように酒造りを磨く、という思いを名前に込めた。白麹のどぶろく「Muscle Sake」や、仕込み水をハーブティーに替えた「香草」を造る。",
        "<strong>営業時間内は、店頭でお酒を買える</strong>。角打ちと営業の時間は、2026年12月26日の時点で「現在調整中」。酒造りや製麹の体験を通して、造り手と飲み手が交流する場にすることも掲げている。",
    ],
    "hermitage-valley": [
        "棚田の広がる上勝町で、町の米を使ってどぶろくを造る蔵。主力の「<a href=\"../brand/hermitage-valley-0.html\">どぶろく庵仁（あんじん）</a>」は毎月仕込むので、一年を通して新酒が出る。",
        "<strong>酒蔵の見学は要予約</strong>。金曜・土曜に開く併設の「Bar IRORI」では、<strong>一般には売っていない生どぶろく</strong>を飲める。",
    ],
    "konohanano": [
        "浅草で「国内外に誇れる名物の酒」を造ろうと、2020年に開いたどぶろく醸造所。若い醸造家が独立に向けて腕を磨く<strong>「新しい修行の場」</strong>という顔も持ち、3代目醸造長の「LAB」シリーズや、醸造スタッフの名を冠した「ねねRock」シリーズのように、造り手の個性がそのまま酒になっている。",
        "醸造所に併設した店「ALL (W)RIGHT -sake place-」では、自家醸造の酒のほか、<strong>100種以上の日本酒を和の肴と</strong>楽しめる。看板は米だけで醸す「<a href=\"../brand/konohanano-0.html\">ハナグモリ</a>」。ホップとハーブの「<a href=\"../brand/konohanano-4.html\">HAZY SAKE</a>」、鰹節の出汁で仕込む「<a href=\"../brand/konohanano-12.html\">出汁パンチ</a>」など、ほかでは見ない酒が多いのもこの蔵らしさだ（店に並ぶ酒は時期で変わる）。どぶろくは店で常時売っていて（売り切れの日もある）、<strong>営業時間内ならガラス越しに醸造の様子をいつでも眺められる</strong>。造りの話を聞きたいときは、醸造長が不在のこともあるので事前に問い合わせを。",
    ],
    "heiwa-kabutocho": [
        "和歌山で「紀土」を醸す平和酒造が、2022年に日本橋兜町に開いたどぶろくのブルワリーパブ。<strong>造り手がその場で、できたてのどぶろくを出してくれる</strong>。どぶろくは定番から期間限定まで常時5〜8種類ほど（平和酒造）。定番のプレーンのほか、黒豆・ホップ・小豆・フルーツなどを使ったどぶろくも造る（公式）。",
        "母体の「紀土」なども飲めるので、<strong>同じ蔵元のどぶろくと日本酒を飲み比べられる</strong>のがおもしろい。こした日本酒と、こさないどぶろくの違いを、舌で確かめられる。紀土・鶴梅・平和クラフトは、気に入ったボトルを買って帰れる。支払いはキャッシュレスのみで、現金は使えない。",
    ],
    "tokyo-station": [
        "2020年、JR東京駅の改札内・地下1階に生まれた蔵。公式は「世界でも例を見ないエキナカにある酒蔵」と紹介している。運営ははせがわ酒店で、醸造所とテイスティングバーを併設した「はせがわ酒店 グランスタ東京店」の中にある。",
        "ここでは<strong>完成から1週間ほどの時期に、生どぶろくを少量出している</strong>。瓶詰めの商品も同じ店で買える。マンゴーやリンゴ、桃といった季節のフルーツどぶろくは季節限定で、時期が変われば並ぶ味も変わる。見学ツアーの案内はないが、コンコース側からガラス越しにタンクが、広場側の小窓からは甑（こしき）が見える。改札の内側なので、<strong>駅を利用しないときは入場券が要る</strong>。",
    ],
    "ubu": [
        "ニュー新橋ビルの地下、カウンター7席の鮨屋「UBU」に併設された小さな醸造所（2024年12月開設、店は2025年1月開店）。公式は「新橋初の『その他の醸造酒』酒造免許を取得したマイクロブルワリー」と名乗る。店で醸した<strong>できたてのどぶろく・クラフトサケに、鮨や肴のおまかせを合わせる</strong>のがこの店のスタイルだ。",
        "使い方は二通りある。<strong>食事の時間帯は前日23時までの完全予約制</strong>で、<strong>後半のバーの時間帯は予約なしで入れる</strong>。じっくり食事と合わせる日と、仕事帰りに一杯だけの日で、使い分けられる。",
    ],
    "heiwa-namba": [
        "平和酒造が兜町に続く2つ目のどぶろくブルワリーパブとして、2025年4月に大阪高島屋の地下1階・西ゾーンに開いた。どぶろくを店内で醸造し、できたてを出す（大阪高島屋公式）。定番のプレーンに加えて、難波限定の仕込みや、季節の素材を合わせたどぶろくもある（平和酒造）。取材記事（Sake World、2025年4月）では、桜や抹茶を使ったものが紹介されている。",
        "兜町と同じく、母体の「紀土」なども飲める。<strong>百貨店での買い物のついでに、できたてのどぶろくを一杯</strong>という寄り方ができる。物販コーナーでは店内で瓶詰めしたどぶろくも買え、飲食より早い時間から開いている。支払いは現金もキャッシュレスも使える。定休日は高島屋に準じる。",
    ],
    "adachi-noujo": [
        "高槻市の富田団地の中にある、「日本初の団地酒蔵」を掲げる8坪の蔵（2024年）。米と麹に、農家から仕入れた果実やハーブなどを重ねて醸す。ライチ果汁の「MIYOI -ライチ-」、かつお節と昆布の出汁を使う燗酒専用の「MIYOI -旨すぎて御燗弁。-」と、発想の幅が広い。発酵させたノンアルコールの飲みものも造っている。",
        "雑誌のWeb版「@DIME」（2025年6月14日）は、醸造所と立ち飲みバーがひとつになった「酒蔵Bar」で飲めると紹介している。公式サイトに飲食の案内はないが、団地の蔵で酒を買えて、月ごとの営業日は公式ブログの営業カレンダーで知らせている。訪ねる前に確かめたい。",
    ],
    "hakutsuru-sakecraft": [
        "大手酒造の白鶴酒造が、神戸・住吉の白鶴酒造資料館の中に置いたマイクロブルワリー（2024年）。No.1、No.2……と番号を振ったシリーズで、<strong>各回本数限定、同じ酒質は二度と造らない</strong>。ホップを使ったNo.4、神戸産いちご「あきひめ」を使ったNo.6のように、毎回が一度きりの酒だ。",
        "公式の発表では、できた酒は<strong>資料館でだけ販売</strong>される。資料館は入館無料の自由見学で、ガラス越しに醸造設備や発酵中の醪（もろみ）が見られる。その場で飲める案内は見当たらないので、<strong>ここは「見て、買いに行く」蔵</strong>と考えたい。限定本数なので売り切れることもある。10名以上の団体は、資料館のオンライン予約が要る。",
    ],
    "happy-taro": [
        "滋賀・長浜で2017年から醸す、糀屋（こうじや）でもある蔵。糀屋ならではの完熟糀と伊吹山の伏流水で、顔の見える生産者の素材を醸す。茶葉や八朔、ホップを使う「something happy」シリーズなど、副原料の幅も広い。",
        "醸造所は「湖のスコーレ」の中にあり、店舗には試飲スペース「HAKKO SALON」がある。<strong>店でしか買えないクラフトどぶろく</strong>も扱っている。醸造所見学は完全予約制で、2〜8名・約90分。<strong>1人でも、2名分の料金で受け付けている</strong>。専用駐車場はないので、電車で行くのがいい。臨時の営業・休業はSNSで告知される。",
    ],
    "haccoba": [
        "かつての民俗的なドブロクづくりを、クラフトビールの自由なカルチャーで編み直す——クラフトサケの先駆けのひとつ（2021年、福島・南相馬市小高区）。東北の一部に伝わるドブロク製法「花酛（はなもと）」の復刻や、ホップ、ベルギービールの製法まで試してきた。",
        "醸造所とパブが一体の「haccoba 小高醸造所 &KITCHEN」では、<strong>酒蔵を眺めながら酒と料理を楽しめる</strong>。ただしブリューパブは<strong>金・土・日の夜だけ、予約制（公式のフォームかメール）、8席</strong>。同じ建物のショップは別の時間帯に開いていて、小高駅舎の中の「haccoba 小高駅舎醸造所&PUBLIC MARKET」も公式の販売先として案内されている。",
        "2026年10月には、東京・大手町駅の近くに<strong>「haccoba 内神田醸造所」（愛称 haccoba {kankan}＝ハッコウバカンカン）</strong>も開いた。醸造所とスタンディングバー、ボトルショップがひとつになった店で、開いているのは火曜から金曜の夜。予約は Instagram か電話で、席が空いていれば予約なしでも入れる（公式note、2026年9月26日）。",
    ],
    "pukupuku": [
        "haccoba の醸造責任者だった立川氏が独立し、同じ小高で、古民家を改装して2024年秋に開いた蔵。<strong>酵母を加えない自然発酵</strong>とビールの技法を掛け合わせ、ホップサケや、木桶で仕込む全麹酒を醸す。",
        "酒蔵に併設した角打ちで飲めて、ボトルも買える（自社のオンラインストアは置いていない）。<strong>haccoba と同じ小高区なので、2蔵をめぐる旅</strong>もできる。番地と営業の案内は公式に無いので、出かける前に公式SNSを見ておくのが確実だ。",
    ],
    "heiroku": [
        "岩手・紫波町で、国の重要文化財「日詰平井邸」に醸造所を構える蔵（2023年）。「百年の眠りから目覚めた酵母で醸す」をうたい、発芽玄米を使う「Re:vive」と、果汁を重ねる「layer」の2つのシリーズを造る。",
        "古民家のカフェ「喫茶喫酒」で<strong>グラス単位の有料試飲</strong>ができ、<strong>醸造所限定の酒</strong>も含めてボトルを買える。醸造家が案内する有料の見学（約60分・試飲付き）は要予約。<strong>見学ツアー以外では、醸造所の付近には入れない</strong>（公式）。見学の前日からは、納豆・漬物・ヨーグルトなどの発酵食品を控えるよう案内がある。",
    ],
    "mingura": [
        "岩手・大船渡で、「誰もが杜氏になれる」醸造所を目指す蔵（2025年）。陶芸体験のように<strong>自分のお酒をつくる「素人醸造体験」</strong>の提供を掲げている（日程や申し込み方法の案内はまだない）。",
        "公式note（2026年9月25日）は、ここをお酒を飲めて、どぶろくも買える場所と紹介している。基本の営業時間と「不定休」の案内は公式noteにあるが、配達などで不在の時間帯もあるそうなので、訪ねる前に問い合わせておくのが確実だ。",
    ],
    "fermenteria": [
        "JR仙台駅の1階、「tekute dining」の中の約3.4坪で醸すマイクロ醸造所（2024年）。<strong>透明なタンクで発酵する様子が、店頭からガラス越しに見える</strong>。",
        "店頭では無料試飲ができ、造りたての生のクラフトサケ「サケベイビー」を<strong>店頭限定でカップで出している</strong>（持ち帰りもできる）。日持ちする火入れのボトルや、ノンアルコールの麹ドリンクも売っているので、<strong>お酒を飲まない人へのおみやげも選べる</strong>。8Lから頼めるオリジナルの酒造りプランもある（事前相談）。店頭限定の新作は入れ替わりが早い。",
    ],
    "ine-to-agave": [
        "秋田・男鹿で、旧駅舎を改装して2021年に開いた醸造所。自然栽培米をすべて精米歩合90%で使い、米と麹をフルーツやハーブと一緒に発酵させる。看板の「<a href=\"../brand/ine-to-agave-0.html\">稲とアガベ</a>」は、その名のとおりアガベシロップを副原料にしている。",
        "公式の案内で飲めると確かめられたのは、醸造所とは別の<strong>直営のラーメン店「RAMEN おがや」</strong>（男鹿市内）。ここでは<strong>ラーメン専用の「稲とアガベ」とのペアリング</strong>を出している。醸造所に併設した「土と風」は、公式サイト内でカフェ営業・完全予約制のレストランと書き方が分かれているので、行く前に確認を。定期的な見学の案内はないが、創業祭（2025年11月の4周年「OṃOn」）などのイベントを開いていて、告知は公式のnote・SNSに出る。",
    ],
    "tsuchiura": [
        "1948年創業の土浦の地酒店「佐藤酒店」が、新しく立ち上げた蔵（2026年）。茨城各地の素材を使う「ツチブル」シリーズで、メロンやいちご、ホップのどぶろく・澄み酒などがある（めろんには、大きさや形でA品になれなかったB品を使う）。",
        "飲食の案内はないが、醸造所（日下部ビル1階）で直売していて、<strong>醸造工程の見学から試飲までの60〜90分のプログラム</strong>（要予約）がある。営業時間は予告なく変わる場合がある（公式）。",
    ],
    "yamane": [
        "埼玉・飯能の赤沢で、西川材の杉の木桶を使って醸す蔵。埼玉県産米に、飯能産の茶葉や蜂蜜、発芽玄米を合わせる。",
        "「やまね酒造り学校」として、<strong>蔵見学や仕込み体験</strong>を案内している（メールで予約）。直売店は不定期営業で、営業日は公式サイトとXで告知される。体験には20歳未満は参加できず、中学生以下と妊娠中の人は入場できない。酒造りの状況によって予約を受けられないこともあり、案内ページは2022年に載せたものなので、最新の受付状況は公式で確認を。",
    ],
    "lagoon": [
        "新潟・福島潟のほとりにある蔵（2021年）。ブランドは「翔空（しょうくう）」。新潟の洋梨ル・レクチェや苺の越後姫、ホップ、さらにはトマトとバジルまで、副原料の幅がとても広い。",
        "併設の「LAGOON BREWERY Shop & Cafe」で<strong>自社醸造のSAKEをテイスティングでき</strong>、ボトルやグッズを買える（しっかりした食事の提供はない）。<strong>窓から発酵室を眺めるのは予約不要</strong>。蔵の中に入る見学（テイスティング付き・約1時間）は、約1週間前までにメールで相談する予約制だ。内部見学の当日は、来る前に発酵食品や柑橘類をとらないよう案内がある（歯みがき・シャワー・着替えの後ならよい）。酒造りの都合で営業が急に変わることもある。",
    ],
    "iyasaka": [
        "新潟・柏崎で、2026年1月に「その他の醸造酒」の免許を取ったばかりの蔵。副原料は使わず、米麹だけで醸す「十割麹酒」を造る。",
        "田植えや稲刈り（収穫祭）といったイベントを開いていて、2026年9月12日の収穫祭では、希望者向けの蔵見学も予定に組まれていた（申し込み制・代表のnote）。蔵には直売所があり、営業日・営業時間は公式Instagramで知らせている（2026年11月に開いた公式サイトの案内）。テイスティングは「準備が整い次第」と報告されていたので（CAMPFIREの活動報告・2026年8月）、訪ねる前にInstagramで確かめたい。",
    ],
    "librom": [
        "福岡市の高砂で、2020年から醸す蔵。社名は「LIBERTA（自由）」と「ROMANZO（ロマン）」を合わせた造語。米を主原料に、あまおうやトマト、ハーブ、スパイスなど、福岡・九州の素材を副原料にする。",
        "醸造所に併設したパブでは、<strong>搾りたての酒と、麹や酒粕を使った料理</strong>を出していて、<strong>酒造りの様子を目の前に見ながら</strong>飲める。予約は電話かInstagramのDMで受け付けている（公式）。",
    ],
    "dejima-hosendo": [
        "長崎・出島町で、「九州初の都市型どぶろく醸造所」をうたう蔵（2023年）。醸造所と、さけのバー、うつわのギャラリーをひとつにした場所だ。雲仙市産の黒米を使う「<a href=\"../brand/dejima-hosendo-1.html\">芳扇 紫雲</a>」のように、長崎の米の酒もある。",
        "醸造所に隣接したカウンター6席の「でじま芳扇堂 BAR」で、<strong>出島で醸したどぶろくを、長崎の季節の肴と</strong>楽しめる。席が少ないので予約がすすめられている。時間帯によっては紹介制の貸切営業があり、<strong>未成年連れ・食事だけの利用はできない</strong>。酒造期は短縮営業や臨時休業がある。となりで醸造しているため、強い香水は控えるよう求めている。",
    ],
    "amanosato": [
        "福岡・福智町で2025年に生まれた蔵。福岡県産の山田錦、合鴨農法のヒノヒカリ、町でとれた無農薬の果物やハーブで、「在る」シリーズなどを醸す。",
        "ふだんの来訪・試飲の案内は公式に無いが、2025年に初めての蔵開きを開き、<strong>2026年11月1日に第2回を開いた</strong>（入場無料）。催しは公式の催しページで告知されるので、<strong>門が開く日を狙って訪ねたい</strong>。",
    ],
}

NOMERU_INTRO = {
    "tokyo": "東京の4蔵は、浅草、日本橋兜町、東京駅の改札内、新橋の地下と、どれも都心の街なかにある。2026年10月には、福島の haccoba も大手町駅の近くに「haccoba 内神田醸造所」を開いた（下の<a href=\"#v-tohoku\">東北</a>の haccoba の項へ）。観光の途中や仕事帰りに、できたてのどぶろくを飲みに立ち寄れるのが、都市の醸造所のいいところだ。",
    "kansai": "関西の5蔵は、楽しみ方がそれぞれ違う。大阪で一杯なら、高島屋の地下か、大淀中の立ち呑みパブか、高槻の団地の1階へ。神戸の白鶴酒造資料館は、造りを眺めて、ここでしか売らない酒を買いに行く場所。滋賀・長浜では、試飲と予約制の見学ができる。",
    "tohoku": "東北には、旅の目的地になる蔵が多い。福島・小高の2蔵、重要文化財の古民家にある紫波の蔵、旧駅舎を改装した男鹿の蔵、そして仙台駅の中の蔵。<strong>金・土・日の夜だけ・予約制の店や、営業の案内が公式に無い蔵もある</strong>ので、出かける前の確認が欠かせない。",
    "kanto": "茨城・埼玉・新潟の4蔵は、飲むより「見る・学ぶ・買う」が中心だ。予約して蔵の中まで入れる見学や、仕込みの体験、窓越しに発酵を眺められる蔵がある。",
    "kyushu": "九州で飲めるのは、福岡・高砂のパブと、長崎・出島の6席のバー。どちらも醸造の現場のすぐそばで飲める。福智町の天郷醸造所は、蔵開きの日に門を開く。久留米には2026年11月に鍛醸が開き、店頭でお酒を買える。",
    "shikoku": "四国で訪ねる手がかりが見つかったのは、徳島・上勝町の1蔵。棚田の町で、予約制の見学と、週末のバーが待っている。",
}


def build_nomeru_kura():
    import visit_info as VI
    from breweries_master import by_slug as _bs, BREWERIES as _ALL
    y, m, d = (int(x) for x in VI.CHECKED.split("-"))
    checked_ja = f"{y}年{m}月{d}日"
    in_regions = [s for _k, _j, _e, slugs in VI.REGIONS_VISIT for s in slugs]
    assert set(in_regions) <= set(NOMERU_STORY) and set(in_regions) <= set(NOMERU_PLACE), "紹介文・場所の無い蔵がある"
    n_kura = len(in_regions)
    n_drink = sum(1 for s in in_regions if VI.VISIT[s].get("drink"))
    n_buy = sum(1 for s in in_regions if VI.VISIT[s].get("buy"))
    n_tour = sum(1 for s in in_regions if VI.VISIT[s].get("tour") and VI.VISIT[s].get("tour_kind") not in ("glass", "plan"))
    n_glass = sum(1 for s in in_regions if VI.VISIT[s].get("tour_kind") == "glass")
    n_event = sum(1 for s in in_regions if VI.VISIT[s].get("tour") and VI.VISIT[s].get("tour_kind") == "event")

    def k(slug):
        return f'<a href="../brewery/{slug}.html">{_bs(slug)["name"]}</a>'

    def official(slug):
        v = VI.VISIT[slug]
        return v.get("official", _bs(slug).get("official_url"))

    def mark(v, key):
        if not v.get(key):
            return "—"
        if key == "tour":
            return {"event": "イベント時", "glass": "ガラス越し", "plan": "予定"}.get(v.get("tour_kind"), "あり")
        return "あり"

    # 早見表
    rows = ""
    for s in in_regions:
        v, b = VI.VISIT[s], _bs(s)
        rows += (f'            <tr><td class="nm"><a href="../brewery/{s}.html">{b["name"]}</a></td>'
                 f'<td class="pf">{NOMERU_PLACE[s]}</td><td>{mark(v, "drink")}</td><td>{mark(v, "buy")}</td><td>{mark(v, "tour")}</td></tr>\n')

    def card(s):
        v, b = VI.VISIT[s], _bs(s)
        story = "".join(f"<p>{p}</p>" for p in NOMERU_STORY[s])
        dl = "".join(f"<dt>{lab}</dt><dd>{v[key]}</dd>" for lab, key in
                     (("所在地", "address"), ("アクセス", "access")) if v.get(key))
        if not v.get("address"):
            dl = f"<dt>所在地</dt><dd>{b['prefecture']}{b['city']}（番地は公式に記載なし）</dd>" + dl
        off = official(s)
        links = f'<a href="../brewery/{s}.html">{b["name"]}の蔵と銘柄を見る&nbsp;→</a>'
        if off:
            links += f'<a href="{off}" target="_blank" rel="noopener">公式サイトで最新の営業を見る&nbsp;→</a>'
        return f"""      <div class="vcard">
        <div class="vcard__head"><h3 class="vcard__h"><a class="vcard__name" href="../brewery/{s}.html">{b["name"]}</a></h3><span class="vcard__pref">{b["prefecture"]}・{NOMERU_PLACE[s]}</span></div>
        <div class="vcard__story">{story}</div>
        <dl>{dl}</dl>
        <div class="vcard__links">{links}</div>
      </div>
"""

    region_html = ""
    for i, (rk, ja, en, slugs) in enumerate(VI.REGIONS_VISIT):
        cards = "".join(card(s) for s in slugs)
        region_html += f"""{divider()}
    <section class="section" id="v-{rk}">
{section_meta(f"{i + 4:02d}", f"{en} / {ja}で飲む・訪ねる")}
      <div class="prose">
        <h2 class="sub-h">{ja}で、<span class="accent">クラフトサケの蔵</span>を訪ねる。</h2>
        <p>{NOMERU_INTRO[rk]}</p>
      </div>
{cards}    </section>
"""
    no_info = "、".join(k(s) for s in VI.NO_INFO)
    n_reg = len(VI.REGIONS_VISIT)
    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "WHY GO / 醸造所で飲むということ")}
      <div class="prose">
        <h2 class="sub-h">「醸造所で飲む」と、<span class="accent">何が違う</span>のか。</h2>
        <p class="lead">クラフトサケやどぶろくは、<span class="accent">造っている蔵で飲める</span>。東京なら浅草・日本橋兜町・東京駅の改札内・新橋・内神田の5か所に、醸造所と一体のバーやパブがある。saketto に載せている{len(_ALL)}蔵を公式情報などで調べると、<strong>蔵の店や直営店で飲めるのは{n_drink}蔵</strong>。直売は{n_buy}蔵、見学や体験の案内は{n_tour}蔵（うち{n_event}蔵はイベントのときだけ）、ガラス越しなどに造りを見られる蔵が{n_glass}あった（{checked_ja}時点。あとから加えた蔵は2026年12月に確認）。</p>
        <p>では、わざわざ造る場所まで行くと、何がいいのか。理由は3つある。</p>
        <p>ひとつめは、<strong>生まれたての酒が飲める</strong>こと。クラフトサケには、火入れ（加熱処理）をしない生酒や、生のにごりが多い。火入れしない酒は酵素が（にごりなら酵母も）働いていて味が動くため、冷蔵が欠かせず、遠くへ運ぶほど手間がかかる。造った場所で飲めば、その心配がない。{k("tokyo-station")}は完成から1週間ほどの生どぶろくを少量出し、{k("fermenteria")}は造りたての生の酒を店頭限定でカップに注ぐ。{k("librom")}のパブで出すのは搾りたての酒だ。</p>
        <p>ふたつめは、<strong>そこでしか買えない酒</strong>があること。{k("hakutsuru-sakecraft")}は毎回本数限定で同じ酒質を二度と造らず、公式の発表では、できた酒は資料館でだけ販売される。{k("heiroku")}には醸造所限定の酒があり、{k("happy-taro")}の店には店でしか買えないどぶろくが並ぶ。</p>
        <p>みっつめは、<strong>造っている現場が見える</strong>こと。ガラス越しや窓越しに造りの様子を見られる蔵や、予約すれば蔵の中まで案内してもらえる蔵がある。グラスの中の酒が、どんな場所で、どんな人の手で生まれたのかがわかると、同じ一杯でも味わいが変わってくる。</p>
        <p>そもそも、なぜ駅の中や百貨店の地下、団地にまで醸造所があるのか。日本酒（清酒）の製造免許は、新規にはほとんど交付されない。だがクラフトサケの蔵の多くが取る「その他の醸造酒」の免許なら、小さな設備で新しく始める道がある。仙台駅の Fermenteria は、わずか約3.4坪だ。背景は<a href="new-breweries.html">いま生まれている、新しい蔵</a>と<a href="craftsake-towa.html">クラフトサケとは</a>にくわしく書いた。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "AT A GLANCE / 早見表")}
      <div class="prose">
        <h2 class="sub-h">まず、<span class="accent">{n_kura}蔵</span>を一覧で。</h2>
        <p>訪ねる手がかりが公式などで見つかった{n_kura}蔵を、地域の順に並べた。蔵の名前から、蔵と銘柄のページへ進める。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--visit">
          <thead><tr><th>蔵</th><th class="pf">場所</th><th>飲める</th><th>買える</th><th>見学・体験</th></tr></thead>
          <tbody>
{rows}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">「あり」は公式の案内などで確かめられたもの。「ガラス越し」は、見学の案内は無いものの、予約なしでガラス越しなどに造りの様子が見えるもの。「予定」は提供するとしているが日程の案内がまだ無いもの。「—」は案内が見つからなかったもので、できないという意味ではありません。営業日・時間・料金は変わりやすいため、この記事には載せていません。</p>
    </section>
{divider()}
    <section class="section">
{section_meta("03", "BY PURPOSE / 目的で選ぶ")}
      <div class="prose">
        <h2 class="sub-h">目的から、<span class="accent">行き先</span>を選ぶ。</h2>
        <p>同じ「飲める醸造所」でも、ふらっと一杯寄る店、料理とじっくり合わせる店、造りを学びに行く蔵と、性格はかなり違う。何をしたいかで選ぶと、行き先が絞りやすい。過ごし方の目安でいえば、駅や百貨店の中の蔵は一杯だけ立ち寄る使い方、料理を出す店は腰を据えて、見学は予約した時間（どの蔵もおよそ60〜90分）、地方の蔵は半日がかりの旅になる。</p>
        <h3 class="sub-h tight">乗り換えや仕事帰りに、<span class="accent">さっと一杯</span></h3>
        <p>旅の行き帰りに寄れるのは、東京駅の改札内にある{k("tokyo-station")}（はせがわ酒店 グランスタ東京店）と、仙台駅1階の{k("fermenteria")}。新橋の{k("ubu")}は、後半のバーの時間帯なら予約なしで入れる。大阪なら高島屋の地下にある{k("heiwa-namba")}と、大淀中の{k("kofune")}、東京・日本橋なら{k("heiwa-kabutocho")}が、街なかのブルワリーパブだ。</p>
        <h3 class="sub-h tight">料理と合わせて、<span class="accent">ゆっくり</span></h3>
        <p>料理とじっくり合わせるなら、鮨と肴のおまかせを出す新橋の ubu（食事の時間帯は前日23時までの予約制）が代表格だ。浅草の木花之醸造所の店では和の肴と、福岡の{k("librom")}では麹や酒粕を使った料理と、長崎の{k("dejima-hosendo")}では長崎の季節の肴と合わせられる。福島・小高の{k("haccoba")}のブリューパブも、酒蔵を眺めながら料理と楽しむ店だ。変わったところでは、{k("ine-to-agave")}が直営のラーメン店で、<strong>ラーメン専用の酒とのペアリング</strong>を出している。</p>
        <h3 class="sub-h tight">造りを<span class="accent">見て、学ぶ</span></h3>
        <p>予約すれば蔵の中まで案内してもらえるのは、{k("heiroku")}（約60分・試飲付き）、{k("tsuchiura")}（見学から試飲まで60〜90分）、{k("happy-taro")}（約90分）、{k("lagoon")}（約1時間・テイスティング付き）。徳島・上勝町の{k("hermitage-valley")}も、予約すれば見学できる。仕込みまで体験したいなら、{k("yamane")}の「やまね酒造り学校」がある。予約なしで気軽に眺めるなら、ガラス越しや窓越しに造りの様子が見られる木花之醸造所、東京駅酒造場、Fermenteria、白鶴酒造資料館（{k("hakutsuru-sakecraft")}）、{k("kofune")}、LAGOON BREWERY へ。</p>
        <h3 class="sub-h tight">旅の<span class="accent">目的地</span>にする</h3>
        <p>蔵そのものが目的地になる場所もある。国の重要文化財の古民家にある平六醸造、旧駅舎を改装した男鹿の稲とアガベ、福島潟のほとりの LAGOON BREWERY、出島のでじま芳扇堂。福島・小高では、haccoba と、そこから独立した醸造家の{k("pukupuku")}の2蔵を一緒にめぐれる。</p>
        <h3 class="sub-h tight">そこでしか買えない一本を、<span class="accent">おみやげに</span></h3>
        <p>神戸の白鶴酒造資料館では、本数限定の HAKUTSURU SAKE CRAFT を資料館でだけ売っている。紫波の平六醸造には醸造所限定の酒があり、長浜のハッピー太郎醸造所の店には、店でしか買えないどぶろくが並ぶ。仙台駅の Fermenteria なら、店頭限定の造りたての「サケベイビー」をカップで持ち帰れる。</p>
      </div>
    </section>
{region_html}{divider()}
    <section class="section" id="v-notyet">
{section_meta(f"{n_reg + 4:02d}", "NOT YET / 訪ねる拠点がまだ無い蔵")}
      <div class="prose">
        <h2 class="sub-h">いまは、<span class="accent">瓶で出会う</span>蔵。</h2>
        <p>自前の醸造所を持たずに醸す蔵もある。京都の{k("linne")}はほかの蔵の設備を借りて醸すファントムブリュワリーで、公式ニュース（2026年9月25日）で、2027年春に京都の清水・五条坂エリアへ自社醸造所とレストランを開く予定と発表している。いまは京都の飲食店などで、要予約のペアリングイベントを開いている。千葉の{k("salmon-brewery")}も近くの酒蔵の協力で醸していて、訪ねられる施設は今のところ無い。仙台の{k("akiu-heartrock")}は、宮城県大崎市の浅勘酒造店の場所を借りて醸していて、いずれは温泉地の秋保で醸造する予定だという。</p>
        <p>また、{no_info}は、飲める場所や見学の案内が公式に見つからなかった。こうした蔵の酒は、公式オンラインショップや取扱店で手に入る。買い方の入口は<a href="doko-de-kaeru.html">クラフトサケはどこで買える？</a>にまとめている。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta(f"{n_reg + 5:02d}", "FIRST VISIT / 初めて訪ねる前に")}
      <div class="prose">
        <h2 class="sub-h">小さな蔵ほど、<span class="accent">事前の確認</span>を。</h2>
        <p>初めて醸造所を訪ねるときに、知っておくと困らないことをまとめておく。</p>
        <h3 class="sub-h tight">その日の営業を、<span class="accent">公式で</span>確かめる</h3>
        <p>小さな醸造所の店は、営業が変わりやすい。酒造りの都合で営業が急に変わることや、酒造期の短縮営業・臨時休業を、公式で断っている蔵も多い（LAGOON BREWERY、でじま芳扇堂、土浦醸造など）。<strong>出かける前に、公式サイトかSNSでその日の営業を見ておくのがいちばん確実</strong>だ。</p>
        <h3 class="sub-h tight">席が少ない店は、<span class="accent">予約</span>を</h3>
        <p>新橋の ubu は7席、でじま芳扇堂の BAR は6席、haccoba のブリューパブは8席。金・土・日の夜だけ・予約制の店（haccoba）や、食事の時間帯が完全予約制の店（ubu）もある。蔵の中に入る見学は、どの蔵も予約制だ。</p>
        <h3 class="sub-h tight">支払いと<span class="accent">入場券</span></h3>
        <p>平和どぶろく兜町醸造所は<strong>現金が使えない</strong>（キャッシュレスのみ）。東京駅酒造場は改札の内側にあるので、<strong>駅を利用しないときは入場券が要る</strong>。</p>
        <h3 class="sub-h tight">見学の前は、<span class="accent">発酵食品</span>を控える</h3>
        <p>酒造りは微生物の仕事なので、外から菌を持ち込まないよう求める蔵がある。平六醸造は見学の前日から納豆・漬物・ヨーグルトなどの発酵食品を、LAGOON BREWERY は内部見学の当日に発酵食品や柑橘類を（歯みがき・シャワー・着替えの後ならよい）、やまね酒造は酒造り学校の前日と当日に納豆・柑橘系・キムチなどを控えるよう案内している。でじま芳扇堂の BAR は、となりで醸造しているため強い香水を控えるよう求めている。</p>
        <h3 class="sub-h tight">生の酒を買ったら、<span class="accent">冷やして</span>持ち帰る</h3>
        <p>蔵で買える酒には、火入れをしない要冷蔵の生酒や、生のにごりが多い。遠出のときは保冷バッグを用意して、寄り道は少なめに。発泡する活性タイプは、瓶を立てて、振らないように運ぶ。帰ったらすぐ冷蔵庫へ。保管と開け方のコツは<a href="nomikata.html">クラフトサケの飲み方・楽しみ方</a>にくわしく書いた。いちばん確かなのは、ボトルの表示と蔵の案内に従うことだ。</p>
        <div class="callout">
          <div class="callout__label">飲む前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　試飲を含め、飲んだら運転はしないでください。妊娠中・授乳期の飲酒はお控えください。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta(f"{n_reg + 6:02d}", "FAQ / よくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">どぶろくとクラフトサケは、<span class="accent">何が違う</span>？</h2>
        <p>どぶろくは、もろみを搾らず（こさず）に残した、白く濁った米の酒です。クラフトサケは、日本酒の技術をもとに、果物やホップなどの副原料を加えたり、こさずに仕上げたりして「日本酒」の枠の外で醸す酒のことで、どぶろくもその仲間として語られます。この記事の蔵の多くは、どぶろくも、副原料を使ったクラフトサケも造っています。くわしくは<a href="craftsake-towa.html">クラフトサケとは</a>と<a href="doburoku.html">どぶろくとは</a>へ。</p>
        <h2 class="sub-h tight">東京でクラフトサケを<span class="accent">飲める</span>醸造所は？</h2>
        <p>浅草の{k("konohanano")}（併設の店 ALL (W)RIGHT -sake place-）、日本橋兜町の{k("heiwa-kabutocho")}、東京駅改札内の{k("tokyo-station")}（はせがわ酒店 グランスタ東京店）、新橋の{k("ubu")}があります。くわしくは<a href="#v-tokyo">東京の醸造所</a>へ。</p>
        <h2 class="sub-h tight">大阪でクラフトサケを<span class="accent">飲める</span>醸造所は？</h2>
        <p>大阪高島屋の地下にある{k("heiwa-namba")}、大淀中の{k("kofune")}（立ち呑みパブを併設）、高槻・富田団地の{k("adachi-noujo")}があります（足立農醸の店は報道による情報です）。近くでは、神戸の白鶴酒造資料館で HAKUTSURU SAKE CRAFT を見て買えます。くわしくは<a href="#v-kansai">関西の醸造所</a>へ。</p>
        <h2 class="sub-h tight">初めてでも楽しめる？<span class="accent">何を頼めば</span>いい？</h2>
        <p>迷ったら、まず米だけで醸したプレーンを一杯。そのあとで、果物やホップなど副原料を使った酒に進むと、違いがわかりやすくなります。造り手がその場で出してくれる店なら、味の好みを伝えて選んでもらうのも手です。飲み方の基本は<a href="nomikata.html">クラフトサケの飲み方・楽しみ方</a>に。</p>
        <h2 class="sub-h tight">予約なしで<span class="accent">入れ</span>ますか？</h2>
        <p>蔵によって違います。ubu はバーの時間帯なら予約なしで入れますが、食事の時間帯は前日23時までの予約制です。haccoba のブリューパブは予約制で、でじま芳扇堂の BAR も予約がすすめられています。蔵の中に入る見学は、どこも予約制です。LAGOON BREWERY の窓から発酵室を眺めるのは、予約なしでできます。</p>
        <h2 class="sub-h tight">日本酒も<span class="accent">飲め</span>ますか？</h2>
        <p>クラフトサケは法律上「清酒（日本酒）」ではありませんが、日本酒も一緒に飲める店があります。木花之醸造所の ALL (W)RIGHT には100種以上の日本酒があり、平和どぶろくの兜町・難波では、母体の平和酒造の「紀土」なども飲めます。</p>
        <h2 class="sub-h tight">一人でも<span class="accent">行けます</span>か？</h2>
        <p>ubu（7席）やでじま芳扇堂の BAR（6席）はカウンターの店で、東京駅酒造場や Fermenteria は駅の中で一杯だけ飲める蔵です。一人でも立ち寄りやすい形の店といえます。見学では、ハッピー太郎醸造所が2名からの受付ですが、1人でも2名分の料金で受け付けています。</p>
        <h2 class="sub-h tight">子ども連れでも<span class="accent">行けます</span>か？</h2>
        <p>蔵によります。でじま芳扇堂の BAR は未成年連れの利用ができず、やまね酒造の酒造り学校は中学生以下と妊娠中の人は入場できません。ほかの蔵も、家族で行くときは事前に問い合わせておくと安心です。</p>
        <h2 class="sub-h tight">車で行っても<span class="accent">いい</span>ですか？</h2>
        <p>試飲を含め、飲んだら運転はできません。運転する人は飲まない前提で計画してください。ハッピー太郎醸造所は専用駐車場がなく、白鶴酒造資料館は工事のため駐車場の一部が使えません（公式）。東京駅酒造場、Fermenteria（仙台駅）、ubu（新橋駅から徒歩1分）、土浦醸造（土浦駅西口から徒歩2分）、でじま芳扇堂（出島電停から徒歩1分）のように、駅や電停のすぐそばの蔵も多くあります。</p>
        <h2 class="sub-h tight">お酒を飲まない人と一緒でも<span class="accent">楽しめ</span>ますか？</h2>
        <p>見学や、ガラス越しに発酵を眺めるのは、飲まなくても楽しめます。Fermenteria はノンアルコールの麹ドリンクを売っています。木花之醸造所の店 ALL (W)RIGHT や ubu、LIBROM、でじま芳扇堂のように肴や料理を出す店もありますが、でじま芳扇堂の BAR は食事だけの利用はできません。</p>
        <h2 class="sub-h tight">醸造の様子を<span class="accent">見学</span>できる蔵は？</h2>
        <p>予約して蔵の中まで入れる蔵と、予約なしでガラス越しに見られる蔵があります。一覧は<a href="#s03">目的で選ぶ</a>の「造りを見て、学ぶ」へ。</p>
        <h2 class="sub-h tight">営業時間は<span class="accent">載っていない</span>のですか？</h2>
        <p>小さな醸造所の営業日・時間は変わりやすく、古い情報を載せると現地で困らせてしまうため、あえて載せていません。各蔵の「公式サイトで最新の営業を見る」から、蔵の案内をご覧ください。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta(f"{n_reg + 7:02d}", "READ ON / もっと知る")}
      <div class="prose">
        <p>訪ねる前に、飲み方の基本や、蔵が生まれている背景も読んでおくと、現地での一杯がもっと楽しめる。</p>
        <div class="readmore">
          <a href="new-breweries.html">
            <div class="readmore__k">DEEP</div>
            <div class="readmore__t">いま生まれている、新しい蔵</div>
          </a>
          <a href="nomikata.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">クラフトサケの飲み方・楽しみ方</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head(f"クラフトサケ・どぶろくが飲める醸造所 — 東京・大阪ほか{n_drink}蔵と、見学できる蔵",
                     f"東京なら浅草・日本橋兜町・東京駅改札内・新橋・内神田の5か所。醸造所に併設したバーやパブでクラフトサケ・どぶろくを飲める蔵を、全国{n_drink}蔵、公式情報などで確かめて紹介。目的別の選び方、予約・支払い・見学前の注意点も。",
                     "/guide/nomeru-kura.html", "article")
    html += masthead(article_masthead_label("nomeru-kura"), "A Field Guide")
    html += article_crumbs("nomeru-kura")
    html += hero(
        article_eyebrow("nomeru-kura"),
        '造る場所で、<br><span class="accent">その一杯を</span>。',
        "搾りたての生の酒、そこでしか買えない一本、ガラスの向こうの発酵。クラフトサケの醸造所を訪ねる楽しみと、目的に合った蔵の選び方、出かける前に知っておきたいことを案内する。")
    html += body
    html += footer()
    return html


# ────────────── 実行 ──────────────

# ────────────── 記事：どぶろくの開け方・保存方法・賞味期限（KNOW） ──────────────

# 蔵ごとの公式表示（2026-12-09〜10 に各蔵の公式ページで原文確認。調査メモ: ナレッジ/記事調査_20261209/hozon_kura_1.md・hozon_kura_2.md）
# 🔴 原文の言い回しを崩さない。公式で確認できない値（取扱店だけの表記）は載せない
HOZON_KURA = [
    {"slug": "nondo", "item": "どぶろく 水酛・生酛・速醸（生）",
     "keep": "「必ず冷蔵（3度以下）で保存」。振動を避けて移動・保管",
     "open": "よく冷えた状態で、瓶の下にボウルを置き、蓋をゆっくり開け閉めしてガス抜き。「20分以上かかる場合も」",
     "date": "開封後はお早めに",
     "src": "https://nondo-tono.life/products/どぶろく-水酛"},
    {"slug": "nondo", "item": "どぶろく 速醸火入れ",
     "keep": "直射日光を避けて冷蔵保存",
     "open": "「生のどぶろく特有の噴き出しがないため扱いやすく」",
     "date": "冷蔵保存の上、お早めに",
     "src": "https://nondo-tono.life/products/%E3%81%A9%E3%81%B6%E3%82%8D%E3%81%8F-%E9%80%9F%E9%86%B8%E7%81%AB%E5%85%A5%E3%82%8C-500ml"},
    {"slug": "haccoba", "item": "はなうたホップス ほか（生のおり酒）",
     "keep": "到着後すぐに冷蔵保管",
     "open": "長期間の保管で吹き出す可能性。よく冷やし、ガスを抜くようにゆっくり開栓。注ぐ前にゆっくり混ぜる",
     "date": "期限の記載なし",
     "src": "https://haccoba.com/products/hanauta-hops23"},
    {"slug": "heiwa-namba", "item": "平和どぶろく（難波・兜町の瓶）",
     "keep": "冷蔵で保存",
     "open": "まれに吹きこぼれる。「振る前に開栓し、再度キャップを閉めてゆっくりと混ぜて」",
     "date": "「賞味期限はございません」。開栓後はお早めに",
     "src": "https://www.makuake.com/project/heiwashuzou_namba/"},
    {"slug": "amanosato", "item": "在る 小暖 Premium（強い微発泡）",
     "keep": "要冷蔵。振らずに立てて保存",
     "open": "冷やした状態のまま、キャップを少しずつ緩めてガスを抜きながら開栓",
     "date": "期限の記載なし",
     "src": "https://shop.amanosato-sake.com/products/koharu_premium-500ml"},
    {"slug": "nomu", "item": "TABERU（どぶろく）",
     "keep": "要冷蔵。全商品をクール便で配送",
     "open": "開栓時は吹きこぼれに注意",
     "date": "<strong>賞味期限 製造より6ヶ月（未開封時）</strong>。開栓後はお早めに",
     "src": "https://nomu.okinawa/products/クラフト酒-taberu-タベル"},
    {"slug": "cultiva", "item": "Sankeinishiki（生酛・木桶仕込み・瓶燗火入れ）",
     "keep": "要冷蔵（4℃以下）。「噴きこぼれや破瓶の恐れがあるため、常温放置はお避けください」",
     "open": "火入れ後も発酵がわずかに続くことがある。よく冷やし、振らずにゆっくり開栓",
     "date": "期限の記載なし。開栓後はお早めに",
     "src": "https://cultiva-sake.com/item/sankeinishiki-nagano-2025by/"},
    {"slug": "happy-taro", "item": "湖北はみ出し米 ほか（公式ショップの酒）",
     "keep": "要冷蔵 5℃以下。製造年月を表示",
     "open": "「噴き出し注意！ゆっくりお開けください。」",
     "date": "期限の記載なし（製造年月のみ）",
     "src": "https://happytaro.thebase.in/items/65530586"},
    {"slug": "dejima-hosendo", "item": "芳扇（吟雲・桜雲・友・波 ほか）",
     "keep": "保存温度の記載なし。クール便で配送",
     "open": "発酵由来の発泡感があるため、よく冷やして強く振らずにゆっくり",
     "date": "期限の記載なし",
     "src": "https://shop.djm-hosendo.co.jp/products/detail/119"},
    {"slug": "adachi-noujo", "item": "KOYOI",
     "keep": "「直射日光を避け、冷蔵にて保管してください」",
     "open": "開栓手順の記載なし",
     "date": "期限の記載なし",
     "src": "http://web.archive.org/web/20260808195253/https://adachi-noujo.com/product/koyoi-1/"},
    {"slug": "ine-to-agave", "item": "全商品",
     "keep": "裏ラベルに「要冷蔵」とあれば冷蔵、なければ冷暗所",
     "open": "開栓手順の記載なし",
     "date": "開封後は「要冷蔵」と書かれていなくても冷蔵",
     "src": "https://shop.inetoagave.com/products/%E7%81%AB%E6%8A%98"},
    {"slug": "sakenova", "item": "Brew Note シリーズ（生酒）",
     "keep": "生酒のため要冷蔵。必ず冷蔵庫で保管",
     "open": "開栓手順の記載なし",
     "date": "期限の記載なし",
     "src": "https://sakenovabrewery.jp/products/brewnote001"},
    {"slug": "iyasaka", "item": "ITTEKI 十割麹酒（公式ストアの現行品）",
     "keep": "要冷蔵（無濾過生酒など）。通常便で届いても到着後は冷蔵",
     "open": "開栓手順の記載なし",
     "date": "期限の記載なし",
     "src": "https://iyasaka-brewery.com/policies/shipping-policy"},
    {"slug": "linne", "item": "800 シリーズ",
     "keep": "冷蔵（10℃以下）または冷暗所。800 米は「冷蔵保管（10℃以下）推奨 常温可」",
     "open": "開栓手順の記載なし",
     "date": "期限の記載なし",
     "src": "https://linne-co.jp/products/800-003-002"},
    {"slug": "tokyo-station", "item": "東京駅 どぶろく（店頭販売の瓶）",
     "keep": "ボトルはすべて瓶火入れ。生どぶろくはバーでの提供のみ",
     "open": "具体的な手順の記載なし",
     "date": "「BEST BEFOREの表示がありますが、消費期限ではありません」",
     "src": "https://www.tokyostation-sakebrewery.com/"},
    {"slug": "fermenteria", "item": "サケベイビー（店頭テイクアウトの活性生酒）",
     "keep": "冷蔵庫で保管。2日以上保管するなら冷凍庫（2024年の公式発表）",
     "open": "カップにガス抜き穴があるので、必ず立てて持ち運ぶ",
     "date": "なるべく当日中に",
     "src": "https://prtimes.jp/main/html/rd/p/000000003.000135255.html"},
]


def build_hozon():
    # 🔴 嘘ゼロ：2026-12-09〜10 に一次資料で作成（調査メモ: ナレッジ/記事調査_20261209/hozon_kouteki.md・hozon_kura_1.md・hozon_kura_2.md）
    #   期限表示の省略：食品表示基準 第3条第3項 https://laws.e-gov.go.jp/law/427M60000002010 ／国税庁「食品表示法における酒類の表示のQ&A」問25
    #   表示義務事項：酒類業組合法 第86条の5・施行令 第8条の3 ／清酒の製造時期は令和4年国税庁告示第30号で任意（2023-01-01施行）
    #   どぶろく＝その他の醸造酒：酒類総合研究所「日本酒ラベルの用語事典」https://www.nrib.go.jp/sake/pdf/nlziten_j.pdf
    #   保管温度・老香・日光臭・縦置き・冷凍で容器破損・開栓後1か月（清酒）：酒類総合研究所「日本酒保管ガイド」https://www.nrib.go.jp/sake/pdf/seisyu_hokan_guide_jp.pdf
    #   生酒・にごり酒（賞味期限が短くなる）・古いお酒：酒類総合研究所 FAQ https://www.nrib.go.jp/sake/sakefaq01.html ・sakefaq02.html
    #   開け方の手順：天領酒造 https://www.tenryou.co.jp/product/282 ／酒田醗酵 https://sakatahakko.com/products/gindobu/happou ／山岡酒造 https://zuikan.jp/shouhin_20230112/
    #     小金井酒造 https://koganeishuzou.com/masuyadobu/ ／仙醸 https://www.senjyo.co.jp/2013/03/19/696/ ／金井酒造店（にごり酒の解説）／旭酒造 FAQ https://www.asahishuzo.ne.jp/faq/
    #   冷凍前提の商品：三輪酒造 https://miwashuzo.co.jp/item/doburoku/ ・/item/namagenshu/
    #   上澄み：朝日酒造 KUBOTAYA https://magazine.asahi-shuzo.co.jp/know/89
    #   内圧の事故：NITE 事故情報 https://www.nite.go.jp/data/000005567.pdf ／東京都生活文化局（ペットボトル飲料）
    #   🔴 書かないこと：「どぶろくの賞味期限は○日」と一律に／「日本酒は製造年月の表示が義務」（2023年から任意・どぶろくは清酒ではない）／
    #     「どぶろくは○℃で保存」と公的基準のように（公的な数字は清酒向けの4℃以下だけ）／冷凍保存の一般化／清酒の「1か月以内」をどぶろくの数字に／
    #     「火入れなら噴き出さない」（酒田醗酵・Cultiva・獺祭の例）／国民生活センターがどぶろくの噴き出しに注意喚起している（見つからない）
    from breweries_master import by_slug as _by

    type_rows = [
        ("生（火入れなし）・活性", "冷蔵。蔵の表示では「3度以下」「5℃以下」など",
         "よく冷やし、立てたまま、振らずに、少しずつガスを抜く", "期限を書かない蔵が多い。「お早めに」「当日中に」"),
        ("火入れ", "冷蔵を求める蔵が多い。一回火入れで「常温保存可」とする酒もある",
         "火入れでも発酵が続き、噴くことがある", "「BEST BEFORE」は「消費期限ではありません」とする蔵も"),
        ("冷凍で届くもの", "冷凍庫。解凍は流水か冷蔵庫で（メーカーの案内）",
         "メーカーによっては「必ず開栓した後に解凍」", "冷凍のままなら長く保てるとするメーカーもある"),
    ]
    type_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="保存">{b}</td><td data-label="開け方">{c}</td><td data-label="期限">{d}</td></tr>\n'
                        for a, b, c, d in type_rows)

    kura_html = ""
    for r in HOZON_KURA:
        name = _by(r["slug"])["name"]
        kura_html += (f'            <tr><td class="nm"><a href="../brewery/{r["slug"]}.html">{name}</a>'
                      f'<span class="cmp-sub">{r["item"]}</span></td>'
                      f'<td data-label="保存">{r["keep"]}</td><td data-label="開け方">{r["open"]}</td>'
                      f'<td data-label="期限・開栓後">{r["date"]}</td>'
                      f'<td data-label="出典"><a href="{r["src"]}" target="_blank" rel="noopener">公式</a></td></tr>\n')
    n_kura = len({r["slug"] for r in HOZON_KURA})

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "ANSWER / 結論")}
      <div class="prose">
        <p class="lead">どぶろくは、<span class="accent">冷やしてから、少しずつ</span>開ける。保存は冷蔵庫に立てて。賞味期限はラベルと蔵の案内で確かめる——法律上、お酒には期限を書かなくてよいので、<strong>どぶろくの期限は蔵ごとに違う</strong>。</p>
        <p>どぶろくは、もろみをこさずに瓶に詰めた米の酒だ。火入れ（加熱殺菌）をしない生のものは、瓶の中で酵母が生きていて、発酵が続くことがある。だから<strong>開けた瞬間に噴き出したり、置いておくうちに味が変わったり</strong>する。ふつうの日本酒の感覚で扱うと、失敗しやすい酒なのだ。</p>
        <p>この記事では、酒類総合研究所などの公的な資料と、メーカーや蔵が公式に出している手順をもとに、開け方・保存・賞味期限をまとめた。saketto 収録の{n_kura}蔵が公式に書いている表示も、一覧にしている。先に要点を3つ書いておく。</p>
        <ul class="answer-list">
          <li><strong>開け方</strong>　よく冷やす、立てておく、振らない、栓を少し緩めてはガスを抜いて閉める——を繰り返す。</li>
          <li><strong>保存</strong>　冷蔵庫に立てて、光を避ける。冷凍は、冷凍で売られている商品のほかは避ける。</li>
          <li><strong>賞味期限</strong>　お酒は期限の表示を省略できる。「製造から6か月」と書く蔵もあれば、「賞味期限はございません」と書く蔵もある。開けたら早めに。</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "QUICK GUIDE / タイプ別の早見表")}
      <div class="prose">
        <h2 class="sub-h">生か、火入れか。<span class="accent">それだけで</span>扱いが変わる。</h2>
        <p>まずラベルで、<strong>生（火入れなし）か、火入れか</strong>を見る。「生」「生酒」「活性」と書かれていれば、瓶の中で発酵が続いているかもしれない酒だ。迷ったら、生のつもりで扱えば間違いない。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>タイプ</th><th>保存</th><th>開け方</th><th>期限の考え方</th></tr></thead>
          <tbody>
{type_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：各蔵・メーカーの公式表示（下の一覧と本文）、酒類総合研究所。商品ごとの表示がある場合は、そちらを優先してください。</p>
    </section>
{divider()}
    <section class="section" id="why">
{section_meta("03", "WHY / なぜ噴き出す・吹きこぼれるのか")}
      <div class="prose">
        <h2 class="sub-h">瓶の中で、<span class="accent">まだ発酵</span>している。</h2>
        <p>酒類総合研究所は、粗くこしただけの活性清酒（にごり酒）について、「生のものは酵母が生きており、常温では発酵して炭酸ガスが発生することがあるため、取り扱いに注意が必要」と説明している。こしていないどぶろくの生も同じで、<strong>酵母が糖を食べて、瓶の中にガスをためていく</strong>。</p>
        <p>開けたとたんに噴き出す、吹きこぼれる——その原因は温度にある。岐阜の天領酒造は、生どぶろくの注意書きで「酵母が生きているため、温度が上がると発酵が進み、容器内の圧力が高まります」と書く。<strong>温度が上がるほど、瓶の中の圧力は高くなる</strong>。冷蔵庫から出して置いておいたり、ぬるいまま開けたりすると噴きやすいのは、このためだ。</p>
        <h3 class="sub-h tight">火入れなら、<span class="accent">安心</span>？</h3>
        <p>火入れをすると酵母の働きは止まる。岩手・遠野の nondo は、火入れのどぶろくを「生のどぶろく特有の噴き出しがないため扱いやすく」と紹介している。ただし、<strong>火入れなら絶対に噴かない、とは言えない</strong>。福岡の Cultiva糸島醸造所は、瓶燗火入れをしていても「残存する酵母の働きにより、わずかに発酵が続いている場合があります」として、開栓時の吹き出しに注意を促している。山形の酒田醗酵が出す火入れの発泡どぶろくも、ガス圧の高い酒として開栓の手順を案内している。</p>
        <h3 class="sub-h tight">揺らした直後も、<span class="accent">噴きやすい</span></h3>
        <p>天領酒造は「2時間以上の車移動後に開栓し、噴き出した事例があります」と書き、酒田醗酵は、届いたあとは「お酒が落ち着くまで冷蔵庫で数日置いて下さい」と案内している。nondo も、生のどぶろくは「可能な限り振動を避けて移動・保管してください」。<strong>持ち帰った日や届いた日に、すぐ開けない</strong>のがいちばんの予防だ。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="open">
{section_meta("04", "HOW TO OPEN / 開け方")}
      <div class="prose">
        <h2 class="sub-h">噴き出さない、<span class="accent">6つの手順</span>。</h2>
        <p>蔵やメーカーの公式の手順を突き合わせると、言っていることはほとんど同じだった。共通する流れを、順番に並べる。</p>
        <ol class="steps">
          <li><strong>よく冷やす</strong>　冷蔵庫でしっかり冷やしたまま開ける。天領酒造は「暖かい状態では、噴き出しや開栓困難の原因になります」。持ち帰った直後や届いた直後は、冷蔵庫で落ち着かせる。</li>
          <li><strong>立てておく</strong>　冷蔵庫の中でも寝かせない。栓にガス抜きの穴がある瓶は、横にしないよう案内されている（小金井酒造・仙醸）。</li>
          <li><strong>振らない</strong>　にごっていても、開ける前に振って混ぜない。混ぜるのは、ガスが抜けてから。</li>
          <li><strong>汚れてよい場所で</strong>　汚れて困る物のそばでは開けない。天領酒造は、心配なら浴室などで開けるようすすめている。瓶の下にボウルを置き、タオルや布巾を用意する（nondo・酒田醗酵・金井酒造店）。</li>
          <li><strong>少し緩めて、閉める</strong>　栓を一気に開けない。少し緩めてガスを逃がし、泡が上がってきたら閉める。落ち着いたら、また少し緩める。これを繰り返す。nondo は「ガス抜きが完了するまで20分以上かかる場合も」と書いている。</li>
          <li><strong>混ぜてから注ぐ</strong>　ガスが抜けたら、栓を閉めて瓶をゆっくり上下に返し、沈んだ澱（おり）を混ぜる。nondo は、ボウルにあけてお玉で混ぜてから取り分ける方法も案内している。</li>
        </ol>
        <p>混ぜる順番は、蔵によって少し違う。平和酒造は「振る前に開栓し、再度キャップを閉めてゆっくりと混ぜてください」と、先に開けてから混ぜる。酒田醗酵は、ガス抜きと天地返しを交互に2〜3回繰り返す手順を示している。逆に、みんなのさかぐらの微発泡どぶろく「いちごヨーグル」のように、「開栓前は軽く上下に混ぜてから」と案内する商品もある。<strong>瓶やラベルに手順が書いてあれば、それがいちばん確か</strong>だ。</p>
        <h3 class="sub-h tight">やってはいけないこと</h3>
        <ul class="answer-list">
          <li><strong>ぬるいまま開ける</strong>　圧力が高くなっていて、噴き出しやすい。</li>
          <li><strong>振ってから開ける</strong>　ガスが一気に出る。</li>
          <li><strong>ガラスの容器に移し替える</strong>　天領酒造は「ガラス容器への移し替えは絶対にしないでください」「内圧により破損する危険があります」としている。移すなら、炭酸飲料に使えるPETボトルに。</li>
          <li><strong>開けかけで放っておく</strong>　室内に置いていた炭酸飲料の瓶で、栓の留め具をはがして置いたところ、1〜2分後に栓が飛び出して目に当たった事故が報告されている（製品評価技術基盤機構）。開けると決めたら、目を離さない。</li>
        </ul>
        <div class="callout">
          <div class="callout__label">噴き出してしまったら</div>
          <p>泡が上がってきたら栓を閉め、落ち着くのを待ってから、また少しずつ開けてください。山岡酒造は「液面を注意しながら、根気よく開け閉め」するよう案内しています。キャップの部分から漏れていたら、nondo の案内のように清潔な布巾で拭き取ります。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section" id="keep">
{section_meta("05", "STORAGE / 保存方法")}
      <div class="prose">
        <h2 class="sub-h">冷蔵庫に、<span class="accent">立てて</span>、光を避ける。</h2>
        <p>どぶろくを名指しした公的な保存温度は、見当たらない。参考になるのは日本酒の目安で、酒類総合研究所は<strong>生酒・発泡性清酒・吟醸酒は「４℃以下」</strong>で、原則として冷蔵庫に、推奨温度がわからない酒は「５～15℃」の涼しい場所に、としている。蔵の表示では、nondo の生どぶろくが「3度以下」、天領酒造の生どぶろくとハッピー太郎醸造所が「5℃以下」、Cultiva が銘柄により「4℃以下」「10℃以下」。<strong>生のどぶろくは、冷蔵庫に入れるのが基本</strong>と考えてよい。</p>
        <p>温度のほかに気をつけたいのが、光と向きだ。酒類総合研究所は、日本酒を傷める3つの要素を「温度」「光」「酸素」とし、紫外線に当たると「日光臭」という玉ねぎのような異臭が出ること、長く置くと「老香（ひねか）」という焦げたような香りが出ることを挙げている。紫外線は蛍光灯の光にも含まれる。<strong>瓶は立てて保管するのが基本</strong>で、光が避けられないときは瓶を紙で包むのも効果的だという。</p>
        <h3 class="sub-h tight">常温で置いてもいい？</h3>
        <p>生のどぶろくは避けたい。nondo は「常温で放置すると瓶から吹き出す場合がございます」、Cultiva は火入れの酒でも「噴きこぼれや破瓶の恐れがあるため、常温放置はお避けください」と書いている。一方で、足立農醸の一回火入れの酒のように「常温保存可」、LINNÉ の「800 米」のように「冷蔵保管（10℃以下）推奨 常温可」とする酒もある。稲とアガベは、裏ラベルに「要冷蔵」とあれば冷蔵、なければ冷暗所、と案内している。<strong>ラベルの「要冷蔵」が判断の目印</strong>になる。</p>
        <h3 class="sub-h tight">冷凍してもいい？</h3>
        <p>瓶のどぶろくを家庭で冷凍するのは避けたい。酒類総合研究所は、冷凍庫（－18℃以下）で日本酒を保管すると「凍結し容器が破損してしまう可能性が高い」と注意している。</p>
        <p>ただし、<strong>はじめから冷凍で売られている商品</strong>は別だ。岐阜の三輪酒造は「白川郷」の銘柄で、発酵中のもろみを生で瓶に詰め、マイナス20度で凍らせて出荷する「冷凍どぶろく」を出している。同社は、解凍は流水（お湯は厳禁）か冷蔵庫で行い、「必ず開栓した後に解凍をして下さい」と注意している。冷凍の商品は、その商品の案内どおりに扱いたい。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="kigen">
{section_meta("06", "BEST BEFORE / 賞味期限")}
      <div class="prose">
        <h2 class="sub-h">お酒には、期限を<span class="accent">書かなくてよい</span>。</h2>
        <p>どぶろくの瓶を見て、賞味期限が見つからないことがある。それは表示漏れではない。食品表示基準（第3条第3項）は、<strong>酒類について「消費期限又は賞味期限」と「保存の方法」の表示を省略してよい</strong>と定めている。国税庁の Q&amp;A も同じで、表示する場合は食品表示基準に沿う必要がある、としている。</p>
        <p>お酒のラベルに必ず書かれるのは、製造者の名前と所在地、内容量、品目、アルコール分など（酒類業組合法）。日本酒の「製造時期（製造年月）」も、かつては必ず書く項目だったが、2023年1月から任意の記載になった。しかも<strong>どぶろくは清酒ではなく「その他の醸造酒」</strong>なので、清酒の表示のルールはそもそも当てはまらない。期限を書くかどうかは、蔵が決めている。</p>
        <h3 class="sub-h tight">蔵によって、<span class="accent">こんなに違う</span></h3>
        <ul class="answer-list">
          <li><strong>数字で書く</strong>　沖縄の NOMU醸造所は、どぶろく「TABERU」に「賞味期限 製造より6ヶ月（未開封時）」。神奈川の小金井酒造は「升屋のどぶろく」の賞味期限を「一か月」としている。</li>
          <li><strong>期限は無いと書く</strong>　平和酒造は、平和どぶろくについて「賞味期限はございませんが、開栓後はお早めに」。</li>
          <li><strong>目安として書く</strong>　東京駅酒造場は「BEST BEFOREの表示がありますが、消費期限ではありません」。</li>
          <li><strong>製造年月だけ書く</strong>　ハッピー太郎醸造所は、酒の商品ページに製造年月と「要冷蔵 5℃以下」を表示している。</li>
        </ul>
        <p>saketto 収録の蔵を調べた範囲では、多くの蔵が期限を書かず、「お早めに」とだけ案内していた。<strong>「どぶろくの賞味期限は○日」と一律に言える数字は無い</strong>。</p>
        <h3 class="sub-h tight">期限を過ぎたら、<span class="accent">飲めない</span>？</h3>
        <p>酒類総合研究所は、古くなったお酒について「古くなったお酒が原因で、健康上の問題が起きることはありませんが、貯蔵中の酸素・温度・光の影響で、酒質が変化していることが考えられます」としている。生酒についても「貯蔵により酒質は変わるものの、飲めなくなることではありません」。にごり酒は火入れをしないことが多く、「酒質が変わりやすいため賞味期限が短くなります」。いずれも、清酒などについての一般的な説明だ。</p>
        <p>つまり、期限は「その酒がいちばんおいしい時期」の目安と考えるとよい。生のどぶろくは、時間とともに味わいが変わっていく。平和酒造は、店で出す火入れをしないどぶろくについて、数日たって熟成が少しずつ進むと「旨みや香りの奥深さが増していく」と紹介している。<strong>見た目やにおいがおかしいと感じたら飲まず、気になることは蔵に問い合わせたい</strong>。</p>
        <h3 class="sub-h tight">開けたら、何日もつ？</h3>
        <p>どぶろくの開栓後の日数を示した公的な資料は見当たらない。酒類総合研究所が示す「遅くても１か月以内」は清酒（日本酒）についての目安で、生のどぶろくにはそのまま当てはめにくい。saketto 収録の蔵でも、日数を書いている蔵はなかった。案内がある蔵も「開栓後はお早めに」まで（Fermenteria の「サケベイビー」は「なるべく当日中に」）。開けたら<strong>栓をしっかり閉めて、立てて冷蔵庫へ</strong>。ガスは抜けていくので、しゅわしゅわ感を楽しむなら早めに（発泡するにごり酒について「その日のうち〜数日」と案内する蔵もある）。haccoba は、王冠を再び蓋に使えるとし、ワインやシャンパン用のストッパーがあればそれで栓をするよう勧めている。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="kura">
{section_meta("07", "BY BREWERY / 蔵ごとの公式表示")}
      <div class="prose">
        <h2 class="sub-h">{n_kura}蔵の、<span class="accent">公式の言葉</span>で。</h2>
        <p>saketto 収録の蔵が、公式サイトや公式ショップに書いている保存・開け方・期限の表示を集めた。表現は、なるべく原文のまま載せている。同じ蔵でも銘柄によって違うことがあるので、買った瓶のラベルも確かめてほしい。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare cmp--hozon">
          <thead><tr><th>蔵・銘柄</th><th>保存</th><th>開け方</th><th>期限・開栓後</th><th>出典</th></tr></thead>
          <tbody>
{kura_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">2026年12月に各蔵の公式サイト・公式ショップ・公式発表で確認（平和どぶろくは平和酒造株式会社が実行者のクラウドファンディングのページ）。公式に記載が見つからなかった項目は「記載なし」としています。商品の改定で表示が変わることがあります。</p>
    </section>
{divider()}
    <section class="section" id="carry">
{section_meta("08", "CARRY / 持ち帰る・届く・贈る")}
      <div class="prose">
        <h2 class="sub-h">届いたら、<span class="accent">すぐ冷蔵庫</span>へ。</h2>
        <p>生のどぶろくは、クール便で送る蔵も多い。NOMU醸造所は全商品をクール宅急便で送り、通常便は受け付けていない。さらに「クール便の保管期限は、最初の配達日より3日間」と、受け取りの期限まで案内している。不在が続くと返送されるので、受け取れる日に届くよう手配したい。</p>
        <p>弥栄醸造のように通常便とクール便を選べる蔵もあるが、同社は「要冷蔵の商品は、配送方法にかかわらず到着後に冷蔵保存してください」としている。届いたら箱から出して、<strong>立てて冷蔵庫に入れ、すぐには開けない</strong>。揺られてきた瓶は、冷蔵庫で落ち着かせてから開けるのが安全だ。</p>
        <p>蔵や店で買って持ち帰るときも同じ。保冷バッグがあると安心で、仙台駅の Fermenteria は、店頭のテイクアウトの生酒「サケベイビー」について、カップにガス抜きの穴があるので「必ず立てた状態で」持ち運ぶよう案内している。贈りものにするなら、要冷蔵であることと、開けるときの注意をひとこと添えたい。贈り方は<a href="gift.html">ギフトに贈るクラフトサケ</a>にもまとめた。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="uwazumi">
{section_meta("09", "LAYERS / 上澄みと澱")}
      <div class="prose">
        <h2 class="sub-h">上澄みから飲むか、<span class="accent">混ぜて</span>飲むか。</h2>
        <p>しばらく置いたどぶろくは、上が澄み、下に白い澱（おり）が沈む。澱は、もろみの中にある原料の米や米麹、その分解物、酵母のことだ（酒類総合研究所）。</p>
        <p>飲み方は好みでいい。新潟の朝日酒造は、にごり酒の楽しみ方として、混ぜてとろりとした口当たりにする飲み方と、<strong>まず上澄みのすっきりした味を楽しみ、飲み進めるにつれて澱の口当たりを加えていく</strong>飲み方を紹介している。一本で二つの味が楽しめるのは、こさない酒ならではだ。</p>
        <p>気をつけたいのは混ぜ方で、<strong>活性のものや生のどぶろくは、開ける前に振らない</strong>。開けてガスを抜いてから、ゆっくり瓶を上下に返して混ぜる。発泡しないにごり酒なら、ゆっくり振ってから注いでもよいとする蔵もあるが、迷ったら「開けてから混ぜる」と覚えておけば安全だ。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("10", "FAQ / よくある質問")}
      <div class="prose">
        <h3 class="sub-h tight">どぶろくの<span class="accent">賞味期限</span>はどれくらい？</h3>
        <p>決まった長さはありません。お酒は賞味期限の表示を省略できるため、期限を書くかどうか、何か月にするかは蔵が決めています。NOMU醸造所の「製造より6ヶ月（未開封時）」のように数字を書く蔵もあれば、平和酒造のように「賞味期限はございません」とする蔵もあります。ラベルと蔵の案内を確かめてください。</p>
        <h3 class="sub-h tight">賞味期限が<span class="accent">書いていない</span>のはなぜ？</h3>
        <p>食品表示基準で、酒類は「消費期限又は賞味期限」と「保存の方法」の表示を省略してよいとされているからです。表示漏れではありません。くわしくは<a href="#kigen">賞味期限</a>へ。</p>
        <h3 class="sub-h tight">期限切れのどぶろくは<span class="accent">飲める</span>？</h3>
        <p>酒類総合研究所は、古くなったお酒が原因で健康上の問題が起きることはないが、酒質は変化していると説明しています（清酒などについての一般的な説明）。味や香りは変わっているので、見た目やにおいがおかしいと感じたら飲まないでください。</p>
        <h3 class="sub-h tight">開けたあと、<span class="accent">何日</span>もつ？</h3>
        <p>どぶろくについて日数を示した公的な資料は見当たりません。「お早めに」とする蔵が多く、鳥取県の上代は約1週間を目安にしています。栓をしっかり閉め、立てて冷蔵庫に入れ、早めに飲み切ってください。</p>
        <h3 class="sub-h tight">常温で保存できる？</h3>
        <p>生のどぶろくはできません。常温では発酵が進み、噴き出しや瓶が割れるおそれがあります。火入れの酒には「常温保存可」とするものもあるので、ラベルの「要冷蔵」の有無で判断してください。</p>
        <h3 class="sub-h tight">冷凍できる？</h3>
        <p>瓶のまま家庭で冷凍するのは避けてください。酒類総合研究所は、冷凍庫で保管すると容器が破損する可能性が高いと注意しています。冷凍で売られている商品は、その商品の案内に従ってください。</p>
        <h3 class="sub-h tight">開けたら<span class="accent">噴き出して</span>しまった。</h3>
        <p>泡が上がってきたら栓を閉め、落ち着くのを待ってから、また少しずつ開けてください。次からは、よく冷やし、振らずに、栓を少し緩めてはガスを抜く——を繰り返します。くわしくは<a href="#open">開け方</a>へ。</p>
        <h3 class="sub-h tight">どれくらい冷やせば<span class="accent">噴かない</span>？</h3>
        <p>決まった温度はありませんが、冷蔵庫でしっかり冷やすのが基本です。蔵の表示では、nondo の生どぶろくが「3度以下」、天領酒造の生どぶろくが「5℃以下」で冷蔵保存するよう案内しています。冷えていても、少しずつ開けてください。</p>
        <h3 class="sub-h tight">ペットボトルに<span class="accent">移し替えて</span>もいい？</h3>
        <p>ガラスの容器には移さないでください（内圧で割れる危険があります）。移すなら炭酸飲料に使えるPETボトルを使い、水やお茶用のボトルは使わないよう、天領酒造は注意しています。</p>
        <h3 class="sub-h tight">上澄みだけ飲んでもいい？</h3>
        <p>かまいません。上澄みはすっきり、混ぜればとろりと、一本で違う味が楽しめます。混ぜるときは、ガスを抜いてから瓶をゆっくり上下に返してください。</p>
        <h3 class="sub-h tight">温めて飲んでもいい？</h3>
        <p>銘柄によります。nondo は火入れのどぶろくを「冬はお燗にして」とすすめています。生や活性のものは、温めるとガスが出やすくなるので、まず冷えた状態でガスを抜いておくと安心です。温め方は<a href="doburoku-nomikata.html">どぶろくの飲み方</a>にまとめています。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("11", "READ ON / もっと知る")}
      <div class="prose">
        <p>扱い方がわかったら、次は一本を選ぶ番。どぶろくとはどんな酒か、どこで買えるかも、あわせてどうぞ。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="doburoku.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">どぶろくとは</div>
          </a>
          <a href="nomikata.html">
            <div class="readmore__k">KNOW</div>
            <div class="readmore__t">クラフトサケの飲み方</div>
          </a>
          <a href="doko-de-kaeru.html">
            <div class="readmore__k">CHOOSE</div>
            <div class="readmore__t">どこで買える？</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("どぶろくの開け方・保存方法・賞味期限 — 噴き出さない6つの手順",
                     f"どぶろくは、よく冷やして立てたまま、栓を少しずつ緩めてガスを抜きながら開ける。保存は冷蔵庫に立てて光を避ける。お酒は賞味期限の表示を省略できるため期限は蔵ごとに違う。噴き出す理由、常温・冷凍の可否、開封後の目安、{n_kura}蔵の公式表示一覧まで解説します。",
                     "/guide/doburoku-hozon.html", "article")
    html += masthead(article_masthead_label("doburoku-hozon"), "A Field Guide")
    html += article_crumbs("doburoku-hozon")
    html += hero(
        article_eyebrow("doburoku-hozon"),
        'どぶろくの<br><span class="accent">開け方・保存・<br>賞味期限</span>',
        "冷やして、ゆっくり。瓶の中でまだ発酵している酒の、噴き出さない開け方、冷蔵庫での置き方、賞味期限の読み方を、蔵の公式の言葉とともに。")
    html += body
    html += footer()
    return html



# ────────────── 記事：どぶろくを家で作ると違法？（KNOW） ──────────────

def build_jikasei():
    # 🔴 嘘ゼロ：2026-12-09 に一次資料で作成（調査メモ: ナレッジ/記事調査_20261209/jikasei_houritsu.md）。🔴 レシピ・作り方は書かない
    #   酒税法（現行・2026-05-25施行版）https://laws.e-gov.go.jp/law/328AC0000000006
    #     第2条（酒類＝1度以上）第3条第24号・第25号（酒母・もろみ）第7条（製造免許・最低製造数量 その他の醸造酒6kL）第8条（酒母・もろみの免許）
    #     第43条第1項・第11項・第12項（みなし製造・自家製の例外・販売禁止）第54条（十年以下の拘禁刑又は百万円以下の罰金・未遂・没収）第56条第1項第4号・第7号
    #     「懲役」→「拘禁刑」は 2025-06-01 施行（令和4年法律第68号）
    #   施行令 第50条第14項 https://laws.e-gov.go.jp/law/337CO0000000097 ／施行規則 第13条第3項 https://laws.e-gov.go.jp/law/337M50000040026
    #   国税庁 Q&A 自家醸造 Q1（32.htm）・梅酒をふるまう（35.htm）・ビールキット（34.htm）https://www.nta.go.jp/taxes/sake/qa/06/
    #   国税庁 法令解釈通達 第3条（もろみは「アルコール分の有無を問わない」）2-02.htm ／第7条（試験製造免許は自家用目的を対象としない）2-04.htm ／第43条（同居の親族）2-18.htm
    #   最高裁 平成元年12月14日 第一小法廷判決 昭和61(あ)1226 刑集43巻13号841頁 https://www.courts.go.jp/hanrei/50336/detail2/index.html
    #   福岡高裁 昭和33年2月18日判決（自家用の意図でも処罰）https://www.courts.go.jp/assets/hanrei/hanrei-pdf-23684.pdf
    #   構造改革特別区域法 第25条（どぶろく特区）・第27条（清酒の製造体験）https://laws.e-gov.go.jp/law/414AC0000000189
    #   国税庁 特区の手引 menkyo2.pdf ／酒のしおり（令和8年7月）付表3・付表8（令和6年度末 濁酒164場・清酒製造体験 承認4件）14-1.pdf・14-3.pdf 2026-12-23確認
    #   内閣府 特区マニュアル 712（清酒の製造体験の定義）https://www.chisou.go.jp/tiiki/kouzou2/manual/05_kouzou_zaimusyo.pdf
    #   農林水産省 甘酒・白酒 https://www.maff.go.jp/j/heya/sodan/1201/a02.html （米麹甘酒は1%未満・白酒は家庭でつくることは禁止）
    #   1899年の自家醸造禁止：国税庁 https://www.nta.go.jp/taxes/sake/koujikin/pdf/0021012-102_01.pdf （build_doburoku と同じ書き方）
    #   🔴 書かないこと：「1%未満に管理すれば家で発酵させてよい」／「懲役10年」／「意図せず1%を超えたら処罰される（されない）」と断定／
    #     判決を被告人名・どぶろくの事件として断定（判決文に名前も「どぶろく」の語も無い）／「最高裁が酒を造る権利を否定した」／
    #     「日本酒は梅酒に使えない」と一律に書く（条件は20度以上・課税済み）／一般の蔵の体験で参加者の法的立場を断定／特区の件数を日付なしで
    from visit_info import VISIT as _V

    rows = [
        ("米・米麹・水でどぶろくを仕込む", "ng", "できない", "免許なしで酒類や、酒母・もろみを造ることになる（第7条・第8条・第54条）"),
        ("自分で飲むだけ、人にあげるだけ", "ng", "できない", "目的を問わず免許が要る。最高裁も合憲と判断（平成元年12月14日判決）"),
        ("米麹で甘酒を作る", "ok", "できる", "米麹の甘酒はアルコール1%未満で、お酒ではない（農林水産省）"),
        ("焼酎などに梅を漬けて、自分で飲む", "ok", "できる", "20度以上・酒税課税済みの酒を使い、漬けたあと発酵させない場合に限る（第43条第11項）"),
        ("自家製の梅酒を、無償でふるまう・贈る", "ok", "できる", "無償なら問題ない（国税庁 Q&amp;A）"),
        ("焼酎などに米・麹・ぶどうを漬ける", "ng", "できない", "混ぜてはいけない物品として法令に明記（施行規則第13条第3項）"),
        ("漬けたあとで発酵させる", "ng", "できない", "例外は「混和後新たにアルコール分が一度以上の発酵がない」場合だけ（施行令第50条）"),
        ("自家製の梅酒を売る", "ng", "できない", "販売は禁止（第43条第12項・第56条）"),
        ("ビールキットで造る", "warn", "条件つき", "1度以上になれば免許が要る。国税庁は1度未満になるよう案内している"),
        ("趣味のために試験製造免許を取る", "ng", "取れない", "自家用の酒を造る目的は、試験製造免許の対象にならない（国税庁の通達）"),
        ("どぶろく特区で造る", "warn", "条件つき", "特区内で農家民宿などを営む農業者が対象。製造免許は必要（特区法第25条）"),
    ]
    mark = {"ok": '<span class="verdict verdict--ok">○ {}</span>', "ng": '<span class="verdict verdict--ng">× {}</span>',
            "warn": '<span class="verdict verdict--warn">△ {}</span>'}
    rows_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="判定">{mark[k].format(v)}</td><td data-label="理由">{r}</td></tr>\n'
                        for a, k, v, r in rows)

    yamane = _V.get("yamane", {})
    mingura = _V.get("mingura", {})

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "ANSWER / 結論")}
      <div class="prose">
        <p class="lead">どぶろくを家で作ることは、<span class="accent">違法</span>だ。製造免許を受けずにアルコール分1度以上の酒を造ると酒税法違反になり、自分で飲むためだけでも変わらない。刑は<strong>「十年以下の拘禁刑又は百万円以下の罰金」</strong>（酒税法第54条）。</p>
        <p>ネットで作り方を調べると、甘酒やヨーグルトメーカーを使う「自家製どぶろく」の話が出てくる。けれども日本の法律では、材料や道具が何であれ、免許なしでお酒を造ること自体ができない。saketto は作り方を載せない。代わりに、<strong>何がだめで、何ならよいのか</strong>を、条文と国税庁の資料、最高裁の判決をもとに整理する。</p>
        <p>先に要点を3つ書いておく。</p>
        <ul class="answer-list">
          <li><strong>罰則</strong>　免許なしで酒類・酒母・もろみを造ると、十年以下の拘禁刑または百万円以下の罰金。造りかけでも同じ刑になる。</li>
          <li><strong>自分で飲むだけでも</strong>　違法。最高裁は1989年（平成元年）、自分で飲むための酒造りを罰しても憲法違反ではないと判断している。</li>
          <li><strong>できること</strong>　米麹の甘酒づくり、条件を守った梅酒づくり、蔵の見学や体験、そして蔵が造ったどぶろくを買って飲むこと。</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "CHART / できること・できないこと")}
      <div class="prose">
        <h2 class="sub-h">家でやってよいこと、<span class="accent">いけないこと</span>。</h2>
        <p>よく聞かれるものを、表にまとめた。「○」は免許なしでできること、「×」はできないこと、「△」は条件しだいのこと。根拠の条文と資料は、下の節でくわしく書く。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare cmp--verdict">
          <thead><tr><th>やりたいこと</th><th>判定</th><th>理由・根拠</th></tr></thead>
          <tbody>
{rows_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：酒税法・同施行令・同施行規則（e-Gov法令検索、現行版）、国税庁「酒税法等に関するQ&amp;A【自家醸造】」・法令解釈通達、最高裁判所 平成元年12月14日 第一小法廷判決、構造改革特別区域法、農林水産省「消費者の部屋」。法令・判決・農林水産省は2026年12月に確認、国税庁の資料はInternet Archiveの保存版（2026年）で確認。</p>
    </section>
{divider()}
    <section class="section" id="law">
{section_meta("03", "LAW / 酒税法のしくみ")}
      <div class="prose">
        <h2 class="sub-h">1度以上は「お酒」。造るには<span class="accent">免許</span>が要る。</h2>
        <p>酒税法は、<strong>アルコール分1度以上の飲料</strong>を「酒類」と決めている（第2条）。どぶろくは米・米麹・水を発酵させた、こさない酒で、清酒ではなく「その他の醸造酒」にあたる（<a href="doburoku.html">どぶろくとは</a>）。</p>
        <p>酒類を造ろうとする人は、造る酒の品目ごと、製造場ごとに、税務署長の<strong>製造免許</strong>を受けなければならない（第7条第1項）。そして免許は、1年間に造る見込みの量が一定に届かないと受けられない。この「最低製造数量」は、清酒で60キロリットル、どぶろくが入る「その他の醸造酒」で<strong>6キロリットル</strong>（同条第2項）。720mlの瓶にすると8,000本を超える量で、家庭で飲む分を造るための免許は、制度の上で用意されていない。</p>
        <p>酒税法が免許を求めるのは、できあがった酒だけではない。<strong>酒母（しゅぼ）ともろみ</strong>も、造るには免許が要る（第8条）。酒母は酵母を育てたもの、もろみは原料に発酵させる手段を講じたもので、国税庁の通達は、どちらも<strong>「アルコール分の有無を問わない」</strong>としている。もろみについては、冷やすなどして1度未満に抑えていても、ふつうに置いておけば1度以上になるものは含まれる、とまで書かれている。</p>
        <h3 class="sub-h tight">罰則は、<span class="accent">十年以下の拘禁刑</span></h3>
        <p>免許を受けずに酒類・酒母・もろみを造った人は、<strong>十年以下の拘禁刑又は百万円以下の罰金</strong>に処せられる（第54条第1項）。造りはじめて完成しなかった場合も同じ刑で（同条第2項）、造った酒や原料、器具や容器は没収される（同条第4項）。造る目的で原料や器具を準備しただけでも、<strong>一年以下の拘禁刑又は五十万円以下の罰金</strong>の対象になる（第56条第1項第7号）。</p>
        <p>なお、以前は「懲役」と書かれていたが、刑法の改正にあわせて2025年6月1日から「拘禁刑」に変わった。国税庁の古い案内には「懲役」の表記が残っているものもある。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="saiban">
{section_meta("04", "JUDGMENT / 自分で飲むだけでも")}
      <div class="prose">
        <h2 class="sub-h">「売らないなら、いいのでは？」に、<span class="accent">最高裁</span>が答えた。</h2>
        <p>自分で飲む酒まで取り締まるのはおかしい——そう争った裁判がある。いわゆる「どぶろく裁判」として知られる、<strong>最高裁判所 平成元年（1989年）12月14日 第一小法廷判決</strong>だ（昭和61年(あ)第1226号、刑集43巻13号841頁）。</p>
        <p>上告した側は、自分で飲むための酒造りは放っておいても酒税が減るおそれがなく、それを罰するのは個人の酒造りの自由を理由なく制限するもので、憲法31条・13条に反すると主張した。最高裁はこれを退け、裁判要旨は次のとおり。</p>
        <blockquote class="quote">酒税法七条一項、五四条一項の規定は、自己消費目的の酒類製造を処罰する場合においても、憲法三一条、一三条に違反しない。</blockquote>
        <p>理由として判決は、自分で飲むための酒造りでも、放っておけば「酒税収入の減少など酒税の徴収確保に支障を生じる事態が予想される」ため、法律は<strong>「製造目的のいかんを問わず」</strong>酒造りを一律に免許の対象にした、と述べている。自分で飲むための酒造りの自由が制約されるとしても、その規制は立法府の裁量の範囲を明らかに超えるほど不合理とはいえない、という判断だ。</p>
        <p>それより前の高等裁判所の判決にも、免許なしで焼酎を造れば「たとえこれを自家用にのみ供する意図であつたとしても」処罰される、としたものがある（福岡高裁 昭和33年2月18日判決）。<strong>量が少なくても、売らなくても、目的は関係ない</strong>というのが、これらの判決の考え方だ。</p>
        <div class="callout">
          <div class="callout__label">編集部より</div>
          <p>裁判所が公開している判決文には、被告人の名前も「どぶろく」という言葉も出てきません（「酒類製造」とだけ書かれています）。この記事では、判決文で確かめられる内容だけを紹介しています。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section" id="umeshu">
{section_meta("05", "EXCEPTION / 梅酒はなぜ作れる？")}
      <div class="prose">
        <h2 class="sub-h">梅酒は「例外」。どぶろくは<span class="accent">例外に入らない</span>。</h2>
        <p>家で梅酒を漬ける人は多い。それが許されているのは、法律に<strong>はっきりした例外</strong>があるからだ。</p>
        <p>酒税法では、お酒に水以外のものを混ぜて、混ぜたあともお酒であれば、<strong>新しくお酒を造ったものとみなされる</strong>（第43条第1項、みなし製造）。焼酎に梅を漬けるのも、本来はこれにあたる。ただし、消費者が自分で飲むために混ぜる場合は、条件を満たせば製造にあたらないとされている（同条第11項）。条件は次の3つだ（施行令第50条第14項・施行規則第13条第3項）。</p>
        <ul class="answer-list">
          <li><strong>使う酒</strong>　アルコール分20度以上で、酒税が課税済みのもの。</li>
          <li><strong>混ぜるもの</strong>　米・麦などの穀類やでんぷん、<strong>それらのこうじ</strong>、ぶどう（やまぶどうを含む）、酒かすなどは混ぜてはいけない。</li>
          <li><strong>発酵させない</strong>　混ぜたあと、新たにアルコール分が1度以上増える発酵がないこと。</li>
        </ul>
        <p>「自分で」には同居の親族も含まれる（国税庁の通達）。国税庁の Q&amp;A によれば、自分で飲むために作った梅酒を、ホームパーティーで友人にふるまったり贈ったりするのは、無償なら問題ない。一方、この例外で作った酒は<strong>販売してはならない</strong>（第43条第12項）。</p>
        <p>どぶろくは、この例外にまったく当てはまらない。米や米こうじは混ぜてはいけないものとして名指しされているうえ、どぶろくは「お酒に何かを漬ける」のではなく、米を発酵させてお酒そのものを生み出す造りだからだ。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="amazake">
{section_meta("06", "AMAZAKE / 甘酒・ヨーグルトメーカーは？")}
      <div class="prose">
        <h2 class="sub-h">甘酒は作ってよい。<span class="accent">その先</span>が問題になる。</h2>
        <p>米麹の甘酒は、麹の酵素が米のでんぷんを糖に変えた飲みものだ。農林水産省は、米麹の甘酒のアルコール度数を<strong>1%未満</strong>としている。1度未満の飲料は酒類ではないので（酒税法第2条）、<strong>米麹で甘酒を作ることは、家でしてかまわない</strong>。ヨーグルトメーカーで甘酒を作ってもよい。</p>
        <p>問題は、その先だ。どぶろくは、麹が糖を作るのと同時に、<strong>酵母がその糖をアルコールに変えていく</strong>酒である（<a href="doburoku.html#amazake">甘酒との違い</a>）。ネットで見かける「甘酒から作るどぶろく」「ヨーグルトメーカーで作るどぶろく」は、どれも酵母にアルコール発酵をさせる話で、材料や道具が身近でも、やっていることは酒やもろみの製造になる。</p>
        <h3 class="sub-h tight">「1%未満に抑えれば大丈夫」とは<span class="accent">言えない</span></h3>
        <p>「アルコールが1%を超えなければお酒ではないから、大丈夫」という説明を見かけることもある。確かに、1度未満の飲料は酒類ではない。国税庁もビールキットについて、取扱説明書に沿って「アルコール分が1度未満となるようにしてください」と案内している。</p>
        <p>けれども、さきに書いたとおり、酒税法はもろみの製造にも免許を求め、国税庁の通達は、もろみを「アルコール分の有無を問わない」ものとしている。<strong>発酵を管理して1%未満に保てば家でどぶろくを仕込んでよい、とする公的な資料は見当たらない</strong>。</p>
        <p>なお、甘酒を置いておいたら発酵してしまった、といった意図しないケースの扱いを説明した公的資料も、saketto では見つけられなかった。米麹の甘酒は品質が変わりやすいので、酒類総合研究所は「都度甘酒を造る方がいいでしょう」としている。</p>
        <p>ちなみに、ひな祭りの<strong>白酒（しろざけ）</strong>は甘酒とは別物で、アルコール度数は10%前後ある。農林水産省は「家庭でつくることは禁止されています」と書いている。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("07", "HISTORY / なぜ禁止されているのか")}
      <div class="prose">
        <h2 class="sub-h">家の酒が、<span class="accent">消えた</span>理由。</h2>
        <p>国税庁の資料に収められた論評によると、自家用の酒造りが原則として禁じられたのは1899年（明治32年）。同じ報告書の本文は、沖縄の宮古・八重山では大正期まで認められていたと記している。以来、家庭の酒造りは法律の外に置かれてきた。</p>
        <p>なぜ禁じるのか。最高裁の判決が挙げた理由は、<strong>酒税は国の重要な財政収入で、その徴収を確保するため</strong>というものだった。自分で飲む分を認めれば、その分だけ酒税が納められない酒が増える、という考え方だ。</p>
        <p>福島の蔵 haccoba が復刻した<a href="hanamoto.html">花酛（はなもと）</a>を、haccoba は「その昔、各家庭で酒づくりを楽しんでいた時代」の製法として紹介している。代表の佐藤太亮氏は、花酛について「法的な規制によって廃れました」と語っている（MONOist、2025年1月）。いまその味に出会えるのは、免許を持つ蔵が造った酒の中だけだ。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="tokku">
{section_meta("08", "TOKKU / どぶろく特区")}
      <div class="prose">
        <h2 class="sub-h">特区でも、<span class="accent">免許</span>は要る。</h2>
        <p>「どぶろく特区なら造れる」と聞いたことがあるかもしれない。これは構造改革特別区域法の特例で、正確には次のような制度だ。</p>
        <p>国の認定を受けた特区の中で、<strong>農家民宿や農園レストランなど、お酒を自分の店で出す商売をしている農業者</strong>が、自分で作った米（これに準ずるものを含む）を使って、こさない濁酒を、特区内の自分の製造場で造る場合に、年6キロリットルの最低製造数量が適用されない（特区法第25条）。外れるのは量の条件だけで、<strong>製造免許そのものは必要</strong>だ。ほかの免許の要件は審査される。</p>
        <p>つまり、特区に住んでいれば誰でも家で造れる、という制度ではない。国税庁「酒のしおり（令和8年7月）」付表によれば、この特例でどぶろくの製造免許を受けた製造場は、<strong>令和6年度末（2025年3月31日）時点で164</strong>ある。特区のどぶろくは、農家民宿や農園レストランで、その土地の米の酒として味わえる。全国の特区の名前と、飲める・買える場所は<a href="doburoku-tokku.html">どぶろく特区とは</a>に一覧でまとめた。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="taiken">
{section_meta("09", "EXPERIENCE / 合法に「造る」に触れる")}
      <div class="prose">
        <h2 class="sub-h">造りたいなら、<span class="accent">蔵へ</span>行く。</h2>
        <p>自分の手で造ってみたい、という気持ちに応える場所もある。どれも、<strong>製造免許を持つ蔵が開いている</strong>ものだ。</p>
        <ul class="answer-list">
          <li><a href="../brewery/yamane.html"><strong>やまね酒造（埼玉・飯能）</strong></a>　{yamane.get("tour", "")}（2022年掲載の案内）</li>
          <li><a href="../brewery/mingura.html"><strong>みんなのさかぐら（岩手・大船渡）</strong></a>　{mingura.get("tour", "")}</li>
        </ul>
        <p>見学なら、もっと身近だ。茨城の<a href="../brewery/tsuchiura.html">土浦醸造</a>は醸造工程の見学から試飲までのプログラムを、滋賀の<a href="../brewery/happy-taro.html">ハッピー太郎醸造所</a>や新潟の<a href="../brewery/lagoon.html">LAGOON BREWERY</a>は予約制の見学を案内している。東京駅や仙台駅のエキナカの蔵のように、ガラス越しにタンクが見える蔵もある。訪ねられる蔵は<a href="nomeru-kura.html">クラフトサケ・どぶろくが飲める醸造所</a>にまとめた。</p>
        <p>法律の上にも、体験のための制度がある。構造改革特区の「清酒の製造体験」の特例（特区法第27条）で、清酒の製造免許を持つ蔵が、特区内の施設に体験用の製造場を設けられる。内閣府のマニュアルは、この体験を「認定計画特定清酒製造者の指導の下」で「清酒の製造工程（例えば、もろみの仕込み等）に自ら携わること」と説明している。対象は清酒（こした酒）で、令和6年度末の承認件数は4件と、まだ少ない（酒のしおり 付表8）。</p>
        <div class="callout">
          <div class="callout__label">参加する前に</div>
          <p>体験の内容・日程・年齢の条件は蔵ごとに違い、酒造りの状況で受け付けられないこともあります。申し込む前に、各蔵の公式の案内を確かめてください。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("10", "DRINK / 蔵のどぶろくを飲む")}
      <div class="prose">
        <h2 class="sub-h">いちばんの近道は、<span class="accent">造り手</span>の一本。</h2>
        <p>家で造れないぶん、いまは<strong>免許を持つ小さな蔵が、驚くほど多様などぶろくを造っている</strong>。米と麹だけの古典的なもの、ホップや果実を合わせたもの、搾りたての生のもの。saketto では、どぶろくを造る蔵の酒を、確認できたスペックと買える場所といっしょに収録している。</p>
        <p>生のどぶろくは瓶の中で発酵が続いていることがあり、開け方と保存にコツがいる。買ったら、<a href="doburoku-hozon.html">どぶろくの開け方・保存方法・賞味期限</a>も読んでおきたい。</p>
        <div class="pill-links">
          <a href="../genre/#g-doburoku">ジャンル「古典どぶろく」から<span class="arr">→</span></a>
          <a href="osusume.html">おすすめ12選<span class="arr">→</span></a>
          <a href="doko-de-kaeru.html">どこで買える？<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("11", "FAQ / よくある質問")}
      <div class="prose">
        <h3 class="sub-h tight">少しだけ、自分で飲む分なら<span class="accent">いい</span>？</h3>
        <p>いいえ。無免許の製造を罰する規定（第54条）は、量や目的で区別していません。最高裁は、自分で飲むための酒造りを罰しても憲法に違反しないと判断しています（平成元年12月14日判決）。くわしくは<a href="#saiban">自分で飲むだけでも</a>へ。</p>
        <h3 class="sub-h tight">罰則は<span class="accent">どれくらい</span>？</h3>
        <p>免許を受けずに酒類・酒母・もろみを造ると、十年以下の拘禁刑または百万円以下の罰金です（酒税法第54条）。完成しなくても同じで、造る目的で原料や器具を準備しただけでも、一年以下の拘禁刑または五十万円以下の罰金の対象になります（第56条）。</p>
        <h3 class="sub-h tight">甘酒を作るのは<span class="accent">大丈夫</span>？</h3>
        <p>米麹の甘酒はアルコール1%未満（農林水産省）で、お酒ではないので作ってかまいません。ただし、酵母でアルコール発酵させてどぶろくにすることはできません。くわしくは<a href="#amazake">甘酒・ヨーグルトメーカーは？</a>へ。</p>
        <h3 class="sub-h tight">梅酒に<span class="accent">日本酒</span>を使ってもいい？</h3>
        <p>日本酒でも焼酎でも、使える酒はアルコール分20度以上で酒税が課税済みのものに限られます。20度未満の日本酒は使えません。漬ける前に、ラベルの度数を確かめてください。米・麹・ぶどうは、どの酒にも漬けてはいけません。</p>
        <h3 class="sub-h tight">自家製の梅酒を、人にあげてもいい？</h3>
        <p>無償でふるまったり贈ったりするのは問題ありません（国税庁 Q&amp;A）。販売はできません。</p>
        <h3 class="sub-h tight">自家製の果実酒が<span class="accent">発酵</span>してしまったら？</h3>
        <p>家庭での例外は「混ぜたあと、新たにアルコール分1度以上の発酵がないもの」に限られています（施行令第50条）。発酵させる造り方はできません。</p>
        <h3 class="sub-h tight">ビールキットは<span class="accent">違法</span>？</h3>
        <p>できあがりがアルコール分1度以上になれば、免許が必要です。国税庁は、取扱説明書に沿ってアルコール分が1度未満になるようにと案内しています。</p>
        <h3 class="sub-h tight">趣味で<span class="accent">免許</span>を取れない？</h3>
        <p>取れません。どぶろくの免許は年6キロリットル以上を造る見込みが要り、研究のための「試験製造免許」も、国税庁の通達で、自家用の酒を造る目的なら対象にならないとされています。</p>
        <h3 class="sub-h tight">どぶろく特区に住めば、造れる？</h3>
        <p>いいえ。特区の特例は、特区内で農家民宿などを営む農業者が、自分で作った米で、自分の製造場で造る場合に、最低製造数量を外すものです。製造免許は必要です。くわしくは<a href="#tokku">どぶろく特区</a>へ。</p>
        <h3 class="sub-h tight">酒蔵の仕込み体験とは？</h3>
        <p>製造免許を持つ蔵が、自分の製造場で開いているものです。参加者の法的な扱いを説明した公的な資料は見当たらないため、参加できるかどうか、どこまで作業できるかは、各蔵の案内に従ってください。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("12", "READ ON / もっと知る")}
      <div class="prose">
        <p>どぶろくがどんな酒なのか、いまどこで飲めるのか。法律の線の内側で、どぶろくを楽しむための記事。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="doburoku.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">どぶろくとは</div>
          </a>
          <a href="nomeru-kura.html">
            <div class="readmore__k">CHOOSE</div>
            <div class="readmore__t">飲める醸造所</div>
          </a>
          <a href="hanamoto.html">
            <div class="readmore__k">DEEP</div>
            <div class="readmore__t">花酛とは</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("どぶろくを家で作ると違法？ 自家醸造の法律と罰則、梅酒・甘酒との違い",
                     "どぶろくを家で作ることは、自分で飲むためでも酒税法違反（十年以下の拘禁刑又は百万円以下の罰金）。梅酒は作れてどぶろくはだめな理由、甘酒やヨーグルトメーカー、どぶろく特区、最高裁の「どぶろく裁判」、合法に楽しむ方法まで、条文と国税庁資料で解説します。",
                     "/guide/doburoku-jikasei.html", "article")
    html += masthead(article_masthead_label("doburoku-jikasei"), "A Field Guide")
    html += article_crumbs("doburoku-jikasei")
    html += hero(
        article_eyebrow("doburoku-jikasei"),
        'どぶろくは、<br>家で<span class="accent">作れる</span>？',
        "答えは「作れない」。自分で飲むだけでも、少しだけでも。法律の線と、その内側でどぶろくを楽しむ方法。")
    html += body
    html += footer()
    return html


# ────────────── 記事：マッコリと甘酒の違い（KNOW） ──────────────

def build_makkori():
    # 🔴 嘘ゼロ：2026-12-10 に一次資料で作成（調査メモ: ナレッジ/記事調査_20261210/makgeolli.md・amazake.md）
    #   甘酒2種・米麹甘酒1%未満：農林水産省 https://www.maff.go.jp/j/heya/sodan/1201/a02.html
    #   麹の糖化・酒粕のアルコール約8%・マッコリは「どぶろくに近い」：酒類総合研究所 https://www.nrib.go.jp/sake/sakefaq01.html ・sakefaq01a.html
    #   米麹甘酒は砂糖不使用：マルコメ https://www.marukome.co.jp/amazake/faq/ ／八海醸造「アルコール発酵が起こりません」https://www.amasake.jp/faq/
    #   酒粕入り甘酒：森永製菓 商品ページ PRD2009-08-0165・Q&A id=54/4249/4250/4251（1%未満・清涼飲料水・保護者の判断・控える）
    #   清涼飲料水＝酒精分1容量%未満：全国清涼飲料連合会 手引書（厚労省サイト）https://www.mhlw.go.jp/content/11130500/000398573.pdf
    #   甘酒の成分：日本食品標準成分表（八訂）増補2023 16050（76kcal・炭水化物18.3g・米麹甘酒）https://fooddb.mext.go.jp/details/details.pl?ITEM_NO=16_16050_7
    #   国菌：北本勝ひこ「麹菌物語」生物工学 90(7) 2012
    #   江戸の甘酒売り・季語：国立国会図書館レファレンス協同DB（江戸東京博物館 edo2019-01／大阪市立中央図書館 1000197474）
    #   効能の根拠は乏しい：倉橋・小黒 日本醸造協会誌 112(10) 2017 ／消費者庁 健康食品の留意事項（効能は書かない）
    #   탁주の定義：韓国 주세법 別表 2.가 ／添加材料（アスパルテーム等）：주세법 시행령 別表1 ／殺菌していない濁酒の度数許容：同 別表2 ／食品公典（殺菌・非殺菌で微生物基準が別）
    #   ヌルク：韓国民族文化大百科 E0013237・E0079922・E0058756 ／吉﨑ほか 日本醸造協会誌 110(3) 2015 ／中條一夫 日本酒学ジャーナル 1 (2022)（ソウル106点調査）／国立生物資源館 2015 korea.kr
    #   日本の区分：酒税法 第2条・第3条第19号・第21号・第43条第1項・第2項 ／東京税関 事前教示 J12301297・J12301298（J12301186 は削除済み・使わない）
    #   銘柄：JINRO https://www.jinro.co.jp/goods/makkori/ ／麹醇堂（輸入元 BSJ）https://www.bekseju.co.jp/products/makgeolli/ ・makgeolli-okome/ ／国順堂 https://www.ksdb.co.kr/ourbrands/mglinfo.asp
    #   飲み方：サントリー FAQ 005760・005761（Web Archive 保存版）／korea.net 2022-10-13 articleId=222575
    #   🔴 書かないこと：「マッコリは甘酒にアルコールを足したもの」「甘酒を発酵させるとマッコリ」／作り方（温度・時間・配合）／
    #     「米麹甘酒は0%」の一般化（一般論は農水省の1%未満）／酒粕甘酒の度数の数字／「飲む点滴」を事実として／効能（疲労回復・腸活・美肌等）／
    #     乳酸菌の個数・糖質ゼロ・一般論のカロリー（マッコリ）／「マッコリは全部ヌルク」「全部白麹」／「マッコリ＝米だけ」「マッコリ＝どぶろく」／
    #     「リキュールだから蒸留酒を混ぜている」／生マッコリの期限の一般化／運転してよい・違反になる の断定

    cmp_rows = [
        ("ひとことで", "韓国の濁り酒（お酒）", "米と米麹から作る甘い飲みもの", "酒粕をお湯に溶かし、砂糖で甘くした飲みもの"),
        ("アルコール", "6〜8%が一般的。3〜5%の低アルコール品や10〜12%の品もある", "1%未満（農林水産省）", "酒粕そのものはアルコール約8%。森永の酒粕入り甘酒は「1％未満含まれています」"),
        ("日本での扱い", "酒類。日本で売られる韓国産は「リキュール」表示が多い", "1%未満なら酒類ではない（清涼飲料水）", "1%未満なら酒類ではない（森永は「法律上は清涼飲料水」）"),
        ("原料", "米や小麦などの穀物・麹・水。甘味料や炭酸を加えた製品もある", "米・米麹・水", "酒粕・砂糖（米麹を合わせた商品もある）"),
        ("麹", "ヌルク（小麦などの餅麹）や、白麹菌の粒麹", "黄麹菌の米麹", "—（米麹を合わせた商品もある）"),
        ("甘さの出どころ", "原料由来の糖のほか、糖類や甘味料を加えたものも", "麹の酵素が、米のでんぷんをブドウ糖に分解", "主に加えた砂糖"),
        ("酵母の発酵", "<strong>ある</strong>。酵母が糖をアルコールに変える", "<strong>ない</strong>。糖化だけで造る", "酒粕に水と砂糖を加えて温めて作る（酒類総合研究所）"),
        ("飲める人", "20歳以上", "子どもも飲めると案内する商品がある（森永・八海醸造など）", "森永「甘酒」は、子どもは「保護者の方にご判断」、妊娠中・授乳中・運転時は「ご心配であればお控えください」"),
    ]
    cmp_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="マッコリ">{b}</td><td data-label="米麹の甘酒">{c}</td><td data-label="酒粕の甘酒">{d}</td></tr>\n'
                       for a, b, c, d in cmp_rows)

    brand_rows = [
        ("JINRO マッコリ（眞露）", "6%", "リキュール", "公式ページに記載なし", "https://www.jinro.co.jp/goods/makkori/"),
        ("麹醇堂 生マッコリ", "6%", "リキュール", "米、麹、ブドウ糖、クエン酸、乳酸、アスパルテーム", "https://www.bekseju.co.jp/products/makgeolli/"),
        ("麹醇堂 米マッコリ", "6%", "リキュール", "米、小麦麹、酵母、果糖、二酸化炭素、クエン酸、乳酸", "https://www.bekseju.co.jp/products/makgeolli-okome/"),
    ]
    brand_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="度数">{b}</td><td data-label="品目">{c}</td><td data-label="原材料（公式表記）">{d}</td>'
                         f'<td data-label="出典"><a href="{e}" target="_blank" rel="noopener">公式</a></td></tr>\n'
                         for a, b, c, d, e in brand_rows)

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "ANSWER / 結論")}
      <div class="prose">
        <p class="lead">マッコリと甘酒のいちばんの違いは、<span class="accent">アルコール</span>。マッコリは韓国の濁り酒で、アルコール分は6〜8%ほどが一般的。米麹の甘酒はアルコール1%未満で、お酒ではない。分かれ目は、<strong>酵母がアルコール発酵をしているかどうか</strong>だ。</p>
        <p>どちらも米などの穀物と麹から生まれ、白く濁っていて、甘みがある。だから似て見える。けれども甘酒は、麹の酵素による糖化だけで造る飲みもの。マッコリは、酵母がアルコール発酵をした酒だ。使う麹の種類も、日本での扱いも違う。</p>
        <p>甘酒には「米麹の甘酒」と「酒粕の甘酒」の2種類があり、アルコールの話はこの二つで変わる。根拠は農林水産省・酒類総合研究所などの公的資料、韓国の法律、メーカーの公式表示。要点は3つ。</p>
        <ul class="answer-list">
          <li><strong>アルコール</strong>　マッコリは酒類（6〜8%が一般的）。米麹の甘酒は1%未満（農林水産省）。酒粕の甘酒は、1%未満でもアルコールを含むものがある。</li>
          <li><strong>造り</strong>　甘酒は麹で糖化するだけ。マッコリは、酵母がアルコール発酵をする。</li>
          <li><strong>麹</strong>　甘酒は黄麹菌の米麹。マッコリは、小麦などで作る「ヌルク」や、白麹菌の粒麹を使う。</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("02", "CHART / 違いを表で比べる")}
      <div class="prose">
        <h2 class="sub-h">マッコリ・米麹の甘酒・<span class="accent">酒粕の甘酒</span>。</h2>
        <p>よく比べられる三つを、一つの表にまとめた。根拠は、下の節でくわしく書く。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>項目</th><th>マッコリ</th><th>米麹の甘酒</th><th>酒粕の甘酒</th></tr></thead>
          <tbody>
{cmp_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：農林水産省「消費者の部屋」、酒類総合研究所「お酒のQ&amp;A」、酒税法、韓国・酒税法（주세법）と同施行令、韓国民族文化大百科、森永製菓・マルコメ・八海醸造の公式情報。2026年12月に確認。商品ごとの表示がある場合は、そちらを優先してください。</p>
    </section>
{divider()}
    <section class="section" id="niteru">
{section_meta("03", "WHY SIMILAR / なぜ似ている？")}
      <div class="prose">
        <h2 class="sub-h">どちらも、<span class="accent">穀物と麹</span>から生まれる。</h2>
        <p>マッコリも甘酒も、出発点は同じだ。穀物のでんぷんを、麹の酵素で糖に変える。酒類総合研究所は、麹を「米・麦等の蒸した穀物や蒸したいもに麹菌を繁殖させたもの」と説明し、麹が「でんぷんやたんぱく質を分解する酵素」を供給すると書いている。</p>
        <p>甘酒は、この<strong>糖化</strong>だけでできあがる。マルコメは米麹の甘酒について「酵素の働きで米のデンプンが糖化されて甘くなるため、砂糖を使っていなくても」甘みが出ると説明している。</p>
        <p>マッコリも穀物と麹を使い、もろみを粗くこすだけで、濁ったまま仕上げる。酒類総合研究所は、マッコリを「米や麦と米・麦を原料とした麹を用いる点で、日本の清酒の造りと似ています」としつつ、「菌の種類、麹の造り方、精米歩合、仕込方法、発酵温度、発酵日数等が違う」と書く。そして味わいは「清酒というより、どぶろくに近い」。<strong>見た目と甘さの印象は近くても、中身は別のもの</strong>なのだ。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="alcohol">
{section_meta("04", "ALCOHOL / 決定的な違い")}
      <div class="prose">
        <h2 class="sub-h">酵母が、<span class="accent">働くかどうか</span>。</h2>
        <p>アルコールをつくるのは、麹ではなく酵母だ。米麹だけで造る甘酒について、八海醸造は「製造工程ではアルコール発酵が起こりませんので、アルコールは含まれません」と書いている。農林水産省も、米麹で作る甘酒のアルコール度数を<strong>「1%未満」</strong>としている。</p>
        <p>マッコリは違う。韓国の酒税法は、マッコリにあたる<strong>탁주（濁酒）</strong>を「でん粉を含む材料（発芽させた穀類を除く）、麹及び水を原料として発酵させたもろみを、ろ過せずに濁った状態に仕上げたもの」と定めている。酵母がもろみを発酵させ、糖をアルコールに変えた酒だ。</p>
        <p>韓国民族文化大百科によれば、マッコリのもろみのアルコール濃度は15〜21%に達し、売られるものは<strong>水で薄めて6〜8%</strong>ほどに整える。同事典は、6〜8%が一般的で、3〜5%の低アルコール品や、10〜12%のプレミアムマッコリも作られている、としている。</p>
        <h3 class="sub-h tight">1度以上なら、<span class="accent">お酒</span></h3>
        <p>日本の酒税法では、アルコール分1度（1%）以上の飲料が「酒類」だ（第2条）。米麹の甘酒は1%未満なので酒類ではなく、飲料としては清涼飲料水の扱いになる（清涼飲料水は「酒精分１容量パーセント未満を含有する飲料」とされている。昭和32年の厚生省通知）。マッコリは酒類なので、20歳未満は飲めない。</p>
        <div class="callout">
          <div class="callout__label">よくある誤解</div>
          <p>「マッコリは甘酒にアルコールを足したもの」ではありません。マッコリのアルコールは発酵でできたもので、薄めるのに使うのは水です。甘酒に酵母を入れて発酵させる、といった造り方も書きません。免許なしに酒類やもろみを造ることは、自家製の梅酒などの例外を除いて酒税法で禁じられています（<a href="doburoku-jikasei.html">どぶろくを家で作ると違法？</a>）。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section" id="koji">
{section_meta("05", "KOJI / ヌルクと米麹")}
      <div class="prose">
        <h2 class="sub-h">麹の<span class="accent">かたち</span>が違う。</h2>
        <p>甘酒の米麹は、蒸した米に麹菌をつけて育てたものだ。日本の清酒や甘酒に使う麹菌は主に<strong>黄麹菌（<i>Aspergillus oryzae</i>）</strong>で、2006年には日本醸造学会がこれを日本を代表する微生物「国菌」に認定している（北本勝ひこ「麹菌物語」『生物工学』2012年）。</p>
        <p>マッコリの伝統的な麹は<strong>ヌルク（누룩）</strong>という。韓国民族文化大百科によれば、砕いた小麦や米・ふすまなどをこねて形を作り、熟成させた発酵剤で、熟成には1週間から40日以上かかる。ヌルクには、クモノスカビや麹菌の仲間のほか、酵母や乳酸菌まで、さまざまな微生物が自然に育っている（日本醸造協会誌、2015年）。日本の麹は、特定の種麹をまいて、ほぼ麹菌（Aspergillus 属）だけで造る。ここが大きな違いだ。</p>
        <p>日本酒学の論文は、日本の麹と朝鮮半島の麹の違いを「朝鮮の麹が、材料は小麦麹、つくり方は餅麹であるのに対し、日本の麹は材料は米麹、つくり方はバラ麹」という研究者の言葉で紹介している。</p>
        <h3 class="sub-h tight">いまのマッコリは、<span class="accent">白麹</span>も使う</h3>
        <p>ただし、工場で造るマッコリがすべてヌルクというわけではない。韓国民族文化大百科は、1960年代以降、醸造所では白麹菌をまいて作る<strong>粒麹</strong>（韓国語でイプクク）が主に使われるようになったとしている。韓国の国立生物資源館も2015年に、マッコリの粒麹用の種菌は日本から導入された白麹菌で、ほとんどの業者が使っていると説明した。</p>
        <p>一方で、2022年にソウル市内で106点のマッコリの原材料表示を調べた研究では、91点が「ヌルク」を表示していた（改良ヌルクなどを含む）。<strong>「全部ヌルク」とも「全部白麹」とも言えない</strong>のが、いまのマッコリだ。気になる人は、ラベルの原材料を見てみるとよい。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="amami">
{section_meta("06", "SWEETNESS / 甘さの出どころ")}
      <div class="prose">
        <h2 class="sub-h">甘酒は麹の甘さ。マッコリは<span class="accent">ラベル</span>しだい。</h2>
        <p>米麹の甘酒の甘さは、麹がつくったブドウ糖だ。八海醸造は「麹菌がつくりだす酵素によってお米のでんぷんをブドウ糖に分解することによって甘さを引き出します」と書き、砂糖は使っていないとしている。酒粕の甘酒は事情が違い、酒粕をお湯で溶いて<strong>砂糖を加えて</strong>甘くする（マルコメ・酒類総合研究所）。</p>
        <p>マッコリの甘さは、製品によって違う。韓国の酒税法施行令は、濁酒に加えてよい材料として、糖分のほか<strong>アスパルテーム・スクラロース・アセスルファムカリウム・ステビオール配糖体</strong>などの甘味料を挙げている。つまり韓国の法律の上でも、甘味料入りのマッコリはマッコリだ。先のソウルの調査では、106点のうち甘味料を使う製品が40点（うち人工甘味料は20点）、使わない製品が66点だった。</p>
        <p>日本で買える製品も、公式の原材料表示を見ると違いがわかる。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>銘柄</th><th>度数</th><th>品目</th><th>原材料（公式表記）</th><th>出典</th></tr></thead>
          <tbody>
{brand_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">2026年12月に各社の公式ページで確認（麹醇堂は日本の輸入元の公式ページ）。商品の改定で表示が変わることがあります。</p>
      <div class="prose">
        <p>同じ麹醇堂でも、生マッコリにはブドウ糖とアスパルテームが、米マッコリには果糖が入っていて、人工甘味料は使っていない。<strong>甘さの好みで選ぶなら、原材料の欄がいちばんの手がかり</strong>になる。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="liqueur">
{section_meta("07", "LABEL / なぜリキュール？")}
      <div class="prose">
        <h2 class="sub-h">日本で売られるマッコリは、<span class="accent">「リキュール」</span>が多い。</h2>
        <p>日本で売られているマッコリのラベルを見ると、品目が<strong>「リキュール」</strong>になっていることが多い。上の表の3本も、すべてリキュールだ。日本で売られている韓国産マッコリ77点を調べた2010年の調査では、70点がリキュール、5点がその他の醸造酒、2点が清酒だったという（日本酒学の論文による紹介）。</p>
        <p>理由は、日本の酒税法の分け方にある。穀類などを原料に<strong>発酵させた</strong>酒は「その他の醸造酒」（第3条第19号）。一方で「酒類と糖類その他の物品を原料とした酒類」でエキス分が2度以上のものは「リキュール」（同第21号）になる。そして、酒類に水以外のものを混ぜると、新たに酒類を造ったものとみなされる（第43条第1項）。</p>
        <p>東京税関の事前教示（2023年）では、米・米麹などを発酵させたあとに<strong>甘味料と水などを加えた</strong>マッコリが、酒税の上で「低アルコール分の混成酒類リキュール」とされている。なお、炭酸ガスを混ぜるだけなら、品目は混ぜる前のままとされている（第43条第2項）。</p>
        <p>だから「リキュール」と書いてあっても、<strong>蒸留酒を混ぜたという意味ではない</strong>。発酵させたあとに甘味料などを加えたことが、品目の分かれ目になりうる。ちなみに日本のどぶろくは、多くが「その他の醸造酒」だ（<a href="doburoku.html">どぶろくとは</a>）。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="sakekasu">
{section_meta("08", "SAKE LEES / 酒粕の甘酒とアルコール")}
      <div class="prose">
        <h2 class="sub-h">酒粕の甘酒は、<span class="accent">少しだけ</span>アルコールを含むことがある。</h2>
        <p>「甘酒はノンアルコール」とひとくくりにはできない。酒類総合研究所によれば、<strong>酒粕にはアルコールが酒粕の重さの約8%</strong>含まれている。酒粕から作る甘酒は、その酒粕を溶かして作る。</p>
        <p>市販品の例では、酒粕と米麹を使う森永製菓の「甘酒」は、原材料が「砂糖（国内製造）、酒粕、米麹、食塩／酸味料」で、同社は「アルコールが1％未満含まれています」「法律上は清涼飲料水」と案内している。子どもが飲むことについては「保護者の方にご判断いただいております」、妊娠中・授乳中や運転時については「ご心配であればお控えください」としている。</p>
        <p>一方、米麹だけで作る甘酒には、メーカーがアルコール0%と表示しているものがある。マルコメの「プラス糀 糀甘酒」は「アルコール0%、砂糖不使用」、森永の「森永のやさしい米麹甘酒」は「アルコール分0.00％」。<strong>アルコールが気になるなら、原材料に「酒粕」があるかが目安</strong>になる。あわせて、アルコール分の表示も確かめたい。</p>
        <div class="callout">
          <div class="callout__label">効能について</div>
          <p>甘酒には「飲む点滴」などの言い方がありますが、メーカー自身も「などともいわれています」と伝聞で書き、八海醸造は「お薬ではありません」としています。日本醸造協会誌の解説も、甘酒の効果効能について「科学的根拠は乏しい」と書いています。saketto では効能はうたいません。</p>
        </div>
      </div>
    </section>
{divider()}
    <section class="section" id="hozon">
{section_meta("09", "KEEP / 生マッコリと保存")}
      <div class="prose">
        <h2 class="sub-h">生マッコリは、<span class="accent">冷蔵</span>が基本。</h2>
        <p>マッコリには、加熱殺菌していない<strong>生マッコリ（생막걸리）</strong>と、殺菌したものがある。韓国民族文化大百科は、生マッコリは乳酸菌と酵母が生きたまま流通・消費されている点が特別だ、としている。韓国の酒税法施行令は、殺菌していない濁酒（と薬酒）について、表示のアルコール度数からのずれを、通常の±0.5度に加えて、上振れをさらに0.5度まで認めている。</p>
        <p>保存の目安は銘柄で違う。国順堂（日本では「麹醇堂」と表記）の韓国向けの生マッコリは「10℃以下の冷蔵で45日」を品質保持期限としている。日本の輸入元が売る麹醇堂 生マッコリの賞味期限は「製造日から150日」。一方、サントリーの「ソウルマッコリ」は、未開栓なら常温で保存でき、開栓後は炭酸を含むので冷蔵庫に入れてできるだけ早めに、と案内していた（2025〜2026年時点の公式FAQ）。<strong>ラベルの保存方法と期限に従う</strong>のがいちばん確かだ。</p>
        <p>甘酒も、開けたら冷蔵する。森永製菓と八海醸造は、開封後は冷蔵庫で保管し、賞味期限にかかわらず<strong>2〜3日を目安</strong>に飲み切るよう案内している。</p>
        <p>瓶の中で発酵が続く生の濁り酒の開け方は、<a href="doburoku-hozon.html">どぶろくの開け方・保存方法・賞味期限</a>にくわしくまとめた。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="nomikata">
{section_meta("10", "ENJOY / 飲み方と楽しみ方")}
      <div class="prose">
        <h2 class="sub-h">マッコリはチヂミと、甘酒は<span class="accent">季節</span>と。</h2>
        <p>マッコリは、底に沈んだ濃い部分を混ぜてから注ぐ。サントリーは「ソウルマッコリ」について、ペットボトルを「静かに4～5回、回転させて中味を均一に混ぜてから、ゆっくり栓をあけて」注ぐよう案内し、炭酸が入っているので激しく振るとふきこぼれるおそれがある、と注意していた。</p>
        <p>合わせる料理なら、<strong>緑豆のチヂミ（ノクトゥジョン）</strong>。韓国政府の公式サイト korea.net が、韓国伝統飲食研究所のユン・スクチャ所長の勧めとして紹介している。緑豆がなければ<strong>パジョン（ねぎのチヂミ）</strong>がよい、という。韓国民族文化大百科は、マッコリの最高のつまみに、よく漬かって酸っぱくなったキムチを挙げている。</p>
        <p>甘酒には、季節の話がある。江戸東京博物館の図書室の調査によれば、江戸後期の風俗誌『守貞謾稿』には、甘酒売りについて「京坂は専ら夏夜のみこれを売る」「江戸は四時ともにこれを売り」とある。いまも甘酒は<strong>夏の季語</strong>で、複数の歳時記に「甘酒」の項がある。冷やしても温めても飲める。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="doburoku">
{section_meta("11", "DOBUROKU / どぶろくはどこに入る？")}
      <div class="prose">
        <h2 class="sub-h">マッコリに近いのは、<span class="accent">どぶろく</span>。</h2>
        <p>甘酒とマッコリのあいだで迷ったら、日本の<strong>どぶろく</strong>を思い出すとわかりやすい。どぶろくは、もろみをこさずに仕上げた米の酒で、酒税法では「その他の醸造酒」にあたる、アルコールを含むお酒だ。酒類総合研究所も、マッコリは「どぶろくに近い味わい」と書いている。</p>
        <p>ただし、マッコリはもろみを粗くこし、売るものは水で薄めて度数を整える。麹の種類や日本での品目も違う。どぶろくとマッコリ、にごり酒の違いは<a href="doburoku.html">どぶろくとは</a>に表でまとめている。</p>
        <p>saketto には、日本の小さな蔵が造るどぶろくやクラフトサケを、副原料や蔵ごとに収録している。マッコリが好きなら、どぶろくから試してみるのもいい。</p>
        <h3 class="sub-h tight">にごり酒とは、<span class="accent">どう違う</span>？</h3>
        <p>日本の<strong>にごり酒</strong>は、もろみを粗くこした日本酒（清酒）だ。こさないどぶろくとは酒税法の品目が違い、韓国の濁り酒であるマッコリとは、麹の種類も日本での品目も違う。白く濁った見た目は似ていても、三つは別の酒だ。</p>
        <div class="pill-links">
          <a href="../genre/#g-doburoku">ジャンル「古典どぶろく」から<span class="arr">→</span></a>
          <a href="osusume.html">おすすめ12選<span class="arr">→</span></a>
          <a href="doko-de-kaeru.html">どこで買える？<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("12", "FAQ / よくある質問")}
      <div class="prose">
        <h3 class="sub-h tight">マッコリは、甘酒に<span class="accent">アルコール</span>を足したもの？</h3>
        <p>いいえ。マッコリは、穀物・麹・水を酵母で発酵させた酒です。アルコールは発酵でできたもので、売るときに度数を整えるのに使うのは水です（韓国民族文化大百科）。</p>
        <h3 class="sub-h tight">甘酒を置いておくと、<span class="accent">マッコリ</span>になる？</h3>
        <p>なりません。マッコリは麹の種類や造り方が甘酒とは違います。また、免許なしに酒類やもろみを造ることは、自家製の梅酒などの例外を除いて酒税法で禁じられています。くわしくは<a href="doburoku-jikasei.html">どぶろくを家で作ると違法？</a>へ。</p>
        <h3 class="sub-h tight">甘酒に<span class="accent">アルコール</span>は入っている？</h3>
        <p>米麹の甘酒は1%未満です（農林水産省）。メーカーが0%と表示している商品もあります。酒粕から作る甘酒は、酒粕にアルコールが約8%含まれるため（酒類総合研究所）、1%未満でもアルコールを含むものがあります。原材料の「酒粕」の有無と、アルコール分の表示が目安になります。</p>
        <h3 class="sub-h tight">子ども・妊娠中・運転の前に、甘酒を飲める？</h3>
        <p>商品によります。米麹だけの甘酒には、メーカーが子どもや妊娠中の方も飲めると案内しているものがあります。酒粕入りの森永「甘酒」は、子どもについては「保護者の方にご判断」、妊娠中・授乳中・運転時は「ご心配であればお控えください」としています。商品の表示に従ってください。</p>
        <h3 class="sub-h tight">マッコリは<span class="accent">何度</span>？</h3>
        <p>6〜8%が一般的です（韓国民族文化大百科）。3〜5%の低アルコール品や、10〜12%のプレミアムマッコリもあります。日本で売られている JINRO マッコリは6%です。</p>
        <h3 class="sub-h tight">マッコリはなぜ<span class="accent">リキュール</span>なの？</h3>
        <p>発酵させたあとに甘味料などを加えたマッコリは、日本の酒税法で「リキュール」になる場合があります。東京税関の事前教示でも、そうしたマッコリがリキュールとされています。蒸留酒を混ぜたという意味ではありません。くわしくは<a href="#liqueur">なぜリキュール？</a>へ。</p>
        <h3 class="sub-h tight">マッコリには<span class="accent">甘味料</span>が入っている？</h3>
        <p>入っているものも、入っていないものもあります。韓国の法律は濁酒にアスパルテームなどの甘味料を加えることを認めています。日本で買える麹醇堂の生マッコリにはアスパルテームが、米マッコリには果糖が入っています。原材料の欄で確かめられます。</p>
        <h3 class="sub-h tight">マッコリとにごり酒の<span class="accent">違い</span>は？</h3>
        <p>日本のにごり酒は、もろみを粗くこした日本酒（清酒）です。マッコリは韓国の濁り酒で、麹の種類も日本での品目も違います。くわしくは<a href="#doburoku">どぶろくはどこに入る？</a>へ。</p>
        <h3 class="sub-h tight">マッコリは<span class="accent">乳酸菌飲料</span>？</h3>
        <p>いいえ、お酒です。生マッコリは乳酸菌と酵母が生きたまま流通する、とされています（韓国民族文化大百科）が、乳酸菌飲料という飲みものの区分とは別のものです。殺菌したマッコリもあります。</p>
        <h3 class="sub-h tight">どぶろくとマッコリは<span class="accent">同じ</span>？</h3>
        <p>似ていますが、同じではありません。どぶろくはもろみをこさない日本の酒、マッコリはもろみを粗くこし、売るものは水で薄めて度数を整える韓国の酒で、麹の種類も違います。くわしくは<a href="doburoku.html#makgeolli">どぶろくとは</a>へ。</p>
        <h3 class="sub-h tight">甘酒の<span class="accent">カロリー</span>は？</h3>
        <p>日本食品標準成分表（八訂）増補2023年の「甘酒」（米麹の甘酒）は、100gあたり76kcal、炭水化物18.3gです。商品によって大きく違うので、商品の栄養成分表示を見てください。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("13", "READ ON / もっと知る")}
      <div class="prose">
        <p>甘酒とマッコリの違いがわかったら、日本の濁り酒、どぶろくの世界へ。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="doburoku.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">どぶろくとは</div>
          </a>
          <a href="doburoku-hozon.html">
            <div class="readmore__k">KNOW</div>
            <div class="readmore__t">どぶろくの開け方・保存</div>
          </a>
          <a href="doburoku-jikasei.html">
            <div class="readmore__k">KNOW</div>
            <div class="readmore__t">家で作ると違法？</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("マッコリと甘酒の違いは？似ている理由とアルコール・麹を表で比較",
                     "マッコリと甘酒のいちばんの違いはアルコール。マッコリは韓国の濁り酒（6〜8%が一般的）で、米麹の甘酒は1%未満のためお酒ではありません。酒粕の甘酒のアルコール、ヌルクと米麹、甘味料、日本でリキュールになる理由、にごり酒との違いまで、公的資料とメーカー表示で比較します。",
                     "/guide/makkori-amazake.html", "article")
    html += masthead(article_masthead_label("makkori-amazake"), "A Field Guide")
    html += article_crumbs("makkori-amazake")
    html += hero(
        article_eyebrow("makkori-amazake"),
        'マッコリと<br><span class="accent">甘酒の違い</span>',
        "似ているのは、穀物と麹から生まれた白い濁り。違うのは、酵母が働いたかどうか。アルコール、麹、甘さの出どころを、表で。")
    html += body
    html += footer()
    return html


def build_craftsake_award():
    # 🔴 嘘ゼロ：2026-12-10 に一次資料で作成（調査メモ: ナレッジ/記事調査_20261210/wcsa2026.md・icc_results.md）
    #   結果・決勝6銘柄・部門・審査基準・審査員・出品数・日程：公式 https://event.stables.jp/worldcraftsakeaward2026/
    #   開催決定の発表（主催・共催・出品料無料・1醸造所3銘柄まで・決勝6醸造所）：NEWSCAST 2026-08-28 https://newscast.jp/news/7653529
    #   協会の定義：https://craftsakebreweries.com/ （craftsake-towa と同じ）
    #   東北 クラフトサケ Award 2026：辺境同盟実行委員会 PR TIMES 000000008.000186926（2026-12-02）
#   ICC SAKE AWARD：industry-co-creation.com/news/127652（KYOTO 2026）・121817（FUKUOKA 2026）・109728（FUKUOKA 2025）ほか icc_results.md
    #   🔴 書かないこと：「日本一」「世界一のクラフトサケ」（賞の名前以上の言い方）／点数・順位の推測（公式は優勝と決勝進出のみ）／
    #     受賞酒とDBの銘柄を、公式で同じと確かめられないまま同一視する／次回の開催予定（未発表）／「ICCより格上」等の比較
    from awards import WCSA_2026, WCSA_2026_SOURCE

    res_rows = ""
    for prize, dept, brand, kura, pref, slug in WCSA_2026:
        kura_html = f'<a href="../brewery/{slug}.html">{kura}</a>' if slug else kura
        res_rows += (f'            <tr><td class="nm">{prize}</td><td data-label="銘柄">{brand}</td>'
                     f'<td data-label="蔵">{kura_html}</td><td data-label="所在地">{pref}</td><td data-label="部門">{dept}</td></tr>\n')

    icc_rows = [
        ("対象の酒", "クラフトサケ（米・米麹が主体）。蒸留酒は対象外", "種類を問わない（日本酒・シードル・ビール・ジン・泡盛など）"),
        ("結果の出し方", "銘柄ごと（銘柄名と蔵名で発表）", "蔵ごとの順位（試合ごとに酒を替えて出す）"),
        ("決め方", "事前選考（ブラインド70点＋オープン30点）→ 決勝6銘柄のプレゼンとテイスティング", "予選のあと、勝ち抜き戦。審査員の投票（ベスト・インプレッション）"),
        ("開催", "2026年に初開催（決勝は12月6日・東京 高輪）", "2023年から。年2回（福岡・京都のICCサミット）"),
    ]
    icc_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="WORLD">{b}</td><td data-label="ICC">{c}</td></tr>\n'
                       for a, b, c in icc_rows)

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "RESULTS / 結果")}
      <div class="prose">
        <p class="lead">第1回クラフトサケアワード（<span class="accent">WORLD CRAFT SAKE AWARD 2026</span>）の総合グランプリは、<strong>稲とアガベ（秋田県男鹿市）の「ASIAN WISDOM SAKE」</strong>。決勝は2026年12月6日、東京・高輪で、クラフトサケの祭典<a href="craft-sake-week.html#shojoen">「猩猩宴」</a>にあわせて開かれた。</p>
        <p>国内外の31醸造所・72銘柄から事前選考で6銘柄にしぼり、決勝のステージで各賞を決めた。受賞は次の5つ（公式サイトの発表より）。</p>
        <ul class="answer-list">
          <li><strong>総合グランプリ</strong>　稲とアガベ「ASIAN WISDOM SAKE」</li>
          <li><strong>プレミアム部門 優勝</strong>　稲とアガベ「ASIAN WISDOM SAKE」</li>
          <li><strong>サケ部門 優勝</strong>　秋保ハートロックサケ（宮城県仙台市）「磊眞 -RAIZIN- 和紅茶スパークリング」</li>
          <li><strong>どぶろく部門 優勝</strong>　ぷくぷく醸造（福島県南相馬市）「ぷくぷくホップ VaVaVa -DDH Doburoku-」</li>
          <li><strong>Makuake賞</strong>　同じく「ぷくぷくホップ VaVaVa -DDH Doburoku-」。投票権つき観覧チケットを持つ観客の投票で決まる賞</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section" id="list">
{section_meta("02", "AWARDS / 受賞と決勝6銘柄")}
      <div class="prose">
        <h2 class="sub-h">決勝に残った、<span class="accent">6つの酒</span>。</h2>
        <p>決勝には、各部門の上位2銘柄が進んだ。1つの醸造所から決勝に出られるのは1銘柄まで。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>賞</th><th>銘柄</th><th>蔵</th><th>所在地</th><th>部門</th></tr></thead>
          <tbody>
{res_rows}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：<a href="{WCSA_2026_SOURCE}" target="_blank" rel="noopener">WORLD CRAFT SAKE AWARD 2026 公式サイト</a>（2026年12月10日に確認）。公式が発表しているのは賞と決勝進出までで、点数や順位は公表されていない。結果は銘柄ごとに発表されている。</p>
    </section>
{divider()}
{{FINALISTS}}
{divider()}
{{BUY}}
{divider()}
    <section class="section" id="about">
{section_meta("05", "ABOUT / どんなアワード？")}
      <div class="prose">
        <h2 class="sub-h">クラフトサケの世界大会、<span class="accent">第1回</span>。</h2>
        <p>WORLD CRAFT SAKE AWARD は、2026年に始まったクラフトサケのアワード。主催はワールドクラフトサケアワード実行委員会（株式会社STABLES）、共催は<strong>クラフトサケブリュワリー協会</strong>。協会の会長は稲とアガベの岡住修兵さん、副会長はhaccobaの佐藤太亮さんだ（開催決定の発表より）。</p>
        <p>主催者は開催決定の発表で、これを「日本初となるクラフトサケの世界的アワード」とうたっている。出品料は無料で、1醸造所3銘柄まで。11月11日・12日の事前選考には72銘柄（サケ34・どぶろく24・プレミアム14）が集まり、海外からはカンボジア・タイ・中国・韓国・英国の5か国が出品した。</p>
        <p>審査では、味や香りに加えて「どれだけ酒の世界を広げるか」「どれだけワクワクさせられるか」も基準にする、と公式サイトは書いている。</p>
        <h3 class="sub-h tight">3つの<span class="accent">部門</span></h3>
        <ul class="answer-list">
          <li><strong>サケ部門</strong>　搾って液体だけにしたクラフトサケ（公式の表現は「もろみを漉したもの（上槽を行ったもの）」）。</li>
          <li><strong>どぶろく部門</strong>　もろみ（発酵中の米と麹）を漉さずに仕上げたクラフトサケ。</li>
          <li><strong>プレミアム部門</strong>　サケ・どぶろくのうち、720ml以下で税込5,500円以上のもの。</li>
        </ul>
        <p>総合グランプリは、3部門の優勝酒の中から選ぶ。公式は「次代を創るクラフトサケ」に贈る最高賞と説明している。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="shinsa">
{section_meta("06", "JUDGING / 審査のしくみ")}
      <div class="prose">
        <h2 class="sub-h">審査は、ブラインド70点＋<span class="accent">オープン30点</span>。</h2>
        <p>事前選考は2段階だ。最初は、銘柄や醸造所の名前を伏せた<strong>ブラインドテイスティング</strong>（70点）。味わい・香り・ワクワク感を見る。次は、ボトルのデザインやお酒の情報を見せたうえでの<strong>オープン審査</strong>（30点）。製法へのこだわりとクラフトマンシップ、創造性・革新性、想いへの共感、デザインとブランディングを評価する。</p>
        <p>決勝では、6つの醸造所の造り手がステージで5分ずつプレゼンテーションをし、審査員がそろってテイスティングして採点した。評価シートはテイスティング70点＋プレゼン30点で、もっとも心を動かされた1銘柄に「Best Impression」5点を加える。審査員は決勝審査員15名とオーディエンス審査員10名の予定で、当日は「決勝審査員14名・オーディエンス審査員9名で審査しました」と公式は記している。</p>
        <p>決勝審査員には、獺祭の桜井一宏さん、コエドブルワリーの朝霧重治さん、ヤッホーブルーイングの森田正文さん、発酵デザイナーの小倉ヒラクさん、『dancyu』編集長の藤岡郷子さん、Bar BenFiddich の鹿山博康さんらが名を連ねる。公式は審査員を「酒類業界の専門家をはじめ、ガストロノミー・メディア・ビジネスの最前線で活躍する文化の創造者たち」と紹介している。</p>
        <p>Makuake賞は、決勝の投票権つき観覧チケットを持つ観客の投票で決まる。チケットを持つ人は、決勝の6銘柄を審査員と同じ条件で飲み比べて投票した。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="teigi">
{section_meta("07", "DEFINITION / どこまでがクラフトサケ？")}
      <div class="prose">
        <h2 class="sub-h">出品できるのは、<span class="accent">米・米麹が主体</span>の醸造酒。</h2>
        <p>公式サイトは「本アワードはあえて定義を固定せず」と書き、造り手の考えを世に問う場にしたいとしている。出品できるのは、米・米麹を主体にして「従来の日本酒ではできない表現に挑戦している醸造酒」。対象の範囲は「醸造酒、醸造酒をベースとしたリキュール、および醸造の工程で他の酒類を加えたもの」で、蒸留酒は対象外になる。</p>
        <p>共催するクラフトサケブリュワリー協会は、クラフトサケを「日本酒（清酒）の製造技術をベースとして、お米を原料としながら従来の『日本酒』では法的に採用できないプロセスを取り入れた、新しいジャンルのお酒」と定義している。協会の定義と日本酒との違いは<a href="craftsake-towa.html">クラフトサケとは</a>にまとめた。</p>
        <p>決勝には、韓国の伝統酒・三亥酒（サムヘジュ）をヌルクで仕込んだ OMONA YANGJO の「SAMHAE」も残った。ヌルクと日本の米麹の違いは<a href="makkori-amazake.html#koji">マッコリと甘酒の違い</a>で書いている。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="icc">
{section_meta("08", "ICC / ICC SAKE AWARD との違い")}
      <div class="prose">
        <h2 class="sub-h">もうひとつの「SAKE AWARD」と<span class="accent">比べる</span>。</h2>
        <p>決勝に残った蔵のうち3つは、ICCサミット（年2回・福岡と京都）で開かれる「ICC SAKE AWARD」でも入賞している。こちらは酒の種類を問わず、日本酒もシードルもジンも同じ土俵で、蔵どうしが勝ち抜き戦を戦う。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>項目</th><th>WORLD CRAFT SAKE AWARD</th><th>ICC SAKE AWARD</th></tr></thead>
          <tbody>
{icc_html}          </tbody>
        </table>
      </div>
      <div class="prose">
        <p>ICC SAKE AWARD では、2023年の第1回（京都）で稲とアガベが初代優勝、2025年の京都大会でぷくぷく醸造が優勝し、ハッピー太郎醸造所は2024年の京都大会で準優勝している。</p>
        <p>二つの賞は物差しも結果の出し方も違い、<strong>どちらが上というものではない</strong>。ほかの蔵の戦績も含め、saketto に収録している蔵の受賞は<a href="../awards/">受賞一覧</a>に大会ごとにまとめている。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("09", "FAQ / よくある質問")}
      <div class="prose">
        <h3 class="sub-h tight">クラフトサケアワードとは<span class="accent">何</span>？</h3>
        <p>2026年に始まったクラフトサケのアワード「WORLD CRAFT SAKE AWARD」です。主催はワールドクラフトサケアワード実行委員会（株式会社STABLES）、共催はクラフトサケブリュワリー協会です。</p>
        <h3 class="sub-h tight">2026年の<span class="accent">総合グランプリ</span>は？</h3>
        <p>稲とアガベ（秋田県男鹿市）の「ASIAN WISDOM SAKE」です。プレミアム部門の優勝も受けました。</p>
        <h3 class="sub-h tight">どぶろく部門の<span class="accent">優勝</span>は？</h3>
        <p>ぷくぷく醸造（福島県南相馬市）の「ぷくぷくホップ VaVaVa -DDH Doburoku-」です。Makuake賞も受けました。</p>
        <h3 class="sub-h tight">何銘柄が<span class="accent">出品</span>された？</h3>
        <p>国内外の31醸造所から72銘柄です。海外からは5か国の出品がありました。</p>
        <h3 class="sub-h tight">どんなお酒が<span class="accent">出品</span>できる？</h3>
        <p>米・米麹を主体として「従来の日本酒ではできない表現に挑戦している醸造酒」です。醸造酒をベースとしたリキュールなども対象で、蒸留酒は対象外です。</p>
        <h3 class="sub-h tight">受賞酒は<span class="accent">買える</span>？</h3>
        <p>限定品や、公式の通販に載っていない酒が多く、12月29日の時点で、公式ショップで販売中と確かめられたのは、LIBROM の「あまおうのおさけ」だけです。蔵ごとの入手の手がかりは<a href="#buy">上の表</a>へ。</p>
        <h3 class="sub-h tight">ICC SAKE AWARD とは<span class="accent">違う</span>？</h3>
        <p>違う賞です。ICC SAKE AWARD は酒の種類を問わない勝ち抜き戦で、蔵ごとの順位を決めます（<a href="#icc">比較表</a>）。</p>
        <h3 class="sub-h tight">ほかにクラフトサケの<span class="accent">アワード</span>はある？</h3>
        <p>2026年11月28日には、山形県鶴岡市で「東北 クラフトサケ Award 2026」が初めて開かれました。東北の6蔵が出展し、来場者の試飲投票で <a href="../brewery/haccoba.html">haccoba</a> の「zairai [海 sea]」が受賞しています（主催の辺境同盟実行委員会の発表）。</p>
        <h3 class="sub-h tight">次回の<span class="accent">開催</span>は？</h3>
        <p>2026年12月10日の時点で、次回の日程は公式サイトに載っていません。発表されたら、この記事も更新します。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("10", "READ ON / もっと知る")}
      <div class="prose">
        <p>受賞した蔵のページでは、収録しているほかの銘柄も見られます。クラフトサケそのものを知りたい人は、定義の記事から。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="../awards/">
            <div class="readmore__k">あわせて見る</div>
            <div class="readmore__t">受賞一覧</div>
          </a>
          <a href="craftsake-towa.html">
            <div class="readmore__k">KNOW</div>
            <div class="readmore__t">クラフトサケとは</div>
          </a>
          <a href="osusume.html">
            <div class="readmore__k">CHOOSE</div>
            <div class="readmore__t">おすすめ12選</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    body = body.replace("{FINALISTS}", _award_finalists_html()).replace("{BUY}", _award_buy_html())
    html = page_head("クラフトサケアワード2026結果｜グランプリは稲とアガベ 部門優勝・決勝6銘柄",
                     "第1回 WORLD CRAFT SAKE AWARD（ワールドクラフトサケアワード）2026の結果。総合グランプリは稲とアガベ「ASIAN WISDOM SAKE」。サケ・どぶろく・プレミアムの部門優勝と決勝6銘柄、受賞酒の入手の手がかり、審査のしくみ、ICC SAKE AWARDとの違いまで公式発表をもとに解説します。",
                     "/guide/craftsake-award.html", "article")
    html += masthead(article_masthead_label("craftsake-award"), "A Field Guide")
    html += article_crumbs("craftsake-award")
    html += hero(
        article_eyebrow("craftsake-award"),
        'クラフトサケ<br>アワード<br><span class="accent">2026 結果</span>',
        "総合グランプリは稲とアガベ「ASIAN WISDOM SAKE」。2026年12月6日の決勝で決まった部門優勝と決勝6銘柄、受賞酒の入手先、審査のしくみを、公式の発表から。")
    html += body
    html += footer()
    return html

def _award_finalists_html():
    # 銘柄の事実：ASIAN WISDOM＝稲とアガベ PR TIMES 000000061.000097044（2026-09）／磊眞＝https://heartrock-sake.co.jp/products ・会社概要 /company
    #   あまおうのおさけ＝https://librom.jp/products/amaouno-osake ／VaVaVa＝ぷくぷく醸造 公式note n052867015a09（自社ECなし）
    #   やまのかみさん＝https://happytaro.jp/doburoku/ （共同開発商品の名前）／OMONA＝https://www.misfitsjapan.com/about
    #   決勝6銘柄の紹介文（「」内）は大会公式サイトの決勝進出銘柄の欄から
    return f"""    <section class="section" id="finalists">
{section_meta("03", "FINALISTS / 6銘柄の特徴と蔵")}
      <div class="prose">
        <h2 class="sub-h">6つの酒と、<span class="accent">造った蔵</span>。</h2>
        <p>各銘柄の最初の「」は、大会の公式サイトの紹介文の引用。そのほかは、各蔵の公式発表や公式ショップで確かめた情報だけを書いている（2026年12月10日に確認）。</p>

        <h3 class="sub-h tight">総合グランプリ　稲とアガベ「<span class="accent">ASIAN WISDOM SAKE</span>」</h3>
        <p>「One Asia in a Bottle。アジア5つの国と地域を象徴する素材を、日本の酒造りでひとつのボトルに重ねた『アジア酒』」。稲とアガベの発表では、商品名は「ASIAN WISDOM（アジアンウィズダム）」。原材料は米と米麹に、<strong>唐花草（日本）・朝鮮五味子（韓国）・桂花茶（中国）・紅玉紅茶（台湾）・クローブ（インドネシア）</strong>。品目はその他の醸造酒で、720ml。蔵はこれを「当社最高級のクラフトサケ」と呼んでいる。</p>
        <p>販売は、2026年9月16日から29日までの大丸東京店で<strong>1,000本限定・15,000円（税抜）</strong>と発表された（なくなり次第終了）。日本の素材に選ばれた唐花草は、日本に自生するホップの仲間で、伝承どぶろく「花酛」にも使われる植物だ（<a href="hanamoto.html">花酛とは</a>）。醸造元は秋田・男鹿の{kura_link("ine-to-agave")}。</p>

        <h3 class="sub-h tight">サケ部門 優勝　秋保ハートロックサケ「<span class="accent">磊眞 -RAIZIN- 和紅茶スパークリング</span>」</h3>
        <p>「仙台の老舗茶舗『お茶の井ヶ田』の和紅茶で醸す低アルコールのスパークリング。リンゴの蜜のような甘みと上品な香り」。公式の商品ページでは、アルコール<strong>7度・500ml</strong>、原材料は米・茶葉・米麹。低アルコールの繊細さを生かすため「搾り後速やかに瓶詰め・火入れ」をすると書いている。</p>
        <p>{kura_link("akiu-heartrock")}は、2024年11月に仙台市で設立された会社。公式サイトでは、浅勘酒造店との協業で酒造りを実現したと紹介し、「近い将来」秋保で醸造する予定だとしている。味わいと買える店は「<a href="../brand/akiu-heartrock-1.html">磊眞 和紅茶スパークリング</a>」のページにまとめた。</p>

        <h3 class="sub-h tight">どぶろく部門 優勝・Makuake賞　ぷくぷく醸造「<span class="accent">ぷくぷくホップ VaVaVa -DDH Doburoku-</span>」</h3>
        <p>「在来ホップ『唐花草』の伝承どぶろく『花酛』に、クラフトビールのDDH技術を融合。マンゴーや柑橘の芳醇なアロマ」。</p>
        <p>福島・小高の{kura_link("pukupuku")}は、全量を酵母無添加の自然発酵で造り、ビールの技法を掛け合わせる蔵。VaVaVa は取扱店の表示では Spring・SUMMER・AUTUMN 2026 と季節ごとに出ている。大会に出したのがどの回かは、公式の情報では確かめられなかった（saketto には「<a href="../brand/pukupuku-1.html">VaVaVa Spring 2026 DDH Doburoku</a>」を収録）。</p>

        <h3 class="sub-h tight">決勝進出（サケ部門）　LIBROM「<span class="accent">Pulcino あまおうのおさけ</span>」</h3>
        <p>「福岡名物あまおうを使用。フレッシュな酸味とお米の旨みが調和した、お酒初心者にもやさしい果実感たっぷりの一本」。公式ショップでは、低アルコールシリーズ「Pulcino（プルチーノ）」の<strong>定番酒</strong>として、アルコール4%・500ml・税込2,750円。原材料は米（福岡県産）・米麹・いちごで、福岡県筑後市の彩果農園のあまおうを使う。</p>
        <p>福岡市の{kura_link("librom")}はバーを併設した醸造所で、saketto でも<a href="../brand/librom-3.html">あまおうのおさけ</a>のページで詳しく紹介している。</p>

        <h3 class="sub-h tight">決勝進出（どぶろく部門）　ハッピー太郎醸造所「<span class="accent">やまのかみさん 園田のクレオパトラ</span>」</h3>
        <p>「ローゼルの鮮やかな色に、バラとカルダモンの香り。古代の女王が愛した植物で醸す、暮らしに花を添えるどぶろく」。「やまのかみさん」は、ハッピー太郎醸造所が共同開発商品として出しているシリーズの名前で、saketto には「<a href="../brand/happy-taro-12.html">やまのかみさん 大原の赤紫蘇</a>」を収録している。「園田のクレオパトラ」は、2026年12月10日の時点で蔵の公式サイトと公式ショップに載っていない。</p>
        <p>滋賀・長浜の{kura_link("happy-taro")}は、糀屋が営むどぶろくの醸造所。</p>

        <h3 class="sub-h tight">決勝進出（プレミアム部門）　OMONA YANGJO「<span class="accent">SAMHAE</span>」</h3>
        <p>「韓国の伝統酒・三亥酒（サムヘジュ）を、亥の日に三度仕込み、約百日の低温発酵と二年の熟成で仕上げた原酒」。副原料は使わず、ヌルク（韓国の伝統的な麹）で仕込む。</p>
        <p>OMONA YANGJO は、島根県雲南市の生マッコリ工房。運営する Misfits Japan合同会社の公式サイトによれば、2024年5月14日に酒類製造免許（品目：その他の醸造酒）を取り、同じ月の23日に工房を開いた。SAMHAE は、2026年12月10日の時点で公式の通販には載っていない。saketto にはまだ収録していない。</p>
      </div>
    </section>"""


def _award_buy_html():
    rows = [
        ("ASIAN WISDOM SAKE", "稲とアガベ", "2026年9月に大丸東京店で1,000本限定（15,000円・税抜）の販売が発表された。公式オンラインショップでは見当たらない"),
        ("磊眞 -RAIZIN- 和紅茶スパークリング", "秋保ハートロックサケ", "公式のオンラインショップはなく、公式サイトの取扱店一覧で販売店を案内（在庫は各店に問い合わせ、と公式）。楽天市場・Yahoo!ショッピングにも取扱店の出品がある（2026年12月27日に確認）"),
        ("ぷくぷくホップ VaVaVa -DDH Doburoku-", "ぷくぷく醸造", "自社のオンラインストアは持たず、酒販店で扱う。発売の告知は Instagram・X"),
        ("Pulcino あまおうのおさけ", "LIBROM", "公式ショップの定番酒（税込2,750円）で、12月29日の時点では販売中。Yahoo!ショッピングに取扱店の出品がある（2026年12月27日に確認）"),
        ("やまのかみさん 園田のクレオパトラ", "ハッピー太郎醸造所", "公式サイト・公式ショップに掲載なし"),
        ("SAMHAE", "OMONA YANGJO", "公式の通販に掲載なし"),
    ]
    tr = "".join(f'            <tr><td class="nm">{a}</td><td data-label="蔵">{b}</td><td data-label="入手">{c}</td></tr>\n' for a, b, c in rows)
    return f"""    <section class="section" id="buy">
{section_meta("04", "WHERE TO BUY / 受賞酒を飲む・買う")}
      <div class="prose">
        <h2 class="sub-h">受賞酒は、<span class="accent">どこで</span>手に入る？</h2>
        <p>決勝の6銘柄には、限定品や、公式の通販に載っていない酒が多い。2026年12月10日の時点で、各蔵の公式情報から分かる入手先をまとめた。在庫は日々変わるので、買う前に蔵の公式サイトや取扱店で確かめてほしい。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>銘柄</th><th>蔵</th><th>入手の手がかり（公式情報）</th></tr></thead>
          <tbody>
{tr}          </tbody>
        </table>
      </div>
      <div class="prose">
        <p>受賞した酒そのものが手に入らなくても、<strong>同じ蔵のほかの銘柄</strong>なら買えることがある。saketto の蔵のページには、収録している銘柄と、公式ショップや取扱店へのリンクをまとめている。LIBROM・ハッピー太郎醸造所・ぷくぷく醸造には、醸造所に併設した飲める場所があり、稲とアガベは直営のラーメン店で酒を出している（<a href="nomeru-kura.html">クラフトサケが飲める醸造所</a>）。</p>
        <p>大会の公式サイトによれば、受賞した酒には、提携する飲食店・酒販店・ECでの取り扱いの後押しと、駅ビルや商業施設の期間限定イベントへの出店権がつく。どこで扱われるかは、12月10日の時点ではまだ発表されていない。</p>
        <div class="pill-links">
          <a href="../brewery/ine-to-agave.html">稲とアガベの銘柄<span class="arr">→</span></a>
          <a href="../brewery/akiu-heartrock.html">秋保ハートロックサケの銘柄<span class="arr">→</span></a>
          <a href="../brewery/pukupuku.html">ぷくぷく醸造の銘柄<span class="arr">→</span></a>
          <a href="../brewery/librom.html">LIBROMの銘柄<span class="arr">→</span></a>
          <a href="../brewery/happy-taro.html">ハッピー太郎醸造所の銘柄<span class="arr">→</span></a>
        </div>
      </div>
    </section>"""



# ────────────── どぶろくのおすすめ12選 ──────────────
# 🔴 嘘ゼロ：2026-12-10 に一次資料で作成（調査メモ: ナレッジ/記事調査_20261210/doburoku_osusume.md）
#   選んだ条件：①公式に「どぶろく／ドブロク／濁酒」または「圧搾しない・こさない」と書かれている
#              ②2026-12-10 に、公式ECの在庫あり、または楽天・Yahoo!の取扱店で同じ銘柄の在庫ありを確かめた
#   🔴 書かないこと：haccoba（はなうたホップス・水を編む）を「どぶろく」と書く（公式は「生のおり酒」・水を編むは「槽搾り」）／
#     亀の尾どぶろくを「米粒たっぷり」と書く（公式は「米粒はあまりなく」「ニゴリ酒（ほぼほぼ日本酒）」）／
#     マルゲリータ・酔いどれメロンのYahoo!商品をドブロク版として案内する（版が確かめられない）／
#     在庫の数（残り○点）／平和どぶろく・東京駅どぶろく・ツチブルを「通販で買える」と書く／ぷくぷく醸造・木花之醸造所をどぶろくとして書く
#   公式ページ（2026-12-10確認）：
#     nondo 水もと https://nondo-tono.life/products/どぶろく-水酛 ・生酛 /products/どぶろく-生酛 ・速醸火入れ /products/どぶろく-速醸火入れ-500ml
#     LAGOON マルゲリータ Unpressed https://lagoonbrew.official.ec/items/69755182 ・亀の尾 /items/126203987 ・イチゴ /items/78443967
#     ハッピー太郎 うきうきホップ https://happytaro.thebase.in/items/85440425 ・湖北はみ出し米 /items/65530586
#       ハッピーどぶろく シリーズ https://happytaro.jp/doburoku/lineup/happy/ ・ハーブティー https://happytaro.jp/doburoku/seasonal/freshherb/
#     でじま芳扇堂 桜雲 https://shop.djm-hosendo.co.jp/products/detail/164 ・波 目黒米雄町 /148
#     Cultiva https://cultiva-sake.com/item/sankeinishiki-nagano-2025by/ （公式ショップはSTORESのロボット確認で開けず、在庫は未確認）
DOBU_OFFICIAL = {
    ("nondo", 5): "https://nondo-tono.life/products/どぶろく-水酛",
    ("nondo", 6): "https://nondo-tono.life/products/どぶろく-生酛",
    ("nondo", 8): "https://nondo-tono.life/products/どぶろく-速醸火入れ-500ml",
    ("lagoon", 5): "https://lagoonbrew.official.ec/items/69755182",
    ("lagoon", 6): "https://lagoonbrew.official.ec/items/126203987",
    ("lagoon", 11): "https://lagoonbrew.official.ec/items/78443967",
    ("happy-taro", 3): "https://happytaro.thebase.in/items/85440425",
    ("happy-taro", 13): "https://happytaro.thebase.in/items/65530586",
    ("dejima-hosendo", 11): "https://shop.djm-hosendo.co.jp/products/detail/148",
}

DOBU_PICKS = [
    ("米と麹だけの、古典どぶろく", "CLASSIC", "happy-taro", 0,
     "滋賀・長浜で糀屋が営むハッピー太郎醸造所が、醸造所を立ち上げて最初につくった「ハッピーどぶろく」の一本（公式は「クラシカルかつ上品な味わいのどぶろく」と紹介）。裏ラベルの名前は「穂の恵み（すいのめぐみ）」。取扱店（酒泉洞堀一）の紹介では、粒を残した口当たりに田んぼのような清々しさと糀のコクがあり、甘さはしつこくなく、切れがいい。12月10日の時点で公式ショップには載っておらず、楽天・Yahoo!の取扱店で買える。"),
    ("米と麹だけの、古典どぶろく", "CLASSIC", "happy-taro", 13,
     "無農薬の田んぼでとれる、虫がついたり割れたりした小さな「はみ出し米」を主原料にしたどぶろく。公式は「大粒のお米は銀シャリで。はみだし米はどぶろくで。」と書く。同じ蔵のどぶろくの中で「唯一日本酒らしい味わい」というのが公式の位置づけで、「清々しい綺麗な香りと豊かなお米の旨味が味わえます」と説明している。"),
    ("米と麹だけの、古典どぶろく", "CLASSIC", "dejima-hosendo", 3,
     "長崎のでじま芳扇堂が「ニュークラシックなどぶろく」と呼ぶシリーズのうち、米粒をすり潰した滑らかで濃厚な「雲」の一本。米は酒米の愛山を使う。公式の説明では、蜜のような華やかな甘みと愛山らしいリッチな味わいを、白麹由来の酸が引き締める。冷やしても、40〜45度のぬる燗でも。12月10日の時点で公式ショップは品切れで、Yahoo!ショッピングの取扱店で買える。"),
    ("米と麹だけの、古典どぶろく", "CLASSIC", "dejima-hosendo", 11,
     "同じでじま芳扇堂の「波」は、米を麹の力でしっかり溶かし切った、さらりとした口当たりのシリーズ。この一本は岡山・倉敷の酒米、雄町を100%使い、菩提もと（ぼだいもと。室町時代からの古い酒母の造り方。次の遠野の項でも触れる）で仕込む。度数は17%で、saketto が収録しているどぶろくの中でいちばん高い。キレのあるドライな味わいで、公式はイワシの梅煮や秋刀魚の塩焼き、赤身の刺身を合う料理に挙げている。"),
    ("酒母の違いを飲み比べる、遠野のどぶろく", "TONO", "nondo", 5,
     "岩手・遠野のnondoが、室町時代の「水もと（みずもと。菩提もととも呼ぶ）」で仕込むどぶろく。米と水で天然の乳酸菌を増やし、酵母が住み着いて繁殖するのを待つ。公式は「自然の乳酸菌と酵母菌を生かしたフレッシュでナチュラルな味わい」と説明している。"),
    ("酒母の違いを飲み比べる、遠野のどぶろく", "TONO", "nondo", 6,
     "同じnondoの、江戸時代の「生酛（きもと）」で仕込むどぶろく。すり潰した米の中で自然の乳酸菌が雑菌を抑え、蔵付きの酵母が発酵させる。乳酸も酵母も加えない点は水もとと同じで、酒母の育て方が違う。度数は10〜12%と、ロットで幅がある。"),
    ("酒母の違いを飲み比べる、遠野のどぶろく", "TONO", "nondo", 8,
     "公式が「『速醸仕込み』のどぶろくの火入れタイプ」と説明する一本。速醸（そくじょう）は、乳酸を加えて短い期間で酒母を育てる、いまの日本酒づくりで主流の造り方だ。公式は「酸味を抑えたまろやかでクリーミーな味わい」と書き、火入れ（加熱処理）で生のどぶろくより酸味がまろやかになったという。火入れしてあっても、保存は冷蔵で、早めに飲むよう公式はすすめている。公式ショップのほか、楽天市場の取扱店でも買える。"),
    ("ホップ・果実・ハーブを醸した、副原料どぶろく", "WITH HOPS & FRUIT", "happy-taro", 3,
     "ハッピー太郎醸造所が「ポップなホップどぶろく」と呼ぶ定番。焼酎用の白麹（クエン酸を出す麹）に合う柑橘のような香りのホップを、ビール醸造家の大西康平さん（FLORA FERMENTATION）が選んだ。ホップはタラスで、原材料は米麹とホップだけ。公式の説明は「まるでグレープフルーツのような味わい」で、ホップを使っていても「苦味はそれほど感じず」。度数は8%（2026年11月製造のロット）と軽め。"),
    ("ホップ・果実・ハーブを醸した、副原料どぶろく", "WITH HOPS & FRUIT", "happy-taro", 8,
     "広島・梶谷農園の季節のハーブで淹れたハーブティーを、仕込み水に使うどぶろく。ハーブはミントが主体で、種類は時期によって変わる（公式）。2022年夏に生まれた、蔵のフラッグシップだ。公式は「どぶろくなのに重さを感じさせない仕上がり」と書いている。度数は公式で5〜8%（2026年のロットは7%）。12月10日の時点で公式ショップには載っておらず、楽天・Yahoo!の取扱店で買える。"),
    ("ホップ・果実・ハーブを醸した、副原料どぶろく", "WITH HOPS & FRUIT", "lagoon", 11,
     "新潟のLAGOON BREWERYが、イチゴの越後姫を醸した「酔いどれイチゴ」の、搾らない版。公式は「圧搾を行っていないドブロクバージョン」と書き、搾った版とは別の商品として並べている。日本酒度は-16.5（マイナスが大きいほど甘口の目安）、酸度は3.1と甘口の数字だが、蔵は「甘ったるいデザート酒ではなく”ちゃんとSAKE”を目指しています」と書いている。"),
    ("ホップ・果実・ハーブを醸した、副原料どぶろく", "WITH HOPS & FRUIT", "lagoon", 5,
     "同じLAGOON BREWERYの、トマトとバジルを副原料にした「マルゲリータのようなSAKE」。公式に「搾っていないドブロク状」と書かれた Unpressed 版だ。同じ名前で Amber という別の版も公式ショップに並ぶので、買うときは「Unpressed」の表記を確かめたい。公式の表示は酸度5.7、アミノ酸度2.2と、酸と旨みの数字が高い。"),
    ("どぶろくの名を持つ、日本酒に近い一本", "NEAR SAKE", "lagoon", 6,
     "名前は「どぶろく」だが、公式は「タンク内で沈殿する部分を除いてボトリングするため米粒はあまりなく」、「果実味あるジューシードライなニゴリ酒（ほぼほぼ日本酒）」と説明している。とろりとした濃さを求める人より、日本酒に近い飲み口のにごりを探している人向け。自然栽培の酒米、亀の尾を100%使い、度数は16.5%。ロットごとに本数を限った限定品だ。"),
]

DOBU_GROUP_INTROS = {
    "米と麹だけの、古典どぶろく": "副原料を使わず、米と米麹だけで、こさずに仕上げたどぶろく。同じ米だけの酒でも、米の品種や麹、仕込み方で、とろりと濃いものから、さらりとドライなものまで分かれる。",
    "酒母の違いを飲み比べる、遠野のどぶろく": "岩手・遠野のnondoは、酒母（しゅぼ。酵母を増やした、発酵のスターターになる小さな仕込み）の造り方を変えたどぶろくを並べて出している。水もと（みずもと）・生酛（きもと）・速醸（そくじょう）。造り方の違いが味にどう出るかを、同じ蔵の酒で確かめられる。",
    "ホップ・果実・ハーブを醸した、副原料どぶろく": "どぶろくに、ホップや果物、ハーブを合わせたもの。米のコクに、ほろ苦さや甘酸っぱさが重なる。度数が7〜8%と軽めの銘柄もある。",
    "どぶろくの名を持つ、日本酒に近い一本": "名前に「どぶろく」と付いていても、つくり方で口当たりはずいぶん違う。最後に、日本酒に近い一本を。",
}


def _dobu_links(slug, idx, name):
    """公式ショップ（アフィリなし）→ 楽天 → Yahoo! の順にボタンを返す。(html, 買える所の表記, yahooを出したか)"""
    import urllib.parse as _up
    from moshimo_link import resolve_yahoo
    btns, where, aff = [], [], False
    off = DOBU_OFFICIAL.get((slug, idx))
    if off:
        href = _up.quote(off, safe=":/?=&")
        btns.append(f'<a class="pick__btn{{CLS}}" href="{href}" target="_blank" rel="noopener">公式ショップ →</a>')
        where.append("公式")
    rk = resolve_rakuten(slug, idx, name) if RAKUTEN_ENABLED else None
    if rk:
        btns.append(f'<a class="pick__btn{{CLS}}" href="{rk}" target="_blank" rel="nofollow sponsored noopener">楽天で探す →</a>')
        where.append("楽天")
        aff = True
    yh = resolve_yahoo(slug, idx, name)
    if yh:
        btns.append(f'<a class="pick__btn{{CLS}}" href="{yh}" target="_blank" rel="nofollow sponsored noopener">Yahoo!で探す →</a>')
        where.append("Yahoo!")
        aff = True
    # 1つめを塗り、2つめ以降は線のボタン（osusume と同じ見せ方）
    out = "".join(b.replace("{CLS}", "" if i == 0 else " pick__btn--line") for i, b in enumerate(btns))
    if aff:
        out += '<span class="pick__pr">PR</span>'
    return out, "・".join(where), bool(yh)


def build_doburoku_osusume():
    from moshimo_link import yahoo_impression_tag
    cards = PICK_IMGNOTE
    cur_group = None
    any_yahoo = False
    rows = ""
    for i, (group, group_en, slug, idx, comment) in enumerate(DOBU_PICKS, start=1):
        if group != cur_group:
            cur_group = group
            cards += f'    <div class="pick-group">{group}<span class="en">{group_en}</span></div>\n'
            cards += f'    <p class="cat-lead" style="max-width:820px;">{DOBU_GROUP_INTROS[group]}</p>\n'
        kura = by_slug(slug)
        b = BRANDS[slug][idx]
        btn, where, yh = _dobu_links(slug, idx, b["name"])
        any_yahoo = any_yahoo or yh
        cards += f"""    <div class="pick">
      <div class="pick__no">{i:02d}</div>
      <div class="pick__body">
        <div class="pick__head">
          <span class="pick__kura"><a href="../brewery/{slug}.html">{kura['name']}</a>　{kura['prefecture']}</span>
          <span class="pick__name">{b['name']}</span>
        </div>
        <div class="pick__tags">{_osusume_tags(b)}</div>
        <div class="pick__spec">{_osusume_spec(b)}</div>
        <p class="pick__note">{comment}</p>
        <div class="pick__links">
          <a class="pick__detail" href="../brand/{slug}-{idx}.html">銘柄の詳細を見る →</a>
          {btn}
        </div>
      </div>
      <a class="pick__fig" href="../brand/{slug}-{idx}.html" tabindex="-1" aria-hidden="true">{thumb_tag(slug, idx, cls="pick__thumb")}</a>
    </div>
"""
        subs = [s for s in (b.get("sub_ingredients") or []) if not s.startswith("米のみ")]
        typ = "・".join(subs) if subs else "なし（米のみ）"
        abv = f"{b['abv']}%" if b.get("abv") is not None else "—"
        vol = f"{b['volume_ml']}ml" if b.get("volume_ml") else "—"
        price = f"¥{b['price']:,}" if b.get("price") else "—"
        rows += (f'            <tr><td class="nm"><a href="../brand/{slug}-{idx}.html">{b["name"]}</a></td>'
                 f'<td data-label="蔵">{kura["name"]}</td><td data-label="副原料">{typ}</td><td data-label="度数">{abv}</td>'
                 f'<td data-label="容量">{vol}</td><td data-label="参考価格">{price}</td><td data-label="買える所">{where}</td></tr>\n')

    choose_grid = term_grid([
        ("とろりと濃いのが好き", "RICH", "米粒をすり潰した滑らかで濃厚な芳扇の「雲」〈芳扇 桜雲〉。"),
        ("さらりと飲みたい", "SMOOTH", "米を溶かし切った芳扇の「波」〈芳扇 波 目黒米雄町〉、重さを感じさせないと公式が書く〈フレッシュハーブティー〉、日本酒に近い〈亀の尾どぶろく〉、まろやかでクリーミーと公式が書く〈とおの どぶろく 速醸火入れ〉。"),
        ("酸を楽しみたい", "SOUR", "白麹由来の引き締まった酸の〈芳扇 桜雲〉、酸度5.7と高い〈SAKEマルゲリータ Unpressed〉、白麹のクエン酸の〈うきうきホップ〉。"),
        ("甘いのが好き", "SWEET", "日本酒度-16.5（マイナスが大きいほど甘口の目安）の〈酔いどれイチゴ ドブロク〉。"),
        ("ビールが好き", "HOP", "ビール醸造家がホップを選んだ〈うきうきホップ〉。グレープフルーツのような味わいで、苦味は強くない。"),
        ("度数低めから試したい", "LOW ABV", "〈フレッシュハーブティー〉（5〜8%）、〈うきうきホップ〉（8%）、〈とおの どぶろく 水もと〉（9%）。それでもビールより高めなので、少しずつ。"),
    ])

    imp = yahoo_impression_tag() if any_yahoo else ""
    _prices = [BRANDS[sl][ix]["price"] for _g, _ge, sl, ix, _c in DOBU_PICKS if BRANDS[sl][ix].get("price")]
    _plo, _phi = min(_prices), max(_prices)

    body = f"""
  <div class="article">

    <section class="section">
{section_meta("01", "PICKS / この12本について")}
      <div class="prose">
        <p class="lead">どぶろくは、米と米麹を発酵させて、<span class="accent">こさずに</span>仕上げた酒。同じどぶろくでも、とろりと濃いもの、さらりとドライなもの、ホップや果物を醸したものまで幅がある。saketto 編集部が、<span class="accent">いま通販で買える12本</span>を選んだ。</p>
        <p>選んだ条件は2つ。<strong>蔵の公式が「どぶろく」と呼んでいること（「ドブロク」「濁酒」「搾っていない」などの表記も含む）</strong>と、<strong>2026年12月10日に、公式ショップか楽天市場・Yahoo!ショッピングの取扱店で在庫があると確かめられたこと</strong>。度数・価格などのスペックは原則として各蔵の公式情報で、公式ショップに載っていない銘柄は取扱店の表示で確かめた。好みで絞りたい人は、先に<a href="#choose">選び方</a>へ。</p>
        <div class="callout">
          <div class="callout__label">読む前に</div>
          <p><strong>番号は人気や売上の順位ではなく</strong>、タイプ別に並べた見取り図です。どぶろくは少量の仕込みが多く、在庫は日によって変わります。価格は記載時点の参考価格で、店によって違います。最新の価格・在庫は、各リンク先で確かめてください。</p>
        </div>
        <p>どぶろくそのもの（にごり酒・甘酒・マッコリとの違い、法律上の扱い）は、<a href="doburoku.html">どぶろくとは</a>でくわしく書いている。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="picks">
{section_meta("02", "THE 12 / 12本")}
      <div class="prose">
        <p>購入ボタンは、その銘柄の取扱いを確かめられた店にだけ出している。「公式ショップ」は蔵の公式ショップへの普通のリンク、楽天市場・Yahoo!ショッピングのボタンは広告リンク（PR）だ。</p>
      </div>
{cards}    </section>
{divider()}
    <section class="section" id="compare">
{section_meta("03", "COMPARISON / スペック比較")}
      <div class="prose">
        <h2 class="sub-h">12本を、<span class="accent">ひと目</span>で。</h2>
        <p>度数・容量・参考価格と、買える所の一覧。度数はロットで変わるものがあり、「10〜12」のような幅は公式の表記のまま載せている。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>銘柄</th><th>蔵</th><th>副原料</th><th>度数</th><th>容量</th><th>参考価格</th><th>買える所</th></tr></thead>
          <tbody>
{rows}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">買える所は2026年12月10日に確かめた時点のもの。楽天・Yahoo!は、蔵ではなく取扱店の出品です。</p>
    </section>
{divider()}
    <section class="section" id="choose">
{section_meta("04", "HOW TO CHOOSE / 選び方")}
      <div class="prose">
        <h2 class="sub-h">濃さ、酸、<span class="accent">度数</span>で選ぶ。</h2>
        <p>どぶろく選びで迷ったら、まず<strong>口当たりの濃さ</strong>と<strong>甘いか酸っぱいか</strong>を決めると、候補がぐっと減る。12本から、好みの入り口ごとに分けた。</p>
      </div>
      {choose_grid}
      <div class="prose">
        <h3 class="sub-h tight">「生」か「火入れ」か</h3>
        <p>火入れ（加熱処理）をしていない<strong>生のどぶろく</strong>は、瓶の中で酵母や酵素が働いていて、味が動く。要冷蔵で、クール便で届くことが多い（送料のほかにクール便の料金がかかることもある）。12本では、とおの どぶろくの水もと・生酛が生、速醸火入れが火入れのタイプだ。火入れの速醸火入れも、公式は冷蔵での保存をすすめている。ほかの銘柄の保存方法は、各リンク先の表示で確かめてほしい。届いたら、すぐ冷蔵庫に入れたい。</p>
        <h3 class="sub-h tight">容量と、開けるとき</h3>
        <p>参考価格は1本{_plo:,}〜{_phi:,}円（送料は別）。容量は、ハッピー太郎醸造所が480ml、nondo・LAGOON BREWERYが500ml、でじま芳扇堂が720ml。はじめてなら、500ml前後から試すと飲み切りやすい。発泡するどぶろくは、開けるときに吹き出すことがあるので、<strong>よく冷やして、振らずに、少しずつ</strong>開ける。でじま芳扇堂も、桜雲について「開栓時はよく冷やして強く振らずにゆっくりとお開けください」と書いている。開け方と保存は<a href="doburoku-hozon.html">どぶろくの開け方・保存・賞味期限</a>にまとめた。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="not-listed">
{section_meta("05", "NOT LISTED / 12本に入れなかったどぶろく")}
      <div class="prose">
        <h2 class="sub-h">売り切れ、<span class="accent">または確かめられなかった</span>もの。</h2>
        <p>saketto に収録しているどぶろくのうち、条件に合わず12本から外したものもある。外した理由とあわせて書いておく。</p>
        <ul class="answer-list">
          <li><strong>公式で売り切れ</strong>　<a href="../brand/nondo-7.html">とおの どぶろく 速醸 生</a>（nondo）、<a href="../brand/lagoon-3.html">翔空 酔いどれメロン2025 ドブロク</a>（LAGOON BREWERY）、<a href="../brand/ine-to-agave-12.html">DOBUROKU ホップ</a>（稲とアガベ）。稲とアガベのDOBUROKU ホップは、年に1回だけ仕込む定番のどぶろくだ。</li>
          <li><strong>公式ショップを確かめられなかった</strong>　福岡・糸島の<a href="../brewery/cultiva.html">Cultiva糸島醸造所</a>は、米の品種ごとに生酛・木桶でどぶろくを仕込む蔵。公式サイトに商品ページはあるが、12月10日の時点で公式ショップの在庫を確かめられなかった。茨城の<a href="../brewery/tsuchiura.html">土浦醸造</a>の「ツチブル」も、公式に「どぶろくタイプ」があるが、12月10日の時点で公式ショップを確認できなかった。数量限定のため、受付が終わっている場合もある。</li>
          <li><strong>どぶろくではない</strong>　haccoba の<a href="../brand/haccoba-0.html">はなうたホップス</a>は、東北のどぶろく製法「花酛」を下敷きにした酒だが、公式は商品を「生のおり酒」と説明している。このため12本には入れていない（<a href="hanamoto.html">花酛とは</a>）。</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section" id="shops">
{section_meta("06", "AT THE BREWERY / 店で飲む・買う")}
      <div class="prose">
        <h2 class="sub-h">通販にない、<span class="accent">できたて</span>のどぶろく。</h2>
        <p>どぶろくには、醸造所の店でしか飲めない・買えないものもある。とくに都市の駅や百貨店、街なかに、造ったその場で出す店がある。</p>
        <p>東京駅の改札内にある<a href="../brewery/tokyo-station.html">東京駅酒造場</a>（はせがわ酒店 グランスタ東京店）は、完成から1週間ほどの時期に<strong>生どぶろくを少量</strong>出している。瓶詰めの商品も同じ店で買え、公式によればボトルの商品はすべて瓶火入れ。2026年12月10日の時点で、公式の通販は見つからなかった。改札の内側なので、駅を利用しないときは入場券が要る。</p>
        <p>和歌山で「紀土」を醸す平和酒造は、日本橋兜町の<a href="../brewery/heiwa-kabutocho.html">兜町醸造所</a>と、大阪高島屋の地下1階の<a href="../brewery/heiwa-namba.html">平和どぶろく難波醸造所</a>で、できたての平和どぶろくを出している。どちらの店も物販がある。兜町は支払いがキャッシュレスのみ。新橋の<a href="../brewery/ubu.html">ubu</a>は、店で醸したどぶろく・クラフトサケに鮨や肴を合わせる小さな醸造所だ。</p>
        <p>ほかにも、醸造所でどぶろくを飲める蔵は各地にある。一覧は<a href="nomeru-kura.html">クラフトサケが飲める醸造所</a>へ。</p>
        <div class="pill-links">
          <a href="nomeru-kura.html">飲める醸造所<span class="arr">→</span></a>
          <a href="../genre/">ジャンルから探す<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("07", "FAQ / よくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">どぶろくとにごり酒は、どう違いますか。</h2>
        <p>大きな違いは「こすかどうか」です。どぶろくは、もろみをこさずに仕上げます。にごり酒は、粗くこした清酒（日本酒）です。甘酒・マッコリとの違いも含めて、<a href="doburoku.html">どぶろくとは</a>で表にしています。</p>
        <h2 class="sub-h tight">通販で買うとき、気をつけることは？</h2>
        <p>生のどぶろくは要冷蔵で、クール便で届くことが多いので、受け取ったらすぐ冷蔵庫へ。発泡するものは、開けるときに吹き出すことがあります。よく冷やして、振らずにゆっくり開けてください。くわしくは<a href="doburoku-hozon.html">開け方・保存・賞味期限</a>へ。</p>
        <h2 class="sub-h tight">どぶろくは、どう飲むのがいいですか。</h2>
        <p>まずはよく冷やして、そのままで。燗をすすめる蔵もあり、でじま芳扇堂は桜雲を40〜45度のぬる燗でも、波 目黒米雄町を冷酒から燗までと案内しています。瓶の底に米や麹が沈んでいたら、ゆっくり傾けてなじませてから注ぎます。発泡するものは振らないでください。温め方や割り方は<a href="doburoku-nomikata.html">どぶろくの飲み方</a>にまとめています。</p>
        <h2 class="sub-h tight">どぶろくは家で造れますか。</h2>
        <p>酒類の製造免許を持たずにどぶろくを造ることは、酒税法で禁じられています。詳しくは<a href="doburoku-jikasei.html">どぶろくを家で作ると違法？</a>で解説しています。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="doburoku.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">どぶろくとは？</div>
          </a>
          <a href="osusume.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">クラフトサケ おすすめ12選</div>
          </a>
        </div>
      </div>
    </section>

  </div>
{imp}
"""
    html = page_head("どぶろくのおすすめ12選｜通販で買える古典・ホップ・果実どぶろくを比較",
                     "どぶろくのおすすめを12本。蔵の公式に「どぶろく」と書かれ、2026年12月10日に通販で在庫を確かめた銘柄だけを、米と麹だけの古典どぶろく、遠野の酒母違い、ホップ・果実・ハーブの副原料どぶろくに分けて紹介。度数・価格の比較、選び方、店で飲めるどぶろくまで。",
                     "/guide/doburoku-osusume.html", "article")
    html += masthead(article_masthead_label("doburoku-osusume"), "A Field Guide")
    html += article_crumbs("doburoku-osusume")
    html += hero(
        article_eyebrow("doburoku-osusume"),
        'どぶろく、<br><span class="accent">いま買える12本</span>。',
        "米と麹だけの古典どぶろくから、ホップや果物を醸した一本まで。公式に「どぶろく」と書かれ、通販で在庫を確かめた12本を、確認済みのスペックとともに。")
    html += body
    html += footer()
    return html



# ────────────── 記事：どぶろく特区とは・全国一覧（KNOW） ──────────────

def build_tokku():
    # 🔴 嘘ゼロ：2026-12-23 に一次資料で作成（調査メモ: ナレッジ/記事調査_20261223/tokku.md。出典URL46本）
    #   一覧190件：国税庁「酒税法の特例措置の認定状況一覧（令和８年８月認定分まで）」https://www.nta.go.jp/taxes/sake/qa/30/03/01.pdf → tools/tokku_data.py
    #   製造場数・認定計画数：国税庁 酒のしおり（令和8年7月）付表3 https://www.nta.go.jp/taxes/sake/shiori-gaikyo/shiori/2026/pdf/14-1.pdf
    #   制度：構造改革特別区域法 第25条 https://laws.e-gov.go.jp/law/414AC0000000189 ／内閣府マニュアル707 https://www.chisou.go.jp/tiiki/kouzou2/manual/05_kouzou_zaimusyo.pdf
    #   販売・登録免許税・製造場の条件：国税庁 特区の手引（平成28年4月）menkyo2.pdf p.2・12・14・27・38（「特区の区域外にも販売可能」）
    #   酒税 10万円/kL：国税庁 酒税率一覧表（令和8年10月1日〜）https://www.nta.go.jp/taxes/sake/qa/01/03.pdf （手引の14万円は古い税率）
    #   遠野「第1号」：規制改革会議TF 2007-09-04・衆院内閣委 2005-06-08・2008-04-02／352リットル：2007年議事概要
    #   由利本荘市「現在1社」（2022-12-14更新）／三原村 7軒→1軒＋合同会社（2025-06-11更新）
    #   全国どぶろく研究大会：中能登町公式 https://www.town.nakanoto.ishikawa.jp/soshiki/kikaku/4/1/7955.html （第18回中止・第19回未定）
    #   神社：白川郷 1896年 観光庁 https://www.mlit.go.jp/tagengo-db/R2-00124.html ／船川八幡宮 明治32年 https://funakawa-shrine.jp/doburoku/ ／約30箇所 中能登町
    #   🔴 書かないこと：特区の外では売れない／免許なしで造れる／遠野だけが最初／「民宿とおの」が第1号／三原村が日本初／遠野・三原の造り手全員が特区の免許／
    #     どべっこ祭りで特区のどぶろくが飲める／次の研究大会の開催年／白川郷は特区／神社の数の断定／自社通販の免許の要否／美容・健康
    import tokku_data as T
    n = len(T.TOKKU)
    prefs = {p: T.by_pref(p) for _, ps in T.REGIONS for p in ps}
    n_pref = sum(1 for v in prefs.values() if v)
    zero = [p for p, v in prefs.items() if not v]
    assert n == 193 and n_pref == 41 and zero == ["東京都", "福井県", "滋賀県", "福岡県", "鹿児島県", "沖縄県"]  # 本文と一致
    top = sorted(((len(v), p) for p, v in prefs.items()), key=lambda x: -x[0])
    assert [(c, p) for c, p in top[:6]] == [(14, "高知県"), (13, "秋田県"), (13, "長野県"), (11, "福島県"), (11, "新潟県"), (10, "山形県")]
    peak = max(T.SEIZOUJOU, key=lambda y: T.SEIZOUJOU[y][0])
    last = max(T.SEIZOUJOU)
    assert peak == 2020 and last == 2024 and T.SEIZOUJOU[peak][0] == 204 and T.SEIZOUJOU[last] == (164, 188)

    # 一覧（地方ごとに開閉）。下で紹介する7地域には、その節へのリンクを付ける
    NOMU_A = '<a href="#nomu">飲める・買える場所へ</a>'
    _intro = {22, 39, 2, 140, 127, 241, 263}
    blocks = ""
    for region, ps in T.REGIONS:
        have = [p for p in ps if prefs[p]]
        cnt = sum(len(prefs[p]) for p in have)
        inner = ""
        for p in have:
            rows = "".join(
                f'<li><span class="tk-m">{t[5]}</span><span class="tk-n">{t[6]}{NOMU_A if t[0] in _intro else ""}</span><span class="tk-y">{t[2]}年{t[3]}月</span></li>'
                for t in sorted(prefs[p], key=lambda t: (t[2], t[3], t[0])))
            inner += f'<h3 class="tk-p">{p}<span>{len(prefs[p])}件</span></h3><ul class="tk-l">{rows}</ul>'
        none = [p for p in ps if not prefs[p]]
        if none:
            inner += f'<p class="tk-0">{"・".join(none)}には、どぶろくの特区がありません（{T.LIST_LABEL}）。</p>'
        lead = "・".join(f"{p if p == '北海道' else p[:-1]}{len(prefs[p])}" for p in have)
        blocks += (f'      <details class="tk"><summary><span class="tk-r">{region}</span><span class="tk-c">{cnt}件</span>'
                   f'<span class="tk-s">{lead}</span></summary><div class="tk-b">{inner}</div></details>\n')

    hist = "".join(
        f'            <tr><td class="nm">{lab}</td><td data-label="特区の数">{T.SEIZOUJOU[y][1]}</td><td data-label="造る場所">{T.SEIZOUJOU[y][0]}</td></tr>\n'
        for y, lab in [(2003, "2003年度"), (2008, "2008年度"), (2013, "2013年度"),
                       (2018, "2018年度"), (2020, "2020年度"), (2022, "2022年度"),
                       (2024, "2024年度")])

    cmp_rows = [
        ("最低製造数量", "<strong>なし</strong>（少量でもよい）", "年6キロリットル（720mlの瓶で約8,300本）"),
        ("造れる人", "特区内で農家民宿・農園レストランなどを営む<strong>農業者</strong>（自治体の特区計画に、造り手として入っている人）", "農業者に限らない"),
        ("造る場所", "特区の中にある自分の製造場", "特区の外でもよい"),
        ("使う米", "<strong>自分で作った米</strong>（家族が作った米など、準ずるものを含む）", "自作でなくてもよい"),
        ("造れる酒", "こさない濁酒（米・米麹・水など）", "その他の醸造酒。副原料を使った酒も"),
        ("製造免許", "<strong>必要</strong>（税務署に申請）", "必要（税務署に申請）"),
        ("酒税", "納める", "納める"),
    ]
    cmp_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="特区の免許">{b}</td><td data-label="一般の免許">{c}</td></tr>\n' for a, b, c in cmp_rows)

    places = [
        ("岩手県遠野市", "2003年11月に認定された、最初の特区のひとつ", "どぶろくの里として知られ、市の観光情報サイトが、市内でどぶろくを買える店を11か所案内している。道の駅「遠野風の丘」や、遠野駅の「とおの結屋」など、旅の途中に寄りやすい店もある。",
         [("買う", "酒店、道の駅、駅の売店など11か所"), ("注意", "市内には造り手が複数いて、すべてが特区の免許とは限らない")],
         ("遠野時間「どぶろくが買える店」", "https://tonojikan.jp/buy-doburoku/")),
        ("秋田県北秋田市", "阿仁マタギ特区・2005年3月認定", "マタギの里にある打当（うっとう）温泉「マタギの湯」が、どぶろく「マタギの夢」を造っている。売店で買えるほか、宿泊客には火入れ前の生のどぶろくも出している。",
         [("飲む", "打当温泉マタギの湯（宿泊者は生も）"), ("買う", "同じ施設の売店")],
         ("打当温泉マタギの湯", "http://www.mataginoyu.com/doburoku.php")),
        ("北海道新篠津村", "しんしのつどぶろく特区・2009年3月認定", "村の「新しのつのどぶろく」が、道の駅の温泉施設や産直市場に並ぶ。",
         [("買う", "道の駅しんしのつ「たっぷの湯」、しんしのつ産直市場、ホクレンショップ新しのつ店")],
         ("JAPAN 47 GO（日本観光振興協会）", "https://www.japan47go.travel/ja/detail/25654585-10dd-4256-a6d1-ed8ec967a8b6")),
        ("長野県木祖村", "木曽地域どぶろく特区・2006年11月認定", "木曽川の源流の村。民宿りんどうと旅館高原荘が、どぶろく特区の認定事業者として観光協会のサイトに載っている。村の公式サイトによると、りんどうには「自家製どぶろく」がある。",
         [("飲む", "民宿りんどう、旅館高原荘（予約のときに、どぶろくがあるか確かめたい）")],
         ("木祖村観光協会", "https://kisotourism.com/event/stay/")),
        ("石川県中能登町", "中能登町どぶろく特区・2014年11月認定", "町内2軒の生産者が「太郎右衛門」「さえさ」を造る。オンラインでも買え、ふるさと納税の返礼品にもなっている。どぶろくの醸造を認められた神社も3社ある。",
         [("買う", "道の駅、オンライン、ふるさと納税")],
         ("中能登町公式サイト", "https://www.town.nakanoto.ishikawa.jp/soshiki/kikaku/3/2/1/9111.html")),
        ("広島県庄原市", "しょうばら どぶろく特区・2015年11月認定", "2018年6月に免許を取った髙原酒造が「油木のしずく」を造る。直売所のほか道の駅にも卸していて、島根県の道の駅でも買える。",
         [("買う", "直売所（行く前に電話を）、道の駅など")],
         ("髙原酒造", "https://takaharashuzou.com/")),
        ("高知県三原村", "三原村濁酒特区・2004年12月認定", "村の案内によると、多いときは7軒の農家がどぶろくを造っていた。いまは農家食堂「つの」の「川平郷（かわひらごう）」が特区のどぶろくとして紹介されている。ほかの農家5軒は力を合わせて「土佐三原どぶろく合同会社」をつくり、辛口と甘口のどぶろくを全国に発送している。",
         [("飲む", "農家食堂"), ("買う", "合同会社の通販。蔵の見学もある")],
         ("三原村公式サイト", "https://www.vill.mihara.kochi.jp/life/detail.php?hdnKey=298"), ("土佐三原どぶろく合同会社", "http://mihara-doburoku.com/")),
    ]
    cards = ""
    for name, sub, story, dl, *links in places:
        lk = "".join(f'<a href="{u}" target="_blank" rel="noopener">{lab}</a>' for lab, u in links)
        dls = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in dl)
        cards += f"""      <div class="vcard">
        <div class="vcard__head"><h3 class="vcard__h"><span class="vcard__name">{name}</span></h3><span class="vcard__pref">{sub}</span></div>
        <div class="vcard__story"><p>{story}</p></div>
        <dl>{dls}</dl>
        <div class="vcard__links">{lk}</div>
      </div>
"""

    body = f"""
<style>
.tk {{ max-width:860px; border-top:1px solid var(--line); }}
.tk:last-of-type {{ border-bottom:1px solid var(--line); }}
.tk summary {{ display:grid; grid-template-columns:9.5em 4em 1fr 1.2em; gap:.2rem 1rem; align-items:baseline; padding:1rem .4rem; cursor:pointer; list-style:none; }}
.tk summary::-webkit-details-marker {{ display:none; }}
.tk summary::after {{ content:"＋"; grid-column:4; grid-row:1; color:var(--accent); font-size:.95rem; }}
.tk[open] summary::after {{ content:"－"; }}
.tk summary:hover .tk-r {{ color:var(--accent); }}
.tk-r {{ font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.1rem; }}
.tk-c {{ font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; color:var(--accent); font-size:.95rem; }}
.tk-s {{ font-size:.84rem; color:var(--ink-mute); }}
.tk-b {{ padding:0 .4rem 1.6rem; }}
.tk-p {{ font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.02rem; margin:1.1rem 0 .3rem; }}
.tk-p span {{ font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:500; font-size:.8rem; color:var(--accent); margin-left:.6rem; }}
.tk-l {{ list-style:none; padding:0; margin:0; }}
.tk-l li {{ display:grid; grid-template-columns:13em 1fr 6.5em; gap:.1rem 1rem; padding:.45rem 0; border-top:1px solid var(--line-soft); font-size:.88rem; line-height:1.65; }}
.tk-m {{ color:var(--ink); font-weight:600; }}
.tk-n {{ color:var(--ink-soft); }}
.tk-n a {{ color:var(--accent); text-decoration:none; border-bottom:1px solid var(--line-soft); margin-left:.8rem; white-space:nowrap; }}
.tk-y {{ color:var(--ink-mute); font-size:.8rem; text-align:right; white-space:nowrap; }}
.tk-0 {{ font-size:.86rem; color:var(--ink-mute); margin:1.1rem 0 0; line-height:1.8; }}
@media (max-width:640px){{ .tk summary {{ grid-template-columns:1fr auto 1.2em; }} .tk summary::after {{ grid-column:3; }} .tk-s {{ grid-column:1/-1; }}
  .tk-l li {{ grid-template-columns:1fr auto; }} .tk-n {{ grid-column:1/-1; grid-row:2; }} }}
</style>
  <div class="article">

    <section class="section">
{section_meta("01", "WHAT IS / どぶろく特区とは")}
      <div class="prose">
        <p class="lead">どぶろく特区とは、農家民宿や農園レストランを営む農家が、自分で作った米で<span class="accent">少しの量からどぶろくを造れる</span>ように、国が条件をゆるめた地域のこと。ふつうは年6キロリットル（720mlの瓶で約8,300本）以上を造る見込みがないと免許が下りないが、特区ではこの下限がなくなる。</p>
        <p>正式には、構造改革特別区域法という法律の特例だ。自治体が計画を立てて国に申請し、内閣総理大臣の認定を受けると、その区域が特区になる。「どぶろく特区」は通称で、計画の名前に「どぶろく」が入っていない特区も多い。</p>
        <ul class="answer-list">
          <li><strong>いくつある？</strong>　全国に{n}件。{n_pref}の道府県にある（国税庁の一覧〔令和8年8月認定分まで〕の190件に、内閣府が12月22日に発表した3件を加えた数）。</li>
          <li><strong>多いのは？</strong>　高知県の14件。秋田県と長野県が13件で続く。</li>
          <li><strong>免許は？</strong>　特区でも必要。住民なら誰でも家で造れる、という制度ではない。</li>
          <li><strong>買える？</strong>　買える。特区の外の店や、通販で売られているものもある。</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section" id="list">
{section_meta("02", "LIST / 都道府県別の一覧")}
      <div class="prose">
        <h2 class="sub-h">全国{n}件を、<span class="accent">地方ごと</span>に。</h2>
        <p>国税庁の一覧から、どぶろくを造れる特区を抜き出し、2026年12月22日に認定されたばかりの3件（富山県魚津市・大阪府島本町・奈良県曽爾村）を足して、都道府県ごとに並べた。名前に「ワイン」や「果実酒」とある特区も、どぶろくが対象に入っているものは載せている。地方の名前を押すと開く。年月は、その計画が認定された時期だ。</p>
      </div>
{blocks}      <p class="pick-imgnote" style="margin-top:1rem">出典：国税庁「構造改革特別区域法による酒税法の特例措置の認定状況一覧（令和8年8月認定分まで）」と、内閣府「<a href="https://www.chisou.go.jp/tiiki/kouzou2/nintei/nintei70/keikakunintei.html" target="_blank" rel="noopener">第70回認定</a>」の発表をもとに saketto が作成（2026年12月29日確認）。市町村名と特区の名前は一覧の表記のままで、合併などで今の名前と違うものがあります。市町村の数が多い一部の特区は、名前を省略しました。</p>
      <div class="prose" style="margin-top:1.8rem">
        <p>見てほしいのは、<strong>特区があることと、いまどぶろくを造っている人がいることは別</strong>だという点だ。この一覧は「計画が認定された地域」の表で、造り手の名簿ではない。飲みに行くなら、自治体や観光協会の案内で、いまの造り手を確かめてからにしたい。下の<a href="#nomu">飲める・買える場所</a>には、公式の案内が見つかった地域を挙げた。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="nomu">
{section_meta("03", "WHERE / 飲める・買える場所")}
      <div class="prose">
        <h2 class="sub-h">特区のある町で、<span class="accent">どぶろくに会う</span>。</h2>
        <p>自治体・観光協会・造り手の公式の案内で、いまのどぶろくの様子がわかった7つの地域を挙げる。造る量が少なく、季節や年によって売り切れることもある。出かける前に、リンク先か電話で確かめてほしい。</p>
      </div>
{cards}      <p class="pick-imgnote">2026年12月23日に各ページで確認。営業日・価格・在庫は変わることがあります。</p>
      <div class="prose" style="margin-top:1.8rem">
        <p>九州にも新しい動きがある。宮崎県椎葉村は2023年1月に特区の認定を受け、地元の報道によると、2026年1月に民宿「富どの亭」がどぶろく「みつめて」を売り出した（UMKテレビ宮崎、2026年7月）。2026年3月には、長崎県波佐見町も認定されている。</p>
        <h3 class="sub-h tight">全国の味が集まる、<span class="accent">どぶろく研究大会</span></h3>
        <p>各地の造り手が集まる「全国どぶろく研究大会」では、コンテストも開かれてきた。直近の第17回は2026年1月16日に石川県中能登町で開かれ、淡麗と濃芳醇の両部門で、愛媛県東温市の農家レストラン「由紀っ娘」の「どぶろく由紀っ娘物語」が最優秀賞を受けた。次の第18回は開催地の候補が出ず中止、第19回の開催地はまだ決まっていない（中能登町公式、2026年12月23日確認）。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("04", "NUMBERS / 数字で見る特区")}
      <div class="prose">
        <h2 class="sub-h">特区は増え、<span class="accent">造る場所は減っている</span>。</h2>
        <p>特区の数は、2003年度の11件から少しずつ増えてきた。いっぽう、特区の免許でどぶろくを造る場所の数は、<strong>2020年度の204か所をピークに、4年続けて減っている</strong>。2024年度末（2025年3月）は164か所。特区の数（188件）のほうが、造る場所の数より多くなった。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>年度末</th><th>特区（認定計画）の数</th><th>特区の免許でどぶろくを造る場所の数</th></tr></thead>
          <tbody>
{hist}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：国税庁「酒のしおり（令和8年7月）」付表3 濁酒製造免許場（者）数の推移。各年度末（3月31日）の数。</p>
      <div class="prose" style="margin-top:1.8rem">
        <p>なぜ減っているのか、国の統計に理由は書かれていない。ただ、自治体のページには現場の声が残っている。秋田県由利本荘市は、市内で造るのは1社だけで、「製造免許取得に関わるハードルが高いために、その後の申請が行われておりません」と書いている（2022年12月更新のページ）。高知県三原村も、多いときの7軒から、農家1軒と、5軒でつくる合同会社という形に変わった。</p>
        <p>特区の免許でどぶろくを造る場所は、全国でも164か所。旅先で出会えたら、めずらしい一杯だ。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="shikumi">
{section_meta("05", "HOW IT WORKS / 制度のしくみ")}
      <div class="prose">
        <h2 class="sub-h">外れるのは、<span class="accent">量の下限だけ</span>。</h2>
        <p>どぶろくは、酒税法では「その他の醸造酒」にあたる。この免許を取るには、ふつう年6キロリットル以上を造る見込みが要る。小さな民宿が、泊まり客に出すために造る量ではない。</p>
        <p>そこで特区では、条件に合う農家に限って、この下限をなくした。ゆるむのは量だけだ。そのかわり、農家であること、自分で作った米を使うことなど、特区ならではの条件がつく。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th></th><th>どぶろく特区の免許</th><th>一般の「その他の醸造酒」の免許</th></tr></thead>
          <tbody>
{cmp_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：構造改革特別区域法 第25条、酒税法 第3条・第7条、国税庁「構造改革特区における製造免許の手引（②特定農業者による濁酒製造用）」、内閣府 特例措置のマニュアル（番号707）。本数は saketto の計算。</p>
      <div class="prose" style="margin-top:1.8rem">
        <h3 class="sub-h tight">よくある<span class="accent">3つの誤解</span></h3>
        <p><strong>「特区に住めば、誰でも家で造れる」</strong>　造れない。内閣府のマニュアルも、免許なしで造れるという誤認で違反が起きないよう、特区の自治体に制度の広報を求めている。免許なしで造ると、特区の中でも酒税法違反になる（10年以下の拘禁刑または100万円以下の罰金）。くわしくは<a href="doburoku-jikasei.html">どぶろくを家で作ると違法？</a>へ。</p>
        <p><strong>「特区のどぶろくは、特区の中でしか売れない」</strong>　これも違う。売り方が限られるのは、同じ特例で造る<strong>果実酒</strong>のほうだ。どぶろくにはその制限がなく、国税庁の手引の図にも「特区の区域外にも販売可能」とある。造った場所で売るなら販売の免許もいらない。別の場所の売店で売るときは、その売店ごとに販売の免許が要る。</p>
        <p><strong>「特区の酒には税金がかからない」</strong>　かかる。どぶろくの酒税は1キロリットルあたり10万円（2026年12月現在）で、720mlなら72円ほど。小さな造り手には、承認を受けると税が軽くなるしくみもある。免許を受けるときには、登録免許税15万円も納める。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("06", "ORIGIN / はじまりは2003年")}
      <div class="prose">
        <h2 class="sub-h">第1号は、遠野の<span class="accent">352リットル</span>。</h2>
        <p>最初に認定されたのは2003年11月。国税庁の一覧では、岩手県の遠野市・浄法寺町（いまの二戸市）・安代町（いまの八幡平市）と、長野県飯田市の計画が、同じ回に並ぶ。</p>
        <p>なかでも遠野は、免許を最初に取った場所として知られる。遠野市長は2005年の国会で、製造免許の第1号は「民宿の江川さんという開拓農家の方」で、書類を80枚ほど用意したと話している。最初の製造量は352リットルだった（2007年の政府の会議での市長の説明）。720mlの瓶なら、500本に届かない量だ。</p>
        <p>道のりは平らではなかった。2002年夏の最初の提案への国の答えは「対応は不可能」。翌年1月に提案し直して、ようやく条件つきで道が開いた。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("07", "SHRINES / 神社のどぶろくは別もの")}
      <div class="prose">
        <h2 class="sub-h">白川郷のどぶろくは、<span class="accent">特区の酒ではない</span>。</h2>
        <p>どぶろくと聞いて、岐阜県白川郷の「どぶろく祭」を思い浮かべる人も多いだろう。ただ、あのどぶろくは特区の制度で造られたものではない。観光庁の解説によると、白川郷の神社は<strong>1896年</strong>に特別な醸造免許を受けていて、特区ができる100年以上前から造ってきた。国税庁の特区の一覧にも、白川村の名前はない。日程や飲み方のきまりは<a href="doburoku-matsuri.html">どぶろく祭りとは</a>にまとめた。</p>
        <p>岡山県新見市の船川八幡宮も、明治32年（1899年）に濁酒の醸造を認められたと公式サイトに書いている。神事のために古くから許されてきた酒と、農家民宿のために2003年に始まった特区の酒。同じどぶろくでも、成り立ちが違う。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("08", "CRAFT SAKE / 特区と、クラフトサケの蔵")}
      <div class="prose">
        <h2 class="sub-h">特区のない街でも、<span class="accent">どぶろくは生まれる</span>。</h2>
        <p>一覧をもう一度見ると、どぶろくの特区が1件もない都県が6つある。東京都・福井県・滋賀県・福岡県・鹿児島県・沖縄県だ。それでも東京には<a href="../brewery/konohanano.html">木花之醸造所</a>や<a href="../brewery/tokyo-station.html">東京駅酒造場</a>が、滋賀には<a href="../brewery/happy-taro.html">ハッピー太郎醸造所</a>が、福岡には<a href="../brewery/cultiva.html">Cultiva糸島醸造所</a>があり、どぶろくを造っている。</p>
        <p>特区でなくても、「その他の醸造酒」の製造免許を取れば、どぶろくは造れる。年6キロリットルの下限はかかるが、農家でなくてもよく、米を自分で作る決まりもない。副原料にホップや果物を使うこともできる。saketto が紹介しているクラフトサケの蔵の多くは、こうした小さな醸造所だ。</p>
        <p><strong>田んぼのある宿で飲む、特区のどぶろく。街の醸造所が仕込む、クラフトサケのどぶろく。</strong>入口は違っても、どちらも、こさない米の酒だ。通販で飲み比べるなら、<a href="doburoku-osusume.html">どぶろくのおすすめ12選</a>が手がかりになる。</p>
        <div class="pill-links">
          <a href="../genre/">ジャンル「古典どぶろく」から<span class="arr">→</span></a>
          <a href="../region/">地域から蔵を探す<span class="arr">→</span></a>
          <a href="nomeru-kura.html">飲める醸造所を見る<span class="arr">→</span></a>
        </div>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("09", "FAQ / 特区についてのよくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">どぶろく特区は全国にいくつありますか。</h2>
        <p>193件で、41の道府県にあります。国税庁の一覧（令和8年8月認定分まで）の190件に、内閣府が2026年12月22日に認定を発表した3件を加えた数です。いちばん多いのは高知県の14件、次が秋田県と長野県の13件です。市町村ごとの名前は、上の<a href="#list">一覧</a>で確かめられます。</p>
        <h2 class="sub-h tight">九州にどぶろく特区はありますか。</h2>
        <p>あります。宮崎県6件、長崎県5件、熊本県と大分県が3件ずつ、佐賀県が2件で、合わせて19件です。福岡県・鹿児島県・沖縄県には、国税庁の一覧でどぶろくの特区がありません。</p>
        <h2 class="sub-h tight">特区に引っ越せば、どぶろくを造れますか。</h2>
        <p>住むだけでは造れません。特区の中で農家民宿や農園レストランなどを営む農業者で、自治体の特区計画に造り手として入っている人が、自分で作った米などを使い、税務署から製造免許を受けて造ります。</p>
        <h2 class="sub-h tight">特区のどぶろくは通販で買えますか。</h2>
        <p>買えるものがあります。石川県中能登町のどぶろくはオンラインでも買え、高知県三原村の合同会社は全国に発送しています。生のどぶろくは冷蔵で届くことが多いので、届いたらすぐ冷蔵庫に入れてください。</p>
        <h2 class="sub-h tight">自分の町を特区にするには、どうすればいいですか。</h2>
        <p>特区の申請をするのは、個人ではなく自治体です。自治体が計画をつくり、内閣府を通じて内閣総理大臣の認定を受けます。造りたい農家の方は、まず市町村の窓口に相談するのが入口です。認定のあとに、造る人が税務署へ製造免許を申請します。</p>
        <h2 class="sub-h tight">特区のどぶろくと、ふつうのどぶろくは味が違いますか。</h2>
        <p>特区かどうかで味は決まりません。どちらも、もろみをこさない米の酒です。特区のどぶろくは、農家が自分の米で少しずつ造るので、その家ごとの味の違いを楽しめます。どぶろくの味や種類は<a href="doburoku.html">どぶろくとは</a>にまとめています。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。車で訪ねるときは、泊まるか、持ち帰りにしてください。妊娠中・授乳期の飲酒はお控えください。</p>
        </div>
        <div class="readmore">
          <a href="doburoku.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">どぶろくとは？</div>
          </a>
          <a href="doko-de-kaeru.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">クラフトサケはどこで買える？</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("どぶろく特区とは？ 全国193件の一覧と制度のしくみ、飲める・買える場所",
                     "どぶろく特区は、農家民宿などを営む農家が少量からどぶろくを造れる地域。国税庁の一覧と内閣府の発表をもとに、全国193件（41道府県・2026年12月認定分まで）を都道府県別に掲載。造れる人の条件、特区の外でも買える理由、遠野の第1号、白川郷との違いまで解説します。",
                     "/guide/doburoku-tokku.html", "article")
    html += masthead(article_masthead_label("doburoku-tokku"), "A Field Guide")
    html += article_crumbs("doburoku-tokku")
    html += hero(
        article_eyebrow("doburoku-tokku"),
        'どぶろく特区、<br><span class="accent">全国193件</span>。',
        f"農家が自分の米で、少ない量からどぶろくを造れるように、国が条件をゆるめた地域のこと。全国に{n}件、{n_pref}の道府県にある。県ごとの一覧と、飲める・買える場所をまとめた。")
    html += body
    html += footer()
    return html


# ────────────── 記事：どぶろくの度数（KNOW） ──────────────

# 🔴 度数の一覧に載せる収録銘柄（公式の表示で度数を確かめ、公式が「どぶろく・濁酒」と呼ぶ、またはこさないと書くものだけ）
#   照合メモ: ナレッジ/記事調査_20261223/abv_check.md（2026-12-23。haccoba・nondo・NOMU は 12-10 の確認を採用）
#   外したもの: 水を編む・澄酒ver.（搾っている）／ミードブロク（荒越し）・passionfruit（品目不明）／東京駅のフルーツどぶろく（原材料が清酒・果汁。本文で別に触れる）／
#     取扱店の表記でしか確かめられないもの（穂の恵み・大原の赤紫蘇・HAZY SAKE・雲1st・波1st ほか）／度数を再確認できないもの
#     鮭 童豊露（公式の仕様欄は「にごり純米酒」・説明文は「辛口のドブロク」で品目の記載なし）
#   (slug, 番号, 名前の後ろに付ける補足)
DOSUU_KURA = [
    ("tokyo-station", 0, ""), ("happy-taro", 8, "公式サイトは5〜8%。2026年の仕込みは7%"), ("happy-taro", 3, "公式サイトは6〜8%。公式通販は8%"), ("happy-taro", 13, ""),
    ("nondo", 5, ""), ("nondo", 6, ""), ("nondo", 7, ""), ("nondo", 8, ""),
    ("heiwa-namba", 0, "壱ノ濁"), ("heiwa-namba", 4, "弐ノ濁（白麹）"), ("heiwa-namba", 3, "参ノ濁（ホップ）"),
    ("mingura", 0, ""), ("mingura", 1, ""), ("mingura", 3, ""), ("mingura", 5, ""), ("mingura", 7, ""), ("mingura", 8, ""),
    ("lagoon", 3, ""), ("lagoon", 5, ""), ("lagoon", 11, ""), ("lagoon", 6, "公式は「ほぼほぼ日本酒」とも説明"),
    ("konohanano", 0, ""), ("ubu", 1, ""), ("ubu", 2, ""),
    ("dejima-hosendo", 3, ""), ("dejima-hosendo", 4, ""), ("dejima-hosendo", 12, ""), ("dejima-hosendo", 1, ""), ("dejima-hosendo", 2, ""),
    ("dejima-hosendo", 6, ""), ("dejima-hosendo", 8, ""), ("dejima-hosendo", 7, ""), ("dejima-hosendo", 9, ""), ("dejima-hosendo", 11, ""),
    ("dejima-hosendo", 17, ""), ("dejima-hosendo", 18, ""), ("dejima-hosendo", 19, ""),   # 2026-12-27 公式ショップで度数を確認
    ("dejima-hosendo", 21, ""), ("dejima-hosendo", 22, ""), ("dejima-hosendo", 23, ""), ("dejima-hosendo", 24, ""), ("cultiva", 7, ""),   # 2026-12-29 公式の商品ページで度数を確認
    ("cultiva", 1, ""), ("cultiva", 2, ""), ("cultiva", 0, "麹歩合40%の版"),
    ("nomu", 3, ""),
    # 2026-12-26 公式の商品ページで度数を確認して追加
    ("tanjo", 1, ""), ("tanjo", 2, ""), ("kumakogen", 1, ""),
    ("hermitage-valley", 0, ""), ("hermitage-valley", 1, ""), ("hermitage-valley", 2, ""), ("hermitage-valley", 3, ""),
    ("sakata-hakko", 0, ""), ("sakata-hakko", 1, ""), ("sakata-hakko", 2, ""), ("sakata-hakko", 3, ""), ("sakata-hakko", 4, ""), ("sakata-hakko", 5, ""), ("sakata-hakko", 6, ""), ("sakata-hakko", 7, ""),
]
# 収録していない、日本酒の蔵などのどぶろく（公式ページで 2026-12-23 に度数を確認。調査メモ dosuu.md 2章）
DOSUU_OTHERS = [
    ("十二六 ライト", "武重本家酒造・長野県", "4", "https://takeshige-honke.jp/doburoku/doburoku-products/"),
    ("十二六 甘酸泡楽", "武重本家酒造・長野県", "6", "https://takeshige-honke.jp/doburoku/doburoku-products/"),
    ("黒松仙醸 どぶろく", "仙醸・長野県", "6", "https://www.senjyo.co.jp/prd_post/doburoku_new/"),
    ("鶯印のどぶろく", "山口酒造場・福岡県", "6", "https://niwanouguisu.com/products/"),
    ("天領 どぶろく", "天領酒造・岐阜県", "9〜10", "https://www.tenryou.co.jp/product/29"),
    ("黄桜 どぶろく", "黄桜・京都府", "12", "https://kizakura.co.jp/ja/product_introduction/info.php?type=items4&id=IC000181"),
    ("生どぶろく 一六八九", "糀屋 雨風・大阪府", "13", "https://amekaze.jp/d01-0500/"),
    ("国盛 純米どぶろく", "中埜酒造・愛知県", "14", "https://www.nakanoshuzou.jp/product/detail.html?post=135"),
    ("百楽門 どぶろく 生原酒", "葛城酒造・奈良県", "14", "https://www.hyakurakumon-sake.com/products_19.html"),
    # 🔴 舞桜 純米どぶろく（守屋酒造 17.5度）は入れない: 公式「あら漉しで仕上げた」＝こした酒（2026-12-23 に除外）https://maizakura.com/product/sake
    ("白川郷 どぶろく仕込み", "三輪酒造・岐阜県", "17", "https://miwashuzo.co.jp/item/doburoku/"),
]


def build_dosuu():
    # 🔴 嘘ゼロ：2026-12-23 に一次資料で作成（調査メモ: ナレッジ/記事調査_20261223/dosuu.md・abv_check.md）
    #   その他の醸造酒＝20度未満・清酒＝22度未満：酒税法 第3条第7号・第19号
    #   並行複発酵で20％超（清酒のもろみの話）：酒類総合研究所 https://www.nrib.go.jp/data/kouen/pdf/41kou05.pdf ／市販酒15度前後：https://www.nrib.go.jp/sake/sakefaq02.html
    #   表示の幅 ±1度：国税庁 法令解釈通達（酒類業組合法 第86条の5）https://www.nta.go.jp/law/tsutatsu/kihon/sake/8-08.htm
    #   成分表にどぶろくの項目なし（16001〜16064 を全件確認）・純米酒102kcal/100g：日本食品標準成分表（八訂）増補2023／アルコールの換算係数 7kcal/g：同 第1章 表2
    #   純アルコール量の式・40g/20g・「許容量を示したものではありません」：厚労省 健康に配慮した飲酒に関するガイドライン https://www.mhlw.go.jp/content/12200000/001211974.pdf
    #   にごり酒（清酒）：月桂冠 https://www.gekkeikan.co.jp/products/ingredient/ （推定値）
    #   どぶろくの度数の一般論：中埜酒造FAQ https://www.nakanoshuzou.jp/faq/ ／瓶詰め後の発酵で度数が上がる：三原村商工会 https://www.kochi-shokokai.jp/mihara/doc/doburoku/howto.html
    #   オリエンタルホエイ：公式サイト5〜7%（12-23）・2026年8月に確認したロットの裏ラベル8%
    #   🔴 書かないこと：どぶろくのカロリー・糖質の数値（公式値なし）／純米酒102kcalをどぶろくの値として／母袋工房101kcal（甘酒と同じ表示）／
    #     「どぶろくは20度まで上がる」／「酒税法で±1度の誤差」／「男性40g・女性20gまでなら飲んでよい」／マッコリのカロリー／健康効果
    import re as _re
    from breweries_brands import BRANDS as _BR

    def _mid(a):
        xs = [float(x) for x in _re.findall(r"\d+(?:\.\d+)?", str(a))]
        return sum(xs) / len(xs)

    rows = []
    for s, i, extra in DOSUU_KURA:
        b, k = _BR[s][i], by_slug(s)
        subs = b.get("sub_ingredients") or []
        plain = bool(subs) and all(x.startswith(("米のみ", "白麹", "雲仙市産黒米")) for x in subs)
        # 平和どぶろくは「瓶詰め品」の度数（醸造所で造る酒の度数は公式に無い）。瓶の名前で出す
        name = f'平和どぶろく {extra}' if s == "heiwa-namba" else b["name"]
        extra = "" if s == "heiwa-namba" else extra
        kura = f'<a href="../brewery/{s}.html">{"平和酒造" if s == "heiwa-namba" else k["name"]}</a><span class="pf">{"和歌山県" if s == "heiwa-namba" else k["prefecture"]}</span>'
        raw = None if plain or (s == "dejima-hosendo" and i < 17) else "＋" + "・".join(_re.sub(r"（.*?）", "", x) for x in subs[:2])
        note = f'<span class="cmp-sub">{extra}</span>' if extra else ""
        rows.append((_mid(b["abv"]), str(b["abv"]), f'<a href="../brand/{s}-{i}.html">{name}</a>{note}', kura, raw))
    for nm, maker, abv, url in DOSUU_OTHERS:
        rows.append((_mid(abv), abv, f'<a href="{url}" target="_blank" rel="noopener">{nm}</a>', '{}<span class="pf">{}</span>'.format(*maker.split("・")), None))
    rows.sort(key=lambda r: r[0])
    n = len(rows)
    lo, hi = rows[0][1], rows[-1][1]
    bands = [("7度まで", "ビールと同じくらいか、少し強いくらい。軽く飲みたい日に", 0, 7.5),
             ("8〜10度", "軽さと飲みごたえの中間", 7.5, 10.5),
             ("11〜12度", "ワインに近い濃さ。どぶろくの真ん中あたり", 10.5, 12.5),
             ("13〜14度", "日本酒に近い濃さ。食事に合わせやすい", 12.5, 14.5),
             ("15度以上", "日本酒と同じか、それ以上。少しずつ、ゆっくり", 14.5, 99)]
    cnt = [sum(1 for r in rows if a <= r[0] < z) for *_, a, z in bands]
    assert sum(cnt) == n and lo == "3" and hi == "17" and n >= 50, (n, cnt, lo, hi)
    assert 0.51 <= (cnt[2] + cnt[3]) / n < 0.60, cnt  # 本文「半分あまり」

    tables = ""
    for (lab, desc, a, z), c in zip(bands, cnt):
        trs = "".join(
            f'            <tr><td class="nm">{r[2]}</td><td class="ab">{r[1].replace("〜", "〜<wbr>")}度</td><td class="mk">{r[3]}{"<span class=cmp-sub>" + r[4] + "</span>" if r[4] else ""}</td></tr>\n'
            for r in rows if a <= r[0] < z)
        tables += f"""      <h3 class="ds-h">{lab}<span>{desc}</span></h3>
      <table class="ds">
        <thead><tr><th>銘柄</th><th>度数</th><th>造り手</th></tr></thead>
        <tbody>
{trs}        </tbody>
      </table>
"""

    def _alc(d, ml):
        return d / 100 * ml * 0.8

    kcal_rows = "".join(
        f'            <tr><td class="nm">{d}度</td><td data-label="純アルコール">約{_alc(d, 180):.0f}g</td><td data-label="カロリー">約{_alc(d, 180) * 7:.0f}kcal＋糖質などの分</td></tr>\n'
        for d in (6, 9, 12, 14, 17))

    body = f"""
<style>
.ds {{ width:100%; max-width:820px; border-collapse:collapse; font-size:.9rem; margin:0 0 1.6rem; table-layout:fixed; }}
.ds th {{ font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; font-size:.72rem; letter-spacing:.06em; text-align:left; padding:.45rem .5rem; border-bottom:1px solid var(--line); color:var(--ink); }}
.ds td {{ padding:.6rem .5rem; border-bottom:1px solid var(--line-soft); vertical-align:top; line-height:1.6; }}
.ds th:nth-child(1) {{ width:46%; }} .ds th:nth-child(2) {{ width:5.6em; }}
.ds .nm {{ font-family:'Shippori Mincho',serif; color:var(--ink); }}
.ds .ab {{ font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; color:var(--accent); word-break:keep-all; }}
.ds .pf {{ display:inline-block; margin-left:.5em; color:var(--ink-mute); white-space:nowrap; }}
.ds .mk {{ font-size:.82rem; color:var(--ink-soft); }} .ds .mk a {{ border-bottom:0; }}
.ds a {{ color:inherit; text-decoration:none; border-bottom:1px solid var(--line-soft); }}
.ds a:hover {{ color:var(--accent); }}
.ds-h {{ font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.12rem; max-width:820px; margin:1.8rem 0 .5rem; }}
.ds-h span {{ display:block; font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:400; font-size:.82rem; color:var(--ink-mute); margin-top:.2rem; }}
@media (max-width:600px){{ .ds {{ font-size:.86rem; }} .ds th:nth-child(1) {{ width:45%; }} .ds th:nth-child(2) {{ width:4.6em; }} .ds td, .ds th {{ padding-left:.25rem; padding-right:.25rem; }} .ds .mk {{ font-size:.76rem; }} }}
</style>
  <div class="article">

    <section class="section">
{section_meta("01", "ANSWER / どぶろくは何度？")}
      <div class="prose">
        <p class="lead">どぶろくのアルコール度数は、<span class="accent">3度から17度</span>まで。いちばん多いのは11〜14度で、日本酒よりやや軽いくらいだ。</p>
        <p>これは、造り手の公式の表示で度数を確かめた{n}本を数えた結果で、11〜14度が半分あまりを占める。同じ蔵の銘柄が何本も入っているので、おおよその傾向として見てほしい。日本酒の多くは15度前後（酒類総合研究所）なので、それより少し軽いものが多い。ただし幅が広く、ビールに近い軽さのものから、日本酒の原酒のような強さのものまである。</p>
        <ul class="answer-list">
          <li><strong>軽いどぶろく</strong>　3〜7度。ビール（5度ほど）やマッコリ（6度ほど）に近い。</li>
          <li><strong>やや軽いどぶろく</strong>　8〜10度。ビールより強く、ワインより軽い。</li>
          <li><strong>ふつうのどぶろく</strong>　11〜14度。ワインや日本酒に近い。</li>
          <li><strong>強いどぶろく</strong>　15〜17度。日本酒と同じか、それ以上。</li>
          <li><strong>上限</strong>　20度未満。どぶろくの多くは酒税法の「その他の醸造酒」で、ホップ入りで発泡するものは「発泡酒」になることもあるが、どちらも20度未満と決まっている。</li>
        </ul>
        <p style="margin-top:1.4rem">甘くてとろりとしていると、つい軽い酒だと思ってしまう。<strong>口当たりの甘さと度数は別</strong>なので、飲む前にラベルの「アルコール分」を見ておきたい。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="list">
{section_meta("02", "LIST / 度数の一覧・低い順")}
      <div class="prose">
        <h2 class="sub-h">どぶろく{n}本を、<span class="accent">低い順</span>に。</h2>
        <p>saketto が収録するクラフトサケの蔵のどぶろくと、日本酒の蔵などが造るよく知られたどぶろくを、いっしょに並べた。どちらも公式の表示で度数を確かめたものだけだ。銘柄の名前から、収録銘柄はくわしいページへ、ほかは造り手のページへ進める。「＋」は、米と米麹のほかに使っている副原料だ。</p>
        <p>名前にある「生酛（きもと）」「速醸（そくじょう）」「水もと」「菩提酛（ぼだいもと）」は、酵母を育てる最初の仕込みの方法の違い、「BY」は造った年度を表す。</p>
      </div>
{tables}      <p class="pick-imgnote">2026年12月23日確認（nondo と NOMU醸造所は12月10日、鍛醸・久万高原醸造所・エルミタージュ・バレー酒ブリュワリー・酒田醗酵は12月26日、でじま芳扇堂の「たすき」は12月27日と29日、「芳扇 翠雲」とCultivaの「糸島いちじく」は12月29日）。度数は仕込みごとに変わることがあり、売り切れや季節限定のものも含みます。平和どぶろくは蔵が出品するふるさと納税のページ、うぶの2本は運営会社の発表の表示です。</p>
      <div class="prose" style="margin-top:1.8rem">
        <p>この表に入れなかったものもある。<a href="../brewery/tokyo-station.html">東京駅酒造場</a>の「フルーツどぶろく」は5度だが、原材料の表示が「清酒、果汁」で、米と麹から直接仕込んだどぶろくとは区別した。ハッピー太郎醸造所の「オリエンタルホエイ」は、下で書くように表示が仕込みごとに違うので外している。粗くこした「にごり酒」も、法律上は清酒なので外している。商品名に「どぶろく」とあっても、粗くこして仕上げたものは入れていない。違いは<a href="doburoku.html#nigori">にごり酒との違い</a>へ。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("03", "WHY / なぜこんなに幅があるのか")}
      <div class="prose">
        <h2 class="sub-h">度数を決めるのは、<span class="accent">発酵をどこで止めるか</span>。</h2>
        <p>どぶろくも日本酒も、麹が米のでんぷんを糖に変え、その糖を酵母がアルコールに変える。この2つが同じタンクの中で同時に進む。糖が少しずつ供給されるので酵母が長く働け、清酒のもろみでは20度を超えることもある（酒類総合研究所）。</p>
        <p>だから、造り手には選ぶ余地がある。糖がたくさん残っているうちに仕上げれば、甘くて軽い酒に。発酵を進めれば、糖が減って度数が上がり、辛口に寄る。水を加えて軽く仕上げることもできる。<strong>度数の幅は、造り手が目指した味の幅</strong>でもある。</p>
        <h3 class="sub-h tight">同じ銘柄でも、<span class="accent">度数は動く</span></h3>
        <p>遠野の nondo は、生酛や速醸の生のどぶろくを「10〜12%」と幅で表示している。ハッピー太郎醸造所の「オリエンタルホエイ」は、公式サイトでは5〜7%だが、2026年8月に確かめた瓶の裏ラベルは8%だった。小さな仕込みを重ねる酒なので、買うたびにラベルを見るのが確実だ。</p>
        <p>ラベルの数字そのものにも、少し幅がある。国税庁の通達では、清酒やその他の醸造酒は、±1度の範囲をまとめて一つの度数で表示できる。「13度」とあれば、12度以上14度未満ということもある。</p>
        <h3 class="sub-h tight">生のどぶろくは、<span class="accent">瓶の中でも</span>進む</h3>
        <p>火入れ（加熱）をしていない生のどぶろくは、瓶に詰めたあとも発酵が続くことがある。どぶろくの里、高知県三原村の商工会は、発酵につれて度数が上がり、辛みが強くなったり、コクが出たりすると説明している。買ったときの味で飲みたいなら、冷蔵庫に入れて早めに飲みきりたい。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="calorie">
{section_meta("04", "CALORIES / カロリーと糖質")}
      <div class="prose">
        <h2 class="sub-h">どぶろくのカロリーは、<span class="accent">度数だけでは決まらない</span>。</h2>
        <p>どぶろくのカロリーに、公的な数字は見つからなかった。手がかりになるのは、同じ濁った酒の「にごり酒」だ。月桂冠のにごり酒（10度台の清酒）は、<strong>100mlあたり101kcal</strong>と公表されている。ただし、どぶろくは銘柄ごとに甘さが大きく違うので、あくまで参考の数字だ。</p>
        <p>国の「日本食品標準成分表」には、清酒やビールはあっても、どぶろくの項目がない。日本酒の蔵などが造るどぶろくの商品ページもあたったが、比べるのに使えるカロリーの表示は見つからなかった。</p>
        <p>ネットでよく見る「100mlあたり102kcal、糖質3.6g」は、成分表の<strong>純米酒</strong>（100gあたり）の数字だ。どぶろくは米や麹がそのまま入っていて、糖が多く残るものもある。こして澄ませた日本酒の値を、そのまま当てはめることはできない。</p>
        <h3 class="sub-h tight">計算できるのは、<span class="accent">アルコールの分</span>だけ</h3>
        <p>度数がわかれば、アルコールから来るカロリーは計算できる。アルコールは1gあたり7kcal（成分表の換算係数）。コップ1杯、180mlを飲んだときの目安を出してみた。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>度数（180ml）</th><th>純アルコール量</th><th>アルコールの分だけのカロリー</th></tr></thead>
          <tbody>
{kcal_rows}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">saketto の計算。純アルコール量＝量（ml）×度数÷100×0.8（厚生労働省の計算式）、カロリー＝純アルコール量×7kcal。<strong>糖質など、ほかの分は入っていません。実際のカロリーはこれより高くなります。</strong></p>
      <div class="prose" style="margin-top:1.8rem">
        <p>糖質などの分は、どれくらいになるのか。さきほどのにごり酒で考えてみる。10度として計算すると、アルコールの分は100mlで約56kcal。残りの約45kcalは、おもに糖質などの分になる。同じ会社の上撰（15度台）は108kcalで、炭水化物は5.0g。にごり酒の9.5gの半分ほどだ（いずれも同社の推定値）。<strong>度数は5度ほど違うのに、カロリーはあまり変わらない</strong>。</p>
        <p>どぶろくも同じ考え方ができる。度数が低くて甘いものは、アルコールの分が少ないかわりに、糖の分が乗る。<strong>「度数が低いからカロリーも低い」とは限らない</strong>。</p>
        <h3 class="sub-h tight">甘さを知りたいときは、<span class="accent">日本酒度</span></h3>
        <p>糖質の数字がなくても、甘さの見当はつく。日本酒度は、プラスなら辛口寄り、マイナスが大きいほど甘口寄りという目安の数字だ。たとえば国盛の純米どぶろくは−30前後、武重本家酒造の「十二六 甘酸泡楽」は−100前後と、どちらも甘口に大きく振れている。甘さを控えたいなら、日本酒度の数字がプラスのものや、「辛口」と書かれたものを選ぶとよい。</p>
      </div>
    </section>
{divider()}
    <section class="section">
{section_meta("05", "HOW TO CHOOSE / 度数で選ぶ")}
      <div class="prose">
        <h2 class="sub-h">飲む場面から、<span class="accent">度数</span>を決める。</h2>
        <ul class="answer-list">
          <li><strong>はじめての一杯・軽く飲みたい日に</strong>　7度まで。同じ量なら、日本酒の半分ほどのアルコールで楽しめる。</li>
          <li><strong>食前に、デザートに</strong>　8〜12度。ホップや果物を使ったものも、この濃さにいくつもある。</li>
          <li><strong>食事と一緒に</strong>　13〜14度。日本酒と同じ感覚で料理に合わせられる。</li>
          <li><strong>寒い夜に、ゆっくり</strong>　15度以上。小さな器で。燗をすすめる蔵もある。</li>
        </ul>
        <p style="margin-top:1.4rem">強いと感じたら、氷を入れたり、炭酸水で割ったりしてもいい。12度のどぶろくを同じ量の炭酸水で割れば、6度ほどになる。割る割合や温め方は<a href="doburoku-nomikata.html">どぶろくの飲み方</a>に、いま通販で買えるものは<a href="doburoku-osusume.html">どぶろくのおすすめ12選</a>にまとめている。</p>
        <h3 class="sub-h tight">量の目安は、<span class="accent">純アルコール</span>で考える</h3>
        <p>厚生労働省の飲酒ガイドラインは、生活習慣病のリスクを高める量を、1日の純アルコールで男性40g以上、女性20g以上としている。14度のどぶろくなら、180mlで約20g。女性は、コップ1杯でこの量に届く。ただしガイドラインは、これが一人ひとりの許容量ではないこと、飲む量が少ないほどリスクは低くなるという報告もあることを、あわせて書いている。体質や体調に合わせて、少なめに楽しみたい。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("06", "FAQ / 度数についてのよくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">どぶろくは日本酒より強いですか。</h2>
        <p>多くは日本酒と同じか、少し軽めです。日本酒は15度前後が中心で、どぶろくは11〜14度に集まっています。ただし15度を超えるどぶろくもあるので、ラベルで確かめてください。</p>
        <h2 class="sub-h tight">度数がいちばん低いどぶろくは？</h2>
        <p>今回確かめた中では、でじま芳扇堂（長崎県）の<a href="../brand/dejima-hosendo-22.html">たすき Art label せとかハニー</a>の3度です。柑橘のせとかと蜂蜜を使っています。次が武重本家酒造（長野県）の「十二六 ライト」の4度、その次が6度で、「十二六 甘酸泡楽」「黒松仙醸 どぶろく」「鶯印のどぶろく」が並びます。</p>
        <h2 class="sub-h tight">度数がいちばん高いどぶろくは？</h2>
        <p>今回確かめた中では17度で、三輪酒造（岐阜県）の「白川郷 どぶろく仕込み」と、でじま芳扇堂（長崎県）の<a href="../brand/dejima-hosendo-11.html">芳扇 波 目黒米雄町</a>が並びます。どぶろくの多くが入る「その他の醸造酒」は、法律で20度未満と決まっています。</p>
        <h2 class="sub-h tight">アルコールの入っていないどぶろくはありますか。</h2>
        <p>どぶろくはお酒なので、アルコールが入っています。似た味でアルコールを避けたいときは、米麹の甘酒があります。アルコールは1%未満で、お酒ではありません。見た目の似た飲みものの違いは<a href="makkori-amazake.html">マッコリと甘酒の違い</a>でも説明しています。</p>
        <h2 class="sub-h tight">家に置いておくと、度数は上がりますか。</h2>
        <p>生のどぶろくは、瓶の中で発酵が続いて度数や味が変わることがあります。火入れしたものは変わりにくくなります。わざと常温に置いて発酵を進めるのはやめてください。瓶の中にガスがたまり、噴き出したり割れたりするおそれがあります。</p>
        <h2 class="sub-h tight">飲んだあと、どれくらいで運転できますか。</h2>
        <p>お酒が抜けるまでの時間は、量や体質、体調で大きく変わるので、「何時間たてば大丈夫」とは言えません。甘口で軽いどぶろくでも、飲んだら運転しないでください。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="nomikata.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">クラフトサケの飲み方・楽しみ方</div>
          </a>
          <a href="makkori-amazake.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">マッコリと甘酒の違い</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head(f"どぶろくの度数は何度？ {n}本を低い順に一覧、カロリーと日本酒との違い",
                     f"どぶろくのアルコール度数は3度から17度、多いのは11〜14度で日本酒よりやや軽め。公式の表示で確かめた{n}本を低い順に一覧にしました。度数別のカロリーの目安、甘さの見分け方、はじめての人の選び方も紹介します。",
                     "/guide/doburoku-dosuu.html", "article")
    html += masthead(article_masthead_label("doburoku-dosuu"), "A Field Guide")
    html += article_crumbs("doburoku-dosuu")
    html += hero(
        article_eyebrow("doburoku-dosuu"),
        'どぶろくは、<br><span class="accent">何度</span>？',
        f"3度から17度まで。多いのは11〜14度で、15度前後の日本酒より少し軽い。公式の表示で確かめた{n}本を低い順に並べ、カロリーの考え方と選び方もまとめた。")
    html += body
    html += footer()
    return html


# どぶろくの飲み方：造り手がすすめる飲み方（公式ページの原文で 2026-12-23 に確認。調査メモ nomikata_kura.md・nomikata_others.md）
#   (名前, 造り手, 県, 社内リンク, 公式URL, すすめる飲み方)
_DJ = "https://shop.djm-hosendo.co.jp/products/detail/"
_MG = "https://shop.mingura-sake.com/Form/Product/ProductDetail.aspx?shop=0&cat=001&pid="
NOMI_COLD = [
    ("國盛 純米どぶろく", "中埜酒造", "愛知県", "", "https://www.nakanoshuzou.jp/feature/doburoku/", "5〜10℃に冷やして、よく振ってから。大きめの氷でロックにも。炭酸水やサイダー割りも紹介"),
    ("黒松仙醸 どぶろく", "仙醸", "長野県", "", "https://shop-senjo.jp/SHOP/senjo057.html", "泡のある酒だが、よく冷やしてから軽く振って、と案内。常温と燗には「×」の印"),
    ("十二六 甘酸泡楽", "武重本家酒造", "長野県", "", "https://takeshige-honke.jp/doburoku/doburoku-products/", "飲む直前に冷蔵庫から出す。瓶は振らない。<a href=\"https://takeshige-honke.jp/doburoku-1/\" target=\"_blank\" rel=\"noopener\">牛乳やトマトジュースで割る</a>飲み方も紹介"),
    ("当主が仕込む 生どぶろく", "天領酒造", "岐阜県", "", "https://www.tenryou.co.jp/product/282", "十分に冷やして、そのままかロックで。発泡するので、加温は避ける"),
    ("どぶろく つぶつぶ", "みんなのさかぐら", "岩手県", "brand/mingura-0", _MG + "TSUBUTSUBU202604", "よく冷やして、デザート感覚で"),
    ("いちごヨーグル", "みんなのさかぐら", "岩手県", "brand/mingura-8", _MG + "ICHIGO202605", "微発泡だが、よく冷やし、開ける前に軽く上下に混ぜるよう案内。ワイングラスで香りを楽しむのも"),
    ("上代のどぶろく", "上代", "鳥取県", "", "https://kamidai.co.jp/pages/faq", "冷やして、もろみと上澄みを混ぜて。混ぜる前に、上澄みの味見も"),
    ("白川郷 どぶろく仕込み", "三輪酒造", "岐阜県", "", "https://miwashuzo.co.jp/item/doburoku/", "冷やしてか、常温で。ロックも。冷凍のものは、栓を開けてから流水か冷蔵庫で解かす（お湯は使わない）"),
    ("Sankeinishiki NAGANO", "Cultiva糸島醸造所", "福岡県", "brand/cultiva-0", "https://cultiva-sake.com/item/sankeinishiki-nagano-2025by/", "麹の割合が40%のものは、飲むときは常温で。ただし保管は冷蔵庫（4℃以下）。よく冷えた状態で、振らずに開ける"),
]
NOMI_WARM = [
    ("ハッピーどぶろく", "ハッピー太郎醸造所", "滋賀県", "brewery/happy-taro", "https://happytaro.jp/doburoku/lineup/happy/", "冷やしてもよいが、おすすめは燗。思い切って60℃くらいまで"),
    ("芳扇 桜雲", "でじま芳扇堂", "長崎県", "brand/dejima-hosendo-3", _DJ + "164", "冷酒か、40〜45度のぬるめの燗"),
    ("芳扇 波 ピンクラベル", "でじま芳扇堂", "長崎県", "brand/dejima-hosendo-12", _DJ + "168", "冷酒、ソーダ割り、48〜50度の燗"),
    ("芳扇 紫雲", "でじま芳扇堂", "長崎県", "brand/dejima-hosendo-1", _DJ + "28", "常温の15度から、42度ほどの燗まで"),
    ("三原村のどぶろく", "三原村商工会", "高知県", "", "https://www.kochi-shokokai.jp/mihara/doc/doburoku/howto.html", "まずは生のままで。舌にピリッとくるのが気になる人は、40℃くらいの燗に。好みで砂糖も"),
    ("純米大吟醸どぶろく", "にほんしゅ ほたる", "東京都", "", "http://sake-hotaru.com/doburoku/", "店では「冷や」で出し、ぬる燗もすすめる。味がまとまり、まろやかになる"),
]
NOMI_MIX = [
    ("うぶ仕込み", "新橋クラフトサケ醸造所ubu", "東京都", "brand/ubu-0", "https://shinbashi-sake-ubu.com/", "そのままのほか、ビールと1:1でレモンをひとしぼり。炭酸水と1:1で、氷とレモン"),
    ("うきうきホップ", "ハッピー太郎醸造所", "滋賀県", "brand/happy-taro-3", "https://happytaro.thebase.in/items/85440425", "トニックウォーターで割る"),
    ("芳扇 雷雲", "でじま芳扇堂", "長崎県", "brand/dejima-hosendo-4", _DJ + "138", "冷酒、ロック、ソーダ割り、燗のどれでも"),
    ("十二六 ライト", "武重本家酒造", "長野県", "", "https://takeshige-honke.jp/doburoku-2/", "炭酸水、牛乳、トマトジュース、ビールなどで割る"),
    ("天領 どぶろく", "天領酒造", "岐阜県", "", "https://www.tenryou.co.jp/product/29", "ビールで割る。米の甘みに、ビールの苦みと炭酸が重なる"),
    ("太郎右衛門", "中能登町のレシピ集", "石川県", "", "https://www.town.nakanoto.ishikawa.jp/material/files/group/4/resipi.pdf", "120mlに、おろし生姜8gとはちみつ15gを混ぜて、氷を入れる"),
]


def build_doburoku_nomikata():
    # 🔴 嘘ゼロ：2026-12-23 に一次資料で作成（調査メモ: ナレッジ/記事調査_20261223/nomikata_kura.md・nomikata_others.md・nomikata_konkyo.md）
    #   発泡する生は加温しない：天領酒造 https://www.tenryou.co.jp/product/282 ／一度開けて閉めてから混ぜる：武重・平和酒造(Makuake)・ぷくぷく醸造(PR TIMES 107087-2)
    #   燗の時間（清酒・一合徳利）：大関 https://www.ozeki.co.jp/join/kanzake/ ・白鶴 https://www.e-hakutsuru.com/blogs/column/atsukan-renzi （瓶のまま湯せんは「大変危険」も同ページ）
    #   突沸：NITE https://www.nite.go.jp/jiko/chuikanki/kyouzai/renji.html ／燗は酔いが早い：月桂冠 drink03・菊水 kanzake
    #   割合：仙醸 https://www.senjyo.co.jp/dobucol/ ・UBU 公式・中央会「にごり酒ミルク」https://japansake.or.jp/sake/enjoy-sake/how-to-drink-sake/ ・菊水 https://kikusui-tsushin.com/20191207-568-recipe/
    #   牛乳は酸で固まる：日本乳業協会 https://nyukyou.jp/dairyqa/2107_050_285/ ／直前の混和：酒税法43条10項・施行令50条13項、漬け込みは20度以上：国税庁 https://www.nta.go.jp/taxes/sake/qa/06/32.htm
    #   🔴 書かないこと：「必ずよく振る」「絶対に振らない」／「生は燗NG」「どぶろくは燗もOK」の一般化／燗の時間をどぶろくの公式の目安として／牛乳で必ず固まる／健康効果／煮ればアルコールが飛ぶ／
    #     木花ストロベリーショコラの熱燗・nondo の割り水燗・土浦のソーダ割り（いずれも原文未確認）／平和酒造のロック・ハッピー太郎のビール1:1（取扱店の文）／中能登の「2〜3倍に薄める」（甘酒の話）／舞桜（あら漉し）／どむろく（清酒）
    def _rows(items):
        out = ""
        for nm, maker, pref, link, url, how in items:
            kura = f'<a href="../{link}.html">{"蔵" if link.startswith("brewery") else "銘柄"}ページ</a>' if link else ""
            out += (f'            <tr><td class="nm">{nm}<span class="cmp-sub"><span class="mr">{maker}</span><span class="pf">{pref}</span></span></td>'
                    f'<td class="hw">{how}<span class="src"><a href="{url.replace("&", "&amp;")}" target="_blank" rel="noopener">公式</a>{kura}</span></td></tr>\n')
        return out

    n = len(NOMI_COLD) + len(NOMI_WARM) + len(NOMI_MIX)
    tables = ""
    for lab, desc, items in (("冷やして・常温で", "いちばん多いすすめ方。まずはここから", NOMI_COLD),
                             ("温めて", "燗をすすめたり、案内したりしているもの", NOMI_WARM),
                             ("割って", "割り方まで書いているもの", NOMI_MIX)):
        tables += f"""      <h3 class="ds-h">{lab}<span>{desc}</span></h3>
      <table class="ds">
        <thead><tr><th>銘柄</th><th>すすめている飲み方</th></tr></thead>
        <tbody>
{_rows(items)}        </tbody>
      </table>
"""

    def _mix(a, b, other=0):  # 12度のどぶろくを a:b で割ったときの度数
        return (12 * a + other * b) / (a + b)

    assert round(_mix(1, 1)) == 6 and round(_mix(8, 2)) == 10 and round(_mix(7, 3)) == 8 and _mix(1, 1, 5) == 8.5

    body = f"""
<style>
.ds {{ width:100%; max-width:820px; border-collapse:collapse; font-size:.9rem; margin:0 0 1.6rem; table-layout:fixed; }}
.ds th {{ font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; font-size:.72rem; letter-spacing:.06em; text-align:left; padding:.45rem .5rem; border-bottom:1px solid var(--line); color:var(--ink); }}
.ds td {{ padding:.7rem .5rem; border-bottom:1px solid var(--line-soft); vertical-align:top; line-height:1.7; }}
.ds th:nth-child(1) {{ width:36%; }}
.ds .nm {{ font-family:'Shippori Mincho',serif; color:var(--ink); }}
.ds .hw {{ color:var(--ink-soft); }}
.ds a {{ color:inherit; text-decoration:none; border-bottom:1px solid var(--line-soft); }}
.ds a:hover {{ color:var(--accent); }}
.ds .src {{ display:block; margin-top:.2rem; font-size:.78rem; }}
.ds .src a {{ color:var(--accent); margin-right:1.1em; white-space:nowrap; }}
.ds .mr {{ margin-right:.5em; }} .ds .pf {{ display:inline-block; white-space:nowrap; }}
.ds-h {{ font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.12rem; max-width:820px; margin:1.8rem 0 .5rem; }}
.ds-h span {{ display:block; font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:400; font-size:.82rem; color:var(--ink-mute); margin-top:.2rem; }}
@media (max-width:600px){{ .ds {{ font-size:.86rem; }} .ds th:nth-child(1) {{ width:40%; }} .ds td, .ds th {{ padding-left:.25rem; padding-right:.25rem; }} .section-meta__rule {{ flex-basis:100%; }} }}
</style>
  <div class="article">

    <section class="section">
{section_meta("01", "ANSWER / どぶろくの飲み方")}
      <div class="prose">
        <p class="lead">どぶろくは、まず<span class="accent">よく冷やして、そのまま</span>。味を知ってから、混ぜ方を変える、温める、割る、と広げていくのがいい。</p>
        <ul class="answer-list">
          <li><strong>はじめの一杯</strong>　冷蔵庫でよく冷やし（5〜10℃くらい）、小さめの器で。</li>
          <li><strong>混ぜる？</strong>　振らずに開けて、ガスを抜き、閉め直してからゆっくり逆さに。混ぜるととろりと濃く、上澄みだけならすっきり。</li>
          <li><strong>温める？</strong>　蔵が燗（かん。温めて飲むこと）をすすめているものだけ。40℃くらいのぬる燗から。</li>
          <li><strong>割る？</strong>　炭酸水、ビール、牛乳は、どぶろくと1:1から。割るのは飲む直前に。</li>
          <li><strong>つまみは？</strong>　揚げ物、甘辛い肉、チーズ、スパイスのきいた料理。</li>
        </ul>
        <p style="margin-top:1.4rem">ただし、同じどぶろくでも、蔵によってすすめ方は正反対のことがある。<strong>「燗がおすすめ」という蔵もあれば、「加温は避けて」という蔵もある</strong>。最後に従うのは、手元の瓶の表示だ。造り手ごとのすすめ方は、下の<a href="#list">一覧</a>にまとめた。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="mix">
{section_meta("02", "HOW TO MIX / 混ぜ方と上澄み")}
      <div class="prose">
        <h2 class="sub-h">振る前に、<span class="accent">発泡するか</span>を確かめる。</h2>
        <p>瓶を立てておくと、米や麹が底に沈み、上には澄んだ部分ができる。どぶろくは、これを混ぜて飲むことが多い。ただ、瓶の中でガスが生きているものを振ると、開けたときに噴き出す。</p>
        <p>「活性」「発泡」「開栓注意」「生」といった表示があれば、発泡するつもりで扱う。火入れ（加熱）をしたものでも、発泡することがある。<strong>もらいもので表示を見てもわからないときは、発泡するものとして開ければ安心だ</strong>。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th></th><th>発泡するもの</th><th>発泡しないもの</th></tr></thead>
          <tbody>
            <tr><td class="nm">開ける前</td><td data-label="発泡する">よく冷やして、立てておく。振らない</td><td data-label="発泡しない">冷やしておく</td></tr>
            <tr><td class="nm">混ぜ方</td><td data-label="発泡する">栓を少しずつ緩めてガスを抜き、閉め直してから、ゆっくり逆さにする</td><td data-label="発泡しない">瓶を傾けるか、振って混ぜる</td></tr>
            <tr><td class="nm">温める</td><td data-label="発泡する">蔵が燗をすすめているものだけ。先にガスを抜く</td><td data-label="発泡しない">蔵が燗をすすめているものを、ぬる燗から</td></tr>
          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">武重本家酒造・平和酒造・ぷくぷく醸造・天領酒造・中埜酒造などの公式の案内をもとに saketto がまとめたもの。</p>
      <div class="prose" style="margin-top:1.8rem">
        <p>例外もある。仙醸のどぶろくや、みんなのさかぐらの微発泡「いちごヨーグル」は、泡のある酒だが、軽く振る、上下に混ぜる、と案内している。<strong>瓶に手順が書いてあれば、それがいちばん確か</strong>だ。</p>
        <h3 class="sub-h tight">噴き出さない<span class="accent">開け方</span></h3>
        <ul class="answer-list">
          <li><strong>1．冷やす</strong>　冷蔵庫に立てて、よく冷やす。開けるのは流しの上で。ボウルとふきんがあると安心だ。</li>
          <li><strong>2．少しだけ緩める</strong>　泡が上がってきたら、すぐ閉める。落ち着くまで待つ。</li>
          <li><strong>3．繰り返す</strong>　泡が上がらなくなるまで、緩めては閉める。20分以上かかることもある。</li>
          <li><strong>4．混ぜる</strong>　栓を閉め、ゆっくり逆さにして戻す。もう一度、少しずつ開けて注ぐ。</li>
        </ul>
        <p style="margin-top:1.4rem">栓にガス抜きの穴が開いている瓶もある。逆さにするときは、穴を指でふさぐ。</p>
        <h3 class="sub-h tight">上澄みは、<span class="accent">混ぜる前の一口</span>で</h3>
        <p>一本で味の違いを楽しむなら、順番がある。</p>
        <ul class="answer-list">
          <li><strong>1．上澄みだけ</strong>　混ぜずに、少しだけ静かに注ぐ。さらりとして、すっきりした味。</li>
          <li><strong>2．混ぜて</strong>　底の米をなじませてから注ぐ。とろみが出て、米の甘みが前に出る。</li>
          <li><strong>3．好みの濃さで</strong>　二杯目からは、気に入った濃さで飲む。</li>
        </ul>
        <p style="margin-top:1.4rem">鳥取県の造り手、上代（かみだい）も、混ぜる前に上澄みをおちょこに少し取って味見することをすすめている。粒の舌ざわりが気になる人も、混ぜずに上澄みから飲むといい。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="warm">
{section_meta("03", "HOW TO WARM / 温め方と温度")}
      <div class="prose">
        <h2 class="sub-h">温めるなら、<span class="accent">40℃くらい</span>から。</h2>
        <p>燗をすすめる蔵の温度は、40℃くらいから60℃くらいまでと幅がある。はじめてなら低いほうから試して、好みで上げていく。瓶を開けるときは、必ず冷えた状態で。ガスを抜いてから器に移して温める。東京・神田の「にほんしゅ ほたる」は、自分の店のどぶろくについて、少し熱を加えると味がまとまり、まろやかになると書いている。</p>
        <h3 class="sub-h tight">湯せんの<span class="accent">手順</span></h3>
        <ul class="answer-list">
          <li><strong>1．器に移す</strong>　徳利や、耐熱のマグカップへ。瓶のまま湯につけない。温まるとふくらむので、口いっぱいまで入れない。</li>
          <li><strong>2．湯を沸かして、火を止める</strong>　火にかけたまま温めない。</li>
          <li><strong>3．酒の高さまで湯につける</strong>　一合（180ml）で、ぬる燗なら2分半、熱めなら3分ほどが目安。</li>
          <li><strong>4．混ぜて、温度を見る</strong>　箸などで底から混ぜる。40℃は、ぬるめのお風呂くらい。</li>
        </ul>
        <p style="margin-top:1.4rem">時間は、大関や白鶴が日本酒について示している目安だ。どぶろくの時間を公式に示した資料は見つからなかった。時間はあくまで目安にして、温度計か、器を触った感じで確かめる。</p>
        <h3 class="sub-h tight">電子レンジは、<span class="accent">短く、混ぜながら</span></h3>
        <p>レンジで温めるなら、レンジ対応の、口の広いカップに移して、先に混ぜておく。日本酒一合の目安は、500Wで1分以内（大関）。20秒ほどで一度取り出して混ぜ（菊水酒造）、足りなければ様子を見ながら短く足す。</p>
        <p>製品評価技術基盤機構（NITE）は、<strong>酒やとろみのあるものは、急に沸騰して飛び散りやすい</strong>と注意を呼びかけている。どぶろくは、その両方にあてはまる。熱くしすぎたときは、2分以上おいてから取り出す。</p>
        <h3 class="sub-h tight">温めないほうが<span class="accent">いいもの</span></h3>
        <p>天領酒造は、発泡する生どぶろくについて「常温放置や加温は避けてください」と書いている。温度が上がると発酵が進み、容器の中の圧力が高まるとも説明している。一方で高知県の三原村は、同じ生酒でも、舌にピリッとくるのが気になる人には40℃くらいの燗を案内している。<strong>生か火入れかだけでは決められないので、蔵が燗をすすめているかを見る</strong>。書いていなければ、冷やして飲むのが安心だ。</p>
        <p>もうひとつ、日本酒では、人肌くらいに温めると酔いが早めに回るとされている（月桂冠）。冷たいときより、ゆっくり飲む。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="wari">
{section_meta("04", "HOW TO SPLIT / 割り方と割合")}
      <div class="prose">
        <h2 class="sub-h">迷ったら、<span class="accent">1:1</span>。</h2>
        <p>1:1は、同じ量ずつということ。どぶろく60mlなら、炭酸水も60ml。造り手や酒造組合が公表している割合を並べた。濃いと感じたら、割り材を少しずつ足せばいい。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>割り材</th><th>割合</th><th>できあがり</th><th>出どころ</th></tr></thead>
          <tbody>
            <tr><td class="nm">炭酸水</td><td data-label="割合">どぶろく1：炭酸水1</td><td data-label="できあがり">12度なら約6度に</td><td data-label="出どころ">仙醸、新橋のubu。氷やレモンを添えて</td></tr>
            <tr><td class="nm">ビール</td><td data-label="割合">どぶろく1：ビール1</td><td data-label="できあがり">12度なら約8〜9度に</td><td data-label="出どころ">新橋のubu。レモンをひとしぼり</td></tr>
            <tr><td class="nm">牛乳</td><td data-label="割合">どぶろく1：牛乳1</td><td data-label="できあがり">12度なら約6度に</td><td data-label="出どころ">日本酒造組合中央会（にごり酒のレシピ）。氷を入れて</td></tr>
            <tr><td class="nm">飲むヨーグルト</td><td data-label="割合">どぶろく1：ヨーグルト1</td><td data-label="できあがり">12度なら約6度に</td><td data-label="出どころ">菊水酒造（にごり酒のレシピ）</td></tr>
            <tr><td class="nm">フルーツジュース</td><td data-label="割合">どぶろく7：ジュース3</td><td data-label="できあがり">12度なら約8度に</td><td data-label="出どころ">仙醸。グレープフルーツやパイナップルなど</td></tr>
            <tr><td class="nm">カルピスの原液</td><td data-label="割合">どぶろく8：原液2</td><td data-label="できあがり">12度なら約10度に</td><td data-label="出どころ">仙醸。氷を入れて</td></tr>
          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">できあがりの度数は saketto の計算（ビールは5度として）。仙醸のどぶろくは6度なので、同じ割合でもさらに軽くなります。にごり酒は、もろみ（米と麹を発酵させたもの）を粗くこした日本酒です。</p>
      <div class="prose" style="margin-top:1.8rem">
        <p>割合は書かれていないが、トニックウォーター（ハッピー太郎醸造所）、サイダー（中埜酒造）、トマトジュース（武重本家酒造）をすすめる造り手もいる。お湯割りと豆乳割りは、今回確かめた範囲では、どぶろくの造り手のすすめが見つからなかった。温かく飲みたいなら、燗をすすめている銘柄を選ぶのが確かだ。</p>
        <h3 class="sub-h tight">牛乳で割ると、<span class="accent">とろみ</span>が出ることがある</h3>
        <p>牛乳のたんぱく質には、酸性になると固まる性質がある（日本乳業協会）。どぶろくにも酸味があるので、混ぜるととろみや小さなかたまりが出ることがあると考えられる。よく冷やしたものどうしを飲む直前に混ぜて、早めに飲みきる。</p>
        <h3 class="sub-h tight">割るのは<span class="accent">飲む直前</span>。漬け込みはしない</h3>
        <p>自分で飲むために、飲む直前に割るのは、酒税法でも認められている。気をつけたいのは、<strong>どぶろくに果物を漬けて置いておくこと</strong>。家庭で梅酒のような漬け込みができるのは、アルコール分20度以上の酒に限られる（国税庁）。どぶろくは20度に届かないので、果物はグラスに注いでから入れる。くわしくは<a href="doburoku-jikasei.html">どぶろくを家で作ると違法？</a>へ。</p>
        <p>割ると飲みやすくなるが、入っているアルコールの量は減らない。何杯飲んだかではなく、使ったどぶろくの量で数える。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="list">
{section_meta("05", "LIST / 蔵と産地がすすめる飲み方")}
      <div class="prose">
        <h2 class="sub-h">蔵と産地がすすめる、<span class="accent">{n}の飲み方</span>。</h2>
        <p>造り手や産地が、公式ページで自分たちのどぶろくについて書いている飲み方だけを集めた。同じ「どぶろく」でも、これだけ違う。</p>
        <p>常温や燗をすすめる酒も、<strong>瓶を開けるときはよく冷やしておく</strong>。温度を上げるのは、器に注いでから。</p>
      </div>
{tables}      <p class="pick-imgnote">2026年12月23日に各公式ページで確認し、saketto が要約しました。売り切れや季節限定のものも含みます。「銘柄ページ」「蔵ページ」は saketto の紹介ページです。</p>
    </section>
{divider()}
    <section class="section" id="food">
{section_meta("06", "FOOD / 合うつまみと料理")}
      <div class="prose">
        <h2 class="sub-h">味の濃い料理が、<span class="accent">よく合う</span>。</h2>
        <p>造り手がすすめる料理を並べると、味のしっかりしたものが多い。かっこの中は、すすめている造り手だ。</p>
        <ul class="answer-list">
          <li><strong>揚げ物</strong>　鶏の唐揚げ、海老の天ぷら（天領酒造）。とんかつ（<a href="../brand/cultiva-1.html">Cultiva糸島醸造所</a>）。平和酒造は、揚げ物にソースのように合わせる楽しみ方を紹介している。</li>
          <li><strong>甘辛い肉</strong>　焼肉（ハッピー太郎醸造所、仙醸）、豚の生姜焼き（天領酒造）。</li>
          <li><strong>チーズ・生ハム</strong>　チーズ、シチュー（中埜酒造）。生ハム、ソーセージ（三輪酒造）。</li>
          <li><strong>スパイス</strong>　スパイスカレー（ハッピー太郎醸造所の<a href="../brand/happy-taro-7.html">オリエンタルホエイ</a>）、麻婆豆腐（<a href="../brand/cultiva-2.html">Cultiva糸島醸造所</a>）。</li>
          <li><strong>いつもの和食</strong>　おでん、蕎麦、魚料理（上代）。味噌田楽、漬け物、焼き魚（武重本家酒造）。</li>
          <li><strong>食後に</strong>　甘いどぶろくは、それだけでデザートになる。八朔を使ったどぶろくに、チョコレートやチーズケーキをすすめる蔵もある（ハッピー太郎醸造所）。</li>
        </ul>
        <p style="margin-top:1.4rem">買ってきたもので手軽に済ませるなら、唐揚げかクリームチーズあたりから試すのがおすすめだ。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="nokori">
{section_meta("07", "TIPS / 飲みにくいとき・余ったとき")}
      <div class="prose">
        <h2 class="sub-h">苦手だと思ったら、<span class="accent">上澄み、氷、割る</span>。</h2>
        <ul class="answer-list">
          <li><strong>どろっとして重い、粒が気になる</strong>　混ぜずに、上澄みを静かに注ぐ。大きめの氷を入れてロックにしても、すっきりする。</li>
          <li><strong>酸っぱい</strong>　はちみつやジュースで甘みを足す。</li>
          <li><strong>甘すぎる</strong>　炭酸水で割って、レモンをしぼる。</li>
          <li><strong>アルコールが強い</strong>　炭酸水か牛乳で割る。はじめから<a href="doburoku-dosuu.html">度数の低いどぶろく</a>を選ぶ手もある。</li>
        </ul>
        <h3 class="sub-h tight">余ったら、冷蔵庫へ。<span class="accent">料理</span>にも</h3>
        <p>飲み残しは、栓の裏についた米を取り、栓を閉めて冷蔵庫に立てておく。ガス抜きの穴がある栓は、穴が詰まっていないかも見る。開けたあとの日数は蔵によって違うが、上代は約1週間を目安に飲みきるようすすめている。</p>
        <p>それでも飲みきれないときは、料理に使える。石川県中能登町の公式ページには、味噌汁やキムチ鍋、豚のステーキに使っておいしくなった、というモニターの声が載っている。武重本家酒造は、寒天で固めてデザートにする食べ方を紹介している。加熱してもアルコールが残ることがあるので、お酒を飲めない人や子ども、運転する人には出さないでほしい。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("08", "FAQ / 飲み方についてのよくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">どぶろくは振ってから飲むのですか。</h2>
        <p>銘柄によります。「國盛 純米どぶろく」のように、よく振ってから、と案内するものもあります。発泡するものは、振ると噴き出すおそれがあるので、瓶に「振って」と書いていなければ、振らずに開けてください。ガスを抜き、栓を閉めてから、ゆっくり逆さにして混ぜます。</p>
        <h2 class="sub-h tight">どぶろくは熱燗にできますか。</h2>
        <p>蔵がすすめているものなら、できます。熱燗は50℃くらいのことで、でじま芳扇堂の「芳扇 波 ピンクラベル」は48〜50度、ハッピー太郎醸造所の「ハッピーどぶろく」は60℃くらいの燗をすすめています。天領酒造の生どぶろくのように、温めるのを避けるよう書いているものもあるので、先に瓶の表示や蔵の案内を確かめてください。</p>
        <h2 class="sub-h tight">白川郷のどぶろくは、どう飲むのがおすすめですか。</h2>
        <p>三輪酒造（岐阜県大垣市）の「白川郷」には何種類もあるので、まずラベルの名前を確かめてください。「純米にごり酒」は、もろみを網でこしたにごり酒（日本酒）で、10℃前後に冷やすか、ロックがすすめられています。こさずに造るどぶろくは「どぶろく仕込み」で、よく冷やしてか、常温で。冷凍で届いたものは、必ず栓を開けてから、流水か冷蔵庫で解かします。お湯は使いません。なお、白川村の<a href="doburoku-matsuri.html#shirakawago">「どぶろく祭」</a>でふるまわれるどぶろくは、これらとは別に神社が造るものです。</p>
        <h2 class="sub-h tight">どんなグラスで飲めばいいですか。</h2>
        <p>決まりはありません。みんなのさかぐらは、香りを楽しむならワイングラスもすすめています。上代は、お気に入りのお猪口で、と案内しています。器の選び方は<a href="nomikata.html">クラフトサケの飲み方・楽しみ方</a>にまとめています。</p>
        <h2 class="sub-h tight">米の粒は食べてもいいのですか。</h2>
        <p>はい。どぶろくは、もろみ（米と麹を発酵させたもの）をこさない酒なので、米や麹の粒が入っています。粒ごと味わうのがどぶろくらしさです。</p>
        <h2 class="sub-h tight">どれくらいの量を飲むのがいいですか。</h2>
        <p>度数は11〜14度が多く、日本酒より少し軽いくらいです。14度なら、180mlで純アルコールは約20g。厚生労働省は、生活習慣病のリスクを高める量を、1日に男性40g以上、女性20g以上としています。小さめの器で、水を飲みながらゆっくりどうぞ。銘柄ごとの度数は<a href="doburoku-dosuu.html">どぶろくの度数は何度？</a>で紹介しています。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="doburoku-osusume.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">どぶろくのおすすめ12選</div>
          </a>
          <a href="nomikata.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">クラフトサケの飲み方・楽しみ方</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("どぶろくの飲み方 混ぜ方・温め方・割る割合と、合うつまみ",
                     f"どぶろくは、まずよく冷やしてそのまま。噴き出さない開け方と混ぜ方、上澄みの楽しみ方、湯せんとレンジの温め方、炭酸水・ビール・牛乳で割る割合、合うつまみまで。造り手や産地が公式にすすめる{n}の飲み方の一覧つきです。",
                     "/guide/doburoku-nomikata.html", "article")
    html += masthead(article_masthead_label("doburoku-nomikata"), "A Field Guide")
    html += article_crumbs("doburoku-nomikata")
    html += hero(
        article_eyebrow("doburoku-nomikata"),
        'どぶろくの、<br><span class="accent">飲み方</span>。',
        f"まずはよく冷やして、そのまま。混ぜ方と上澄み、温め方、割る割合、合うつまみを、造り手や産地がすすめる{n}の飲み方とあわせてまとめた。")
    html += body
    html += footer()
    return html


# その他の醸造酒とは：公式に品目の表示がある実例（2026-12-23 に各公式ページで確認。調査メモ sonota_shouhin.md）
#   (種類, 商品, 造り手, 社内リンク, 公式URL, 公式の品目表示, 度数)
_LG = "https://lagoonbrew.official.ec/items/"
SONOTA_EX = [
    ("どぶろく", "黒松仙醸 どぶろく", "仙醸・長野県", "", "https://www.senjyo.co.jp/prd_post/doburoku_new/", "その他の醸造酒", "6度"),
    ("どぶろく", "十二六 ライト", "武重本家酒造・長野県", "", "https://takeshige-honke.jp/doburoku/doburoku-products/", "濁酒（その他の醸造酒）", "4度"),
    ("紹興酒", "紹興酒「塔牌」花彫〈陳五年〉", "中国産・宝酒造が販売", "", "https://www.takarashuzo.co.jp/tkr-shohin/cmn_p_detail.php?p_prodid=3636", "その他の醸造酒", "16度"),
    ("ホップを使った酒", "翔空 HOP SAKE ほっぺ", "LAGOON BREWERY・新潟県", "brand/lagoon-0", _LG + "88023337", "その他の醸造酒", "15度"),
    ("果実を使った酒", "翔空 酔いどれイチゴ2026 ドブロク", "LAGOON BREWERY・新潟県", "brand/lagoon-11", _LG + "78443967", "その他の醸造酒", "14度"),
    ("はちみつを使った酒", "空知蜜酒（ソラチミツザケ）", "haccoba・福島県", "brewery/haccoba", "https://haccoba.com/products/sorachihoney", "その他の醸造酒", "14度"),
    ("米麹だけの酒", "ITTEKI 十割麹酒 穂芳", "弥栄醸造・新潟県", "brand/iyasaka-1", "https://iyasaka-brewery.com/products/itteki%E4%B8%80%E6%93%B2-%E5%8D%81%E5%89%B2%E9%BA%B9%E9%85%92-%E7%A9%82%E8%8A%B3%E3%81%99%E3%81%84%E3%81%BB%E3%81%86", "その他の醸造酒", "15度"),
]


def build_sonota():
    # 🔴 嘘ゼロ：2026-12-23 に一次資料で作成（調査メモ: ナレッジ/記事調査_20261223/sonota_houritsu.md・sonota_shouhin.md）
    #   定義・分類・税率・最低製造数量：酒税法 第3条第3号〜第23号・第7条第2項・第23条、施行令 第8条 https://laws.e-gov.go.jp/law/328AC0000000006
    #   品目の一覧と定義の概要・税率一覧・課税数量：国税庁「酒のしおり」令和8年7月 p23・p32・p42 https://www.nta.go.jp/taxes/sake/shiori-gaikyo/shiori/2026/index.htm
    #   「どぶろくや中国の紹興酒の一部」「善醸酒・香雪酒は雑酒」：国税庁 酒類販売管理研修モデルテキスト（令和8年7月） https://www.nta.go.jp/taxes/sake/hambai/moderutekisuto/pdf/r08_07_07.pdf
    #   品目の表示・「濁酒」の例外表示・税率適用区分の表示が不要に：国税庁「酒類の表示に関する説明事項」 https://www.nta.go.jp/taxes/sake/qa/11/pdf/012.pdf
    #   のどごし〈生〉の表示：キリン 2020-04-30 リリース ／新ジャンルの品目変更：ビール酒造組合 2023-09-29 https://www.brewers.or.jp/pdf/20230929_newgenre.pdf
    #   需給調整の対象外：法令解釈通達 第10条第11号関係 https://www.nta.go.jp/law/tsutatsu/kihon/sake/2-08.htm
    #   🔴 書かないこと：紹興酒は「すべて」その他の醸造酒／果実入り＝必ずこの品目（仙醸のどぶといちごはリキュール）／ミードの商品名（公式の品目表示を確認できず）／
    #     協会がこの品目で定義している／「競合は古い」／LINNÉ 800 蕎麦が雑酒になる理由（公式に説明なし）
    def yen(per_kl, ml):  # 1kLあたりの税額 → その容量の税額
        return per_kl * ml / 1_000_000

    assert yen(100_000, 720) == 72 and round(yen(80_000, 720)) == 58 and round(yen(155_000, 720)) == 112
    assert round(yen(120_000, 720)) == 86
    assert round(6_000_000 / 720, -2) == 8300 and round(60_000_000 / 720, -2) == 83300

    ex = ""
    for kind, nm, maker, link, url, hin, abv in SONOTA_EX:
        inner = (f'<a href="../{link}.html">{"蔵" if link.startswith("brewery") else "銘柄"}ページ</a>' if link else "")
        ex += (f'            <tr><td class="nm">{kind}</td><td data-label="商品の例">{nm}<span class="cmp-sub">{maker}</span>'
               f'<span class="so-src"><a href="{url.replace("&", "&amp;")}" target="_blank" rel="noopener">公式</a>{inner}</span></td>'
               f'<td data-label="品目の表示">{hin}</td><td data-label="度数">{abv}</td></tr>\n')

    hin_rows = [
        ("清酒（日本酒）", "米・米麹・水などを発酵させて、<strong>こす</strong>", "純米酒、にごり酒"),
        ("果実酒", "<strong>果実</strong>を発酵させる", "ワイン"),
        ("ビール", "<strong>麦芽とホップ</strong>を主に使って発酵させる", "ビール"),
        ("発泡酒", "麦や<strong>ホップ</strong>などを使い、<strong>泡がある</strong>", "麦芽の少ないビール系飲料、泡のあるホップサケ"),
        ("その他の醸造酒", "米や麦、糖類などを発酵させたもので、<strong>上のどれにも入らない</strong>", "どぶろく、紹興酒、クラフトサケ"),
        ("リキュール", "<strong>できあがった酒に</strong>、果汁や糖類などを混ぜる", "梅酒、できあがったどぶろくに果汁を足したもの"),
        ("雑酒", "ほかの<strong>どの品目にも入らない</strong>", "赤酒（熊本）、紹興酒のうち、酒を原料に加えて造るもの（善醸酒など）"),
    ]
    hin_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="どう造る酒か">{b}</td><td data-label="代表的なもの">{c}</td></tr>\n'
                       for a, b, c in hin_rows)

    pair_rows = [
        ("泡があるか", "LAGOON BREWERY（新潟県）",
         f'<a href="../brand/lagoon-0.html">翔空 HOP SAKE ほっぺ</a><br>泡なし。米・米麹・ホップ', "その他の醸造酒",
         f'<a href="../brand/lagoon-7.html">翔空 微発泡の HOP SAKE ほっぺ</a><br>泡あり。米・米麹・ホップ', "発泡酒"),
        ("果汁をあとから足すか", "仙醸（長野県）",
         '<a href="https://www.senjyo.co.jp/prd_post/doburoku_new/" target="_blank" rel="noopener">黒松仙醸 どぶろく</a><br>果汁なし', "その他の醸造酒",
         '<a href="https://www.senjyo.co.jp/prd_post/dobutostrawberry/" target="_blank" rel="noopener">黒松仙醸 どぶといちご</a><br>できあがったどぶろくに、いちごピューレを足す', "リキュール"),
        ("ほかの素材を加えるか", "白鶴 SAKE CRAFT（兵庫県）",
         '<a href="../brand/hakutsuru-sakecraft-1.html">No.2</a><br>米と米麹だけ', "清酒",
         '<a href="../brand/hakutsuru-sakecraft-5.html">No.6</a><br>搾る前のもろみに、いちごを加える', "その他の醸造酒"),
    ]
    pair_html = "".join(
        f'            <tr><td class="nm">{k}<span class="cmp-sub">{m}</span></td><td data-label="1本目">{a}<span class="so-hin">{ah}</span></td>'
        f'<td data-label="2本目">{b}<span class="so-hin">{bh}</span></td></tr>\n' for k, m, a, ah, b, bh in pair_rows)

    qty = [("2022年度", "25万2,032"), ("2023年度", "13万4,721"), ("2024年度", "<strong>2,779</strong>")]
    qty_html = "".join(f"            <tr><td>{y}</td><td>{q}kL</td></tr>\n" for y, q in qty)

    tax_rows = [
        ("<strong>その他の醸造酒</strong>・日本酒・ワイン", "10万円", "72円"),
        ("リキュール（11度未満）", "10万円", "72円"),
        ("リキュール（12度）", "12万円", "約86円"),
        ("ビール・発泡酒", "15万5,000円", "約112円"),
    ]
    tax_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="1kLあたり">{b}</td><td data-label="720mlあたり">{c}</td></tr>\n' for a, b, c in tax_rows)

    body = f"""
<style>
.so-src {{ display:block; margin-top:.25rem; font-size:.78rem; }}
.so-src a {{ margin-right:1.1em; white-space:nowrap; }}
.cmp .so-src a, .cmp td a {{ color:var(--accent); text-decoration:none; }}
.so-hin {{ display:block; margin-top:.35rem; font-weight:700; color:var(--ink); }}
.so-qty {{ width:100%; max-width:420px; border-collapse:collapse; margin:0 0 1rem; font-size:.95rem; }}
.so-qty th {{ font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.74rem; letter-spacing:.06em; text-align:left; padding:.45rem .5rem; border-bottom:1px solid var(--line-soft); }}
.so-qty td {{ padding:.6rem .5rem; border-bottom:1px solid var(--line-soft); }}
.so-qty th:last-child, .so-qty td:last-child {{ text-align:right; }}
.pick-imgnote + .prose {{ margin-top:1.4rem; }}
@media (max-width:600px){{ .section-meta__rule {{ flex-basis:100%; }} .cmp--compare td .so-src, .cmp--compare td .cmp-sub, .cmp--compare td .so-hin {{ text-indent:0; }} }}
</style>
  <div class="article">

    <section class="section">
{section_meta("01", "ANSWER / その他の醸造酒とは")}
      <div class="prose">
        <p class="lead">「その他の醸造酒」は、酒税法で決められた<span class="accent">お酒の区分（品目）</span>のひとつ。米や麦などを発酵させて造る酒のうち、日本酒やワイン、ビールといった区分に入らないものが、ここに入る。</p>
        <ul class="answer-list">
          <li><strong>どんなお酒？</strong>　どぶろく、紹興酒、それにクラフトサケ（日本酒の造り方をもとに、ホップや果実などを加えた新しい酒）の多く。</li>
          <li><strong>どんな味？</strong>　種類によってまったく違う。どぶろくは米の甘みがあって、とろりと濃い。ホップを使ったものは、柑橘やハーブを思わせる香りがする。</li>
          <li><strong>日本酒とどう違う？</strong>　日本酒は、米・米麹（こめこうじ）・水を発酵させて「こした」酒。こさない酒や、ホップや果実を加えた酒は日本酒とは名乗れず、多くが「その他の醸造酒」になる。</li>
          <li><strong>リキュールとどう違う？</strong>　原料を発酵させて造るのが「その他の醸造酒」。できあがった酒に、果汁や砂糖などを混ぜるのが「リキュール」。</li>
          <li><strong>「その他」は格下なの？</strong>　品質の順位ではない。原料と造り方で分けたときの、区分の名前だ。</li>
          <li><strong>度数と税金は？</strong>　度数は20度未満と、法律で決まっている。税金は日本酒やワインと同じで、720mlあたり72円。</li>
        </ul>
        <p style="margin-top:1.4rem">ラベルの「品目」は、書くことが法律で義務づけられている表示だ。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="example">
{section_meta("02", "EXAMPLES / どんなお酒が入る？")}
      <div class="prose">
        <h2 class="sub-h">どぶろくから<span class="accent">紹興酒</span>まで。</h2>
        <p>造り手や販売元が、公式ページで品目を「その他の醸造酒」と示しているお酒を集めた。味も度数もばらばらで、共通しているのは「発酵させて造った」ことくらいだ。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>種類</th><th>商品の例</th><th>品目の表示</th><th>度数</th></tr></thead>
          <tbody>
{ex}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">2026年12月23日に各公式ページで確認。売り切れや季節限定のものも含みます。「銘柄ページ」「蔵ページ」は saketto の紹介ページです。</p>
      <div class="prose">
        <p>国税庁の研修用テキストも、この品目の例に「どぶろくや中国の紹興酒の一部」を挙げ、「近年では、米、米麹、水に果実等のフレーバーを加えた商品が増えてきています」と書いている。果実やホップを加えたこの新しい酒が、<a href="craftsake-towa.html">クラフトサケ</a>と呼ばれているものだ。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="compare">
{section_meta("03", "COMPARE / ほかの品目との違い")}
      <div class="prose">
        <h2 class="sub-h">日本酒、リキュール、発泡酒との<span class="accent">境目</span>。</h2>
        <p>酒税法は、お酒を17の品目に分けている。迷いやすいものだけを並べると、こうなる。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>品目</th><th>どう造る酒か</th><th>代表的なもの</th></tr></thead>
          <tbody>
{hin_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">酒税法 第3条と、国税庁の資料をもとに要点だけをまとめました。実際には、度数や原料の割合などの細かい条件があります。</p>
      <div class="prose">
        <p>どぶろくとよく似た「にごり酒」は、粗くこして白さを残した日本酒で、品目は清酒。まったくこさないのが、どぶろくだ。くわしくは<a href="doburoku.html">どぶろくとは</a>で説明している。</p>
        <h3 class="sub-h tight">同じ蔵の似た酒でも、<span class="accent">品目は変わる</span></h3>
        <p>境目がいちばんよくわかるのは、同じ蔵の2本を比べたときだ。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>分かれ目</th><th>1本目</th><th>2本目</th></tr></thead>
          <tbody>
{pair_html}          </tbody>
        </table>
      </div>
      <div class="prose">
        <p>「ほっぺ」の2本は、原材料の表示が同じだ。片方は瓶の中で発酵を続けさせて、泡を持たせている。<strong>麦を使っていなくても、ホップを使って泡があれば「発泡酒」になる</strong>。だから、原材料が同じでも品目が違う。</p>
        <p>仙醸と白鶴は、どちらもいちごを使うが、入れる時期が違う。白鶴は、もろみ（発酵の途中の、どろっとした状態）にいちごを加えてから搾るので「その他の醸造酒」。仙醸は、できあがったどぶろくにいちごのピューレを混ぜるので「リキュール」。<strong>果物入りのどぶろくがどちらの品目かは、ラベルを見ないとわからない</strong>。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="label">
{section_meta("04", "LABEL / ラベルの読み方")}
      <div class="prose">
        <h2 class="sub-h"><span class="accent">「濁酒」「（発泡性）」「①②」</span>の意味。</h2>
        <ul class="answer-list">
          <li><strong>濁酒</strong>　米・米麹・水を発酵させて、こさずに仕上げた「その他の醸造酒」は、品目を「濁酒」と書いてもよいことになっている。どぶろくのラベルにこの2文字があれば、同じ区分のお酒だ。</li>
          <li><strong>（発泡性）</strong>　泡のある、11度未満のお酒に付く表示。「炭酸ガス入り」などと書かれることもある。開けるときに噴き出すことがあるので、よく冷やして、振らずに。</li>
          <li><strong>①や②の数字</strong>　税率の区分を示す番号。2026年10月に税率がそろい、発泡酒や発泡性の酒には、この番号を書かなくてよくなった。前からの商品には、しばらく残ることがある。</li>
        </ul>
        <p style="margin-top:1.4rem">品目だけでは、味も中身もわからない。<strong>何が入っているかは「原材料名」、強さは「アルコール分」を見る</strong>。甘いか辛いかは、裏ラベルの説明や造り手のページで確かめるといい。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="tax">
{section_meta("05", "TAX / 税率")}
      <div class="prose">
        <h2 class="sub-h">税金は、日本酒やワインと<span class="accent">同じ</span>。</h2>
        <p>その他の醸造酒の酒税は、1キロリットルあたり10万円。720mlの瓶なら72円、500mlなら50円だ。2026年10月からの税率を、ほかのお酒と並べてみる。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>お酒</th><th>1kLあたり</th><th>720mlあたり</th></tr></thead>
          <tbody>
{tax_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">酒税法 第23条と租税特別措置法 第87条の2（国税庁「酒のしおり」令和8年7月）をもとに、saketto が計算しました。消費税は含みません。小さな造り手には軽減の制度があり、実際の税額はこれより低いことがあります。</p>
      <div class="prose">
        <p>泡のあるどぶろくなど、10度未満で発泡性の酒は、2026年9月まで1キロリットルあたり8万円（720mlで約58円）と、少し軽かった。10月からは、泡のない酒と同じ10万円になっている。ただし、ホップを使った泡のある酒は「発泡酒」なので、ビールと同じ税率になる。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="beer">
{section_meta("06", "HISTORY / 「第三のビール」との関係")}
      <div class="prose">
        <h2 class="sub-h">以前は、<span class="accent">第三のビール</span>にも書かれていた。</h2>
        <p>「その他の醸造酒」と聞いて、缶のビール系飲料を思い出す人もいるだろう。たとえばキリンの「のどごし〈生〉」は、2020年のリニューアルの発表で、酒税法上の区分を「その他の醸造酒（発泡性）①」と書いていた。同じ第三のビールでも、「リキュール（発泡性）」と書かれたものもあった。</p>
        <p>それが変わったのは2023年10月だ。法律の改正で、ホップを使った泡のある酒は「発泡酒」に入ることになり、第三のビール（新ジャンル）はまとめてそちらへ移った。ビール酒造組合によると、缶の表示は2027年9月末の出荷分までに順次切り替わる。</p>
        <p>その変化は、酒税がかかった量の統計にはっきり出ている。</p>
        <table class="so-qty">
          <thead><tr><th>年度</th><th>その他の醸造酒などの量</th></tr></thead>
          <tbody>
{qty_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">国税庁「酒のしおり」（令和8年7月）の「課税数量」（国税局分）。粉末酒と雑酒を含みます。年度は4月から翌年3月まで。</p>
      <div class="prose">
        <p>2022年度に約25万キロリットルあった量は、2024年度には約2,800キロリットルになった。<strong>大量に造られていた第三のビールが、発泡酒へ移ったためだ</strong>。この減り方は、どぶろくやクラフトサケの売れ行きを表すものではない。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="license">
{section_meta("07", "LICENSE / 製造免許")}
      <div class="prose">
        <h2 class="sub-h">小さな蔵が選ぶ、<span class="accent">始めやすい免許</span>。</h2>
        <p>お酒の製造免許は、品目ごとに取る。国内向けの日本酒を造る免許は、新しくはほとんど認められていない。その他の醸造酒なら、条件を満たせば新しく取ることができる。</p>
        <p>1年に造らなければならない量も違う。日本酒は60キロリットル（720mlで約8万3,000本）、その他の醸造酒は6キロリットル（約8,300本）。10分の1でよい。<a href="doburoku-tokku.html">どぶろく特区</a>で農家民宿などを営む農家なら、この6キロリットルの条件もない。</p>
        <p>近年、街なかや駅の中に小さな醸造所が増えている背景には、この免許がある。くわしくは<a href="new-breweries.html">いま生まれている、新しい蔵</a>で紹介している。なお、免許がないまま家庭で造ることは、自分で飲む分でも<a href="doburoku-jikasei.html">法律で禁じられている</a>。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("08", "FAQ / その他の醸造酒についてのよくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">その他の醸造酒は、体に悪いのですか。</h2>
        <p>品目は原料と造り方による分け方で、体への影響や品質を表すものではありません。気をつけることは、ほかのお酒と同じく飲む量です。度数は、この記事で挙げた商品だけでも4度から16度まで幅があるので、ラベルのアルコール分を見て調整してください。</p>
        <h2 class="sub-h tight">ビールも醸造酒なのに、なぜ品目が違うのですか。</h2>
        <p>ビールは、麦芽やホップを使う酒として、法律に専用の品目があるからです。一般にいう「醸造酒」は、日本酒、ワイン、ビールなど、発酵させて造る酒全体を指します。そこから専用の品目がある酒を除いた残りの多くが、「その他の醸造酒」です。</p>
        <h2 class="sub-h tight">マッコリは、その他の醸造酒ですか。</h2>
        <p>品目が「リキュール」のものが多く、「その他の醸造酒」のものもあります。発酵させたあとに甘味料などを加えると、リキュールになることがあるためです。くわしくは<a href="makkori-amazake.html">マッコリと甘酒の違い</a>にまとめています。</p>
        <h2 class="sub-h tight">はじめて飲むなら、どれがいいですか。</h2>
        <p>米の甘みを味わいたいならどぶろく、ビールやワインが好きなら、ホップや果実を使ったクラフトサケから試すのがおすすめです。<a href="osusume.html">クラフトサケのおすすめ12選</a>と<a href="doburoku-osusume.html">どぶろくのおすすめ12選</a>で、買いやすいものを紹介しています。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="makkori-amazake.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">マッコリと甘酒の違い</div>
          </a>
          <a href="doburoku-tokku.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">どぶろく特区とは</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("その他の醸造酒とは？ どんなお酒か、日本酒・リキュールとの違いと税率",
                     "「その他の醸造酒」は、どぶろくや紹興酒、クラフトサケなどが入る、酒税法のお酒の区分（品目）です。公式の表示で確かめた商品の例、日本酒・リキュール・発泡酒との境目、「濁酒」「（発泡性）」の意味、2026年10月からの税率まで、表でまとめました。",
                     "/guide/sonota-no-jozoshu.html", "article")
    html += masthead(article_masthead_label("sonota-no-jozoshu"), "A Field Guide")
    html += article_crumbs("sonota-no-jozoshu")
    html += hero(
        article_eyebrow("sonota-no-jozoshu"),
        '<span class="accent">その他の醸造酒</span><br>とは。',
        "米や麦などを発酵させた酒のうち、日本酒にもワインにもビールにも当てはまらないもの。どぶろくや紹興酒、クラフトサケの多くが、ここに入る。日本酒やリキュールとの違いと、税率もまとめた。")
    html += body
    html += footer()
    return html


# クラフトサケウィーク：協会の会員の蔵が出た日（2026-12-23 に公式の日別ページで確認。調査メモ craftsakeweek.md）
#   (日, テーマ, 蔵のslug, 蔵, 都道府県, 酒) … 酒の名前は公式の表記。リンクは蔵の名前だけに付ける（酒の一部だけに付くと下線がばらつくため）
CSW_2026 = [
    ("4月20日（月）", "継承と革新、SAKEムーブメントの日", "lagoon", "LAGOON BREWERY", "新潟県",
     "翔空 HOP SAKE ほっぺ 生！、翔空 森のSAKE クロモジ 生！、SAKEマルゲリータ one week"),
    ("4月20日（月）", "継承と革新、SAKEムーブメントの日", "librom", "LIBROM", "福岡県",
     'あまおうのおさけ、Mint、FREROM'),
    ("4月20日（月）", "継承と革新、SAKEムーブメントの日", "pukupuku", "ぷくぷく醸造", "福島県",
     "#hanamoto Fresh Karahanaso ver. -生酒-、ぷくぷくホップ SuSuSu -生酒-、#tropicália Hazy Hopped Sake -生酒-"),
    ("4月24日（金）", "今どきスタンダード、フレッシュ＆ジューシーの日", "ine-to-agave", "稲とアガベ", "秋田県",
     '交酒 花風、火折、寵深花風'),
    ("4月24日（金）", "今どきスタンダード、フレッシュ＆ジューシーの日", "haccoba", "haccoba", "福島県",
     "zairai [森 forest] feat. あばれる君、haccoba LAB＿×虫秘茶/ SECRET SPRING -Barrel Aged-、haccoba LAB＿×SMITH TEAMAKER"),
]


def build_csw():
    # 🔴 嘘ゼロ：2026-12-23 に公式ページで作成（調査メモ: ナレッジ/記事調査_20261223/craftsakeweek.md）
    #   何のイベントか・歴史：https://craftsakeweek.com/about/ ・ /archives/ ／主催と2026年の概要：https://www.roppongihills.com/events/2026/04/0560.html
    #   コイン・グラス・雨・子ども連れ：https://craftsakeweek.com/faq/ ・ /how-to-join/ ／累計125万人（2025年まで）：https://craftsakeweek.com/8106/
    #   蔵が出た日：https://craftsakeweek.com/csw-2026/sake-lineup/day04/ ・ /day08/ 、csw-2025 day04、csw-2024 day01・day10、csw-2023 day08
    #   協会の定義：https://craftsakebreweries.com/ ／猩猩宴：https://event.stables.jp/shoujouen-2026/ ・ https://www.atpress.ne.jp/news/8652302
    #   🔴 書かないこと：2027年の日付（公式に発表なし。公式トップのソースに 2027-04-17 があるが画面には出ない設定値）／「クラフトサケは出ない」／
    #     「公式の定義では」／2026年までの累計人数の足し算／金沢での開催／猩猩宴2026の来場者数／猩猩宴は毎年12月
    BASE = "https://craftsakeweek.com/"
    rows = "".join(
        f'            <tr><td class="nm"><a href="../brewery/{slug}.html">{kura}</a><span class="cmp-sub">{pref}</span></td><td data-label="出た日">{day}<span class="cmp-sub">{theme}</span></td>'
        f'<td data-label="出した酒">{sake}</td></tr>\n' for day, theme, slug, kura, pref, sake in CSW_2026)

    def k(slug, name):
        return f'<a href="../brewery/{slug}.html">{name}</a>'

    past = [
        ("2023年", "100蔵", "1蔵", k("lagoon", "LAGOON BREWERY")),
        ("2024年", "120蔵", "2蔵", k("lagoon", "LAGOON BREWERY") + "、" + k("haccoba", "haccoba")),
        ("2025年", "120蔵", "3蔵", k("haccoba", "haccoba") + "、" + k("ine-to-agave", "稲とアガベ") + "、" + k("librom", "LIBROM")),
        ("2026年", "130蔵", "5蔵", "上の表の5蔵"),
    ]
    past_html = "".join(f'            <tr><td class="nm">{y}</td><td data-label="全体">{a}</td><td data-label="協会の蔵">{n}</td><td data-label="蔵の名前">{w}</td></tr>\n'
                        for y, a, n, w in past)
    assert len({s for _, _, s, _, _, _ in CSW_2026}) == 5

    comp = [
        ("飲めるお酒", "日本酒が中心。クラフトサケは一部", "クラフトサケが中心。蜂蜜酒なども"),
        ("日程", "4月17日〜29日の13日間", "12月5日・6日の2日間"),
        ("場所", "六本木ヒルズアリーナ", "ニュウマン高輪の MIMURE 前広場"),
        ("規模", "130の酒蔵と20の飲食店", "20の造り手"),
        ("入場料", "無料", "無料"),
        ("飲み方", "酒器とコイン14枚のセットが4,800円。1杯はコイン3〜20枚", "チケット1枚660円、5枚3,000円、10枚6,000円。1杯1枚が基本"),
        ("酒器", "その年の専用のものだけ", "持ち込み自由"),
        ("主催", "JAPAN CRAFT SAKE COMPANY", "STABLES"),
    ]
    comp_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="ウィーク">{b}</td><td data-label="猩猩宴">{c}</td></tr>\n' for a, b, c in comp)

    body = f"""
<style>
.cmp td a {{ color:var(--accent); text-decoration:none; }}
.pick-imgnote + .prose {{ margin-top:1.4rem; }}
@media (max-width:600px){{ .section-meta__label, .section-meta__rule {{ flex-basis:100%; }} .cmp--compare td .cmp-sub {{ text-indent:0; }} }}
</style>
  <div class="article">

    <section class="section">
{section_meta("01", "ANSWER / クラフトサケウィークとは")}
      <div class="prose">
        <p class="lead">CRAFT SAKE WEEK（クラフトサケウィーク）は、全国の酒蔵が日替わりで集まる、<span class="accent">日本酒が中心のイベント</span>。2016年に始まり、近年は毎年4月に東京の六本木ヒルズアリーナで開かれている。</p>
        <ul class="answer-list">
          <li><strong>誰が開いている？</strong>　元サッカー日本代表の中田英寿さんが代表を務める、JAPAN CRAFT SAKE COMPANY。</li>
          <li><strong>次はいつ？</strong>　2027年の開催は、まだ発表されていない（2026年12月23日時点）。前回は2026年4月17日から29日まで。ここ3年は、2月下旬に<a href="#next">開催が発表されている</a>。</li>
          <li><strong>いくらかかる？</strong>　入場は無料。日本酒を飲むには、グラスとコインのセットを買う。2026年は4,800円で、飲めるのは3〜4杯が目安だった。</li>
          <li><strong>「クラフトサケ」のイベント？</strong>　名前は似ているが、中心は日本酒。ホップや果実を加えた新しい酒「クラフトサケ」も、一部で飲める。2026年は130蔵のうち、クラフトサケの業界団体に入っている蔵が5つ出た。</li>
          <li><strong>クラフトサケをたくさん飲み比べたいなら？</strong>　「猩猩宴（しょうじょうえん）」という別の催しがある。直近は2026年12月に東京・高輪で開かれた。</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section" id="next">
{section_meta("02", "NEXT / 2027年の開催は？")}
      <div class="prose">
        <h2 class="sub-h">ここ3年は、<span class="accent">2月下旬</span>に開催が発表されている。</h2>
        <p>2027年の日程は、2026年12月23日の時点で、公式サイトにも六本木ヒルズのイベント一覧にも出ていない。日付を載せている情報サイトもあるが、公式の発表は確認できなかった。</p>
        <p>手がかりになるのは、これまでの流れだ。</p>
        <ul class="answer-list">
          <li><strong>開催の発表</strong>　2024年は2月27日、2025年と2026年は2月26日。それより早い年もあり、2023年の回は前の年の9月に発表された。</li>
          <li><strong>前売りの開始</strong>　2024年は3月12日。2025年と2026年は、開催の発表と同じ日だった。</li>
          <li><strong>開催の時期</strong>　2023年から2026年までは、4年続けて4月。17日から21日の間に始まり、29日か30日に終わっている。</li>
          <li><strong>場所</strong>　2023年からは毎年、六本木ヒルズアリーナ。</li>
        </ul>
        <p style="margin-top:1.4rem">2027年も同じとは限らない。日程は<a href="{BASE}" target="_blank" rel="noopener">公式サイト</a>か、公式のSNSで確かめてほしい。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="how">
{section_meta("03", "PRICE / 料金とコインの使い方")}
      <div class="prose">
        <h2 class="sub-h">2026年は、グラスを買って<span class="accent">コインで飲む</span>しくみ。</h2>
        <p>会場では、先に専用のコインを買い、お酒や料理と引き換える。コインは、現金のほかクレジットカードや電子マネーでも買えた。以下は、すべて2026年の内容だ。</p>
        <ul class="answer-list">
          <li><strong>最初に買うもの</strong>　「スターターセット」4,800円。専用のグラスと、コイン14枚が入っている。グラスは1人に1つ必要で、自分のおちょこは使えない。</li>
          <li><strong>1杯の量と値段</strong>　約60mlで、コイン3〜20枚。買い足すときの値段で計算すると、1枚は160〜170円ほどなので、1杯はおよそ500円から3,300円になる。</li>
          <li><strong>セットで飲める量</strong>　公式の目安は、14枚で平均3〜4杯。合わせて180〜240mlで、日本酒1合から1合半弱にあたる。</li>
          <li><strong>買い足すコイン</strong>　12枚2,000円、25枚4,100円、45枚7,300円、100枚16,000円。</li>
          <li><strong>料理</strong>　25枚で3〜4品が目安。料理やお茶だけなら、スターターセットは要らず、コインだけ買えばいい。</li>
          <li><strong>時間</strong>　平日は15時から22時、土日祝は12時から21時。注文は、どちらも終わりの30分前まで。</li>
        </ul>
        <p style="margin-top:1.4rem">お酒を3〜4杯に、料理も3〜4品なら、スターターセットとコイン25枚で8,900円。これが1人分のひとつの目安になる。</p>
        <p>同じ年の会期中なら、グラスも残ったコインも、別の日にまた使える。ただし、<strong>翌年には使えない</strong>。余ったコインの換金もできないので、少なめに買って、足りなければ足すのがよさそうだ。</p>
        <p>前売りは、2月26日にネットのチケット販売サービス「PassMarket」で始まった。行く日を決めなくても買えた。会場でも買えたが、売り切れることも並ぶこともあるため、公式は前売りをすすめていた。</p>
      </div>
      <p class="pick-imgnote">出典：<a href="{BASE}how-to-join/" target="_blank" rel="noopener">公式の参加方法</a>、<a href="{BASE}faq/" target="_blank" rel="noopener">公式のよくある質問</a>、<a href="https://www.roppongihills.com/events/2026/04/0560.html" target="_blank" rel="noopener">六本木ヒルズ公式</a>（2026年12月23日に確認）。1枚と1杯の金額、8,900円は saketto の計算です。セットの値段は2024年が3,900円、2025年が4,200円で、年によって変わります。</p>
    </section>
{divider()}
    <section class="section" id="difference">
{section_meta("04", "DIFFERENCE / 「クラフトサケ」との違い")}
      <div class="prose">
        <h2 class="sub-h">同じ言葉でも、<span class="accent">指しているもの</span>が違う。</h2>
        <p>ややこしいのは名前だ。「クラフトサケ」という言葉は、いま2つの場面で使われている。</p>
        <ul class="answer-list">
          <li><strong>イベント名の「CRAFT SAKE」</strong>　公式サイトは、このイベントを「世界に向けて日本酒の魅力や文化を発信するプロジェクト」と紹介している。並ぶのも、ほとんどが日本酒。</li>
          <li><strong>お酒のジャンルの「クラフトサケ」</strong>　日本酒の造り方をもとに、ホップや果実などを加えたり、発酵させたあと、こさずに白くにごったまま仕上げたりした酒。造り手の団体「クラフトサケブリュワリー協会」が2022年から広めている呼び名で、法律では日本酒（清酒）に入らない。</li>
        </ul>
        <p style="margin-top:1.4rem">イベントの公式サイトも、2026年4月20日の紹介では「歴史ある酒蔵と、新しい挑戦をするクラフトサケがともに集まります」と、この2つを書き分けている。</p>
        <p>saketto が集めているのは、ジャンルのほうの「クラフトサケ」だ。くわしくは<a href="craftsake-towa.html">クラフトサケとは</a>で説明している。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="breweries">
{section_meta("05", "BREWERIES / クラフトサケの蔵が出た日")}
      <div class="prose">
        <h2 class="sub-h">2026年は、<span class="accent">2日間に5蔵</span>。</h2>
        <p>CRAFT SAKE WEEK では、毎日10蔵ずつ、その日のテーマに合わせて蔵が入れ替わる。クラフトサケの蔵が出るのは、そのうちの限られた日だけだ。2027年に出る蔵はまだわからないので、参考に、<strong>2026年に出た協会の会員の蔵</strong>を挙げておく。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>蔵</th><th>出た日とテーマ</th><th>出した酒</th></tr></thead>
          <tbody>
{rows}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：公式サイトの<a href="{BASE}csw-2026/sake-lineup/day04/" target="_blank" rel="noopener">4月20日</a>と<a href="{BASE}csw-2026/sake-lineup/day08/" target="_blank" rel="noopener">4月24日</a>のページ（2026年12月23日に確認）。蔵の名前から saketto の紹介ページへ進めます。</p>
      <div class="prose">
        <p>協会の会員の蔵は、2023年から毎年出ている。1蔵から少しずつ増えて、2026年は5蔵になった。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>年</th><th>全体</th><th>協会の蔵</th><th>蔵の名前</th></tr></thead>
          <tbody>
{past_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">公式サイトの日別ページをもとに、saketto が数えました。協会に入っていない蔵が、どぶろくなどを出すこともあります。</p>
    </section>
{divider()}
    <section class="section" id="shojoen">
{section_meta("06", "SHOJOEN / クラフトサケの祭典")}
      <div class="prose">
        <h2 class="sub-h">飲み比べるなら、<span class="accent">猩猩宴</span>。</h2>
        <p>クラフトサケを目当てにするなら、知っておきたいのが「猩猩宴（しょうじょうえん）」だ。クラフトサケブリュワリー協会が中心になって2022年に秋田県男鹿市で始めた祭典で、その後は横浜や高輪でも開かれている。名前は、海に住む酒好きの妖精「猩猩」からきている。</p>
        <p>2026年の2つのイベントを比べると、次のとおり。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>項目</th><th>CRAFT SAKE WEEK</th><th>猩猩宴</th></tr></thead>
          <tbody>
{comp_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">出典：CRAFT SAKE WEEK は公式サイトと六本木ヒルズ公式。猩猩宴は<a href="https://event.stables.jp/shoujouen-2026/" target="_blank" rel="noopener">公式サイト</a>と<a href="https://www.atpress.ne.jp/news/8652302" target="_blank" rel="noopener">主催者の発表</a>（2026年12月23日に確認）。</p>
      <div class="prose">
        <p>2026年の猩猩宴には、稲とアガベや haccoba、LIBROM のほか、ハッピー太郎醸造所、木花之醸造所、平六醸造なども参加した。2日目には、クラフトサケの賞の決勝も近くで開かれた。結果は<a href="craftsake-award.html">クラフトサケアワード2026の結果</a>にまとめた。</p>
        <p>猩猩宴は、開かれる時期も場所も年によって違う。2027年の予定は、こちらもまだ発表されていない。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("07", "FAQ / よくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">お酒を飲まない人も楽しめますか。</h2>
        <p>2026年は、飲まない人も入場できました。会場では水や日本茶も売っていて、コインだけを買えば、レストランの料理も食べられました。</p>
        <h2 class="sub-h tight">飲み物や食べ物を持ち込めますか。</h2>
        <p>ペットボトルの飲み物も含めて、持ち込みは遠慮するよう案内されていました。水は会場で買えました。</p>
        <h2 class="sub-h tight">雨の日も開催されますか。</h2>
        <p>会場は屋根のある屋外で、2026年は雨でも開催すると案内されていました。ただし、荒れた天気で安全が確認できないときは中止、とされていました。小雨なら屋根でしのげますが、雨や風が強いと、安全のために屋根が開くこともあるそうです。</p>
        <h2 class="sub-h tight">混みますか。席の予約はできますか。</h2>
        <p>曜日や時間帯によって、席の確保に時間がかかることがある、と案内されていました。混雑の様子は、公式のSNSで知らせていました。席の予約については、2026年の公式ページでは「調整中」のままでした。</p>
        <h2 class="sub-h tight">子どもを連れて行けますか。</h2>
        <p>2026年は、子ども連れでも入場できました。ベビーカーや車いすの人には、混みやすいアリーナではなく、専用のスペースを使うようすすめていました。お酒を飲めるのは20歳からです。</p>
        <h2 class="sub-h tight">気に入ったお酒を会場で買えますか。</h2>
        <p>2026年は、会場でのボトルの販売はありませんでした。公式は、一部のお酒を通販の「Sakenomy Shop」で売ると案内していました。クラフトサケの買い方は、<a href="doko-de-kaeru.html">クラフトサケはどこで買える？</a>で紹介しています。</p>
        <h2 class="sub-h tight">イベントのない時期に、クラフトサケを飲める場所はありますか。</h2>
        <p>あります。東京なら、浅草、日本橋兜町、東京駅の改札内、新橋、内神田に、造った酒をその場で飲める醸造所があります。営業時間や予約の要・不要は<a href="nomeru-kura.html">飲める醸造所</a>で確かめてください。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="osusume.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">クラフトサケのおすすめ12選</div>
          </a>
          <a href="doko-de-kaeru.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">クラフトサケはどこで買える？</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("クラフトサケウィーク（CRAFT SAKE WEEK）とは？ 料金・日程とクラフトサケとの違い",
                     "CRAFT SAKE WEEK は、六本木ヒルズで4月に開かれている、日本酒が中心のイベントです。グラスとコインの料金、何杯飲めるか、2027年の発表状況、名前の似た「クラフトサケ」との違い、クラフトサケの蔵が出た日、専門の祭典「猩猩宴」まで、公式情報でまとめました。",
                     "/guide/craft-sake-week.html", "article")
    html += masthead(article_masthead_label("craft-sake-week"), "A Field Guide")
    html += article_crumbs("craft-sake-week")
    html += hero(
        article_eyebrow("craft-sake-week"),
        'クラフトサケ<br><span class="accent">ウィーク</span>とは。',
        "六本木ヒルズに全国の酒蔵が集まる、日本酒が中心の春のイベント。入場は無料で、2026年は4,800円のセットで3〜4杯飲めた。2027年の日程は、まだ発表されていない（2026年12月23日時点）。")
    html += body
    html += footer()
    return html


# どぶろく祭り：参拝者がどぶろくをいただけると、神社・自治体・観光協会などのページで確かめたもの（2026-12-23 確認。
#   調査メモ matsuri_chubu_kanto.md・matsuri_tohoku_nishi.md）。日付の順に並べる
#   (月, 月別目次の地名, 時期, 2027年の曜日を出す日付 or 補足, 祭り, 場所, 時間・きまり, 2026年, 出典URL…)
#   固定日の祭りだけ 2027年の曜日を暦から計算して添える（開催の発表ではない）
#   2026年の欄は「開催」（報道・報告で確かめた）「予定の案内」「確認できず」の3種類で書く
MATSURI = [
    (2, "愛知・大府", "2月25日か、その直前の日曜", "2027年は2月21日（日）と発表", "長草天神社 どぶろくまつり", "愛知県大府市",
     "12時頃〜14時頃。1個500円の「梅花杯」を買い、約30mlを受ける（2027年の案内）", "2月22日に開催", "https://obu-kankou.gr.jp/info/post-2998"),
    (4, "福島・会津若松", "4月19日", [(4, 19)], "蚕養国（こがいくに）神社 桜花祭・春季大祭", "福島県会津若松市",
     "祭典の日に、桜の木の下で振る舞う。時間は案内に記載なし", "4月19日に開催", "https://www.kogaikuni.com/%E5%B9%B4%E9%96%93%E7%A5%AD%E5%85%B8"),
    (5, "岐阜・高山", "5月1日・2日", [(5, 1), (5, 2)], "飛騨一宮水無（みなし）神社 例祭（宮まつり）", "岐阜県高山市",
     "1日は20時10分頃から境内で。2日は行列が向かう御旅山で、神事のあと（2025年の案内）", "5月2日に開催", "https://minashijinjya.or.jp/notice.html"),
    (6, "滋賀・栗東", "6月の初め", "県神社庁は6月5日。違う日とする情報も", "日吉神社（野神さん）濁酒祭り", "滋賀県栗東市",
     "当番の家が造った酒を振る舞う。時間は案内に記載なし", "確認できず", "https://www.shiga-jinjacho.jp/ycBBS/Board.cgi/02_jinja_db/db/ycDB_02jinja-pc-detail.html?mode:view=1&view:oid=381"),
    (10, "島根・出雲", "10月13日", [(10, 13)], "佐香神社 例祭・どぶろく祭り", "島根県出雲市",
     "11時から。境内の外へは持ち出せない。一畑口駅から歩いて約10分", "10月13日の予定を案内", "https://izumo-kankou.gr.jp/5521"),
    (10, "岐阜・白川郷", "10月14日〜19日", [(10, 14), (10, 19)], "白川郷 どぶろく祭", "岐阜県白川村",
     "15時半〜17時が目安。神社の盃を受け、境内だけで飲む。平瀬地区は9月25日・26日", "10月14日から開催", "https://www.vill.shirakawa.lg.jp/2223.htm"),
    (10, "岡山・新見", "10月14日・15日", [(10, 14), (10, 15)], "船川八幡宮 秋季大祭", "岡山県新見市",
     "両日に振る舞う。時間は案内に記載なし", "10月15日に開催", "https://www.city.niimi.okayama.jp/kanko/event/event_detail/index/1"),
    (10, "大阪・東大阪", "10月15日", [(10, 15)], "善根寺（ぜんこんじ）春日神社 秋祭り", "大阪府東大阪市",
     "神事のあとに振る舞う（2016年の市の記事）。今も同じか、神社に確認を", "確認できず", "https://www.city.higashiosaka.lg.jp/0000018270.html", "https://kasugarengou.jp/list/2016/02/post-83.html"),
    (10, "福島市", "10月中旬の土日", "2027年の日にちは未確認", "黒岩春日神社 例大祭", "福島県福島市",
     "土曜は10時〜17時、日曜は9時〜16時（2026年）。駐車場が狭く、混み合う", "10月17日・18日に開催", "https://kuroiwakasuga.com/https-kuroiwakasuga-com-reitaisai_info_2026/"),
    (10, "香川・三豊", "10月中旬の土日", "2027年の日にちは未確認", "宇賀神社 秋大祭", "香川県三豊市",
     "土曜は11時〜15時、日曜は9時〜11時（2026年）", "10月17日・18日の予定を案内", "https://www.city.mitoyo.lg.jp/bunka/event/3601.html", "https://www.city.mitoyo.lg.jp/kakuka/seisaku/sangyo/14_1/4/818.html"),
    (10, "大分・杵築", "10月17日・18日", [(10, 17), (10, 18)], "白鬚田原神社 どぶろく祭り", "大分県杵築市",
     "9時〜17時。公式の黒い杯（1,000円）を買うよう案内がある。寄付をすれば持ち帰りもできる", "10月17日から開催", "https://kit-suki.com/pages/30/"),
    (11, "茨城・行方", "11月23日", [(11, 23)], "青沼春日神社 どぶろく祭り", "茨城県行方市",
     "10時頃から", "11月23日の予定を案内", "https://namekan.jp/category/whatsnew/", "https://www.city.namegata.ibaraki.jp/kankou/kankou-miru-manabu/page001333.html"),
    (11, "三重・熊野", "11月23日", [(11, 23)], "大森神社 例大祭（どぶろく祭り）", "三重県熊野市",
     "12時から。神事は10時から", "11月23日に開催", "https://www.kumano-kankou.info/tourism/saijiki/"),
    (11, "東京・日本橋", "11月28日ごろ", "日にちが動く年がある", "小網神社 新嘗祭（どぶろくまつり）", "東京都中央区",
     "9時〜17時（2026年の祭りの時間）", "11月27日に開催", "https://www.koamijinja.or.jp/event/", "https://www.gotokyo.org/jp/spot/ev142/index.html"),
    (12, "石川・中能登", "12月5日", [(12, 5)], "天日陰比咩（あめひかげひめ）神社 新嘗祭（どぶろく祭り）", "石川県中能登町",
     "祭典が終わったあとに振る舞う。時間は案内に記載なし", "確認できず", "https://www.hot-ishikawa.jp/spot/detail_21454.html"),
]


def build_matsuri():
    # 🔴 嘘ゼロ：2026-12-23 に作成（調査メモ: ナレッジ/記事調査_20261223/matsuri_chubu_kanto.md・matsuri_tohoku_nishi.md。書くと誤りになることの一覧つき）
    #   白川郷：https://www.vill.shirakawa.lg.jp/2223.htm ・ /1349.htm（村内5神社）・ /hidanichi/hirasedoburoku2023_02/（献燈料）／1896年の免許：https://www.mlit.go.jp/tagengo-db/R2-00124.html
    #   神社の免許：酒税法第7条・第54条、国税庁 法令解釈通達 第8編第1章 https://www.nta.go.jp/law/tsutatsu/kihon/sake/8-01.htm 、酒類総合研究所「お酒のはなし」第9号 https://www.nrib.go.jp/sake/story/pdf/SakeNo09.pdf
    #   直会：https://www.jinjahoncho.or.jp/omatsuri/naorai/ ／遠野：https://www.tono-furusato.jp/event/20261128-20270227_dobekko/
    #   🔴 書かないこと：「どぶろくまつり」が遠野で10月にある／どぶろく祭の館で試飲できる（休館中との情報）／白川郷の盃の今の値段／「関東三大」／
    #     全国に40社（2006年の数字）／神社は特区だから造れる／藤沢の自家製どぶろくコンテスト／見つからなかった県を「ない」とする／すべて新嘗祭が起源
    import datetime

    def wd(m, d):
        return "月火水木金土日"[datetime.date(2027, m, d).weekday()]

    assert (wd(2, 21), wd(10, 14), wd(10, 19)) == ("日", "木", "火")
    rows, months = "", {}
    for i, (mon, area, when, y27, name, place, how, last, *urls) in enumerate(MATSURI, 1):
        if isinstance(y27, list):
            sep = "〜" if len(y27) == 2 and y27[1][1] - y27[0][1] > 1 else "・"
            y27 = "2027年は" + sep.join(wd(*x) for x in y27) + "曜"
        months.setdefault(mon, []).append(f'<a href="#m{i}">{area}</a>')
        src = "".join(f'<a href="{u.replace("&", "&amp;")}" target="_blank" rel="noopener">{"案内を見る" if k == 0 else "別の案内"}</a>' for k, u in enumerate(urls))
        rows += (f'            <tr id="m{i}"><td class="nm">{name}<span class="cmp-sub">{place}</span></td><td data-label="時期">{when}<span class="cmp-sub">{y27}</span></td>'
                 f'<td data-label="きまり">{how}<span class="cmp-sub ma-src">{src}</span></td><td data-label="2026年">{last}</td></tr>\n')
    n = len(MATSURI)
    month_html = "".join(f"          <li><strong>{m}月</strong>　{'、'.join(v)}</li>\n" for m, v in months.items())

    shira = [("平瀬八幡神社", "平瀬", "9月25日・26日"), ("白川八幡神社", "荻町（合掌造り集落）", "10月14日・15日"),
             ("鳩谷八幡神社", "鳩谷", "10月16日・17日"), ("飯島八幡神社", "飯島", "10月18日・19日")]
    shira_html = "".join(f'            <tr><td class="nm">{a}</td><td data-label="地区">{b}</td><td data-label="日にち">{c}</td></tr>\n' for a, b, c in shira)

    body = f"""
<style>
.cmp td a {{ color:var(--accent); text-decoration:none; }}
.cmp tr[id] {{ scroll-margin-top:1rem; }}
.ma-src a {{ margin-right:1.1em; white-space:nowrap; }}
.prose + .pick-imgnote {{ margin-top:1.2rem; }}
.pick-imgnote + .prose {{ margin-top:1.4rem; }}
@media (max-width:600px){{ .section-meta__label, .section-meta__rule {{ flex-basis:100%; }} .cmp--compare td .cmp-sub {{ text-indent:0; }} }}
</style>
  <div class="article">

    <section class="section">
{section_meta("01", "ANSWER / どぶろく祭りとは")}
      <div class="prose">
        <p class="lead">どぶろく祭りは、神前にどぶろくを供え、<span class="accent">参拝した人にも振る舞う</span>祭り。多くは、神社が自分たちで造っている。米の収穫に感謝する秋の祭りが多く、10月に集まっている。</p>
        <ul class="answer-list">
          <li><strong>どこでやっている？</strong>　岐阜県の白川郷がよく知られている。ほかにも福島、東京、愛知、島根、大分など各地にあり、この記事では{n}の祭りを<a href="#list">日付の順</a>に並べた。</li>
          <li><strong>誰でも飲める？</strong>　載せたのは、参拝者も飲めると確かめた祭りだけ。20歳未満の人と、車を運転する人は飲めない。</li>
          <li><strong>お金はかかる？</strong>　神社による。専用の盃を買ったり、お金を納めて盃を受けたりするところがある。料金の案内がない神社も多い。</li>
          <li><strong>持ち帰れる？</strong>　神社によって違う。白川郷と、島根県の佐香神社では持ち帰れない。大分県の白鬚田原神社は、寄付をした人なら持ち帰れる。</li>
          <li><strong>次に行けるのは？</strong>　{n}の祭りは、2026年の分がすべて終わった。次は愛知県大府市の長草天神社で、2027年2月21日（日）。それより前に飲めるところは、<a href="#soon">この冬に行けるところ</a>で紹介している。</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section" id="soon">
{section_meta("02", "THIS WINTER / この冬に行けるところ")}
      <div class="prose">
        <h2 class="sub-h">年末から2月に<span class="accent">どぶろくを飲める</span>ところ。</h2>
        <p>秋まで待たなくても、この冬に行けるところがある。2026年12月29日の時点で確かめられたのは、次の3つだ。</p>
        <ul class="answer-list">
          <li><strong>12月〜2月　遠野どべっこ祭り</strong>　岩手県遠野市。「どべっこ」は、どぶろくのこと。古い民家で、どぶろく2合と郷土料理を味わい、昔話や神楽を楽しむ。神社の祭りではなく予約制の宴で、1人8,000円。遠野駅からの送迎もある。<br>残りは2月13日・20日・27日の3回（いずれも土曜）。12月30日は募集が終わり、1月16日と30日は満席になった。申し込みは5日前の正午まで。20歳未満の人は入場できない。</li>
          <li><strong>初詣　天日陰比咩（あめひかげひめ）神社</strong>　石川県中能登町。県の観光サイトによると、正月三が日は、初詣に来た人に神社のどぶろくが振る舞われる。例年の案内なので、行く前に神社に確かめたい。</li>
          <li><strong>2月21日（日）　長草天神社 どぶろくまつり</strong>　愛知県大府市。振る舞いは12時頃から14時頃まで。1個500円の「梅花杯」を先に買い、約30mlを受ける。なくなると終わる。駐車場はなく、JR共和駅から無料のシャトルバスが出る。</li>
        </ul>
      </div>
      <p class="pick-imgnote">出典：<a href="https://www.hot-ishikawa.jp/spot/detail_21454.html" target="_blank" rel="noopener">ほっと石川旅ねっと</a>、<a href="https://www.tono-furusato.jp/event/20261128-20270227_dobekko/" target="_blank" rel="noopener">遠野ふるさと村</a>、<a href="https://obu-kankou.gr.jp/info/post-2998" target="_blank" rel="noopener">大府市観光協会</a>（2026年12月29日に確認）。空席や振る舞いの時間は、行く前に確かめてください。</p>
    </section>
{divider()}
    <section class="section" id="list">
{section_meta("03", "CALENDAR / 全国の日程一覧")}
      <div class="prose">
        <h2 class="sub-h">参拝者も飲める、<span class="accent">{n}の祭り</span>。</h2>
        <p>神社や自治体、観光協会などの案内で、参拝した人にもどぶろくが振る舞われると確かめたものを、2月から順に並べた。日付が決まっている祭りには、2027年の曜日も添えてある。2026年の分は、どれも終わっている。</p>
        <ul class="answer-list">
{month_html}        </ul>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>祭りと場所</th><th>時期</th><th>振る舞いの時間・きまり</th><th>2026年</th></tr></thead>
          <tbody>
{rows}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">2026年12月23日に確認。2027年の開催の発表を確認できたのは長草天神社だけで、ほかは例年の時期です。曜日は暦から出したもので、開催の発表ではありません。どの祭りも、車を運転する人と20歳未満の人は飲めません。中止や変更もあるので、行く前に神社や観光協会に確かめてください。ここにない祭りもあります。</p>
      <div class="prose">
        <p>白川郷や杵築のように、<strong>日にちが毎年同じで、平日にも開かれる</strong>祭りがある。福島市や三豊市は、ここ数年、土日に開かれている。遠くから出かけるなら、先に曜日を見ておきたい。</p>
        <p>なお、長野県茅野市の御座石神社にも「どぶろく祭り」があるが、地元の区の人たちの祭りで、ほかから来た人も飲めるかは確認できなかった。</p>
      </div>
    </section>
{divider()}
    <section class="section" id="shirakawago">
{section_meta("04", "SHIRAKAWA-GO / 白川郷のどぶろく祭")}
      <div class="prose">
        <h2 class="sub-h">白川郷は、<span class="accent">神社ごとに日が違う</span>。</h2>
        <p>白川郷の「どぶろく祭」は、ひとつの会場で開かれる祭りではない。村の中の神社が、日をずらして順に開く。合掌造りの集落で知られる荻町の祭りは、10月14日・15日の白川八幡神社だ。</p>
      </div>
      <div class="cmp-wrap">
        <table class="cmp cmp--compare">
          <thead><tr><th>神社</th><th>地区</th><th>日にち</th></tr></thead>
          <tbody>
{shira_html}          </tbody>
        </table>
      </div>
      <p class="pick-imgnote">10月の3社は<a href="https://www.vill.shirakawa.lg.jp/2223.htm" target="_blank" rel="noopener">白川村の案内</a>、平瀬は2023年と2026年の日にちです。村の資料では5つの神社で行われていますが、残る木谷地区の日にちは確認できませんでした。</p>
      <div class="prose">
        <h3 class="sub-h tight">当日の流れ</h3>
        <p>村の案内では、朝8時から神事、9時から地区を回る行列、15時から「どぶろくの儀」。<strong>振る舞いは15時半から17時</strong>で、夜は19時から獅子舞が奉納される。時間や内容は神社によって違う。</p>
        <h3 class="sub-h tight">飲むときのきまり</h3>
        <ul class="answer-list">
          <li><strong>先に盃を受ける</strong>　境内の志納所（お金を納めるところ）で、参拝記念の盃を受ける。神社の盃でないと注いでもらえない。</li>
          <li><strong>待っていると注いでもらえる</strong>　割烹着の女性たちが「きったて」という器を持って回り、ひとりずつ注いでくれる。</li>
          <li><strong>境内だけで飲む</strong>　ほかの容器に移して持ち帰ることはできない。見つかると退場になる。</li>
          <li><strong>盃の代金</strong>　2026年の金額は確認できなかった。観光庁の2020年度の資料では、白川八幡神社は400円で、何度でも注いでもらえるとある。</li>
        </ul>
        <h3 class="sub-h tight" style="margin-top:2.2rem">行き方</h3>
        <p>村に鉄道の駅はない。高速バスなら、名古屋から約2時間15分、金沢から約1時間10分。車で白川八幡神社へ行くときは、まず村営せせらぎ公園駐車場へ向かい、係員の案内に従う。祭りの間は村内で交通規制があり、休む観光施設や案内所もある。運転する人は、どぶろくを飲めない。</p>
        <p>近くの資料館「どぶろく祭の館」は、いま開いているかどうかを確認できなかった。休館中と書いているサイトもあるので、行く前に電話で確かめたい。</p>
      </div>
      <p class="pick-imgnote">出典：<a href="https://www.vill.shirakawa.lg.jp/2223.htm" target="_blank" rel="noopener">白川村「どぶろく祭」</a>、<a href="https://www.vill.shirakawa.lg.jp/1349.htm" target="_blank" rel="noopener">村の文化財ページ</a>、<a href="https://www.mlit.go.jp/tagengo-db/R2-00124.html" target="_blank" rel="noopener">観光庁の解説</a>、<a href="https://shirakawa-go.gr.jp/access/" target="_blank" rel="noopener">白川郷観光協会「アクセス」</a>。</p>
    </section>
{divider()}
    <section class="section" id="manner">
{section_meta("05", "MANNERS / 出かける前に")}
      <div class="prose">
        <h2 class="sub-h">振る舞いは、<span class="accent">御神酒</span>のおすそ分け。</h2>
        <p>祭りのどぶろくは、神前に供えた御神酒（おみき）だ。飲み放題の催しではないので、神社のきまりに合わせたい。</p>
        <ul class="answer-list">
          <li><strong>量に限りがある</strong>　なくなると終わる。長草天神社は「なくなり次第終了」と案内している。</li>
          <li><strong>強めのものがある</strong>　新見市の船川八幡宮のどぶろくは約17度。熊野市の大森神社は、2026年は18度とも約20度とも報じられた。市販のどぶろくは11〜14度が多いので、それより強い。<a href="doburoku-dosuu.html">度数の目安はこちら</a>。</li>
          <li><strong>飲むなら車を運転しない</strong>　バスや電車で行くか、飲まない人に運転を頼む。</li>
        </ul>
      </div>
    </section>
{divider()}
    <section class="section" id="why">
{section_meta("06", "WHY / 神社がどぶろくを造れる理由")}
      <div class="prose">
        <h2 class="sub-h">神社も、<span class="accent">免許を受けて</span>造っている。</h2>
        <p>お酒を造るには、税務署長の免許がいる。神社も例外ではなく、祭りで使うために製造免許を受けている。免許がないまま造ると、自分で飲む分でも<a href="doburoku-jikasei.html">法律違反</a>になる。</p>
        <p>家庭でのどぶろく造りは、1899年に全国で禁じられた。いっぽうで神社には、祭りのための免許が認められてきた。観光庁の解説によると、白川郷の神社が免許を受けたのは1896年。杵築市の白鬚田原神社には1897年、三豊市の宇賀神社には1900年に認められた記録がある。</p>
        <p>よく似た言葉に「どぶろく特区」がある。こちらは2003年に最初の地域が認定された、農家民宿などを営む農家のための制度で、神社の免許とは別のものだ。くわしくは<a href="doburoku-tokku.html">どぶろく特区とは</a>で説明している。</p>
        <h3 class="sub-h tight">なぜ、参拝した人にも配るのか</h3>
        <p>神社本庁によると、祭りのあとに、神前に供えた食べ物や酒を参列した人たちでいただくことを「直会（なおらい）」という。どぶろくの振る舞いも、神様に供えた酒を分け合うものだ。</p>
        <p>秋の祭りの多くは、その年の収穫に感謝して開かれる。ただ、会津若松市は4月、栗東市は6月と、春や初夏の祭りもあり、由来は神社ごとに違う。</p>
        <p>全国にいくつあるのか、いまの正確な数はわからなかった。酒類総合研究所は2006年に、どぶろく祭が伝わる神社を「40ヶ所以上」と書いている。中能登町観光協会は、どぶろく製造の許可を受けている神社を約30社としている。</p>
      </div>
      <p class="pick-imgnote">出典：<a href="https://laws.e-gov.go.jp/law/328AC0000000006" target="_blank" rel="noopener">酒税法</a>、<a href="https://www.nrib.go.jp/sake/story/pdf/SakeNo09.pdf" target="_blank" rel="noopener">酒類総合研究所「お酒のはなし」第9号</a>、<a href="https://www.jinjahoncho.or.jp/omatsuri/naorai/" target="_blank" rel="noopener">神社本庁「直会」</a>、<a href="https://www.mlit.go.jp/tagengo-db/R2-00124.html" target="_blank" rel="noopener">観光庁の解説</a>、<a href="https://www.nta.go.jp/about/organization/ntc/sozei/tokubetsu/h22shiryoukan/01.htm" target="_blank" rel="noopener">国税庁の年表</a>、<a href="https://www.city.kitsuki.lg.jp/material/files/group/38/2syou5.pdf" target="_blank" rel="noopener">杵築市の資料</a>、<a href="https://www.city.mitoyo.lg.jp/kakuka/seisaku/sangyo/14_1/4/818.html" target="_blank" rel="noopener">三豊市</a>、<a href="https://nakanotokanko.com/whats-doburoku/" target="_blank" rel="noopener">中能登町観光協会</a>。</p>
    </section>
{divider()}
    <section class="section" id="events">
{section_meta("07", "EVENTS / 神社の祭り以外の催し")}
      <div class="prose">
        <h2 class="sub-h">飲み比べや買い物なら、<span class="accent">神社の外の催し</span>へ。</h2>
        <p>名前に「どぶろく」が付いていても、神社の祭りではない催しもある。飲み比べたり、買って帰ったりしたい人は、こちらも見ておきたい。</p>
        <ul class="answer-list">
          <li><strong>三原村どぶろく農林文化祭</strong>　高知県三原村。どぶろく特区の村の催しで、2026年は11月3日。朝9時から振る舞い酒があると案内されていた。</li>
          <li><strong>半田運河 どぶろくまつり</strong>　愛知県半田市の「國盛 酒の文化館」。中埜酒造の有料の試飲で、2026年は12月12日・13日。約60mlの1杯が300円だった。</li>
          <li><strong>どぶらぶフェスタ</strong>　東京都文京区。2026年は10月26日の夜に、トークと試飲があった。事前申し込みで、一般は5,000円。</li>
          <li><strong>どぶろくの里 弥栄神楽まつり</strong>　島根県浜田市。石見神楽の公演が中心で、会場でどぶろくを売っている。2026年は2月28日だった。</li>
        </ul>
        <p style="margin-top:1.4rem">どれも、2027年の日程は2026年12月23日の時点で見つからなかった。</p>
      </div>
      <p class="pick-imgnote">出典：<a href="https://www.vill.mihara.kochi.jp/kanko/info/detail.php?hdnKey=475" target="_blank" rel="noopener">三原村</a>、<a href="https://www.nakanoshuzou.jp/museum/" target="_blank" rel="noopener">國盛 酒の文化館</a>、<a href="https://dobu-love.com/" target="_blank" rel="noopener">どぶらぶフェスタ</a>、<a href="https://town-yasaka.com/archives/1957" target="_blank" rel="noopener">浜田市弥栄町</a>。
    </section>
{divider()}
    <section class="section" id="faq">
{section_meta("08", "FAQ / どぶろく祭りについてのよくある質問")}
      <div class="prose">
        <h2 class="sub-h tight">東京でどぶろく祭りはありますか。</h2>
        <p>あります。中央区日本橋の小網神社で、11月28日ごろの新嘗祭が「どぶろくまつり」として知られています。2026年は11月27日でした。年によって日が動くので、<a href="https://www.koamijinja.or.jp/event/" target="_blank" rel="noopener">神社の案内</a>で確かめてください。</p>
        <h2 class="sub-h tight">藤沢の「どぶろく祭り」は、どんな催しですか。</h2>
        <p>神奈川県藤沢市の<a href="https://www.shirahata-jinja.jp/blog/" target="_blank" rel="noopener">白旗神社</a>の境内で開かれる「どぶろっくフェス」のことだと思われます。実行委員会が開く、発酵をテーマにした催しで、神社の祭礼ではありません。2026年は10月17日でした。</p>
        <h2 class="sub-h tight">運転する人や子どもは、どうすればいいですか。</h2>
        <p>参拝や見物はできますが、どぶろくは飲めません。運転する人にお酒を出すことも、すすめることも、法律で禁じられています。白川郷の獅子舞や、水無神社の神事芸能など、飲まなくても楽しめる祭りがあります。</p>
        <h2 class="sub-h tight">祭りのどぶろくを買うことはできますか。</h2>
        <p>神社のどぶろくは、祭りのために特別に造られるもので、ふつうは売られていません。家で飲みたいときは、酒蔵や特区の農家が造るものが買えます。<a href="doburoku-osusume.html">どぶろくのおすすめ12選</a>で、通販で買えるものを紹介しています。</p>
        <h2 class="sub-h tight">菩提酛清酒祭も、どぶろくの祭りですか。</h2>
        <p>いいえ。奈良市の<a href="https://shoryakuji.jp/" target="_blank" rel="noopener">正暦寺</a>で1月に開かれる、日本酒（清酒）の行事です。2027年は1月9日です。昔ながらの方法で日本酒のもと（酒母）を仕込み、日本酒の有料試飲や販売があります。</p>
        <div class="callout">
          <div class="callout__label">楽しむ前に</div>
          <p><strong>20歳未満の飲酒は法律で禁じられています。</strong>　飲酒運転は法律で禁止されています。妊娠中・授乳期の飲酒はお控えください。適量を守り、自分のペースでお楽しみください。</p>
        </div>
        <div class="readmore">
          <a href="doburoku-nomikata.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">どぶろくの飲み方</div>
          </a>
          <a href="nomeru-kura.html">
            <div class="readmore__k">あわせて読む</div>
            <div class="readmore__t">どぶろくが飲める醸造所</div>
          </a>
        </div>
      </div>
    </section>

  </div>
"""
    html = page_head("どぶろく祭りとは？ 全国の日程一覧と、参拝者が飲める神社【2026-2027年】",
                     f"どぶろく祭りは、神前に供えたどぶろくを参拝者にも振る舞う、神社の祭りです。白川郷・東京・大分など参拝者が飲める{n}の祭りを日付順の表に。2027年の曜日、盃の代金、持ち帰りのきまり、この冬に行ける催し、神社がどぶろくを造れる理由まで。",
                     "/guide/doburoku-matsuri.html", "article")
    html += masthead(article_masthead_label("doburoku-matsuri"), "A Field Guide")
    html += article_crumbs("doburoku-matsuri")
    html += hero(
        article_eyebrow("doburoku-matsuri"),
        '<span class="accent">どぶろく祭り</span><br>とは。',
        f"神前に供えたどぶろくを、参拝した人にも振る舞う祭り。10月の白川郷がよく知られ、東京や大分など各地にある。2026年の分は終わり、次は2027年2月の愛知県大府市だ。参拝者が飲める{n}の祭りを、日付の順に並べた。")
    html += body
    html += footer()
    return html


def main():
    OUT_DIR.mkdir(exist_ok=True)
    from moshimo_link import with_amazon_tag as _wat
    (OUT_DIR / "index.html").write_text(build_index(), encoding="utf-8")
    (OUT_DIR / "craftsake-towa.html").write_text(build_towa(), encoding="utf-8")
    (OUT_DIR / "nomikata.html").write_text(_wat(build_nomikata()), encoding="utf-8")
    (OUT_DIR / "osusume.html").write_text(_wat(build_osusume()), encoding="utf-8")
    (OUT_DIR / "kioke.html").write_text(build_kioke(), encoding="utf-8")
    (OUT_DIR / "gift.html").write_text(_wat(build_gift()), encoding="utf-8")
    (OUT_DIR / "hanamoto.html").write_text(build_hanamoto(), encoding="utf-8")
    (OUT_DIR / "doburoku.html").write_text(build_doburoku(), encoding="utf-8")
    (OUT_DIR / "doburoku-hozon.html").write_text(build_hozon(), encoding="utf-8")
    (OUT_DIR / "doburoku-jikasei.html").write_text(build_jikasei(), encoding="utf-8")
    (OUT_DIR / "doburoku-dosuu.html").write_text(build_dosuu(), encoding="utf-8")
    (OUT_DIR / "doburoku-nomikata.html").write_text(build_doburoku_nomikata(), encoding="utf-8")
    (OUT_DIR / "doburoku-tokku.html").write_text(build_tokku(), encoding="utf-8")
    (OUT_DIR / "sonota-no-jozoshu.html").write_text(build_sonota(), encoding="utf-8")
    (OUT_DIR / "craft-sake-week.html").write_text(build_csw(), encoding="utf-8")
    (OUT_DIR / "doburoku-matsuri.html").write_text(build_matsuri(), encoding="utf-8")
    (OUT_DIR / "makkori-amazake.html").write_text(build_makkori(), encoding="utf-8")
    (OUT_DIR / "craftsake-award.html").write_text(build_craftsake_award(), encoding="utf-8")
    (OUT_DIR / "doburoku-osusume.html").write_text(build_doburoku_osusume(), encoding="utf-8")
    (OUT_DIR / "doko-de-kaeru.html").write_text(build_doko_de_kaeru(), encoding="utf-8")
    (OUT_DIR / "furusato.html").write_text(build_furusato_guide(), encoding="utf-8")
    (OUT_DIR / "zenkoji.html").write_text(build_zenkoji(), encoding="utf-8")
    (OUT_DIR / "new-breweries.html").write_text(build_new_breweries(), encoding="utf-8")
    (OUT_DIR / "nomeru-kura.html").write_text(build_nomeru_kura(), encoding="utf-8")
    print(f"OK ガイド生成: guide/index.html（一覧）＋ 記事{len(ARTICLES)}本")


if __name__ == "__main__":
    main()
