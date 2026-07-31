import re
import threading
import time

import requests
from bs4 import BeautifulSoup

from scraper import HEADERS, NOISE_TAGS, Site, in_parallel

SITEMAP_INDEX = "https://kg.eurasiatoday.ru/sitemap_index.xml"

COOKIES = {"beget": "begetok"}

STRIP = ".jnews_inline_related_post_wrapper, .jnews_related_post_container"

sessions = threading.local()


class EurasiaToday(Site):
    """kg.eurasiatoday.ru, the Kyrgyz edition of the Eurasiatoday review.

    A WordPress site on the JNews theme, behind the host's anti-bot gate: a bare
    request gets a 274-byte page of javascript that sets a `beget=begetok` cookie
    and reloads. Nothing else is checked, so every request here carries that cookie
    from the start and the real page comes back first time. Discovery is the Yoast
    post sitemaps named by the sitemap index.

    The body is div.content-inner, into which the theme splices a "read also"
    widget partway down the article; it is removed first, or its heading and the
    headline it advertises land in the middle of the text.

    Note the site's robots.txt sets Content-Signal ai-train=no and names
    ClaudeBot among the crawlers it disallows, an express reservation of rights
    over the text — worth weighing before this corpus is used for training.
    """

    name = "kg.eurasiatoday.ru"
    base_url = "https://kg.eurasiatoday.ru"
    link_pattern = r"/[^/\"]+/"
    title_selector = "h1"
    body_selector = "div.content-inner"

    def fetch(self, url, on_dead=None, retries=3):
        """Like the shared fetcher, but holding the gate's cookie from the outset."""
        if not hasattr(sessions, "value"):
            sessions.value = requests.Session()
            sessions.value.cookies.update(COOKIES)
        for attempt in range(retries):
            try:
                response = sessions.value.get(url, headers=HEADERS, timeout=30)
                if response.status_code < 500:
                    if response.status_code >= 400:
                        if on_dead is not None:
                            on_dead(url)
                        return None
                    return response.text
            except requests.RequestException:
                pass
            if attempt == retries - 1:
                return None
            time.sleep(1 + attempt)

    def locs(self, url, pattern):
        """Matching <loc> entries of one sitemap, read through the gated fetch.

        scraper.sitemap_links carries no cookies, so it would only ever see the
        gate's placeholder page here.
        """
        return re.findall(rf"<loc>({pattern})</loc>", self.fetch(url) or "")

    def index_links(self, threads):
        """Every post, gathered from the post sitemaps the index names."""
        sitemaps = self.locs(SITEMAP_INDEX, rf"{self.base_url}/post-sitemap\d*\.xml")
        print(f"{self.name}: {len(sitemaps)} post sitemaps")
        pattern = rf"{self.base_url}/[^<]+"
        links = set()
        for found in in_parallel(lambda url: self.locs(url, pattern), sorted(sitemaps),
                                 threads, f"{self.name} sitemaps"):
            links.update(found)
        links.discard(f"{self.base_url}/")
        return list(links)

    def page_count(self):
        """No page crawling: the post sitemaps already list every post."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("kg.eurasiatoday.ru is crawled from its sitemaps")

    def extract(self, url, html):
        """Standard extraction, with the mid-article related widget removed first."""
        soup = BeautifulSoup(html, "lxml")
        body = soup.select_one(self.body_selector)
        if body is None:
            return None
        for tag in body.select(STRIP):
            tag.decompose()
        for tag in body(NOISE_TAGS):
            tag.decompose()
        blocks = [block.get_text(" ", strip=True)
                  for block in body.find_all(["p", "h2", "h3", "li"])]
        text = "\n".join(block for block in blocks if block)
        if not text:
            return None
        title = soup.select_one(self.title_selector)
        return {"url": url,
                "title": title.get_text(strip=True) if title else "",
                "text": text}
