# Legal gate report — whichfrost.com (2027-01-01)

Branch: `legal-gate-2027-01` (draft PR only; do not merge or deploy).
Repo: `joshuaofisrael/whichfrost`. Domain: `whichfrost.com`.

## Overlapping open PRs (do not touch)

| PR | Title | Head |
| --- | --- | --- |
| #14 (pending) | Add ZIP frost lookups and city planting pages for indexing | `cursor/zip-freeze-planting-pages-8ade` |
| #13 | Deepen frost pages and add two sourced guides | `cursor/deepen-frost-pages-3fc2` |
| #12 | Expand thin frost pages and add sourced guides | `cursor/adsense-content-depth-c58b` |
| #11 | Load GA4 on every page with Consent Mode v2 | `cursor/ga4-consent-mode-33ed` |

This PR does not modify IndexNow key file `c4e1a9b27f6d8043e5a1c8d09b2f74e6.txt` (byte-identical to `origin/main`) and does not change state-page robots/`noindex` (state hubs remain `index, follow` on the launch HTML output).

## Live vs repo

Live `https://whichfrost.com/` is ahead of / differs from this repo in places (footer includes `/editorial/`; consent.js v2 loads gtag before choice; copyright already has some expanded reuse text). Recorded as **live-only content; repo-side fix is in this branch and must be ported on deploy**. Live consent test fails the gate target; local branch build passes.

## Issue table

| domain | exact URL | observed issue | priority | current evidence (short quotes, file paths) | fix made | test results | unresolved requirement / owner |
| --- | --- | --- | --- | --- | --- | --- | --- |
| whichfrost.com | `/copyright/`, `/methodology/` | Licensing of frost-date / climate sources underspecified: NOAA public-domain/gov-work status, USDA PHZM/PRISM terms, and ban on copying third-party frost-date sites not stated clearly in repo | P0 | Repo copyright: "Climate figures are U.S. government work…"; methodology lacked rights section; `prepare_data.py` uses NCEI/Census/PRISM only; no Almanac/PlantMaps references in repo | Added Data rights section on methodology; expanded copyright (NOAA gov works, USDA/PRISM terms links, third-party frost sites not sources); `license-manifest.csv` | Legal-pages check local PASS; source HEAD/GET links 200; legal_gate 0 HOLD_REVIEW | Counsel to confirm USDA/PRISM ZIP-label use remains within terms for production; Joshua |
| whichfrost.com | `/disclaimer/`, city pages, footer | Probability wording needed stronger "estimates / no guarantees" framing | P0 | Prior disclaimer: "Averages, not a forecast"; city note already said "not a guarantee" | Disclaimer retitled to estimates/no guarantee; methodology FAQ; footer FOOT text; city note says "probability estimates" + retrieval date | Local build/check PASS; legal-pages PASS | no finding beyond normal residual climate-risk language review — counsel optional |
| whichfrost.com | `/methodology/`, city notes, `_build/cache/retrieval.json` | Data timestamps present but not gathered under a clear "Data timestamps" section | P0 | retrieval.json retrieved 2026-11-16; normals v1.0.1 c20230404; methodology "Checked" section | Added **Data timestamps** section; city notes include "Station file retrieved 16 Nov 2026"; LEGAL_UPDATED 1 Jan 2027 for rights review | Legal-pages PASS | Re-check when NCEI publishes next normals period — Joshua / qualified engineer |
| whichfrost.com | sitewide analytics | Cloudflare beacon loaded without consent on launch HTML; privacy claimed AdSense loads though build detached it; no GPC; page_location not stripped | P0 | Prior `build.py` embedded beacon statically; privacy AdSense paragraph; `consent.js` lacked GPC | Gate GA4 + CF beacon behind Accept; equal Accept/Reject; GPC=reject; strip `page_location` to origin+path; AdSense LEGAL_HOLD; privacy/ad-disclosure match | Consent test local US+EEA PASS (0 track before/after reject; analytics only after Accept; GPC denied). Live FAIL (gtag+beacon before interaction) | Deploy branch to clear live gap — Joshua. Certified CMP still unresolved if personalized ads return for EEA/UK/CH — Joshua |
| whichfrost.com | `/privacy/`, `/ad-disclosure/` | Policy text contradicted AdSense-detached implementation | P0 | Privacy: "loads the Google AdSense script…"; adsense="" in build | Policies state LEGAL_HOLD_ADSENSE; no script/meta/units | Legal-pages local PASS | Keep hold until AdSense approval + CMP decision — Joshua |
| whichfrost.com | third-party frost-date sites | Risk of copied frost tables from commercial/hobby sites | P0 | Repo grep: no matches for almanac/plantmaps/frostdates; imports from NCEI cache only | Documented non-use in methodology/copyright/manifest; no feature hold needed | no finding (adequate) | Monitor future import scripts — Joshua |
| whichfrost.com | `/`, `/methodology/`, `/tx/austin/` | Accessibility gate | P1 | Automated axe WCAG2/2.1/2.2 A/AA | No code change required this sprint | axe: 0 violations on home (with/without banner), methodology, Austin | Automated only; no conformance claim — monitor |
| whichfrost.com | legal page set | Legal pages inventory / operator naming | P1 | privacy/terms/disclaimer/copyright/ad-disclosure/contact/about/image-policy/methodology present; LLC on legal pages | Updated legal copy; legal-pages check script | Local PASS; live missing new wording (expected pre-deploy) | no finding on presence; live port pending — Joshua |
| whichfrost.com | IndexNow key / state indexability | Must not change | monitor | Key sha256 matches main; `states/fl/` robots index,follow | Left untouched by design | sha256 match; robots unchanged | no finding |

## Tests actually run

| Test | Target | Result |
| --- | --- | --- |
| `python3 _build/build.py --launch` | branch | OK (341 cities, 363 sitemap URLs) |
| `python3 _build/check.py --launch` | branch | issues 0 |
| `python3 _build/legal_gate.py check` | branch | 420 pages, 0 HOLD_REVIEW |
| `node tests/consent-check.mjs` US+EEA | local `http://127.0.0.1:8765` | PASS |
| `node tests/consent-check.mjs` US | live `https://whichfrost.com` | FAIL (gtag/beacon/collect before consent) |
| `node tests/legal-pages-check.mjs` | local | PASS |
| `node tests/legal-pages-check.mjs` | live | FAIL (expected; live lacks branch wording) |
| `node tests/a11y-check.mjs` (axe-core) | local `/`, `/methodology/`, `/tx/austin/` | 0 serious/critical; 0 total violations observed |
| Link check of changed pages + NOAA/USDA/PRISM/Census URLs | local | link_issues 0 |

Consent note: real geo-IP cannot be simulated; EEA case used `de-DE` + `Europe/Berlin` only.

## Unresolved (owners)

1. **Joshua**: Deploy approval only after review; port live-only `/editorial/` if still desired; clear live consent regression by shipping this branch.
2. **Joshua / counsel**: Confirm USDA PHZM + PRISM ZIP label use and attribution posture for production.
3. **Joshua**: Google-certified CMP before any personalized AdSense in EEA/UK/CH; keep `LEGAL_HOLD_ADSENSE` until then.
4. **Joshua**: GA4 measurement id already present in config; confirm retention of ID and Cloudflare beacon token still intended.
5. Do not claim zero risk or legal compliance from this report.
