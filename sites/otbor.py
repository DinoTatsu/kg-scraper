import json
import re

import requests
from bs4 import BeautifulSoup

from scraper import HEADERS, NOISE_TAGS, Site, fetch, in_parallel
from sites.sot import unescape_nuxt

ADMIN_API = "https://admin-otbor.sot.kg/wp-json/wp/v2/posts"
PER_PAGE = 100


class Otbor(Site):
    """otbor.sot.kg, the Council for Judicial Affairs — judge selection notices.

    The same Nuxt front end the rest of the sot.kg family runs on, so the page
    ships its article only inside window.__NUXT__ and never in the DOM. Unlike
    sot.kg the payload has no post-content-area to pick out; the article is the
    `text` key of its `post` object, which is read off the still-escaped payload so
    that the quotes inside the article's own markup cannot end the match early.
    The headline is in the page <title>.

    Discovery goes around the front end entirely. Its category pages paginate
    client-side — ?page= changes nothing server-side — but the WordPress backend
    the app reads from, admin-otbor.sot.kg, answers the REST API and names every
    post; the slugs it gives are the ones the public /post/<slug> pages use. The
    API itself is no use for the text, since it returns only the Russian side of
    each post, which is also why extract drops anything with no Kyrgyz letters.
    """

    name = "otbor.sot.kg"
    base_url = "https://otbor.sot.kg"
    link_pattern = r"/post/[a-z0-9-]+"
    title_selector = "title"
    kyrgyz_letters = "өүңӨҮҢ"

    def index_links(self, threads):
        """Every post, named by the backend's REST API and addressed on the front end."""
        first = requests.get(ADMIN_API, headers=HEADERS, timeout=30,
                             params={"per_page": PER_PAGE, "page": 1, "_fields": "slug"})
        pages = int(first.headers.get("X-WP-TotalPages", 1))
        print(f"{self.name}: {first.headers.get('X-WP-Total', '?')} posts "
              f"over {pages} listing pages")

        def slugs(page):
            body = fetch(f"{ADMIN_API}?per_page={PER_PAGE}&page={page}&_fields=slug")
            try:
                return [record["slug"] for record in json.loads(body)]
            except (TypeError, ValueError):
                return []

        found = in_parallel(slugs, range(1, pages + 1), threads, f"{self.name} listing")
        return [f"{self.base_url}/post/{slug}"
                for page_slugs in found for slug in page_slugs]

    def page_count(self):
        """No page crawling: the backend's API already names every post."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("otbor.sot.kg is crawled from its WordPress backend")

    def extract(self, url, html):
        """Title from the page <title>, body from the post object in the payload.

        None when the post carries no Kyrgyz letters — that is a Russian-only
        notice, which the front end serves as-is under the Kyrgyz locale.
        """
        head = BeautifulSoup(html, "lxml").select_one(self.title_selector)
        title = head.get_text(strip=True) if head else ""
        match = re.search(r'\bpost:\{.*?\btext:"((?:[^"\\]|\\.)*)"', html, re.S)
        if not match:
            return None
        soup = BeautifulSoup(unescape_nuxt(match.group(1)), "lxml")
        for tag in soup(NOISE_TAGS):
            tag.decompose()
        text = re.sub(r"\n{2,}", "\n", soup.get_text("\n", strip=True))
        if not any(letter in title + text for letter in self.kyrgyz_letters):
            return None
        return {"url": url, "title": title, "text": text}
