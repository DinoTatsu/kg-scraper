from scraper import Site, in_parallel, sitemap_links


class Kabar(Site):
    """kabar.kg, the live Kyrgyz site of the national news agency.

    The bare host is the Kyrgyz edition — the other languages sit on their own
    subdomains, ru./en./tr. and so on — so every /news/<slug>/ here is Kyrgyz and
    no language filter is needed. Discovery is the sitemap index, which splits the
    archive into one sitemap-materials-<year>.xml per year; reading the years off
    the index rather than listing them keeps the crawl working as new years are
    added. The article body is div.page-article-text-block.

    Older material lives on kg.archive.kabar.kg, which sites/kabar_archive.py
    covers; the two hosts do not overlap.
    """

    name = "kabar.kg"
    base_url = "https://kabar.kg"
    link_pattern = r"/news/[^/\"]+/"
    title_selector = "h1"
    body_selector = "div.page-article-text-block"

    def index_links(self, threads):
        """Every article, gathered from the per-year material sitemaps."""
        index = sitemap_links(f"{self.base_url}/sitemap.xml",
                              rf"{self.base_url}/sitemap-materials-\d+\.xml")
        print(f"{self.name}: {len(index)} year sitemaps")
        pattern = rf"{self.base_url}{self.link_pattern}"
        links = set()
        for found in in_parallel(lambda url: sitemap_links(url, pattern), sorted(index),
                                 threads, f"{self.name} sitemaps"):
            links.update(found)
        return list(links)

    def page_count(self):
        """No page crawling: the year sitemaps already list the whole archive."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("kabar.kg is crawled from its sitemaps")
