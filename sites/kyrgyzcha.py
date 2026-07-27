import re

import requests

from scraper import HEADERS, Site, in_parallel, sitemap_links

SITEMAP_INDEX = "https://kyrgyzcha.site/sitemap_index.xml"


class Kyrgyzcha(Site):
    """kyrgyzcha.site, a Kyrgyz-language content site.

    A WordPress site whose posts are root-level /<slug>/ permalinks, so the URL
    alone does not tell a post apart from a category or page. The whole site is
    Kyrgyz — there is no Russian mirror — so discovery just leans on the post
    sitemaps, the numbered post-sitemap*.xml files Yoast splits the archive into,
    leaving the page, category, author and attachment sitemaps out. The article
    body is div.entry-content.
    """

    name = "kyrgyzcha.site"
    base_url = "https://kyrgyzcha.site"
    link_pattern = r"^https://kyrgyzcha\.site/[^/]+/$"
    title_selector = "h1.entry-title"
    body_selector = "div.entry-content"

    def index_links(self, threads):
        """Every post, from the numbered post-sitemap*.xml files.

        The sitemap index also lists page, category, author, attachment and news
        sitemaps, and only the post ones are kept.
        """
        index = requests.get(SITEMAP_INDEX, headers=HEADERS, timeout=30).text
        sitemaps = [loc for loc in re.findall(r"<loc>(.*?)</loc>", index)
                    if "post-sitemap" in loc]
        pattern = r"https://kyrgyzcha\.site/[^<]+"
        found = in_parallel(lambda url: sitemap_links(url, pattern), sitemaps, threads)
        return [link for links in found for link in links]

    def page_count(self):
        """No page crawling: the sitemap already reaches every post."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("kyrgyzcha.site is crawled from its sitemap")
