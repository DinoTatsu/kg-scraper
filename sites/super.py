import re

import requests

from scraper import HEADERS, Site, last_page_number


class Super(Site):
    """super.kg.

    News and newspaper pages use different templates and never both on one page,
    so the combined body selector cannot pick the wrong one.
    """

    name = "super.kg"
    base_url = "https://www.super.kg"
    link_pattern = r"/kabar/news/\d+"
    body_selector = "div.inside-text, div.artxt"
    title_selector = "h1, h4"

    def page_url(self, index):
        """The news feed: /kabar?page=1 onwards."""
        return f"{self.base_url}/kabar?page={index + 1}"

    def page_count(self):
        return last_page_number(f"{self.base_url}/kabar")

    def index_links(self, threads):
        """Super-Info newspaper articles, /article/show/N.

        Their listing ignores ?page= and keeps returning the same 20 articles, so
        the whole ID range is swept instead. Only ~57% of the IDs are live; parse
        fetches each once and drops the 404s.
        """
        html = requests.get(f"{self.base_url}/article", headers=HEADERS, timeout=30).text
        newest = max(int(number) for number in re.findall(r"/article/show/(\d+)", html))
        return [f"{self.base_url}/article/show/{number}"
                for number in range(1, newest + 1)]
