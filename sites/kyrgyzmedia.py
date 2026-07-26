import re

import requests

from scraper import HEADERS, Site, in_parallel, sitemap_links

SITEMAP_INDEX = "https://kyrgyzmedia.kg/sitemap_index.xml"


class KyrgyzMedia(Site):
    """kyrgyzmedia.kg, Kyrgyz news.

    A WordPress site whose articles are root-level /<slug>/ permalinks, so there
    is no path that tells an article apart from a category or tag page — nor one
    Kyrgyz article from the handful of early Russian posts that share the same
    slug space. Discovery leans on the post sitemaps, which list only real posts;
    the homepage exposes no pagination to crawl anyway. The article body is
    div.cont, kept apart from the "Тема боюнча" related block and the "Сурамжылоо"
    poll that sit outside it. extract() drops anything whose title and body carry
    no Kyrgyz-only letters, which is what filters those Russian posts out.
    """

    name = "kyrgyzmedia.kg"
    base_url = "https://kyrgyzmedia.kg"
    link_pattern = r"^https://kyrgyzmedia\.kg/[^/]+/$"
    body_selector = "div.cont"
    kyrgyz_letters = "өүңӨҮҢ"

    def index_links(self, threads):
        """Every article, from the numbered post-sitemap*.xml files.

        The sitemap index also lists page, category, tag, author and donation
        sitemaps, and only the post ones are kept.
        """
        index = requests.get(SITEMAP_INDEX, headers=HEADERS, timeout=30).text
        sitemaps = [loc for loc in re.findall(r"<loc>(.*?)</loc>", index)
                    if "post-sitemap" in loc]
        pattern = r"https://kyrgyzmedia\.kg/[^<]+"
        found = in_parallel(lambda url: sitemap_links(url, pattern), sitemaps, threads)
        return [link for links in found for link in links]

    def page_count(self):
        """No page crawling: the homepage has no pager and the sitemap already
        reaches every post."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("kyrgyzmedia.kg is crawled from its sitemap")

    def extract(self, url, html):
        """Standard extraction, dropped when nothing reads as Kyrgyz.

        The site has no /ru/ split, so language is judged from the text itself:
        an article with no ө/ү/ү-style letters anywhere in its title or body is
        one of the early Russian posts and is skipped. Title and body are checked
        together so a short Kyrgyz photo post still passes on its headline alone.
        """
        article = super().extract(url, html)
        if article is None:
            return None
        if not any(letter in article["title"] + article["text"]
                   for letter in self.kyrgyz_letters):
            return None
        return article
