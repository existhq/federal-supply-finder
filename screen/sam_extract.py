"""SAM.gov Contract Opportunities public data extract (no API key needed).

GSA publishes the full opportunities file daily as a public CSV. We stream it,
keep open solicitations and recent award notices, and drop everything else.
Source: https://sam.gov/data-services (Contract Opportunities > datagov).
"""
import csv
import io
import re
import statistics
import urllib.request

EXTRACT_URL = ("https://s3.amazonaws.com/falextracts/Contract%20Opportunities/"
               "datagov/ContractOpportunitiesFullCSV.csv")
SOLICITATION_TYPES = {"Solicitation", "Combined Synopsis/Solicitation"}

csv.field_size_limit(2 ** 31 - 1)


def open_extract(url=EXTRACT_URL, timeout=300):
    req = urllib.request.Request(url, headers={"User-Agent": "procurement-ops/1.0"})
    resp = urllib.request.urlopen(req, timeout=timeout)
    return io.TextIOWrapper(resp, encoding="utf-8", errors="replace", newline="")


def _money(text):
    try:
        return float(str(text).replace("$", "").replace(",", "").strip())
    except ValueError:
        return None


def public_link(link):
    """SAM's extract gives logged-in workspace URLs; the public notice page needs no login."""
    link = link.strip()
    m = re.search(r"/workspace/contract/opp/([0-9a-f]{32})/view", link)
    return f"https://sam.gov/opp/{m.group(1)}/view" if m else link


def normalize(row):
    psc = (row.get("ClassificationCode") or "").strip().upper()
    return {
        "id": row.get("NoticeId", "").strip(),
        "title": (row.get("Title") or "").strip()[:300],
        "solicitation_number": (row.get("Sol#") or "").strip(),
        "agency": (row.get("Department/Ind.Agency") or "").strip(),
        "sub_tier": (row.get("Sub-Tier") or "").strip(),
        "office": (row.get("Office") or "").strip(),
        "posted": (row.get("PostedDate") or "")[:10],
        "type": (row.get("BaseType") or "").strip(),
        "set_aside_code": (row.get("SetASideCode") or "").strip(),
        "set_aside": (row.get("SetASide") or "").strip(),
        "deadline": (row.get("ResponseDeadLine") or "").strip(),
        "naics": (row.get("NaicsCode") or "").strip(),
        "psc": psc,
        "psc_group": psc[:2],
        "pop_state": (row.get("PopState") or "").strip(),
        "pop_city": (row.get("PopCity") or "").strip(),
        "active": (row.get("Active") or "").strip() == "Yes",
        "award_date": (row.get("AwardDate") or "")[:10],
        "award_amount": _money(row.get("Award$") or ""),
        "awardee": (row.get("Awardee") or "").strip()[:200],
        "contact_name": (row.get("PrimaryContactFullname") or "").strip(),
        "contact_email": (row.get("PrimaryContactEmail") or "").strip(),
        "link": public_link(row.get("Link") or ""),
        "description": " ".join((row.get("Description") or "").split())[:1200],
    }


def scan(stream, today, award_since):
    """Return (open_solicitations, recent_awards) from the extract stream.

    today and award_since are YYYY-MM-DD strings.
    """
    open_items, awards = [], []
    for row in csv.DictReader(stream):
        base = (row.get("BaseType") or "").strip()
        if base in SOLICITATION_TYPES:
            if (row.get("Active") or "") != "Yes":
                continue
            deadline = (row.get("ResponseDeadLine") or "")[:10]
            if not deadline or deadline <= today:
                continue
            open_items.append(normalize(row))
        elif base == "Award Notice":
            if (row.get("AwardDate") or "")[:10] >= award_since:
                rec = normalize(row)
                if rec["award_amount"] and rec["award_amount"] > 0:
                    awards.append(rec)
    return open_items, awards


def award_benchmarks(awards, max_amount=350000):
    """Per PSC group: count, median and quartiles of award value, top awardees.

    Only awards at or under the simplified acquisition threshold are used, which
    is the size of work this company can realistically pursue.
    """
    groups = {}
    for a in awards:
        if a["award_amount"] > max_amount or not a["psc_group"]:
            continue
        groups.setdefault(a["psc_group"], []).append(a)
    out = {}
    for g, items in groups.items():
        values = sorted(x["award_amount"] for x in items)
        counts = {}
        for x in items:
            if x["awardee"]:
                counts[x["awardee"]] = counts.get(x["awardee"], 0) + 1
        top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
        q = statistics.quantiles(values, n=4) if len(values) >= 4 else [values[0], statistics.median(values), values[-1]]
        out[g] = {
            "awards": len(values),
            "median_usd": round(statistics.median(values), 2),
            "p25_usd": round(q[0], 2),
            "p75_usd": round(q[-1], 2),
            "distinct_awardees": len(counts),
            "top_awardees": [{"name": n, "awards": c} for n, c in top],
        }
    return out
