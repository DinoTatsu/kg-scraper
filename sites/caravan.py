import re

from scraper import Site, in_parallel, sitemap_links

SITEMAP_INDEX = "https://caravan-info.kg/sitemap.xml"


class Caravan(Site):
    """caravan-info.kg, Kyrgyz and Russian news.

    Every article is published in both languages at the same address bar one path
    segment — /kg/<section>/<id>-<slug>.html against /ru/<section>/… — and the
    sitemap lists whichever language happens to be canonical for that story. So
    discovery rewrites every sitemap entry to its /kg/ address and deduplicates:
    that reaches the Kyrgyz side of the stories the sitemap only lists in Russian,
    which is most of them. The sitemap itself is paged, one chunk of a thousand
    entries per ?start= step.

    The article body is div.static-text.article-full, which opens with the date and
    a repeat of the headline before the text proper.
    """

    name = "caravan-info.kg"
    base_url = "https://caravan-info.kg"
    link_pattern = r"/kg/[a-z-]+/\d+-[^\"<]*\.html"
    title_selector = "h1"
    body_selector = "div.static-text.article-full"

    def index_links(self, threads):
        """Every article, as its Kyrgyz address, from the paged sitemap."""
        chunks = sitemap_links(SITEMAP_INDEX, rf"{SITEMAP_INDEX}\?start=\d+")
        print(f"{self.name}: {len(chunks)} sitemap chunks")
        pattern = rf"{self.base_url}/(?:kg|ru)/[a-z-]+/\d+-[^<]*\.html"
        links = set()
        for found in in_parallel(lambda url: sitemap_links(url, pattern), sorted(chunks),
                                 threads, f"{self.name} sitemaps"):
            links.update(re.sub(rf"^{self.base_url}/ru/", f"{self.base_url}/kg/", link)
                         for link in found)
        return list(links)

    def page_count(self):
        """No page crawling: the sitemap chunks already list the whole archive."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("caravan-info.kg is crawled from its sitemap")
