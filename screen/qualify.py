"""Compliance gate and opportunity scoring. Deterministic: same input, same result.

Every opportunity passes the compliance gate before it is stored or shown to a
client. Excluded items are never scored.
"""
import datetime as _dt
import re


def _days_until(deadline, today):
    try:
        d = _dt.date.fromisoformat(deadline[:10])
    except ValueError:
        return None
    return (d - today).days


def _contains(text, words):
    low = text.lower()
    hits = []
    for w in words:
        if re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?:s|es)?(?![a-z0-9])", low):
            hits.append(w)
    return hits


def gate(opp, policy):
    """Return (allowed, reasons). Hard exclusions only."""
    cats = policy["categories"]
    group = opp.get("psc_group", "")
    reasons = []
    if not group or not group[:1].isalnum():
        reasons.append("no product classification")
    elif not group[:1].isdigit():
        reasons.append("service, not a product (out of scope for resale)")
    elif group in cats["always_excluded_groups"]:
        reasons.append(f"excluded category {group}")
    elif group not in cats["tier1"] and group not in cats["tier2"]:
        reasons.append(f"category {group} not in target list")
    blocked = _contains(opp.get("title", "") + " " + opp.get("description", ""), policy["blocked_keywords"])
    if blocked:
        reasons.append("blocked terms: " + ", ".join(blocked))
    if opp.get("set_aside_code", "") in policy["eligibility"]["unclaimable_set_asides"]:
        reasons.append(f"set-aside we cannot claim ({opp.get('set_aside_code')})")
    return (not reasons), reasons


def score(opp, policy, today):
    """0-100 fit score plus the factors behind it, for an allowed opportunity."""
    cats = policy["categories"]
    q = policy["qualification"]
    s, factors = 30, []
    group = opp["psc_group"]
    if group in cats["tier1"]:
        s += 20
        factors.append("generic commercial category (+20)")
    else:
        factors.append("part-number-specific category; needs traceable sourcing (+0)")
    days = _days_until(opp.get("deadline", ""), today)
    if days is None:
        s -= 10
        factors.append("deadline unreadable (-10)")
    elif days < q["min_days_to_deadline"]:
        s -= 25
        factors.append(f"only {days} days to deadline (-25)")
    elif days <= 30:
        s += 10
        factors.append(f"{days} days to deadline (+10)")
    else:
        s += 5
        factors.append(f"{days} days to deadline (+5)")
    if opp.get("set_aside_code") in ("SBA", "SBP"):
        s += 20
        factors.append("small-business set-aside (+20)")
    elif opp.get("set_aside_code") in ("", "NONE"):
        factors.append("open to all sizes (+0)")
    if opp.get("pop_state") == q["home_state"]:
        s += 10
        factors.append("delivery in Illinois (+10)")
    caution = _contains(opp.get("title", "") + " " + opp.get("description", ""), policy["caution_keywords"])
    if caution:
        s -= 15
        factors.append("caution terms: " + ", ".join(caution) + " (-15)")
    text = opp.get("description", "").lower()
    if "proposed procurement for nsn" in text:
        s -= 10
        factors.append("DLA stock-numbered part: must match the approved manufacturer part (-10)")
    if "all responsible sources may submit" in text:
        s += 5
        factors.append("open to all responsible sources (+5)")
    if len(opp.get("description", "")) < 80:
        s -= 5
        factors.append("thin description; read the attachments (-5)")
    return max(0, min(100, s)), factors, days


def dedupe(opps):
    """One record per solicitation: amendments repost the same solicitation
    under new notice ids. Keep the most recently posted."""
    best = {}
    for o in opps:
        key = (o.get("solicitation_number") or o["id"]).upper().replace("-", "") + "|" + o.get("title", "").upper()
        if key not in best or o.get("posted", "") > best[key].get("posted", ""):
            best[key] = o
    return list(best.values())


def qualify_all(opps, policy, today):
    kept, rejected = [], 0
    for o in dedupe(opps):
        ok, _ = gate(o, policy)
        if not ok:
            rejected += 1
            continue
        sc, factors, days = score(o, policy, today)
        if sc < policy["qualification"]["min_score_to_keep"]:
            rejected += 1
            continue
        o = dict(o, score=sc, factors=factors, days_to_deadline=days)
        kept.append(o)
    kept.sort(key=lambda o: (-o["score"], o["deadline"], o["id"]))
    return kept[: policy["qualification"]["max_opportunities_stored"]], rejected
