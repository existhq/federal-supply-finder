"""Search and sharing metadata, crawlable category pages, optional analytics.

Everything optional is driven by site/config.json and stays off when empty:
  goatcounter_code          -> privacy-friendly, cookie-free page counts (goatcounter.com, free)
  cloudflare_beacon_token   -> Cloudflare Web Analytics, free and cookie-free (alternative to GoatCounter)
  google_site_verification  -> Search Console ownership meta tag
"""
import html
import re

# Federal Supply Classification group names (public PSC manual), for groups in scope.
GROUPS = {
    "30": "Mechanical power transmission equipment", "31": "Bearings", "35": "Service and trade equipment",
    "39": "Materials handling equipment", "41": "Refrigeration, air conditioning and air circulating equipment",
    "42": "Fire fighting, rescue and safety equipment", "43": "Pumps and compressors",
    "45": "Plumbing, heating and waste disposal equipment", "47": "Pipe, tubing, hose and fittings",
    "48": "Valves", "49": "Maintenance and repair shop equipment", "51": "Hand tools", "52": "Measuring tools",
    "53": "Hardware and abrasives", "54": "Prefabricated structures and scaffolding",
    "55": "Lumber, millwork, plywood and veneer", "56": "Construction and building materials",
    "59": "Electrical and electronic equipment components", "61": "Electric wire and power distribution equipment",
    "62": "Lighting fixtures and lamps", "67": "Photographic equipment", "70": "IT equipment, software and supplies",
    "71": "Furniture", "72": "Household and commercial furnishings and appliances",
    "73": "Food preparation and serving equipment", "74": "Office machines and visible record equipment",
    "75": "Office supplies and devices", "76": "Books, maps and other publications", "77": "Musical instruments",
    "78": "Recreational and athletic equipment", "79": "Cleaning equipment and supplies",
    "80": "Brushes, paints, sealers and adhesives", "81": "Containers, packaging and packing supplies",
    "83": "Textiles, leather, furs, tents and flags", "85": "Toiletries", "99": "Miscellaneous",
    "7A": "IT application software", "7B": "IT compute equipment", "7C": "IT end-user equipment",
    "7D": "IT network equipment", "7E": "IT security equipment", "7F": "IT storage",
    "7G": "IT data center equipment", "7H": "IT and telecom equipment", "7J": "IT software and equipment",
}


def slug(group):
    name = GROUPS.get(group, f"group {group}")
    return f"supplies-{group.lower()}-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + ".html"


def head_tags(cfg, name, title, desc):
    base = cfg["base_url"].rstrip("/")
    url = f"{base}/{'' if name == 'index.html' else name}"
    tags = [f'<link rel="canonical" href="{html.escape(url)}">',
            '<meta property="og:type" content="website">',
            f'<meta property="og:url" content="{html.escape(url)}">',
            f'<meta property="og:title" content="{html.escape(title)}">',
            f'<meta property="og:description" content="{html.escape(desc)}">',
            '<meta name="twitter:card" content="summary">',
            '<link rel="alternate" type="application/atom+xml" title="Top federal supply opportunities" href="feed.xml">']
    if cfg.get("google_site_verification"):
        tags.append(f'<meta name="google-site-verification" content="{html.escape(cfg["google_site_verification"])}">')
    if cfg.get("goatcounter_code"):
        code = re.sub(r"[^a-z0-9-]", "", cfg["goatcounter_code"].lower())
        tags.append(f'<script data-goatcounter="https://{code}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>')
    if cfg.get("cloudflare_beacon_token"):
        tok = re.sub(r"[^a-f0-9]", "", cfg["cloudflare_beacon_token"].lower())
        tags.append('<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
                    f"data-cf-beacon='{{\"token\": \"{tok}\"}}'></script>")
    if name == "index.html":
        tags.append('<script type="application/ld+json">{"@context":"https://schema.org","@type":"WebSite","name":"'
                    + html.escape(cfg["brand"]) + ' federal supply finder","url":"' + html.escape(base + "/") + '"}</script>')
    return "\n".join(tags)


def decorate(cfg, dist):
    """Add head tags to every built page (title and description read from the page)."""
    for p in dist.glob("*.html"):
        text = p.read_text(encoding="utf-8")
        title = re.search(r"<title>(.*?)</title>", text, re.S).group(1)
        m = re.search(r'<meta name="description" content="(.*?)">', text)
        desc = html.unescape(m.group(1)) if m else ""
        text = text.replace("</head>", head_tags(cfg, p.name, html.unescape(title), desc) + "\n</head>", 1)
        p.write_text(text, encoding="utf-8")


def category_pages(cfg, rows, page_fn, min_rows=3):
    """Static, crawlable pages: open solicitations for one product group."""
    by = {}
    for r in rows:
        by.setdefault(r["psc_group"], []).append(r)
    pages, links = {}, []
    for g, items in sorted(by.items(), key=lambda kv: -len(kv[1])):
        if len(items) < min_rows or g not in GROUPS:
            continue
        name = GROUPS[g]
        trs = "".join(
            f'<tr><td>{html.escape(r["deadline"])}</td><td><a href="{html.escape(r["link"])}" rel="noopener">{html.escape(r["title"])}</a></td>'
            f'<td>{html.escape(r["buyer"])}</td><td>{html.escape(r["set_aside"] or "None")}</td><td>{html.escape(r["pop_state"])}</td></tr>'
            for r in items)
        title = f"Open federal solicitations: {name}"
        desc = (f"{len(items)} open federal solicitations for {name.lower()} (product group {g}), "
                "with due dates, buyers and set-asides. Updated daily from SAM.gov.")
        pages[slug(g)] = page_fn(cfg, title, f"""
<section><div class="wrap"><h1>{html.escape(title)}</h1>
<p class="lead">{len(items)} open notices in federal product group {html.escape(g)}, sorted by due date. Updated every morning from SAM.gov.
Filter across all categories in the <a href="finder.html">free finder</a>, or <a href="subscribe.html">get the free daily list</a>.</p>
<table><thead><tr><th>Due</th><th>Solicitation</th><th>Buyer</th><th>Set-aside</th><th>Delivery</th></tr></thead><tbody>{trs}</tbody></table>
<p class="note">Always confirm details and amendments on the official notice before quoting.</p></div></section>
""", desc=desc)
        links.append(f'<li><a href="{slug(g)}">{html.escape(name)}</a> ({len(items)})</li>')
    index = page_fn(cfg, "Open federal supply solicitations by category", f"""
<section><div class="wrap"><h1>Open federal supply solicitations by category</h1>
<p class="lead">Every product group with open notices today. Each page lists solicitations with due dates, buyers and set-asides.</p>
<ul class="check">{''.join(links)}</ul></div></section>
""", desc="Open federal solicitations for commercial supplies, grouped by product category and updated daily from SAM.gov.")
    pages["categories.html"] = index
    return pages
