# -*- coding: utf-8 -*-
"""saketto / 受賞・メディア露出データ (2026-05-30確認・2026-12-10 WORLD CRAFT SAKE AWARD 2026／ICC全大会の結果と照合)

ICC SAKE AWARD は年2回（FUKUOKA＝2〜3月・KYOTO＝9月）。event に大会名を持つ。
賞は蔵に贈られ、brand は「その順位を決めた試合で出した酒」。
WORLD CRAFT SAKE AWARD は結果を銘柄ごとに発表（brand＝受賞・決勝進出した酒。誰が受けるかは公式に明記なし）

各蔵について受賞・メディア掲載・海外進出を構造化。
type: "award" | "media" | "global"
"""

AWARDS = {
    "akiu-heartrock": [
        {"type": "award", "year": 2026, "title": "WORLD CRAFT SAKE AWARD 2026 サケ部門優勝",
         "brand": "磊眞 -RAIZIN- 和紅茶スパークリング",
         "source": "https://event.stables.jp/worldcraftsakeaward2026/"},
    ],
    "sakata-hakko": [
        {"type": "award", "year": 2012, "title": "TOKYOどぶろくフェスタ 火入れ部門 大賞",
         "brand": "どぶろく ひとめぼれ（現在の「黒どぶ」）",
         "source": "https://sakatahakko.com/2012-tokyo"},
        {"type": "award", "year": 2012, "title": "TOKYOどぶろくフェスタ 火入れ部門 優秀賞",
         "brand": "ピンどぶ",
         "source": "https://sakatahakko.com/2012-tokyo"},
    ],
    "ine-to-agave": [
        {"type": "award", "year": 2026, "title": "WORLD CRAFT SAKE AWARD 2026 総合グランプリ・プレミアム部門優勝",
         "brand": "ASIAN WISDOM SAKE",
         "source": "https://event.stables.jp/worldcraftsakeaward2026/"},
        {"type": "award", "year": 2023, "event": "ICC KYOTO 2023", "title": "ICC SAKE AWARD 初代優勝",
         "brand": "稲とアガベ OGAラベル",
         "source": "https://industry-co-creation.com/news/93891"},
        {"type": "award", "year": 2024, "event": "ICC FUKUOKA 2024", "title": "ICC SAKE AWARD 第3位",
         "brand": "花風",
         "source": "https://industry-co-creation.com/news/99025"},
        {"type": "media", "year": 2024, "title": "Forbes JAPAN「CULTURE-PRENEURS 30」選出",
         "brand": "岡住修兵代表",
         "source": "https://prtimes.jp/main/html/rd/p/000000032.000097044.html"},
        {"type": "media", "year": None, "title": "日経・朝日・毎日・週刊ダイヤモンド・Discover Japan他多数",
         "brand": None,
         "source": "https://note.com/inetoagave/n/n50e1f47f6856"},
    ],
    "haccoba": [
        {"type": "award", "year": 2026, "title": "東北 クラフトサケ Award 2026 受賞（初開催・来場者の試飲投票で6蔵の頂点）",
         "brand": "zairai [海 sea]",
         "source": "https://prtimes.jp/main/html/rd/p/000000008.000186926.html"},
        {"type": "award", "year": 2025, "title": "日本パッケージデザイン大賞 銀賞（アルコール飲料部門）",
         "brand": "水を編む シリーズ",
         "source": "https://designcolon.com/haccoba-packageaward2025/"},
        {"type": "award", "year": 2025, "title": "東北アントレプレナー大賞（第32回東北ニュービジネス大賞）",
         "brand": None,
         "source": "https://prtimes.jp/main/html/rd/p/000000076.000061904.html"},
        {"type": "award", "year": 2025, "event": "ICC FUKUOKA 2025", "title": "ICC SAKE AWARD 準優勝",
         "brand": "hanamoto bretta-深熟-",
         "source": "https://industry-co-creation.com/news/109728"},
        {"type": "award", "year": 2023, "event": "ICC KYOTO 2023", "title": "ICC SAKE AWARD 準決勝進出",
         "brand": "カカオの夏休み", "source": "https://industry-co-creation.com/news/93891"},
        {"type": "global", "year": 2025, "title": "欧米進出開始（米/オランダ/ドイツ）",
         "brand": "Sunflower Sake(ポートランド)/Restaurant Flore(アムステルダム)/Enter Sake Berlin",
         "source": "https://prtimes.jp/main/html/rd/p/000000065.000061904.html"},
        {"type": "global", "year": None, "title": "アジア圏輸出（タイ/香港/シンガポール/台湾）",
         "brand": None,
         "source": "https://prtimes.jp/main/html/rd/p/000000065.000061904.html"},
    ],
    "pukupuku": [
        {"type": "award", "year": 2026, "title": "WORLD CRAFT SAKE AWARD 2026 どぶろく部門優勝・Makuake賞",
         "brand": "ぷくぷくホップ VaVaVa -DDH Doburoku-",
         "source": "https://event.stables.jp/worldcraftsakeaward2026/"},
        {"type": "award", "year": 2025, "event": "ICC KYOTO 2025", "title": "ICC SAKE AWARD 優勝",
         "brand": "#ODAKA – 蔵付酵母 木桶どぶろく –",
         "source": "https://industry-co-creation.com/news/115481"},
        {"type": "award", "year": 2024, "event": "ICC FUKUOKA 2024", "title": "ICC SAKE AWARD 決勝トーナメント進出",
         "brand": "ぷくぷく醸造の純米酒 天のつぶ92 w/ホップ", "source": "https://industry-co-creation.com/news/99025"},
        {"type": "media", "year": 2024, "title": "京都芸術大学「クラフトサケ学」非常勤講師開設",
         "brand": "代表・立川哲之氏",
         "source": "https://prtimes.jp/main/html/rd/p/000000005.000107087.html"},
        {"type": "media", "year": 2024, "title": "経済産業省METI Journal・greenz.jp・BS朝日他",
         "brand": None,
         "source": "https://greenz.jp/2024/03/08/fukushima12_tachikawa-tetsuyuki/"},
    ],
    "linne": [
        {"type": "award", "year": 2025, "event": "ICC KYOTO 2025", "title": "ICC SAKE AWARD 準優勝",
         "brand": "800 大麦 樽熟成 ヤオ オオムギ",
         "source": "https://industry-co-creation.com/news/115481"},
    ],
    "dejima-hosendo": [
        {"type": "award", "year": 2025, "title": "Tokyo酒チャレンジ 金賞",
         "brand": "芳扇 吟雲（九州初作付の美山錦を使ったどぶろく）",
         "source": "https://www.atpress.ne.jp/news/433545"},
    ],
    "nondo": [
        {"type": "global", "year": 2024, "title": "Mugaritz（スペイン・旧3つ星）で提供",
         "brand": None,
         "source": "https://88bamboo.co/blogs/brand-spotlights/this-is-yotaro-sasakis-nondo-from-a-tiny-inn-in-iwate-prefectures-tono-city-comes-a-doburoku-sake-that-even-michelin-chefs-want-and-cant-have"},
        {"type": "global", "year": 2024, "title": "Disfrutar（バルセロナ・世界ベストレストラン2024年1位）で提供",
         "brand": None,
         "source": "https://88bamboo.co/blogs/brand-spotlights/this-is-yotaro-sasakis-nondo-from-a-tiny-inn-in-iwate-prefectures-tono-city-comes-a-doburoku-sake-that-even-michelin-chefs-want-and-cant-have"},
    ],
    "librom": [
        {"type": "award", "year": 2026, "title": "WORLD CRAFT SAKE AWARD 2026 決勝進出（サケ部門）",
         "brand": "Pulcino（プルチーノ）あまおうのおさけ",
         "source": "https://event.stables.jp/worldcraftsakeaward2026/"},
        {"type": "global", "year": 2023, "title": "イタリア法人「LIBROM ITALY」設立",
         "brand": "バルバレスコ地区で現地米使用テスト醸造中",
         "source": "https://camp-fire.jp/projects/720095/view"},
    ],
    "happy-taro": [
        {"type": "award", "year": 2026, "title": "WORLD CRAFT SAKE AWARD 2026 決勝進出（どぶろく部門）",
         "brand": "やまのかみさん 園田のクレオパトラ",
         "source": "https://event.stables.jp/worldcraftsakeaward2026/"},
        {"type": "award", "year": 2024, "event": "ICC KYOTO 2024", "title": "ICC SAKE AWARD 準優勝",
         "brand": "something happy 久美子さんと桃子さん",
         "source": "https://industry-co-creation.com/news/104766"},
        {"type": "media", "year": 2023, "title": "dancyu「クラフトSAKE醸造所訪問レポート ネオどぶろく」前後編大型特集",
         "brand": None, "source": "https://dancyu.jp/special/2023_00006966.html"},
    ],
    "heiroku": [
        {"type": "media", "year": None, "title": "Diamond『新日本酒紀行』掲載",
         "brand": None, "source": "https://diamond.jp/articles/-/346256"},
    ],
    "fermenteria": [
        {"type": "award", "year": 2026, "event": "ICC KYOTO 2026", "title": "ICC SAKE AWARD 準決勝進出",
         "brand": "サケベイビー オリジナル生",
         "source": "https://industry-co-creation.com/news/127652"},
        {"type": "award", "year": 2026, "title": "第4回 美酒コンクール2026 ロウ・アルコール部門 金賞",
         "brand": "CITRÈNE JAPAN 柚子×山椒",
         "source": "https://prtimes.jp/main/html/rd/p/000000014.000135255.html"},
    ],
    "tokyo-station": [
        {"type": "media", "year": 2020, "title": "日経新聞「東京駅の店内で日本酒製造へ 国税庁、小売りに初認可」大型報道",
         "brand": None,
         "source": "https://www.nikkei.com/article/DGXMZO61253780X00C20A7EE8000/"},
    ],
    "sakenova": [
        {"type": "media", "year": 2025, "title": "日経新聞「サケアイ、佐渡に『クラフトサケ』の醸造所」",
         "brand": None,
         "source": "https://www.nikkei.com/article/DGXZQOCC2918J0Z20C26A1000000/"},
        {"type": "media", "year": 2025, "title": "日本アカデミー賞アフターパーティーで唯一の日本酒ブランドとして提供（約500名）",
         "brand": "SAKENOVA", "source": "https://sakeai.co.jp/service/sakenova"},
    ],
}


def for_brewery(slug):
    return AWARDS.get(slug, [])


def all_with_awards():
    """受賞・メディア・海外進出を持つ蔵を集計"""
    awarded_slugs = []
    for slug, items in AWARDS.items():
        if any(it["type"] == "award" for it in items):
            awarded_slugs.append(slug)
    return awarded_slugs


# ── WORLD CRAFT SAKE AWARD 2026（公式 https://event.stables.jp/worldcraftsakeaward2026/ ・2026-12-10確認）──
# 決勝6銘柄すべて（saketto 未収録の蔵も含む）。slug が None の蔵は saketto 未収録。
WCSA_2026_SOURCE = "https://event.stables.jp/worldcraftsakeaward2026/"
WCSA_2026 = [
    # (賞, 部門, 銘柄, 蔵, 所在地, slug)
    ("総合グランプリ・プレミアム部門優勝", "プレミアム", "ASIAN WISDOM SAKE", "稲とアガベ", "秋田県男鹿市", "ine-to-agave"),
    ("サケ部門優勝", "サケ", "磊眞 -RAIZIN- 和紅茶スパークリング", "秋保ハートロックサケ", "宮城県仙台市", "akiu-heartrock"),
    ("どぶろく部門優勝・Makuake賞", "どぶろく", "ぷくぷくホップ VaVaVa -DDH Doburoku-", "ぷくぷく醸造", "福島県南相馬市", "pukupuku"),
    ("決勝進出", "サケ", "Pulcino（プルチーノ）あまおうのおさけ", "LIBROM", "福岡県福岡市", "librom"),
    ("決勝進出", "どぶろく", "やまのかみさん 園田のクレオパトラ", "ハッピー太郎醸造所", "滋賀県長浜市", "happy-taro"),
    ("決勝進出", "プレミアム", "SAMHAE", "OMONA YANGJO", "島根県雲南市", None),
]


def icc_event_key(it):
    """ICC の大会を新しい順に並べるキー。FUKUOKA（2〜3月）→ KYOTO（9月）の順に開かれる"""
    ev = it.get("event") or ""
    return (it.get("year") or 0, 1 if "KYOTO" in ev else 0)


def icc_match_label(title):
    """ICC の brand に添える言葉（brand は順位を決めた試合で出した酒）"""
    if "第3位" in title:
        return "3位決定戦で出した酒"
    if "準優勝" in title or "優勝" in title:
        return "決勝で出した酒"
    if "準決勝" in title:
        return "準決勝で出した酒"
    if "決勝トーナメント" in title:
        return "準々決勝で出した酒"
    return "出した酒"
