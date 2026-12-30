#!/usr/bin/env python3
"""
Fetch papers that acknowledged the AstroStat Academy or the Summer School
for Astrostatistics in Crete from NASA ADS and update the acknowledgements
section in index.html.

Usage:
    python fetch_ack_papers.py

The NASA ADS API token is read from a .env file next to this script:
    ADS_TOKEN=your-token
"""

import json
import os
import re
import sys
import urllib.request
import urllib.parse

def load_env():
    """Load KEY=value lines from the .env file next to this script. Variables
    already set in the environment take precedence."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.removeprefix("export ").strip()
            os.environ.setdefault(key, value.strip().strip("\"'"))

load_env()

ADS_TOKEN = os.environ.get("ADS_TOKEN", "").strip()
QUERY     = ('full:"We wish to thank the AstroStat Academy" '
             'OR full:"Summer School for Astrostatistics in Crete"')
ADS_BASE  = "https://ui.adsabs.harvard.edu/abs/"

def fetch_papers():
    params = urllib.parse.urlencode({
        "q":    QUERY,
        "fl":   "title,author,year,bibcode,pub",
        "rows": 100,
        "sort": "year desc",
    })
    url = f"https://api.adsabs.harvard.edu/v1/search/query?{params}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {ADS_TOKEN}"})
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read())
    return data["response"]["docs"]

def is_preprint(doc):
    return "arXiv" in doc.get("bibcode", "")

def drop_duplicate_preprints(docs):
    """Drop arXiv entries whose published version (same first author and
    title, ignoring case and punctuation) is also listed: ADS does not always
    merge the two."""
    def key(doc):
        title  = (doc.get("title") or [""])[0]
        author = (doc.get("author") or [""])[0].split(",")[0]
        return author.lower(), re.sub(r"[\W_]+", "", title.lower())

    published = {key(d) for d in docs if not is_preprint(d)}
    kept = []
    for doc in docs:
        if is_preprint(doc) and key(doc) in published:
            print(f"Skipping preprint {doc['bibcode']}: published version found.")
        else:
            kept.append(doc)
    return kept

def format_authors(authors):
    if not authors:
        return "?"
    last = authors[0].split(",")[0]
    if len(authors) == 2:
        last2 = authors[1].split(",")[0]
        return f"{last} &amp; {last2}"
    if len(authors) > 2:
        return f"{last} et al."
    return last

def render_card(doc, aria_hidden=False):
    authors = format_authors(doc.get("author", []))
    year    = doc.get("year", "")
    title   = (doc.get("title") or ["Untitled"])[0]
    pub     = doc.get("pub", "")
    bibcode = doc.get("bibcode", "")
    url     = ADS_BASE + bibcode
    hidden  = ' aria-hidden="true"' if aria_hidden else ""
    tabidx  = ' tabindex="-1"' if aria_hidden else ""
    return (
        f'            <div class="ack-paper-item"{hidden}>'
        f'<span class="ack-paper-authors">{authors} ({year})</span>'
        f'<a class="ack-paper-title" href="{url}" target="_blank" rel="noopener"{tabidx}>{title}</a>'
        f'<span class="ack-paper-pub">{pub}</span>'
        f'</div>'
    )

def build_track_html(docs):
    lines = []
    # first set
    for doc in docs:
        lines.append(render_card(doc))
    # duplicate for seamless loop
    lines.append("            <!-- duplicate for seamless loop -->")
    for doc in docs:
        lines.append(render_card(doc, aria_hidden=True))
    return "\n".join(lines)

def update_html(track_html, count):
    with open("index.html", "r", encoding="utf-8") as f:
        content = f.read()
    original = content

    content, n_count = re.subn(
        r'(<div class="ack-count-number" data-target=")\d+(")',
        rf'\g<1>{count}\g<2>',
        content,
    )
    if n_count == 0:
        print("WARNING: ack-count-number not found — paper count not updated.")

    content, n_track = re.subn(
        r'(<div class="ack-papers-track">).*?(</div>\n        </div>\n      </div>\n    </div>\n  </section>)',
        f'<div class="ack-papers-track">\n{track_html}\n          </div>\n        </div>\n      </div>\n    </div>\n  </section>',
        content,
        flags=re.DOTALL,
    )
    if n_track == 0:
        print("WARNING: ack-papers-track not found — paper list not updated.")

    if content == original:
        print("index.html already up to date.")
        return

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(content)
    print("index.html updated successfully.")

def main():
    if not ADS_TOKEN:
        sys.exit("ERROR: ADS_TOKEN is not set. Add it to a .env file (see README.md).")
    print("Fetching papers from NASA ADS...")
    docs = fetch_papers()
    print(f"Found {len(docs)} papers.")
    docs = drop_duplicate_preprints(docs)
    track_html = build_track_html(docs)
    update_html(track_html, len(docs))

if __name__ == "__main__":
    main()
