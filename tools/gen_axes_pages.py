# -*- coding: utf-8 -*-
"""saketto / 逆引きハブページ生成スクリプト

副原料軸・地域軸・ジャンル軸＋ふるさと納税・受賞の5ハブページを生成する。
実行: cd ツール/saketto_repo/tools && python gen_axes_pages.py
"""

import os
import re
import sys
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, os.path.dirname(__file__))
from breweries_master import BREWERIES, REGIONS, by_slug
from breweries_brands import BRANDS, is_alias
from awards import AWARDS, WCSA_2026, WCSA_2026_SOURCE, icc_event_key, icc_match_label
from urllib.parse import quote

from furusato_data import (
    FURUSATO, PORTAL_NAMES, PORTAL_ORDER, shown_portals, CHECKED_LABEL, best_url, price_range,
    is_accepting, item_count, items_of,
)
from moshimo_link import rakuten_url, rakuten_search
from a8_link import (
    portal_href as a8_portal_href, portal_search_href as a8_search_href,
    is_available as a8_available, render_pixel as a8_pixel,
)
from site_common import head_extra, seo_head, breadcrumb, website_node, SITE_URL, pr_notice
from bottle_images import thumb_tag, furusato_thumb_tag, BOTTLE_IMAGES, FURUSATO_ALIASES


REPO_ROOT = Path(__file__).resolve().parent.parent  # saketto_repo/


# ────────────── 共通CSS（簡易・蔵詳細と同系統） ──────────────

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
  font-family:'Noto Sans JP', sans-serif; font-weight:400;
  line-height:1.8; -webkit-font-smoothing:antialiased; text-rendering:optimizeLegibility;
  overflow-x:hidden; font-size:16px;
}
body::before {
  content:""; position:fixed; inset:0; pointer-events:none; z-index:0;
  background-image:
    radial-gradient(ellipse 1.5px 2.2px at 18% 22%, rgba(184,73,58,0.035) 60%, transparent 70%),
    radial-gradient(ellipse 1.2px 1.8px at 67% 38%, rgba(139,115,85,0.04) 60%, transparent 70%),
    radial-gradient(ellipse 1.5px 2.3px at 42% 71%, rgba(26,23,23,0.025) 60%, transparent 70%);
  background-size: 64px 64px, 96px 96px, 80px 80px;
}
main { position:relative; z-index:1; }

.masthead {
  border-bottom:1px solid var(--line); padding:1rem 2rem;
  display:flex; justify-content:space-between; align-items:center;
  font-family:'Zen Kaku Gothic Antique', sans-serif; font-weight:500;
  font-size:.8rem; letter-spacing:.12em; color:var(--ink-soft); text-transform:uppercase;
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

.hero {
  max-width:1100px; margin:0 auto; padding:5rem 2rem 3rem;
}
.hero__eyebrow {
  font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:.95rem; color:var(--accent); letter-spacing:.15em;
  margin-bottom:1rem;
}
.hero__title {
  font-family:'Shippori Mincho', serif; font-weight:700;
  font-size:clamp(2.5rem, 6vw, 4rem);
  letter-spacing:.02em; line-height:1.2; color:var(--ink);
  margin-bottom:1rem;
}
.hero__title .accent { color:var(--accent); }
.hero__lede {
  font-size:1.05rem; color:var(--ink-soft); max-width:680px;
  border-left:3px solid var(--accent); padding-left:1.5rem; line-height:1.9;
  font-weight:400;
}
.hero__guide {
  font-family:'Zen Kaku Gothic Antique', sans-serif;
  font-size:.92rem; color:var(--ink-mute); max-width:680px;
  margin-top:1.6rem; line-height:2.1; letter-spacing:.02em; font-weight:400;
}
.hero__guide a { color:var(--accent); text-decoration:none; border-bottom:1px solid var(--accent); padding-bottom:1px; }
.hero__guide a:hover { color:var(--accent-deep); border-color:var(--accent-deep); }

.section { max-width:1100px; margin:0 auto; padding:0 2rem 4rem; }
.section-meta {
  display:flex; align-items:baseline; gap:1.25rem; margin-bottom:1.5rem;
}
.section-meta__num {
  font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:1.15rem; color:var(--accent); letter-spacing:.05em;
}
.section-meta__label {
  font-family:'Zen Kaku Gothic Antique', sans-serif;
  font-size:.88rem; font-weight:700; letter-spacing:.18em; color:var(--ink);
  text-transform:uppercase;
}
.section-meta__count {
  font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:1rem; color:var(--ink-soft); letter-spacing:.05em;
}
.section-meta__rule { flex:1; height:1px; background:var(--line); }

.cat-title {
  font-family:'Shippori Mincho', serif; font-weight:700;
  font-size:1.65rem; letter-spacing:.02em; color:var(--ink);
  margin-bottom:.6rem;
}
.cat-title .accent { color:var(--accent); }
.cat-desc {
  font-size:.98rem; color:var(--ink-soft); margin-bottom:1.5rem; line-height:1.8;
  font-weight:400;
}

.entries {
  display:flex; flex-direction:column;
  border:1px solid var(--line);
  margin-bottom:3rem;
}
.entry {
  background:var(--bg); padding:1.1rem 1.5rem;
  display:grid; grid-template-columns:1fr; gap:.4rem;
  transition:background .3s;
  text-decoration:none; color:var(--ink);
  border-bottom:1px solid var(--line);
}
.entry:last-child { border-bottom:none; }
@media (min-width:760px) {
  .entry { grid-template-columns:1.5fr 1fr 1fr; align-items:center; gap:1rem; }
}
.entry:hover { background:var(--paper); }
.entry__brand {
  font-family:'Shippori Mincho', serif; font-weight: 700;
  font-size:1.08rem; color:var(--ink); line-height:1.5;
}
.entry__brewery {
  font-family:'Noto Sans JP', sans-serif; font-weight:400;
  font-size:.88rem; color:var(--ink-soft); letter-spacing:.02em;
  margin-top:.15rem;
}
.entry__brewery::before { content:"— "; color:var(--accent); }
.entry__specs { display:flex; gap:.4rem; flex-wrap:wrap; }
/* 行の先頭のボトル（縦長サムネイル）。画像の無い銘柄は同じ大きさの線画の枠で形をそろえる */
.entry__head { display:flex; align-items:center; gap:.9rem; min-width:0; }
.entry__thumb { flex:0 0 auto; display:block; width:40px; height:86px; background:var(--bg-alt); }
.entry__thumb img { display:block; width:100%; height:100%; object-fit:cover; }
/* 詰め合わせの返礼品：中身の瓶を並べる（1本の枠と同じ高さ） */
.entry__thumb--set { width:auto; display:flex; gap:2px; background:transparent; }
.entry__thumb--set img { width:40px; height:86px; }
@media (max-width:520px){ .entry__thumb--set img { width:26px; height:56px; } }
.entry__thumb--none { background:var(--bg-alt) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 90' fill='none' stroke='%23D9CDB8' stroke-width='1.6' stroke-linejoin='round'%3E%3Cpath d='M16 4h8v5h-8z'/%3E%3Cpath d='M16.5 9v13c0 4-8.5 8-8.5 16v44a4 4 0 0 0 4 4h16a4 4 0 0 0 4-4V38c0-8-8.5-12-8.5-16V9'/%3E%3C/svg%3E") center/18px auto no-repeat; }
.thumb-note { font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.78rem; color:var(--ink-mute); margin:-.4rem 0 .9rem; }
.spec-pill {
  font-family:'Zen Kaku Gothic Antique', sans-serif; font-weight:500;
  font-size:.78rem; letter-spacing:.02em; color:var(--ink-soft);
  background:var(--bg-alt); padding:.25rem .65rem;
}
.spec-pill.accent { color:var(--accent); background:transparent; border:1px solid var(--accent); }
.spec-pill.warm { color:var(--warm); background:transparent; border:1px solid var(--warm); }



/* ふるさと納税の行（行全体リンクをやめ、蔵名とポータルを個別リンクに） */
.entry--furusato { cursor:default; }
.entry--furusato:hover { background:var(--bg); }
.entry__brand a { color:var(--ink); text-decoration:none; border-bottom:1px solid transparent; }
.entry__brand a:hover { color:var(--accent); border-bottom-color:var(--accent); }
a.spec-pill.portal-link { text-decoration:none; display:inline-flex; align-items:center;
  min-height:36px; transition:background .2s,color .2s; }
a.spec-pill.portal-link:hover { background:var(--accent); color:var(--paper); border-color:var(--accent); }

.brewery-cell { display:flex; flex-direction:column; border-bottom:1px solid var(--line); }
@media (min-width:600px) {
  .brewery-cell { border-right:1px solid var(--line); }
  .brewery-cell:nth-child(2n) { border-right:none; }
}
.brewery-cell .brewery-card { border-bottom:none; border-right:none; flex:1; }
.card-picks { display:flex; flex-wrap:wrap; align-items:center; gap:.5rem .8rem;
  padding:0 1.5rem 1.1rem; }
.card-picks__label { flex-basis:100%; font-family:'Cormorant Garamond',serif; font-style:italic;
  font-size:.72rem; color:var(--ink-mute); letter-spacing:.08em; }
.card-picks__item { display:inline-flex; align-items:center; gap:.45rem;
  font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.82rem;
  color:var(--ink); text-decoration:none; }
/* 下線は文字に沿わせる（折り返したとき箱の幅に線が伸びないように） */
.card-picks__name { text-decoration:underline; text-decoration-color:var(--line);
  text-decoration-thickness:1px; text-underline-offset:4px; }
.card-picks__item:hover { color:var(--accent); }
.card-picks__item:hover .card-picks__name { text-decoration-color:var(--accent); }
/* 該当銘柄のボトル（画像の無い銘柄は同じ大きさの線画） */
.card-picks__thumb { flex:0 0 auto; display:block; width:22px; height:47px; background:var(--bg-alt); }
.card-picks__thumb img { display:block; width:100%; height:100%; object-fit:cover; }
.card-picks__thumb--none { background:var(--bg-alt) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 90' fill='none' stroke='%23D9CDB8' stroke-width='1.6' stroke-linejoin='round'%3E%3Cpath d='M16 4h8v5h-8z'/%3E%3Cpath d='M16.5 9v13c0 4-8.5 8-8.5 16v44a4 4 0 0 0 4 4h16a4 4 0 0 0 4-4V38c0-8-8.5-12-8.5-16V9'/%3E%3C/svg%3E") center/11px auto no-repeat; }
.card-picks__more { font-size:.78rem; color:var(--ink-mute); }

.brewery-grid {
  display:grid; grid-template-columns:1fr; gap:0;
  border-top:1px solid var(--line);
}
@media (min-width:600px) { .brewery-grid { grid-template-columns:repeat(2, 1fr); } }
.brewery-card {
  padding:1.5rem; border-bottom:1px solid var(--line);
  background:var(--bg); text-decoration:none; color:var(--ink);
  display:flex; flex-direction:column; gap:.4rem;
  transition:background .3s, padding-left .3s;
}
@media (min-width:600px) {
  .brewery-card { border-right:1px solid var(--line); }
  .brewery-card:nth-child(2n) { border-right:none; }
}
.brewery-card:hover { background:var(--paper); padding-left:1.75rem; }
.brewery-card__num {
  font-family:'Cormorant Garamond', serif; font-style:italic;
  font-size:.85rem; color:var(--accent); letter-spacing:.05em;
}
.brewery-card__name {
  font-family:'Shippori Mincho', serif; font-weight:700;
  font-size:1.25rem; color:var(--ink); letter-spacing:.02em;
}
.brewery-card__meta {
  font-family:'Noto Sans JP', sans-serif; font-weight:400;
  font-size:.85rem; color:var(--ink-soft); letter-spacing:.02em;
}
.brewery-card__features {
  font-size:.9rem; color:var(--ink-soft); line-height:1.7; margin-top:.35rem;
  font-weight:400;
}

.empty-region {
  background:var(--bg-alt); padding:2rem; border-left:3px solid var(--warm);
  font-family:'Shippori Mincho', serif;
  color:var(--ink-soft); font-size:.95rem;
}
.empty-region em {
  font-family:'Cormorant Garamond', serif; font-style:italic;
  color:var(--accent); letter-spacing:.05em;
}

.divider {
  max-width:1100px; margin:3rem auto; padding:0 2rem;
  display:flex; align-items:center; gap:1rem;
}
.divider .rule { flex:1; height:1px; background:var(--line); }
.divider .ornament { width:8px; height:8px; background:var(--accent); transform:rotate(45deg); }
.divider .ornament.outer { width:4px; height:4px; background:var(--warm); }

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

/* セクションヘッダー画像 (Vertex AI) */
.cat-image {
  margin: 0 0 2rem;
  overflow: hidden;
  border: 1px solid var(--line);
  position: relative;
}
.cat-image img {
  display: block;
  width: 100%;
  height: auto;
  max-height: 280px;
  object-fit: cover;
  filter: contrast(0.98) saturate(0.95);
}
.cat-image__cap {
  position: absolute;
  bottom: .5rem;
  right: .75rem;
  font-family: 'Cormorant Garamond', serif;
  font-style: italic;
  font-size: .65rem;
  color: rgba(255,255,255,0.92);
  letter-spacing: .12em;
  background: rgba(26,23,23,0.45);
  padding: .15rem .5rem;
}
"""


# ────────────── 副原料カテゴリ分類 ──────────────

INGREDIENT_CATEGORIES = [
    ("hop", "ホップ", "HOP", "クラフトサケと最も相性の良いビール由来の副原料。シトラ・Huell Melon・Hallertau Blancなど品種別の表現も。"),
    ("fruit", "果実", "FRUITS", "リンゴ・ブドウ・洋梨・イチゴ・メロン・桃・パイナップル等、地域の旬を醸す。"),
    ("tea-herb", "茶葉・ハーブ・スパイス", "TEA & HERBS", "ジャスミン茶・狭山茶・抹茶／山椒・黒文字・バジル・在来植物など、香りと余韻で表現する副原料。"),
    ("rice-koji", "米のみ・特殊麹", "RICE / SPECIAL KOJI", "副原料なしの純米どぶろく、全麹酒、発芽玄米、大麦麹・蕎麦麹・芋麹など、米と麹そのものを主役にした酒。"),
    ("special", "特殊副原料", "SPECIAL", "アガベシロップ・ハチミツ・トマト・小豆・黒豆・桜など、ジャンルを問わない自由な副原料。"),
]


def categorize_ingredient(ing):
    """副原料文字列を5カテゴリに分類"""
    if not ing:
        return None
    s = ing
    if "製法" in s:          # 「ベルギービール製法」等は副原料ではないので分類しない
        return None
    if "醸造アルコール" in s:  # 酒税法上の原料で、香りや味を足す副原料ではない
        return None
    if "ホップ" in s:
        return "hop"
    if (any(k in s for k in ["リンゴ", "りんご", "ブドウ", "ぶどう", "洋梨", "洋ナシ",
                             "ル・レクチェ", "ル レクチエ", "メロン", "イチゴ",
                             "あまおう", "越後姫", "桃", "マンゴー", "パイナップル",
                             "パイン", "シークワーサー", "シークヮーサー", "アセロラ", "ミカン",
                             "黒イチジク", "レモン", "カボス", "果汁", "果物",
                             "柚子", "ゆず", "すだち", "いちご", "苺", "八朔", "ブルーベリー",
                             "マスカット", "スイカ", "すいか", "西瓜"])
            and "レモングラス" not in s and "レモネード" not in s):  # レモングラス/レモネードは茶ハーブ
        return "fruit"
    if "茶" in s and "焼酎" not in s:
        return "tea-herb"
    if any(k in s for k in ["山椒", "黒文字", "ハーブ", "ボタニカル",
                            "在来", "バジル", "ミント", "レモングラス",
                            "レモネード", "花酛", "ローズマリー"]):
        return "tea-herb"
    if "酢" in s:            # 米酢は「米」を含むが、米・麹の仲間ではない
        return "special"
    if "米" in s or "玄米" in s or ("麹" in s and "アガベ" not in s):
        return "rice-koji"
    # 残りは special
    return "special"


# ────────────── ジャンル分類（蔵単位） ──────────────

GENRES = [
    ("hop-sake", "ホップサケ", "HOP SAKE", "ホップを副原料に使う、ビールカルチャー寄りのクラフトサケ。"),
    ("fruit-sake", "果実サケ", "FRUIT SAKE", "果汁・果実を発酵に絡める、ワイン的なクラフトサケ。"),
    ("doburoku", "古典どぶろく", "CLASSIC DOBUROKU", "米と麹のみで醸した、伝統的どぶろくの系譜。"),
    ("full-koji", "全麹酒・米麹100%", "FULL KOJI", "仕込む米をすべて麹にして造る、濃醇な酒。麹100%は清酒ではなく「その他の醸造酒」になる。"),
    ("kioke", "木桶仕込み", "KIOKE FERMENTATION", "木桶を使った手仕事の発酵。"),
    ("foreign-koji", "異素材麹", "FOREIGN KOJI", "大麦・蕎麦・芋など米以外の麹で造る、新しい酒のかたち。"),
    ("tea-herb-sake", "茶葉・ハーブサケ", "TEA & HERB", "茶やハーブの香りを纏う、繊細な系統。"),
]


def _load_brand_details():
    """brand_data/*.json を slug -> [detail] (breweries_brands と同じ順序) で読む。
    銘柄名や note に現れない製法（木桶・全麹・酒母など）を判定に使うため。"""
    import glob
    import json
    out = {}
    for p in glob.glob(str(Path(__file__).resolve().parent / "brand_data" / "*.json")):
        d = json.load(open(p, encoding="utf-8"))
        out[d["brewery"]] = list(d["brands"].values())
    return out


BRAND_DETAILS = _load_brand_details()


def get_brewery_genres(brewery):
    """蔵を複数のジャンルに分類（重複OK）"""
    slug = brewery["slug"]
    brands = BRANDS.get(slug, [])
    features = brewery.get("features", "") + brewery.get("philosophy", "")
    genres = set()
    _details = BRAND_DETAILS.get(slug, [])

    for _i, b in enumerate(brands):
        if is_alias(slug, _i):
            continue
        ings = b.get("sub_ingredients") or []
        name = b.get("name", "")
        note = b.get("note", "")
        # brand_data の製法情報（発酵容器・酒母・麹）も判定材料に含める。
        # 例：やまね酒造は銘柄名にもnoteにも「木桶」が出ないが vessel は木桶。
        _d = _details[_i] if _i < len(_details) else {}
        _method = " ".join(str(_d.get(k) or "") for k in ("vessel", "shubo", "koji"))
        all_text = " ".join(ings) + " " + name + " " + note + " " + _method

        if "ホップ" in all_text:
            genres.add("hop-sake")
        if (any(k in all_text for k in ["リンゴ", "ブドウ", "洋梨", "メロン", "イチゴ",
                                        "あまおう", "桃", "マンゴー", "パイナップル",
                                        "シークワーサー", "シークヮーサー", "アセロラ", "黒イチジク",
                                        "レモン", "カボス", "果汁", "果物", "ル・レクチェ",
                                        "ル レクチエ", "ぶどう", "りんご", "八朔",
                                        "ブルーベリー", "ミカン"])
                and "レモングラス" not in all_text and "レモネード" not in all_text):
            genres.add("fruit-sake")
        if "どぶろく" in name or "ドブロク" in name or "ドブロク" in note:
            # 古典どぶろく＝副原料を使わない（米と麹のみ）もののみ。果実・ホップ入りは各ジャンルへ
            _subs = b.get("sub_ingredients") or []
            if not any(x and x != "米のみ" and "米" not in x for x in _subs):
                genres.add("doburoku")
        if "全麹" in all_text or "全糀" in all_text or "米麹100%" in all_text or "十割麹" in name:
            genres.add("full-koji")
        if "木桶" in all_text:
            genres.add("kioke")
        if "茶" in all_text or "山椒" in all_text or "黒文字" in all_text or \
           "在来" in all_text or "バジル" in all_text or "ハーブ" in all_text:
            genres.add("tea-herb-sake")

    # 特殊：LINNÉ は異素材麹
    if any(k in features for k in ["大麦麹", "蕎麦", "芋麹", "米以外の麹"]):
        genres.add("foreign-koji")
    if any("大麦" in (b.get("sub_ingredients") or [None])[0] or "" or "" for b in brands if b.get("sub_ingredients")):
        genres.add("foreign-koji")
    for b in brands:
        for ing in (b.get("sub_ingredients") or []):
            if "大麦" in ing or "蕎麦" in ing or "芋麹" in ing:
                genres.add("foreign-koji")

    # 純米のみ（米のみ系）→ どぶろく系として補足
    for b in brands:
        for ing in (b.get("sub_ingredients") or []):
            if "米のみ" in ing and "全麹" not in ing and "100%" not in ing:
                genres.add("doburoku")

    return genres


# ────────────── HTML テンプレート ──────────────

def page_head(title, description, path="/"):
    seo = seo_head(path, title, description, og_type="website", jsonld=[
        {"@context": "https://schema.org/", "@type": "CollectionPage",
         "name": f"{title} — saketto.", "description": description,
         "url": SITE_URL + path, "isPartOf": website_node()},
        breadcrumb([("トップ", "/"), (title, path)]),
    ])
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
<style>{CSS}{JUMP_NAV_CSS}</style>
{head_extra()}
</head>
<body>
<main>
"""


def crumbs(title):
    """現在地パンくず。brand/breweryページの .crumbs と同じ見た目・区切り（／）で統一する。
    JSON-LDのBreadcrumbListは全ページにあるのに、画面表示はbrand/breweryだけだった。"""
    return f"""
  <nav class="crumbs" aria-label="現在地">
    <a href="../index.html">トップ</a><span class="crumbs__sep">／</span>
    <span aria-current="page">{title}</span>
  </nav>"""


def masthead(label, right_text=""):
    return f"""
  <div class="masthead">
    <div class="left">
      <a class="brand-link" href="../index.html"><span class="accent-dot"></span>SAKETTO</a>
      <span>{label}</span>
    </div>
    <nav class="masthead-nav" aria-label="ナビ">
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


def hero(eyebrow, title_html, lede, guide="", divider=True):
    """divider=False にすると区切り線を出さない（目次を挟んでから区切る用）。"""
    guide_html = f'\n    <p class="hero__guide">{guide}</p>' if guide else ""
    rule = """
  <div class="divider">
    <div class="rule"></div>
    <div class="ornament outer"></div>
    <div class="ornament"></div>
    <div class="ornament outer"></div>
    <div class="rule"></div>
  </div>
""" if divider else ""
    return f"""
  <section class="hero">
    <div class="hero__eyebrow">{eyebrow}</div>
    <h1 class="hero__title">{title_html}</h1>
    <p class="hero__lede">{lede}</p>{guide_html}
  </section>
{rule}"""


def guide_block(text):
    """軸ページの長い解説。目次の下に置いて、選択肢を先に見せる。"""
    return f"""
  <section class="hero" style="padding-top:0;padding-bottom:2.5rem">
    <p class="hero__guide" style="margin-top:0">{text}</p>
  </section>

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


def render_entry(brewery_slug, brand, idx=0):
    """副原料カテゴリページ内の1エントリ(蔵×銘柄)を描画。
    idx は brewery_slug 蔵のbrands配列内インデックス → 蔵詳細ページのbN へジャンプ"""
    b = by_slug(brewery_slug)
    if not b:
        return ""
    specs = []
    if brand.get("abv") is not None:
        specs.append(f'<span class="spec-pill accent">ABV {brand["abv"]}%</span>')
    if brand.get("volume_ml") is not None:
        specs.append(f'<span class="spec-pill warm">{brand["volume_ml"]}ml</span>')
    for ing in (brand.get("sub_ingredients") or [])[:2]:
        specs.append(f'<span class="spec-pill">{ing}</span>')
    specs_html = ' '.join(specs)
    return f"""
        <a class="entry" href="../brand/{brewery_slug}-{idx}.html">
          <div class="entry__head">{thumb_tag(brewery_slug, idx)}<div>
            <div class="entry__brand">{brand['name']}</div>
            <div class="entry__brewery">{b['name']}</div>
          </div></div>
          <div class="entry__specs">{specs_html}</div>
          <div class="entry__brewery" style="text-align:right">{b['prefecture']}</div>
        </a>"""


def jump_nav(items, label="この中から探す"):
    """カテゴリ間を飛べる目次。軸ページは1ページが数千〜数万pxになるため、
    最初のスクリーンで全カテゴリを見せて目的地へ直行できるようにする。
    items: [(anchor_id, 表示名, 件数), ...]"""
    if not items:
        return ""
    links = "".join(
        f'<a class="jump-nav__item" href="#{aid}">{name}'
        f'<span class="jump-nav__num">{cnt}</span></a>'
        for aid, name, cnt in items)
    return f"""
  <nav class="jump-nav" aria-label="{label}">
    <div class="jump-nav__label">— {label}</div>
    <div class="jump-nav__items">{links}</div>
  </nav>"""


JUMP_NAV_CSS = """
.jump-nav { max-width:1100px; margin:0 auto 2.5rem; padding:0 2rem; }
.jump-nav__label { font-family:'Cormorant Garamond',serif; font-style:italic;
  font-size:.8rem; color:var(--ink-mute); letter-spacing:.12em; margin-bottom:.7rem; }
.jump-nav__items { display:flex; flex-wrap:wrap; gap:.55rem; }
.jump-nav__item { display:inline-flex; align-items:baseline; gap:.45rem;
  font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:500; font-size:.88rem;
  letter-spacing:.04em; color:var(--ink); text-decoration:none;
  border:1px solid var(--line); padding:.5rem .9rem;
  transition:border-color .25s, color .25s, background .25s; }
.jump-nav__item:hover { border-color:var(--accent); color:var(--accent); background:var(--paper); }
.jump-nav__num { font-family:'Cormorant Garamond',serif; font-size:.8rem; color:var(--ink-mute); }
.jump-nav__item:hover .jump-nav__num { color:var(--accent); }
/* アンカー移動時に見出しがマストヘッドへ潜らないよう余白を確保 */
.section[id] { scroll-margin-top: 1.5rem; }
@media (max-width:640px) {
  .jump-nav { padding:0 1.25rem; margin-bottom:2rem; }
  .jump-nav__item { font-size:.82rem; padding:.45rem .75rem; }
}
"""


def render_brewery_card(brewery, idx, picks=None):
    """蔵カード。picks=[(銘柄名, パス), ...] を渡すと該当銘柄へのリンクを併記する。

    ジャンル軸・地域軸は蔵カードだけを並べていたため、銘柄ページへ一切
    到達できなかった（副原料軸のみ142件リンク）。「なぜこの蔵がこの分類なのか」
    も分からないので、該当する銘柄名を実リンクで見せる。
    カード全体が <a> なので、銘柄リンクはカードの外側に別ブロックで置く。
    """
    picks_html = ""
    if picks:
        def _pick(name, path):
            m = re.search(r"brand/([a-z0-9-]+)-(\d+)\.html", path)
            th = thumb_tag(m.group(1), int(m.group(2)), cls="card-picks__thumb") if m else ""
            return f'<a class="card-picks__item" href="{path}">{th}<span class="card-picks__name">{name}</span></a>'
        links = "".join(_pick(name, path) for name, path in picks[:4])
        more = ('<span class="card-picks__more">ほか</span>' if len(picks) > 4 else "")
        picks_html = f'<div class="card-picks"><span class="card-picks__label">該当銘柄</span>{links}{more}</div>'
    return f"""
      <div class="brewery-cell">
      <a class="brewery-card" href="../brewery/{brewery['slug']}.html">
        <div class="brewery-card__num">No. {idx:02d}</div>
        <div class="brewery-card__name">{brewery['name']}</div>
        <div class="brewery-card__meta">{brewery['prefecture']}・{brewery['city']}　/　創業 {brewery['founded']}</div>
        <div class="brewery-card__features">{brewery['features']}</div>
      </a>{picks_html}
      </div>"""


# ────────────── 各ハブ生成 ──────────────



def brand_picks(brewery, limit=3):
    """蔵の代表銘柄を [(名前, パス), ...] で返す。購入導線のあるものを優先。"""
    from moshimo_link import resolve_rakuten
    slug = brewery["slug"]
    buyable, others = [], []
    for i, b in enumerate(BRANDS.get(slug, [])):
        if is_alias(slug, i):
            continue
        item = (b["name"], f"../brand/{slug}-{i}.html")
        (buyable if resolve_rakuten(slug, i, b["name"]) else others).append(item)
    return (buyable + others)[:limit]


def brands_in_genre(brewery, genre_key):
    """その蔵の銘柄のうち、指定ジャンルに該当するものを [(名前, パス), ...] で返す。
    判定は get_brewery_genres と同じ材料（副原料・銘柄名・note・brand_dataの製法）を使う。"""
    slug = brewery["slug"]
    dets = BRAND_DETAILS.get(slug, [])
    out = []
    for i, b in enumerate(BRANDS.get(slug, [])):
        if is_alias(slug, i):
            continue
        ings = b.get("sub_ingredients") or []
        d = dets[i] if i < len(dets) else {}
        method = " ".join(str(d.get(k) or "") for k in ("vessel", "shubo", "koji"))
        t = " ".join(ings) + " " + b.get("name", "") + " " + (b.get("note") or "") + " " + method
        hit = False
        if genre_key == "hop-sake":
            hit = "ホップ" in t or "唐花草" in t
        elif genre_key == "fruit-sake":
            hit = any(k in t for k in ["リンゴ", "りんご", "ブドウ", "ぶどう", "洋梨", "洋ナシ", "メロン",
                                       "イチゴ", "いちご", "あまおう", "越後姫", "桃", "マンゴー",
                                       "パイナップル", "八朔", "レモン", "カボス", "ライチ", "果汁",
                                       "ブルーベリー", "ミカン", "みかん", "トマト"])
        elif genre_key == "doburoku":
            hit = ("どぶろく" in t or "ドブロク" in t) and not [x for x in ings if x and "米" not in x]
        elif genre_key == "full-koji":
            hit = "全麹" in t or "全糀" in t or "十割麹" in t or "米麹100%" in t
        elif genre_key == "kioke":
            hit = "木桶" in t
        elif genre_key == "foreign-koji":
            hit = any(k in t for k in ["大麦", "蕎麦", "そば", "芋麹", "黒米"])
        elif genre_key == "tea-herb-sake":
            hit = any(k in t for k in ["茶", "山椒", "黒文字", "在来", "バジル", "ハーブ",
                                       "ミント", "ハッカ", "薄荷", "紫蘇", "エルダーフラワー"])
        if hit:
            out.append((b["name"], f"../brand/{slug}-{i}.html"))
    return out


def gen_subingredients():
    """副原料逆引きハブ"""
    OUT = REPO_ROOT / "subingredients"
    OUT.mkdir(exist_ok=True)

    # カテゴリ別に銘柄を集計
    by_cat = defaultdict(list)  # cat -> [(brewery_slug, brand, brand_idx)]
    for brewery in BREWERIES:
        for idx, brand in enumerate(BRANDS.get(brewery["slug"], [])):
            if is_alias(brewery["slug"], idx):
                continue
            ings = brand.get("sub_ingredients") or []
            cats_for_this = set()
            for ing in ings:
                cat = categorize_ingredient(ing)
                if cat:
                    cats_for_this.add(cat)
            for cat in cats_for_this:
                by_cat[cat].append((brewery["slug"], brand, idx))

    total_brands = sum(len(v) for v in by_cat.values())

    html = page_head("クラフトサケを副原料から探す", "クラフトサケを副原料（ホップ・果実・茶葉・ハーブ・米のみ・特殊副原料）から横断的に検索する逆引きデータベース。", "/subingredients/")
    html += masthead("AXIS 01 — SUB-INGREDIENTS", f"5 categories")
    html += crumbs("副原料から探す")
    html += hero(
        "— FIVE CATEGORIES",
        '副原料から、<span class="accent">探す</span>。',
        '何を入れた酒か。クラフトサケの自由さを最も雄弁に語るのが副原料。ホップから茶葉、ハーブ、果実、そして米と麹のみまで、5つのカテゴリで横断する。',
        divider=False
    )
    # カテゴリ目次（このページは全カテゴリを縦に並べるため数千pxになる）
    html += jump_nav([(f"cat-{k}", jp, len(by_cat.get(k, [])))
                      for k, jp, _en, _d in INGREDIENT_CATEGORIES], "5つのカテゴリから")
    html += guide_block('クラフトサケの味の輪郭は、米と麹に「何を重ねるか」で大きく変わる。ホップを選べば柑橘やハーブを思わせる香りが立つビール好きに馴染む一本に、果実を選べばワインのような酸と甘みの方向へ、茶葉やハーブなら和の余韻に近づく。逆に副原料を使わない「米と麹のみ」は、どぶろくや全麹といった製法の個性がそのまま顔を出す。はじめてなら、ふだん好きな飲み物——ビール、白ワイン、日本酒——に近いカテゴリから入るのが早道だ。気になる素材をひとつ選んで、そこから蔵へ、銘柄へと辿ってほしい。製法の背景は<a href="../guide/craftsake-towa.html">「クラフトサケとは」</a>でも読める。')
    html += '<div style="max-width:1100px; margin:0 auto; padding:0 2rem 2rem">'

    SUB_IMG_MAP = {"hop":"sub_hop", "fruit":"sub_fruit", "tea-herb":"sub_tea_herb",
                   "rice-koji":"sub_rice", "special":"sub_special"}
    for cat_key, cat_jp, cat_en, cat_desc in INGREDIENT_CATEGORIES:
        entries = by_cat.get(cat_key, [])
        img_name = SUB_IMG_MAP.get(cat_key, "")
        img_html = (
            f'<figure class="cat-image"><img src="../assets/images/{img_name}.webp" alt="" loading="lazy" width="1024" height="1024">'
            f'</figure>'
        ) if img_name else ''
        html += f"""
  <section class="section" id="cat-{cat_key}" style="padding-bottom:2rem">
    <div class="section-meta">
      <span class="section-meta__num">No. {INGREDIENT_CATEGORIES.index((cat_key, cat_jp, cat_en, cat_desc))+1:02d}</span>
      <h2 class="section-meta__label" style="margin:0">{cat_en}</h2>
      <span class="section-meta__count">/ {len(entries)} 銘柄</span>
      <span class="section-meta__rule"></span>
    </div>
    {img_html}
    <h2 class="cat-title">{cat_jp}</h2>
    <p class="cat-desc">{cat_desc}</p>
    <p class="thumb-note">ボトルの画像は、商品写真をもとに作り直したイメージです（線画は画像の無い銘柄）。</p>
    <div class="entries">"""
        for slug, brand, idx in entries:
            html += render_entry(slug, brand, idx)
        html += """
    </div>
  </section>"""

    html += '</div>'
    html += footer()

    out_path = OUT / "index.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"  subingredients/index.html  ({total_brands}件の副原料エントリ)")


REGION_SLUG = {
    "東北": "tohoku", "関東": "kanto", "中部": "chubu",
    "関西": "kansai", "九州": "kyushu", "沖縄": "okinawa",
    "北海道": "hokkaido", "中国": "chugoku", "四国": "shikoku",
}


def region_anchor(region):
    """地域ハブ内のアンカーID。蔵ページからここへ直接リンクする。"""
    return "r-" + REGION_SLUG.get(region, region)


def gen_regions():
    """地域逆引きハブ"""
    OUT = REPO_ROOT / "region"
    OUT.mkdir(exist_ok=True)

    by_region = defaultdict(list)
    for b in BREWERIES:
        by_region[b["region"]].append(b)

    populated = [r for r in REGIONS if by_region[r]]
    empty = [r for r in REGIONS if not by_region[r]]

    html = page_head("クラフトサケを地域から探す", f"全国のクラフトサケ醸造所{len(BREWERIES)}蔵を東北・関東・中部・関西・九州・沖縄の地域別に横断検索。震災復興の東北、駅ナカの都市型、南国素材の九州・沖縄まで、土地の物語から次の一本へ。", "/region/")
    html += masthead("AXIS 03 — REGION", f"{len(populated)} regions populated")
    html += crumbs("地域から探す")
    html += hero(
        "— BY REGION",
        '地域から、<span class="accent">探す</span>。',
        f'クラフトサケは復興と再生の文脈と深く結びついている。福島・宮城・岩手といった東北、首都圏の都市型、関西の団地酒蔵、九州・沖縄の南国素材まで、{len(BREWERIES)}蔵が日本列島に散らばる。',
        'クラフトサケの蔵は、その土地の事情と切り離せない。震災からの再生を懸けて立ち上がった東北の蔵があり、駅ナカや街なかで醸す都市型の醸造所があり、南の島では地元の素材を仕込みに使う蔵が生まれている。同じ「米と麹の酒」でも、土地が変われば動機も素材も変わる——そこがこのジャンルの面白さだ。旅先や出身地、いつか行ってみたい町。縁のある地域から選べば、一本の酒がその地域の物語への入口になる。気に入った蔵が見つかったら、<a href="../furusato/">ふるさと納税</a>で応援するという選び方もある。'
    )

    html += '<div style="max-width:1100px; margin:0 auto; padding:0 2rem 2rem">'

    REGION_IMG_MAP = {
        "東北": "region_tohoku", "関東": "region_kanto", "中部": "region_chubu",
        "関西": "region_kansai", "九州": "region_kyushu", "沖縄": "region_okinawa",
    }
    # 他ハブと同じくアンカーを振る。蔵ページから「◯◯の蔵」へ直接送れるようにするため
    # （これが無いあいだ、蔵ページの導線は地域トップに落とすしかなかった）
    html += jump_nav([(region_anchor(r), r, len(by_region[r])) for r in populated],
                     label="地域から探す")
    for idx, region in enumerate(populated, 1):
        breweries = by_region[region]
        img_name = REGION_IMG_MAP.get(region, "")
        img_html = (
            f'<figure class="cat-image"><img src="../assets/images/{img_name}.webp" alt="" loading="lazy" width="1376" height="768">'
            f'</figure>'
        ) if img_name else ''
        html += f"""
  <section class="section" id="{region_anchor(region)}">
    <div class="section-meta">
      <span class="section-meta__num">No. {idx:02d}</span>
      <h2 class="section-meta__label">{region}</h2>
      <span class="section-meta__count">/ {len(breweries)} 蔵</span>
      <span class="section-meta__rule"></span>
    </div>
    {img_html}
    <p class="thumb-note">ボトルの画像は、商品写真をもとに作り直したイメージです（線画は画像の無い銘柄）。</p>
    <div class="brewery-grid">"""
        for i, b in enumerate(breweries, 1):
            html += render_brewery_card(b, i, picks=brand_picks(b))
        html += """
    </div>
  </section>"""

    # 空地域
    if empty:
        html += f"""
  <section class="section">
    <div class="section-meta">
      <span class="section-meta__num">— COMING</span>
      <span class="section-meta__label">EMPTY REGIONS</span>
      <span class="section-meta__rule"></span>
    </div>
    <div class="empty-region">
      <em>— 拡張予定</em><br>
      {' / '.join(empty)} は現時点で新興クラフトサケ醸造所の確認が取れていません。Phase 2 で発掘予定。
    </div>
  </section>"""

    html += '</div>'
    html += footer()

    out_path = OUT / "index.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"  region/index.html  ({len(populated)}地域 / {sum(len(v) for v in by_region.values())}蔵)")


def gen_genres():
    """ジャンル逆引きハブ（saketto独自）"""
    OUT = REPO_ROOT / "genre"
    OUT.mkdir(exist_ok=True)

    by_genre = defaultdict(list)  # genre -> [brewery]
    for brewery in BREWERIES:
        genres = get_brewery_genres(brewery)
        for g in genres:
            by_genre[g].append(brewery)

    html = page_head("クラフトサケをジャンルから探す", "クラフトサケのジャンル（ホップサケ・果実サケ・古典どぶろく・全麹酒・木桶仕込み・異素材麹・茶葉ハーブサケ）から横断検索。saketto独自軸。", "/genre/")
    html += masthead("AXIS 04 — GENRE / SAKETTO独自", "7 genres")
    html += crumbs("ジャンルから探す")
    html += hero(
        "— SAKETTO ORIGINAL AXIS",
        'ジャンルから、<span class="accent">探す</span>。',
        '副原料の選び方、製法の系譜、麹の素材。クラフトサケの中にも明確な"系"がある。これはsaketto独自の分類軸。',
        divider=False
    )
    # ジャンル目次（銘柄が無いジャンルは出さない）
    html += jump_nav([(f"g-{k}", jp, len(by_genre.get(k, [])))
                      for k, jp, _en, _d in GENRES if by_genre.get(k)], "ジャンルから")
    html += guide_block('ジャンルは、sakettoが銘柄を読み解くために置いた独自のものさしだ。ホップを効かせた「ホップサケ」、果実を醸し込む「果実サケ」、伝統の製法に立ち返る「古典どぶろく」、麹の力だけで設計する「全麹酒」、木の香りをまとう「木桶仕込み」、麹の素材そのものを変える「異素材麹」——どの"系"に連なる一本かが分かると、初めての銘柄でも味の見当がつくようになる。蔵の数だけ解釈があるので、同じジャンルの中で蔵ごとの違いを飲み比べるのも、この軸ならではの楽しみ方だ。')
    html += '<div style="max-width:1100px; margin:0 auto; padding:0 2rem 2rem">'

    for idx, (g_key, g_jp, g_en, g_desc) in enumerate(GENRES, 1):
        breweries = by_genre.get(g_key, [])
        if not breweries:
            continue
        html += f"""
  <section class="section" id="g-{g_key}">
    <div class="section-meta">
      <span class="section-meta__num">No. {idx:02d}</span>
      <h2 class="section-meta__label" style="margin:0">{g_en}</h2>
      <span class="section-meta__count">/ {len(breweries)} 蔵</span>
      <span class="section-meta__rule"></span>
    </div>
    <h2 class="cat-title">{g_jp}</h2>
    <p class="cat-desc">{g_desc}</p>
    <p class="thumb-note">ボトルの画像は、商品写真をもとに作り直したイメージです（線画は画像の無い銘柄）。</p>
    <div class="brewery-grid">"""
        for i, b in enumerate(breweries, 1):
            html += render_brewery_card(b, i, picks=brands_in_genre(b, g_key))
        html += """
    </div>
  </section>"""

    html += '</div>'
    html += footer()

    out_path = OUT / "index.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"  genre/index.html  ({len([g for g in GENRES if by_genre.get(g[0])])}ジャンル)")


# ⚠️ このJSを f-string の中に直接書かないこと。
# JSの { } が置換フィールドとして解釈されて壊れる（GIN-DBで実際に事故った箇所）。
# 必ず定数のまま連結する。
# 都道府県コード順（北から南）。ふるさと納税の一覧は「自分の応援したい土地」から
# 見るものなので、名前順や件数順よりこの並びが探しやすい。
_PREF_ORDER = [
    "北海道", "青森県", "岩手県", "宮城県", "秋田県", "山形県", "福島県",
    "茨城県", "栃木県", "群馬県", "埼玉県", "千葉県", "東京都", "神奈川県",
    "新潟県", "富山県", "石川県", "福井県", "山梨県", "長野県",
    "岐阜県", "静岡県", "愛知県", "三重県",
    "滋賀県", "京都府", "大阪府", "兵庫県", "奈良県", "和歌山県",
    "鳥取県", "島根県", "岡山県", "広島県", "山口県",
    "徳島県", "香川県", "愛媛県", "高知県",
    "福岡県", "佐賀県", "長崎県", "熊本県", "大分県", "宮崎県", "鹿児島県", "沖縄県",
]
_PREF_RE = re.compile(r"^(北海道|東京都|(?:大阪|京都)府|.{2,3}県)")


def _pref_of(slug):
    """寄附先の都道府県。

    **蔵の所在地ではなく、返礼品を出している自治体の県**で分ける。
    ふるさと納税では両者がずれることがあり（LAGOONの蔵は新潟市だが返礼品は
    燕市から、平和どぶろくの蔵は東京・大阪だが返礼品は和歌山県海南市から）、
    寄附する側にとって意味があるのは寄附先のほうなので、そちらを採る。
    """
    city = (FURUSATO.get(slug) or {}).get("city", "")
    m = _PREF_RE.match(city)
    return m.group(1) if m else "その他"


def _group_by_pref(breweries):
    """[(都道府県, [蔵...])] を都道府県コード順で返す。"""
    buckets = {}
    for b in breweries:
        buckets.setdefault(_pref_of(b["slug"]), []).append(b)
    order = {p: i for i, p in enumerate(_PREF_ORDER)}
    return sorted(buckets.items(), key=lambda kv: order.get(kv[0], 99))


def _furusato_portal_pill(slug, code, urls):
    """ポータル1つぶんの表示。**ASPを通せるものだけをリンクにする。**

    楽天 … もしも経由（社長ルール）。pl_id=616 は任意URLを渡せる型なので、
           検索ではなく返礼品ページへ直接送る。
    その他 … A8経由。a8mat 未取得なら portal_href が None を返す。

    🔴 社長指示（2026/09/02）：未提携ポータルへ生URLを出さない。
    その場合はリンクにせず、扱いがある事実だけを非リンクで示す
    （消してしまうと「そこには無い」という別の意味になり、事実と食い違う）。
    提携できたら a8_link.py に a8mat を入れるだけで自動でリンクに変わる。
    """
    label = PORTAL_NAMES.get(code, code)
    u = urls.get(code)
    if not u:
        return f'<span class="spec-pill accent is-plain">{label}</span>'
    if code == "r":
        return (f'<a class="spec-pill accent portal-link" href="{rakuten_url(u)}" '
                f'target="_blank" rel="nofollow sponsored noopener">{label} →</a>')
    href = a8_portal_href(code, u)
    if not href:
        return f'<span class="spec-pill accent is-plain">{label}</span>'
    # A8の商品リンクは <a>＋<img> で1組。切り離すと「リンク部分のみを使用」に
    # あたる恐れがあるので、A8の出力どおり組で出す。
    return (f'<a class="spec-pill accent portal-link" href="{href}" '
            f'target="_blank" rel="nofollow sponsored noopener">{label} →</a>'
            f'{a8_pixel(code)}')


def _furusato_thumb(slug, rep):
    """ふるさと納税の行のボトル。代表の返礼品が、ボトル画像のある1銘柄に特定できるときだけ出す。
    別の酒の瓶を見せると嘘になるので、名前で一致しないもの・詰め合わせは線画の枠にする。"""
    import re as _re
    # 代表返礼品そのものの写真から作った画像があれば、それを出す（セット品・DBに無い返礼品も）
    own = furusato_thumb_tag(slug, rep)
    if own:
        return own
    # 詰め合わせ（飲み比べ・セット・A＋B・A・B）は1本の瓶に特定できないので出さない
    if not rep or any(w in rep for w in ("飲み比べ", "セット", "＋", "+", "・")):
        return thumb_tag(slug, -1)
    norm = lambda t: _re.sub(r"[\s　（）()【】「」]", "", _re.sub(r"\d+\s*ml.*$", "", t))
    r = norm(rep)
    hits = []
    for key in BOTTLE_IMAGES:
        s_, i_ = key.split(":")
        if s_ != slug:
            continue
        name = norm(BRANDS[slug][int(i_)]["name"]) if slug in BRANDS and int(i_) < len(BRANDS[slug]) else ""
        aliases = [norm(a) for a in FURUSATO_ALIASES.get(key, [])]
        if name and (name == r or name in r and len(name) >= 4) or r in aliases:
            hits.append(int(i_))
    return thumb_tag(slug, hits[0] if len(hits) == 1 else -1)


def _render_furusato_entries(breweries):
    """ふるさと納税ハブの蔵カードを組み立てる（県グループの中身）。"""
    out = []
    for b in breweries:
        slug = b["slug"]
        data = FURUSATO[slug]
        # ポータル名は「押せる」ことが期待される要素。URLがあるものは実リンクにする。
        urls = {p: best_url(slug, p) for p in shown_portals(slug)}
        # **URLで裏の取れたポータルだけを出す。**
        # 「そこで寄附できる」と書くなら、読者がそこへ行ける状態であるべき。
        # ふるなび・さとふるは検索結果がJSレンダリングで機械確認ができず、
        # 実際に稲とアガベのふるなびは200を返しながら中身が空だった。
        # 確認できないものは並べず、下の「見つからないとき」から各ポータルへ逃がす。
        seen = [p for p in urls if urls[p]]
        portals_html = " ".join(_furusato_portal_pill(slug, p, urls) for p in seen)
        if not is_accepting(slug):
            portals_html += '<span class="furusato-status">いまは品切れ中</span>'
        # 寄附額はポータルごと・セット内容ごとに違う。単一の数字に「〜」を付けると
        # 「ここから始まる」と読めてしまい、実際の申込画面と食い違う（12,000円と
        # 表示して19,000円だった例がある）。幅があるなら幅のまま出す。
        pr = price_range(slug)
        if not pr:
            yen = '寄附額はポータルで確認'
        elif pr[0] == pr[1]:
            yen = f'{pr[0]:,}円'
        else:
            yen = f'{pr[0]:,}〜{pr[1]:,}円'
        n = item_count(slug)
        if n > 1:
            yen += f'<span class="yen-note">／{n}品</span>'
        # 代表銘柄は「最も少額で申し込めるもの」。最初に目に入る額と対応させる
        live = [i for i in items_of(slug) if i.get("accepting", True)]
        pool = live or items_of(slug)
        rep = sorted(pool, key=lambda i: i.get("yen") or 10 ** 9)[0]["brand"] if pool else ""
        out.append(f"""
          <div class="entry entry--furusato" data-portals="{' '.join(seen)}">
            <div class="entry__head">{_furusato_thumb(slug, rep)}<div>
              <div class="entry__brand"><a href="../brewery/{slug}.html">{b['name']}</a></div>
              <div class="entry__brewery">{data['city']}　/　{rep}</div>
            </div></div>
            <div class="entry__specs">{portals_html}</div>
            <div class="entry__brewery" style="text-align:right">{yen}</div>
          </div>""")
    return "".join(out)


FURUSATO_FILTER_JS = """<script>
(function () {
  var chips = document.querySelectorAll('.fchip');
  var cards = document.querySelectorAll('[data-portals]');
  var result = document.getElementById('fresult');
  if (!chips.length || !cards.length) return;

  var groups = document.querySelectorAll('.fgroup');

  function apply(key) {
    var shown = 0;
    cards.forEach(function (c) {
      var ok = !key || (' ' + c.getAttribute('data-portals') + ' ').indexOf(' ' + key + ' ') >= 0;
      c.hidden = !ok;
      if (ok) shown++;
    });
    // 中身が全部消えた県は、見出しごと畳む（空の県名だけが残ると
    // 「この県には無い」ではなく「壊れている」ように見える）。
    var prefs = 0;
    groups.forEach(function (g) {
      var live = g.querySelectorAll('.entry--furusato:not([hidden])').length;
      g.hidden = live === 0;
      if (live) prefs++;
    });
    chips.forEach(function (ch) {
      var on = (ch.dataset.portal || '') === key;
      ch.setAttribute('aria-current', on ? 'true' : 'false');
    });
    if (result) {
      var name = '';
      chips.forEach(function (ch) { if ((ch.dataset.portal || '') === key) name = ch.dataset.label || ''; });
      result.textContent = key
        ? (name + 'で寄附できる ' + shown + ' 蔵 / ' + prefs + ' 県')
        : ('すべて表示中 ' + shown + ' 蔵 / ' + prefs + ' 県');
    }
  }

  chips.forEach(function (ch) {
    ch.addEventListener('click', function (e) {
      e.preventDefault();
      var key = ch.dataset.portal || '';
      apply(key);
      history.replaceState(null, '', key ? ('#portal=' + key) : location.pathname);
    });
  });

  var m = /portal=([\\w-]+)/.exec(location.hash);
  apply(m ? m[1] : '');
})();
</script>"""


FURUSATO_FILTER_CSS = """<style>
/* 🔴 これが無いと絞り込みが「効かない」。
   .entry は display:grid、.fgroup は display:block を持つので、
   JSが hidden を付けてもブラウザ標準の [hidden]{display:none} に勝ってしまい、
   件数だけ「12蔵」に変わってカードは1枚も消えない状態になる。 */
[hidden] { display:none !important; }

/* A8の計測ピクセル(1x1)を包むだけの器。imgタグ自体は1文字も変えないので、
   レイアウトの都合はここで吸収する。flexコンテナに1x1のimgを直接置くと
   gapのぶん隙間が空いてピルの間隔が崩れるため、フローから外す。 */
.entry__specs, .fallback-portals { position:relative; }
.a8-px { position:absolute; width:1px; height:1px; overflow:hidden; }

/* リンクにできないポータル（ASP未提携）は、押せそうに見せない。
   矢印を出さず、枠線と文字を弱めて「情報」であることを示す。 */
.spec-pill.is-plain {
  border-style:dashed; color:var(--ink-mute); border-color:var(--line-soft);
  cursor:default;
}

/* ── 県ごとのグループ ── */
.fgroups { margin-top:.4rem; }
.fgroup { margin-bottom:2.2rem; }
.fgroup__head { display:flex; align-items:baseline; gap:.7rem; margin:0 0 .5rem; }
.fgroup__pref {
  font-family:'Shippori Mincho',serif; font-size:1.05rem; font-weight:500;
  color:var(--ink); letter-spacing:.04em; margin:0;
}
.fgroup__n {
  font-family:'Cormorant Garamond',serif; font-style:italic;
  font-size:.85rem; color:var(--ink-mute); white-space:nowrap;
}
.fgroup__rule { flex:1; height:1px; background:var(--line-soft); }

.fchips { display:flex; flex-wrap:wrap; gap:.5rem; margin:0 0 .6rem; }
.fchip {
  display:inline-flex; align-items:center; gap:.4rem; min-height:44px;
  padding:.45rem .9rem; border:1px solid var(--line); background:var(--paper);
  font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.85rem;
  color:var(--ink-soft); text-decoration:none; cursor:pointer;
  transition:background .25s, border-color .25s, color .25s;
}
.fchip:hover { border-color:var(--accent); color:var(--accent); }
.fchip[aria-current="true"] { background:var(--accent); border-color:var(--accent); color:var(--paper); }
.fchip__n { font-family:'Cormorant Garamond',serif; font-style:italic; font-size:.82rem; opacity:.85; }
.fchips-note { font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.82rem;
  color:var(--ink-mute); margin:0 0 .4rem; }
#fresult { font-family:'Cormorant Garamond',serif; font-style:italic;
  font-size:.9rem; color:var(--accent); margin:0 0 1.6rem; display:block; }
.yen-note { font-size:.78rem; color:var(--ink-mute); margin-left:.3rem; }
/* 品切れ等の状態。押せるリンクと同じ見た目にすると誤解するので枠線だけにする */
.furusato-status {
  display:inline-flex; align-items:center; margin-left:.4rem; padding:.2rem .6rem;
  border:1px dashed var(--line); font-family:'Zen Kaku Gothic Antique',sans-serif;
  font-size:.78rem; color:var(--ink-mute);
}
.fallback-portals { display:flex; flex-wrap:wrap; gap:.6rem; margin-top:1rem; }
.fallback-portals a {
  display:inline-flex; align-items:center; min-height:44px; padding:.5rem 1rem;
  border:1px solid var(--line); background:var(--paper); text-decoration:none;
  font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.88rem; color:var(--ink);
  transition:background .25s, border-color .25s;
}
.fallback-portals a:hover { background:var(--bg-alt); border-color:var(--accent); color:var(--accent); }
</style>"""


def gen_furusato():
    """ふるさと納税逆引きハブ"""
    OUT = REPO_ROOT / "furusato"
    OUT.mkdir(exist_ok=True)

    confirmed = [b for b in BREWERIES if b["slug"] in FURUSATO]
    not_confirmed = [b for b in BREWERIES if b["slug"] not in FURUSATO]

    html = page_head("クラフトサケをふるさと納税から探す", f"クラフトサケのふるさと納税返礼品を一次ソース確認の上で横断検索。返礼品を確認できた{len(confirmed)}蔵を寄附額・ポータル別に掲載。寄附で蔵の地元を支えながら、限定流通の一本に出会う。", "/furusato/")
    html += masthead("EXTRA — FURUSATO TAX", f"{len(confirmed)} confirmed")
    html += crumbs("ふるさと納税から探す")
    html += hero(
        "— TAX-DEDUCTIBLE DISCOVERY",
        'ふるさと納税から、<span class="accent">支援する</span>。',
        f'クラフトサケのふるさと納税返礼品を一次ソース確認の上で集約。寄附で蔵を支えながら、地域の挑戦と希少な酒に出会える。確認できた {len(confirmed)} 蔵のみ掲載、残り {len(not_confirmed)} 蔵は今後の出品を追跡。',
        'ふるさと納税は、クラフトサケと出会うもうひとつの入口だ。小さな蔵の酒は流通量が少なく、ECでは売り切れていることも多いが、返礼品なら蔵の地元自治体への寄附を通じて手に入ることがある。しかも寄附はそのまま、蔵が根を張る町に届く——一本を受け取ることが地域の応援になる仕組みだ。このページに載せているのは、自治体やポータルでの出品を一次ソースで確認できた蔵だけ。返礼品は時期によって入れ替わるため、申し込む前にリンク先で最新の受付状況を確かめてほしい。'
    )
    html += '<div style="max-width:1100px; margin:0 auto; padding:0 2rem 2rem">'

    # ── 使うポータルで絞る ──
    # 「どのポータルでも良いから寄附したい」人はまずいない。普段使っている1つで
    # 扱いがあるかを知りたいので、そこだけ残せるようにする。
    _portal_count = {}
    for _b in confirmed:
        for _p in shown_portals(_b["slug"]):
            if best_url(_b["slug"], _p):
                _portal_count[_p] = _portal_count.get(_p, 0) + 1
    # PR表記は実際にアフィリを通しているポータルだけを名指しする。
    # 提携が増減したらここも自動で追従させる（手書きだと実態とずれる）。
    _pr_names = ['「楽天ふるさと納税」'] + [
        f'「{PORTAL_NAMES[p]}」' for p in PORTAL_ORDER if p != "r" and a8_available(p)]
    # 鉤括弧が区切りとして働くので、間に読点や「と」を挟まないほうが読みやすい
    _pr_portals = "".join(_pr_names)

    _by_pref = _group_by_pref(confirmed)

    _chips = [f'<a class="fchip" href="#" data-portal="" data-label="" aria-current="true">'
              f'すべて<span class="fchip__n">{len(confirmed)}</span></a>']
    for _p, _n in sorted(_portal_count.items(), key=lambda x: -x[1]):
        _nm = PORTAL_NAMES.get(_p, _p)
        _chips.append(f'<a class="fchip" href="#portal={_p}" data-portal="{_p}" '
                      f'data-label="{_nm}" aria-current="false">{_nm}'
                      f'<span class="fchip__n">{_n}</span></a>')

    html += f"""
  <section class="section">
    <div class="section-meta">
      <span class="section-meta__num">No. 01</span>
      <h2 class="section-meta__label">CONFIRMED LISTINGS</h2>
      <span class="section-meta__count">/ {len(confirmed)} 蔵</span>
      <span class="section-meta__rule"></span>
    </div>
    <p class="fchips-note">いつも使っているポータルを選ぶと、そこで扱いのある蔵だけになります。<br>
      並びは<strong>寄附先の自治体</strong>の県です。蔵の所在地とは違うことがあります（返礼品が米の産地や親会社の地元から出ている場合）。<br>
      ※{_pr_portals}のリンクはアフィリエイト広告（PR）です。寄附額に影響はありません。<br>
      寄附額と受付状況は{CHECKED_LABEL}に確認したものです（さとふる・ANAのふるさと納税の受付状況は、それ以前の確認）。<br>
      寄附した年の税の控除に入れるには、その年の12月31日までに支払いを終える必要があります（<a href="../guide/furusato.html#s03" style="color:var(--accent)">手続きと期限</a>）。</p>
    <nav class="fchips" aria-label="ポータルで絞る">{''.join(_chips)}</nav>
    <span id="fresult">すべて表示中 {len(confirmed)} 蔵</span>
    <p class="thumb-note">ボトルの画像は、商品写真をもとに作り直したイメージです（代表の返礼品の銘柄が特定できるときだけ。線画は画像の無いもの）。</p>
    <div class="fgroups">"""

    for _pref, _members in _by_pref:
        html += f"""
      <div class="fgroup" data-pref="{_pref}">
        <div class="fgroup__head">
          <h3 class="fgroup__pref">{_pref}</h3>
          <span class="fgroup__n">{len(_members)} 蔵</span>
          <span class="fgroup__rule"></span>
        </div>
        <div class="entries">"""
        html += _render_furusato_entries(_members)
        html += """
        </div>
      </div>"""

    html += """
    </div>
  </section>"""

    # ── 見つからなかったときの出口 ──
    # 返礼品は時期で入れ替わる。掲載が無い＝手に入らない、ではないので
    # 各ポータルの検索へ逃がす。
    #
    # 🔴 社長指示（2026/09/02）：未提携ポータルへ生URLを出さない。
    # ここは以前ふるなび・さとふるの検索URLを生で貼っていた。
    # ASPを通せるものだけを並べる（楽天=もしも / それ以外=A8）。
    # 🔴 2026-10-11 点検：「クラフトサケ」で検索して上位にクラフトサケの返礼品が並ぶポータルだけ出す。
    #   楽天（「クラフトサケ ふるさと納税」）は上位5件中4件がクラフトジン、さとふるは8,173件すべてクラフトビール、
    #   ふるさと本舗は蒸留酒（ジン）だけだった → 別の酒に送ることになるので出さない。
    #   チョイス・au PAY は上位がクラフトサケの返礼品（天郷・NOMU 等）だった。
    _FALLBACK_OK = {"c", "a"}
    _fallback = []
    for _p in PORTAL_ORDER:
        if _p not in _FALLBACK_OK or not a8_available(_p):
            continue
        _u = a8_search_href(_p, "クラフトサケ")
        if _u:
            _fallback.append((PORTAL_NAMES.get(_p, _p), _u, a8_pixel(_p)))
    _fb = "".join(
        f'<a href="{u}" target="_blank" rel="nofollow sponsored noopener">{n} で探す →</a>{px}'
        for n, u, px in _fallback)
    html += f"""
  <section class="section">
    <div class="section-meta">
      <span class="section-meta__num">No. 02</span>
      <h2 class="section-meta__label">NOT FOUND ／ 見つからないとき</h2>
      <span class="section-meta__rule"></span>
    </div>
    <p class="cat-desc">
      返礼品の取扱いは時期によって入れ替わります。ここに載っていない蔵でも、
      ポータルで「クラフトサケ」「どぶろく」や銘柄名を直接検索すると
      新しい出品が見つかることがあります。上の一覧は
      各ポータルの商品ページで実際に確認できたものだけです。
    </p>
    <div class="fallback-portals">{_fb}</div>
  </section>"""

    html += f"""
  <section class="section">
    <div class="section-meta">
      <span class="section-meta__num">No. 03</span>
      <h2 class="section-meta__label">PENDING / NOT YET LISTED</h2>
      <span class="section-meta__count">/ {len(not_confirmed)} 蔵</span>
      <span class="section-meta__rule"></span>
    </div>
    <p class="cat-desc">
      ふるさと納税ポータル(チョイス/楽天/au PAY/ふるなび/さとふる/ANA)での出品を現時点では確認できていない蔵。
      新興・小規模・委託醸造の蔵が多く、今後の出品が期待される。各蔵の公式ECで購入可能。
    </p>
    <div class="brewery-grid">"""
    for i, b in enumerate(not_confirmed, 1):
        html += render_brewery_card(b, i)
    html += """
    </div>
  </section>"""

    html += '</div>'
    # CSSとJSは f-string の外で連結する（JSの { } が置換フィールドと解釈されるため）
    html += FURUSATO_FILTER_CSS
    html += FURUSATO_FILTER_JS
    # 計測ピクセルはここではまとめない。A8の商品リンクは <a>＋<img> で1組なので、
    # 各リンクの直後に1組ずつ出している（_furusato_portal_pill / _fallback）。
    html += footer()

    out = OUT / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"  furusato/index.html  ({len(confirmed)}社確認 / {len(not_confirmed)}社未確認)")


AWARDS_CSS = """
.awards-wrap { max-width:1100px; margin:0 auto; padding:0 2rem; }
.awards-sec { margin-bottom:3.5rem; }
.awards-sec__desc { color:var(--ink-soft); font-size:.97rem; line-height:1.85; max-width:680px; margin:-1rem 0 1.75rem; }

/* WORLD CRAFT SAKE AWARD 決勝6銘柄 */
.wcsa-list { border-top:1px solid var(--line); }
.wcsa-row { display:grid; grid-template-columns:10.5em 1fr; gap:1.2rem; align-items:center; padding:1.05rem 0; border-bottom:1px solid var(--line); }
.wcsa-row .rank-chip { justify-self:start; white-space:normal; line-height:1.45; text-align:center; }
.wcsa-row__brand { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.1rem; color:var(--ink); line-height:1.5; word-break:auto-phrase; }
.wcsa-row__meta { font-size:.85rem; color:var(--ink-soft); margin-top:.25rem; line-height:1.6; }
.wcsa-row__meta a { color:inherit; }
@media (max-width:520px) { .wcsa-row { grid-template-columns:1fr; gap:.45rem; } }
.wcsa-row .rank-chip { padding:.45rem .6rem; }
.wcsa-row .rank-chip--fin { border-color:var(--line); color:var(--ink-soft); }
.wcsa-note { font-size:.8rem; color:var(--ink-mute); line-height:1.8; margin:1rem 0 1.4rem; }
.wcsa-note a { color:inherit; }
.wcsa-more { margin:0 0 1rem; }
.wcsa-more a { display:inline-flex; align-items:center; gap:.5rem; padding:.6rem 1.1rem; border:1px solid var(--line); color:var(--ink); text-decoration:none; font-size:.92rem; transition:border-color .2s, color .2s; }
.wcsa-more a:hover { border-color:var(--accent); color:var(--accent); }

/* ICC 殿堂（墨バンド） */
.icc { background:var(--ink); position:relative; overflow:hidden; margin:1.5rem 0 3.5rem; }
.icc__inner { max-width:1100px; margin:0 auto; padding:3.75rem 2rem 4rem; position:relative; z-index:1; }
.icc__emblem { position:absolute; right:clamp(1rem,4vw,3.5rem); top:2.8rem;
  width:clamp(140px,16vw,200px); height:auto; opacity:.95; z-index:0; pointer-events:none; }
@media (max-width:760px) { .icc__emblem { position:static; display:block; margin:0 auto 1.75rem; width:150px; } }
.icc__eyebrow { font-family:'Cormorant Garamond',serif; font-style:italic; color:#D9694F; letter-spacing:.15em; font-size:.95rem; margin-bottom:.9rem; }
.icc-year { font-family:'Cormorant Garamond',serif; font-style:italic; font-size:1.55rem; color:#D9694F;
  letter-spacing:.05em; padding:1.7rem 0 .5rem; margin-top:.4rem; }
.icc-year:first-child { margin-top:0; }
.icc__title { font-family:'Shippori Mincho',serif; font-weight:700; color:#F5F0E7; font-size:clamp(1.9rem,4.2vw,2.9rem); line-height:1.2; margin-bottom:.8rem; }
.icc__desc { color:#C9BFAE; font-size:.95rem; line-height:1.9; max-width:660px; margin-bottom:2.4rem; }
.icc-list { display:flex; flex-direction:column; border-top:1px solid #463c36; }
.icc-row { display:grid; grid-template-columns:6.5em 1fr; gap:1.4rem; align-items:center;
  padding:1.3rem .25rem; border-bottom:1px solid #463c36; text-decoration:none; transition:padding-left .25s; }
.icc-row:hover { padding-left:.6rem; }
.icc-row__brewery { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.2rem; color:#F5F0E7; letter-spacing:.02em; transition:color .25s; }
.icc-row:hover .icc-row__brewery { color:#fff; }
.icc-row__brand { font-family:'Noto Sans JP',sans-serif; font-weight:400; font-size:.85rem; color:#A99C8C; margin-top:.25rem; line-height:1.5; }
.icc-row__match { color:#8a7d6e; margin-right:.35rem; }
@media (max-width:520px) { .icc-row { grid-template-columns:5.2em 1fr; gap:.9rem; } }
.icc__note { color:#8a7d6e; font-size:.8rem; line-height:1.8; max-width:660px; margin:-1.6rem 0 2rem; }
.icc-row__year { font-family:'Cormorant Garamond',serif; font-style:italic; font-size:1.3rem; color:#8a7d6e; }
.rank-chip { font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:700; font-size:.8rem;
  letter-spacing:.08em; padding:.45rem .2rem; text-align:center; line-height:1; }
.rank-chip--win { background:var(--accent); color:#FAF6ED; }
.rank-chip--2nd { border:1px solid #D9694F; color:#E8917B; }
.rank-chip--3rd { border:1px solid #8a7d6e; color:#C9BFAE; }
.rank-chip--fin { border:1px solid #463c36; color:#8a7d6e; }

/* GLOBAL 行先（地域別・旅程インデックス） */
.dest-group { border-top:1px solid var(--line); padding:1.6rem 0 1.2rem; }
.dest-group:last-child { border-bottom:1px solid var(--line); }
.dest-head { display:flex; align-items:baseline; gap:1.1rem; margin-bottom:1.1rem; }
.dest-head__name { font-family:'Cormorant Garamond',serif; font-style:italic; font-weight:700;
  font-size:clamp(1.9rem,4.5vw,2.8rem); color:var(--accent); letter-spacing:.03em; line-height:1; white-space:nowrap; }
.dest-head__rule { flex:1; height:1px; background:var(--line); }
.dest-head__count { font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.76rem; letter-spacing:.12em; color:var(--ink-mute); white-space:nowrap; }
.dest-item { display:block; text-decoration:none; color:inherit; padding:.7rem 0 .7rem 1.3rem;
  border-left:3px solid var(--line-soft); margin-bottom:.7rem; transition:border-color .25s, padding-left .25s; }
.dest-item:last-child { margin-bottom:0; }
.dest-item:hover { border-left-color:var(--accent); padding-left:1.7rem; }
.dest-item__title { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.12rem; color:var(--ink); line-height:1.5; }
.dest-item__year { font-family:'Cormorant Garamond',serif; font-style:italic; font-size:.92rem; color:var(--accent); margin-left:.55rem; }
.dest-item__meta { font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:500; font-size:.84rem; color:var(--ink-soft); letter-spacing:.04em; margin-top:.3rem; }
.dest-item__note { font-size:.83rem; color:var(--ink-mute); line-height:1.75; margin-top:.3rem; }

/* その他受賞・メディア 行 */
.acc-row { display:grid; grid-template-columns:1fr auto; gap:1.1rem; align-items:start;
  padding:1.15rem 0; border-bottom:1px solid var(--line); text-decoration:none; color:inherit; transition:padding-left .25s; }
.acc-row:hover { padding-left:.5rem; }
.acc-row:last-child { border-bottom:none; }
@media (max-width:520px) { .acc-row { gap:.8rem; } }
.acc-row__title { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.02rem; color:var(--ink); line-height:1.55; }
.acc-row__brewery { font-size:.85rem; color:var(--ink-soft); margin-top:.3rem; }
.acc-row__right { text-align:right; white-space:nowrap; }
.acc-row__year { font-family:'Cormorant Garamond',serif; font-style:italic; font-size:1.05rem; color:var(--accent); }
.acc-row__pref { display:block; font-size:.8rem; color:var(--ink-mute); margin-top:.2rem; }
"""



# 受賞データの brand 名から銘柄ページを特定する。
# 部分一致だと「花風」が3銘柄に当たるなど誤リンクするため、確実なものだけ明示する。
AWARD_BRAND_INDEX = {
    # ICC SAKE AWARD は蔵に贈られる賞で、brand は「順位を決めた試合で出した酒」。
    # その酒がDBの銘柄と同じ商品のときだけ結ぶ（2026-10-24 公式発表で確認）。
    #   ✕ linne「800 大麦 樽熟成」… DBの800 大麦は2025年12月発売の天盃共同醸造版で別の酒
    #   ✕ 稲とアガベ OGAラベル … DBのどの銘柄と同じ商品か確認できない
    ("pukupuku", "#ODAKA – 蔵付酵母 木桶どぶろく –"): 4,
    ("haccoba", "水を編む シリーズ"): 4,
    ("dejima-hosendo", "芳扇 吟雲（九州初作付・初収穫の美山錦100%どぶろく）"): 2,
}




def award_brand_href(slug, brand_name):
    """受賞銘柄の個別ページがあればそのパスを返す。特定できなければ None。"""
    if not brand_name:
        return None
    i = AWARD_BRAND_INDEX.get((slug, brand_name))
    if i is None:
        return None
    return f"../brand/{slug}-{i}.html"


def gen_awards():
    """受賞・メディア・海外進出ハブ（殿堂デザイン）"""
    OUT = REPO_ROOT / "awards"
    OUT.mkdir(exist_ok=True)

    # 分類
    icc_entries = []      # (slug, it)  ICC SAKE AWARD
    other_awards = []     # (slug, it)  ICC以外の受賞
    global_entries = []   # (slug, it)
    media_entries = []    # (slug, it)
    for slug, items in AWARDS.items():
        for it in items:
            if it["type"] == "award":
                if "WORLD CRAFT SAKE AWARD" in it["title"]:
                    continue  # 決勝6銘柄の表（WCSA_2026）で別に出す
                if "ICC SAKE AWARD" in it["title"]:
                    icc_entries.append((slug, it))
                else:
                    other_awards.append((slug, it))
            elif it["type"] == "global":
                global_entries.append((slug, it))
            elif it["type"] == "media":
                media_entries.append((slug, it))

    # ICC: ランク序列でソート
    def rank_meta(title):
        if "準優勝" in title:
            return (1, "準優勝", "2nd")
        if "優勝" in title:  # 優勝・初代優勝
            label = "初代優勝" if "初代" in title else "優勝"
            return (0, label, "win")
        if "第3位" in title:
            return (2, "第3位", "3rd")
        if "準決勝" in title:
            return (3, "準決勝進出", "fin")
        if "決勝トーナメント" in title:
            # 予選を抜けた6社の勝ち抜き戦への出場（決勝戦への進出ではない）
            return (4, "決勝T進出", "fin")
        return (5, "出場", "fin")

    award_brewery_count = len(set(s for s, _ in icc_entries) | set(s for s, _ in other_awards)
                              | set(r[5] for r in WCSA_2026 if r[5]))

    html = page_head("クラフトサケの受賞一覧｜WORLD CRAFT SAKE AWARD・ICC SAKE AWARD",
                     "クラフトサケアワード（WORLD CRAFT SAKE AWARD 2026）の総合グランプリ・部門優勝と決勝6銘柄、ICC SAKE AWARD 全大会の入賞蔵、海外のレストランでの提供まで。公式発表で確認した受賞だけを載せています。",
                     "/awards/")
    html += f"<style>{AWARDS_CSS}</style>"
    html += masthead("EXTRA — ACCOLADES & GLOBAL", f"{award_brewery_count} breweries awarded")
    html += crumbs("受賞・海外進出")
    html += hero(
        "— 実績で選ぶ ／ ACCOLADES & GLOBAL",
        '頂点と、<span class="accent">世界</span>から。',
        'まだ10年に満たない新ジャンルが、専門のアワードで頂点を競い、世界のトップレストランに選ばれ、欧米アジアへ渡っていく。クラフトサケの"現在地"を、受賞と海外進出から見つける。',
        '評価の物差しがまだ固まっていない新ジャンルだからこそ、第三者の評価は銘柄選びの確かな手がかりになる。ここに載せているのは、コンテストの受賞歴や海外進出の実績を、蔵やコンテストの公式発表で確認できたものだけ。賞は「その年・その場での評価」であって絶対の序列ではないが、初めての一本を外したくないとき、贈り物で間違いたくないときの指針には十分役立つ。受賞した蔵のページへ進めば、同じ蔵の別の表現にも出会える。贈答用途なら<a href="../guide/gift.html">ギフトガイド</a>も合わせてどうぞ。'
    )
    html += '<div class="awards-wrap">'

    # ── No.01 WORLD CRAFT SAKE AWARD 2026（クラフトサケ専門のアワード）──
    wcsa_rows = ""
    for prize, dept, brand, kura, pref, slug in WCSA_2026:
        win = prize != "決勝進出"
        variant = "win" if win else "fin"
        kura_html = (f'<a href="../brewery/{slug}.html">{kura}</a>' if slug else kura)
        wcsa_rows += f"""
      <div class="wcsa-row">
        <span class="rank-chip rank-chip--{variant}">{prize.replace("・", "<br>")}</span>
        <div><div class="wcsa-row__brand">{brand}</div>
        <div class="wcsa-row__meta">{kura_html}（{pref}）・{dept}部門{"" if slug else "・saketto未収録"}</div></div>
      </div>"""
    html += f"""
  <section class="awards-sec">
    <div class="section-meta"><span class="section-meta__num">No. 01</span><span class="section-meta__label">WORLD CRAFT SAKE AWARD 2026</span><span class="section-meta__count">/ 決勝 6 銘柄</span><span class="section-meta__rule"></span></div>
    <h2 class="cat-title">クラフトサケアワード、<br>最初の頂点。</h2>
    <p class="awards-sec__desc">2026年に始まった、クラフトサケ専門のアワード。主催はワールドクラフトサケアワード実行委員会（株式会社STABLES）、共催はクラフトサケブリュワリー協会。12月6日の決勝で、総合グランプリと3部門の優勝が決まった（公式サイトの発表より）。</p>
    <div class="wcsa-list">{wcsa_rows}
    </div>
    <p class="wcsa-note">結果は銘柄ごとに発表されています。部門は「サケ」（もろみを漉したもの）・「どぶろく」（漉していないもの）・「プレミアム」（720ml以下・税込5,500円以上）。出典：<a href="{WCSA_2026_SOURCE}" target="_blank" rel="noopener">WORLD CRAFT SAKE AWARD 2026 公式サイト</a></p>
    <p class="wcsa-more"><a href="../guide/craftsake-award.html">審査のしくみと決勝6銘柄の解説を読む<span aria-hidden="true">→</span></a></p>
  </section>"""

    # ── No.02 ICC SAKE AWARD（墨の殿堂）──
    # 大会別グルーピング（新しい大会順）、各大会内はランク序列
    by_year = defaultdict(list)
    for slug, it in icc_entries:
        by_year[(icc_event_key(it), it.get("event") or str(it.get("year") or "年不明"))].append((slug, it))
    icc_rows = ""
    for key in sorted(by_year.keys(), reverse=True):
        ylabel = key[1].replace("ICC ", "")
        icc_rows += f'\n        <div class="icc-year">{ylabel}</div>'
        for slug, it in sorted(by_year[key], key=lambda x: rank_meta(x[1]["title"])[0]):
            b = by_slug(slug)
            if not b:
                continue
            _, label, variant = rank_meta(it["title"])
            # 順位は蔵に贈られる。brand は「その順位を決めた試合で出した酒」なので、そう書く
            _match = icc_match_label(it["title"])
            brand_html = (f'<div class="icc-row__brand"><span class="icc-row__match">{_match}</span>'
                          f'「{it["brand"]}」</div>') if it.get("brand") else ''
            # 行は蔵のページへ（賞は蔵のもの）。画像は置かない：蔵の風景イメージは受賞した酒の写真と
            # 紛らわしい（社長 2026-10-26「蔵なら画像いらんだろ」）
            _href = f"../brewery/{slug}.html"
            icc_rows += f"""
        <a class="icc-row" href="{_href}">
          <span class="rank-chip rank-chip--{variant}">{label}</span>
          <div><div class="icc-row__brewery">{b['name']}</div>{brand_html}</div>
        </a>"""
    html += f"""
  </div>
  <section class="icc">
    <svg class="icc__emblem" viewBox="0 0 220 220" xmlns="http://www.w3.org/2000/svg" aria-label="ICC SAKE AWARD">
      <circle cx="110" cy="110" r="92" fill="none" stroke="#B33A2A" stroke-width="2.5"/>
      <circle cx="110" cy="110" r="83" fill="none" stroke="#B33A2A" stroke-width="1"/>
      <g fill="#B33A2A"><path d="M88 51l5 7-5 7-5-7z"/><path d="M110 49l5.5 8-5.5 8-5.5-8z"/><path d="M132 51l5 7-5 7-5-7z"/></g>
      <text x="110" y="120" text-anchor="middle" font-family="'Cormorant Garamond', serif" font-weight="700" font-size="58" letter-spacing="4" fill="#E8917B">ICC</text>
      <line x1="68" y1="134" x2="152" y2="134" stroke="#B33A2A" stroke-width="0.8" opacity="0.55"/>
      <text x="110" y="156" text-anchor="middle" font-family="'Zen Kaku Gothic Antique', sans-serif" font-weight="700" font-size="16" letter-spacing="6" fill="#D9694F">SAKE AWARD</text>
    </svg>
    <div class="icc__inner">
      <div class="icc__eyebrow">— No.02 ／ ICC SAKE AWARD</div>
      <h2 class="icc__title">酒の種類を越えて、<br>勝ち抜いた蔵。</h2>
      <p class="icc__desc">ICCサミット（年2回・福岡と京都）で開かれる「ICC SAKE AWARD」。日本酒・シードル・ビール・ジン・泡盛まで、種類の違う酒が同じ土俵で勝ち抜き戦を戦う。saketto収録の蔵が残した戦績を、大会ごとに並べた。</p>
      <p class="icc__note">順位は蔵（酒造）に贈られる賞です。勝ち抜き戦では試合ごとに酒を替えて出すため、各蔵には順位を決めた試合で出した酒を添えています（ICC公式の結果発表より）。</p>
      <div class="icc-list">{icc_rows}
      </div>
    </div>
  </section>
  <div class="awards-wrap">"""

    # ── No.02 GLOBAL ──
    def dest_label(it):
        t = it["title"]
        if "Disfrutar" in t or "Mugaritz" in t:
            return "SPAIN"
        if "欧米" in t:
            return "USA / EUROPE"
        if "アジア" in t:
            return "ASIA"
        if "イタリア" in t or "ITALY" in t:
            return "ITALY"
        return "GLOBAL"

    # 地域でグルーピング（物語順）。地名を主役にした旅程インデックス
    region_groups = defaultdict(list)
    for slug, it in global_entries:
        region_groups[dest_label(it)].append((slug, it))
    region_order = ["SPAIN", "USA / EUROPE", "ITALY", "ASIA", "GLOBAL"]
    ordered_regions = [r for r in region_order if r in region_groups] + \
                      [r for r in region_groups if r not in region_order]

    dest_html = ""
    for region in ordered_regions:
        items = region_groups[region]
        disp = region.replace(" / ", " · ")
        item_rows = ""
        for slug, it in items:
            b = by_slug(slug)
            if not b:
                continue
            yr = f'<span class="dest-item__year">{it["year"]}</span>' if it.get("year") else ''
            note = f'<div class="dest-item__note">{it["brand"]}</div>' if it.get("brand") else ''
            item_rows += f"""
        <a class="dest-item" href="../brewery/{slug}.html">
          <div class="dest-item__title">{it['title']}{yr}</div>
          <div class="dest-item__meta">{b['name']}（{b['prefecture']}）</div>{note}
        </a>"""
        dest_html += f"""
      <div class="dest-group">
        <div class="dest-head"><span class="dest-head__name">{disp}</span><span class="dest-head__rule"></span><span class="dest-head__count">{len(items)} 件</span></div>{item_rows}
      </div>"""
    html += f"""
  <section class="awards-sec">
    <div class="section-meta"><span class="section-meta__num">No. 03</span><span class="section-meta__label">GLOBAL EXPANSION</span><span class="section-meta__count">/ {len(set(s for s,_ in global_entries))} 蔵</span><span class="section-meta__rule"></span></div>
    <h2 class="cat-title">世界へ、渡っていく。</h2>
    <p class="awards-sec__desc">世界ベストレストラン2024年1位「Disfrutar」、旧3つ星「Mugaritz」が選んだ遠野のどぶろく。欧米・アジアへの輸出、海外法人の設立 — クラフトサケはもう国境を越えている。</p>
    {dest_html}
  </section>"""

    # ── No.03 その他の受賞 ──
    def acc_row(slug, it, show_pref=True):
        b = by_slug(slug)
        if not b:
            return ""
        brand_html = f'<div class="acc-row__brewery">{b["name"]}{("／" + it["brand"]) if it.get("brand") else ""}</div>'
        yr = f'<span class="acc-row__year">{it["year"]}</span>' if it.get("year") else ''
        pref = f'<span class="acc-row__pref">{b["prefecture"]}</span>' if show_pref else ''
        return f"""
      <a class="acc-row" href="../brewery/{slug}.html">
        <div><div class="acc-row__title">{it['title']}</div>{brand_html}</div>
        <div class="acc-row__right">{yr}{pref}</div>
      </a>"""

    other_rows = "".join(acc_row(s, it) for s, it in sorted(other_awards, key=lambda x: -(x[1].get("year") or 0)))
    html += f"""
  <section class="awards-sec">
    <div class="section-meta"><span class="section-meta__num">No. 04</span><span class="section-meta__label">OTHER ACCOLADES</span><span class="section-meta__count">/ {len(other_awards)} 件</span><span class="section-meta__rule"></span></div>
    <h2 class="cat-title">その他の受賞。</h2>
    <p class="awards-sec__desc">東北 クラフトサケ Award、日本パッケージデザイン大賞、東北アントレプレナー大賞、Tokyo酒チャレンジ金賞 — 味だけでなく、デザイン・起業・品質でも評価される。</p>

    <div>{other_rows}
    </div>
  </section>"""

    html += '</div>'
    html += footer()

    out = OUT / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"  awards/index.html  (ICC{len(icc_entries)} / 海外{len(global_entries)} / 他受賞{len(other_awards)} ※メディア非掲載)")


def gen_breweries_hub():
    """蔵ハブ（4軸の「蔵」の受けページ。従来は index.html#breweries アンカーのみで非対称だった）"""
    OUT = REPO_ROOT / "brewery"
    OUT.mkdir(exist_ok=True)

    total = len(BREWERIES)
    assoc = sum(1 for b in BREWERIES if b.get("association"))
    indep = total - assoc

    html = page_head(
        f"クラフトサケ醸造所一覧｜全国{total}蔵の所在地・特徴・銘柄",
        f"全国のクラフトサケ醸造所{total}蔵（協会加盟{assoc}＋独立系{indep}）を一覧で横断。所在地・創業・特徴・収録銘柄まで、公式サイトで一次確認した情報だけを収録した蔵の索引。",
        "/brewery/")
    html += masthead("AXIS 02 — BREWERIES", f"{total} breweries")
    html += crumbs("蔵から探す")
    html += hero(
        "— ALL BREWERIES",
        '蔵から、<span class="accent">探す</span>。',
        f'クラフトサケは、蔵の思想がそのまま味になる酒。震災復興の東北から、駅ナカの都市型、南国素材の蔵まで、{total}蔵の物語から次の一本を選ぶ。',
        'クラフトサケの蔵は、そのほとんどが2020年代に生まれたばかり。だからこそ、どの蔵にも「なぜ酒を造るのか」の物語が色濃く残っている。蔵のページでは、成り立ちと哲学、仕込みの特徴、収録銘柄までまとめて読める。土地から辿りたいなら<a href="../region/">地域から探す</a>、造りの系統で選びたいなら<a href="../genre/">ジャンルから探す</a>も合わせてどうぞ。'
    )
    html += '<div style="max-width:1100px; margin:0 auto; padding:0 2rem 2rem">'
    html += f"""
  <section class="section">
    <div class="section-meta">
      <span class="section-meta__num">No. 01</span>
      <h2 class="section-meta__label">ALL BREWERIES</h2>
      <span class="section-meta__count">/ {total} 蔵</span>
      <span class="section-meta__rule"></span>
    </div>
    <p class="thumb-note">ボトルの画像は、商品写真をもとに作り直したイメージです（線画は画像の無い銘柄）。</p>
    <div class="brewery-grid">"""
    for i, b in enumerate(BREWERIES, 1):
        html += render_brewery_card(b, i, picks=brand_picks(b))
    html += """
    </div>
  </section>"""
    html += '</div>'
    html += footer()

    out_path = OUT / "index.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"  brewery/index.html  ({total}蔵の索引)")


def main():
    print("生成中...")
    gen_subingredients()
    gen_breweries_hub()
    gen_regions()
    gen_genres()
    gen_furusato()
    gen_awards()
    print("\n✓ 6ハブページ生成完了（副原料・蔵・地域・ジャンル・ふるさと納税・受賞）")


if __name__ == "__main__":
    main()
