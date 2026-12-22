#!/usr/bin/env python3
"""Automated quality, SEO, accessibility, and Meta Pixel audit for Mboapay.

Hardened (P3 SEO): title/description lengths, og/twitter/JSON-LD sync,
og:image real dimensions + alt, single Lead listener chain, sitemap XML
validity (loc/lastmod/hreflang), _headers conformity, 404 presence,
identifiers intact, zero external fonts, country-page CSS uniformity.

Known pending item: partage-en-1200x628.png exists locally but could not be
pushed through the text-only GitHub tool (binary). While it is absent from
the repository the audit reports ONE explicit warning (never a silent
green); every other missing social image is an error.
"""

from html.parser import HTMLParser
import datetime
import glob
import json
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET

BASE_URL = "https://mboapay.vercel.app/"
PIXEL_ID = "1828137934892724"
WHATSAPP = "2347074092831"
GROUP = "JfCgMYlIEjhK8X2BuQe5eY"
PENDING_UPLOAD = "partage-en-1200x628.png"  # binary, web upload pending (P2)
# Internal sources excluded from deployment (.cfignore/.assetsignore, robots):
# not published pages, so not audited as content.
INTERNAL_PREFIXES = ("apercu-", "scene-")
COUNTRY_SLUGS = (
    "benin", "burkina-faso", "canada", "cote-divoire", "etats-unis",
    "maroc", "niger", "nigeria", "senegal", "togo", "union-europeenne",
)


class PageAuditor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.html_lang = None
        self.title = ""
        self.in_title = False
        self.metas = []
        self.links = []
        self.anchors = []
        self.imgs = []
        self.ld_json = []
        self.in_ld = False
        self.ld_buf = ""
        self.ids = []
        self.dup_ids = []
        self.has_main = False
        self.has_footer = False
        self.h1_count = 0
        self.current_a = None
        self.stack = []
        self.tag_errors = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            if d["id"] in self.ids:
                self.dup_ids.append(d["id"])
            self.ids.append(d["id"])
        if tag == "html":
            self.html_lang = d.get("lang")
        elif tag == "title":
            self.in_title = True
        elif tag == "meta":
            self.metas.append(d)
        elif tag == "link":
            self.links.append(d)
        elif tag == "img":
            self.imgs.append(d)
        elif tag == "a":
            self.current_a = {"attrs": d, "text": ""}
        elif tag == "script" and d.get("type") == "application/ld+json":
            self.in_ld = True
            self.ld_buf = ""
        elif tag == "main":
            self.has_main = True
        elif tag == "footer":
            self.has_footer = True
        elif tag == "h1":
            self.h1_count += 1
        if tag in ("div", "main", "header", "footer", "section"):
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "a" and self.current_a is not None:
            self.anchors.append(self.current_a)
            self.current_a = None
        elif tag == "script" and self.in_ld:
            self.ld_json.append(self.ld_buf)
            self.in_ld = False
        if tag in ("div", "main", "header", "footer", "section"):
            if not self.stack or self.stack[-1] != tag:
                self.tag_errors.append(f"unexpected </{tag}> (stack top={self.stack[-1] if self.stack else None})")
            else:
                self.stack.pop()

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.current_a is not None:
            self.current_a["text"] += data
        if self.in_ld:
            self.ld_buf += data


def meta_values(auditor, key):
    return [m.get("content", "") for m in auditor.metas
            if m.get("property") == key or m.get("name") == key]


def image_dimensions(path):
    """Real (width, height) of a PNG or JPEG file, stdlib only."""
    with open(path, "rb") as fh:
        head = fh.read(32)
        if head[:8] == b"\x89PNG\r\n\x1a\n" and len(head) >= 24:
            return struct.unpack(">II", head[16:24])
        if head[:2] == b"\xff\xd8":  # JPEG: scan segments for SOF0/SOF2
            fh.seek(2)
            while True:
                marker = fh.read(2)
                if len(marker) < 2 or marker[0] != 0xFF:
                    return None
                size = struct.unpack(">H", fh.read(2))[0]
                if marker[1] in (0xC0, 0xC2):
                    data = fh.read(5)
                    return struct.unpack(">HH", data[1:5])[::-1]
                fh.seek(size - 2, 1)
    return None


def check_headers(errors):
    """_headers (Cloudflare Pages) conformity."""
    if not os.path.exists("_headers"):
        errors.append("_headers: missing")
        return
    blocks = {}  # path -> {header: value}
    current = None
    for lineno, line in enumerate(open("_headers", encoding="utf-8"), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            current = line.strip()
            if not current.startswith("/"):
                errors.append(f"_headers:{lineno}: path must start with / ({current!r})")
            if current in blocks:
                errors.append(f"_headers:{lineno}: duplicate block {current}")
            blocks[current] = {}
        else:
            if current is None or ":" not in line:
                errors.append(f"_headers:{lineno}: malformed header line {line.strip()!r}")
                continue
            name, value = line.strip().split(":", 1)
            blocks[current][name.strip()] = value.strip()
    if len(blocks) > 100:
        errors.append(f"_headers: {len(blocks)} blocks > Cloudflare Pages limit 100")
    required = {
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains; preload",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "X-Frame-Options": "DENY",
        "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
    }
    global_block = blocks.get("/*", {})
    for name, value in required.items():
        if global_block.get(name) != value:
            errors.append(f"_headers: /* {name}={global_block.get(name)!r} != {value!r}")
    for path in ("/*.html", "/*.png", "/drapeaux/*"):
        if "Cache-Control" not in blocks.get(path, {}):
            errors.append(f"_headers: {path} missing Cache-Control")


def main():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    os.chdir(root)

    all_files = set()
    for dp, _, fns in os.walk("."):
        parts = dp.split(os.sep)
        if ".git" in parts or ".github" in parts:
            continue
        for fn in fns:
            all_files.add(os.path.normpath(os.path.join(dp, fn)))

    errors = []
    warnings = []

    # --- Sitemap: valid XML, unique locs, lastmod, hreflang alternates ---
    ns = {
        "s": "http://www.sitemaps.org/schemas/sitemap/0.9",
        "x": "http://www.w3.org/1999/xhtml",
    }
    sitemap_locs = set()
    try:
        sitemap_tree = ET.parse("sitemap.xml")
    except (ET.ParseError, FileNotFoundError) as exc:
        errors.append(f"sitemap.xml: invalid or missing ({exc})")
        sitemap_tree = None
    if sitemap_tree is not None:
        urls = sitemap_tree.findall("s:url", ns)
        if len(urls) != 26:
            errors.append(f"sitemap.xml: {len(urls)} URLs (expected 26)")
        for u in urls:
            loc_el = u.find("s:loc", ns)
            loc = loc_el.text if loc_el is not None else None
            if not loc or not loc.startswith(BASE_URL):
                errors.append(f"sitemap.xml: bad loc {loc!r}")
                continue
            if loc in sitemap_locs:
                errors.append(f"sitemap.xml: duplicate loc {loc}")
            sitemap_locs.add(loc)
            lastmod_el = u.find("s:lastmod", ns)
            lastmod = lastmod_el.text if lastmod_el is not None else None
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", lastmod or ""):
                    raise ValueError
                datetime.date.fromisoformat(lastmod)
            except ValueError:
                errors.append(f"sitemap.xml: {loc} lastmod={lastmod!r} (expected YYYY-MM-DD)")
            langs = {l.get("hreflang") for l in u.findall("x:link", ns)}
            if langs != {"fr", "en", "x-default"}:
                errors.append(f"sitemap.xml: {loc} hreflang={sorted(langs)}")

    if "404.html" not in all_files:
        errors.append("404.html: missing")
    check_headers(errors)

    all_html = sorted(glob.glob("*.html"))
    html_files = [f for f in all_html if not f.startswith(INTERNAL_PREFIXES)]
    excluded = len(all_html) - len(html_files)
    hreflang_map = {}
    titles = {}
    descriptions = {}
    pending_pages = []
    country_styles = {}

    # 1. SVG viewBox check
    for fn in sorted(os.listdir("drapeaux")):
        if fn.endswith(".svg"):
            txt = open(os.path.join("drapeaux", fn), encoding="utf-8").read()
            if "viewBox=" not in txt:
                errors.append(f"drapeaux/{fn}: missing viewBox")

    # 2. Check each HTML file
    for fn in html_files:
        raw = open(fn, encoding="utf-8").read()
        a = PageAuditor()
        a.feed(raw)
        expected_lang = "en" if (fn == "en.html" or fn.endswith("-en.html")) else "fr"
        expected_url = BASE_URL if fn == "index.html" else f"{BASE_URL}{fn}"
        is_404 = fn == "404.html"
        title = a.title.strip()
        desc_list = meta_values(a, "description")
        desc = desc_list[0] if desc_list else ""

        if a.html_lang != expected_lang:
            errors.append(f"{fn}: html lang={a.html_lang!r} != {expected_lang!r}")
        if not title:
            errors.append(f"{fn}: missing <title>")
        if not a.has_main:
            errors.append(f"{fn}: missing <main>")
        if not a.has_footer:
            errors.append(f"{fn}: missing <footer>")
        if a.h1_count != 1:
            errors.append(f"{fn}: h1 count={a.h1_count} (expected 1)")
        if a.dup_ids:
            errors.append(f"{fn}: duplicate IDs {a.dup_ids}")
        if a.tag_errors:
            errors.append(f"{fn}: nesting errors {a.tag_errors[:3]}")
        if a.stack:
            errors.append(f"{fn}: unclosed tags {a.stack}")
        if "fonts.googleapis" in raw or "fonts.gstatic" in raw:
            errors.append(f"{fn}: external font (must stay light)")

        # Identifiers intact on every published page
        if PIXEL_ID not in raw:
            errors.append(f"{fn}: missing Meta Pixel {PIXEL_ID}")
        if WHATSAPP not in raw:
            errors.append(f"{fn}: missing WhatsApp number")
        if not is_404 and GROUP not in raw:
            errors.append(f"{fn}: missing WhatsApp group link")

        if is_404:
            # Utility page: OUT of sitemap, noindex, no canonical/hreflang pair.
            if expected_url in sitemap_locs:
                errors.append("404.html: must not be in sitemap.xml")
            robots = [m.get("content", "") for m in a.metas
                      if m.get("name", "").lower() == "robots"]
            if not any("noindex" in r for r in robots):
                errors.append("404.html: missing robots noindex")
        else:
            if expected_url not in sitemap_locs:
                errors.append(f"{fn}: missing from sitemap.xml")
            canon = [l.get("href") for l in a.links if "canonical" in l.get("rel", "").split()]
            if canon != [expected_url]:
                errors.append(f"{fn}: canonical={canon} != [{expected_url}]")
            hl = {
                l.get("hreflang"): l.get("href")
                for l in a.links
                if l.get("rel") == "alternate" and l.get("hreflang")
            }
            hreflang_map[fn] = hl
            for req in ("fr", "en", "x-default"):
                if req not in hl:
                    errors.append(f"{fn}: missing hreflang={req}")

            # SEO lengths (P3): title 50-60, description 140-160, unique
            if not 50 <= len(title) <= 60:
                errors.append(f"{fn}: <title> {len(title)} chars (expected 50-60)")
            if len(desc_list) != 1:
                errors.append(f"{fn}: {len(desc_list)} meta descriptions (expected 1)")
            elif not 140 <= len(desc) <= 160:
                errors.append(f"{fn}: meta description {len(desc)} chars (expected 140-160)")
            if title in titles:
                errors.append(f"{fn}: duplicate <title> with {titles[title]}")
            titles[title] = fn
            if desc in descriptions:
                errors.append(f"{fn}: duplicate meta description with {descriptions[desc]}")
            descriptions[desc] = fn
            # og/twitter sync with title/description
            for key, expected in (("og:title", title), ("twitter:title", title),
                                  ("og:description", desc), ("twitter:description", desc)):
                vals = meta_values(a, key)
                if vals != [expected]:
                    errors.append(f"{fn}: {key} not synced with {'title' if 'title' in key else 'description'}")

        # Social image: present, og == twitter, alt, declared == real size
        og_img = meta_values(a, "og:image")
        tw_img = meta_values(a, "twitter:image")
        if len(og_img) != 1 or len(tw_img) != 1:
            errors.append(f"{fn}: og:image x{len(og_img)} / twitter:image x{len(tw_img)} (expected 1 each)")
        elif og_img != tw_img:
            errors.append(f"{fn}: og:image != twitter:image")
        else:
            val = og_img[0]
            rel_path = val.replace(BASE_URL, "") if val.startswith(BASE_URL) else None
            declared = (meta_values(a, "og:image:width"), meta_values(a, "og:image:height"))
            if rel_path is None:
                errors.append(f"{fn}: og:image not on {BASE_URL} -> {val}")
            elif rel_path == PENDING_UPLOAD and rel_path not in all_files:
                pending_pages.append(fn)
                if declared != (["1200"], ["628"]):
                    errors.append(f"{fn}: og:image declared size {declared} != 1200x628 (pending upload)")
            elif rel_path not in all_files:
                errors.append(f"{fn}: broken social image -> {val}")
            else:
                real = image_dimensions(rel_path)
                if real is None:
                    errors.append(f"{fn}: cannot read dimensions of {rel_path}")
                elif declared != ([str(real[0])], [str(real[1])]):
                    errors.append(f"{fn}: og:image declared {declared} != real {real} ({rel_path})")
            for key in ("og:image:alt", "twitter:image:alt"):
                vals = meta_values(a, key)
                if len(vals) != 1 or not vals[0].strip():
                    errors.append(f"{fn}: {key} missing/empty")

        # Assets in <link>
        for l in a.links:
            href = l.get("href", "")
            rel = l.get("rel", "")
            if rel in ("icon", "shortcut icon", "apple-touch-icon") and href.startswith("/"):
                if href.lstrip("/") not in all_files:
                    errors.append(f"{fn}: broken {rel} -> {href}")

        # Images
        for img in a.imgs:
            src = img.get("src", "")
            if not src.startswith(("http://", "https://", "data:")):
                clean = src.split("?")[0].lstrip("/")
                if clean not in all_files:
                    errors.append(f"{fn}: broken img -> {src}")
            if "alt" not in img:
                errors.append(f"{fn}: img missing alt -> {src}")
            if "width" not in img or "height" not in img:
                errors.append(f"{fn}: img missing width/height -> {src}")

        # Anchors
        for an in a.anchors:
            href = an["attrs"].get("href", "")
            if href.startswith("#"):
                target = href[1:]
                if target and target not in a.ids:
                    errors.append(f"{fn}: broken anchor -> {href}")
            elif href.startswith(("http://", "https://")):
                if an["attrs"].get("target") == "_blank" and "noopener" not in an["attrs"].get("rel", ""):
                    errors.append(f"{fn}: target=_blank without noopener -> {href}")
            elif href and not href.startswith(("mailto:", "tel:", "javascript:")):
                clean = href.split("?")[0].split("#")[0].lstrip("/") or "index.html"
                if clean not in all_files:
                    errors.append(f"{fn}: broken link -> {href}")

        # JSON-LD: valid, url, description synced when present/required
        for blk in a.ld_json:
            try:
                data = json.loads(blk)
            except json.JSONDecodeError as exc:
                errors.append(f"{fn}: invalid JSON-LD ({exc})")
                continue
            if data.get("@type") in ("FinancialService", "Service", "WebPage"):
                if data.get("url") != expected_url:
                    errors.append(f"{fn}: JSON-LD url={data.get('url')} != {expected_url}")
            if data.get("@type") in ("FinancialService", "Service"):
                if data.get("description") != desc:
                    errors.append(f"{fn}: JSON-LD description not synced with meta description")

        # Meta Pixel Lead: exactly one chain, no double listener/call site.
        # Delegated document listener covers every WhatsApp link; the popup
        # button is excluded there and sends its own single Lead.
        checks = {
            "delegated click listener": raw.count("document.addEventListener('click'"),
            "Lead call site": raw.count("fbq('track', 'Lead'"),
            "pixel init": raw.count(f"fbq('init', '{PIXEL_ID}')"),
            "PageView": raw.count("fbq('track', 'PageView')"),
        }
        if not is_404:  # 404 has no popup: its Lead lives in the listener
            checks["mboapayLead definition"] = raw.count("window.mboapayLead = function")
        for label, count in checks.items():
            if count != 1:
                errors.append(f"{fn}: {label} x{count} (expected exactly 1)")
        if 'closest(\'a[href*="wa.me"], a[href*="chat.whatsapp.com"]\')' not in raw \
                or "lien.id === 'popup-wa-btn'" not in raw:
            errors.append(f"{fn}: incomplete WhatsApp Lead tracking (delegated listener / popup exclusion)")
        if "_mboapayLead" not in raw or "< 1000" not in raw:
            errors.append(f"{fn}: missing anti-double Lead guard (1s)")
        if not is_404:
            if raw.count("getElementById('popup-wa-btn').addEventListener('click'") != 1:
                errors.append(f"{fn}: popup Lead listener != 1")
            if "setTimeout(toutAfficher" not in raw:
                errors.append(f"{fn}: missing IntersectionObserver fallback timeout")

        # Country pages: one identical main CSS block (P3 uniformity)
        slug = fn[:-8] if fn.endswith("-en.html") else fn[:-5]
        if slug in COUNTRY_SLUGS:
            styles = re.findall(r"<style[^>]*>(.*?)</style>", raw, re.S)
            if styles:
                country_styles.setdefault(styles[0], []).append(fn)
            for legacy in ("drapeau-badge", "ligne-taux", "barre-cachee"):
                if legacy in raw:
                    errors.append(f"{fn}: legacy CSS class {legacy} (uniformised away)")

    if len(country_styles) > 1:
        groups = ["+".join(sorted(v)) for v in country_styles.values()]
        errors.append(f"country pages: {len(country_styles)} distinct main CSS blocks ({'; '.join(groups)})")

    # 3. Hreflang reciprocity
    for fn, hl in sorted(hreflang_map.items()):
        fr_file = hl.get("fr", "").replace(BASE_URL, "") or "index.html"
        en_file = hl.get("en", "").replace(BASE_URL, "") or "index.html"
        if fr_file not in hreflang_map or en_file not in hreflang_map:
            errors.append(f"{fn}: hreflang points to missing file ({fr_file}, {en_file})")
        elif hreflang_map[fr_file].get("en") != hl.get("en") or hreflang_map[en_file].get("fr") != hl.get("fr"):
            errors.append(f"{fn}: non-reciprocal hreflang")

    # 4. Sitemap extras
    for loc in sorted(sitemap_locs):
        rel = loc.replace(BASE_URL, "") or "index.html"
        if rel not in all_files:
            errors.append(f"sitemap.xml: missing file for {loc}")

    if pending_pages:
        warnings.append(
            f"{PENDING_UPLOAD}: absent du depot, upload web en attente "
            f"({len(pending_pages)} pages EN pointent dessus: {', '.join(sorted(pending_pages))}); "
            "ne pas fusionner vers main avant le depot de l'image"
        )

    print(f"Audited {len(html_files)} HTML pages ({excluded} internal excluded), "
          f"{len(sitemap_locs)} sitemap URLs.")
    print(f"Errors: {len(errors)} | Warnings: {len(warnings)}")
    for e in errors:
        print(f"  ERROR: {e}")
    for w in warnings:
        print(f"  WARNING: {w}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
