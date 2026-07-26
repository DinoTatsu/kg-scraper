import re

import requests

from scraper import HEADERS, Site, in_parallel, sitemap_links

SITEMAP_INDEX = "https://pk.kg/sitemap.xml"


class PK(Site):
    """pk.kg, Kyrgyz news.

    A WordPress site with articles at /news/inner/<slug>/ and no Russian mirror,
    so everything the sitemap lists is Kyrgyz. robots.txt disallows */page/, so
    discovery goes through the post sitemaps, the numbered news-sitemap*.xml files
    in the index, keeping the tag, category and page sitemaps out. The article
    body is div.newsElement-text.
    """

    name = "pk.kg"
    base_url = "https://pk.kg"
    link_pattern = r"/news/inner/"
    body_selector = "div.newsElement-text"

    def index_links(self, threads):
        """Every article, from the numbered news-sitemap*.xml files.

        The index also lists news_tags-sitemap*, news_categories-sitemap and
        page-sitemap, and only the article ones are kept.
        """
        index = requests.get(SITEMAP_INDEX, headers=HEADERS, timeout=30).text
        sitemaps = [loc for loc in re.findall(r"<loc>(.*?)</loc>", index)
                    if re.search(r"/news-sitemap\d*\.xml$", loc)]
        pattern = r"https://pk\.kg/news/inner/[^<]+"
        found = in_parallel(lambda url: sitemap_links(url, pattern), sitemaps, threads)
        return [link for links in found for link in links]

    def page_count(self):
        """No page crawling: robots.txt disallows */page/, and the sitemap
        already reaches the whole archive."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("pk.kg is crawled from its sitemap")
