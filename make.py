"""Build the public finder site from the SAM.gov public data extract.

    python make.py [--extract FILE]   # output in site/dist

Uses only public government data. No accounts, keys or personal data.
"""
import argparse
import datetime as dt
import html
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "site"))
import build  # noqa: E402
from screen import qualify, sam_extract  # noqa: E402
import seo  # noqa: E402


def screened(extract=None, today=None):
    today = today or dt.date.today()
    since = (today - dt.timedelta(days=30)).isoformat()
    stream = open(extract, encoding="utf-8", errors="replace", newline="") if extract else sam_extract.open_extract()
    with stream:
        open_items, _ = sam_extract.scan(stream, today.isoformat(), since)
    rules = json.loads((HERE / "screen" / "screen.json").read_text())
    kept, _ = qualify.qualify_all(open_items, rules, today)
    return kept, len(open_items)


def feed(cfg, opps, now):
    base = cfg["base_url"].rstrip("/")
    top = sorted(opps, key=lambda o: -o.get("score", 0))[:10]
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    items = []
    for o in top:
        title = html.escape(build.finder_rows([o], today=now.date())[0]["title"] if build.finder_rows([o], today=now.date()) else o["title"])
        items.append(f"<entry><title>{title} (due {o['deadline'][:10]})</title><link href=\"{html.escape(o['link'])}\"/>"
                     f"<id>{html.escape(o['link'])}</id><updated>{stamp}</updated>"
                     f"<summary>{html.escape((o.get('sub_tier') or o.get('agency') or ''))}; product code {html.escape(o.get('psc',''))}; "
                     f"set-aside: {html.escape(o.get('set_aside') or 'none')}</summary></entry>")
    return (f'<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom">'
            f"<title>Top federal supply opportunities | {html.escape(cfg['brand'])}</title>"
            f'<link href="{base}/finder.html"/><link rel="self" href="{base}/feed.xml"/>'
            f"<id>{base}/feed.xml</id><updated>{stamp}</updated>{''.join(items)}</feed>")


def subscribe_page(cfg):
    base = cfg["base_url"].rstrip("/")
    contact = cfg.get("contact_email")
    email = (f'<div class="card"><h3>By email</h3><p>Email <a href="mailto:{html.escape(contact)}?subject=Free%20weekly%20list">'
             f'{html.escape(contact)}</a> with your product category. You can stop any time by replying "stop".</p></div>') if contact else ""
    return build.page(cfg, "Get the free list", f"""
<section><div class="wrap"><h1>Get the free list</h1>
<p class="lead">The ten best-fit open federal supply solicitations, refreshed every day from SAM.gov. No account and no payment needed.</p>
<div class="grid">
<div class="card"><h3>By feed reader</h3><p>Add this address to any feed reader (Feedly, Inoreader, Outlook, Thunderbird):</p><p><code>{html.escape(base)}/feed.xml</code></p></div>
<div class="card"><h3>In your browser</h3><p>Bookmark the <a href="finder.html">free finder</a>. It is rebuilt every morning with that day's notices.</p></div>
{email}
</div></div></section>
""", desc="Subscribe free to a daily list of the best-fit open federal supply solicitations.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract")
    a = ap.parse_args()
    cfg = json.loads((HERE / "site" / "config.json").read_text())
    now = dt.datetime.now(dt.timezone.utc)
    opps, scanned = screened(a.extract, now.date())
    build.build(cfg, None, opps)
    dist = build.DIST
    (dist / "feed.xml").write_text(feed(cfg, opps, now), encoding="utf-8")
    (dist / "subscribe.html").write_text(subscribe_page(cfg), encoding="utf-8")
    for name, text in seo.category_pages(cfg, build.finder_rows(opps, today=now.date()), build.page).items():
        (dist / name).write_text(text, encoding="utf-8")
    seo.decorate(cfg, dist)
    base = cfg["base_url"].rstrip("/")
    day = now.strftime("%Y-%m-%d")
    urls = "".join(f"<url><loc>{base}/{'' if p.name == 'index.html' else p.name}</loc><lastmod>{day}</lastmod></url>"
                   for p in sorted(dist.glob("*.html")) if p.name != "welcome.html")
    (dist / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>'
                                      f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>', encoding="utf-8")
    (dist / ".nojekyll").write_text("")
    build.check(dist)
    print(f"scanned {scanned} open notices, published {len(opps)}")


if __name__ == "__main__":
    main()
