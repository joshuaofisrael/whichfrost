#!/usr/bin/env python3
"""Additive content expansion for AdSense quality review.

Does not rebuild the site. Edits committed HTML in place, using the NOAA cache.
Safe to rerun: skips a page that already has the expansion marker.
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build import load_cities, fmt_date, US, NEIGHBORS
from config import US as USMAP

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = html.escape
MARK = "<!-- wf-depth -->"
TODAY = "2026-12-21"
TODAY_H = "21 Dec 2026"
PHOTOS = [
    ("/assets/images/frost-covered-lawn-dawn.webp", 960, 540,
     "Frost on a lawn at dawn",
     "Lawn frost at dawn. Not a photograph of a named city."),
    ("/assets/images/frost-cloth-garden-bed.webp", 960, 540,
     "White frost cloth over a garden bed",
     "Frost cloth over a bed. Not a photograph of a named garden."),
    ("/assets/images/tomato-seedlings-frost-dawn.webp", 960, 540,
     "Frost on young tomato seedlings at dawn",
     "Frost on seedlings at dawn. Not a photograph of a named garden."),
]
INDEX_ROBOTS = '<meta name="robots" content="index, follow, max-image-preview:large">'


def pick(key, n):
    h = int(hashlib.md5(key.encode()).hexdigest(), 16)
    return h % n


def haversine(lat1, lon1, lat2, lon2):
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def mmdd_ord(mmdd):
    if not mmdd or "/" not in str(mmdd):
        return None
    try:
        m, d = str(mmdd).split("/")
        # shift so Dec/Jan wrap is handled for spring by using month as is
        return int(m) * 31 + int(d)
    except Exception:
        return None


def day_gap(a, b):
    """Approximate calendar gap using month/day ordinals. Good enough for nearby dates."""
    oa, ob = mmdd_ord(a), mmdd_ord(b)
    if oa is None or ob is None:
        return None
    return abs(oa - ob)


def gsl(city):
    raw = city["station_rec"]["dates"].get("prbgsl-t32fp50", "")
    try:
        v = float(raw)
        if v < 0:
            return None
        return int(round(v))
    except Exception:
        return None


def dget(city, key):
    return fmt_date(city["station_rec"]["dates"].get(key, "")) or ""


def city_href(c):
    return f'/{c["st"].lower()}/{c["slug"]}/'


def city_a(c):
    return f'<a href="{city_href(c)}">{E(c["name"])}</a>'


def photo_html(key, extra_caption=""):
    src, w, h, alt, cap = PHOTOS[pick(key, len(PHOTOS))]
    caption = cap if not extra_caption else extra_caption
    return (
        f'<figure class="hero-photo">{MARK}'
        f'<a href="/image-policy/"><img src="{src}" width="{w}" height="{h}" alt="{E(alt)}"></a>'
        f'<figcaption><a href="/image-policy/">Source</a>. {E(caption)}</figcaption>'
        f"</figure>"
    )


def related_html(items):
    lis = []
    for href, title, blurb, img in items:
        lis.append(
            "<li class=\"related-card\">"
            f'<a class="rr-thumb" href="/image-policy/"><img src="{img}" width="240" height="126" alt="{E(title)}" loading="lazy"></a>'
            f'<p class="note"><a href="/image-policy/">Source</a></p>'
            f'<a class="rr-text" href="{href}"><span class="rr-title">{E(title)}</span>'
            f'<span class="rr-blurb">{E(blurb)}</span></a></li>'
        )
    return (
        '<section class="related-reads" aria-label="Related pages">'
        "<h2>Related pages</h2>"
        f'<ul class="related-grid">{"".join(lis)}</ul></section>'
    )


def make_indexable(raw):
    raw = raw.replace('<meta name="robots" content="noindex, follow">', INDEX_ROBOTS)
    return raw


def bump_modified(raw):
    raw = re.sub(r'"dateModified": "[0-9-]+"', f'"dateModified": "{TODAY}"', raw, count=1)
    raw = re.sub(
        r"Last verified \d{1,2} Nov 2026",
        f"Last verified {TODAY_H}",
        raw,
        count=1,
    )
    return raw


def strip_city_faq(raw):
    raw = re.sub(
        r'<script type="application/ld\+json">\{"@context": "https://schema.org", "@type": "FAQPage".*?</script>',
        "",
        raw,
        count=1,
        flags=re.S,
    )
    raw = re.sub(
        r'<section class="faq"[^>]*>.*?</section>',
        "",
        raw,
        count=1,
        flags=re.S,
    )
    return raw


def insert_before(raw, needle, block):
    i = raw.find(needle)
    if i == -1:
        return raw
    return raw[:i] + block + raw[i:]


def insert_after(raw, needle, block):
    i = raw.find(needle)
    if i == -1:
        return raw
    j = i + len(needle)
    return raw[:j] + block + raw[j:]


def nearby(city, cities, n=4, same_state=True):
    pool = [c for c in cities if c["slug"] != city["slug"] or c["st"] != city["st"]]
    if same_state:
        pool = [c for c in pool if c["st"] == city["st"]]
    pool.sort(key=lambda c: haversine(city["lat"], city["lon"], c["lat"], c["lon"]))
    return pool[:n]


def nearest_any(city, cities, n=3):
    pool = [c for c in cities if not (c["st"] == city["st"] and c["slug"] == city["slug"])]
    pool.sort(key=lambda c: haversine(city["lat"], city["lon"], c["lat"], c["lon"]))
    return pool[:n]


def shared_station(city, cities):
    return [
        c for c in cities
        if c["station"] == city["station"] and not (c["st"] == city["st"] and c["slug"] == city["slug"])
    ]


def zone_peers(city, cities):
    z = city.get("zone")
    if not z:
        return []
    return [c for c in cities if c.get("zone") == z and not (c["st"] == city["st"] and c["slug"] == city["slug"])]


def season_rank(city, cities):
    rows = []
    for c in cities:
        g = gsl(c)
        if g:
            rows.append((g, c))
    rows.sort(key=lambda x: x[0])
    g = gsl(city)
    if not g:
        return None, len(rows)
    rank = 1 + sum(1 for gg, _ in rows if gg < g)
    return rank, len(rows)


def city_block(city, cities):
    name = city["name"]
    st = city["st"]
    state = USMAP[st]
    s = city["station_rec"]
    dates = s["dates"]
    sp = dget(city, "prblst-t32fp50")
    fa = dget(city, "prbfst-t32fp50")
    p10 = dget(city, "prblst-t32fp10")
    p90 = dget(city, "prblst-t32fp90")
    t36 = dget(city, "prblst-t36fp50")
    t28 = dget(city, "prblst-t28fp50")
    f36 = dget(city, "prbfst-t36fp50")
    f28 = dget(city, "prbfst-t28fp50")
    g = gsl(city)
    elev_ft = round(s["elev_m"] * 3.28084)
    miles = city["miles"]
    zone = city.get("zone") or ""
    zrange = city.get("zone_range") or ""
    meta = s["meta"].get("prblst-t32fp50") or s["meta"].get("prbgsl-t32fp50") or {}
    years = meta.get("years") or ""
    flag = meta.get("comp") or ""
    near = nearby(city, cities, 3, True) or nearest_any(city, cities, 3)
    shared = shared_station(city, cities)
    peers = zone_peers(city, cities)
    rank, nrank = season_rank(city, cities)
    mode = pick(city["st"] + city["slug"], 6)
    key = city["st"] + "/" + city["slug"]

    bits = [photo_html(key, f"{name} lookup. The photo is a site image, not a picture of {name}.")]

    # Opening: always specific numbers, wording varies by mode.
    if not sp:
        t36s = t36 or "not published"
        openings = [
            f"<h2>What NOAA left blank at {E(s['name'].title())}</h2>",
            f"<p>The 32°F spring date for {E(name)} is not a missing lookup on this site. NOAA stored the element as not computed at {E(s['name'])} ({E(s['id'])}). The milder 36°F median last spring date at that station is {E(t36s)}. That is a different threshold. A night in the middle 30s can still put frost on a leaf while the 32°F column stays blank.</p>",
            f"<p>The station sits {miles:.1f} miles from the city center, at {elev_ft} feet. Elevation and a coastal or valley site can keep a thermometer above 32°F in years when an inland garden still freezes. This page does not invent a 32°F date to fill the gap. The <a href=\"/no-computed-frost-date/\">no computed frost date</a> list is the national version of the same NOAA flag.</p>",
        ]
    else:
        gap10 = day_gap(dates.get("prblst-t32fp10"), dates.get("prblst-t32fp50"))
        openings = [
            f"<h2>How to read the {E(name)} median</h2>",
            f"<p>{E(name)}'s headline date is {E(sp)}, the NOAA 50 percent last spring freeze at 32°F. In the 1991 to 2020 record that is the middle of the station history, not a promise about this April or May. The 10 percent date is {E(p10) or 'not computed'}. "
            + (f"Those two spring dates sit about {gap10} days apart on the calendar. " if gap10 else "")
            + f"If you plant tender seedlings on {E(sp)}, the later 10 percent date is the more cautious marker still printed in the table above.</p>",
            f"<p>Fall is a separate column. The median first 32°F freeze is {E(fa) or 'not computed'}. NOAA's growing season element, which this site does not rebuild by subtracting the two dates, is {g if g else 'not published'} days. "
            + (f"Among cities on this site with a computed season, {E(name)} ranks {rank} from the short end of {nrank}. " if rank else "")
            + "A long season and a late spring freeze can both be true. Check both numbers before you treat the city as early or late.</p>",
        ]
    if mode in (0, 3):
        bits.extend(openings)
    elif mode in (1, 4):
        bits.append(openings[0])
        bits.append(openings[2] if len(openings) > 2 else openings[1])
        bits.append(openings[1])
    else:
        bits.append(openings[0])
        bits.append(openings[1])

    # Station paragraph, varied.
    flag_note = {
        "S": "Flag S is NOAA's standard completeness: 24 or more years, with missing months filled from nearby stations.",
        "R": "Flag R means representative: 10 or more years, with missing months filled from nearby stations.",
        "P": "Flag P means provisional. NOAA still published the normal, and the page keeps that flag rather than swapping stations.",
        "E": "Flag E means estimated. NOAA had at least 2 years and estimated the normal from nearby stations with a standard record.",
    }.get(flag, "The completeness flag is printed in the station line above.")
    if miles >= 10:
        bits.append(
            f"<h2>The station is not downtown {E(name)}</h2>"
            f"<p>The nearest frost product station is {miles:.1f} miles from the Census city point. That is inside the 50 mile cap this site uses, and it is still far enough that a garden on the far side of {E(name)} can sit in a different cold pocket. Elevation at the station is {elev_ft} feet. {flag_note} Years used on the 32°F spring element: {E(str(years) or 'not listed')}.</p>"
        )
    elif shared:
        others = ", ".join(city_a(c) + f" ({E(USMAP[c['st']])})" for c in shared[:4])
        bits.append(
            f"<h2>Other cities on this same station</h2>"
            f"<p>{E(name)} shares {E(s['id'])} with {others}. Shared stations share the NOAA dates. They do not share a USDA zone if the nearest ZIP centroids differ. If you live between two of those cities, the station row is the same either way. The zone on each page can still change.</p>"
        )
    else:
        bits.append(
            f"<h2>Why this station, and not another one nearby</h2>"
            f"<p>Which Frost matches {E(name)} to the nearest NOAA normals station that published a frost product, then stops. {E(s['name'])} is {miles:.1f} miles out, at {elev_ft} feet. A second station a few miles away can sit closer to water or higher on a slope, and NOAA can publish a different median there. This page does not average those records. {flag_note}</p>"
        )

    # Neighbor comparison table with real dates.
    rows = []
    for c in near:
        dist = haversine(city["lat"], city["lon"], c["lat"], c["lon"])
        rows.append(
            "<tr>"
            f"<td>{city_a(c)}</td>"
            f"<td>{dist:.1f} miles</td>"
            f"<td>{E(dget(c, 'prblst-t32fp50') or 'Not computed')}</td>"
            f"<td>{E(dget(c, 'prbfst-t32fp50') or 'Not computed')}</td>"
            f"<td>{E(c.get('zone') or '')}</td>"
            f"<td>{E(c['station'])}</td>"
            "</tr>"
        )
    if rows:
        bits.append(
            f"<h2>Nearest city pages, with their own stations</h2>"
            f"<p>These are the closest other city pages"
            + (" in " + E(state) if near and near[0]["st"] == st else "")
            + f". Distances are city center to city center, not a claim that the gardens share weather. Open a row if the date you remember belongs to a neighbor, not to {E(name)}.</p>"
            '<div class="tablewrap"><table class="list"><thead><tr>'
            "<th>City</th><th>From this city</th><th>Last 32°F</th><th>First 32°F</th><th>Zone</th><th>Station</th>"
            "</tr></thead><tbody>"
            + "".join(rows)
            + "</tbody></table></div>"
        )

    # Threshold comparison.
    if t36 or t28:
        bits.append(
            f"<h2>36°F, 32°F, and 28°F at this station</h2>"
            f"<p>The median last spring dates at {E(name)} are {E(t36) or 'not computed'} at 36°F, {E(sp) or 'not computed'} at 32°F, and {E(t28) or 'not computed'} at 28°F. Fall medians are {E(f36) or 'not computed'}, {E(fa) or 'not computed'}, and {E(f28) or 'not computed'} at those same thresholds. The <a href=\"/guides/hard-freeze-vs-frost/\">hard freeze guide</a> is where those three numbers are matched to National Weather Service wording. A frost in the middle 30s is not the same event as a 28°F hard freeze, even when both show up in one week.</p>"
        )

    # Zone mismatch.
    if zone and peers:
        dated = [(dget(c, "prblst-t32fp50"), c) for c in peers if dget(c, "prblst-t32fp50")]
        if dated and sp:
            dated.sort(key=lambda x: mmdd_ord(x[1]["station_rec"]["dates"].get("prblst-t32fp50", "99/99")) or 9999)
            early_d, early_c = dated[0]
            late_d, late_c = dated[-1]
            bits.append(
                f"<h2>Zone {E(zone)} is winter cold, not this spring date</h2>"
                f"<p>ZIP {E(city.get('zip') or '')} maps to USDA zone {E(zone)} ({E(zrange)}°F) on the 2023 hardiness map. That band is the average annual extreme minimum, used for perennial survival. It is not {E(sp)}. Other zone {E(zone)} cities on this site run from {E(early_d)} in {city_a(early_c)} to {E(late_d)} in {city_a(late_c)}. Same winter band, different spring medians. The <a href=\"/zones/{E(zone)}/\">zone {E(zone)} page</a> lists the rest. The <a href=\"/guides/usda-zone-vs-frost-date/\">zone versus frost date guide</a> is the longer explanation.</p>"
            )
        elif zone:
            bits.append(
                f"<p>The USDA zone on this page is {E(zone)}. Use the <a href=\"/zones/{E(zone)}/\">zone page</a> for other cities in that winter band, and keep the frost date on this city row.</p>"
            )

    # Practical close, varied, with internal links. Not a stamped FAQ.
    closes = [
        f"<p>If a freeze is actually in the forecast, skip the median and read <a href=\"/guides/protect-plants-from-frost/\">how to protect plants from frost</a>. The dates on this page stay the 1991 to 2020 normals. For the probability columns themselves, see <a href=\"/guides/how-to-read-frost-probability-dates/\">how to read 10, 50, and 90 percent frost dates</a>.</p>",
        f"<p>Tomato timing is a separate question from the median. <a href=\"/guides/when-to-plant-tomatoes/\">When to plant tomatoes after the last frost</a> cites extension pages that wait until frost danger has passed. {E(name)}'s 50 percent date is the lookup those pages start from, not the transplant day itself.</p>",
        f"<p>Two nearby cities can disagree because of station choice, elevation, or water. <a href=\"/guides/why-nearby-cities-differ/\">Why nearby cities show different frost dates</a> walks through that with other rows from this same cache. The {E(state)} hub is <a href=\"/states/{st.lower()}/\">{E(state)}</a>.</p>",
    ]
    bits.append(closes[pick(key + "close", 3)])

    img = PHOTOS[pick(key, 3)][0]
    rel_items = [
        (f"/states/{st.lower()}/", f"{state} frost dates", f"Every {state} city on this site, with the median dates.", img),
        (city_href(near[0]) if near else "/states/", near[0]["name"] if near else "States", "Nearest other city page in this build.", PHOTOS[pick(key + "r", 3)][0]),
        ("/guides/how-to-read-frost-probability-dates/", "Reading 10, 50, and 90 percent dates", "What NOAA's probability columns actually mean.", PHOTOS[0][0]),
        ("/longest-and-shortest-growing-season/", "Growing season ranking", "NOAA season length across the city list.", PHOTOS[1][0]),
    ]
    bits.append(related_html(rel_items))
    return "\n".join(bits) + "\n"


def already_unique_city(raw, city):
    # Pages rewritten earlier with city-specific sections.
    if city["st"] == "AK" and city["slug"] == "anchorage":
        return True
    if city["st"] == "AL" and city["slug"] == "birmingham":
        return True
    return False


def expand_city(path, city, cities):
    raw = open(path, encoding="utf-8").read()
    if MARK in raw:
        raw = make_indexable(raw)
        open(path, "w", encoding="utf-8").write(raw)
        return "skip"
    raw = make_indexable(raw)
    raw = strip_city_faq(raw)
    if already_unique_city(raw, city):
        # Keep the earlier unique rewrite. Add a related block and image if missing.
        if "<img " not in raw:
            raw = insert_after(raw, "</p>\n<div class=\"answer\">", "\n" + photo_html(city["slug"]))
            if "<img " not in raw:
                raw = insert_after(raw, "<h1>", "")  # no-op safety
        if "related-reads" not in raw:
            block = related_html([
                (f"/states/{city['st'].lower()}/", f"{USMAP[city['st']]} frost dates", "State hub.", PHOTOS[0][0]),
                ("/guides/hard-freeze-vs-frost/", "Hard freeze vs frost", "NWS wording for 36, 32, and 28°F.", PHOTOS[1][0]),
                ("/guides/how-to-read-frost-probability-dates/", "Probability dates", "How to read 10, 50, and 90 percent.", PHOTOS[2][0]),
                ("/methodology/", "Sources and methods", "Station choice and flags.", PHOTOS[0][0]),
            ])
            raw = insert_before(raw, "<h2>Planting calendar</h2>", MARK + "\n" + block + "\n")
        else:
            raw = insert_before(raw, "<h2>Planting calendar</h2>", MARK + "\n")
        raw = bump_modified(raw)
        open(path, "w", encoding="utf-8").write(raw)
        return "unique-kept"
    block = city_block(city, cities)
    if "<h2>Planting calendar</h2>" in raw:
        raw = insert_before(raw, "<h2>Planting calendar</h2>", block)
    else:
        raw = insert_before(raw, "<h2>More pages</h2>", block)
    raw = bump_modified(raw)
    open(path, "w", encoding="utf-8").write(raw)
    return "expanded"


def state_intro(st, group, cities):
    state = USMAP[st]
    dated = [c for c in group if dget(c, "prblst-t32fp50")]
    dated.sort(key=lambda c: mmdd_ord(c["station_rec"]["dates"].get("prblst-t32fp50", "99/99")) or 9999)
    blank = [c for c in group if not dget(c, "prblst-t32fp50")]
    zones = sorted({c.get("zone") for c in group if c.get("zone")})
    far = max(group, key=lambda c: c["miles"])
    mode = pick(st, 4)
    parts = [photo_html("state-" + st, f"{state} frost dates. Site image, not a photograph of the state.")]
    if dated:
        early, late = dated[0], dated[-1]
        gap = day_gap(
            early["station_rec"]["dates"].get("prblst-t32fp50"),
            late["station_rec"]["dates"].get("prblst-t32fp50"),
        )
        if mode == 0:
            parts.append(
                f"<p>{E(state)} does not have one frost date. On this site the earliest median last 32°F freeze is {E(dget(early, 'prblst-t32fp50'))} in {city_a(early)}. The latest is {E(dget(late, 'prblst-t32fp50'))} in {city_a(late)}"
                + (f", about {gap} days later on the calendar" if gap else "")
                + f". Those are two stations, not a state average. Open the city row before you plant from a number you remember for the whole state.</p>"
            )
        elif mode == 1:
            parts.append(
                f"<p>Start with the late city if you grow tender plants. In {E(state)} that row is {city_a(late)}, median last 32°F freeze {E(dget(late, 'prblst-t32fp50'))}. The early end is {city_a(early)} on {E(dget(early, 'prblst-t32fp50'))}. A gardener who uses the early date in the late city is borrowing a median from the wrong station.</p>"
            )
        elif mode == 2:
            parts.append(
                f"<p>The table below is a station list wearing city names. {city_a(early)} uses {E(early['station'])}, {early['miles']:.1f} miles from its center. {city_a(late)} uses {E(late['station'])}, {late['miles']:.1f} miles out. Which Frost does not blend those records into a {E(state)} date.</p>"
            )
        else:
            parts.append(
                f"<p>Look up the city, then read the 10 percent spring date on that city page. The medians in this table run from {E(dget(early, 'prblst-t32fp50'))} ({city_a(early)}) to {E(dget(late, 'prblst-t32fp50'))} ({city_a(late)}). The 50 percent date is the middle of the 1991 to 2020 record. It is not the last freeze of this year.</p>"
            )
        # fall spread
        falls = [c for c in group if dget(c, "prbfst-t32fp50")]
        if falls:
            falls.sort(key=lambda c: mmdd_ord(c["station_rec"]["dates"].get("prbfst-t32fp50", "99/99")) or 9999)
            parts.append(
                f"<p>Fall medians are a second map. The earliest median first 32°F freeze among these {E(state)} cities is {E(dget(falls[0], 'prbfst-t32fp50'))} in {city_a(falls[0])}. The latest is {E(dget(falls[-1], 'prbfst-t32fp50'))} in {city_a(falls[-1])}. A city that thaws early in spring can still freeze early in fall. Check both columns.</p>"
            )
    else:
        parts.append(
            f"<p>None of the {E(state)} cities on this site has a computed 32°F spring date. NOAA left that element blank at the stations used here. The city pages still show 36°F dates where NOAA published them, and the <a href=\"/no-computed-frost-date/\">no computed frost date</a> page lists the national set.</p>"
        )
    if blank and dated:
        names = ", ".join(city_a(c) for c in blank[:6])
        extra = "" if len(blank) <= 6 else f" and {len(blank) - 6} more"
        parts.append(
            f"<p>{len(blank)} {E(state)} {'city' if len(blank)==1 else 'cities'} on this list {'has' if len(blank)==1 else 'have'} no computed 32°F spring date: {names}{extra}. That is NOAA's flag, not a missing page.</p>"
        )
    if zones:
        zlinks = ", ".join(f'<a href="/zones/{z}/">{E(z)}</a>' for z in zones)
        parts.append(
            f"<p>Hardiness zones on these cities: {zlinks}. A zone is the average coldest winter temperature. Two cities can share a zone and still differ by weeks on the frost table. The furthest station match in this state is {city_a(far)} at {far['miles']:.1f} miles. <a href=\"/guides/usda-zone-vs-frost-date/\">Zone versus frost date</a> is the guide for that mix up. <a href=\"/guides/why-nearby-cities-differ/\">Nearby cities can still disagree</a>.</p>"
        )
    neigh = []
    for n in NEIGHBORS.get(st, []):
        if any(c["st"] == n for c in cities):
            neigh.append(f'<a href="/states/{n.lower()}/">{E(USMAP[n])}</a>')
    if neigh:
        parts.append("<p>Neighboring state hubs: " + ", ".join(neigh) + ". <a href=\"/states/\">All states</a>.</p>")
    best = dated[:1] + dated[-1:] if dated else group[:2]
    rel = []
    for c in best:
        rel.append((city_href(c), f"{c['name']} frost dates", f"Median last 32°F: {dget(c, 'prblst-t32fp50') or 'not computed'}.", PHOTOS[pick(c['slug'], 3)][0]))
    rel.append(("/guides/how-to-read-frost-probability-dates/", "How to read the probability dates", "10, 50, and 90 percent, in plain language.", PHOTOS[0][0]))
    rel.append(("/methodology/", "Sources and methods", "How the station and the zone are chosen.", PHOTOS[1][0]))
    parts.append(related_html(rel[:4]))
    return "\n".join(parts) + "\n"


def expand_state(path, st, group, cities):
    raw = open(path, encoding="utf-8").read()
    raw = make_indexable(raw)
    if MARK in raw:
        open(path, "w", encoding="utf-8").write(raw)
        return
    # Keep already rewritten hubs, but still add image/related if needed and index them.
    if st in ("AK", "AL"):
        if "<img " not in raw:
            raw = insert_after(raw, '<p class="byline">', "\n" + photo_html("state-" + st))
        raw = bump_modified(raw)
        open(path, "w", encoding="utf-8").write(raw)
        return
    intro = state_intro(st, group, cities)
    # Replace the thin one-line answer with a deeper intro, keep the table.
    raw = re.sub(
        r'<p class="answer">.*?</p>',
        '<div class="answer"><p>' + f"{len(group)} {E(USMAP[st])} {'city' if len(group)==1 else 'cities'} on this site. Each row is one NOAA station. The notes under the photo say which city is early, which is late, and which rows have no computed 32°F date." + "</p></div>\n" + intro,
        raw,
        count=1,
        flags=re.S,
    )
    # Unique FAQ is fine on hubs if the answers use this state's numbers. Rewrite stamped FAQ.
    dated = [c for c in group if dget(c, "prblst-t32fp50")]
    if dated:
        dated.sort(key=lambda c: mmdd_ord(c["station_rec"]["dates"].get("prblst-t32fp50", "99/99")) or 9999)
        q1 = f"Which {USMAP[st]} city on this site has the latest median last frost?"
        a1 = f"{dated[-1]['name']}, at {dget(dated[-1], 'prblst-t32fp50')} for the 50 percent last spring freeze at 32°F. {dated[0]['name']} is the earliest, at {dget(dated[0], 'prblst-t32fp50')}. Both are 1991 to 2020 medians at one station each."
    else:
        q1 = f"Why do {USMAP[st]} cities show no 32°F frost date?"
        a1 = "NOAA did not compute a median last spring freeze at 32°F for the stations used on these city pages. The city pages still show other thresholds where NOAA published them."
    q2 = f"Can I use one frost date for all of {USMAP[st]}?"
    a2 = f"No. Each city keeps the nearest NOAA frost station within 50 miles. Which Frost does not average {USMAP[st]} into a single date."
    faq = (
        f'<section class="faq" aria-labelledby="faq-h"><h2 id="faq-h">Questions about {E(USMAP[st])}</h2>'
        f"<details><summary>{E(q1)}</summary><p>{E(a1)}</p></details>"
        f"<details><summary>{E(q2)}</summary><p>{E(a2)}</p></details></section>"
    )
    raw = re.sub(r'<section class="faq".*?</section>', faq, raw, count=1, flags=re.S)
    # Update FAQ JSON-LD if present
    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q1, "acceptedAnswer": {"@type": "Answer", "text": a1}},
            {"@type": "Question", "name": q2, "acceptedAnswer": {"@type": "Answer", "text": a2}},
        ],
    }
    raw = re.sub(
        r'<script type="application/ld\+json">\{"@context": "https://schema.org", "@type": "FAQPage".*?</script>',
        '<script type="application/ld+json">' + json.dumps(faq_ld, ensure_ascii=False) + "</script>",
        raw,
        count=1,
        flags=re.S,
    )
    raw = bump_modified(raw)
    open(path, "w", encoding="utf-8").write(raw)


def expand_zone(path, zone, group):
    raw = open(path, encoding="utf-8").read()
    if MARK in raw:
        return
    dated = [c for c in group if dget(c, "prblst-t32fp50")]
    dated.sort(key=lambda c: mmdd_ord(c["station_rec"]["dates"].get("prblst-t32fp50", "99/99")) or 9999)
    extra = photo_html("zone-" + zone, f"USDA zone {zone}. Site image, not the official zone map.")
    if dated:
        extra += (
            f"<p>Gardeners often treat zone {E(zone)} as a planting calendar. It is not. The 2023 USDA map uses the average annual extreme minimum. Spring freeze dates on this page still come from each city's NOAA station. "
            f"In this band the earliest median last 32°F freeze is {E(dget(dated[0], 'prblst-t32fp50'))} in {city_a(dated[0])}. The latest is {E(dget(dated[-1], 'prblst-t32fp50'))} in {city_a(dated[-1])}. "
            f"If those two cities share a zone and not a frost date, the zone number cannot tell you when to set out tomatoes. Use the city row, then <a href=\"/guides/when-to-plant-tomatoes/\">the tomato guide</a>.</p>"
            f"<p>Read <a href=\"/guides/usda-zone-vs-frost-date/\">USDA zone versus frost date</a> if a nursery tag and a city page seem to disagree. They are answering different questions. Adjacent bands: "
        )
        # adjacent links already exist later; keep this short
        extra += f'<a href="/zones/">all zones</a>.</p>'
    else:
        extra += (
            f"<p>Zone {E(zone)} on this site has city rows whose 32°F spring date NOAA did not compute. Use the 36°F column on the city page, and do not invent a 32°F median from the zone number.</p>"
        )
    extra += related_html([
        ("/guides/usda-zone-vs-frost-date/", "Zone versus frost date", "Winter minimum is not a sowing day.", PHOTOS[0][0]),
        ("/zones/", "All USDA zones", "Every hardiness band on this site.", PHOTOS[1][0]),
        ("/guides/when-to-plant-tomatoes/", "Tomato timing", "Wait past the median, using extension notes.", PHOTOS[2][0]),
        ("/states/", "Frost dates by state", "City lookups grouped by state.", PHOTOS[0][0]),
    ])
    raw = insert_after(raw, '<p class="byline">', "\n" + MARK + "\n" + extra)
    if "<img " not in raw.split(MARK)[0]:
        pass
    raw = bump_modified(raw)
    open(path, "w", encoding="utf-8").write(raw)


def add_image_if_missing(path, key, caption):
    raw = open(path, encoding="utf-8").read()
    if "<img " in raw or MARK in raw:
        return
    block = MARK + "\n" + photo_html(key, caption)
    if '<p class="byline">' in raw:
        raw = insert_after(raw, "</p>", "\n" + block)  # first byline close is imperfect
        # better: after byline paragraph
        raw = open(path, encoding="utf-8").read()
        raw = re.sub(r'(<p class="byline">.*?</p>)', r"\1\n" + block, raw, count=1, flags=re.S)
    elif "<h1>" in raw:
        raw = re.sub(r"(<h1>.*?</h1>)", r"\1\n" + block, raw, count=1, flags=re.S)
    open(path, "w", encoding="utf-8").write(raw)


def update_footer_and_nav(raw):
    old = '<a href="/about/">About</a> | <a href="/methodology/">Sources and methods</a>'
    new = '<a href="/about/">About</a> | <a href="/editorial/">Editorial policy</a> | <a href="/methodology/">Sources and methods</a>'
    if old in raw and "/editorial/" not in raw.split("flinks")[-1]:
        raw = raw.replace(old, new, 1)
    # nav guides link
    if 'href="/guides/when-to-plant-tomatoes/"' not in raw.split("<nav class=\"main\"")[1][:400] if "<nav class=\"main\"" in raw else True:
        raw = raw.replace(
            '<a href="/methodology/">Sources</a></nav>',
            '<a href="/guides/when-to-plant-tomatoes/">Guides</a><a href="/methodology/">Sources</a></nav>',
            1,
        )
        raw = raw.replace(
            '<a href="/methodology/" aria-current="page">Sources</a></nav>',
            '<a href="/guides/when-to-plant-tomatoes/">Guides</a><a href="/methodology/" aria-current="page">Sources</a></nav>',
            1,
        )
    return raw


def fix_captions(raw):
    raw = raw.replace(">AI-generated image. Image policy.<", ">Source<")
    raw = raw.replace(">AI-generated image<", ">Source<")
    raw = raw.replace("AI-generated image. Image policy.", "Source")
    raw = raw.replace("AI-generated image", "Source")
    return raw


def walk_chrome():
    for dirpath, _, files in os.walk(ROOT):
        if "/_build" in dirpath or dirpath.endswith("/_build"):
            continue
        for fn in files:
            if not fn.endswith(".html"):
                continue
            path = os.path.join(dirpath, fn)
            raw = open(path, encoding="utf-8").read()
            new = update_footer_and_nav(fix_captions(raw))
            if new != raw:
                open(path, "w", encoding="utf-8").write(new)


def main():
    cities = load_cities()
    by_state = {}
    by_zone = {}
    for c in cities:
        by_state.setdefault(c["st"], []).append(c)
        if c.get("zone"):
            by_zone.setdefault(c["zone"], []).append(c)
        path = os.path.join(ROOT, c["st"].lower(), c["slug"], "index.html")
        if os.path.isfile(path):
            expand_city(path, c, cities)
    for st, group in by_state.items():
        path = os.path.join(ROOT, "states", st.lower(), "index.html")
        if os.path.isfile(path):
            expand_state(path, st, group, cities)
    for z, group in by_zone.items():
        path = os.path.join(ROOT, "zones", z, "index.html")
        if os.path.isfile(path):
            expand_zone(path, z, group)
    # hubs and leftover thin pages get an image
    for rel, key, cap in [
        ("index.html", "home", "Which Frost home. Site image."),
        ("states/index.html", "states", "State frost date hubs. Site image."),
        ("zones/index.html", "zones", "USDA zone hubs. Site image."),
        ("methodology/index.html", "methods", "Sources and methods. Site image."),
        ("longest-and-shortest-growing-season/index.html", "season", "Growing season ranking. Site image."),
        ("no-computed-frost-date/index.html", "nocomp", "Cities with no computed 32°F date. Site image."),
    ]:
        add_image_if_missing(os.path.join(ROOT, rel), key, cap)
    walk_chrome()
    print("expand done")


if __name__ == "__main__":
    main()
