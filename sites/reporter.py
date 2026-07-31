import json
import re

import requests
from bs4 import BeautifulSoup

from scraper import HEADERS, NOISE_TAGS, Site, fetch, in_parallel

API = "https://reporter.kg/wp-json/wp/v2/posts"
FIELDS = "link,title,content"
PER_PAGE = 100


class Reporter(Site):
    """reporter.kg, Kyrgyz and Russian news.

    A WordPress site read through its REST API rather than its pages: an article's
    HTML weighs some 200 KB against 7 KB for the same post as JSON, and the JSON
    hands over the body already separated from the ticker, the like buttons and
    the "read also" grid that surround it in the page. Discovery pages through the
    listing asking only for ids — the reply's X-WP-TotalPages header says how many
    pages there are — and every post is then fetched as /wp-json/wp/v2/posts/<id>,
    trimmed with _fields to the three keys the record needs. extract puts back the
    public address the post lives at, which the reply carries in `link`.

    Every story is published twice, once in each language, with no split between
    them in the url space, so extract drops anything whose title and body carry no
    Kyrgyz-only letters.
    """

    name = "reporter.kg"
    base_url = "https://reporter.kg"
    kyrgyz_letters = "өүңӨҮҢ"

    def index_links(self, threads):
        """Every post id the listing pages name, as its trimmed API url."""
        first = requests.get(API, headers=HEADERS, timeout=30,
                             params={"per_page": PER_PAGE, "page": 1, "_fields": "id"})
        pages = int(first.headers.get("X-WP-TotalPages", 1))
        print(f"{self.name}: {first.headers.get('X-WP-Total', '?')} posts "
              f"over {pages} listing pages")

        def ids(page):
            body = fetch(f"{API}?per_page={PER_PAGE}&page={page}&_fields=id")
            try:
                return [record["id"] for record in json.loads(body)]
            except (TypeError, ValueError):
                return []

        found = in_parallel(ids, range(1, pages + 1), threads, f"{self.name} listing")
        return [f"{API}/{post_id}?_fields={FIELDS}"
                for page_ids in found for post_id in page_ids]

    def page_count(self):
        """No page crawling: index_links already walks the whole listing."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("reporter.kg is crawled from its REST API")

    def extract(self, url, html):
        """Title and body from one post's JSON, at the address `link` gives.

        None when nothing in the post reads as Kyrgyz — that is the Russian half
        of the pair.
        """
        try:
            post = json.loads(html)
        except ValueError:
            return None
        title = BeautifulSoup(post.get("title", {}).get("rendered", ""),
                              "lxml").get_text(" ", strip=True)
        soup = BeautifulSoup(post.get("content", {}).get("rendered", ""), "lxml")
        for tag in soup(NOISE_TAGS):
            tag.decompose()
        text = re.sub(r"\n{2,}", "\n", soup.get_text("\n", strip=True))
        if not text:
            return None
        if not any(letter in title + text for letter in self.kyrgyz_letters):
            return None
        return {"url": post.get("link") or url, "title": title, "text": text}
