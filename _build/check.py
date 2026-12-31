#!/usr/bin/env python3
"""Site QA. Usage: check.py [--launch]

Fails on broken JSON-LD, missing or extra noindex, a missing canonical, more than one h1,
the owner or LLC name outside legal pages, a missing legal line, a broken root-relative link,
a duplicate title, a title of 60 characters or more, a duplicate or over-long meta description,
a city page that does not cite its station, or a frost date on the page that is not the cached
NOAA value.

With --launch (or SITE_INDEXABLE), also fails if GA4_ID is empty, if any page lacks the
Cloudflare beacon, or if any page lacks the GA4 loader. Only 404.html may contain noindex.
"""
import glob, json, os, re, sys, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import SITE_INDEXABLE, GA4_ID
from build import fmt_date, load_cities

# Paths in _build/thin-noindex.txt are intentionally noindex (AdSense low-value-content fix, 20 Nov 2026).
import os as _os
_THIN = set()
try:
    with open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "thin-noindex.txt"), encoding="utf-8") as _fh:
        _THIN = {l.strip().strip("/") for l in _fh if l.strip() and not l.startswith("#")}
except FileNotFoundError:
    pass


def _thin_rel(rel):
    r = str(rel).replace("\\", "/")
    if r.endswith("index.html"):
        r = r[: -len("index.html")]
    return r.strip("/") in _THIN



ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAUNCH = "--launch" in sys.argv or SITE_INDEXABLE
LEGAL = {"terms", "privacy", "disclaimer", "copyright", "ad-disclosure"}
FOOTER = ["/about/", "/contact/", "/privacy/", "/terms/", "/disclaimer/", "/copyright/", "/ad-disclosure/", "/image-policy/"]
GA4_OK = re.fullmatch(r"G-[A-Z0-9]+", GA4_ID or "")
bad = 0
titles = {}
descs = {}

def wants_faq(rel):
    if rel in ("index.html", "states/index.html", "zones/index.html", "methodology/index.html"):
        return True
    parts = rel.split("/")
    return len(parts) == 3 and parts[2] == "index.html" and parts[0] in ("states", "zones")

def fail(msg):
    global bad
    bad += 1
    print(msg)

files = [f for f in glob.glob(ROOT + "/**/*.html", recursive=True) if "/_build/" not in f]
if LAUNCH and not GA4_OK:
    fail("GA4_ID empty")
for f in files:
    raw = open(f, encoding="utf-8").read()
    rel = os.path.relpath(f, ROOT)
    top = rel.split("/")[0]
    for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
        try:
            json.loads(m)
        except Exception as e:
            fail(f"JSONLD {rel} {e}")
    vis = re.sub(r"<script.*?</script>", "", raw, flags=re.S)
    if top not in LEGAL and re.search(r"Joshua|Israel Ventures|©", vis):
        fail(f"LLC {rel}")
    if top in LEGAL and "is a trade name of Joshua Israel Ventures LLC" not in raw:
        fail(f"nolegalline {rel}")
    if not re.search(r'<link rel="canonical" href="https://whichfrost.com/', raw):
        fail(f"canonical {rel}")
    if "github.io" in raw:
        fail(f"github.io {rel}")
    h1s = raw.count("<h1")
    if h1s != 1:
        fail(f"h1count {rel} {h1s}")
    if LAUNCH:
        if rel == "404.html":
            if "noindex" not in raw:
                fail("404-indexable")
        elif "noindex" in raw and not _thin_rel(rel):
            fail(f"noindex {rel}")
        if "static.cloudflareinsights.com/beacon.min.js" not in raw:
            fail(f"nobeacon {rel}")
        if "wfLoadGA4" not in raw or "https://www.googletagmanager.com/gtag/js?id=" not in raw:
            fail(f"noga4 {rel}")
        if "gtag('consent', 'default'" not in raw or "'analytics_storage': 'denied'" not in raw:
            fail(f"noconsent {rel}")
        if 'src="/assets/consent.js' not in raw:
            fail(f"noconsentjs {rel}")
        if GA4_OK and GA4_ID not in raw:
            fail(f"ga4missing {rel}")
    else:
        if "noindex" not in raw:
            fail(f"preview-missing-noindex {rel}")
        if "wfLoadGA4" in raw or "static.cloudflareinsights.com/beacon.min.js" in raw:
            fail(f"preview-analytics {rel}")
    if "—" in raw or "–" in raw:
        fail(f"dash {rel}")
    title = re.search(r"<title>(.*?)</title>", raw)
    if not title:
        fail(f"notitle {rel}")
    else:
        t = html.unescape(title.group(1))
        titles.setdefault(t, []).append(rel)
        if len(t) >= 60:
            fail(f"longtitle {len(t)} {rel} {t}")
    desc = re.search(r'<meta name="description" content="(.*?)"', raw)
    if not desc:
        fail(f"nodesc {rel}")
    else:
        d = html.unescape(desc.group(1))
        descs.setdefault(d, []).append(rel)
        if len(d) > 155:
            fail(f"longdesc {len(d)} {rel}")
        if not d:
            fail(f"emptydsc {rel}")
    for link in re.findall(r'(?:href|src)="(/[^"#?]*)', raw):
        if link.startswith("//"):
            fail(f"prefix {rel} {link}")
            continue
        target = os.path.join(ROOT, link.lstrip("/"))
        if not (os.path.isfile(target) or os.path.isfile(os.path.join(target, "index.html"))):
            fail(f"broken {rel} {link}")
    for href in FOOTER:
        if f'href="{href}"' not in raw:
            fail(f"footer {href} {rel}")
    if "Cookie settings" not in raw:
        fail(f"nocookiesettings {rel}")
    if 'property="og:title"' not in raw or 'property="og:description"' not in raw or 'property="og:url"' not in raw:
        fail(f"og {rel}")
    if rel == "index.html" and '"WebSite"' not in raw:
        fail("nowebsite")
    if rel not in ("index.html", "404.html") and '"BreadcrumbList"' not in raw:
        fail(f"nobreadcrumb {rel}")
    if rel != "404.html" and '"Article"' not in raw:
        fail(f"noarticle {rel}")
    if wants_faq(rel) and '"FAQPage"' not in raw:
        fail(f"nofaq {rel}")
    if rel == "privacy/index.html" and ("Google Analytics 4" not in raw or "Cloudflare Web Analytics" not in raw):
        fail("privacy-names")
    for m in re.finditer(r"<img\b[^>]*>", raw, re.I):
        pre = raw[max(0, m.start() - 400):m.start()]
        a = pre.rfind("<a ")
        if a == -1 or pre.rfind("</a>") > a or 'href="/image-policy/"' not in pre[a:]:
            fail(f"photo {rel}")

for t, fs in titles.items():
    if len(fs) > 1:
        fail(f"duptitle {t} {fs}")
for d, fs in descs.items():
    if len(fs) > 1:
        fail(f"dupdesc {d} {fs}")

# City pages must repeat the cached station and the cached 32 F 50 percent date.
cities = load_cities()
if len(cities) < 300:
    fail(f"citycount {len(cities)}")
for c in cities:
    rel = os.path.join(c["st"].lower(), c["slug"], "index.html")
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        fail(f"missingcity {rel}")
        continue
    raw = open(path, encoding="utf-8").read()
    sid = c["station"]
    if sid not in raw:
        fail(f"nostation {rel}")
    if "ncei.noaa.gov" not in raw:
        fail(f"nosource {rel}")
    spring = fmt_date(c["station_rec"]["dates"].get("prblst-t32fp50", ""))
    if spring:
        if f"The median last spring freeze at 32°F is {spring}." not in raw:
            fail(f"springdate {rel} expected {spring}")
    else:
        if "NOAA did not compute a median last spring freeze at 32°F for this station." not in raw:
            fail(f"springmissing {rel}")
    if 'type="FAQPage"' not in raw and '"FAQPage"' not in raw:
        fail(f"nofaq {rel}")
    # Structured lookup pages (ZIP + city intent URLs) must exist as real HTML.
    for sub in ("last-frost", "first-frost", "planting"):
        sub_rel = os.path.join(c["st"].lower(), c["slug"], sub, "index.html")
        if not os.path.isfile(os.path.join(ROOT, sub_rel)):
            fail(f"missinglookup {sub_rel}")
    if c.get("zip"):
        for sub in ("last-frost", "first-frost"):
            zrel = os.path.join("zip", c["zip"], sub, "index.html")
            zpath = os.path.join(ROOT, zrel)
            if not os.path.isfile(zpath):
                fail(f"missingzip {zrel}")
            else:
                zraw = open(zpath, encoding="utf-8").read()
                if sid not in zraw:
                    fail(f"zipnostation {zrel}")
                if f'<link rel="canonical" href="https://whichfrost.com/zip/{c["zip"]}/{sub}/">' not in zraw:
                    fail(f"zipcanonical {zrel}")
if not os.path.isfile(os.path.join(ROOT, "zip", "index.html")):
    fail("missingzipindex")
indexnow = os.path.join(ROOT, "c4e1a9b27f6d8043e5a1c8d09b2f74e6.txt")
if not os.path.isfile(indexnow):
    fail("indexnowkey")
else:
    key = open(indexnow, encoding="utf-8").read().strip()
    if key != "c4e1a9b27f6d8043e5a1c8d09b2f74e6":
        fail(f"indexnowkeyvalue {key}")

need = [("tx", "austin"), ("co", "denver"), ("ga", "atlanta"), ("il", "chicago"), ("mn", "minneapolis"),
        ("or", "portland"), ("wa", "seattle"), ("ny", "new-york"), ("ma", "boston"), ("pa", "philadelphia"),
        ("nc", "raleigh"), ("tn", "nashville"), ("mo", "kansas-city"), ("oh", "columbus"),
        ("ut", "salt-lake-city"), ("az", "phoenix"), ("tx", "dallas"), ("ca", "sacramento"), ("mi", "detroit")]
for st, slug in need:
    if not os.path.isfile(os.path.join(ROOT, st, slug, "index.html")):
        fail(f"spec {st}/{slug}")

cname = open(os.path.join(ROOT, "CNAME"), encoding="utf-8").read().strip()
if cname != "whichfrost.com":
    fail(f"cname {cname}")
if "Sitemap: https://whichfrost.com/sitemap.xml" not in open(os.path.join(ROOT, "robots.txt"), encoding="utf-8").read():
    fail("robots sitemap")
robots = open(os.path.join(ROOT, "robots.txt"), encoding="utf-8").read()
for bot in ["Googlebot", "Bingbot", "GPTBot", "ClaudeBot", "PerplexityBot", "OAI-SearchBot", "CCBot", "Google-Extended", "Applebot-Extended", "Bytespider"]:
    if f"User-agent: {bot}" not in robots:
        fail(f"robot {bot}")
if not os.path.isfile(os.path.join(ROOT, "llms.txt")):
    fail("llms")
# sitemap locs should exist
sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
if sm.count("<lastmod>") != sm.count("<loc>") or "<lastmod>" not in sm:
    fail("sitemap lastmod")
for loc in re.findall(r"<loc>(.*?)</loc>", sm):
    if "noindex" in loc:
        fail(f"sitemap noindex url {loc}")
    path = loc.replace("https://whichfrost.com", "")
    if path in ("", "/"):
        disk = os.path.join(ROOT, "index.html")
    else:
        disk = os.path.join(ROOT, path.strip("/"), "index.html")
    if not os.path.isfile(disk):
        fail(f"sitemap missing {loc}")
    else:
        page = open(disk, encoding="utf-8").read()
        if f'href="{loc}"' not in page and f"href='{loc}'" not in page:
            # canonical uses the loc
            if f'<link rel="canonical" href="{loc}">' not in page:
                fail(f"sitemap canonical {loc}")

print("files", len(files), "issues", bad)
sys.exit(1 if bad else 0)
