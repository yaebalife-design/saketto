# -*- coding: utf-8 -*-
"""全銘柄の一覧ページ（/brand/ ＝ brand/index.html）を生成する。

- 収録している銘柄を1ページに全部並べる（別名の行は is_alias で除く。件数は計算値）
- 並べ替え・絞り込みは JS。JS が動かなくても蔵ごとに全件が見える
- 度数・容量・価格の決め方は銘柄ページ（gen_brand_pages_v2）と同じ「詳細データ優先、無ければ基本データ」。
  ここだけ別の決め方をすると、一覧と銘柄ページで数字が食い違う

実行: cd ツール/saketto_repo && python tools/gen_brand_index.py
"""
import html as _html
import re
import sys
import unicodedata

from gen_axes_pages import (BRAND_DETAILS, GENRES, INGREDIENT_CATEGORIES, REPO_ROOT,
                            brands_in_genre, categorize_ingredient, crumbs, footer,
                            hero, is_doburoku, masthead, page_head)
from bottle_images import thumb_tag
from breweries_brands import BRANDS, is_alias
from breweries_master import BREWERIES, REGIONS

# 1本の値段ではなく、詰め合わせの値段が入っている銘柄
SET_PRICE = {("nomu", 1)}

NONE = '<span class="brow__none">—</span>'


def esc(s):
    return _html.escape(str(s), quote=True)


def norm(s):
    """検索用の正規化。JS 側の norm() と同じ規則にすること（NFKC → 小文字 → カタカナをひらがなに）。"""
    s = unicodedata.normalize("NFKC", str(s)).lower()
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)


def pref_words(pref):
    """「東京都」のままだと「京都」で東京の蔵が出る。JS 側は「東京都」を「東京」に読み替える。"""
    return "東京" if pref == "東京都" else pref


def pick(detail, base, key):
    v = detail.get(key)
    return v if v not in (None, "") else base.get(key)


def abv_key(v):
    """並べ替え用の数値。「10〜12」のような幅は真ん中の値で並べる。"""
    if v in (None, ""):
        return ""
    n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(v))]
    return f"{sum(n) / len(n):g}" if n else ""


def collect():
    """[(蔵, [銘柄の行データ, ...]), ...]。蔵の並びは breweries_master の順（蔵ハブと同じ）。"""
    out = []
    for b in BREWERIES:
        slug = b["slug"]
        details = BRAND_DETAILS.get(slug, [])
        genre_of = {}
        for key, label, *_ in GENRES:
            for _name, path in brands_in_genre(b, key):
                genre_of.setdefault(path, []).append(label)
        rows = []
        for i, br in enumerate(BRANDS.get(slug, [])):
            if is_alias(slug, i):
                continue
            d = details[i] if i < len(details) else {}
            subs = [s for s in (br.get("sub_ingredients") or []) if s]
            rows.append({
                "slug": slug, "idx": i, "name": br["name"], "subs": subs,
                "cats": sorted({c for c in map(categorize_ingredient, subs) if c}),
                "genres": genre_of.get(f"../brand/{slug}-{i}.html", []),
                "abv": pick(d, br, "abv"), "vol": pick(d, br, "volume_ml"),
                "price": pick(d, br, "price"), "dobu": is_doburoku(slug, i, br),
            })
        if rows:
            out.append((b, rows))
    return out


def render_row(b, r):
    abv = f'{r["abv"]}%' if r["abv"] not in (None, "") else NONE
    vol = f'{int(r["vol"])}ml' if r["vol"] not in (None, "") else NONE
    price = f'¥{int(r["price"]):,}' if r["price"] not in (None, "") else NONE
    if (r["slug"], r["idx"]) in SET_PRICE:
        price += '<span class="brow__set">セット</span>'
    subs = "・".join(r["subs"][:3]) + ("ほか" if len(r["subs"]) > 3 else "")
    q = norm(" ".join([r["name"], b["name"], b.get("name_kana", ""), pref_words(b["prefecture"]), b["region"],
                       *r["subs"], *r["genres"], "どぶろく" if r["dobu"] else ""]))
    return f"""
      <a class="brow" href="../brand/{r['slug']}-{r['idx']}.html" data-c="{' '.join(r['cats'])}" data-r="{esc(b['region'])}" data-a="{abv_key(r['abv'])}" data-p="{int(r['price']) if r['price'] not in (None, '') else ''}" data-q="{esc(q)}">
        {thumb_tag(r['slug'], r['idx'])}
        <span class="brow__main"><span class="brow__name">{esc(r['name'])}</span><span class="brow__kura">{esc(b['name'])}（{b['prefecture']}）</span></span>
        <span class="brow__sub">{esc(subs) if subs else NONE}</span>
        <span class="brow__num"><span class="brow__k">度数</span>{abv}</span>
        <span class="brow__num"><span class="brow__k">容量</span>{vol}</span>
        <span class="brow__num"><span class="brow__k">参考価格</span>{price}</span>
      </a>"""


CSS = """<style>
/* .brow は display:grid を持つので、これが無いと hidden を付けても消えない */
[hidden] { display:none !important; }

.bctl { max-width:1100px; margin:0 auto 1.4rem; padding:0 2rem; display:grid; gap:1.1rem; }
.bctl__label { display:block; font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:500;
  font-size:.82rem; color:var(--ink-mute); letter-spacing:.04em; margin-bottom:.4rem; }
.bctl__row { display:grid; grid-template-columns:1fr; gap:1.1rem; }
@media (min-width:760px) { .bctl__row { grid-template-columns:2fr 1fr 1fr; } }
.bctl input, .bctl select {
  width:100%; min-height:44px; padding:.5rem .8rem; font-size:16px; /* iOSの自動ズーム回避 */
  font-family:'Zen Kaku Gothic Antique',sans-serif; color:var(--ink);
  background:var(--paper); border:1px solid var(--line); border-radius:0; }
.bctl input { -webkit-appearance:none; appearance:none; }
.bctl input:focus, .bctl select:focus { outline:2px solid var(--accent); outline-offset:2px; }
.bchips { display:flex; flex-wrap:wrap; gap:.5rem; }
.bchip { display:inline-flex; align-items:center; gap:.4rem; min-height:44px; padding:.45rem .9rem;
  border:1px solid var(--line); background:var(--paper); color:var(--ink-soft); cursor:pointer;
  font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.85rem;
  transition:background .25s, border-color .25s, color .25s; }
.bchip:hover { border-color:var(--accent); color:var(--accent); }
.bchip[aria-pressed="true"] { background:var(--accent); border-color:var(--accent); color:var(--paper); }
.bchip__n { font-size:.78rem; opacity:.85; }
.bresult { display:flex; flex-wrap:wrap; align-items:center; gap:.4rem 1.2rem; min-height:44px;
  font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.92rem; color:var(--ink); }
.breset { min-height:44px; padding:.45rem .9rem; border:1px solid var(--line); background:var(--paper);
  color:var(--accent); cursor:pointer; font:inherit; font-size:.85rem; transition:border-color .25s; }
.breset:hover { border-color:var(--accent); }

.bwrap { max-width:1100px; margin:0 auto; padding:0 2rem 4rem; }
.bnote { font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.82rem; line-height:1.9;
  color:var(--ink-mute); margin:0 0 1.2rem; }
.blist { border:1px solid var(--line); }
.blist > * { border-bottom:1px solid var(--line); }
.blist > *:last-child { border-bottom:none; }
.bkura { display:flex; flex-wrap:wrap; align-items:baseline; gap:.2rem .9rem;
  background:var(--bg-alt); padding:1rem 1.25rem .8rem; }
.bkura__name { font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.2rem; line-height:1.5; }
.bkura__name a { color:var(--ink); text-decoration:none; }
.bkura__name a:hover { color:var(--accent); }
.bkura__meta { font-size:.85rem; color:var(--ink-soft); }

.brow { display:grid; grid-template-columns:40px repeat(3,minmax(0,1fr)); gap:.35rem .9rem;
  padding:1rem 1.25rem; color:var(--ink); text-decoration:none; background:var(--bg); transition:background .3s;
  align-items:center; }
.brow:hover { background:var(--paper); }
.brow:focus-visible { outline-offset:-2px; }
.brow .entry__thumb { grid-row:1 / span 3; }
.brow__main { grid-column:2 / -1; min-width:0; }
.brow__name { display:block; font-family:'Shippori Mincho',serif; font-weight:700; font-size:1.05rem;
  line-height:1.5; overflow-wrap:anywhere; }
.brow__kura { display:block; font-size:.84rem; color:var(--ink-soft); }
.brow__sub { grid-column:2 / -1; font-size:.84rem; line-height:1.6; color:var(--ink-soft); }
.brow__num { font-family:'Zen Kaku Gothic Antique',sans-serif; font-weight:500; font-size:.92rem;
  font-variant-numeric:tabular-nums; white-space:nowrap; }
.brow__k { display:block; font-weight:400; font-size:.72rem; color:var(--ink-mute); }
.brow__none { color:var(--ink-mute); font-weight:400; }
.brow__set { display:block; font-weight:400; font-size:.72rem; color:var(--ink-mute); }
.bhead { display:none; }
@media (min-width:860px) {
  .brow, .bhead { grid-template-columns:40px minmax(0,2.3fr) minmax(0,1.6fr) 5rem 5rem 6rem; gap:1.2rem; }
  .brow .entry__thumb { grid-row:auto; }
  .brow__main, .brow__sub { grid-column:auto; }
  .brow__num { text-align:right; font-size:.98rem; }
  .brow__k { display:none; }
  .bhead { display:grid; padding:.7rem 1.25rem; background:var(--bg);
    font-family:'Zen Kaku Gothic Antique',sans-serif; font-size:.8rem; color:var(--ink-mute); }
  .bhead span:nth-child(n+4) { text-align:right; }
}
.bempty { padding:2.5rem 1.25rem; text-align:center; color:var(--ink-soft); }
@media (max-width:640px) {
  .bctl, .bwrap { padding-left:1.25rem; padding-right:1.25rem; }
  .brow, .bkura { padding-left:1rem; padding-right:1rem; }
}
</style>"""


JS = """<script>
(function () {
  var ctl = document.getElementById('bctl'), list = document.getElementById('blist');
  if (!ctl || !list) return;
  var $ = function (id) { return document.getElementById(id); };
  var q = $('bq'), reg = $('breg'), sort = $('bsort'), count = $('bcount'), reset = $('breset'), empty = $('bempty');
  var chips = [].slice.call(ctl.querySelectorAll('.bchip'));
  var original = [].slice.call(list.querySelectorAll('.bkura, .brow'));
  var rows = original.filter(function (e) { return e.classList.contains('brow'); });
  var cat = '', lastSort = 'kura';
  ctl.hidden = false;

  // Python 側の norm() と同じ規則
  function norm(s) {
    return (s.normalize ? s.normalize('NFKC') : s).toLowerCase()
      .replace(/[\\u30a1-\\u30f6]/g, function (c) { return String.fromCharCode(c.charCodeAt(0) - 0x60); });
  }

  function reorder(key) {
    if (key === lastSort) return;
    lastSort = key;
    var seq = original;
    if (key !== 'kura') {
      var attr = key.charAt(0) === 'a' ? 'data-a' : 'data-p', dir = key.slice(-1) === 'd' ? -1 : 1;
      seq = rows.map(function (e, i) { return { e: e, i: i, v: e.getAttribute(attr) }; })
        .sort(function (x, y) {
          if (x.v === '' || y.v === '') return (x.v === '') - (y.v === '') || x.i - y.i; // 値の無い銘柄は常に最後
          return (x.v - y.v) * dir || x.i - y.i;
        }).map(function (o) { return o.e; });
    }
    var f = document.createDocumentFragment();
    seq.forEach(function (e) { f.appendChild(e); });
    list.appendChild(f);
  }

  function apply(save) {
    var words = norm(q.value).split(/\\s+/).filter(Boolean).map(function (w) { return w === '東京都' ? '東京' : w; }), r = reg.value, key = sort.value, n = 0;
    reorder(key);
    rows.forEach(function (e) {
      var ok = (!cat || (' ' + e.getAttribute('data-c') + ' ').indexOf(' ' + cat + ' ') >= 0)
        && (!r || e.getAttribute('data-r') === r)
        && words.every(function (w) { return e.getAttribute('data-q').indexOf(w) >= 0; });
      e.hidden = !ok;
      if (ok) n++;
    });
    // 蔵の見出しは蔵ごとの並びのときだけ。中身が全部消えた蔵は見出しも畳む
    var head = null, m = 0;
    original.forEach(function (e) {
      if (e.classList.contains('bkura')) { head = e; m = 0; e.hidden = true; }
      else if (!e.hidden && key === 'kura') { head.hidden = false; head.querySelector('.bkura__n').textContent = ++m; }
    });
    chips.forEach(function (c) { c.setAttribute('aria-pressed', c.getAttribute('data-cat') === cat ? 'true' : 'false'); });
    var on = !!(cat || r || words.length);
    count.textContent = on ? rows.length + '銘柄のうち ' + n + '銘柄' : '全' + n + '銘柄';
    reset.hidden = !on && key === 'kura';
    empty.hidden = n > 0;
    if (save) {
      var p = [];
      if (cat) p.push('cat=' + cat);
      if (r) p.push('region=' + encodeURIComponent(r));
      if (q.value.trim()) p.push('q=' + encodeURIComponent(q.value.trim()));
      if (key !== 'kura') p.push('sort=' + key);
      history.replaceState(null, '', p.length ? '#' + p.join('&') : location.pathname + location.search);
    }
  }

  // 絞り込みの状態は # に残す（銘柄ページから戻ったとき・URLを送ったときに同じ表示になる）
  function load() {
    var p = {};
    location.hash.slice(1).split('&').forEach(function (kv) {
      var i = kv.indexOf('=');
      if (i > 0) { try { p[kv.slice(0, i)] = decodeURIComponent(kv.slice(i + 1)); } catch (e) {} }
    });
    cat = chips.some(function (c) { return c.getAttribute('data-cat') === p.cat; }) ? p.cat : '';
    q.value = p.q || '';
    reg.value = p.region || ''; if (reg.selectedIndex < 0) reg.value = '';
    sort.value = p.sort || 'kura'; if (sort.selectedIndex < 0) sort.value = 'kura';
    apply(false);
  }

  chips.forEach(function (c) {
    c.addEventListener('click', function () { cat = c.getAttribute('data-cat'); apply(true); });
  });
  q.addEventListener('input', function () { apply(true); });
  reg.addEventListener('change', function () { apply(true); });
  sort.addEventListener('change', function () { apply(true); });
  reset.addEventListener('click', function () {
    cat = ''; q.value = ''; reg.value = ''; sort.value = 'kura'; apply(true); q.focus();
  });
  window.addEventListener('hashchange', load);
  window.addEventListener('pageshow', load); // ブラウザが入力欄だけ復元して、表示とずれるのを防ぐ
  load();
})();
</script>"""


def main():
    groups = collect()
    rows = [r for _, rs in groups for r in rs]
    total = len(rows)
    title = f"クラフトサケの銘柄一覧｜収録{total}銘柄を度数・価格・蔵で比較"
    desc = (f"saketto に収録しているクラフトサケの蔵の酒、{total}銘柄の一覧。{len(groups)}蔵の銘柄を1ページに並べ、"
            "度数・参考価格での並べ替え、副原料・地域での絞り込みができます。")

    regions = [r for r in REGIONS if any(b["region"] == r for b, _ in groups)]
    chips = f'<button type="button" class="bchip" data-cat="" aria-pressed="true">すべて<span class="bchip__n">{total}</span></button>'
    for key, jp, *_ in INGREDIENT_CATEGORIES:
        n = sum(1 for r in rows if key in r["cats"])
        chips += (f'<button type="button" class="bchip" data-cat="{key}" aria-pressed="false">'
                  f'{jp}<span class="bchip__n">{n}</span></button>')
    opts = "".join(f'<option value="{r}">{r}</option>' for r in regions)

    page = page_head(title, desc, "/brand/").replace("</head>", CSS + "\n</head>", 1)
    page += masthead("ALL BRANDS")
    page += crumbs("銘柄一覧")
    page += hero(
        "— ALL BRANDS",
        'クラフトサケの、<span class="accent">銘柄一覧</span>。',
        f"収録している{total}銘柄を、1ページに全部並べました。度数や参考価格で並べ替えたり、副原料や地域で絞り込んだりして、次の一本を探せます。",
        divider=False)
    page += f"""
  <div class="bctl" id="bctl" hidden>
    <div class="bctl__row">
      <div><label class="bctl__label" for="bq">銘柄・蔵・副原料の名前で絞り込む</label><input id="bq" type="search" autocomplete="off" placeholder="例: どぶろく、りんご、秋田"></div>
      <div><label class="bctl__label" for="breg">地域</label><select id="breg"><option value="">すべての地域</option>{opts}</select></div>
      <div><label class="bctl__label" for="bsort">並べ替え</label><select id="bsort"><option value="kura">蔵ごと</option><option value="abv-a">度数の低い順</option><option value="abv-d">度数の高い順</option><option value="price-a">参考価格の安い順</option><option value="price-d">参考価格の高い順</option></select></div>
    </div>
    <div role="group" aria-labelledby="bcatlabel"><span class="bctl__label" id="bcatlabel">副原料</span><div class="bchips">{chips}</div></div>
    <div class="bresult"><span id="bcount" role="status">全{total}銘柄</span><button type="button" class="breset" id="breset" hidden>条件をすべて外す</button></div>
  </div>
  <div class="bwrap">
    <p class="bnote">度数・価格は2026年5月〜12月に確認した値で、発売時や以前の仕込みの価格も含みます。いまの価格と在庫は、蔵や販売店のページで確かめてください。販売を終えた銘柄のほか、蔵が造る清酒やノンアルコールの甘酒も一部入っています。「—」は、公式に表示がないか、ひとつの値に決められない項目です。ボトルの画像は、商品写真をもとに作り直したイメージです（線画は画像の無い銘柄）。</p>
    <div class="blist" id="blist">
      <div class="bhead" aria-hidden="true"><span></span><span>銘柄・蔵</span><span>副原料</span><span>度数</span><span>容量</span><span>参考価格</span></div>"""
    for b, rs in groups:
        page += f"""
      <div class="bkura"><h2 class="bkura__name"><a href="../brewery/{b['slug']}.html">{esc(b['name'])}</a></h2><span class="bkura__meta">{b['prefecture']}・<span class="bkura__n">{len(rs)}</span>銘柄</span></div>"""
        page += "".join(render_row(b, r) for r in rs)
    page += f"""
    </div>
    <p class="bempty" id="bempty" hidden>条件に合う銘柄がありません。言葉を短くするか、条件を外してみてください。</p>
  </div>
{JS}
"""
    page += footer()
    out = REPO_ROOT / "brand" / "index.html"
    out.write_text(page, encoding="utf-8")
    print(f"  brand/index.html  ({total}銘柄 / {len(groups)}蔵 / {out.stat().st_size // 1024}KB)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
