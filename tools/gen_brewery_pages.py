# -*- coding: utf-8 -*-
"""saketto / 蔵詳細ページ生成スクリプト

実行:
    cd ツール/saketto_repo/tools && python gen_brewery_pages.py

出力:
    ../brewery/{slug}.html × 24
"""

import os
import sys
import json
import glob
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
from breweries_master import BREWERIES, NO_OWN_BREWERY
from breweries_brands import BRANDS, listed, is_alias
import visit_info as VI
from awards import AWARDS, icc_match_label
from furusato_data import FURUSATO, price_range as furusato_range, is_accepting as furusato_accepting
from furusato_block import (
    render as furusato_render, has_furusato as furusato_has,
    CSS as FURUSATO_BLOCK_CSS,
)
from tasting import TASTING
from brewery_about import about_of, founder_of, ABOUT_SOURCES
from brewery_faq import FAQ as BREWERY_FAQ, CHECKED as FAQ_CHECKED, CHECKED_BY as FAQ_CHECKED_BY, SUBS_NOTE
from seo_meta import BREWERY_SEO
from gen_axes_pages import categorize_ingredient, region_anchor
from site_common import head_extra, seo_head, breadcrumb, SITE_URL, pr_notice
from moshimo_link import resolve_rakuten, resolve_yahoo, resolve_amazon, amazon_note, brewery_shop_links, with_amazon_tag
from bottle_images import bottle_file
from gen_sample_v2 import RAKUTEN_ENABLED, AMAZON_ENABLED
from moshimo_link import YAHOO_ENABLED

# brand_data（一次ソース調査済み）を読み込み、製法特徴の抽出に使う
_DETAILS = {}
for _f in glob.glob(os.path.join(os.path.dirname(__file__), "brand_data", "*.json")):
    _d = json.load(open(_f, encoding="utf-8"))
    _DETAILS[_d["brewery"]] = list(_d["brands"].values())

# 製法・特徴キーワード → 表示ラベル
_METHOD_TAGS = [
    ("花酛", "花酛"), ("水もと", "水酛"), ("水酛", "水酛"), ("生酛", "生酛"),
    ("差酛", "差酛"), ("菩提酛", "菩提酛"), ("全麹", "全麹仕込み"), ("木桶", "木桶仕込み"),
    ("ドライホッピング", "ドライホッピング"), ("酵母無添加", "酵母無添加"),
    ("袋吊り", "袋吊り"), ("発芽玄米", "発芽玄米"), ("高温糖化", "高温糖化"),
    ("白麹", "白麹"),
]


# 製法タグの解説先。読者が「花酛って何？」で止まらないよう記事へ送る
_METHOD_LINK = {
    "花酛": "../guide/hanamoto",
    "木桶仕込み": "../guide/kioke",
    "全麹仕込み": "../guide/zenkoji",
}


def method_tags_for(slug):
    """その蔵のbrand_dataから製法・特徴タグを集約し、該当銘柄数を添えて返す。

    以前は全銘柄の記述を1つの文字列に連結してキーワードの有無だけを見ていたため、
    「16銘柄のうち1銘柄だけが木桶」でも「16銘柄すべて木桶」でも同じ表示だった。
    銘柄単位で数えて、その蔵での比重が分かるようにする。
    戻り値は [(ラベル, 該当銘柄数), ...] を出現順で。
    """
    details = _DETAILS.get(slug, [])
    if not details:
        return []
    counts = {}
    order = []
    for i, d in enumerate(details):
        if is_alias(slug, i):   # 同じ商品の別名の行は数えない
            continue
        blob = " ".join(
            str(d.get(k)) for k in
            ("shubo", "koji", "vessel", "flavor_basis", "sub_ingredients_detail", "story")
            if d.get(k))
        seen = set()
        for kw, label in _METHOD_TAGS:
            if kw in blob and label not in seen:
                seen.add(label)
                if label not in counts:
                    counts[label] = 0
                    order.append(label)
                counts[label] += 1
    return [(label, counts[label]) for label in order]

REGION_IMG = {
    "東北": "region_tohoku", "関東": "region_kanto", "中部": "region_chubu",
    "関西": "region_kansai", "四国": "region_shikoku", "九州": "region_kyushu", "沖縄": "region_okinawa",
}


REPO_ROOT = Path(__file__).resolve().parent.parent  # saketto_repo/
OUT_DIR = REPO_ROOT / "brewery"
OUT_DIR.mkdir(exist_ok=True)


# ────────────── HTML テンプレート ──────────────

CSS = """
:root {
  --bg: #F5F0E7; --bg-alt: #EDE5D2; --paper: #FAF6ED;
  --ink: #16100E; --ink-soft: #3D3633; --ink-mute: #635C57;
  --accent: #A8351F; --accent-deep: #862719;
  --warm: #7A6447; --line: #C0B69E; --line-soft: #D6CCB3;
}
* { margin:0; padding:0; box-sizing:border-box; }
html { scroll-behavior:smooth; }
a:focus-visible, button:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
body {
  background:var(--bg); color:var(--ink);
  font-family:'Noto Sans JP', sans-serif;
  font-weight:400; line-height:1.8;
  -webkit-font-smoothing:antialiased; text-rendering:optimizeLegibility;
  overflow-x:hidden; font-size:16px;
}
body::before {
  content:""; position:fixed; inset:0; pointer-events:none; z-index:0;
  background-image:
    radial-gradient(ellipse 1.5px 2.2px at 18% 22%, rgba(184,73,58,0.035) 60%, transparent 70%),
    radial-gradient(ellipse 1.2px 1.8px at 67% 38%, rgba(139,115,85,0.04) 60%, transparent 70%),
    radial-gradient(ellipse 1.5px 2.3px at 42% 71%, rgba(26,23,23,0.025) 60%, transparent 70%),
    radial-gradient(ellipse 1px 1.5px at 85% 14%, rgba(184,73,58,0.025) 60%, transparent 70%),
    radial-gradient(ellipse 1.2px 1.8px at 8% 88%, rgba(139,115,85,0.035) 60%, transparent 70%);
  background-size: 64px 64px, 96px 96px, 80px 80px, 72px 72px, 88px 88px;
}
main { position:relative; z-index:1; }

/* マストヘッド */
.masthead {
  border-bottom:1px solid var(--line);
  padding:1rem 2rem;
  display:flex; justify-content:space-between; align-items:center;
  font-family:'Zen Kaku Gothic Antique', sans-serif; font-weight:500;
  font-size:.8rem; letter-spacing:.12em; color:var(--ink-soft);
  text-transform:uppercase;
}
.masthead a { color:var(--ink-mute); text-decoration:none; transition:color .25s; }
.masthead a:hover { color:var(--accent); }
.masthead .accent-dot { width:5px; height:5px; background:var(--accent); border-radius:50%; display:inline-block; margin-right:.5rem; }
.masthead { flex-wrap:wrap; gap:.7rem 1.2rem; }
.masthead .left { display:flex; gap:1.2rem; align-items:center; flex-wrap:wrap; }
.masthead .brand-link { color:var(--ink); font-weight:700; }
.masthead-nav { display:flex; gap:1.2rem; align-items:center; flex-wrap:wrap; }
.masthead-nav a { color:var(--ink-mute); text-decoration:none; transition:color .25s; padding:.45rem .25rem; margin:-.45rem -.25rem; }
.masthead-nav a:hover { color:var(--accent); }
@media (max-width:640px){ .masthead-nav{ gap:.9rem; font-size:.72rem; } }

/* HERO */
.hero {
  max-width:1100px; margin:0 auto; padding:5rem 2rem 3rem;
}
/* 役割ラベルチップ（蔵／銘柄の区別） */
.role-chip {
  display:inline-block; font-family:'Zen Kaku Gothic Antique', sans-serif;
  font-weight:700; font-size:.72rem; letter-spacing:.18em;
  padding:.18rem .6rem; vertical-align:middle; line-height:1;
}
.role-chip--kura { border:1px solid var(--warm); color:var(--warm); }
.role-chip--brand { background:var(--accent); color:#FAF6ED; border:1px solid var(--accent); }
.hero__rolerow { display:flex; align-items:center; flex-wrap:wrap; gap:.75rem; margin-bottom:1.1rem; }
.hero__rolenote {
  font-family:'Noto Sans JP', sans-serif; font-weight:400;
  font-size:.85rem; color:var(--ink-mute); letter-spacing:.04em;
}
.hero__eyebrow {
  font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:.95rem; color:var(--accent); letter-spacing:.15em;
  margin-bottom:1rem;
}
.hero__name {
  font-family:'Shippori Mincho', serif; font-weight:700;
  font-size:clamp(2.5rem, 6.5vw, 4.5rem);
  letter-spacing:.02em; line-height:1.1; color:var(--ink);
  margin-bottom:.85rem;
}
.hero__kana {
  font-family:'Zen Kaku Gothic Antique', sans-serif; font-weight:500;
  font-size:.88rem; letter-spacing:.2em; color:var(--ink-soft);
  margin-bottom:2rem;
}
.hero__meta {
  display:flex; gap:1.75rem; flex-wrap:wrap;
  font-family:'Noto Sans JP', sans-serif; font-weight:500;
  font-size:.95rem; color:var(--ink);
  border-top:1px solid var(--line); border-bottom:1px solid var(--line);
  padding:1.1rem 0; margin-bottom:2.5rem;
}
.hero__meta dt { flex:none; white-space:nowrap;
  display:inline-block;
  font-family:'Zen Kaku Gothic Antique', sans-serif; font-weight:700;
  font-size:.78rem; letter-spacing:.15em; color:var(--accent);
  margin-right:.5rem;
}
.hero__meta dd { display:inline; color:var(--ink); }
.hero__meta a { color:inherit; text-decoration:underline; text-decoration-color:var(--line); text-underline-offset:3px; }
.hero__meta a:hover { text-decoration-color:var(--accent); color:var(--accent); }
.hero__meta .group { display:inline-flex; align-items:baseline; }
.hero__assoc {
  display:inline-block;
  font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:.75rem; color:var(--accent); letter-spacing:.1em;
  border:1px solid var(--accent); padding:.15rem .6rem;
  vertical-align:middle;
}

/* セクション */
.section { max-width:1100px; margin:0 auto; padding:0 2rem 4rem; }
.section-meta {
  display:flex; align-items:baseline; gap:1.25rem; margin-bottom:2rem;
}
.section-meta__num {
  font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:1.05rem; color:var(--accent); letter-spacing:.1em;
}
.section-meta__label {
  font-family:'Zen Kaku Gothic Antique', sans-serif;
  font-size:.7rem; font-weight:700; letter-spacing:.35em; color:var(--ink);
  text-transform:uppercase;
}
.section-meta__rule { flex:1; height:1px; background:var(--line); }

/* 哲学・特徴 */
.story {
  font-family:'Shippori Mincho', serif;
  font-size:1.2rem; font-weight:500; line-height:1.95; color:var(--ink);
  border-left:3px solid var(--accent); padding-left:1.5rem;
  margin-bottom:1.5rem;
}
.features {
  font-size:.95rem; color:var(--ink-mute); line-height:1.85;
  padding-left:1.5rem; font-weight:400; margin-top:1.5rem;
}
.features::before { content:"特徴 ─ "; color:var(--accent); font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; font-size:.82rem; letter-spacing:.08em; }
.about-body {
  font-family:'Shippori Mincho', serif; font-weight:400;
  font-size:1.06rem; color:var(--ink); line-height:2.0;
  margin-top:1.6rem;
}
/* 蔵のファクトシート */
.factsheet { border:1px solid var(--line); margin-top:1.9rem; }
.visit-note { margin-top:.9rem; }
/* よくある質問 */
.kura-faq { border-top:1px solid var(--line); }
.kura-faq__item { border-bottom:1px solid var(--line); padding:1.3rem 0; }
.kura-faq__q { font-family:'Shippori Mincho', serif; font-weight:600; font-size:1.08rem; line-height:1.6; color:var(--ink); margin:0 0 .55rem; word-break:auto-phrase; }
.kura-faq__q::before { content:"Q."; color:var(--accent); font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; margin-right:.5rem; }
.kura-faq__a { font-size:.97rem; line-height:1.95; color:var(--ink); margin:0; }
.kura-faq__a a { color:var(--accent); text-decoration:none; border-bottom:1px solid var(--accent); }
.visit-note a { color:var(--accent); text-decoration:none; border-bottom:1px solid var(--accent); }
.visit-note a:hover { border-bottom-color:var(--accent); }
.fact-row { display:grid; grid-template-columns:140px 1fr; border-bottom:1px solid var(--line); padding:.9rem 1.5rem; background:var(--bg); }
.fact-row:last-child { border-bottom:none; }
.fact-row:nth-child(even) { background:var(--paper); }
.fact-row__label { font-family:'Zen Kaku Gothic Antique', sans-serif; font-weight:700; font-size:.76rem; letter-spacing:.12em; color:var(--accent); text-transform:uppercase; line-height:1.9; }
.fact-row__value { font-family:'Shippori Mincho', serif; font-weight:500; font-size:1rem; color:var(--ink); line-height:1.7; }
.fact-row__value a { color:var(--accent); text-decoration:none; border-bottom:1px solid var(--accent); }
.fact-row__value small { display:block; font-family:'Noto Sans JP',sans-serif; font-weight:400; font-size:.82rem; color:var(--ink-soft); margin-top:.2rem; }
.fact-tags { display:flex; flex-wrap:wrap; gap:.4rem; }
.fact-tag { font-family:'Zen Kaku Gothic Antique', sans-serif; font-weight:500; font-size:.8rem; color:var(--ink-soft); border:1px solid var(--line); background:var(--paper); padding:.22rem .65rem; letter-spacing:.02em; display:inline-flex; align-items:center; gap:.35rem; }
/* 解説記事のある製法はリンクにする。チップの中で下線を引くと箱の中に線が増えて
   うるさいので、サイト共通の「朱色＝押せる」で示す（リンクのチップは全て同じ扱い） */
.fact-row__value a.fact-tag--link {
  color:var(--accent); border:1px solid var(--accent); text-decoration:none;
  transition:background .25s, color .25s;
}
.fact-row__value a.fact-tag--link:hover { background:var(--accent); color:var(--paper); }
.fact-row__value a.fact-tag--link:hover .fact-tag__n { color:var(--paper); }
.fact-tag__n { font-family:'Cormorant Garamond', serif; font-style:italic; font-size:.78rem; color:var(--accent); }
@media (max-width:600px) { .fact-row { grid-template-columns:1fr; gap:.35rem; } }

/* 銘柄カード（縦型カード） */
.brands-note { font-size:.8rem; color:var(--ink-mute); line-height:1.7; margin:0 0 1.4rem; max-width:820px; }
.brands { display:grid; grid-template-columns:1fr; gap:1rem; }
@media (min-width:720px) { .brands { grid-template-columns:1fr 1fr; gap:1.1rem; } }
.brand-card {
  position:relative; overflow:hidden;
  background:var(--paper); border:1px solid var(--line); padding:1.5rem 1.6rem 1.3rem;
  display:flex; flex-direction:column; gap:.62rem; scroll-margin-top:80px;
  transition:border-color .35s, box-shadow .35s, transform .35s;
}
.brand-card:hover { border-color:var(--warm); box-shadow:0 10px 28px rgba(26,23,23,.07); transform:translateY(-2px); }
.brand-card:target { border-color:var(--accent); animation:highlight 2s ease-out; }
@keyframes highlight { 0% { background:rgba(168,53,31,.10); } 100% { background:var(--paper); } }
/* 大判ナンバー透かし（雑誌風） */
.brand-card__no {
  position:absolute; top:.55rem; right:1rem;
  font-family:'Cormorant Garamond', serif; font-style:italic; font-size:3.1rem; line-height:1;
  color:var(--line-soft); letter-spacing:0; pointer-events:none; transition:color .35s ease;
}
.brand-card:hover .brand-card__no { color:var(--accent); }
.brand-card__title {
  font-family:'Shippori Mincho', serif; font-weight:700; font-size:1.28rem;
  letter-spacing:.02em; color:var(--ink); line-height:1.45; margin:0; padding-right:2.6rem;
  position:relative;
}
.brand-card__chip {
  font-size:.66rem; letter-spacing:.14em; padding:.14rem .45rem;
  margin-right:.55rem; vertical-align:middle; position:relative; top:-3px;
}
.brand-card__name { color:var(--ink); text-decoration:none; transition:color .25s; }
.brand-card__name:hover { color:var(--accent); }
.brand-card__spec {
  font-family:'Zen Kaku Gothic Antique', sans-serif; font-size:.84rem;
  color:var(--ink-mute); letter-spacing:.04em;
}
.brand-card__sub {
  background:var(--bg-alt); border-left:3px solid var(--accent);
  padding:.6rem .85rem; font-size:.88rem; color:var(--ink-soft); line-height:1.7;
}
.brand-card__sub-label {
  font-family:'Zen Kaku Gothic Antique', sans-serif; font-weight:700; font-size:.7rem;
  color:var(--accent); letter-spacing:.1em; margin-right:.6rem;
}
.brand-card__note { font-size:.86rem; color:var(--ink-soft); line-height:1.75; margin:0; }
.brand-card__price { font-family:'Shippori Mincho', serif; font-size:.9rem; color:var(--ink-soft); }
.brand-card__price b { font-size:1.18rem; font-weight:700; color:var(--ink); }
.brand-card__price small {
  font-family:'Cormorant Garamond', serif; font-style:italic; color:var(--ink-mute);
  margin-left:.5rem; font-size:.78rem; letter-spacing:.03em;
}
.brand-card__price--na {
  font-family:'Zen Kaku Gothic Antique', sans-serif; font-size:.82rem;
  color:var(--ink-mute); letter-spacing:.02em;
}
.brand-card__links {
  display:flex; flex-wrap:wrap; align-items:center; gap:.6rem 1.2rem; margin-top:auto;
  padding-top:.85rem; border-top:1px solid var(--line-soft);
}
/* ボトルのサムネイル（右）＋文字（左）。画像が無い銘柄も同じ枠に線画を置いて形をそろえる */
.brand-card__main { display:grid; grid-template-columns:1fr 84px; column-gap:1rem; align-items:start; }
.brand-card__text { display:flex; flex-direction:column; gap:.62rem; min-width:0; }
.brand-card__thumb { display:block; width:84px; aspect-ratio:168/360; background:var(--bg-alt); }
.brand-card__thumb img { display:block; width:100%; height:100%; object-fit:cover; }
.brand-card__thumb--none { display:flex; align-items:center; justify-content:center; color:var(--line); }
@media (max-width:420px) { .brand-card__main { grid-template-columns:1fr 64px; column-gap:.75rem; }
  .brand-card__thumb { width:64px; } }
.brand-card__shoplink {
  font-family:'Zen Kaku Gothic Antique', sans-serif; font-size:.88rem; letter-spacing:.02em;
  color:var(--ink-mute); text-decoration:none; transition:color .25s;
}
.brand-card__shoplink:hover { color:var(--accent); }
/* 購入リンクは銘柄ページの purchase-card__btn と同じ「ブランド色の面ボタン」に揃える。
   蔵ページは複数銘柄の購入起点が並ぶCVR一等地なのに、テキストリンクでは弱かった。
   （アフィリ購入ボタンのみフルブランド色OKのルール） */
.brand-card__buybtn {
  display:inline-flex; align-items:center; justify-content:center;
  min-height:44px; padding:.4rem 1.05rem; color:#F5F0E7; text-decoration:none;
  font-family:'Zen Kaku Gothic Antique', sans-serif; font-weight:700;
  font-size:.8rem; letter-spacing:.06em; white-space:nowrap;
  transition:filter .25s, transform .15s;
}
.brand-card__buybtn:hover { filter:brightness(1.1); transform:translateY(-1px); }
/* 購入ボタンがあるカードは「詳細を見る」を1行目、ボタンを2行目に同じ幅で並べる
   （横に詰めると半幅カードで折り返し、ボタンが左右ばらばらに落ちていた） */
.brand-card__links:has(.brand-card__buybtn) .brand-card__shoplink { flex-basis:100%; }
.brand-card__links .brand-card__buybtn { flex:1 1 0; }
.brand-card__buybtn--rakuten { background:linear-gradient(135deg, #BF0000 0%, #C9242E 100%); }
/* Yahoo!の赤は楽天よりやや明るく取りつつ、白文字がAA(4.5:1)を満たす明度に抑える */
.brand-card__buybtn--yahoo { background:linear-gradient(135deg, #E1001E 0%, #C40019 100%); }
.brand-card__buybtn--amazon { background:linear-gradient(135deg, #232F3E 0%, #FF9900 100%); }

.brewery-shops { margin-top:2rem; }
.brewery-shops__lead { font-family:'Shippori Mincho', serif; font-size:.95rem; margin:0 0 .75rem; }
.brewery-shops__lead small { font-family:'Zen Kaku Gothic Antique', sans-serif; font-size:.75rem;
  color:var(--ink-mute); margin-left:.5rem; }
.brewery-shops__btns { display:flex; flex-wrap:wrap; gap:.6rem; }
.brewery-shops__btns .brand-card__buybtn { white-space:normal; max-width:100%; line-height:1.5; text-align:center; }
.brewery-shops__pr { font-size:.7rem; color:var(--ink-mute); margin:.6rem 0 0; }

.no-brands {
  font-family:'Shippori Mincho', serif;
  font-size:.95rem; color:var(--ink-soft); padding:2rem 0; text-align:center;
  border-top:1px solid var(--line); border-bottom:1px solid var(--line);
}

/* セクション末尾の「もっと見る」導線 */
.section-morelink { margin-top:1.1rem; }
.section-morelink a {
  font-family:'Zen Kaku Gothic Antique', sans-serif; font-weight:700;
  font-size:.85rem; color:var(--accent); letter-spacing:.1em;
  text-transform:uppercase; text-decoration:none;
  border-bottom:1px solid var(--accent); padding-bottom:.15rem;
}
.section-morelink a:hover { color:var(--accent-deep); border-bottom-color:var(--accent-deep); }

/* 同じ地域の蔵（横移動の導線） */
.nearby { display:grid; grid-template-columns:repeat(auto-fill,minmax(220px,1fr)); gap:.75rem; }
.nearby-card {
  display:flex; flex-direction:column; gap:.2rem; padding:1.1rem 1.2rem; min-height:44px;
  border:1px solid var(--line); background:var(--paper); text-decoration:none; color:var(--ink);
  transition:background .25s, border-color .25s;
}
.nearby-card:hover { background:var(--bg-alt); border-color:var(--accent); }
.nearby-card__pref {
  font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.75rem;
  color:var(--ink-mute); letter-spacing:.06em;
}
.nearby-card__name { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.05rem; }
.nearby-card__n {
  font-family:'Cormorant Garamond',serif; font-style:italic;
  font-size:.8rem; color:var(--accent);
}
@media (max-width:640px){ .nearby { grid-template-columns:1fr; } }

/* 出典 */
.sources {
  background:var(--bg-alt); padding:2rem; font-family:'Zen Kaku Gothic Antique', sans-serif;
}
.sources h4 {
  font-size:.85rem; letter-spacing:.18em; color:var(--ink); font-weight:700;
  margin-bottom:1rem; text-transform:uppercase;
}
.sources ul { list-style:none; display:flex; flex-direction:column; gap:.6rem; }
.sources a {
  font-size:.95rem; color:var(--ink); text-decoration:none; font-weight:500;
  border-bottom:1px solid var(--line); padding-bottom:.2rem; transition:color .25s;
  word-break:break-all;
}
.sources a:hover { color:var(--accent); border-bottom-color:var(--accent); }
""" + FURUSATO_BLOCK_CSS + """

/* 区切り */
.divider {
  max-width:1100px; margin:4rem auto;
  padding:0 2rem; display:flex; align-items:center; gap:1rem;
}
.divider .rule { flex:1; height:1px; background:var(--line); }
.divider .ornament { width:8px; height:8px; background:var(--accent); transform:rotate(45deg); }
.divider .ornament.outer { width:4px; height:4px; background:var(--warm); }

/* ナビゲーション (前へ・次へ) */
.nav-prev-next {
  max-width:1100px; margin:0 auto; padding:2rem;
  display:flex; justify-content:space-between; gap:1rem;
  font-family:'Shippori Mincho', serif;
}
.nav-prev-next a {
  color:var(--ink); text-decoration:none; padding:1rem 0;
  border-top:1px solid var(--line);
  flex:1; max-width:48%; transition:color .25s, border-color .25s;
  position:relative;
}
.nav-prev-next a:hover { color:var(--accent); border-top-color:var(--accent); }
.nav-prev-next a small {
  display:block; font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:.85rem; color:var(--ink-soft); letter-spacing:.05em; margin-bottom:.4rem;
}
.nav-prev-next .next { text-align:right; margin-left:auto; }

/* フッター */
footer { margin-top:5rem; border-top:1px solid var(--ink); position:relative; z-index:1; }
.colophon {
  max-width:1100px; margin:0 auto; padding:2rem;
  display:grid; grid-template-columns:1fr; gap:1.5rem;
}
@media (min-width:700px) { .colophon { grid-template-columns:2fr 3fr; } }
.colophon__brand {
  font-family:'Shippori Mincho', serif; font-weight:700;
  font-size:1.5rem; letter-spacing:.02em;
}
.colophon__brand .dot { color:var(--accent); }
.colophon__brand a { color:var(--ink); text-decoration:none; }
.colophon__brand small {
  display:block; font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:.8rem; color:var(--ink-soft); margin-top:.25rem;
  font-weight:400; letter-spacing:.08em;
}
.colophon__notes {
  font-family:'Noto Sans JP', sans-serif; font-weight:400;
  font-size:.88rem; color:var(--ink-soft); line-height:1.9; letter-spacing:.02em;
}
.colophon__notes strong { color:var(--accent); font-weight:500; }
.colophon__notes a { color:var(--warm); text-decoration:none; }
.colophon__notes a:hover { color:var(--accent); }
.colophon__sep { color:var(--line); margin:0 .5rem; }

/* 地域バナー */
.region-banner {
  max-width:1100px; margin:0 auto; padding:1rem 2rem 0;
}
.region-banner__wrap {
  position:relative; overflow:hidden; border:1px solid var(--line);
}
.region-banner img {
  display:block; width:100%; height:auto; max-height:260px;
  object-fit:cover; filter:contrast(.98) saturate(.95);
}
.region-banner__cap {
  position:absolute; bottom:.5rem; right:.75rem;
  font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:.78rem; color:rgba(255,255,255,0.94); letter-spacing:.08em;
  background:rgba(22,16,14,0.5); padding:.25rem .65rem;
}

/* 受賞・メディアセクション */
.acc-list {
  display:flex; flex-direction:column; border:1px solid var(--line);
  margin-bottom:1rem;
}
.acc-card {
  background:var(--bg); padding:1.25rem 1.5rem;
  display:grid; grid-template-columns:auto 1fr auto; gap:1rem;
  align-items:center;
  border-bottom:1px solid var(--line);
  transition:background .3s;
}
.acc-card:last-child { border-bottom:none; }
.acc-card:hover { background:var(--paper); }
.acc-card--award { border-left:3px solid var(--accent); }
.acc-card--global { border-left:3px solid var(--warm); }
.acc-card--media { border-left:3px solid var(--line); }
.acc-type {
  font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:.85rem; color:var(--accent); letter-spacing:.08em;
  min-width:5em;
}
.acc-type.warm { color:var(--warm); }
.acc-type.mute { color:var(--ink-soft); }
.acc-title {
  font-family:'Shippori Mincho', serif; font-weight:700;
  font-size:1.05rem; color:var(--ink); line-height:1.45;
}
.acc-brand {
  font-family:'Noto Sans JP', sans-serif; font-weight:400;
  font-size:.88rem; color:var(--ink-soft); margin-top:.25rem;
}
.acc-year {
  font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:1.05rem; color:var(--ink-soft); letter-spacing:.05em;
}
@media (max-width:640px) {
  .acc-card { grid-template-columns:1fr; gap:.4rem; }
  .acc-year { text-align:left; }
}

/* テイスティングセクション */
.tasting-list {
  display:flex; flex-direction:column; border:1px solid var(--line);
}
.tasting-card {
  background:var(--bg); padding:1.5rem 1.75rem;
  border-bottom:1px solid var(--line);
}
.tasting-card:last-child { border-bottom:none; }
.tasting-brand {
  font-family:'Shippori Mincho', serif; font-weight:700;
  font-size:1.15rem; margin-bottom:.85rem; color:var(--ink);
  letter-spacing:.02em;
}
.tasting-notes {
  font-size:1rem; color:var(--ink); line-height:1.95; margin-bottom:1rem;
  font-weight:400;
}
.tasting-meta {
  display:flex; flex-wrap:wrap; gap:.4rem 1.2rem;
  font-size:.88rem; color:var(--ink-soft); margin-bottom:.6rem;
}
.tasting-meta__row { display:inline-flex; align-items:baseline; }
.tasting-meta strong {
  color:var(--accent); font-weight:700; margin-right:.5rem;
  font-family:'Zen Kaku Gothic Antique', sans-serif;
  font-size:.78rem; letter-spacing:.1em;
  text-transform:uppercase;
}
.tasting-source {
  font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:.85rem; color:var(--ink-mute); margin-top:.6rem;
  padding-top:.6rem; border-top:1px dotted var(--line);
}
.tasting-source a {
  color:var(--ink-soft); text-decoration:none;
  border-bottom:1px solid var(--line);
}
.tasting-source a:hover { color:var(--accent); border-bottom-color:var(--accent); }
"""


HEAD = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{seo_title} — saketto.</title>
<meta name="description" content="{seo_desc}">
{seo}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@400;500;700&family=Zen+Kaku+Gothic+Antique:wght@400;500;700&family=Noto+Sans+JP:wght@400;500&family=Cormorant+Garamond:ital,wght@0,400;1,400&display=swap">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@400;500;700&family=Zen+Kaku+Gothic+Antique:wght@400;500;700&family=Noto+Sans+JP:wght@400;500&family=Cormorant+Garamond:ital,wght@0,400;1,400&display=swap" media="print" onload="this.media=&#39;all&#39;">
<noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@400;500;700&family=Zen+Kaku+Gothic+Antique:wght@400;500;700&family=Noto+Sans+JP:wght@400;500&family=Cormorant+Garamond:ital,wght@0,400;1,400&display=swap"></noscript>
<style>{css}</style>
{head_extra}
</head>
<body>
<main>
"""


# ボトル画像の無い銘柄のカードに置く線画（実物の写真ではないと分かる、ごく薄い瓶の輪郭）
_BOTTLE_SVG = ('<svg viewBox="0 0 40 90" width="34" height="76" fill="none" stroke="currentColor" '
               'stroke-width="1.4" stroke-linejoin="round"><path d="M16 4h8v5h-8z"/>'
               '<path d="M16.5 9v13c0 4-8.5 8-8.5 16v44a4 4 0 0 0 4 4h16a4 4 0 0 0 4-4V38c0-8-8.5-12-8.5-16V9"/></svg>')


def render_brand_card(brand, idx=0, brewery_slug="", with_thumb=False):
    name = brand["name"]
    href = f"../brand/{brewery_slug}-{idx}.html" if brewery_slug else "#"

    # スペック行（度数 ／ 容量）
    sp = []
    if brand.get("abv") is not None:
        sp.append(f'度数 {brand["abv"]}%')
    if brand.get("volume_ml") is not None:
        sp.append(f'{brand["volume_ml"]}ml')
    spec_html = f'<div class="brand-card__spec">{" ／ ".join(sp)}</div>' if sp else ''

    # 副原料ボックス（米のみは「原料」表記、自己矛盾を回避）
    subs = [s for s in (brand.get("sub_ingredients") or []) if s]
    non_rice = [s for s in subs if "米のみ" not in s]
    if non_rice:
        sub_label, sub_val = "副原料", "、".join(non_rice)
    elif subs:
        sub_label, sub_val = "原料", ("米麹のみ" if any("米麹100%" in s for s in subs) else "米と米麹のみ")
    else:
        sub_label, sub_val = "副原料", "公式非開示"
    sub_html = f'<div class="brand-card__sub"><span class="brand-card__sub-label">{sub_label}</span>{sub_val}</div>'

    note = brand.get("note", "")
    note_html = f'<p class="brand-card__note">{note}</p>' if note else ''

    if brand.get("price") is not None:
        price_html = f'<div class="brand-card__price">参考価格 <b>¥{brand["price"]:,}</b><small>記載時点</small></div>'
    else:
        price_html = '<div class="brand-card__price brand-card__price--na">価格は各リンク先でご確認ください</div>'

    # 実購入できる銘柄だけボタンを出す（買えない酒は非表示）。先頭リンクを右寄せ(--buy)にする。
    _shop = []
    rk = resolve_rakuten(brewery_slug, idx, name) if RAKUTEN_ENABLED else None
    yh = resolve_yahoo(brewery_slug, idx, name) if YAHOO_ENABLED else None
    az = resolve_amazon(brewery_slug, idx, name) if AMAZON_ENABLED else None
    if rk:
        _shop.append(("楽天市場で探す →", rk, "rakuten"))
    if yh:
        _shop.append(("Yahoo!で探す →", yh, "yahoo"))
    if az:
        _shop.append(("Amazonで探す →", az, "amazon"))
    if amazon_note(brewery_slug, idx):
        price_html += f'<div class="brand-card__price brand-card__price--na">{amazon_note(brewery_slug, idx)}</div>'
    shop_html = ''
    for _label, _url, _kind in _shop:
        shop_html += (f'<a class="brand-card__buybtn brand-card__buybtn--{_kind}" '
                      f'href="{_url}" target="_blank" rel="nofollow sponsored noopener">{_label}</a>')
    body_html = f"""{spec_html}
        {sub_html}
        {note_html}
        {price_html}"""
    if with_thumb:
        # 同じ蔵のカードは形をそろえる：瓶の画像が無い銘柄も同じ枠に線画を置く（写真が無いことが分かる見せ方）
        _bf = bottle_file(brewery_slug, idx)
        thumb = (f'<a class="brand-card__thumb" href="{href}" tabindex="-1" aria-hidden="true">'
                 f'<img src="../assets/images/bottles/t/{_bf}" alt="" width="168" height="360" '
                 f'loading="lazy" decoding="async"></a>') if _bf else (
                 '<div class="brand-card__thumb brand-card__thumb--none" aria-hidden="true">' + _BOTTLE_SVG + '</div>')
        body_html = f'<div class="brand-card__main"><div class="brand-card__text">{body_html}</div>{thumb}</div>'
    return f"""
      <div class="brand-card" id="b{idx}">
        <div class="brand-card__no">{sum(1 for i, _ in listed(brewery_slug) if i <= idx):02d}</div>
        <h3 class="brand-card__title"><span class="role-chip role-chip--brand brand-card__chip">銘柄</span><a class="brand-card__name" href="{href}">{name}</a></h3>
        {body_html}
        <div class="brand-card__links">
          <a class="brand-card__shoplink" href="{href}">銘柄の詳細を見る →</a>
          {shop_html}
        </div>
      </div>"""


def render(brewery, index, prev_brewery, next_brewery):
    n = index + 1
    total = len(BREWERIES)
    brands = BRANDS.get(brewery["slug"], [])

    philosophy_short = brewery.get("philosophy", "")[:120].replace('"', "'")
    about_text = about_of(brewery["slug"]) or ""

    # ── ファクトシート（蔵のデータ） ──
    slug = brewery["slug"]
    fact_rows = []

    def fact(label, value):
        if value:
            fact_rows.append(f'<div class="fact-row"><div class="fact-row__label">{label}</div><div class="fact-row__value">{value}</div></div>')

    _addr = (VI.get(brewery["slug"]) or {}).get("address")
    fact("所在地", _addr or f'{brewery["prefecture"]}・{brewery["city"]}')
    fact("創業", (f'{brewery["founded"]}年' if str(brewery.get("founded", "")).isdigit() else brewery.get("founded")) if brewery.get("founded") else None)
    fact("代表者", founder_of(slug))
    fact("協会", "クラフトサケブリュワリー協会 加盟" if brewery.get("association") else "非加盟")
    fact("収録銘柄", f'{len(listed(brewery["slug"]))} 銘柄' if brands else None)
    if slug in FURUSATO:
        _band = furusato_range(slug)
        _fz = ((f'寄附額 {_band[0]:,}円' + ('' if _band[0] == _band[1] else '〜')) if _band else '返礼品あり') \
            if furusato_accepting(slug) else 'いまは品切れ中'
        fact("ふるさと納税", f'<a href="#furusato">返礼品を見る</a>（{_fz}）')

    subs = []
    for br in brands:
        for ing in (br.get("sub_ingredients") or []):
            base = ing.split("（")[0].strip()
            if base and base != "米のみ" and base not in subs:
                subs.append(base)
    if not subs and brands:
        subs = ["米のみ（副原料を使わない純米仕込み）"]
    # 副原料は「副原料から探す」ハブの該当カテゴリへ送る（ここが唯一の横移動導線だった）。
    # ただし sub_ingredients には「花酛」「ベルギービール製法」のような
    # 副原料でない製法・酒母の語も混ざっている。これらを副原料ハブへ送ると
    # 「花酛＝茶葉・ハーブ」と読ませてしまうので、解説記事側へ振り分ける。
    _METHOD_GUIDE = {"花酛": "hanamoto", "木桶": "kioke", "全麹": "zenkoji"}

    def _sub_link(name):
        for term, slug in _METHOD_GUIDE.items():
            if term in name:
                return f'<a href="../guide/{slug}">{name}</a>'
        cat = categorize_ingredient(name)
        if not cat:
            return name  # 「◯◯製法」等は副原料ではないのでリンクしない
        return f'<a href="../subingredients/#cat-{cat}">{name}</a>'
    fact("主な副原料", SUBS_NOTE.get(slug) or (("・".join(_sub_link(s) for s in subs[:12]) + ("ほか" if len(subs) > 12 else "")) if subs else None))

    mtags = method_tags_for(slug)
    if mtags:
        chips = []
        for label, cnt in mtags:
            badge = f'<span class="fact-tag__n">{cnt}</span>' if cnt > 1 else ''
            href = _METHOD_LINK.get(label)
            if href:
                chips.append(f'<a class="fact-tag fact-tag--link" href="{href}">{label}{badge}</a>')
            else:
                chips.append(f'<span class="fact-tag">{label}{badge}</span>')
        fact("製法・特徴", '<div class="fact-tags">' + "".join(chips) + '</div>')

    if brewery.get("official_url"):
        host = brewery["official_url"].split("//")[-1].split("/")[0]
        fact("公式サイト", f'<a href="{brewery["official_url"]}" target="_blank" rel="noopener">{host}</a>')

    factsheet_html = ('<div class="factsheet">' + "".join(fact_rows) + '</div>') if fact_rows else ''

    assoc_html = '<span class="hero__assoc">CRAFTSAKE ASSOC.</span>' \
        if brewery.get("association") else ''

    prev_html = ""
    if prev_brewery:
        prev_html = f'<a href="{prev_brewery["slug"]}.html"><small>← Prev. No. {(index):02d}</small>{prev_brewery["name"]}</a>'
    else:
        prev_html = '<span></span>'

    next_html = ""
    if next_brewery:
        next_html = f'<a class="next" href="{next_brewery["slug"]}.html"><small>Next No. {(index+2):02d} →</small>{next_brewery["name"]}</a>'
    else:
        next_html = '<span></span>'

    # 1銘柄でもボトル画像がある蔵は、全カードにサムネイル枠を付ける（カードの形をそろえる）
    _with_thumb = any(bottle_file(brewery["slug"], i) for i in range(len(brands)))
    brand_cards_html = ''.join(render_brand_card(b, i, brewery["slug"], _with_thumb) for i, b in listed(brewery["slug"]))
    _thumb_note = ('ボトルの画像は、商品写真をもとに作り直したイメージです（線画は画像の無い銘柄）。' if _with_thumb else '')
    if not brands:
        brand_cards_html = ('<div class="no-brands">銘柄カードは準備中です。いま出ている酒は、下の<a href="#faq">よくある質問</a>にまとめています。</div>'
                            if BREWERY_FAQ.get(brewery["slug"]) else '<div class="no-brands">銘柄情報は調査中です</div>')

    # 1つの店がこの蔵の酒をまとめて扱っているときの「店でまとめて探す」（moshimo_link.BREWERY_SHOPS）
    _bshops = brewery_shop_links(brewery["slug"])
    brewery_shops_html = (
        '<div class="brewery-shops"><p class="brewery-shops__lead">取扱店でまとめて探す'
        '<small>（在庫は商品ごとに異なります）</small></p><div class="brewery-shops__btns">'
        + ''.join(f'<a class="brand-card__buybtn brand-card__buybtn--{k}" href="{u}" target="_blank" '
                  f'rel="nofollow sponsored noopener">{l}</a>' for l, u, k in _bshops)
        + '</div><p class="brewery-shops__pr">PR ／ アフィリエイトリンクを含みます</p></div>'
    ) if _bshops else ''

    # 受賞・メディア
    brewery_awards = AWARDS.get(brewery["slug"], [])
    awards_cards = []
    extra_sources = list(ABOUT_SOURCES.get(brewery["slug"], []))
    for it in brewery_awards:
        typ = it["type"]
        if typ == "media":
            continue  # メディア露出は掲載しない（キリがなく格が弱いため）
        label = {"award": "AWARD", "global": "GLOBAL"}.get(typ, "")
        cls = {"award": "award", "global": "global"}.get(typ, "")
        type_cls = {"award": "", "global": " warm"}.get(typ, "")
        year_html = f'<div class="acc-year">{it["year"]}</div>' if it.get("year") else '<div class="acc-year">—</div>'
        brand_html = f'<div class="acc-brand">{it["brand"]}</div>' if it.get("brand") else ''
        if it.get("brand") and "ICC SAKE AWARD" in it["title"]:
            # ICC は蔵に贈られる賞。brand は「その順位を決めた試合で出した酒」
            _match = icc_match_label(it["title"])
            _ev = f'（{it["event"].replace("ICC ", "")}）' if it.get("event") else ''
            brand_html = f'<div class="acc-brand">{_match}「{it["brand"]}」{_ev}</div>'
        awards_cards.append(f"""
      <div class="acc-card acc-card--{cls}">
        <div class="acc-type{type_cls}">— {label}</div>
        <div><div class="acc-title">{it["title"]}</div>{brand_html}</div>
        {year_html}
      </div>""")
        if it.get("source"):
            extra_sources.append(it["source"])
    awards_html_block = '<div class="acc-list">' + ''.join(awards_cards) + '</div>' if awards_cards else ''

    # テイスティング
    brewery_tasting = TASTING.get(brewery["slug"], [])
    tasting_cards = []
    for t in brewery_tasting:
        meta_rows = []
        if t.get("temp"):
            meta_rows.append(f'<span class="tasting-meta__row"><strong>温度</strong>{t["temp"]}</span>')
        if t.get("pairing"):
            meta_rows.append(f'<span class="tasting-meta__row"><strong>ペアリング</strong>{t["pairing"]}</span>')
        meta_html = f'<div class="tasting-meta">{"".join(meta_rows)}</div>' if meta_rows else ''
        src_html = (
            f'<div class="tasting-source">出典：<a href="{t["source_url"]}" target="_blank" rel="noopener">{t.get("source_name","出典")}</a></div>'
            if t.get("source_url") else ''
        )
        tasting_cards.append(f"""
      <div class="tasting-card">
        <div class="tasting-brand">{t["brand"]}</div>
        <div class="tasting-notes">{t["notes"]}</div>
        {meta_html}
        {src_html}
      </div>""")
        if t.get("source_url"):
            extra_sources.append(t["source_url"])
    tasting_html_block = '<div class="tasting-list">' + ''.join(tasting_cards) + '</div>' if tasting_cards else ''

    # セクション番号の動的計算
    # セクション番号の動的計算（読む順＝銘柄→訪ねる→味→受賞→近隣→出典）
    section_n = 3
    # 訪ねる（その場で飲める・買える・見学）。公式で確かめた事実だけ（tools/visit_info.py）
    _v = VI.get(brewery["slug"]) or {}
    _v_rows = [(lab, _v.get(k)) for lab, k in (("飲む", "drink"), ("買う", "buy"), ("見学・体験", "tour"),
                                               ("アクセス", "access"), ("訪ねる前に", "caution"))
               if _v.get(k)]
    # 公式サイトでない（紹介記事など）ときはリンクしない
    _v_official = _v.get("official", brewery.get("official_url"))
    visit_section_num = None
    if any(_v.get(k) for k in ("drink", "buy", "tour", "caution")):
        visit_section_num = section_n
        section_n += 1
        extra_sources.extend(_v.get("sources") or [])
    # よくある質問（tools/brewery_faq.py。検索語に一次ソースの事実で答える）
    _faq = BREWERY_FAQ.get(brewery["slug"]) or []
    faq_section_num = None
    if _faq:
        faq_section_num = section_n
        section_n += 1
        for _q, _a, _srcs in _faq:
            extra_sources.extend(_srcs or [])
    awards_section_num = None
    tasting_section_num = None
    if tasting_html_block:
        tasting_section_num = section_n
        section_n += 1
    if awards_html_block:
        awards_section_num = section_n
        section_n += 1
    # ふるさと納税の返礼品があれば、蔵ページから直接寄附できるようにする。
    # 以前は「ふるさと納税から探す」の内部リンク1本だけで、37本のアフィリリンクが
    # /furusato/ の1ページにしか無かった。
    furusato_section_num = section_n if furusato_has(brewery["slug"]) else None
    if furusato_section_num:
        section_n += 1
    nearby_section_num = section_n
    section_n += 1
    sources_section_num = section_n

    furusato_section = furusato_render(
        brewery["slug"], brewery["name"], rel="../",
        section_num=furusato_section_num) if furusato_section_num else ""

    # 蔵バナー（蔵専用イメージ優先・無ければ地域イメージ）。AI生成のため「画像はイメージ」を併記
    _kura_img = REPO_ROOT / "assets" / "images" / "brewery" / f'{brewery["slug"]}.webp'
    region_img_name = REGION_IMG.get(brewery["region"], "")
    if _kura_img.exists():
        _img_src = f'../assets/images/brewery/{brewery["slug"]}.webp'
    elif region_img_name:
        _img_src = f'../assets/images/{region_img_name}.webp'
    else:
        _img_src = ""
    # ファーストビューのバナーなので lazy にしない（LCP対策）
    region_banner = (
        f'<figure class="region-banner"><div class="region-banner__wrap">'
        f'<img src="{_img_src}" alt="" fetchpriority="high" width="1376" height="768">'
        f'<span class="region-banner__cap">画像はイメージ</span>'
        f'</div></figure>'
    ) if _img_src else ''

    # 出典 - 公式 + 受賞/テイスティングの出典
    src_links = [f'<li><a href="{brewery["official_url"]}" target="_blank" rel="noopener">{brewery["official_url"]}</a></li>']
    seen = set([brewery["official_url"]])
    for u in extra_sources:
        if u and u not in seen:
            src_links.append(f'<li><a href="{u}" target="_blank" rel="noopener">{u}</a></li>')
            seen.add(u)
    sources_html = ''.join(src_links)

    _vc = (_v.get("checked") or VI.CHECKED).split("-")
    visit_section = f"""
  <section class="section" id="visit">
    <div class="section-meta">
      <span class="section-meta__num">No. {visit_section_num:02d}</span>
      <h2 class="section-meta__label">VISIT / 訪ねる</h2>
      <span class="section-meta__rule"></span>
    </div>
    <div class="factsheet">{''.join(f'<div class="fact-row"><div class="fact-row__label">{lab}</div><div class="fact-row__value">{val}</div></div>' for lab, val in _v_rows)}</div>
    <p class="brands-note visit-note">{int(_vc[0])}年{int(_vc[1])}月{int(_vc[2])}日に公式サイトなどで確かめた内容です。営業日・時間・料金は変わることがあるので、訪ねる前に{(f'<a href="{_v_official}" target="_blank" rel="noopener">蔵の公式サイト</a>') if _v_official else "蔵の最新の案内"}で確かめてください。ほかの蔵は<a href="../guide/nomeru-kura.html{VI.anchor(brewery["slug"])}">クラフトサケが飲める醸造所</a>にまとめています。</p>
  </section>""" if visit_section_num else ''

    _fc = FAQ_CHECKED_BY.get(brewery["slug"], FAQ_CHECKED).split("-")
    faq_section = f"""
  <section class="section" id="faq">
    <div class="section-meta">
      <span class="section-meta__num">No. {faq_section_num:02d}</span>
      <h2 class="section-meta__label">Q&amp;A / よくある質問</h2>
      <span class="section-meta__rule"></span>
    </div>
    <div class="kura-faq">{''.join(f'<div class="kura-faq__item"><h3 class="kura-faq__q">{q}</h3><p class="kura-faq__a">{a}</p></div>' for q, a, _ in _faq)}</div>
    <p class="brands-note visit-note">{int(_fc[0])}年{int(_fc[1])}月{int(_fc[2])}日に、公式サイトなど下の出典で確かめた内容です。</p>
  </section>""" if faq_section_num else ''

    awards_section = f"""
  <section class="section">
    <div class="section-meta">
      <span class="section-meta__num">No. {awards_section_num:02d}</span>
      <h2 class="section-meta__label">ACCOLADES & GLOBAL</h2>
      <span class="section-meta__rule"></span>
    </div>
    {awards_html_block}
    <p class="section-morelink"><a href="../awards/">全蔵の受賞・海外進出を見る →</a></p>
  </section>""" if awards_section_num else ''

    tasting_section = f"""
  <section class="section">
    <div class="section-meta">
      <span class="section-meta__num">No. {tasting_section_num:02d}</span>
      <h2 class="section-meta__label" style="margin:0">TASTING NOTES / {len(brewery_tasting)} 銘柄</h2>
      <span class="section-meta__rule"></span>
    </div>
    <p class="brands-note">造り手・取扱店・媒体などが公開している記述を、出典付きで引用しています。当サイトの感想ではありません。</p>
    {tasting_html_block}
  </section>""" if tasting_section_num else ''

    # ── 同じ地域の蔵（各ページが prev/next しか出口を持たず行き止まりだったため） ──
    same_region = [b for b in BREWERIES
                   if b["region"] == brewery["region"] and b["slug"] != slug]
    if not same_region:  # 沖縄のように地域内が1蔵だけの場合は全蔵一覧へ逃がす
        nearby_cards = ''
    else:
        nearby_cards = ''.join(
            f'<a class="nearby-card" href="{b["slug"]}.html">'
            f'<span class="nearby-card__pref">{b["prefecture"]}・{b["city"]}</span>'
            f'<span class="nearby-card__name">{b["name"]}</span>'
            + (f'<span class="nearby-card__n">{len(listed(b["slug"]))} 銘柄</span>'
               if BRANDS.get(b["slug"]) else
               '<span class="nearby-card__n">銘柄情報は準備中</span>')
            + '</a>' for b in same_region)
    nearby_section = f"""
  <section class="section">
    <div class="section-meta">
      <span class="section-meta__num">No. {nearby_section_num:02d}</span>
      <h2 class="section-meta__label" style="margin:0">NEARBY / {brewery["region"]}の蔵</h2>
      <span class="section-meta__rule"></span>
    </div>
    {('<div class="nearby">' + nearby_cards + '</div>') if nearby_cards
     else f'<p class="brands-note">{brewery["region"]}に収録している蔵は現在この1蔵のみです。</p>'}
    <p class="section-morelink"><a href="../region/#{region_anchor(brewery["region"])}">{brewery["region"]}の蔵をすべて見る →</a></p>
  </section>"""

    _visit_label = (f"。「訪ねる」は{int(_vc[0])}年{int(_vc[1])}月" if visit_section_num else "")
    # 2026-12-10・12-23 に銘柄を追加・再確認した蔵は確認時期の幅を出す（追加分は12月、既存分は8月）
    # 2026-12-26 に新しく加えた蔵は、全銘柄を12月に確認している
    _dl = list(_DETAILS.get(slug, []))
    _brand_chk = "2026年12月" if _dl and all("_check_20261226" in d or "_check_20261227" in d for d in _dl) else "2026年8月〜12月" if any("_check_20261210" in d or "_check_20261223" in d or "_check_20261226" in d or "_check_20261227" in d for d in _DETAILS.get(slug, [])) else "2026年8月"
    _faq_label = (f"。よくある質問と蔵の紹介は{int(_fc[0])}年{int(_fc[1])}月に確認" if faq_section_num else "")
    sources_section = f"""
  <section class="section">
    <div class="section-meta">
      <span class="section-meta__num">No. {sources_section_num:02d}</span>
      <h2 class="section-meta__label" style="margin:0">SOURCES ／ 出典</h2>
      <span class="section-meta__rule"></span>
    </div>
    <p class="brands-note">このページの情報は下記の一次ソースで確認しています（銘柄情報の確認 {_brand_chk}{_visit_label}{_faq_label}）。</p>
    <div class="sources"><ul>{sources_html}</ul></div>
  </section>"""

    _path = f"/brewery/{brewery['slug']}.html"
    # 検索結果での見え方は seo_meta.py（GSCの検索語とページ内の事実から1蔵ずつ書いた）。無い蔵は従来の型
    _n_brands = len(listed(brewery["slug"]))  # 銘柄セクションの見出しと同じ数え方
    _seo_t, _seo_d = BREWERY_SEO.get(brewery["slug"], (
        f"{brewery['name']}｜{brewery['prefecture']}のクラフトサケ醸造所",
        f"{brewery['name']}（{brewery['prefecture']}・{brewery['city']}）のクラフトサケ醸造所情報。{philosophy_short}"))
    _seo_t, _seo_d = _seo_t.format(n=_n_brands), _seo_d.format(n=_n_brands)
    _bdesc = _seo_d
    _org = {"@context": "https://schema.org/", "@type": "Organization" if brewery["slug"] in NO_OWN_BREWERY else ["Brewery", "LocalBusiness"],
            "@id": SITE_URL + _path + "#brewery",
            "name": brewery["name"],
            "address": {"@type": "PostalAddress", "addressRegion": brewery["prefecture"],
                        "addressLocality": brewery["city"].split("（")[0] if brewery["slug"] in NO_OWN_BREWERY else brewery["city"], "addressCountry": "JP",
                        **({"streetAddress": _v["address"].removeprefix(brewery["prefecture"])} if _v.get("address") else {})},
            "url": SITE_URL + _path,
            "description": philosophy_short}
    if brewery.get("official_url"):
        _org["sameAs"] = [brewery["official_url"]]
    _kura_og = REPO_ROOT / "assets" / "images" / "brewery" / f'{brewery["slug"]}.webp'
    _og_img = (SITE_URL + f'/assets/images/brewery/{brewery["slug"]}.webp') if _kura_og.exists() else None
    seo = seo_head(_path, _seo_t,
                   _bdesc, og_type="website", image=_og_img, jsonld=[
        _org,
        breadcrumb([("トップ", "/"), ("蔵から探す", "/brewery/"), (brewery["name"], _path)]),
    ])
    html = HEAD.format(seo_title=_seo_t, seo_desc=_seo_d,
                       css=CSS, head_extra=head_extra(), seo=seo)

    html += f"""
  <div class="masthead">
    <div class="left">
      <a class="brand-link" href="../index.html"><span class="accent-dot"></span>SAKETTO</a>
      <span>BREWERY No. {n:02d} / {total}</span>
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
  <nav class="crumbs" aria-label="現在地">
    <a href="../index.html">トップ</a><span class="crumbs__sep">／</span>
    <a href="../brewery/">蔵</a><span class="crumbs__sep">／</span>
    <span aria-current="page">{brewery['name']}</span>
  </nav>

  {region_banner}

  <section class="hero">
    <div class="hero__rolerow">
      <span class="role-chip role-chip--kura">蔵</span>
      <span class="hero__rolenote">BREWERY No. {n:02d} / {total} ・ {brewery["prefecture"]}の{"造り手（自社の醸造所はまだない）" if brewery["slug"] in NO_OWN_BREWERY else "醸造所（造り手）"}</span>
    </div>
    <h1 class="hero__name">{brewery["name"]}</h1>
    <div class="hero__kana">{brewery["name_kana"]}</div>
    <dl class="hero__meta">
      <span class="group"><dt>所在</dt><dd>{brewery["prefecture"]}・{brewery["city"]}</dd></span>
      <span class="group"><dt>創業</dt><dd>{brewery["founded"]}</dd></span>
      <span class="group"><dt>地域</dt><dd>{brewery["region"]}</dd></span>
      <span class="group"><dt>公式</dt><dd><a href="{brewery["official_url"]}" target="_blank" rel="noopener">サイトを見る</a></dd></span>
      {('<span class="group">' + assoc_html + '</span>') if assoc_html else ''}
    </dl>
  </section>

  <section class="section" style="padding-top:3rem">
    <div class="section-meta">
      <span class="section-meta__num">No. 01</span>
      <h2 class="section-meta__label">ABOUT / この蔵について</h2>
      <span class="section-meta__rule"></span>
    </div>
    <p class="story">{brewery["philosophy"]}</p>
    {(f'<p class="about-body">{about_text}</p>') if about_text else ''}
    {factsheet_html}
    <p class="features">{brewery["features"]}</p>
  </section>

  <div class="divider">
    <div class="rule"></div>
    <div class="ornament outer"></div>
    <div class="ornament"></div>
    <div class="ornament outer"></div>
    <div class="rule"></div>
  </div>

  <section class="section">
    <div class="section-meta">
      <span class="section-meta__num">No. 02</span>
      <h2 class="section-meta__label">BRANDS / {len(listed(brewery["slug"]))} 銘柄</h2>
      <span class="section-meta__rule"></span>
    </div>
    <p class="brands-note">価格は記載時点の参考値です。最新の価格・在庫は各リンク先でご確認ください。少量生産・限定流通のため、店頭・店内提供のみの銘柄もあります。{_thumb_note}</p>
    <div class="brands">{brand_cards_html}
    </div>
    {brewery_shops_html}
  </section>

  {visit_section}

  {faq_section}

  {tasting_section}

  {awards_section}

  {furusato_section}

  {nearby_section}

  {sources_section}

  <nav class="nav-prev-next">
    {prev_html}
    {next_html}
  </nav>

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
        価格・度数は公式サイトでご確認ください<span class="colophon__sep">／</span>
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
    return html


def main():
    count = 0
    for i, brewery in enumerate(BREWERIES):
        prev_b = BREWERIES[i - 1] if i > 0 else None
        next_b = BREWERIES[i + 1] if i < len(BREWERIES) - 1 else None
        html = render(brewery, i, prev_b, next_b)
        out_path = OUT_DIR / f'{brewery["slug"]}.html'
        out_path.write_text(with_amazon_tag(html), encoding="utf-8")
        count += 1
        print(f"  {brewery['slug']:30s}  {brewery['name']}")
    print(f"\n✓ 生成完了: {count}件 ({OUT_DIR})")


if __name__ == "__main__":
    main()
