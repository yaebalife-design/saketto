# -*- coding: utf-8 -*-
"""saketto / サイト内検索の静的インデックス生成

各ページの検索ボックスが fetch する assets/search-index.json を生成する。

収録:
  - 蔵25 / 銘柄143（件数は増えるので目安）（名前・かな・蔵名・県・地方・副原料・製法・味の印象で引ける）
  - 読みもの10本＋一覧、6つのハブ、法的3ページ
    （「花酛」「木桶」「ふるさと納税」「飲み方」等のサイト内の看板語で
      自サイトが引けない状態だったため）

URLは Cloudflare Pages の実URL（拡張子なし）で出す。

実行: cd ツール/saketto_repo/tools && python gen_search_index.py
※ データを変えたら（銘柄追加等）これも再実行して JSON を更新すること。
"""

import glob
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
from breweries_master import BREWERIES, REGIONS
from breweries_brands import BRANDS, is_alias

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT = REPO_ROOT / "assets" / "search-index.json"

# 県 → 地方（「東北」等の広い語でも引けるように）
PREF_TO_REGION = {}
for _r in REGIONS:
    _key = _r[0] if isinstance(_r, (list, tuple)) else _r
    _name = _r[1] if isinstance(_r, (list, tuple)) and len(_r) > 1 else _key
    for _b in BREWERIES:
        if _b.get("region") in (_key, _name):
            PREF_TO_REGION[_b["prefecture"]] = _name

# 読みもの（タイトル＋検索されそうな語）
GUIDES = [
    ("guide/craftsake-towa", "クラフトサケとは", "基礎を知る", "クラフトサケ 定義 その他の醸造酒 日本酒 違い クラフト日本酒 品目 ラベル 種類 ホップサケ 果実サケ 製法 免許 協会 商標 価格 度数"),
    ("guide/doburoku", "どぶろくとは", "基礎を知る", "どぶろく ドブロク 濁酒 にごり酒 清酒 日本酒 甘酒 酒粕 マッコリ 違い こす 度数 品目 活性 おりがらみ 酒母 生酛 菩提酛 水酛 特区 自家醸造"),
    ("guide/doburoku-hozon", "どぶろくの開け方・保存方法・賞味期限", "基礎を知る", "開け方 開栓 吹きこぼれ 噴き出し ガス抜き 保存 保存方法 冷蔵 要冷蔵 常温 冷凍 賞味期限 期限 開封後 上澄み 澱 おり 生 火入れ 活性 クール便"),
    ("guide/doburoku-jikasei", "どぶろくを家で作ると違法？", "基礎を知る", "自家醸造 自家製 作り方 違法 酒税法 免許 罰則 拘禁刑 梅酒 甘酒 ヨーグルトメーカー ビールキット 特区 どぶろく裁判 最高裁 体験"),
    ("guide/craftsake-award", "クラフトサケアワード2026 結果", "選ぶ・探す", "クラフトサケアワード WORLD CRAFT SAKE AWARD ワールドクラフトサケアワード 2026 受賞 結果 総合グランプリ 部門 優勝 決勝 稲とアガベ ASIAN WISDOM SAKE ぷくぷく醸造 VaVaVa 秋保ハートロックサケ 磊眞 RAIZIN LIBROM あまおう ハッピー太郎 クレオパトラ OMONA YANGJO SAMHAE 審査 ICC SAKE AWARD どぶろく部門 Makuake賞"),
    ("guide/doburoku-osusume", "どぶろくのおすすめ12選", "選ぶ・探す", "どぶろく おすすめ 人気 通販 濁酒 ドブロク 古典どぶろく 生酛 水もと 菩提もと 速醸 とおの nondo ハッピーどぶろく ハッピー太郎 芳扇 でじま芳扇堂 翔空 LAGOON 酔いどれイチゴ マルゲリータ うきうきホップ ハーブティー 亀の尾 東京駅 平和どぶろく"),
    ("guide/doburoku-nomikata", "どぶろくの飲み方", "基礎を知る", "どぶろく 飲み方 温め方 温める 熱燗 ぬる燗 燗 レンジ 湯せん 割り方 割合 炭酸割り ソーダ割り ビール割り 牛乳割り ヨーグルト カルピス ロック 上澄み 混ぜる 振る おつまみ 合う料理 グラス 飲みにくい 余った 白川郷 濁酒"),
    ("guide/doburoku-dosuu", "どぶろくの度数は何度？", "基礎を知る", "どぶろく 度数 アルコール 何度 低い 高い 低アルコール 一覧 カロリー 糖質 純アルコール 日本酒度 濁酒"),
    ("guide/doburoku-tokku", "どぶろく特区とは・全国一覧", "基礎を知る", "どぶろく特区 特区 一覧 全国 都道府県 遠野 岩手 秋田 山形 福島 新潟 長野 高知 三原村 広島 九州 北海道 農家民宿 免許 白川郷 研究大会"),
    ("guide/sonota-no-jozoshu", "その他の醸造酒とは", "基礎を知る", "その他の醸造酒 その他醸造酒 醸造酒 とは 品目 酒税法 定義 区分 税率 酒税 免許 リキュール 発泡酒 雑酒 清酒 違い 紹興酒 濁酒 発泡性 第三のビール 新ジャンル ラベル 表示"),
    ("guide/craft-sake-week", "クラフトサケウィークとは", "基礎を知る", "クラフトサケウィーク CRAFT SAKE WEEK クラフトサケウイーク 六本木ヒルズ 六本木 イベント 日本酒 中田英寿 2026 2027 日程 いつ 料金 チケット コイン スターターセット 猩猩宴 しょうじょうえん 高輪 祭典 フェス"),
    ("guide/doburoku-matsuri", "どぶろく祭りとは・全国の日程一覧", "基礎を知る", "どぶろく祭り どぶろく祭 どぶろくまつり 日程 いつ 2026 2027 一覧 白川郷 白川村 岐阜 小網神社 東京 藤沢 大府 長草天神社 大分 杵築 遠野 どべっこ祭り 神社 由来 御神酒 新嘗祭 盃 持ち帰り 出雲 熊野 行方 福島"),
    ("guide/makkori-amazake", "マッコリと甘酒の違い", "基礎を知る", "マッコリ 甘酒 違い 似てる 酒粕 米麹 麹 ヌルク 白麹 アルコール 度数 リキュール 甘味料 アスパルテーム 生マッコリ 殺菌 保存 チヂミ 季語 子ども 運転 カロリー どぶろく にごり酒"),
    ("guide/nomikata", "クラフトサケの飲み方・楽しみ方", "基礎を知る", "飲み方 温度 燗 冷酒 保存 開栓 器 グラス ペアリング 料理 ソーダ割り 季節"),
    ("guide/osusume", "クラフトサケ おすすめ12選", "選ぶ・探す", "おすすめ 12選 人気 初心者 はじめて 選び方 受賞 ICC 飲み比べ"),
    ("guide/doko-de-kaeru", "クラフトサケはどこで買える？", "選ぶ・探す", "どこで買える 買い方 通販 公式 EC 楽天 ふるさと納税 酒屋 取扱店 入手"),
    ("guide/gift", "ギフトに贈るクラフトサケ", "選ぶ・探す", "ギフト 贈り物 プレゼント 手土産 お祝い 予算 のし 熨斗 ラッピング ふるさと納税"),
    ("guide/furusato", "ふるさと納税でクラフトサケを手に入れる", "選ぶ・探す", "ふるさと納税 返礼品 寄附 控除 ワンストップ特例 上限 シミュレーション 楽天ふるさと納税 ふるさとチョイス au PAY 品切れ"),
    ("guide/kioke", "木桶仕込みとは", "深く味わう", "木桶 木桶仕込み きおけ 樽酒 違い タンク ホーロー 杉 竹 箍 たが 蔵付き 微生物 生酛 水もと 醤油 味噌 発酵 職人"),
    ("guide/hanamoto", "花酛（はなもと）とは", "深く味わう", "花酛 はなもと 唐花草 カラハナソウ ホップ 東洋のホップ haccoba 幻 復刻"),
    ("guide/zenkoji", "全麹仕込み（全麹酒）とは", "深く味わう", "全麹 全麹仕込み 全糀 ぜんこうじ 十割麹 麹100% 麹歩合 掛米 麹 清酒 その他の醸造酒 泡盛 黄麹 白麹 黒麹"),
    ("guide/nomeru-kura", "クラフトサケが飲める醸造所", "選ぶ・探す", "飲める 醸造所 併設 バー パブ 角打ち 直売 見学 体験 予約 東京 大阪 東京駅 新橋 浅草 どぶろく 訪ねる アクセス"),
    ("guide/new-breweries", "いま生まれている、新しい蔵", "深く味わう", "新しい蔵 新規参入 免許 開業 駅ナカ 商店街 団地 離島 海外 輸出 協会"),
]

# ハブ・静的ページ
PAGES = [
    ("brand/", "銘柄一覧", "一覧", "銘柄 一覧 全銘柄 リスト 度数 価格 安い順 比較 並べ替え"),
    ("subingredients/", "副原料から探す", "軸", "副原料 ホップ 果実 茶葉 ハーブ 米のみ 特殊副原料 逆引き"),
    ("brewery/", "蔵から探す", "軸", "蔵 醸造所 ブルワリー 一覧 全国"),
    ("region/", "地域から探す", "軸", "地域 都道府県 産地 東北 関東 中部 関西 九州 沖縄"),
    ("genre/", "ジャンルから探す", "軸", "ジャンル ホップサケ 果実サケ 古典どぶろく 全麹酒 木桶仕込み 異素材麹 茶葉ハーブ"),
    ("furusato/", "ふるさと納税から探す", "軸", "ふるさと納税 寄附 返礼品 楽天ふるさと納税 ふるさとチョイス ふるなび さとふる"),
    ("awards/", "受賞から探す", "軸", "受賞 賞 ICC SAKE AWARD 金賞 コンテスト 海外 評価"),
    ("guide/", "読みもの", "読みもの", "読みもの 記事 ガイド コラム 入門"),
    ("about", "運営者情報", "サイト情報", "運営者 about 編集方針 一次ソース 問い合わせ"),
    ("privacy", "プライバシーポリシー", "サイト情報", "プライバシー 個人情報 cookie アクセス解析"),
    ("disclaimer", "免責事項・広告表記", "サイト情報", "免責 広告 アフィリエイト PR 表記"),
    ("contact", "お問い合わせ", "サイト情報", "問い合わせ 連絡 掲載依頼 修正依頼 誤り 指摘 取り下げ フォーム"),
]


def _brand_details():
    """brand_data から製法・味の語を拾って検索語に足す。"""
    out = {}
    for p in glob.glob(str(Path(__file__).resolve().parent / "brand_data" / "*.json")):
        d = json.load(open(p, encoding="utf-8"))
        out[d["brewery"]] = list(d["brands"].values())
    return out


DETAILS = _brand_details()


def main():
    entries = []
    for b in BREWERIES:
        slug = b["slug"]
        region = PREF_TO_REGION.get(b["prefecture"], "")
        entries.append({
            "u": f"brewery/{slug}",
            "n": b["name"],
            "m": f"蔵 ／ {b['prefecture']}・{b['city']}",
            "t": " ".join(filter(None, [b["name"], b.get("name_kana", ""), slug,
                                        b["prefecture"], b["city"], region,
                                        b.get("features", "")])).lower(),
        })
        dets = DETAILS.get(slug, [])
        for i, br in enumerate(BRANDS.get(slug, [])):
            if is_alias(slug, i):
                continue
            subs = [s for s in (br.get("sub_ingredients") or []) if s]
            det = dets[i] if i < len(dets) else {}
            method = " ".join(str(det.get(k) or "") for k in
                              ("shubo", "koji", "vessel", "rice_variety", "flavor_basis"))
            meta = f"銘柄 ／ {b['name']}（{b['prefecture']}）"
            if subs:
                meta += "　／ " + "・".join(subs[:2])
            entries.append({
                "u": f"brand/{slug}-{i}",
                "n": br["name"],
                "m": meta,
                "t": " ".join(filter(None, [br["name"], br.get("kana", ""), b["name"],
                                            slug, b["prefecture"], region,
                                            br.get("note", ""), method] + subs)).lower(),
            })

    for u, n, cat, kw in GUIDES:
        entries.append({"u": u, "n": n, "m": f"読みもの ／ {cat}", "t": f"{n} {kw}".lower()})
    for u, n, cat, kw in PAGES:
        entries.append({"u": u, "n": n, "m": cat, "t": f"{n} {kw}".lower()})

    OUT.write_text(json.dumps(entries, ensure_ascii=False, separators=(",", ":")),
                   encoding="utf-8")
    print(f"OK search-index.json: {len(entries)}件 ({OUT.stat().st_size // 1024}KB)")


if __name__ == "__main__":
    main()
