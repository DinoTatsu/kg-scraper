import re

import requests

from scraper import HEADERS, Site, in_parallel, sitemap_links

SITEMAP_INDEX = "https://www.azattyk.org/sitemap.xml"


class Azattyk(Site):
    name = "azattyk.org"
    base_url = "https://www.azattyk.org"
    link_pattern = r"/a/\d+\.html"
    body_selector = "div.wsw"

    def index_links(self, threads):
        """Every article back to 2008, from 27 gzipped sitemaps."""
        index = requests.get(SITEMAP_INDEX, headers=HEADERS, timeout=30).text
        sitemaps = re.findall(r"<loc>(.*?)</loc>", index)
        pattern = self.base_url + self.link_pattern
        found = in_parallel(lambda url: sitemap_links(url, pattern), sitemaps, threads)
        return [link for links in found for link in links]

    def page_count(self):
        """No page crawling: /news?p= only reaches ~1200 recent articles that the
        sitemap already covers, and robots.txt disallows /*?p=*."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("azattyk.org is crawled from its sitemap")
