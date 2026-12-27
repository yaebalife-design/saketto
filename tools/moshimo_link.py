# -*- coding: utf-8 -*-
"""saketto / もしもアフィリエイト リンク生成

- 楽天: **saketto専用ID**。2026/06/14 もしもの登録媒体を作り直したため a_id を 5607459→5637367 へ更新（社長提供リンクで確認）。検索URLのみ使用。
- Amazon: **saketto専用ID**。2026/09/21 社長提供リンクで a_id=5637371 を受領し再開（旧 5609637 は媒体作り直しで無効）。
"""
import urllib.parse
import json
import os

# 楽天プロモ（saketto専用 / a_id=5637367 ／ 2026/06/14 媒体作り直しで更新）
# pl_id=616 は &url= でリンク先を指定できる「商品リンク(MyLink)」型（社長提供リンクで確認）。
# 本DBは各銘柄名の楽天検索URLを &url= に渡すため、この型を使う。
RAKUTEN_AID = "5637367"
RAKUTEN_PID = "54"
RAKUTEN_PC_ID = "54"
RAKUTEN_PL_ID = "616"

# Amazonプロモ（saketto専用 / a_id=5637371 ／ 2026/09/21 社長提供リンクで確認）
# pl_id=4062 は &url= でリンク先を指定できる型。Yahoo!と同じく1x1のインプレッション画像が
# 併記される仕様なので、リンクを出したページには amazon_impression_tag() を1回だけ入れる。
AMAZON_AID = "5637371"
AMAZON_PID = "170"
AMAZON_PC_ID = "185"
AMAZON_PL_ID = "4062"

# Yahoo!ショッピング（saketto専用 / 2026-09-01 社長提供リンクで確認）
# pl_id=18502 は &url= でリンク先を指定できる型。
# Yahoo! は「インプレッション計測用の1x1画像」を併記する仕様なので、
# リンクを出したページには yahoo_impression_tag() を1回だけ入れること
# （カードごとに出すとインプレッションの水増しになる）。
YAHOO_AID = "5783006"
YAHOO_PID = "1225"
YAHOO_PC_ID = "1925"
YAHOO_PL_ID = "18502"


def rakuten_search(query):
    """楽天市場の検索結果ページにもしも経由で誘導"""
    target = f"https://search.rakuten.co.jp/search/mall/{urllib.parse.quote(query)}/"
    return (
        f"https://af.moshimo.com/af/c/click?"
        f"a_id={RAKUTEN_AID}&p_id={RAKUTEN_PID}&pc_id={RAKUTEN_PC_ID}&pl_id={RAKUTEN_PL_ID}"
        f"&url={urllib.parse.quote(target, safe='')}"
    )


def rakuten_url(target):
    """楽天の任意ページ（商品ページ等）にもしも経由で誘導。

    pl_id=616 は &url= で任意のリンク先を指定できる型なので、検索結果だけでなく
    商品ページにもそのまま使える。ふるさと納税の返礼品は商品URLが分かっているため、
    検索に落とさず直接その返礼品へ送る（GIN-DBは検索URLしか持っておらず
    検索結果着地になっているが、saketto は実URLを持っているのでその必要がない）。
    """
    return (
        f"https://af.moshimo.com/af/c/click?"
        f"a_id={RAKUTEN_AID}&p_id={RAKUTEN_PID}&pc_id={RAKUTEN_PC_ID}&pl_id={RAKUTEN_PL_ID}"
        f"&url={urllib.parse.quote(target, safe='')}"
    )


def yahoo_search(query):
    """Yahoo!ショッピングの検索結果ページにもしも経由で誘導"""
    target = ("https://shopping.yahoo.co.jp/search?p="
              + urllib.parse.quote(query))
    return _yahoo_wrap(target)


def yahoo_url(target):
    """Yahoo!ショッピングの任意ページ（商品ページ等）にもしも経由で誘導"""
    return _yahoo_wrap(target)


def _yahoo_wrap(target):
    return (
        f"https://af.moshimo.com/af/c/click?"
        f"a_id={YAHOO_AID}&p_id={YAHOO_PID}&pc_id={YAHOO_PC_ID}&pl_id={YAHOO_PL_ID}"
        f"&url={urllib.parse.quote(target, safe='')}"
    )


def yahoo_impression_tag():
    """Yahoo!ショッピングのインプレッション計測タグ。

    **1ページに1回だけ**出すこと。もしもの管理画面のコードはリンクとセットで
    配布されるが、商品カードごとに貼るとインプレッションを水増しすることになる。
    """
    return (
        f'<img src="https://i.moshimo.com/af/i/impression?'
        f'a_id={YAHOO_AID}&p_id={YAHOO_PID}&pc_id={YAHOO_PC_ID}&pl_id={YAHOO_PL_ID}"'
        f' width="1" height="1" style="border:none" alt="" loading="lazy">'
    )


def amazon_search(query):
    """Amazon検索結果ページにもしも経由で誘導"""
    target = f"https://www.amazon.co.jp/s?k={urllib.parse.quote(query)}"
    return _amazon_wrap(target)


def amazon_product(url):
    """Amazon商品ページ(任意URL)にもしも経由で誘導"""
    return _amazon_wrap(url)


def _amazon_wrap(target):
    return (
        f"https://af.moshimo.com/af/c/click?"
        f"a_id={AMAZON_AID}&p_id={AMAZON_PID}&pc_id={AMAZON_PC_ID}&pl_id={AMAZON_PL_ID}"
        f"&url={urllib.parse.quote(target, safe='')}"
    )


def amazon_impression_tag():
    """Amazonのインプレッション計測タグ。**1ページに1回だけ**出すこと（yahoo_impression_tag と同じ理由）。"""
    return (
        f'<img src="https://i.moshimo.com/af/i/impression?'
        f'a_id={AMAZON_AID}&p_id={AMAZON_PID}&pc_id={AMAZON_PC_ID}&pl_id={AMAZON_PL_ID}"'
        f' width="1" height="1" style="border:none" alt="" loading="lazy">'
    )


def with_amazon_tag(html):
    """Amazonのリンクがあるのに計測タグが無いページに、</body> の直前で1回だけ足す（蔵ページ・記事用）。"""
    if f"a_id={AMAZON_AID}" in html and "/af/i/impression?" + f"a_id={AMAZON_AID}" not in html:
        return html.replace("</body>", amazon_impression_tag() + "\n</body>", 1)
    return html


# ── 実購入可否オーバーライド ─────────────────────────────────
# affiliate_overrides.json：銘柄ごとにAmazon/楽天で本当に買えるかをWeb調査して判定した結果。
# キー "slug:idx" → {"amazon":{"show":bool,"query":str|None,"product_url":str|None},
#                    "rakuten":{"show":bool,"query":str|None}}
# 調査スクリプト：ワークフロー saketto-affiliate-availability（2026/06/06）
_OVERRIDES = None


def _load_overrides():
    global _OVERRIDES
    if _OVERRIDES is None:
        path = os.path.join(os.path.dirname(__file__), "affiliate_overrides.json")
        try:
            with open(path, encoding="utf-8") as f:
                _OVERRIDES = json.load(f)
        except (OSError, ValueError):
            _OVERRIDES = {}
    return _OVERRIDES


def resolve_rakuten(slug, idx, name):
    """楽天リンクURLを返す。買えない判定ならNone（ボタン非表示）。未登録は名前検索にフォールバック。"""
    ov = _load_overrides().get(f"{slug}:{idx}")
    if ov is None:
        return rakuten_search(name)  # 未調査銘柄は従来どおり
    r = ov.get("rakuten") or {}
    if not r.get("show"):
        return None
    return rakuten_search(r.get("query") or name)


def resolve_yahoo(slug, idx, name):
    """Yahoo!ショッピングのリンクを返す。買えない判定・未調査ならNone（ボタン非表示）。

    楽天・Amazonと違い、**未登録は None**（検索へのフォールバックをしない）。
    記事に「収録銘柄すべてを実際に検索して確認している」と書いている以上、
    未調査の銘柄に自動でリンクを出すとその記述が嘘になるため。
    """
    ov = _load_overrides().get(f"{slug}:{idx}")
    if not ov:
        return None
    y = ov.get("yahoo") or {}
    if not y.get("show"):
        return None
    if y.get("product_url"):
        return yahoo_url(y["product_url"])
    return yahoo_search(y.get("query") or name)


def amazon_note(slug, idx):
    """購入ボタンに添える注記（容量や価格が公式と違うとき）。Amazon のほか Yahoo!・楽天の note も出す。無ければ None"""
    ov = _load_overrides().get(f"{slug}:{idx}") or {}
    notes = [(ov.get(m) or {}).get("note") for m in ("rakuten", "yahoo", "amazon") if (ov.get(m) or {}).get("show")]
    return "。".join(x for x in notes if x) or None


def resolve_amazon(slug, idx, name):
    """AmazonリンクURLを返す。買えない判定ならNone（ボタン非表示）。未登録は名前検索にフォールバック。"""
    ov = _load_overrides().get(f"{slug}:{idx}")
    if ov is None:
        return amazon_search(name)  # 未調査銘柄は従来どおり
    a = ov.get("amazon") or {}
    if not a.get("show"):
        return None
    if a.get("product_url"):
        return amazon_product(a["product_url"])
    return amazon_search(a.get("query") or name)


# ── 蔵単位の取扱店リンク ─────────────────────────────────
# 銘柄ごとのボタンは「その銘柄が買える」と確かめた物だけに出す（resolve_*）。
# それとは別に、1つの店がその蔵の酒をまとめて扱っている場合は、蔵ページの銘柄一覧の
# 下に「店でまとめて探す」ボタンを1つ出す。行き先は店舗内検索（在庫切れの商品も並ぶので
# 文言は「見る」にして、在庫は商品ごとに違うと添える）。
# checked: 確認日と、その時に並んでいた物。月次点検で並びが消えていたら外す。
BREWERY_SHOPS = {
    "akiu-heartrock": [{
        "kind": "yahoo",
        "label": "Yahoo!ショッピング（IMANAKA SAKESHOP）で秋保ハートロックサケの酒を見る →",
        "url": "https://store.shopping.yahoo.co.jp/imanaka-sakeshop/search.html?p="
               + urllib.parse.quote("秋保ハートロック"),
        "checked": "2026-12-27 店舗内検索で 磊眞 ホップ・磊眞 和紅茶スパークリング・磊峡 ホップ・伊達武神 の4品",
    }],
    "dejima-hosendo": [{
        "kind": "yahoo",
        "label": "Yahoo!ショッピング（ひろがる酒店）で芳扇堂の酒を見る →",
        "url": "https://store.shopping.yahoo.co.jp/hirogaru-saketen/search.html?p="
               + urllib.parse.quote("芳扇"),
        "checked": "2026-10-23 店舗内検索で でじま芳扇堂の酒23品（芳扇 友・波・雲・桜雲・雷雲、たすき 等）。"
                   "桜雲・波 目黒米雄町は在庫ありを銘柄ごとに確認済み",
    }],
    "librom": [{
        "kind": "yahoo",
        "label": "Yahoo!ショッピング（金二商事）でLIBROMの酒を見る →",
        "url": "https://store.shopping.yahoo.co.jp/kaneni-shouji/search.html?p="
               + urllib.parse.quote("LIBROM"),
        "checked": "2026-12-27 店舗内検索で LIBROM の酒16品",
    }],
    "happy-taro": [{
        "kind": "yahoo",
        "label": "Yahoo!ショッピング（べんのや）でハッピー太郎醸造所の酒を見る →",
        "url": "https://store.shopping.yahoo.co.jp/jizake-mie/search.html?p="
               + urllib.parse.quote("ハッピー太郎"),
        "checked": "2026-12-27 店舗内検索でハッピー太郎醸造所の酒19品",
    }],
    "ine-to-agave": [{
        "kind": "yahoo",
        "label": "Yahoo!ショッピング（べんのや）で稲とアガベの酒を見る →",
        "url": "https://store.shopping.yahoo.co.jp/jizake-mie/search.html?p="
               + urllib.parse.quote("稲とアガベ"),
        "checked": "2026-12-27 店舗内検索で稲とアガベの酒30品以上",
    }],
    "nondo": [{
        "kind": "yahoo",
        "label": "Yahoo!ショッピング（金二商事）でnondo（とおの）の酒を見る →",
        "url": "https://store.shopping.yahoo.co.jp/kaneni-shouji/search.html?p="
               + urllib.parse.quote("とおの"),
        "checked": "2026-12-27 店舗内検索でとおのの酒6品",
    }],
    "amanosato": [{
        "kind": "yahoo",
        "label": "Yahoo!ショッピング（友添本店）で天郷醸造所の酒を見る →",
        "url": "https://store.shopping.yahoo.co.jp/tomozoehonten-sake/search.html?p="
               + urllib.parse.quote("天郷"),
        "checked": "2026-12-27 店舗内検索で天郷の酒7品",
    }],
    "haccoba": [{
        "kind": "yahoo",
        "label": "Yahoo!ショッピング（長左ヱ門商店）でhaccobaの酒を見る →",
        "url": "https://store.shopping.yahoo.co.jp/s-wine/search.html?p="
               + urllib.parse.quote("haccoba"),
        "checked": "2026-12-27 店舗内検索で haccoba の酒8品",
    }],
    "lagoon": [{
        "kind": "yahoo",
        "label": "Yahoo!ショッピング（地酒の小島屋）でLAGOON BREWERYの酒を見る →",
        "url": "https://store.shopping.yahoo.co.jp/kojimaya-jizake/search.html?p="
               + urllib.parse.quote("翔空"),
        "checked": "2026-12-27 店舗内検索で翔空の酒5品",
    }],
}


def brewery_shop_links(slug):
    """蔵ページ用の取扱店リンク [(label, href, kind)]。提携が無効な店は出さない。"""
    out = []
    for s in BREWERY_SHOPS.get(slug, []):
        if s["kind"] == "yahoo" and YAHOO_ENABLED:
            out.append((s["label"], yahoo_url(s["url"]), "yahoo"))
        elif s["kind"] == "rakuten" and RAKUTEN_ENABLED:
            out.append((s["label"], rakuten_url(s["url"]), "rakuten"))
    return out


# ── アフィリエイトの有効/無効 ─────────────────────────────
# ここが唯一の定義。gen_sample_v2 が再エクスポートし、site_common の
# 広告表記もここを見る（表記だけ実態とズレるのを防ぐため）。
RAKUTEN_ENABLED = True    # 2026/05/31 楽天 saketto提携済 → ON
AMAZON_ENABLED = True     # 2026/09/21 新ID a_id=5637371 受領 → 再開（6/14〜9/21は旧ID無効で停止していた）
YAHOO_ENABLED = True      # 2026/09/01 Yahoo!ショッピング saketto提携済（社長提供リンクで確認）
AFFILIATE_ENABLED = RAKUTEN_ENABLED or AMAZON_ENABLED or YAHOO_ENABLED
