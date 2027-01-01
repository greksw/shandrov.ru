"""Run after Astro. Check generated pages and keep both sitemap entry points."""
from datetime import date
from html.parser import HTMLParser
import json
import struct
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path("dist")
ORIGIN = "https://" + json.loads(Path("package.json").read_text())["name"]
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("", NS)


def require(condition, detail):
    if not condition:
        raise SystemExit(f"SEO check failed: {detail}")


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.canonical = []
        self.languages = {}
        self.links = []
        self.meta = {}
        self.titles = []
        self.ld = []
        self.heading = ""
        self.capture = None
        self.h1 = 0
        self.lang = ""
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        href = a.get("href", "")
        if tag == "title":
            self.titles.append("")
            self.capture = tag
        elif tag == "script" and a.get("type") == "application/ld+json":
            self.ld.append("")
            self.capture = tag
        elif tag == "html":
            self.lang = a.get("lang")
        elif tag == "h1":
            self.h1 += 1
            self.capture = tag
        elif tag == "a" and href:
            self.links.append(href)
        elif tag == "meta":
            self.meta[a.get("name") or a.get("property")] = a.get("content", "")
        elif tag == "link":
            if a.get("rel") == "canonical":
                self.canonical.append(href)
            if a.get("rel") == "alternate" and a.get("hreflang"):
                lang = a["hreflang"]
                require(lang not in self.languages, f"duplicate {lang}: {href}")
                self.languages[lang] = href


    def handle_data(self, data):
        if self.capture == "title":
            self.titles[-1] += data
        elif self.capture == "script":
            self.ld[-1] += data
        elif self.capture == "h1":
            self.heading += data

    def handle_endtag(self, tag):
        if tag == self.capture:
            self.capture = None


def validate_meta(page, url):
    m = page.meta
    require(len(page.titles) == 1 and page.titles[0].strip(), f"title {url}")
    title = page.titles[0]
    require(page.lang in {"en", "ru"} and set(page.languages) == {"ru", "en", "x-default"},
            f"language alternates {url}")
    for prefix in ("og", "twitter"):
        require(m.get(prefix + ":title") == title and
                m.get(prefix + ":description") == m["description"], f"{prefix} text {url}")
        require(m.get(prefix + ":image:alt"), f"{prefix} alt {url}")
    image = m.get("og:image", "")
    require(image.startswith(ORIGIN + "/") and m.get("twitter:image") == image
            and m.get("twitter:card") == "summary_large_image", f"social image {url}")
    require(m.get("og:url") == url and m.get("og:image:type") == "image/png"
            and m.get("og:image:width") == "1200" and m.get("og:image:height") == "630",
            f"Open Graph {url}")
    require(len(page.ld) == 1, f"JSON-LD count {url}")
    schema = json.loads(page.ld[0])
    require(schema.get("@context") == "https://schema.org", f"schema context {url}")
    graph = schema["@graph"]
    matching = [n for n in graph if n.get("url") == url and n.get("inLanguage") == page.lang]
    require(len(matching) == 1, f"localized entity {url}")
    entity = matching[0]
    require(entity.get("image") == image and entity.get("description") == m["description"],
            f"schema metadata {url}")
    return entity, graph


def check_png(path):
    with path.open("rb") as stream:
        head = stream.read(24)
    require(head[:8] == b"\x89PNG\r\n\x1a\n" and head[16:24] == struct.pack(">II", 1200, 630),
            f"PNG dimensions {path}")


def main():
    index = ET.parse(ROOT / "sitemap-index.xml")
    children = [e.text for e in index.findall("{*}sitemap/{*}loc")]
    require(children == [ORIGIN + "/sitemap-0.xml"], "review sitemap split before publishing")
    tree = ET.parse(ROOT / "sitemap-0.xml")
    pages = {}
    # Editorial dates remain stable across rebuilds and shallow Git checkouts.
    dates = json.loads(Path("scripts/content-dates.json").read_text())
    dated = 0
    for item in tree.findall("{*}url"):
        url = item.findtext("{*}loc")
        require(url and url.startswith(ORIGIN + "/") and url.endswith("/") and url not in pages, url)
        path = ROOT / url[len(ORIGIN)+1:] / "index.html"
        require(path.is_file(), f"missing {url}")
        page = pages[url] = Page(path)
        require(page.canonical == [url], f"canonical {url}: {page.canonical}")
        require(page.h1 == 1 and page.meta.get("description"), f"H1 or description {url}")
        for name in ("robots", "googlebot"):
            tokens = page.meta.get(name, "").lower().replace(",", " ").split()
            require(not {"noindex", "none"}.intersection(tokens), f"{name} {url}")
        entity, graph = validate_meta(page, url)
        require(entity["@type"] in {"ProfilePage", "WebPage"}, f"page type {url}")
        refs = {node.get("@id"): node["@type"] for node in graph if "@id" in node}
        require(refs.get(entity["isPartOf"]["@id"]) == "WebSite", f"site {url}")
        if entity["@type"] == "ProfilePage":
            require(refs.get(entity["mainEntity"]["@id"]) == "Person", f"profile {url}")
        check_png(ROOT / urlsplit(page.meta["og:image"]).path.lstrip("/"))
        stamp = dates.get(urlsplit(url).path)
        require(stamp, f"add verified content date for {url}")
        value = date.fromisoformat(stamp).isoformat()
        last = item.find("{*}lastmod")
        if last is None:
            last = ET.SubElement(item, f"{{{NS}}}lastmod")
        last.text = value
        dated += 1

    require({ORIGIN + key for key in dates} == set(pages), "review content dates")
    expected = {ORIGIN + "/" + p.relative_to(ROOT).as_posix()[:-len("index.html")]
                for p in ROOT.rglob("index.html") if p.parent != ROOT / "404"}
    require(pages and expected == set(pages), f"sitemap delta {expected ^ set(pages)}")
    require("noindex" in Page(ROOT / "404.html").meta.get("robots", ""), "404.html")
    broken = set()
    for url, page in pages.items():
        langs = page.languages
        require(langs.get(page.lang) == url, f"self hreflang {url}")
        for lang, target in langs.items():
            require(target in pages, f"{url} -> {target}")
            other = pages[target]
            require(lang == "x-default" or lang == other.lang, f"{lang}: {target}")
            require(langs == other.languages, f"asymmetric translations {url} / {target}")
        for href in page.links:
            dest = urlsplit(urljoin(url, href))
            if dest.netloc != urlsplit(ORIGIN).netloc:
                continue
            path = dest.path
            if path.endswith("/") and ORIGIN + path not in pages:
                broken.add((url, path))
    for source, path in sorted(broken):
        print(f"Review internal link: {source} -> {path}")
    require(not broken, "broken internal page links")
    for key, values in (("title", [p.titles[0] for p in pages.values()]),
                        ("description", [p.meta["description"] for p in pages.values()])):
        require(len(set(values)) == len(values), f"duplicate {key}")
    require("Sitemap: " + ORIGIN + "/sitemap.xml" in (ROOT / "robots.txt").read_text().splitlines(),
            "robots sitemap")
    tree.write(ROOT / "sitemap-0.xml", encoding="utf-8", xml_declaration=True)
    (ROOT / "sitemap.xml").write_bytes((ROOT / "sitemap-0.xml").read_bytes())
    print(f"SEO OK: {len(pages)} URLs, {dated} lastmod, {len(broken)} links to review")


if __name__ == "__main__":
    from publication_guard import check
    main()
    check(ROOT)
