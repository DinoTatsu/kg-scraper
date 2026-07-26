import re

import requests

from scraper import HEADERS, Site

LISTING = "https://www.vb.kg/kg/"


class Vb(Site):
    name = "vb.kg"
    base_url = "https://www.vb.kg"
    link_pattern = r"/kg/doc/\d+_"
    title_selector = "h1"
    body_selector = "div.topic-text"

    def page_count(self):
        """No page crawling: /kg/ has no pagination and rejects ?page=, ?p= and
        ?PAGEN_1=, so index_links sweeps the ID range instead."""
        return 0

    def index_links(self, threads):
        """Kyrgyz articles, /kg/doc/N_slug.html.

        The slug is decorative — /kg/doc/N_x.html serves the same article — so the
        IDs alone are enough. The Kyrgyz section has its own small ID space
        (~11,800) separate from the Russian side's ~460,000. About 80% of the IDs
        are live; parse fetches each once and drops the 404s.
        """
        html = requests.get(LISTING, headers=HEADERS, timeout=30).text
        newest = max(int(number) for number in re.findall(r"/kg/doc/(\d+)_", html))
        return [f"{self.base_url}/kg/doc/{number}_x.html"
                for number in range(1, newest + 1)]

    def page_url(self, index):
        raise NotImplementedError("vb.kg is crawled by sweeping article IDs")
