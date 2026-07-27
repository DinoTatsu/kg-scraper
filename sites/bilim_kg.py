import re

import requests

from scraper import HEADERS, Site, in_parallel, sitemap_links

SITEMAP_INDEX = "https://bilim-kg.com/sitemap_index.xml"


class BilimKg(Site):
    """bilim-kg.com, a Kyrgyz educational library.

    A WordPress site of school material — fairy tales, poems, riddles, proverbs,
    essays and course lessons — laid out as a category tree rather than a news
    feed, so posts sit under many different paths and the homepage exposes no
    single pager to crawl. Discovery goes through the numbered post-sitemap*.xml
    files, which list every post whatever branch it lives on, leaving the page
    and category sitemaps out. The article body is div.entry-content.

    The site answers the first request with a redirect that sets an
    sph_support_check cookie and hands back a bare 302; requests carries that
    cookie across the redirect on its own, so no special handling is needed here.
    """

    name = "bilim-kg.com"
    base_url = "https://bilim-kg.com"
    link_pattern = r"^https://bilim-kg\.com/"
    title_selector = "h1.entry-title"
    body_selector = "div.entry-content"

    def index_links(self, threads):
        """Every post, from the numbered post-sitemap*.xml files.

        The sitemap index also lists the page and category sitemaps, and only the
        post ones are kept.
        """
        index = requests.get(SITEMAP_INDEX, headers=HEADERS, timeout=30).text
        sitemaps = [loc for loc in re.findall(r"<loc>(.*?)</loc>", index)
                    if "post-sitemap" in loc]
        pattern = r"https://bilim-kg\.com/[^<]+"
        found = in_parallel(lambda url: sitemap_links(url, pattern), sitemaps, threads)
        return [link for links in found for link in links]

    def page_count(self):
        """No page crawling: the sitemap already reaches every post."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("bilim-kg.com is crawled from its sitemap")
