from datetime import datetime
from urllib.parse import urljoin, urlparse, urldefrag
from urllib.request import urlopen
from urllib.error import HTTPError, URLError
from xml.sax.saxutils import escape

from bs4 import BeautifulSoup


def generate_sitemap(url: str) -> None:
    root = url.rstrip("/")
    sitemap = set()
    visited = set()
    original_domain = urlparse(root).netloc
    stack = [url]

    while stack:
        current_url = stack.pop()
        if current_url in visited or not current_url.startswith(root):
            continue
        visited.add(current_url)
        try:
            response = urlopen(current_url.replace(" ", "%20"), timeout=10)
        except (HTTPError, URLError, TimeoutError, OSError) as e:
            print(f" err sitemap.. {current_url}: {e}")
            continue

        with response:
            if response.status != 200:
                continue
            if "text/html" not in response.headers.get("Content-Type", "text/html"):
                continue
            soup = BeautifulSoup(response.read(), "html.parser")

        for link in soup.find_all("a", href=True):
            next_url, _ = urldefrag(link["href"])  # фрагменты не плодят дубли
            if not next_url:
                continue
            parsed = urlparse(next_url)
            # ИСПРАВЛЕНО: проверка схемы вместо startswith("http")
            if parsed.scheme and parsed.scheme not in ("http", "https"):
                continue
            if parsed.netloc and parsed.netloc != original_domain:
                continue
            if not parsed.netloc:
                next_url = urljoin(root + "/", next_url)
            sitemap.add(next_url)
            stack.append(next_url)

    today = datetime.now().date().isoformat()
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for i in sorted(sitemap):
        lines += [
            "    <url>",
            f"       <loc>{escape(i)}</loc>",
            f"       <lastmod>{today}</lastmod>",
            "        <changefreq>weekly</changefreq>",
            "        <priority>0.8</priority>",
            "    </url>",
        ]
    lines.append("</urlset>")

    with open("./static/sitemap.xml", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(" sitemap generated successfully..")


if __name__ == "__main__":
    generate_sitemap("http://localhost:8000/")
