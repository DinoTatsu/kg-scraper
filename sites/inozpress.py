from scraper import Site, in_parallel, sitemap_links

SITEMAP_INDEX = "https://inozpress.kg/sitemap.xml"


class Inozpress(Site):
    """inozpress.kg, foreign press in Kyrgyz and Russian translation.

    A WordPress site on the Penci theme, its posts at the site root as /<slug>/
    and split by Yoast across post-sitemap.xml, post-sitemap2.xml and on; the page
    and category sitemaps hold no articles and are left out. The body is
    div.post-entry.

    Both languages share the same url space — a Kyrgyz post carries its
    percent-encoded Cyrillic slug, a Russian one a transliterated slug, but
    neither is a reliable marker — so extract judges each post by its own text and
    drops the ones with no Kyrgyz-only letters.
    """

    name = "inozpress.kg"
    base_url = "https://inozpress.kg"
    link_pattern = r"/[^/\"]+/"
    title_selector = "h1"
    body_selector = "div.post-entry"
    kyrgyz_letters = "өүңӨҮҢ"

    def index_links(self, threads):
        """Every post, gathered from the post sitemaps the index names."""
        sitemaps = sitemap_links(SITEMAP_INDEX,
                                 rf"{self.base_url}/post-sitemap\d*\.xml")
        print(f"{self.name}: {len(sitemaps)} post sitemaps")
        pattern = rf"{self.base_url}/[^<]+"
        links = set()
        for found in in_parallel(lambda url: sitemap_links(url, pattern), sorted(sitemaps),
                                 threads, f"{self.name} sitemaps"):
            links.update(found)
        links.discard(f"{self.base_url}/")
        return list(links)

    def page_count(self):
        """No page crawling: the post sitemaps already list every post."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("inozpress.kg is crawled from its sitemaps")

    def extract(self, url, html):
        """Standard extraction, dropped when nothing in the post reads as Kyrgyz."""
        article = super().extract(url, html)
        if article is None:
            return None
        if not any(letter in article["title"] + article["text"]
                   for letter in self.kyrgyz_letters):
            return None
        return article
