# Amsterdam to Budapest — September itinerary

A single-page travel plan for seven cities: Amsterdam, Salzburg, Passau, Linz,
Vienna, Bratislava and Budapest. Top five things to do in each, with September
costs for a group of four and direct links to the official booking pages.

## Publish it on GitHub Pages

### The quick way, in a browser — about two minutes

1. Go to <https://github.com/new>. Name the repository something like
   `danube-itinerary`, set it **Public**, and click **Create repository**.
2. On the new empty repo page, click **uploading an existing file**.
3. Drag in `index.html`, `README.md`, `fetch-photos.py` and `.nojekyll`
   (plus the `images` folder if you've run the photo script). Click
   **Commit changes**.
4. Go to **Settings → Pages**. Under *Source* choose **Deploy from a branch**,
   pick branch `main` and folder `/ (root)`, then **Save**.
5. Wait a minute or two. Your page appears at
   `https://YOUR-USERNAME.github.io/danube-itinerary/`.

`.nojekyll` is a deliberately empty file. It stops GitHub Pages running the
content through Jekyll, which is unnecessary here and occasionally causes
trouble.

### From the command line

```bash
cd danube-site
git init -b main
git add .
git commit -m "Danube itinerary"
git remote add origin https://github.com/YOUR-USERNAME/danube-itinerary.git
git push -u origin main
```

Then enable Pages in **Settings → Pages** as in step 4 above.

## Photographs

Two layers, so the page always shows something.

**Out of the box:** every activity has a drawn illustration built into
`index.html` — no images to host, nothing to break. The page also tries to load
a photograph from Wikipedia at view time, which works on a live site but not
from a `file://` URL or inside a restricted preview.

**Recommended, for real photographs that never break:** run the script once
before you publish.

```bash
python3 fetch-photos.py
```

First open the script and set `CONTACT` at the top to your GitHub username or
an email address. Wikimedia throttles anonymous automated requests hard, and
this is the single biggest cause of `HTTP 429` errors.

It needs Python 3.8 or later and nothing else — no installs. In a minute or two
it will:

- download the lead photograph for all 35 activities into `images/`
- rewrite `index.html` so each one points at the local file
- remove the runtime lookup entirely, making the page fully self-contained
- write `images/CREDITS.md` listing the photographer and licence for each image

### If you hit HTTP 429

That is Wikipedia asking you to slow down. The script handles it: it waits for
as long as the server asks, retries up to six times, and saves each photograph
as it arrives. Nothing is lost.

If it still gives up, just run it again — it skips everything already in
`images/` and picks up where it stopped. Three things reduce it happening:

- set `CONTACT` at the top of the script, which matters most
- raise `PAUSE` from `1.2` to `3` or more
- wait ten minutes before re-running, if you have been retrying repeatedly

Shared or office networks make this likelier, because the limit applies to
everyone behind your IP address.

After that the page works offline, opens correctly by double-clicking
`index.html`, and loads faster. Commit the `images/` folder along with
everything else.

### If you don't like a particular photo

Wikipedia's choice of lead image is occasionally odd — an interior where you
wanted an exterior, or a wide shot of the whole city. To change one, open
`fetch-photos.py`, find the `OVERRIDES` block near the top, and point that
activity at a different article:

```python
OVERRIDES = {
    "Linz": "Lentos Kunstmuseum",
    "Passau": "Veste Oberhaus",
}
```

Then re-run the script. It restores from `index.template.html` each time, so
running it repeatedly is safe.

To use your own photograph instead, just drop a file into `images/` with the
matching name (`fisherman-s-bastion.jpg`, for example) after running the script.

## Licensing and attribution

Photographs come from Wikimedia Commons and remain the copyright of the people
who took them, under the licences recorded in `images/CREDITS.md`. Most are
Creative Commons and require attribution, which is why the script writes that
file — keep it in the repository. The illustrations, layout and written content
of the page are yours to do as you like with.

## A caution on the prices

Every figure was gathered in mid-2026 from operators and official sites and is
a planning estimate, not a quotation. European attractions revise prices each
season. Confirm on the official site as you book, and check the euro and forint
rate against the Canadian dollar on the day you pay.
