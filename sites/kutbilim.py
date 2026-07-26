import re

import requests

from scraper import HEADERS, Site, in_parallel, sitemap_links

SITEMAP_INDEX = "https://kutbilim.kg/sitemap.xml"


class Kutbilim(Site):
    """kutbilim.kg, Kyrgyz news.

    A WordPress site whose Kyrgyz articles sit at /news/inner/<slug>/ with the
    Russian copies under /ru/news/inner/; the sitemap pattern keeps the /ru/ ones
    out. robots.txt disallows */page/, so the listing is not paginated —
    discovery goes through the monthly post sitemaps instead, the same way
    azattyk.org is crawled.
    """

    name = "kutbilim.kg"
    base_url = "https://kutbilim.kg"
    link_pattern = r"/news/inner/"
    body_selector = "div.common_text"

    def index_links(self, threads):
        """Every Kyrgyz article, from the monthly sitemap-pt-news-*.xml files.

        The sitemap index also lists analytics and methodical post types and the
        Russian articles, and only the Kyrgyz news ones are kept.
        """
        index = requests.get(SITEMAP_INDEX, headers=HEADERS, timeout=30).text
        sitemaps = [loc for loc in re.findall(r"<loc>(.*?)</loc>", index)
                    if "sitemap-pt-news-" in loc]
        pattern = r"https://kutbilim\.kg/news/inner/[^<]+"
        found = in_parallel(lambda url: sitemap_links(url, pattern), sitemaps, threads)
        return [link for links in found for link in links]

    def page_count(self):
        """No page crawling: robots.txt disallows */page/, and the sitemap
        already reaches the whole archive."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("kutbilim.kg is crawled from its sitemap")
