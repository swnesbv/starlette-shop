from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse, quote
from urllib.request import urlopen
from urllib.error import HTTPError, URLError
from xml.sax.saxutils import escape

from bs4 import BeautifulSoup

# не ходим по destructive/служебным маршрутам
_EXCLUDE = (
    "/error",
    "/account/logout",
    "/account/delete",
    "/account/update",
    "/privileged/logout",
    "/privileged/delete",
    "/privileged/update",
    "/item/delete",
    "/item/update",
    "/item/create",
    "/item/products/delete",
    "/item/products/update",
    "/item/products/create",
    "/item/purchases/delete",
    "/comment/delete",
    "/comment/",
    "/sitemap/",
)


def generate_sitemap(url):
    root = url.rstrip("/")
    sitemap = set()
    visited = set()
    domain = urlparse(root).netloc
    stack = [url]

    while stack:
        current = stack.pop()
        if current in visited:
            continue
        visited.add(current)
        if not current.startswith(root):
            continue
        path = urlparse(current).path
        if any(path.startswith(p) for p in _EXCLUDE):
            continue
        try:
            with urlopen(quote(current, safe=":/?&=%"), timeout=10) as resp:
                if resp.status != 200:
                    continue
                soup = BeautifulSoup(resp, "html.parser")
        except (HTTPError, URLError, TimeoutError, ValueError) as e:
            print(f" err sitemap.. {current}: {e}")
            continue
        for link in soup.find_all("a", href=True):
            href = link["href"]
            parsed = urlparse(href)
            if parsed.netloc and parsed.netloc != domain:
                continue
            nxt = href if href.startswith("http") else urljoin(root, href)
            sitemap.add(nxt)
            stack.append(nxt)

    today = datetime.now(timezone.utc).date().isoformat()
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for loc in sorted(sitemap):
        lines.append("<url>")
        lines.append(f" <loc>{escape(loc)}</loc>")
        lines.append(f" <lastmod>{today}</lastmod>")
        lines.append("  <changefreq>weekly</changefreq>")
        lines.append("  <priority>0.8</priority>")
        lines.append("</url>")
    lines.append("</urlset>")
    with open("./static/sitemap.xml", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(" sitemap generated successfully..")


if __name__ == "__main__":
    generate_sitemap("http://localhost:8000/")
