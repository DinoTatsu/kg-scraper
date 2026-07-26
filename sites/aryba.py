import re

import requests

from scraper import HEADERS, Site, fetch, in_parallel, sitemap_links


class Aryba(Site):
    """aryba.kg, Kyrgyz news.

    A DataLife Engine site with no working global pagination — /page/N/ serves the
    same front page for every N — and a sitemap.xml frozen in 2020 at the oldest
    ~1200 articles. What does paginate is each section, /<category>/page/N/, so
    discovery walks every category the front page links to until a section stops
    turning up articles it has not already shown, then folds in the stale sitemap
    to keep the very oldest posts. The article body is DLE's fullstory block.
    """

    name = "aryba.kg"
    base_url = "https://aryba.kg"
    link_pattern = r"/[a-z][a-z-]*/\d+-[^/]+\.html"
    body_selector = "#fullstory-content"

    def index_links(self, threads):
        """Every article, gathered by paginating each section to its end.

        A section's pages carry a constant sidebar of popular links above the
        feed, so the walk stops once a whole batch of pages adds nothing the
        section had not already shown — which is what happens when its feed runs
        out and only that sidebar repeats. Sections come from the front page's own
        article links so a new one needs no code change.
        """
        home = requests.get(self.base_url, headers=HEADERS, timeout=30).text
        categories = sorted(set(re.findall(r'/([a-z][a-z-]*)/\d+-[^"]+\.html', home)))
        found = {}
        for category in categories:
            seen = set()
            index = 0
            while True:
                page_urls = [f"{self.base_url}/{category}/page/{index + offset + 1}/"
                             for offset in range(threads)]
                new = 0
                for html in in_parallel(fetch, page_urls, threads):
                    for link in self.find_links(html):
                        found.setdefault(link)
                        if link not in seen:
                            seen.add(link)
                            new += 1
                index += threads
                if new == 0:
                    break
        pattern = rf"{self.base_url}/[a-z-]+/\d+-[^<]+"
        for link in sitemap_links(f"{self.base_url}/sitemap.xml", pattern):
            found.setdefault(link)
        return list(found)

    def page_count(self):
        """No linear page crawl: /page/N/ is broken, so index_links does the
        section-by-section walk instead."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("aryba.kg is crawled section by section")
