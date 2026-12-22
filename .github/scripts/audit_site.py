#!/usr/bin/env python3
"""Automated quality, SEO, accessibility, and Meta Pixel audit for Mboapay."""

from html.parser import HTMLParser
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

BASE_URL = "https://mboapay.vercel.app/"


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

    sitemap_tree = ET.parse("sitemap.xml")
    ns = {
        "s": "http://www.sitemaps.org/schemas/sitemap/0.9",
        "x": "http://www.w3.org/1999/xhtml",
    }
    sitemap_locs = {u.find("s:loc", ns).text for u in sitemap_tree.findall("s:url", ns)}

    errors = []
    warnings = []
    html_files = sorted(glob.glob("*.html"))
    hreflang_map = {}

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

        if a.html_lang != expected_lang:
            errors.append(f"{fn}: html lang={a.html_lang!r} != {expected_lang!r}")
        if not a.title.strip():
            errors.append(f"{fn}: missing <title>")
        elif len(a.title.strip()) > 65:
            warnings.append(f"{fn}: long <title> ({len(a.title.strip())} chars)")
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

        # 404.html is a utility page, not indexable content: it must stay
        # OUT of the sitemap, carry noindex, and has no canonical/hreflang
        # pair. It still gets the structural, link, image and Pixel checks.
        is_404 = fn == "404.html"
        if is_404:
            if expected_url in sitemap_locs:
                errors.append("404.html: must not be in sitemap.xml")
            robots = [m.get("content", "") for m in a.metas
                      if m.get("name", "").lower() == "robots"]
            if not any("noindex" in r for r in robots):
                errors.append("404.html: missing robots noindex")
            if "1828137934892724" not in raw:
                errors.append("404.html: missing Meta Pixel")
            if "https://wa.me/2347074092831" not in raw:
                errors.append("404.html: missing direct WhatsApp link")
            if "fonts.googleapis" in raw or "fonts.gstatic" in raw:
                errors.append("404.html: external font (must stay light)")
        else:
            if expected_url not in sitemap_locs:
                errors.append(f"{fn}: missing from sitemap.xml")

            # Canonical + hreflang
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

        # Assets in <link> and <meta>
        for l in a.links:
            href = l.get("href", "")
            rel = l.get("rel", "")
            if rel in ("icon", "shortcut icon", "apple-touch-icon") and href.startswith("/"):
                rel_path = href.lstrip("/")
                if rel_path not in all_files:
                    errors.append(f"{fn}: broken {rel} -> {href}")
        for m in a.metas:
            if m.get("property") == "og:image" or m.get("name") == "twitter:image":
                val = m.get("content", "")
                if val.startswith(BASE_URL):
                    rel_path = val.replace(BASE_URL, "")
                    if rel_path not in all_files:
                        errors.append(f"{fn}: broken social image -> {val}")
            if m.get("name", "").lower() == "description":
                if len(m.get("content", "")) > 165:
                    warnings.append(f"{fn}: long meta description ({len(m.get('content', ''))} chars)")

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

        # JSON-LD
        for blk in a.ld_json:
            try:
                data = json.loads(blk)
            except json.JSONDecodeError as exc:
                errors.append(f"{fn}: invalid JSON-LD ({exc})")
                continue
            if data.get("@type") in ("FinancialService", "Service", "WebPage"):
                if data.get("url") != expected_url:
                    errors.append(f"{fn}: JSON-LD url={data.get('url')} != {expected_url}")

        # Meta Pixel Lead tracking: delegated document click listener, so it
        # also covers buttons placed after the script (bottom bar, floating
        # WhatsApp button); popup button excluded (it has its own listener).
        if "document.addEventListener('click'" not in raw \
                or 'closest(\'a[href*="wa.me"], a[href*="chat.whatsapp.com"]\')' not in raw \
                or "lien.id === 'popup-wa-btn'" not in raw:
            errors.append(f"{fn}: incomplete WhatsApp Lead tracking (delegated listener)")
        # Popup fallback only applies to content pages, not the 404.
        if fn != "404.html" and "setTimeout(toutAfficher" not in raw:
            errors.append(f"{fn}: missing IntersectionObserver fallback timeout")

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

    print(f"Audited {len(html_files)} HTML pages, {len(sitemap_locs)} sitemap URLs.")
    print(f"Errors: {len(errors)} | Warnings: {len(warnings)}")
    for e in errors:
        print(f"  ERROR: {e}")
    if warnings:
        print(f"  ({len(warnings)} SEO length warnings — titles/descriptions > recommended Google snippet length)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
