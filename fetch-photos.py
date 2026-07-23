#!/usr/bin/env python3
"""
fetch-photos.py — download a real photograph for each activity and bake it
into index.html, so the published page needs no network calls at view time.

Run from this folder:

    python3 fetch-photos.py

Needs Python 3.8+ and nothing else — no pip installs.

If you were getting HTTP 429 from an earlier version: that was too many
requests, too fast, with an anonymous user agent. This version asks Wikipedia
for all the metadata in two batched calls instead of seventy, waits properly
when told to, and remembers what it already has so you can re-run it any time
and it picks up where it stopped.

Please set CONTACT below. Wikimedia asks that automated requests identify who
is making them, and requests that do are throttled far less aggressively.
"""

import io
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# ---------------------------------------------------------------------------
# Set this to your GitHub username or an email address. It goes in the
# User-Agent header. Anonymous requests are the main cause of 429 errors.
CONTACT = "https://github.com/ramseywdt"
# ---------------------------------------------------------------------------

WIDTH = 900        # downloaded image width in pixels
PAUSE = 1.2        # seconds between image downloads; raise if still throttled
BATCH = 20         # titles per metadata request (the API allows up to 50)

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(HERE, "index.html")
TEMPLATE = os.path.join(HERE, "index.template.html")
IMGDIR = os.path.join(HERE, "images")
MANIFEST = os.path.join(IMGDIR, "manifest.json")

API = "https://en.wikipedia.org/w/api.php"
UA = "DanubeItineraryPage/2.0 (%s) python-urllib" % CONTACT

# Swap any article title here if you prefer a different photograph,
# then re-run. Keys are the data-wiki values already in index.html.
OVERRIDES = {
    # "Linz": "Lentos Kunstmuseum",
}


# --- polite HTTP with real backoff -----------------------------------------

def http(url, tries=6):
    """GET a URL, honouring Retry-After and backing off on 429 / 503."""
    delay = 3.0
    for attempt in range(1, tries + 1):
        req = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Api-User-Agent": UA,
            "Accept": "application/json, image/*;q=0.9, */*;q=0.8",
        })
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                hinted = e.headers.get("Retry-After")
                try:
                    wait = float(hinted) if hinted else delay
                except ValueError:
                    wait = delay
                wait = min(max(wait, 3.0), 120.0) + random.uniform(0, 1.5)
                if attempt == tries:
                    raise RuntimeError(
                        "still rate limited after %d attempts — wait a few "
                        "minutes and re-run; finished images are kept" % tries)
                print("\n    rate limited (HTTP %d), waiting %.0fs "
                      "[attempt %d/%d]" % (e.code, wait, attempt, tries),
                      end="", flush=True)
                time.sleep(wait)
                delay = min(delay * 2, 90)
                continue
            raise
        except urllib.error.URLError as e:
            if attempt == tries:
                raise RuntimeError("network error: %s" % e.reason)
            time.sleep(delay)
            delay = min(delay * 2, 60)
    raise RuntimeError("gave up on %s" % url)


def api(params):
    params = dict(params, format="json", formatversion="2", redirects="1")
    return json.loads(http(API + "?" + urllib.parse.urlencode(params))
                      .decode("utf-8"))


def chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


# --- batched metadata -------------------------------------------------------

def resolve_map(data, wanted):
    """Map the titles we asked for onto the titles the API answered with."""
    q = data.get("query", {})
    alias = {}
    for entry in q.get("normalized", []):
        alias[entry["from"]] = entry["to"]
    for entry in q.get("redirects", []):
        alias[entry["from"]] = entry["to"]
    out = {}
    for w in wanted:
        final = alias.get(w, w)
        final = alias.get(final, final)      # normalise then redirect
        out[w] = final
    return out


def lead_images(titles):
    """{article title -> (thumbnail url, file title)} in as few calls as possible."""
    found = {}
    for group in chunks(titles, BATCH):
        data = api({
            "action": "query",
            "titles": "|".join(group),
            "prop": "pageimages",
            "piprop": "thumbnail|name",
            "pithumbsize": str(WIDTH),
        })
        by_title = {p.get("title"): p for p in data.get("query", {}).get("pages", [])}
        for asked, actual in resolve_map(data, group).items():
            page = by_title.get(actual, {})
            thumb = (page.get("thumbnail") or {}).get("source")
            name = page.get("pageimage")
            if thumb:
                found[asked] = (thumb, "File:" + name if name else None)
        time.sleep(1.0)
    return found


def credits_for(file_titles):
    """{file title -> (photographer, licence, commons page)}, best effort."""
    out = {}
    titles = [t for t in file_titles if t]
    for group in chunks(titles, BATCH):
        try:
            data = api({
                "action": "query",
                "titles": "|".join(group),
                "prop": "imageinfo",
                "iiprop": "extmetadata|url",
            })
        except Exception as e:
            print("    (could not fetch credits for one batch: %s)" % e)
            continue
        for page in data.get("query", {}).get("pages", []):
            info = (page.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata", {})
            who = re.sub(r"<[^>]+>", "",
                         meta.get("Artist", {}).get("value", "")).strip()
            out[page.get("title")] = (
                who or "unknown",
                meta.get("LicenseShortName", {}).get("value", "see Commons"),
                info.get("descriptionurl", ""),
            )
        time.sleep(1.0)
    return out


def slug(title):
    s = title.lower()
    for a, b in (("ö", "o"), ("ü", "u"), ("ä", "a"), ("é", "e"),
                 ("í", "i"), ("á", "a"), ("č", "c"), ("ő", "o"), ("ß", "ss")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


# --- the page ---------------------------------------------------------------

def read_template():
    if not os.path.exists(TEMPLATE):
        with io.open(PAGE, encoding="utf-8") as f:
            original = f.read()
        with io.open(TEMPLATE, "w", encoding="utf-8") as f:
            f.write(original)
        print("kept a pristine copy as index.template.html")
    with io.open(TEMPLATE, encoding="utf-8") as f:
        return f.read()


def bake(html, manifest):
    def swap(m):
        block = m.group(0)
        title = re.search(r'data-wiki="([^"]*)"', block).group(1)
        alt = re.search(r'data-alt="([^"]*)"', block)
        alt = (alt.group(1) if alt else title).replace('"', "&quot;")
        fname = manifest.get(slug(title))
        if not fname:
            return block                     # keep the drawn illustration
        return block.replace(
            '><svg class="shot__art"',
            ' data-local="1"><img src="images/%s" alt="%s" loading="lazy" '
            'decoding="async"><svg class="shot__art"' % (fname, alt))

    html = re.sub(r'<div class="shot" data-wiki="[^"]*"[^>]*>.*?</div>',
                  swap, html, flags=re.S)

    if manifest:
        html = re.sub(
            r"<script>\n\(function \(\) \{\n  var slots = "
            r"document\.querySelectorAll.*?\}\)\(\);\n</script>",
            "<!-- photographs are local files in images/ — no runtime lookups -->",
            html, flags=re.S)
        html = html.replace(
            "Where the network allows, a photograph loads over it from",
            "Photographs are stored alongside this page, sourced from")
    return html


def main():
    if "YOUR-USERNAME" in CONTACT:
        print("Note: CONTACT is still the placeholder near the top of this\n"
              "      script. Setting it to your GitHub username or email makes\n"
              "      rate limiting much less likely.\n")

    html = read_template()
    os.makedirs(IMGDIR, exist_ok=True)

    slots = re.findall(r'<div class="shot" data-wiki="([^"]*)"', html)
    if not slots:
        sys.exit("No activity slots found — is index.html intact?")

    manifest = {}
    if os.path.exists(MANIFEST):
        with io.open(MANIFEST, encoding="utf-8") as f:
            manifest = json.load(f)
        # trust it only where the file is actually on disk
        manifest = {k: v for k, v in manifest.items()
                    if os.path.exists(os.path.join(IMGDIR, v))}

    wanted = []
    seen = set()
    for t in slots:
        if t not in seen:
            seen.add(t)
            if slug(t) not in manifest:
                wanted.append(OVERRIDES.get(t, t))

    print("%d activities · %d photographs already downloaded · %d to fetch\n"
          % (len(slots), len(manifest), len(wanted)))

    file_titles = {}
    if wanted:
        print("asking Wikipedia for image locations (%d batched request%s)..."
              % (max(1, -(-len(wanted) // BATCH)),
                 "" if len(wanted) <= BATCH else "s"))
        try:
            meta = lead_images(wanted)
        except Exception as e:
            sys.exit("\nCould not reach Wikipedia: %s\n"
                     "Wait a few minutes and run the script again." % e)
        print("got %d of %d\n" % (len(meta), len(wanted)))

        for i, article in enumerate(wanted, 1):
            name = slug(article)
            label = article[:40]
            print("[%2d/%d] %-40s " % (i, len(wanted), label), end="", flush=True)

            if article not in meta:
                print("no lead photograph on that article — keeping illustration")
                continue

            url, file_title = meta[article]
            ext = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower()
            if ext not in (".jpg", ".jpeg", ".png", ".webp"):
                ext = ".jpg"
            fname = name + ext

            try:
                blob = http(url)
            except Exception as e:
                print("failed — %s" % e)
                continue

            with open(os.path.join(IMGDIR, fname), "wb") as f:
                f.write(blob)
            manifest[name] = fname
            file_titles[fname] = file_title
            with io.open(MANIFEST, "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=1, sort_keys=True)

            print("ok  %-30s %6.0f KB" % (fname, len(blob) / 1024))
            time.sleep(PAUSE + random.uniform(0, 0.4))

    # credits, best effort — never blocks the build
    if file_titles:
        print("\nfetching attribution...")
        info = credits_for(list(file_titles.values()))
        rows = []
        for fname, ft in sorted(file_titles.items()):
            who, lic, src = info.get(ft, ("unknown", "see Commons", ""))
            rows.append((fname, who, lic, src))
        header = not os.path.exists(os.path.join(IMGDIR, "CREDITS.md"))
        with io.open(os.path.join(IMGDIR, "CREDITS.md"), "a",
                     encoding="utf-8") as f:
            if header:
                f.write("# Photograph credits\n\nAll images from Wikimedia "
                        "Commons. Licences are those stated on each file's "
                        "Commons page.\n\n| File | Photographer | Licence | "
                        "Source |\n|---|---|---|---|\n")
            for fname, who, lic, src in rows:
                link = "[Commons](%s)" % src if src else "Commons"
                f.write("| `%s` | %s | %s | %s |\n" % (fname, who, lic, link))

    with io.open(PAGE, "w", encoding="utf-8") as f:
        f.write(bake(html, manifest))

    missing = len({slug(t) for t in slots}) - len(manifest)
    print("\n%d photographs in images/" % len(manifest))
    print("index.html rebuilt from the template and now points at them")
    if missing > 0:
        print("%d entries kept their drawn illustration — re-run to retry"
              % missing)


if __name__ == "__main__":
    main()
