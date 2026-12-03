"""Generate the static Japanese guide and AI entry point from the public JSON."""

import argparse
from collections import Counter
from html import escape as h
import json
from pathlib import Path
import shutil

from import_sessions import JST
from site_data import (
    CATEGORIES, DATA, DELIVERY, FILES, LEVELS, NOTE_SECTIONS, NOTE_STATES, RECORDING_BASIS, ROOT,
    SESSION_TYPES, STAGES, TOPICS, azure_status, iso_date, load, load_recording_sources,
    load_references, load_session_speakers, load_speaker_editorial, load_update_editorial, utc,
)

WEB = ROOT / "web"
PUBLIC_URL = "https://usagiandkamex.github.io/ignite-2026-info/"
PAGES = {
    "index.html": "イベント概要",
    "sessions.html": "セッション",
    "updates.html": "製品発表",
}
UPDATE_SOURCES = {"book": "Book of News", "azure": "Azure Updates"}
CONFLICT_STAGE = "conflict"
UPDATE_STAGES = {**STAGES, CONFLICT_STAGE: "出典の提供状況が不一致"}


def link(url, label):
    return f'<a href="{h(url)}">{h(label)}</a>'


ICONS = {
    "search": '<circle cx="10.5" cy="10.5" r="5.75"/><path d="m15 15 4 4"/>',
    "arrow": '<path d="M4 12h15m-6-6 6 6-6 6"/>',
    "back": '<path d="M20 12H5m6 6-6-6 6-6"/>',
    "calendar": '<rect x="4" y="6" width="16" height="14" rx="2"/><path d="M8 4v4m8-4v4M4 11h16"/>',
    "location": '<path d="M12 21c-3-4-6.5-7.2-6.5-11a6.5 6.5 0 1 1 13 0c0 3.8-3.5 7-6.5 11Z"/><circle cx="12" cy="10" r="2"/>',
    "play": '<path d="M9 6.5v11l9-5.5-9-5.5Z"/><circle cx="12" cy="12" r="9"/>',
    "document": '<path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8l-5-5Zm0 0v5h5M9 12h6m-6 4h6"/>',
    "spark": '<path d="M12 3v18M3 12h18m-15-6 12 12M18 6 6 18"/>',
    "chevron": '<path d="m7 10 5 5 5-5"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8v.1"/>',
}


def icon(name):
    return f'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{ICONS[name]}</svg>'


def action(url, label, *, kind="secondary", symbol="arrow"):
    return f'<a class="button button--{kind}" href="{h(url)}">{h(label)}{icon(symbol)}</a>'


def badge(label, tone="neutral"):
    return f'<span class="badge badge--{tone}">{h(label)}</span>'


def status_badge(state):
    return badge(NOTE_STATES[state], {"reviewed": "success", "pending": "accent", "unlisted": "neutral"}[state])


def stage_badge(stage):
    tone = {"ga": "success", "preview": "accent", "conflict": "warning", "restricted-preview": "warning"}.get(stage, "neutral")
    return badge(UPDATE_STAGES[stage], tone)


def source_list(sources):
    return "<ul>" + "".join(f"<li>{link(s['url'], s['label'])}</li>" for s in sources) + "</ul>"


def time_range(start, end):
    first, last = (utc(v).astimezone(JST) for v in (start, end))

    def clock(dt):
        return f"{dt.hour:02}:{dt.minute:02}"

    def day(dt):
        return f"{dt.year}/{dt.month}/{dt.day}"

    date_end = "" if first.date() == last.date() else f"{day(last)} "
    return (f'<time datetime="{h(start)}">{day(first)} {clock(first)}</time>'
            f'–<time datetime="{h(end)}">{date_end}{clock(last)}</time> JST')


def event_dates(start, end):
    first, last = iso_date(start), iso_date(end)
    opening = f"{first.year} 年 {first.month} 月 {first.day} 日"
    if first == last:
        return opening
    if first.year != last.year:
        return f"{opening}〜{last.year} 年 {last.month} 月 {last.day} 日"
    if first.month != last.month:
        return f"{opening}〜{last.month} 月 {last.day} 日"
    return f"{first.year} 年 {first.month} 月 {first.day}〜{last.day} 日"


def site_page(section, description, body, *, filters=False, title=None, prefix=""):
    name = title or PAGES[section]
    nav = []
    for page, label in PAGES.items():
        current = f' aria-current="{"location" if title else "page"}"' if page == section else ""
        nav.append(f'<a href="{prefix}{page}"{current}>{label}</a>')
    theme = (WEB / "theme.css").read_text(encoding="utf-8")
    theme_script = (WEB / "theme.js").read_text(encoding="utf-8")
    scripts = f'<script defer src="{prefix}filter.js"></script>' if filters else ""
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{h(name)} | Microsoft Ignite 2026 日本語ガイド</title>
  <meta name="description" content="{h(description)}">
  <script>
{theme_script}  </script>
  <style>
{theme}  </style>
  <link rel="stylesheet" href="{prefix}site.css">
  {scripts}
</head>
<body>
  <a class="skip" href="#main">本文へ移動</a>
  <header class="top"><div class="wrap top-inner">
    <a class="brand" href="{prefix}index.html"><span class="brand-mark">{icon("spark")}</span>Ignite 2026 日本語ガイド</a>
    <nav aria-label="メインメニュー">{"".join(nav)}</nav>
    <a class="button button--subtle top-data" href="{prefix}llms.txt">{icon("document")}AI 向けデータ</a>
  </div></header>
  <main id="main" class="wrap" tabindex="-1">
{body}
  </main>
  <footer class="footer"><div class="wrap footer-inner">
    <div><p class="footer-title">Ignite 2026 日本語ガイド</p>
    <p>Microsoft の公式サイトではありません。製品名・商標は各権利者に帰属します。</p></div>
    <p>{link(prefix + "llms.txt", "AI 向けデータ案内")} · {link("https://github.com/usagiandkamex/ignite-2026-info", "GitHub リポジトリ")}</p>
  </div></footer>
</body>
</html>
"""


def intro(kicker, title, lead):
    return (f'<header class="intro"><p class="kicker">{h(kicker)}</p><h1>{h(title)}</h1>'
            f'<p class="lead">{h(lead)}</p></header>')


def detail_path(session):
    return f"session/{session['code']}.html"


def detail_data_path(session):
    return f"data/sessions/{session['code']}.json"


def overview(event, catalog, updates, azure):
    counts = catalog["counts"]
    dates = event_dates(event["startDate"], event["endDate"])
    by_code = {s["code"]: s for s in catalog["sessions"]}
    keynotes = []
    for item in event["keynotes"]:
        replay = f' · {link(item["replayUrl"], "YouTube で録画を見る")}' if item["replayUrl"] else ""
        detail = link(detail_path(by_code[item["sessionCode"]]), "セッション詳細")
        keynotes.append(f"""<article class="card" id="{item['sessionCode']}">
  <p class="kicker">{badge(item['sessionCode'], "accent")}</p>
  <h3>{h(item['title'])}</h3>
  <p class="meta">{time_range(item['startUtc'], item['endUtc'])}</p>
  <p>{h(item['summary'])}</p><p>{detail} · {link(item['sourceUrl'], "公式セッション（録画案内）")}{replay}</p>
</article>""")
    body = f"""
<header class="hero">
  <div class="hero-content">
    <p class="kicker">イベントガイド · 日本語</p>
    <h1 lang="en">{h(event["name"])}</h1>
    <p class="lead">{h(event["summary"])}</p>
    <ul class="event-facts">
      <li>{icon("calendar")}{h(dates)}（米国太平洋時間）</li>
      <li>{icon("location")}{h(event["venue"])}</li>
    </ul>
    <div class="actions">
      {action("sessions.html", "セッションを探す", kind="primary")}
      {action("updates.html", "製品発表を読む")}
    </div>
  </div>
  <dl class="hero-stats">
    <div><dt>セッション</dt><dd>{counts['sessions']:,}</dd></div>
    <div><dt>オンデマンド案内</dt><dd>{counts['onDemandSessions']:,}</dd></div>
    <div><dt>Book of News の発表</dt><dd>{len(updates["announcements"]):,}</dd></div>
    <div><dt>Ignite タグ付き Azure 更新</dt><dd>{azure["count"]:,}</dd></div>
  </dl>
</header>
<section class="section">
  <h2 class="section-title">キーノート</h2>
  <div class="grid">{"".join(keynotes)}</div>
</section>
<section class="section card">
  <h2>公式出典</h2>
  <p class="meta">確認日：{h(event["checkedOn"])}（日本時間） · {link("data/event.json", "イベント JSON")}</p>
  {source_list(event["sources"])}
</section>"""
    return site_page("index.html", event["summary"], body)


def select(name, label, values):
    choices = "".join(f'<option value="{h(key)}">{h(value)}</option>' for key, value in values.items())
    return (f'<label for="{name}">{h(label)}</label><div class="select-field"><select id="{name}" data-filter="{name}">'
            f'<option value="">すべて</option>{choices}</select>{icon("chevron")}</div>')


def filter_panel(*selectors):
    groups = "".join(f"<div>{item}</div>" for item in selectors)
    return f"""<section class="filters" aria-label="検索・絞り込み" data-filters hidden>
  <div class="filter-fields">
    <div class="search">
      <label for="query">キーワード</label>
      <div class="search-field">{icon("search")}<input id="query" type="search" placeholder="製品名、タイトル、コードなど"></div>
    </div>
    {groups}
  </div>
  <div class="filter-toolbar">
    <p data-count role="status"></p>
    <button class="button button--subtle" type="button" data-clear-filters>絞り込みをクリア</button>
  </div>
</section>
<div class="empty note" data-empty hidden>{icon("info")}<p>条件に一致する項目がありません。別のキーワードや条件を指定してください。</p></div>"""


def chips(labels):
    return " · ".join(h(label) for label in labels)


def session_labels(s):
    return [SESSION_TYPES[s["type"]], *[LEVELS[v] for v in s["levels"]], *[TOPICS[v] for v in s["topics"]]]


def offerings_list(s):
    items = []
    for o in s["offerings"]:
        when = "日時の掲載なし" if o["startUtc"] is None else time_range(o["startUtc"], o["endUtc"])
        delivery = [DELIVERY[v] for v in o["delivery"]]
        recorded = "オンデマンドあり" if o["hasOnDemand"] else "オンデマンドの掲載なし"
        access = ["参加条件あり"] if o["restrictedAccess"] else []
        items.append(f"<li>{when} · {chips([*delivery, *access, recorded])} · {link(o['sourceUrl'], '公式詳細')}</li>")
    return f'<ul class="offerings">{"".join(items)}</ul>'


def note_status(s, note):
    if note is not None:
        return "reviewed"
    return "pending" if any(o["hasOnDemand"] for o in s["offerings"]) else "unlisted"


def catalog_entry(s, note, video):
    state = note_status(s, note)
    labels = session_labels(s)
    highlights = [p["text"] for key in NOTE_SECTIONS for p in note[key]] if note else []
    speaker_terms = [s["speakerNames"] or ""]
    filters = " ".join([s["code"], s["title"], s["type"], *s["levels"], *s["topics"],
                        *labels, *speaker_terms, *highlights])
    return f"""<article id="session-{s['code']}" class="card result" data-result data-text="{h(filters)}"
  data-kind="{h(s['type'])}" data-topic="{h('|'.join(s['topics']))}"
  data-replay="{'no' if state == 'unlisted' else 'yes'}" data-notes="{state}" data-youtube="{'yes' if video else 'no'}">
  <p class="card-eyebrow">{badge(s['code'], "accent")} {status_badge(state)}</p>
  <h2 lang="en">{link(detail_path(s), s['title'])}</h2>
  <p class="meta">{chips(labels)}</p>
  {offerings_list(s)}
  {f'<div class="actions">{action(video, "公式 YouTube", symbol="play")}</div>' if video else ''}
</article>"""


def sessions_page(catalog, notes, videos):
    counts = catalog["counts"]
    type_order = {kind: index for index, kind in enumerate(SESSION_TYPES)}
    sessions = sorted(catalog["sessions"], key=lambda s: type_order[s["type"]])
    lead = (f"公式カタログの公開 {counts['sessions']:,} セッション・{counts['offerings']:,} 開催枠。"
            f"うちオンデマンドは {counts['onDemandSessions']:,} セッション・{counts['onDemandOfferings']:,} 枠です。")
    filters = filter_panel(select("kind", "セッション種別", SESSION_TYPES),
                           select("topic", "テーマ", TOPICS),
                           select("replay", "録画", {"yes": "オンデマンドあり", "no": "オンデマンドの掲載なし"}),
                           select("notes", "要約の確認状況", NOTE_STATES),
                           select("youtube", "公式 YouTube", {"yes": "紐づけ済み", "no": "未確認"}))
    body = f"""
{intro("公式カタログの公開データ", "セッション", lead)}
<div class="note">
  <p>録画の有無にかかわらず、公式カタログの掲載セッションをすべて表示します。参加条件がある
  {counts["restrictedSessions"]:,} セッション・{counts["restrictedOfferings"]:,} 枠も掲載しています。
  タイトルは公式の英語表記、開催枠の時刻は日本標準時（JST）です。
  参加条件・録画の視聴条件は公式ページをご確認ください。</p>
  <p>各セッションに詳細ページがあります。録画資料に基づく要約はオンデマンド
  {counts["onDemandSessions"]:,} 件のうち {len(notes):,} 件です。公式 YouTube との紐づけは {len(videos):,} 件です。</p>
  <p class="meta">確認日：{h(catalog["checkedOn"])}（日本時間） · {link(catalog["catalogUrl"], "公式カタログ")}
  · {link(catalog["onDemandCatalogUrl"], "公式オンデマンド一覧")} · {link("data/sessions.json", "カタログ JSON")}</p>
</div>
{filters}
<div class="results">{"".join(catalog_entry(s, notes.get(s["id"]), videos.get(s["code"])) for s in sessions)}</div>"""
    return site_page("sessions.html", lead, body, filters=True)


def timestamp(seconds):
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return (f"{hours:d}:" if hours else "") + f"{minutes:02d}:{seconds:02d}"


def speaker_section(s):
    profiles = []
    for speaker in s["speakers"]:
        details = [value for value in (speaker["jobTitle"], speaker["company"]) if value]
        profile = f' — {h(" · ".join(details))}' if details else ""
        context = (f'<p class="meta">公式プロフィールより：{h(speaker["contextJa"])}</p>'
                   if speaker.get("contextJa") else "")
        profiles.append(f'<li>{link(speaker["sourceUrl"], speaker["name"])}{profile}{context}</li>')

    content = f'<ul>{"".join(profiles)}</ul>' if profiles else ""
    unresolved = s["unresolvedSpeakers"]
    if unresolved:
        if s["speakerNames"]:
            content = f'<p>公式カタログの表記：{h(s["speakerNames"])}</p>{content}'
        content += f'<p class="meta">{unresolved} 名分の公式プロフィールを照合できませんでした。</p>'
    elif not profiles and s["speakerNames"]:
        content = f'<p>{h(s["speakerNames"])}</p>'
    elif not profiles and unresolved is None:
        content = "<p>公式スピーカー情報を確認できませんでした。</p>"
    elif not profiles:
        content = "<p>公式カタログにスピーカー情報の掲載はありません。</p>"
    return f'<section class="section card"><h2>スピーカー</h2>{content}</section>'


def detail_page(s, note, video, update_links, technical_articles, recording_source):
    state = note_status(s, note)
    details = {
        "pending": "公式カタログにオンデマンドの案内がありますが、内容はまだ確認していません。",
        "unlisted": "公式カタログに公開録画の掲載がないため、話された内容・アップデート・事例・Tips は未確認です。",
    }
    if note:
        youtube_source = note["basis"] == "youtube-transcript"
        if youtube_source:
            evidence = link(note["youtubeUrl"], "確認した公式 YouTube 録画")
            timestamp_source = ("イベント版の字幕を取得できなかったため、公式 YouTube 版を参照しました。"
                                "時刻は公式 YouTube 録画の目安で、イベント版では編集によりずれる場合があります。")
        else:
            source = next(o["sourceUrl"] for o in s["offerings"] if o["id"] == note["offeringId"])
            evidence = link(source, "確認した開催枠の公式録画ページ")
            timestamp_source = "時刻は公式イベント録画の目安で、YouTube 版では編集によりずれる場合があります。"
        sections = []
        for key, title in NOTE_SECTIONS.items():
            items = []
            for point in note[key]:
                ref = point.get("announcementId")
                related = f' · {link("../updates.html#" + ref, "関連する公式発表")}' if ref else ""
                when = timestamp(point["atSeconds"])
                if youtube_source:
                    when = link(f'{note["youtubeUrl"]}&t={point["atSeconds"]}s', when)
                items.append(f'<li><strong>{when}</strong> {h(point["text"])}{related}</li>')
            content = f'<ul>{"".join(items)}</ul>' if items else "<p>確認した範囲では掲載できる情報を確認できませんでした。</p>"
            sections.append(f'<section class="section card"><h2>{title}</h2>{content}</section>')
        review = f"""<div class="note">
  <p>{h(RECORDING_BASIS[note["basis"]])}の各時刻前後を参照した要約です。録画全編を確認したことを示すものではありません。
  {timestamp_source}記載の提供状況は講演時点です。</p>
  <p class="meta">確認日：{h(note["reviewedOn"])}（日本時間） · {evidence}</p>
</div>{"".join(sections)}"""
    else:
        review = f'<div class="note"><p>{details[state]}推測による要約は掲載していません。</p></div>'
    video_html = f'<p>{link(video, "公式 YouTube 録画")}</p>' if video else "<p>対応する公式 YouTube 動画は未確認です。</p>"
    related = "".join(
        f'<li>{link("../updates.html#" + item["id"], item["title"])} — {h(item["context"])}</li>'
        for item in update_links
    )
    update_html = f'<ul>{related}</ul>' if related else "<p>個別に対応付けた製品更新はまだありません。</p>"
    if technical_articles:
        articles = []
        names = {u["id"]: u["title"] for u in update_links}
        for article in technical_articles:
            updates = ", ".join(link("../updates.html#" + i, names[i]) for i in article["relatedUpdateIds"])
            articles.append(f'<li>{link(article["url"], article["label"])}<br>関連更新：{updates}</li>')
        article_html = ("<p>関連更新を補足する公式記事です。録画内で紹介されたとは限りません。</p>"
                        f'<ul>{"".join(articles)}</ul>')
    else:
        article_html = "<p>照合済みの技術記事はまだありません。</p>"
    recording_html = ""
    if recording_source:
        source = link(recording_source["sourceUrl"], "公式プレーヤーのある開催枠")
        names = {"en": "英語", "ja": "日本語"}
        languages = "・".join(names[code] for code in recording_source["captionLanguages"]) or "未確認"
        times = "、".join(timestamp(t) for t in recording_source["chapterSeconds"])
        chapters = f"<p>チャプター開始：{times}</p>" if times else ""
        recording_html = f'<p>{source} · 掲載された字幕トラック：{languages}</p>{chapters}'
    body = f"""
<p class="breadcrumb"><a href="../sessions.html#session-{h(s['code'])}">{icon("back")}セッション一覧に戻る</a></p>
<header class="intro">
  <p class="card-eyebrow">{badge(s["code"], "accent")} {status_badge(state)}</p>
  <h1 lang="en">{h(s["title"])}</h1><p class="meta">{chips(session_labels(s))}</p>
</header>
{speaker_section(s)}
<section class="section card"><h2>録画と関連アップデート</h2>{video_html}{recording_html}{update_html}</section>
<section class="section card"><h2>公式技術ブログ・解説</h2>{article_html}</section>
{review}
<section class="section card"><h2>開催枠・公式リンク</h2>{offerings_list(s)}</section>
<p class="meta">{link("../" + detail_data_path(s), "このセッションの JSON")}</p>"""
    return site_page("sessions.html", f'{s["code"]}：{NOTE_STATES[state]}',
                     body, title=s["title"], prefix="../")


def announcement_entry(a, notes, sessions, articles):
    category = CATEGORIES[a["category"]]
    stages = [STAGES[s] for s in a["stages"]]
    search = " ".join([a["title"], a["summary"], a["category"], category, *stages, *(n["text"] for n in notes)])
    additional = "".join(
        f'<div class="followup"><p><strong>補足（{h(n["checkedOn"])} 確認）</strong>：{h(n["text"])}</p>'
        f'{source_list(n["sources"])}</div>' for n in notes
    )
    return f"""<article class="card result" id="{a['id']}" data-result data-text="{h(search)}"
  data-source="book" data-category="{h(a['category'])}" data-stage="{h('|'.join(a['stages']))}">
  <p class="card-eyebrow">{badge("Book of News", "accent")} {badge(category)}</p>
  <h2>{h(a['title'])}</h2>
  <p class="card-eyebrow">{' '.join(stage_badge(s) for s in a['stages'])}</p>
  <p>{h(a['summary'])}</p><p>{link(a['sourceUrl'], "公式発表・製品情報")}</p>
  {source_list(articles) if articles else ''}{additional}{update_session_list(sessions)}
</article>"""


def update_session_list(sessions):
    return (f'<p class="meta">関連セッション：{", ".join(link(detail_path(s), s["code"]) for s in sessions)}</p>'
            if sessions else "")


def azure_update_entry(item, sessions):
    status = item["statusComparison"]
    stage = (CONFLICT_STAGE if status["conflict"] else
             "restricted-preview" if status["restrictedPreview"] else status["feedStage"])
    status_label = UPDATE_STAGES[stage]
    if status["conflict"]:
        status_label += f"：原題 {STAGES[status['headlineStage']]} ／ フィード {STAGES[status['feedStage']]}"
    products = chips(item["products"])
    search = " ".join([item["title"], *item["products"], *item["categories"], status_label, item["summaryJa"] or ""])
    summary = h(item["summaryJa"])
    return f"""<article class="card result" id="{item['id']}" data-result data-text="{h(search)}"
  data-source="azure" data-category="Azure" data-stage="{stage}">
  <p class="card-eyebrow">{badge("Azure Updates", "accent")} {badge("Microsoft Ignite")}</p>
  <h2 lang="en">{h(item["title"])}</h2>
  <p class="card-eyebrow">{stage_badge(stage)} <span class="meta">{h(item["publishedOn"])}（公開日 UTC）</span></p>
  {f'<p class="meta">{h(status_label)}</p>' if status["conflict"] else ''}
  {f'<p>{products}</p>' if products else ''}
  <p>{summary}</p><p>{link(item["sourceUrl"], "Azure の公式更新情報")}</p>
  {source_list(item["technicalArticles"]) if item["technicalArticles"] else ''}{update_session_list(sessions)}
</article>"""


def updates_page(data, azure, sessions_by_update, articles):
    lead = (f"Book of News の発表 {len(data['announcements'])} 件と、"
            f"Azure Updates の「Microsoft Ignite」タグ付き投稿 {azure['count']} 件。")
    filters = filter_panel(select("source", "出典", UPDATE_SOURCES),
                           select("category", "分野", CATEGORIES), select("stage", "提供状況", UPDATE_STAGES))
    notes = {}
    for item in data["notes"]:
        notes.setdefault(item["announcementId"], []).append(item)
    body = f"""
{intro("Book of News / Azure Updates", "新サービス・機能", lead)}
<div class="note">
  <p>Book of News は発表時点の日本語要約です。Azure Updates は、2026 年公開で公式タグが付く投稿を原題と
  フィードの提供状況で掲載しています。同じ機能が両方に載る場合や、公開時期・提供状況の記述が異なる場合があります。
  日本での提供や契約条件は、各公式ページをご確認ください。</p>
  <p>Azure Updates の日本語概要は {azure["editorialCoverage"]["summaries"]} 件です。
  原題とフィードが食い違う {azure["editorialCoverage"]["statusConflicts"]} 件は、どちらかを採用せず
  「出典の提供状況が不一致」として絞り込めます。非公開・限定プレビューは別に表示します。</p>
  <p class="meta">確認日：{h(data["checkedOn"])}（日本時間） · {link(data["bookOfNewsUrl"], "公式 Book of News")}
  · {link("data/updates.json", "Book of News JSON")} · {link("data/azure-updates.json", "Azure Updates JSON")}</p>
  <p class="meta">Azure Updates 確認日：{h(azure["checkedOn"])}（日本時間）</p>
  {source_list(data["sources"])}
</div>
{filters}
<div class="results">{"".join(announcement_entry(a, notes.get(a["id"], []), sessions_by_update.get(a["id"], []), articles.get(a["id"], [])) for a in data["announcements"])}
{"".join(azure_update_entry(a, sessions_by_update.get(a["id"], [])) for a in azure["items"])}</div>"""
    return site_page("updates.html", lead, body, filters=True)


def ai_index(event, catalog, updates, notes, azure, videos, recordings):
    counts = catalog["counts"]
    opening = next(s for s in catalog["sessions"] if s["code"] == "KEY01")
    return f"""# Microsoft Ignite 2026 日本語ガイド

> Microsoft Ignite 2026 の非公式ガイド。日本語の静的ページと同じ情報を、公開 JSON で提供します。

イベント会期は米国太平洋時間。開催枠の JSON の時刻は UTC（末尾 Z）、HTML は日本標準時（JST）です。
提供状況は Ignite 発表時点のもので、現在または日本で利用できることは保証しません。
公式カタログに掲載された参加条件付きの枠も含みます。`restrictedAccess` は参加条件ありを示し、条件の詳細や制限された資料は掲載しません。
録画フラグは認証なしでの視聴を保証しません。

## 公開データ

- [イベントとキーノート]({PUBLIC_URL}data/event.json): 確認日 {event['checkedOn']}。開催概要、両キーノート、公式出典。
- [セッションカタログ]({PUBLIC_URL}data/sessions.json): 確認日 {catalog['checkedOn']}。公開 {counts['sessions']} セッション、{counts['offerings']} 開催枠。軽量な一覧用で、スピーカー名は含みますがプロフィール詳細は含みません。オンデマンド案内 {counts['onDemandSessions']} セッションのうち、{len(notes)} セッションに確認済みの要約があります。
- [個別セッション JSON の例]({PUBLIC_URL}{detail_data_path(opening)}): 開幕キーノート。公式メタデータ、スピーカーの役職・所属、録画の確認状況、話の要点、アップデート、事例、Tips。
- [製品発表]({PUBLIC_URL}data/updates.json): 確認日 {updates['checkedOn']}。Book of News の全 {len(updates['announcements'])} 項目の日本語要約、提供状況、公式出典。
- [Azure Updates：Microsoft Ignite タグ]({PUBLIC_URL}data/azure-updates.json): 2026 年公開の公式タグ付き投稿 {azure['count']} 件。公式メタデータ、日本語概要 {azure['editorialCoverage']['summaries']} 件、原題とフィードの提供状況の照合結果。
- [公式 YouTube 録画の対応表]({PUBLIC_URL}data/session-videos.json): セッションコードで検索できる照合済みの {len(videos)} 動画リンク。
- [公式録画の探し方]({PUBLIC_URL}data/recording-sources.json): {len(recordings['matches'])} セッションの録画枠と字幕言語・チャプター時刻。内容の要約とは別です。

まず軽量な `sessions.json` の一覧でタイトル・コード・スピーカー名から対象を探し、必要なセッションだけ `data/sessions/{{code}}.json` を取得してください。この個別 JSON の `speakers` にのみ公式プロフィールの役職・所属・URLを収録しています。人向けの詳細ページは `session/{{code}}.html` です。
個別 JSON の `recordingReview.status` は `reviewed`（要約あり）、`pending`（オンデマンド案内あり・内容未確認）、`unlisted`（録画の掲載なし）。
未確認なら `recordingReview.note` は `null` です。記入済みの場合、`offeringId` は対応する開催枠です。
`atSeconds` は録画開始からの秒数です。`basis` が `youtube-transcript` の場合は `youtubeUrl` の公式 YouTube 録画、その他は公式イベント録画の時刻です。
個別 JSON の `relatedUpdates` には、確認した関連資料のみを記録します。`id` が `bon-` の項目は Book of News、`az-` は Azure Updates を参照します。
`technicalArticles` は関連発表に紐づく公式技術ブログ・解説です。録画内で記事が紹介されたことは意味しません。

## 参照先

- [日本語ガイド]({PUBLIC_URL}): 概要、検索可能なセッション一覧と製品発表。
- [仕様・収録範囲](https://github.com/usagiandkamex/ignite-2026-info#ai-向け公開データ): JSON の項目、適用範囲、更新方法。
- [公式カタログ]({catalog['catalogUrl']}): 掲載情報の確認先。
- [公式 Book of News]({updates['bookOfNewsUrl']}): 発表内容の確認先。
"""


def build(output):
    event, catalog, updates, session_notes = load()
    speaker_details = load_session_speakers(catalog)
    speaker_editorial = load_speaker_editorial(speaker_details)
    azure, video_data, links = load_references(catalog, updates, session_notes)
    recordings = load_recording_sources(catalog)
    editorial = load_update_editorial(updates, azure)
    articles = editorial["articles"]
    azure = {
        **azure,
        "editorialCheckedOn": editorial["checkedOn"],
        "editorialCoverage": {
            "summaries": len(editorial["summaries"]),
            "statusConflicts": sum(azure_status(item)["conflict"] for item in azure["items"]),
        },
        "items": [
            {**item, "statusComparison": azure_status(item), "summaryJa": editorial["summaries"][item["id"]],
             "technicalArticles": articles.get(item["id"], [])} for item in azure["items"]
        ],
    }
    videos = video_data["matches"]
    notes = {n["sessionId"]: n for n in session_notes["notes"]}
    all_updates = {a["id"]: a for a in [*updates["announcements"], *azure["items"]]}
    session_updates = {}
    sessions_by_update = {}
    for session in catalog["sessions"]:
        code = session["code"]
        note = notes.get(session["id"])
        refs = {entry["id"]: entry["context"] for entry in links["matches"].get(code, [])}
        for point in note["updates"] if note else []:
            if point["announcementId"]:
                refs.setdefault(point["announcementId"], "録画要約に出典時刻のある関連発表です。")
        session_updates[code] = [
            {"id": identity, "title": all_updates[identity]["title"], "sourceUrl": all_updates[identity]["sourceUrl"],
             "context": context} for identity, context in refs.items()
        ]
        for identity in refs:
            sessions_by_update.setdefault(identity, []).append(session)
    output.mkdir(parents=True, exist_ok=True)
    (output / "data").mkdir(exist_ok=True)
    (output / "data" / "session-notes.json").unlink(missing_ok=True)
    details = output / "session"
    data_details = output / "data" / "sessions"
    details.mkdir(exist_ok=True)
    data_details.mkdir(exist_ok=True)
    codes = {s["code"] for s in catalog["sessions"]}
    for folder, extension in ((details, ".html"), (data_details, ".json")):
        for path in folder.glob(f"*{extension}"):
            if path.stem not in codes:
                path.unlink()
    files = {
        "index.html": overview(event, catalog, updates, azure),
        "sessions.html": sessions_page(catalog, notes, videos),
        "updates.html": updates_page(updates, azure, sessions_by_update, articles),
        "llms.txt": ai_index(event, catalog, updates, notes, azure, videos, recordings),
    }
    for name, content in files.items():
        (output / name).write_text(content, encoding="utf-8", newline="\n")
    states = Counter()
    for s in catalog["sessions"]:
        note = notes.get(s["id"])
        state = note_status(s, note)
        states[state] += 1
        video = videos.get(s["code"])
        related = session_updates[s["code"]]
        technical = {}
        for update in related:
            for article in articles.get(update["id"], []):
                item = technical.setdefault(article["url"], {**article, "relatedUpdateIds": []})
                item["relatedUpdateIds"].append(update["id"])
        technical = list(technical.values())
        recording = recordings["matches"].get(s["code"])
        if recording:
            offering = next(o for o in s["offerings"] if o["id"] == recording["offeringId"])
            recording = {**recording, "sourceUrl": offering["sourceUrl"], "checkedOn": recordings["checkedOn"]}
        speakers = [
            {**profile, **({"contextJa": speaker_editorial[profile["id"]]["summaryJa"]}
                           if profile["id"] in speaker_editorial else {})}
            for profile in speaker_details[s["code"]]["speakers"]
        ]
        details = {**s, **speaker_details[s["code"]], "speakers": speakers}
        page = detail_page(details, note, video, related, technical, recording)
        (output / detail_path(s)).write_text(page, encoding="utf-8", newline="\n")
        write_json(output / detail_data_path(s), {
            "schemaVersion": 1,
            "catalogCheckedOn": catalog["checkedOn"],
            "session": s,
            "speakers": speakers,
            "unresolvedSpeakers": speaker_details[s["code"]]["unresolvedSpeakers"],
            "recordingReview": {"status": state, "note": note},
            "youtubeUrl": video,
            "relatedUpdates": related,
            "technicalArticles": technical,
            "recordingSource": recording,
        })
    for name in FILES:
        if name != "sessions.json":
            shutil.copyfile(DATA / name, output / "data" / name)
    write_json(output / "data" / "azure-updates.json", azure)
    shutil.copyfile(DATA / "session-videos.json", output / "data" / "session-videos.json")
    shutil.copyfile(DATA / "recording-sources.json", output / "data" / "recording-sources.json")
    write_json(output / "data" / "sessions.json", {
        **catalog,
        "recordingReview": {
            "counts": {state: states[state] for state in NOTE_STATES},
            "reviewedSessionCodes": sorted(n["sessionCode"] for n in notes.values()),
        },
        "linkedYouTubeSessionCodes": sorted(videos),
    }, indent=None)
    for name in ("filter.js", "site.css"):
        shutil.copyfile(WEB / name, output / name)
    print(f"Built {output}: {catalog['counts']['sessions']} sessions, {len(notes)} recording notes, "
          f"{len(updates['announcements'])} announcements, {azure['count']} tagged Azure updates, "
          f"{len(videos)} YouTube links")


def write_json(path, value, *, indent=2):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "_site")
    build(parser.parse_args().output)
