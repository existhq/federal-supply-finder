"""Build the static website into procurement/site/dist.

    python procurement/site/build.py [--sample PATH_TO_BRIEF_MD]

Pages are plain HTML with no tracking and no third-party scripts. Checkout,
invoices and the subscriber portal are hosted by the payment processor and
linked from config.json. Fails the build if any placeholder text would ship.
"""
import argparse
import html
import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIST = HERE / "dist"


def btn(url, label, alt=False):
    cls = "btn alt" if alt else "btn"
    if not url:
        return f'<a class="btn off" aria-disabled="true">{html.escape(label)}: opening soon</a>'
    return f'<a class="{cls}" href="{html.escape(url)}">{html.escape(label)}</a>'


def page(cfg, title, body, path="/", desc="Federal supply opportunities for small suppliers: ranked briefs, bid support and sourcing."):
    brand = html.escape(cfg["brand"])
    first, _, rest = cfg["brand"].partition(" ")
    legal = html.escape(cfg["legal_name"] or cfg["brand"])
    contact = (f'<a href="mailto:{html.escape(cfg["contact_email"])}">{html.escape(cfg["contact_email"])}</a>'
               if cfg["contact_email"] else "")
    portal = f'<a href="{html.escape(cfg["customer_portal"])}">Manage subscription</a>' if cfg["customer_portal"] else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} | {brand}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="stylesheet" href="style.css"></head><body>
<header><div class="wrap"><a class="logo" href="index.html">{html.escape(first)} <span>{html.escape(rest)}</span> <small class="tag">Federal supply research</small></a>
<nav><a href="finder.html">Free finder</a><a href="categories.html">Categories</a><a href="subscribe.html">Free list</a><a href="guide.html">Guide</a><a href="briefs.html">Bid Briefs</a><a href="bid-support.html">Bid Support</a><a href="about.html">About</a></nav></div></header>
{body}
<footer><div class="wrap"><p>&copy; 2026 {legal} &middot; {html.escape(cfg["city"])} {("&middot; " + contact) if contact else ""}</p>
<p><a href="terms.html">Terms</a><a href="privacy.html">Privacy</a>{portal}</p></div></footer></body></html>
"""


def md_table_to_html(md):
    """Render the summary table of a brief (the only markdown we publish)."""
    rows = [l for l in md.splitlines() if l.startswith("| ") and not l.startswith("| ---")]
    if not rows:
        return ""
    out = ["<table>"]
    for i, r in enumerate(rows[:9]):
        cells = [c.strip() for c in r.strip("|").split("|")]
        tag = "th" if i == 0 else "td"
        conv = []
        for c in cells:
            m = re.match(r"\[(.*)\]\((https://[^)]+)\)", c)
            conv.append(f'<a href="{html.escape(m.group(2))}">{html.escape(m.group(1))}</a>' if m else html.escape(c))
        out.append("<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in conv) + "</tr>")
    out.append("</table>")
    return "\n".join(out)


def build(cfg, sample_md=None, opportunities=None):
    pl = cfg["payment_links"]
    sample = md_table_to_html(sample_md) if sample_md else ""
    pages = {}
    pages["index.html"] = page(cfg, "Federal supply opportunities, ranked", f"""
<div class="hero"><div class="wrap">
<h1>Find the federal orders worth quoting, before the deadline.</h1>
<p>Every day we read every open federal solicitation on SAM.gov, drop what a small commercial supplier cannot win, and rank the rest for your product category. You get a short list with deadlines, buyers and price context, not a database to search.</p>
{btn("briefs.html", "See Bid Briefs")} <a class="btn alt" href="bid-support.html">Get help with one bid</a>
</div></div>
<section><div class="wrap"><h2>What we do</h2><p class="lead">Procurement research and sourcing for small businesses that sell ordinary commercial goods to government buyers.</p>
<div class="grid">
<div class="card"><h3>Bid Briefs</h3><p>A ranked weekly list of open federal solicitations in your category, with a plain bid or no-bid read on each, the reasons behind it, and recent award sizes.</p></div>
<div class="card"><h3>Bid Support</h3><p>For one solicitation you choose: requirements checklist, supplier options with sources, landed-cost worksheet and a quote package for you to review and submit.</p></div>
<div class="card"><h3>Commercial sourcing</h3><p>Hard-to-find commercial items located across manufacturers and distributors, with written supplier quotes. Ask for a scope and fixed fee.</p></div>
</div></div></section>
<section><div class="wrap"><h2>How a brief is built</h2>
<ul class="check"><li>Source: the SAM.gov Contract Opportunities data published daily by the U.S. General Services Administration.</li>
<li>Screened out: services, weapons and ammunition, controlled and export-restricted items, medical and food products, and set-asides most small firms cannot claim.</li>
<li>Ranked on fit: product category, time to deadline, small-business set-aside, delivery location and red flags such as approved-source-only parts.</li>
<li>Price context: median and range of recent award notices in the same product category.</li>
<li>Every line links to the official notice, so you verify before you quote.</li></ul></div></section>
""")
    pages["briefs.html"] = page(cfg, "Bid Briefs", f"""
<div class="hero"><div class="wrap"><h1>Bid Briefs</h1>
<p>Free alerts send you every notice that matches a keyword. A Bid Brief tells you which ones are worth quoting: ranked for fit, screened for approved-source and brand-name-only traps, with what similar awards actually sold for.</p></div></div>
<section><div class="wrap"><h2>Editions</h2><div class="grid">
<div class="card"><h3>Janitorial, paper and office supply</h3><p>Cleaning compounds, paper products, office supplies, containers and packaging, food service and household goods.</p></div>
<div class="card"><h3>Facilities maintenance and safety</h3><p>Plumbing, HVAC, electrical and lighting, hand tools, pumps, fire and safety equipment, construction materials.</p></div>
<div class="card"><h3>IT and office equipment</h3><p>Computers and peripherals, office machines and furniture.</p></div></div></div></section>
<section><div class="wrap"><h2>Pricing</h2><div class="grid">
<div class="card"><h3>Free weekly Top 10</h3><div class="price">$0</div><p>The ten best-fit open solicitations in your edition each week, ranked and screened.</p>{btn(cfg.get("free_signup", ""), "Get the free list")}</div>
<div class="card"><h3>Bid Briefs Pro</h3><div class="price">$29 <small>per month</small></div><p>The full ranked list every week, with price context from recent awards, red-flag checks and sourcing pointers for each item. Cancel any time from your account page.</p>{btn(pl["brief_monthly"], "Subscribe")}</div>
</div><p class="note">You choose your edition at checkout. Payments, receipts and invoices are handled by our payment processor.</p></div></section>
{"<section><div class='wrap'><h2>This week's sample</h2><p class='lead'>Top of today's facilities edition, built from live data. Subscribers get the full list with details.</p>" + sample + "</div></section>" if sample else ""}
<section><div class="wrap"><h2>What a brief is not</h2><p class="lead">A brief is research from public data, not a promise of award. Most federal quotes require registration in SAM.gov. We may also supply government buyers ourselves; we never sell a brief entry on a solicitation we are bidding.</p></div></section>
""")
    pages["bid-support.html"] = page(cfg, "Bid Support", f"""
<div class="hero"><div class="wrap"><h1>Bid Support for one solicitation</h1>
<p>Send us the solicitation number. Within two business days you get everything needed to decide and quote.</p></div></div>
<section><div class="wrap"><div class="grid">
<div class="card"><h3>What you get</h3><ul class="check"><li>Requirements checklist: specifications, quantities, delivery, clauses and certifications the buyer asks for</li><li>Supplier options with sources and lead times</li><li>Landed-cost and margin worksheet</li><li>A quote package for you to review, sign and submit</li></ul></div>
<div class="card"><h3>Price</h3><div class="price">$149 <small>per solicitation</small></div><p>Paid upfront. If the solicitation is outside what we cover, we refund in full.</p>{btn(pl["bid_support"], "Start Bid Support")}</div>
</div><p class="note">You remain the offeror: you review and submit your own quote and make your own certifications.</p></div></section>
""")
    pages["about.html"] = page(cfg, "About", f"""
<section><div class="wrap"><h1>About {html.escape(cfg["brand"])}</h1>
<p class="lead">{html.escape(cfg["brand"])} runs a procurement research and sourcing business based in {html.escape(cfg["city"])}. We focus on ordinary commercial goods: the supplies and equipment government buyers order every day.</p>
<p class="lead">We do not handle weapons, ammunition, controlled military equipment or export-controlled products.</p></div></section>
""")
    pages["welcome.html"] = page(cfg, "Thank you", """
<section><div class="wrap"><h1>Thank you. Your order is confirmed.</h1>
<p class="lead">Your receipt is on its way by email. Briefs are delivered to the email address you used at checkout, normally within one business day. Bid Support starts when we receive your solicitation number by reply to the confirmation email.</p></div></section>
""")
    pages["terms.html"] = page(cfg, "Terms", f"""
<section><div class="wrap"><h1>Terms of service</h1>
<p>Briefs and Bid Support are research and preparation services based on public government data. They are not legal advice and do not guarantee any award. You are responsible for verifying solicitation details on SAM.gov, for your own registrations and certifications, and for any quote you submit.</p>
<p>Subscriptions renew monthly until cancelled; you can cancel any time and keep access until the end of the paid period. If we cannot deliver a purchased service, we refund it in full.</p>
<p>Questions: contact us at the address in the footer.</p></div></section>
""")
    pages["privacy.html"] = page(cfg, "Privacy", """
<section><div class="wrap"><h1>Privacy</h1>
<p>We collect only what we need to deliver what you buy: your name, email address, the edition you choose and any solicitation you send us. Card details are handled by our payment processor and never reach us. We do not sell or share your information. """ + ("This site counts page views with a cookie-free analytics service that stores no personal data and does not track you across sites." if (cfg.get("goatcounter_code") or cfg.get("cloudflare_beacon_token")) else "This site uses no tracking cookies or analytics scripts.") + """</p></div></section>
""")
    pages["finder.html"] = finder_page(cfg, opportunities or [])
    pages["guide.html"] = guide_page(cfg)
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    shutil.copy(HERE / "src" / "style.css", DIST / "style.css")
    for name, text in pages.items():
        (DIST / name).write_text(text, encoding="utf-8")
    base = (cfg.get("base_url") or "").rstrip("/")
    if base:
        urls = "".join(f"<url><loc>{html.escape(base)}/{n}</loc></url>" for n in sorted(pages) if n != "welcome.html")
        (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>', encoding="utf-8")
        (DIST / "robots.txt").write_text(f"User-agent: *\nDisallow: /welcome.html\nSitemap: {base}/sitemap.xml\n")
    check(DIST)
    return sorted(pages)


FINDER_FIELDS = ("title", "agency", "sub_tier", "psc", "psc_group", "set_aside", "pop_state", "deadline", "link")


def finder_rows(opps, today=None):
    import datetime as dt
    today = (today or dt.date.today()).isoformat()
    rows = []
    for o in opps:
        if (o.get("deadline") or "")[:10] < today:
            continue
        r = {k: (o.get(k) or "") for k in FINDER_FIELDS}
        r["title"] = re.sub(r"^\d{2}--", "", r["title"]).strip()[:120]
        r["buyer"] = r.pop("sub_tier") or r["agency"]
        r.pop("agency")
        r["deadline"] = r["deadline"][:10]
        rows.append(r)
    rows.sort(key=lambda r: r["deadline"])
    return rows


def finder_page(cfg, opps):
    rows = finder_rows(opps)
    data = json.dumps(rows, separators=(",", ":")).replace("</", "<\\/")
    count = len(rows)
    return page(cfg, "Free federal supply opportunity finder", f"""
<div class="hero"><div class="wrap"><h1>Free federal supply opportunity finder</h1>
<p>{count} open federal solicitations for commercial supplies, already screened: no services, weapons, controlled or export-restricted items, and no set-asides most small firms cannot claim. Filter by product group, delivery state or set-aside. Every row links to the official SAM.gov notice.</p></div></div>
<section><div class="wrap">
<div class="filters"><input id="q" type="search" placeholder="Keyword, e.g. paper, valve, toner" aria-label="Keyword">
<select id="grp" aria-label="Product group"><option value="">All product groups</option></select>
<select id="st" aria-label="Delivery state"><option value="">All delivery states</option></select>
<label><input id="sb" type="checkbox"> Small-business set-asides only</label></div>
<p class="note" id="n"></p>
<table id="t"><thead><tr><th>Due</th><th>Solicitation</th><th>Buyer</th><th>Product code</th><th>Set-aside</th><th>Delivery</th></tr></thead><tbody></tbody></table>
<p class="note">Data: SAM.gov Contract Opportunities public extract, refreshed by our daily screen. Always confirm details and amendments on the notice before quoting.</p>
</div></section>
<script>
const D={data};
const $=id=>document.getElementById(id);
const opt=(el,vals)=>vals.forEach(v=>{{const o=document.createElement("option");o.value=o.textContent=v;el.appendChild(o);}});
opt($("grp"),[...new Set(D.map(r=>r.psc_group))].filter(Boolean).sort());
opt($("st"),[...new Set(D.map(r=>r.pop_state))].filter(Boolean).sort());
function esc(s){{return s.replace(/[&<>"]/g,c=>({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));}}
function draw(){{const q=$("q").value.toLowerCase(),g=$("grp").value,s=$("st").value,sb=$("sb").checked;
const R=D.filter(r=>(!q||r.title.toLowerCase().includes(q))&&(!g||r.psc_group===g)&&(!s||r.pop_state===s)&&(!sb||/small/i.test(r.set_aside)));
$("n").textContent=R.length+" of "+D.length+" shown";
$("t").tBodies[0].innerHTML=R.map(r=>`<tr><td>${{r.deadline}}</td><td><a href="${{esc(r.link)}}" rel="noopener">${{esc(r.title)}}</a></td><td>${{esc(r.buyer)}}</td><td>${{esc(r.psc)}}</td><td>${{esc(r.set_aside||"None")}}</td><td>${{esc(r.pop_state)}}</td></tr>`).join("");}}
["q","grp","st","sb"].forEach(id=>$(id).addEventListener("input",draw));draw();
</script>
""", desc=f"Free, screened list of {count} open federal solicitations for commercial supplies, filterable by product group, state and small-business set-aside.")


def guide_page(cfg):
    return page(cfg, "How small suppliers find federal orders under $350,000", """
<section><div class="wrap"><h1>How small suppliers find federal orders under $350,000</h1>
<p class="lead">A practical guide for businesses that sell ordinary commercial goods and want to quote government buyers.</p>
<h2>1. Know the two thresholds</h2>
<p>Since October 1, 2025 the micro-purchase threshold is $15,000 and the simplified acquisition threshold is $350,000. Orders under $15,000 are often bought by government purchase card without a public posting. Orders up to $350,000 use simplified procedures, are usually reserved for small businesses when two or more can compete, and are typically posted on SAM.gov as a request for quotation.</p>
<h2>2. Register in SAM.gov, for free</h2>
<p>Registration in the System for Award Management is free. Most awards require an active registration and a Unique Entity ID. Be wary of anyone charging a fee to "register" you; the government does not.</p>
<h2>3. Search by product code, not only keywords</h2>
<p>Every notice carries a Product Service Code. Commercial supplies use four-digit numeric codes such as 7510 (office supplies) or 4510 (plumbing fixtures). Searching your codes finds notices whose titles never use your keywords.</p>
<h2>4. Read the traps before you price</h2>
<ul class="check"><li><b>Approved-source or qualified products lists</b>: only listed manufacturers or part numbers are acceptable.</li>
<li><b>Brand name only</b>: an "or equal" product will not be accepted unless the notice says so.</li>
<li><b>Drawings, first article testing or military specifications</b>: usually means manufacturing work, not resale.</li>
<li><b>Set-asides</b>: a notice set aside for 8(a), HUBZone or service-disabled veteran-owned firms is open only to certified firms.</li>
<li><b>Delivery terms</b>: "FOB destination" means you pay shipping to the delivery address; build it into the price.</li></ul>
<h2>5. Price from what similar orders sold for</h2>
<p>Award notices on SAM.gov show the winning amount for many past orders. The median and range for your product code is a better anchor than list price. Our <a href="finder.html">free finder</a> lists open notices; Bid Briefs add recent award ranges for each category.</p>
<h2>6. Quote what you can deliver</h2>
<p>Confirm stock and lead time with your supplier before quoting, include every required clause and representation, and submit before the stated time and time zone. A late quote is normally rejected.</p>
</div></section>
""", desc="Practical guide for small commercial suppliers: federal thresholds, free SAM.gov registration, product codes, red flags and pricing from past awards.")


BANNED = re.compile(r'\b(claude|anthropic|chatgpt|openai|lorem|todo|tbd|placeholder)\b(?!=")|\{\{', re.I)


def check(dist):
    for p in dist.glob("*.html"):
        text = p.read_text(encoding="utf-8")
        m = BANNED.search(text)
        if m:
            raise SystemExit(f"build check failed: {p.name} contains '{m.group(0)}'")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample")
    ap.add_argument("--opportunities", help="opportunities.json from the state branch, for the free finder")
    a = ap.parse_args()
    cfg = json.loads((HERE / "config.json").read_text())
    md = Path(a.sample).read_text(encoding="utf-8") if a.sample else None
    opps = json.loads(Path(a.opportunities).read_text())["items"] if a.opportunities else None
    print("built:", ", ".join(build(cfg, md, opps)))
