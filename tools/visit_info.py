# -*- coding: utf-8 -*-
"""醸造所を訪ねる人のための情報（飲める・買える・見学できる）。

蔵ページの「VISIT／訪ねる」と、読みもの「クラフトサケが飲める醸造所」がここを読む。
🔴 嘘ゼロ：各蔵の公式サイト・公式ショップ・公式リリースに書いてあることだけ。
   報道を使うときは媒体名を本文に書く。営業時間・料金・メニューは変わりやすいので載せない（公式で確認と書く）。
   確認できないものは None（ページには出さない）。「案内が無い」と「できない」を書き分ける。
   2026-10-28 に別Agent 2体で全文を出典と突き合わせ、指摘30点を反映済み。
キー: drink（飲める）/ buy（買える）/ tour（見学・体験）/
      tour_kind（"event"＝イベントのときだけ／"glass"＝見学の案内は無いがガラス越しなどに見られる／"plan"＝提供予定で日程の案内なし）/
      address / access / caution / sources / official（公式サイトの代わりにリンクする先。None でリンクしない）
"""

CHECKED = "2026-10-28"

VISIT = {
    # ── 東北 ──
    "ine-to-agave": {
        "drink": "醸造所とは別の、直営のラーメン店「RAMEN おがや」（男鹿市内）で、ラーメン専用の「稲とアガベ」とのペアリングを出している。",
        "buy": None,
        "tour": "男鹿で創業祭（2025年11月の4周年「OṃOn」）などのイベントを開いてきた。定期的な見学の案内はない。",
        "tour_kind": "event",
        "address": "秋田県男鹿市船川港船川新浜町1-21",
        "access": None,
        "caution": "醸造所は旧駅舎を改装した建物。併設の「土と風」は、公式サイト内でカフェ営業・完全予約制のレストランと書き方が分かれている。イベントの告知は公式のnote・SNS。",
        "sources": ["https://www.inetoagave.com/", "https://www.inetoagave.com/pages/restaurant/",
                    "https://www.inetoagave.com/pages/terroir/", "https://note.com/inetoagave/",
                    "https://voix.jp/biz/?p=155487"],
    },
    "haccoba": {
        "drink": "醸造所とパブが一体の「haccoba 小高醸造所 &KITCHEN」のブリューパブで、酒蔵を眺めながら酒と料理を楽しめる。東京の「haccoba 内神田醸造所」（愛称 haccoba {kankan}）にもスタンディングバーがあり、火曜から金曜の夜に開いている。",
        "buy": "同じ建物のショップで酒とグッズを販売。小高駅舎内の「haccoba 小高駅舎醸造所&PUBLIC MARKET」も公式の販売先として案内されている。東京の「haccoba 内神田醸造所」（千代田区内神田1-1-16 大手町ゲートビルディング2階）にもボトルショップがある。",
        "tour": None,
        "address": "福島県南相馬市小高区田町2-50-6",
        "access": "JR常磐線 小高駅から徒歩7分",
        "caution": "飲食のブリューパブは金・土・日の夜のみの営業で予約制（公式のフォームかメール）、8席。ショップはブリューパブとは別の時間帯で営業している。",
        "sources": ["https://haccoba.com/pages/brew-pub",
                    "https://haccoba.com/pages/%E7%89%B9%E5%AE%9A%E5%95%86%E5%8F%96%E5%BC%95%E6%B3%95%E3%81%AB%E5%9F%BA%E3%81%A5%E3%81%8F%E8%A1%A8%E8%A8%98",
                    "https://note.com/haccoba/n/n48a9ad45d07f", "https://note.com/haccoba/n/n58df05e48707"],
    },
    "pukupuku": {
        "drink": "酒蔵に併設した角打ちで飲める（公式noteの取扱店一覧）。",
        "buy": "酒蔵併設の角打ちでボトルを扱っている。自社のオンラインストアは置いていない。",
        "tour": None,
        "address": None,
        "access": None,
        "caution": "2024年秋に古民家を改装して開いた蔵。番地と営業の案内は公式に無いので、訪ねる前に公式SNSを見ておきたい。",
        "sources": ["https://note.com/pukupukubrewing/n/n052867015a09"],
    },
    "heiroku": {
        "drink": "醸造所のある古民家「日詰平井邸」のカフェ「喫茶喫酒」で、グラス単位の有料試飲（角打ち）ができる。",
        "buy": "日詰平井邸でボトルを買える。醸造所限定の酒もある。",
        "tour": "醸造家が案内する有料の酒蔵見学（約60分・試飲付き）。要予約。",
        "address": "岩手県紫波郡紫波町日詰字郡山駅246番地",
        "access": "JR紫波中央駅から徒歩15分",
        "caution": "日詰平井邸は国の重要文化財。見学ツアー以外では、醸造所の付近には入れない（公式）。見学の前日から納豆・漬物・ヨーグルトなどの発酵食品を控えるよう案内がある。",
        "sources": ["https://www.hiraroku.com/access", "https://www.hiraroku.com/sakagurakengaku", "https://www.hiraroku.com/stay"],
    },
    "fermenteria": {
        "drink": "店頭で無料試飲ができ、造りたての生のクラフトサケ「サケベイビー」を店頭限定でカップ提供している（持ち帰り可）。",
        "buy": "火入れで日持ちするボトル商品や、ノンアルコールの麹ドリンクを販売。品ぞろえは時期で変わる。",
        "tour_kind": "glass",
        "tour": "見学ツアーの案内はないが、店頭からガラス越しに、透明タンクで発酵する様子が見える。8Lから頼めるオリジナルの酒造りプランもある（事前相談）。",
        "address": "宮城県仙台市青葉区中央1-1-1 仙台駅1階 tekute dining",
        "access": "JR仙台駅の西口側1階「tekute dining」内",
        "caution": "店頭限定の新作は入れ替わりが早い。",
        "sources": ["https://fermenteria.co/pages/visit", "https://fermenteria.co/pages/original_sake_making"],
    },
    "mingura": {
        "checked": "2026-12-10",
        "drink": "公式note（2026年9月25日）に「お酒を飲む場所？ もちろん、それもあります。」とある。飲み方や時間の詳しい案内は無い。",
        "buy": "醸造所で直接買える（公式note）。大船渡の「魚の駅」と公式オンラインショップでも売っている。",
        "tour_kind": "plan",
        "tour": "公式サイトでは、陶芸体験のように自分のお酒をつくる「素人醸造体験」の提供を掲げている。日程・申し込み方法の案内はまだ無い。",
        "address": "岩手県大船渡市猪川町字久名畑4-6",
        "access": None,
        "caution": "公式noteに基本の営業時間と「不定休」の案内がある（配達などで不在の時間帯もある）。公式サイトには交通案内が無いので、訪ねる前に問い合わせておきたい。",
        "sources": ["https://mingura-sake.com/", "https://note.com/minnano_sakagura/n/n49e7cb106df7",
                    "https://note.com/minnano_sakagura/n/n6e623fd472ca"],
    },
    # ── 関東・新潟 ──
    "tsuchiura": {
        "drink": None,
        "checked": "2026-12-29",
        "buy": "醸造所（日下部ビル1階）で直売している。新作は佐藤酒店の3店舗（沢辺本店・イオンモール土浦店・プレイアトレ土浦店）と公式オンラインショップでも売っている（オンラインショップは2026年12月29日の時点で開けなかった）。",
        "tour": "醸造工程の見学から試飲までの60〜90分のプログラム。要予約（開業時の発表。予約ページは2026年12月10日に開けず、受付状況は未確認）。",
        "address": "茨城県土浦市桜町1丁目6-16 日下部ビル1F",
        "access": "JR土浦駅西口から徒歩2分",
        "caution": "営業時間は予告なく変わる場合がある（公式）。",
        "sources": ["https://www.sake-ibaraki.com/access/", "https://prtimes.jp/main/html/rd/p/000000001.000182850.html",
                    "https://www.sake-ibaraki.com/2026/07/10/茨城を旅する-発酵シリーズ-第２弾-ツチブルほっぷ-４種発売のお知らせ-予約受付開始/"],
    },
    "yamane": {
        "drink": None,
        "buy": "赤沢醸造所に直売店がある。不定期営業で、営業日は公式サイトとXで告知。公式は、飯能市内の株式会社OHでの購入も案内している。",
        "tour": "「やまね酒造り学校」として、蔵見学・仕込み体験などを案内している（メールで予約）。",
        "address": "埼玉県飯能市赤沢223",
        "access": "飯能駅北口の国際興業バスで約30分「茶内」下車すぐ",
        "caution": "酒造りの状況によって、体験の予約を受けられないことがある。20歳未満は参加できず、中学生以下と妊娠中の人は入場できない。前日と当日は、納豆・柑橘系・キムチなどを控えるよう案内がある。案内ページは2022年掲載のものなので、最新の受付状況は公式で見ておきたい。",
        "sources": ["https://yamaneshuzo.jp/",
                    "https://yamaneshuzo.jp/find/%e3%81%a9%e3%81%b6%e3%82%8d%e3%81%8f%e9%86%b8%e9%80%a0%e6%89%80/",
                    "https://yamaneshuzo.jp/2022/10/30/%e3%82%84%e3%81%be%e3%81%ad%e9%85%92%e9%80%a0%e3%82%8a%e5%ad%a6%e6%a0%a1/"],
    },
    "lagoon": {
        "drink": "酒蔵に併設した「LAGOON BREWERY Shop & Cafe」で、自社醸造のSAKEのテイスティングができる（しっかりした食事の提供はない）。",
        "buy": "併設のShopで、自社醸造のSAKEやオリジナルグッズを買える。",
        "tour": "Shop & Cafe の窓から発酵室を見るのは予約不要。蔵の中に入る見学（テイスティング付き・約1時間）は、メールで約1週間前までに相談する予約制。",
        "address": "新潟県新潟市北区前新田乙576-1",
        "access": "ビュー福島潟のとなり",
        "caution": "SAKE造りの都合で営業が急に変わることがある。内部見学の当日は、来る前に発酵食品や柑橘類をとらないよう案内がある（歯みがき・シャワー・着替えの後ならよい）。強い香りも控えたい。",
        "sources": ["https://www.lagoon-brewery.com/shop-cafe", "https://www.lagoon-brewery.com/brewery-tour",
                    "https://www.lagoon-brewery.com/company-access"],
    },
    "iyasaka": {
        "checked": "2026-12-10",
        "official": "https://iyasaka-brewery.com/pages/brewery",  # 2026-11-17 公式サイト開設
        "drink": None,
        "buy": "醸造所の直売所で買える（営業日・営業時間は公式Instagramで案内）。公式オンラインストア（2026年11月開設）と、新潟県内外の酒販店でも買える。",
        "tour": "田植え・稲刈り（収穫祭）などのイベントを開いている。2026年9月12日の収穫祭では、希望者向けの蔵見学も予定に組まれていた（申し込み制・代表のnote）。",
        "tour_kind": "event",
        "address": "新潟県柏崎市石曽根1563-1",
        "access": None,
        "caution": "直売所の営業日は公式Instagramで知らせているので、訪ねる前に確かめたい。テイスティングは「準備が整い次第」と報告されていた（CAMPFIREの活動報告・2026年8月）。公式のアクセス案内はGoogleマップのリンクだけ。",
        "sources": ["https://iyasaka-brewery.com/pages/brewery", "https://iyasaka-brewery.com/pages/stockists",
                    "https://camp-fire.jp/projects/829438/activities", "https://note.com/ikko2535/n/n87beff1662c6",
                    "https://prtimes.jp/main/html/rd/p/000000002.000164820.html"],
    },
    # ── 東京 ──
    "konohanano": {
        "drink": "醸造所に併設した店「ALL (W)RIGHT -sake place-」で、自家醸造の酒のほか100種以上の日本酒を、和の肴と楽しめる。",
        "buy": "併設の店で醸造所のどぶろくを常時販売している（売り切れの場合あり）。",
        "tour_kind": "glass",
        "tour": "営業時間内なら、ガラス越しに醸造の様子をいつでも見られる。説明を聞きたいときは事前に問い合わせ（醸造長が不在のこともある）。",
        "address": "東京都台東区浅草4丁目49-14 1F",
        "access": None,
        "caution": None,
        "sources": ["https://konohanano-brewery.com/allwrightsakeplace", "https://konohanano-brewery.com/"],
    },
    "heiwa-kabutocho": {
        "drink": "ブルワリーパブ形式の店で、造り手ができたてのどぶろくを出す。母体・平和酒造の「紀土」なども飲める。",
        "buy": "店内で物販がある（紀土・鶴梅・平和クラフトなど、気に入ったボトルを持ち帰れる）。",
        "tour": None,
        "checked": "2026-12-29",
        "address": "東京都中央区日本橋兜町8番5号 1階 KITOKI",
        "access": "東京メトロ東西線 茅場町駅から徒歩1分（開業前の平和酒造の案内）",
        "caution": "現金は使えず、キャッシュレス決済のみ（公式）。",
        "sources": ["https://www.heiwashuzou.co.jp/experience/heiwa-doburoku-kabutocho/", "https://www.heiwashuzou.co.jp/experience/"],
    },
    "tokyo-station": {
        "checked": "2026-12-10",
        "drink": "醸造所とテイスティングバーを併設した「はせがわ酒店 グランスタ東京店」で、完成から1週間ほどの時期に、生どぶろくを少量出している。",
        "buy": "併設のはせがわ酒店 グランスタ東京店で、瓶詰めの商品を買える。",
        "tour_kind": "glass",
        "tour": "見学ツアーの案内はないが、コンコース側からガラス越しにタンクが見える（広場側の小窓からは甑も見える）。",
        "address": "東京都千代田区丸の内1-9-1 JR東日本東京駅構内B1",
        "access": "JR東京駅の改札内（地下1階）",
        "caution": "改札内の店なので、駅を利用しないときは入場券が要る。",
        "sources": ["https://www.tokyostation-sakebrewery.com/", "https://www.hasegawasaketen.com/shop.html"],
    },
    "ubu": {
        "checked": "2026-12-10",
        "drink": "醸造所に併設したカウンター7席の店で、その場で醸したできたてのどぶろく・クラフトサケを出す。",
        "buy": "店頭で買える（新作は提携酒販店でも販売）。",
        "tour": None,
        "address": "東京都港区新橋2-16-1 ニュー新橋ビル地下1階63号室",
        "access": "JR新橋駅SL広場から徒歩1分",
        "caution": "食事の時間帯は前日23時までの完全予約制。後半のバーの時間帯は予約なしで入れる（公式）。",
        "sources": ["https://shinbashi-sake-ubu.com/", "https://prtimes.jp/main/html/rd/p/000000003.000155748.html"],
    },
    # ── 関西 ──
    "happy-taro": {
        "drink": "醸造所のある「湖のスコーレ」内の店舗に、試飲スペース（HAKKO SALON）がある。",
        "buy": "湖のスコーレ内の店舗で、店でしか買えないクラフトどぶろくも扱っている（公式アクセスページ）。",
        "tour": "醸造所見学は完全予約制（2〜8名・約90分）。1人の場合は2名分の料金で受け付けている。申し込みは公式の問い合わせフォーム。",
        "address": "滋賀県長浜市元浜町13番29号 湖のスコーレ内",
        "access": "JR長浜駅から徒歩7分（専用駐車場なし）",
        "caution": "臨時の営業・休業はSNSで告知される。",
        "sources": ["https://happytaro.jp/access/", "https://happytaro.jp/tour/", "https://happytaro.jp/about/"],
    },
    "heiwa-namba": {
        "drink": "ブルワリーパブ形式の店で、できたてのどぶろくと、母体・平和酒造の「紀土」などを楽しめる。少しずつ味わえる飲み比べセットもある。",
        "buy": "店内に物販コーナーがあり、店内で瓶詰めしたどぶろくや紀土・鶴梅・平和クラフトを買える（飲食より早い時間から開いている）。",
        "tour": None,
        "checked": "2026-12-29",
        "address": "大阪府大阪市中央区難波5-1-5 大阪高島屋地下1階西ゾーン",
        "access": "なんば駅（南海・Osaka Metro）から徒歩4分（開業前の平和酒造の案内）",
        "caution": "大阪高島屋の中の店で、定休日は高島屋に準じる。支払いは現金とキャッシュレス決済の両方が使える（公式）。",
        "sources": ["https://www.heiwashuzou.co.jp/experience/heiwa-doburoku-namba/", "https://www.heiwashuzou.co.jp/experience/"],
    },
    "adachi-noujo": {
        "drink": "@DIME の記事（2025年6月14日）は、醸造所と立ち飲みバーが一体になった「酒蔵Bar」として紹介している。公式サイトには飲食の案内がない。",
        "checked": "2026-12-10",
        "buy": "団地の中の蔵で買える（特定商取引法の表記に販売場として掲載）。月ごとの営業日は公式ブログの営業カレンダーで案内している。大阪高島屋・あべのハルカスなどの取扱店でも買える。",
        "tour": None,
        "address": "大阪府高槻市牧田町7番55-109号",
        "access": None,
        "caution": "公式サイトに飲食・来店の詳しい案内は無い（特定商取引法の表記に、営業時間と定休日の記載はある）。訪ねる前に問い合わせたい。",
        "sources": ["https://shop.adachi-noujo.com/law", "https://shop.adachi-noujo.com/about", "https://dime.jp/genre/1979641/"],
    },
    "hakutsuru-sakecraft": {
        "official": "https://www.hakutsuru.co.jp/community/shiryo/",
        "drink": None,
        "buy": "できた酒は基本的に白鶴酒造資料館で販売している（THE PREMIUM 2026 は公式オンラインショップでも販売）。各回本数限定で、同じ酒質は造らない一期一会の酒。",
        "tour_kind": "glass",
        "tour": "資料館は入館無料の自由見学で、ガラス越しに醸造設備や発酵中の醪が見られる。10名以上の団体はオンライン予約が要る。",
        "address": "兵庫県神戸市東灘区住吉南町4丁目5-5（白鶴酒造資料館内）",
        "access": "阪神住吉駅から徒歩約5分、JR住吉駅から徒歩約15分",
        "caution": "限定本数なので売り切れることがある。資料館の駐車場は、工事のため一部使えない（公式）。",
        "sources": ["https://www.hakutsuru.co.jp/community/shiryo/",
                    "https://www.hakutsuru.co.jp/corporate/news/detail/20240904105912.html",
                    "https://www.hakutsuru.co.jp/corporate/news/detail/news_file/file/20261007N-hakutsuru-sake-craft-no22-wine-grape2.pdf"],
    },
    # ── 九州 ──
    "librom": {
        "drink": "醸造所に併設したパブで、搾りたての酒と、麹や酒粕を使った料理を出す。酒造りの様子を目の前に見ながら飲める。",
        "buy": "公式の「飲めて買えるお店」一覧に、醸造所そのものが載っている。",
        "tour": None,
        "address": "福岡県福岡市中央区高砂一丁目21番27号 ボンフル高砂103",
        "access": "渡辺通駅・薬院駅から徒歩5分",
        "caution": "予約は電話かInstagramのDMで受け付けている（公式）。",
        "sources": ["https://librom.jp/", "https://librom.jp/pages/brewery", "https://librom.jp/pages/store",
                    "https://librom.jp/pages/shop-list"],
    },
    "dejima-hosendo": {
        "drink": "醸造所に隣接したカウンター6席の「でじま芳扇堂 BAR」で、出島で醸したどぶろくを長崎の季節の肴と楽しめる。",
        "buy": "公式の販売店一覧（2023年11月）に、でじま芳扇堂（出島町）が載っている。",
        "tour": None,
        "address": "長崎県長崎市出島町5-24",
        "access": "路面電車「出島」電停から徒歩1分",
        "caution": "席が少ないので予約がすすめられている。時間帯によって紹介制の貸切営業があり、未成年連れ・食事のみの利用はできない。酒造期は短縮営業・臨時休業がある。となりで醸造しているため、強い香水は控えるよう案内がある（公式）。",
        "sources": ["https://djm-hosendo.co.jp/store", "https://djm-hosendo.co.jp/company",
                    "https://djm-hosendo.co.jp/details?wgd=blog-6&wgdo=date-DESC"],
    },
    "amanosato": {
        "drink": None,
        "buy": None,
        "tour": "2025年に初めての蔵開きを開き、2026年11月1日に第2回を開いた（入場無料）。ふだんの見学受付の案内はない。次の催しは公式の催しページで告知される。",
        "tour_kind": "event",
        "address": "福岡県田川郡福智町上野3109-38",
        "access": None,
        "caution": "ふだんの来訪・試飲の案内は公式に無い。蔵開きなどの催しは、公式の催しページで告知される。",
        "sources": ["https://amanosato-sake.com/", "https://amanosato-community.netlify.app/",
                    "https://amanosato-community.netlify.app/event.html?slug=kurafes"],
    },
    # ── 訪ねられる拠点がまだ無い蔵（記事の最後で触れる） ──
    "linne": {
        "official": "https://linne-co.jp/",
        "drink": None, "buy": None,
        "tour": "京都の飲食店などで、要予約のペアリングイベントを開いている。",
        "tour_kind": "event",
        "address": None, "access": None,
        "caution": "ほかの蔵の設備を借りて醸すファントムブリュワリーで、訪ねられる自社の拠点はまだ無い。公式ニュース（2026年9月25日）で、2027年春に京都の清水・五条坂エリアへ自社醸造所とレストランを開く予定と発表している。",
        "sources": ["https://linne-co.jp/about", "https://linne-co.jp/news/4zaD1Si9"],
    },
    "salmon-brewery": {
        "checked": "2026-12-10",
        "drink": None, "tour": None, "address": None, "access": None,
        "buy": "公式ネットショップと、道の駅 多古 あじさい館など千葉・秋田・石川の取扱店で買える。",
        "caution": "自前の酒蔵はまだ無く、近くの酒蔵を借りて醸している（公式「鮭酒造とは」）。訪ねられる施設は今のところ無いが、イベントに出店して試飲販売をしている（最新情報は公式Instagram）。",
        "sources": ["https://salmonbre.official.ec/about", "https://salmonbre.official.ec/p/00005", "https://salmonbre.official.ec/p/00004"],
    },
    "tanjo": {
        "checked": "2026-12-26",
        "drink": None,
        "buy": "営業時間内は、店頭でお酒を買える（公式）。",
        "tour": None,
        "address": "福岡県久留米市中央町38-12",
        "access": "JR久留米駅から徒歩約15分、西鉄久留米駅から徒歩約20分",
        "caution": "営業時間と角打ちの時間は「現在調整中」（公式・2026年12月26日）。不定休で、駐車場は無い。出かける前に公式サイトで確かめたい。",
        "sources": ["https://www.tanjo.jp/p/00001", "https://www.tanjo.jp/p/00004"],
    },
    "kumakogen": {
        "checked": "2026-12-26",
        "drink": None,
        "buy": None,
        "tour": None,
        "address": "愛媛県上浮穴郡久万高原町露峰甲2563",
        "access": None,
        "caution": "公式ショップの営業時間は10:00〜18:00（不定休）。見学や店頭販売の案内は、公式には見当たらないので、買うなら公式オンラインショップが確実。",
        "sources": ["https://www.sakefrontier.jp/", "https://sakefrontier.base.shop/law"],
    },
    "nikkoniko-taiyo": {
        "checked": "2026-12-26",
        "drink": None,
        "buy": None,
        "tour": None,
        "address": "大阪府岸和田市下松町2丁目16-24",
        "access": "JR阪和線 下松駅の西側出口から徒歩8分。駐車場2台",
        "caution": "営業は平日で、土日祝は休み（公式）。見学や店頭販売の案内は、公式には見当たらない。",
        "sources": ["https://nnts.jp/pages/corp", "https://nnts.jp/pages/profile"],
    },
    "kofune": {
        "checked": "2026-12-26",
        "drink": "醸造所に併設した立ち呑みのパブで、タップから注ぐできたてのSAKEを飲める。ガラス越しに麹造りや仕込みの様子が見える。",
        "buy": None,
        "tour_kind": "glass",
        "tour": "見学ツアーの案内はないが、パブからガラス越しに酒造りが見える。",
        "address": "大阪府大阪市北区大淀中1-7-19",
        "access": None,
        "caution": "営業時間・定休日・イベントは公式Instagramで案内している（開業時の公式リリース）。",
        "sources": ["https://prtimes.jp/main/html/rd/p/000000001.000169351.html", "https://saketen.62the.one/collections/kofune"],
    },
    "hermitage-valley": {
        "checked": "2026-12-26",
        "drink": "併設の「Bar IRORI」（金曜・土曜に営業）で、一般には売っていない生どぶろくを飲める。",
        "buy": None,
        "tour": "酒蔵見学ができる（要予約）。",
        "address": "徳島県勝浦郡上勝町大字福原字庵ノ谷27",
        "access": None,
        "caution": "見学は予約制。Bar の営業日は変わることがあるので、公式で確かめてから出かけたい。",
        "sources": ["https://kaitakudan.base.shop/about", "https://kaitakudan.base.shop/law"],
    },
    "sakata-hakko": {
        "checked": "2026-12-26",
        "drink": None,
        "buy": None,
        "tour": None,
        "address": "山形県飽海郡遊佐町藤崎茂り松2-1174（遊佐醸造所）",
        "access": None,
        "caution": "公式は、全国の取扱店での購入を案内している。見学や直売の案内は見当たらない。",
        "sources": ["https://sakatahakko.com/dealers", "https://sakatahakko.com/company"],
    },
    "akiu-heartrock": {
        "checked": "2026-12-27",
        "drink": None, "tour": None, "address": None, "access": None,
        "buy": "公式サイトの取扱店一覧にある酒販店などで買える。仙台駅の「むとう屋 仙台駅店」や、仙台市太白区の「秋保ヴィレッジ アグリエの森」も載っている。",
        "caution": "自社の醸造所はまだなく、浅勘酒造店（宮城県大崎市）の場所を借りて醸している。訪ねられる自社の拠点は、今のところ案内されていない。",
        "sources": ["https://heartrock-sake.co.jp/storelist", "https://heartrock-sake.co.jp/"],
    },
}

# 来訪の案内が公式に見つからなかった蔵（2026-10-28 の調査。記事で名前だけ挙げる）
NO_INFO = ["nondo", "sakenova", "nomu", "cultiva", "hajimari", "kumakogen", "nikkoniko-taiyo", "sakata-hakko"]

# 記事での地域のまとまり（並び順もこの順）
REGIONS_VISIT = [
    ("tokyo", "東京", "TOKYO", ["konohanano", "heiwa-kabutocho", "tokyo-station", "ubu"]),
    ("kansai", "関西", "KANSAI", ["heiwa-namba", "adachi-noujo", "hakutsuru-sakecraft", "happy-taro", "kofune"]),
    ("tohoku", "東北", "TOHOKU", ["haccoba", "pukupuku", "heiroku", "mingura", "fermenteria", "ine-to-agave"]),
    ("kanto", "関東・新潟", "KANTO / NIIGATA", ["tsuchiura", "yamane", "lagoon", "iyasaka"]),
    ("kyushu", "九州", "KYUSHU", ["librom", "dejima-hosendo", "amanosato", "tanjo"]),
    ("shikoku", "四国", "SHIKOKU", ["hermitage-valley"]),
]


def get(slug):
    return VISIT.get(slug)


def can_drink(slug):
    v = VISIT.get(slug) or {}
    return bool(v.get("drink"))


def anchor(slug):
    """記事「クラフトサケが飲める醸造所」の中で、その蔵が載っている節へのアンカー。"""
    for k, _ja, _en, slugs in REGIONS_VISIT:
        if slug in slugs:
            return f"#v-{k}"
    return "#v-notyet" if slug in VISIT else ""
