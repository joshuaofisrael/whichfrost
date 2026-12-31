#!/usr/bin/env python3
"""Structured lookup pages: ZIP first/last freeze, city first/last freeze, city planting.

All frost numbers come from the same NOAA station cache as the city pages.
ZIP pages use the zoned ZIP already matched to each city (nearest ZIP centroid
to the city center within 30 miles). They do not invent a frost date for a ZIP.
"""
import html
from config import (BRAND, US, PUBLISHED, PUBLISHED_H,
                    ZIP_PAGES_PUBLISHED, ZIP_PAGES_PUBLISHED_H,
                    PLANTING_PAGES_PUBLISHED, PLANTING_PAGES_PUBLISHED_H)

E = html.escape


def _import_build():
    # When build.py is run as a script it is __main__, not "build". Importing
    # "build" would load a second module with a separate SITEMAP list.
    import sys
    main = sys.modules.get("__main__")
    if main is not None and hasattr(main, "page") and hasattr(main, "SITEMAP"):
        return main
    import build as B
    return B


def _urls(B):
    return B.NOAA_HOME, B.NOAA_METHOD, B.CENSUS_POP, B.PHZM, B.PRISM


def spring_table_only(dates):
    B = _import_build()
    def row(label, prefix):
        cells = "".join(f"<td>{E(B.cell(dates.get(prefix + p, '')))}</td>" for p in ("fp10", "fp50", "fp90"))
        return f"<tr><th scope=\"row\">{label}</th>{cells}</tr>"
    head = "<tr><th>Threshold</th><th>10 percent</th><th>50 percent</th><th>90 percent</th></tr>"
    return ("<div class=\"tablewrap\"><table class=\"list\"><caption>Last spring freeze. "
            "NOAA: the chance the last freeze is on or after this date.</caption>"
            f"<thead>{head}</thead><tbody>"
            + row("36°F", "prblst-t36") + row("32°F", "prblst-t32") + row("28°F", "prblst-t28")
            + "</tbody></table></div>")


def fall_table_only(dates):
    B = _import_build()
    def row(label, prefix):
        cells = "".join(f"<td>{E(B.cell(dates.get(prefix + p, '')))}</td>" for p in ("fp10", "fp50", "fp90"))
        return f"<tr><th scope=\"row\">{label}</th>{cells}</tr>"
    head = "<tr><th>Threshold</th><th>10 percent</th><th>50 percent</th><th>90 percent</th></tr>"
    return ("<div class=\"tablewrap\"><table class=\"list\"><caption>First fall freeze. "
            "NOAA: the chance the first freeze is on or before this date.</caption>"
            f"<thead>{head}</thead><tbody>"
            + row("36°F", "prbfst-t36") + row("32°F", "prbfst-t32") + row("28°F", "prbfst-t28")
            + "</tbody></table></div>")


def zip_index(cities):
    B = _import_build()
    noaa_home, _, _, _, prism = _urls(B)
    by_st = {}
    for c in cities:
        if not c.get("zip"):
            continue
        by_st.setdefault(c["st"], []).append(c)
    blocks = []
    for st in sorted(by_st, key=lambda s: US[s]):
        items = []
        for c in sorted(by_st[st], key=lambda x: x["zip"]):
            z = c["zip"]
            sp = B.spring50(c) or "not computed"
            items.append(
                f'<li><a href="/zip/{E(z)}/last-frost/">ZIP {E(z)}</a> '
                f'({E(c["name"])}: last 32°F {E(sp)}; '
                f'<a href="/zip/{E(z)}/first-frost/">first frost</a>)</li>')
        blocks.append(f'<h2>{E(US[st])}</h2><ul class="cols">{"".join(items)}</ul>')
    faqs = [
        ("How does a ZIP frost date work on Which Frost?",
         "Each ZIP page uses the NOAA station already matched to the large city whose nearest zoned ZIP centroid is that ZIP. The frost figures are that station's 1991 to 2020 normals. Which Frost does not invent a date for a backyard."),
        ("Why is my ZIP missing?",
         "This build lists the zoned ZIP attached to each city page (population at least 100,000, station within 50 miles). Smaller places are not in the ZIP list yet."),
    ]
    body = f'''<article class="prose wide"><h1>Frost dates by ZIP code</h1>
<p class="byline">By {BRAND}. Published {ZIP_PAGES_PUBLISHED_H}. Last verified {ZIP_PAGES_PUBLISHED_H}.</p>
<p class="answer">Open a ZIP for the median last spring freeze or the median first fall freeze at 32°F, from the NOAA station used for that ZIP's city page. Dates are 1991 to 2020 climate normals, not a forecast.</p>
<p>Each ZIP below is the zoned ZIP whose centroid is nearest a large city on this site. The station, distance, and full probability tables are on the ZIP pages. City planting notes are on each city's planting page.</p>
<p><a href="/states/">Browse by state</a>. <a href="/methodology/">How a station and ZIP are chosen</a>.</p>
{"".join(blocks)}
{B.faq_html(faqs)}
<p class="note">Source: <a href="{noaa_home}" rel="nofollow noopener">NOAA NCEI 1991 to 2020 climate normals</a>. Zones from <a href="{prism}" rel="nofollow noopener">PRISM ZIP tables</a>.</p>
</article>'''
    B.page("/zip/", "Frost dates by ZIP code | Which Frost",
           f"Last and first 32°F frost dates by ZIP for {len(cities)} large U.S. cities, from NOAA 1991 to 2020 normals.",
           body, [("/", "Home"), ("/zip/", "ZIP codes")],
           [B.article("Frost dates by ZIP code", "/zip/", published=ZIP_PAGES_PUBLISHED, modified=ZIP_PAGES_PUBLISHED),
            B.faq_ld(faqs)],
           nav_current="/zip/", lastmod=ZIP_PAGES_PUBLISHED)


def zip_last_frost_page(city, cities):
    B = _import_build()
    noaa_home, noaa_method, census_pop, phzm, prism = _urls(B)
    z = city.get("zip")
    if not z:
        return
    st, name, state = city["st"], city["name"], US[city["st"]]
    s = city["station_rec"]
    dates = s["dates"]
    label = B.station_label(s["name"])
    sid = s["id"]
    path = f"/zip/{z}/last-frost/"
    city_path = f"/{st.lower()}/{city['slug']}/"
    sp = B.spring50(city)
    p10 = B.fmt_date(dates.get("prblst-t32fp10", ""))
    zone = city.get("zone")
    dist = B.miles_text(city["miles"])
    title = f"Last frost date for ZIP {z}"
    if sp:
        desc = f"Median last 32°F freeze for ZIP {z} is {sp}, from NOAA 1991 to 2020 at {label}."
        lead = f"The median last spring freeze at 32°F for ZIP {E(z)} is {E(sp)}."
    else:
        desc = f"ZIP {z}: NOAA did not compute a 32°F last spring freeze at {label}. Other thresholds are on this page."
        lead = f"NOAA did not compute a median last spring freeze at 32°F for the station used for ZIP {E(z)}."
    if sp and p10:
        late = (f"NOAA's 10 percent spring date at 32°F is {p10}. Planting on the 50 percent date ({sp}) "
                "still leaves a later freeze possible in the 1991 to 2020 record. This page is not a forecast.")
    elif sp:
        late = f"The 50 percent date ({sp}) is a median for 1991 to 2020, not a promise that the last freeze is over."
    else:
        late = "Without a computed 32°F spring date, use a forecast for the next few nights, not this normals page."
    zone_html = (f'USDA zone <a href="/zones/{zone}/">{E(zone)}</a>.'
                 if zone else "No USDA zone is shown for this ZIP match.")
    faqs = [
        (f"What is the last frost date for ZIP {z}?",
         (f"The median last spring freeze at 32°F is {sp}." if sp else
          "NOAA did not compute a median last spring freeze at 32°F for this station.")
         + " Spring probability dates are the chance the last freeze is still to come on or after that day."),
        (f"Which weather station is used for ZIP {z}?",
         f"This ZIP is the zoned ZIP whose centroid is nearest {name}, {state} ({B.miles_text(city['zone_miles'])} from the city center). "
         f"Frost dates come from {label} ({sid}), {dist} from that city center. Which Frost does not invent a ZIP-only frost model."),
        (f"When is it safer to plant after the last frost in ZIP {z}?", late + " That is not agricultural advice."),
    ]
    sibs = [c for c in cities if c["st"] == st and c.get("zip") and c["zip"] != z]
    sibs.sort(key=lambda c: abs(int(c["zip"]) - int(z)) if c["zip"].isdigit() and z.isdigit() else 0)
    sib_html = ", ".join(
        f'<a href="/zip/{c["zip"]}/last-frost/">ZIP {E(c["zip"])}</a> ({E(c["name"])})'
        for c in sibs[:5]) or "none nearby on this site"
    body = f'''<article class="prose wide"><h1>Last frost date for ZIP {E(z)}</h1>
<p class="byline">By {BRAND}. Published {ZIP_PAGES_PUBLISHED_H}. Last verified {ZIP_PAGES_PUBLISHED_H}.</p>
<div class="answer"><p>{lead}</p>
<p>Station {E(label)} ({E(sid)}), {E(dist)} from the {E(name)} city center. {zone_html}</p>
<p>ZIP {E(z)} is the zoned ZIP whose centroid is nearest {E(name)}, {E(state)} ({E(B.miles_text(city["zone_miles"]))} away). The frost figures are that city's NOAA station product, not a separate ZIP model.</p></div>
<p class="note">These figures are 1991 to 2020 climate normals, not a forecast. A given year can freeze later. This is not agricultural advice.</p>
<h2>Spring freeze probability dates</h2>
<p>Thresholds are the minimum temperature. Spring 10 percent is later than the median; only a 10 percent chance the last freeze is still to come on or after that day.</p>
{spring_table_only(dates)}
<p class="note">Not computed means the file stores -9999 with measurement flag Y. Too rare to compute means -6666. Year round risk means -4444.</p>
<h2>Related lookups</h2>
<p>First fall freeze for this ZIP: <a href="/zip/{E(z)}/first-frost/">first frost date for ZIP {E(z)}</a>.
City page: <a href="{city_path}">{E(name)}, {E(state)} frost dates</a>.
Spring planting for that city: <a href="{city_path}planting/">planting dates in {E(name)}</a>.
City last-frost URL: <a href="{city_path}last-frost/">last frost in {E(name)}</a>.</p>
<p>Nearby ZIP pages in {E(state)}: {sib_html}. <a href="/zip/">All ZIP frost pages</a>. <a href="/states/{st.lower()}/">{E(state)}</a>.</p>
{B.faq_html(faqs)}
<section class="sources"><h2>Sources</h2><ul>
<li><a href="{noaa_home}" rel="nofollow noopener">NOAA NCEI U.S. Climate Normals 1991 to 2020, station {E(s["name"])} ({E(sid)})</a></li>
<li><a href="{noaa_method}" rel="nofollow noopener">NOAA Normals Calculation Methodology 2020</a></li>
<li><a href="{census_pop}" rel="nofollow noopener">U.S. Census Bureau sub-est2024 incorporated places</a></li>
<li><a href="{phzm}" rel="nofollow noopener">2023 USDA Plant Hardiness Zone Map</a></li>
<li><a href="{prism}" rel="nofollow noopener">PRISM Climate Group 2023 ZIP code zone tables</a></li>
</ul>
<p class="note">Station file retrieved {PUBLISHED_H}. ZIP lookup pages published {ZIP_PAGES_PUBLISHED_H}. Dates were not replaced.</p>
</section>
</article>'''
    B.page(path, title, desc, body,
           [("/", "Home"), ("/zip/", "ZIP codes"), (path, f"ZIP {z} last frost")],
           [B.article(f"Last frost date for ZIP {z}", path, published=ZIP_PAGES_PUBLISHED, modified=ZIP_PAGES_PUBLISHED),
            B.faq_ld(faqs)],
           lastmod=ZIP_PAGES_PUBLISHED)


def zip_first_frost_page(city, cities):
    B = _import_build()
    noaa_home, noaa_method, _, _, prism = _urls(B)
    z = city.get("zip")
    if not z:
        return
    st, name, state = city["st"], city["name"], US[city["st"]]
    s = city["station_rec"]
    dates = s["dates"]
    label = B.station_label(s["name"])
    sid = s["id"]
    path = f"/zip/{z}/first-frost/"
    city_path = f"/{st.lower()}/{city['slug']}/"
    fa = B.fall50(city)
    p10 = B.fmt_date(dates.get("prbfst-t32fp10", ""))
    sp = B.spring50(city)
    zone = city.get("zone")
    dist = B.miles_text(city["miles"])
    title = f"First frost date for ZIP {z}"
    if fa:
        desc = f"Median first 32°F freeze for ZIP {z} is {fa}, from NOAA 1991 to 2020 at {label}."
        lead = f"The median first fall freeze at 32°F for ZIP {E(z)} is {E(fa)}."
    else:
        desc = f"ZIP {z}: NOAA did not compute a 32°F first fall freeze at {label}. Other thresholds are on this page."
        lead = f"NOAA did not compute a median first fall freeze at 32°F for the station used for ZIP {E(z)}."
    if fa and p10:
        early = (f"NOAA's 10 percent fall date at 32°F is {p10}. That is an earlier date than the median ({fa}): "
                 "a 10 percent chance the first freeze is on or before it in the 1991 to 2020 record.")
    elif fa:
        early = f"The 50 percent date ({fa}) is a median for 1991 to 2020, not a promise about this autumn."
    else:
        early = "Without a computed 32°F fall date, use a forecast for the next few nights, not this normals page."
    zone_html = (f'USDA zone <a href="/zones/{zone}/">{E(zone)}</a>.'
                 if zone else "No USDA zone is shown for this ZIP match.")
    faqs = [
        (f"What is the first frost date for ZIP {z}?",
         (f"The median first fall freeze at 32°F is {fa}." if fa else
          "NOAA did not compute a median first fall freeze at 32°F for this station.")
         + " Fall probability dates are the chance the first freeze is on or before that day."),
        (f"Which weather station is used for ZIP {z}?",
         f"This ZIP is the zoned ZIP whose centroid is nearest {name}, {state}. "
         f"Frost dates come from {label} ({sid}), {dist} from that city center."),
        (f"Can the first frost arrive earlier than the median in ZIP {z}?", early + " This is not a forecast."),
    ]
    body = f'''<article class="prose wide"><h1>First frost date for ZIP {E(z)}</h1>
<p class="byline">By {BRAND}. Published {ZIP_PAGES_PUBLISHED_H}. Last verified {ZIP_PAGES_PUBLISHED_H}.</p>
<div class="answer"><p>{lead}</p>
<p>Station {E(label)} ({E(sid)}), {E(dist)} from the {E(name)} city center. {zone_html}</p>
<p>ZIP {E(z)} is the zoned ZIP whose centroid is nearest {E(name)}, {E(state)}. The frost figures are that city's NOAA station product.</p></div>
<p class="note">These figures are 1991 to 2020 climate normals, not a forecast. A given year can freeze earlier. This is not agricultural advice.</p>
<h2>Fall freeze probability dates</h2>
<p>Fall 10 percent is earlier than the median. Fall 90 percent is later.</p>
{fall_table_only(dates)}
<p class="note">Not computed means -9999 with flag Y. Too rare to compute means -6666. Year round risk means -4444.</p>
<h2>Related lookups</h2>
<p>Last spring freeze for this ZIP: <a href="/zip/{E(z)}/last-frost/">last frost date for ZIP {E(z)}</a>.
City page: <a href="{city_path}">{E(name)}, {E(state)}</a>.
City first-frost URL: <a href="{city_path}first-frost/">first frost in {E(name)}</a>.
{"Median last spring freeze on this station: " + E(sp) + "." if sp else "No computed 32°F spring date on this station."}</p>
<p><a href="/zip/">All ZIP frost pages</a>. <a href="/guides/hard-freeze-vs-frost/">Hard freeze, frost, and a freeze warning</a>. <a href="/guides/protect-plants-from-frost/">Protect plants from frost</a>.</p>
{B.faq_html(faqs)}
<section class="sources"><h2>Sources</h2><ul>
<li><a href="{noaa_home}" rel="nofollow noopener">NOAA NCEI U.S. Climate Normals 1991 to 2020, station {E(s["name"])} ({E(sid)})</a></li>
<li><a href="{noaa_method}" rel="nofollow noopener">NOAA Normals Calculation Methodology 2020</a></li>
<li><a href="{prism}" rel="nofollow noopener">PRISM Climate Group 2023 ZIP code zone tables</a></li>
</ul>
<p class="note">Station file retrieved {PUBLISHED_H}. ZIP lookup pages published {ZIP_PAGES_PUBLISHED_H}.</p>
</section>
</article>'''
    B.page(path, title, desc, body,
           [("/", "Home"), ("/zip/", "ZIP codes"), (path, f"ZIP {z} first frost")],
           [B.article(f"First frost date for ZIP {z}", path, published=ZIP_PAGES_PUBLISHED, modified=ZIP_PAGES_PUBLISHED),
            B.faq_ld(faqs)],
           lastmod=ZIP_PAGES_PUBLISHED)


def city_last_frost_page(city, cities):
    B = _import_build()
    noaa_home, noaa_method, _, _, _ = _urls(B)
    st, name, state = city["st"], city["name"], US[city["st"]]
    s = city["station_rec"]
    dates = s["dates"]
    label = B.station_label(s["name"])
    sid = s["id"]
    path = f"/{st.lower()}/{city['slug']}/last-frost/"
    city_path = f"/{st.lower()}/{city['slug']}/"
    sp = B.spring50(city)
    p10 = B.fmt_date(dates.get("prblst-t32fp10", ""))
    z = city.get("zip")
    title = f"Last frost date in {name}, {city['st']}"
    if len(title) >= 60:
        title = f"Last frost in {name}, {city['st']}"
    if sp:
        desc = f"Median last 32°F freeze in {name}, {state} is {sp}, from NOAA 1991 to 2020 normals."
        lead = f"The median last spring freeze at 32°F in {E(name)}, {E(state)} is {E(sp)}."
    else:
        desc = f"{name}, {state}: NOAA did not compute a 32°F last spring freeze at {label}."
        lead = f"NOAA did not compute a median last spring freeze at 32°F for {E(name)}."
    zip_link = (f'<a href="/zip/{E(z)}/last-frost/">last frost for ZIP {E(z)}</a>'
                if z else "no ZIP page for this city")
    faqs = [
        (f"When is the last frost in {name}?",
         (f"The median last spring freeze at 32°F is {sp}." if sp else
          "NOAA did not compute a 32°F last spring freeze for this station.")
         + " That is a 1991 to 2020 median, not a forecast for this year."),
        (f"What is the cautious last-frost marker in {name}?",
         (f"NOAA's 10 percent date at 32°F is {p10}." if p10 else
          "NOAA did not publish a 10 percent spring date for this station.")
         + " That date is later than the median when both exist."),
    ]
    body = f'''<article class="prose wide"><h1>Last frost date in {E(name)}, {E(state)}</h1>
<p class="byline">By {BRAND}. Published {ZIP_PAGES_PUBLISHED_H}. Last verified {ZIP_PAGES_PUBLISHED_H}.</p>
<div class="answer"><p>{lead}</p>
<p>Station {E(label)} ({E(sid)}), {E(B.miles_text(city["miles"]))} from the city center.</p></div>
<p class="note">Climate normal, not a forecast. Not agricultural advice.</p>
{spring_table_only(dates)}
<h2>More for {E(name)}</h2>
<p>Full city page: <a href="{city_path}">{E(name)} frost dates and planting calendar</a>.
First fall freeze: <a href="{city_path}first-frost/">first frost in {E(name)}</a>.
Spring planting: <a href="{city_path}planting/">planting dates in {E(name)}</a>.
ZIP lookup: {zip_link}.</p>
{B.faq_html(faqs)}
<section class="sources"><h2>Sources</h2><ul>
<li><a href="{noaa_home}" rel="nofollow noopener">NOAA NCEI U.S. Climate Normals 1991 to 2020, station {E(s["name"])} ({E(sid)})</a></li>
<li><a href="{noaa_method}" rel="nofollow noopener">NOAA Normals Calculation Methodology 2020</a></li>
</ul>
<p class="note">Station file retrieved {PUBLISHED_H}. City last-frost pages published {ZIP_PAGES_PUBLISHED_H}.</p>
</section>
</article>'''
    B.page(path, title, desc, body,
           [("/", "Home"), (f"/states/{st.lower()}/", state), (city_path, name), (path, "Last frost")],
           [B.article(f"Last frost date in {name}, {state}", path,
                      published=ZIP_PAGES_PUBLISHED, modified=ZIP_PAGES_PUBLISHED),
            B.faq_ld(faqs)],
           lastmod=ZIP_PAGES_PUBLISHED)


def city_first_frost_page(city, cities):
    B = _import_build()
    noaa_home, noaa_method, _, _, _ = _urls(B)
    st, name, state = city["st"], city["name"], US[city["st"]]
    s = city["station_rec"]
    dates = s["dates"]
    label = B.station_label(s["name"])
    sid = s["id"]
    path = f"/{st.lower()}/{city['slug']}/first-frost/"
    city_path = f"/{st.lower()}/{city['slug']}/"
    fa = B.fall50(city)
    z = city.get("zip")
    title = f"First frost date in {name}, {city['st']}"
    if len(title) >= 60:
        title = f"First frost in {name}, {city['st']}"
    if fa:
        desc = f"Median first 32°F freeze in {name}, {state} is {fa}, from NOAA 1991 to 2020 normals."
        lead = f"The median first fall freeze at 32°F in {E(name)}, {E(state)} is {E(fa)}."
    else:
        desc = f"{name}, {state}: NOAA did not compute a 32°F first fall freeze at {label}."
        lead = f"NOAA did not compute a median first fall freeze at 32°F for {E(name)}."
    zip_link = (f'<a href="/zip/{E(z)}/first-frost/">first frost for ZIP {E(z)}</a>'
                if z else "no ZIP page for this city")
    faqs = [
        (f"When is the first frost in {name}?",
         (f"The median first fall freeze at 32°F is {fa}." if fa else
          "NOAA did not compute a 32°F first fall freeze for this station.")
         + " That is a 1991 to 2020 median, not a forecast."),
        (f"Where else can I look up frost for {name}?",
         f"The full city page, the ZIP first-frost page, and the hard freeze glossary are linked below."),
    ]
    body = f'''<article class="prose wide"><h1>First frost date in {E(name)}, {E(state)}</h1>
<p class="byline">By {BRAND}. Published {ZIP_PAGES_PUBLISHED_H}. Last verified {ZIP_PAGES_PUBLISHED_H}.</p>
<div class="answer"><p>{lead}</p>
<p>Station {E(label)} ({E(sid)}), {E(B.miles_text(city["miles"]))} from the city center.</p></div>
<p class="note">Climate normal, not a forecast. Not agricultural advice.</p>
{fall_table_only(dates)}
<h2>More for {E(name)}</h2>
<p>Full city page: <a href="{city_path}">{E(name)} frost dates</a>.
Last spring freeze: <a href="{city_path}last-frost/">last frost in {E(name)}</a>.
ZIP lookup: {zip_link}.
<a href="/guides/protect-plants-from-frost/">How to protect plants from frost</a>.</p>
{B.faq_html(faqs)}
<section class="sources"><h2>Sources</h2><ul>
<li><a href="{noaa_home}" rel="nofollow noopener">NOAA NCEI U.S. Climate Normals 1991 to 2020, station {E(s["name"])} ({E(sid)})</a></li>
<li><a href="{noaa_method}" rel="nofollow noopener">NOAA Normals Calculation Methodology 2020</a></li>
</ul>
<p class="note">Station file retrieved {PUBLISHED_H}. City first-frost pages published {ZIP_PAGES_PUBLISHED_H}.</p>
</section>
</article>'''
    B.page(path, title, desc, body,
           [("/", "Home"), (f"/states/{st.lower()}/", state), (city_path, name), (path, "First frost")],
           [B.article(f"First frost date in {name}, {state}", path,
                      published=ZIP_PAGES_PUBLISHED, modified=ZIP_PAGES_PUBLISHED),
            B.faq_ld(faqs)],
           lastmod=ZIP_PAGES_PUBLISHED)


def city_planting_page(city, cities):
    B = _import_build()
    noaa_home, noaa_method, _, _, _ = _urls(B)
    st, name, state = city["st"], city["name"], US[city["st"]]
    s = city["station_rec"]
    dates = s["dates"]
    label = B.station_label(s["name"])
    sid = s["id"]
    path = f"/{st.lower()}/{city['slug']}/planting/"
    city_path = f"/{st.lower()}/{city['slug']}/"
    sp = B.spring50(city)
    p10 = B.fmt_date(dates.get("prblst-t32fp10", ""))
    z = city.get("zip")
    title = f"Spring planting in {name}, {city['st']}"
    if len(title) >= 60:
        title = f"Planting dates in {name}, {city['st']}"
    if sp and p10:
        desc = f"Spring planting markers for {name}, {state}: median last 32°F {sp}, 10 percent {p10}, from NOAA normals."
        lead = (f"In {E(name)}, the NOAA median last spring freeze at 32°F is {E(sp)}. "
                f"The 10 percent date is {E(p10)}, the more cautious marker in the 1991 to 2020 record.")
    elif sp:
        desc = f"Spring planting marker for {name}, {state}: median last 32°F freeze {sp}, from NOAA 1991 to 2020 normals."
        lead = f"In {E(name)}, the NOAA median last spring freeze at 32°F is {E(sp)}."
    else:
        desc = f"{name}, {state}: no computed 32°F spring freeze at {label}, so no NOAA planting marker is listed."
        lead = (f"NOAA did not compute a median last spring freeze at 32°F for {E(name)}, "
                "so this page does not print a planting day from that element.")
    calendar = B.planting_block(city, cities)
    zip_bit = (f' ZIP last frost: <a href="/zip/{E(z)}/last-frost/">ZIP {E(z)}</a>.'
               if z else "")
    faqs = [
        (f"When can I plant in {name} after the last frost?",
         (f"The median last 32°F freeze is {sp}. The 10 percent date is {p10}." if sp and p10 else
          f"The median last 32°F freeze is {sp}." if sp else
          "This station has no computed 32°F spring freeze.")
         + " Those are climate normals, not a forecast. Extension crop lists appear only where transcribed."),
        (f"Does Which Frost invent planting dates for {name}?",
         "No. Frost markers are NOAA climate normals. Vegetable timing is printed only from a named state extension page, counted from the NOAA median when that page uses an offset."),
    ]
    body = f'''<article class="prose wide"><h1>Spring planting dates in {E(name)}, {E(state)}</h1>
<p class="byline">By {BRAND}. Published {PLANTING_PAGES_PUBLISHED_H}. Last verified {PLANTING_PAGES_PUBLISHED_H}.</p>
<div class="answer"><p>{lead}</p>
<p>Station {E(label)} ({E(sid)}), {E(B.miles_text(city["miles"]))} from the city center.{zip_bit}</p></div>
<p class="note">NOAA dates are 1991 to 2020 normals. They are not a forecast and not agricultural advice. A cold spring can still freeze after the median.</p>
<h2>NOAA spring freeze markers</h2>
{spring_table_only(dates)}
{calendar}
<h2>More for {E(name)}</h2>
<p><a href="{city_path}">{E(name)} frost dates</a>.
<a href="{city_path}last-frost/">Last frost in {E(name)}</a>.
<a href="{city_path}first-frost/">First frost in {E(name)}</a>.
<a href="/guides/when-to-plant-tomatoes/">When to plant tomatoes after your last frost</a>.
<a href="/methodology/">Sources and methods</a>.</p>
{B.faq_html(faqs)}
<section class="sources"><h2>Sources</h2><ul>
<li><a href="{noaa_home}" rel="nofollow noopener">NOAA NCEI U.S. Climate Normals 1991 to 2020, station {E(s["name"])} ({E(sid)})</a></li>
<li><a href="{noaa_method}" rel="nofollow noopener">NOAA Normals Calculation Methodology 2020</a></li>
</ul>
<p class="note">Station file retrieved {PUBLISHED_H}. Planting lookup pages published {PLANTING_PAGES_PUBLISHED_H}.</p>
</section>
</article>'''
    B.page(path, title, desc, body,
           [("/", "Home"), (f"/states/{st.lower()}/", state), (city_path, name), (path, "Planting")],
           [B.article(f"Spring planting dates in {name}, {state}", path,
                      published=PLANTING_PAGES_PUBLISHED, modified=PLANTING_PAGES_PUBLISHED),
            B.faq_ld(faqs)],
           lastmod=PLANTING_PAGES_PUBLISHED)


def build_all_lookup_pages(cities):
    zip_index(cities)
    for c in cities:
        zip_last_frost_page(c, cities)
        zip_first_frost_page(c, cities)
        city_last_frost_page(c, cities)
        city_first_frost_page(c, cities)
        city_planting_page(c, cities)
