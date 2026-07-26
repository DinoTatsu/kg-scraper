from scraper import Site, in_parallel, sitemap_links

SITEMAPS = ["https://24.kg/sitemaps/before_2022/sitemap_kyr_.xml",
            "https://24.kg/sitemaps/after_2022/sitemap_kyr_.xml"]


class Kg24(Site):
    name = "24.kg"
    base_url = "https://24.kg"
    link_pattern = r"/kyrgyzcha/\d+_"
    body_selector = "div.cont"

    def index_links(self, threads):
        """The Kyrgyz sitemaps hold ~12,900 older articles the page listing no
        longer reaches, and the listing has ~13,200 the sitemaps omit, so both
        sources are crawled and merged.
        """
        pattern = r"https://24\.kg/kyrgyzcha/[^<]+"
        found = in_parallel(lambda url: sitemap_links(url, pattern), SITEMAPS, threads)
        return [link for links in found for link in links]

    def page_url(self, index):
        """Paginated: /kyrgyzcha/page_1/ onwards.

        Past the last real page the site replays page 1 instead of 404ing, which
        is what stops an unbounded crawl.
        """
        return f"{self.base_url}/kyrgyzcha/page_{index + 1}/"
