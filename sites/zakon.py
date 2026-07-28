from scraper import Site


class Zakon(Site):
    """zakon.kg, Kyrgyz news feed.

    The /ky/ mirror carries the Kyrgyz articles, listed at /ky/news/ and paged as
    /ky/news/page/2/ and on. The pager never shows its true last page, so the
    crawl runs open-ended and stops once a whole batch of pages turns up no link
    it had not already seen. The link pattern keeps the /page/ links out — only
    the long article slugs match. The article body is the theme's <article> block.
    """

    name = "zakon.kg"
    base_url = "https://zakon.kg"
    link_pattern = r"/ky/news/[a-z0-9-]{6,}/"
    title_selector = "h1"
    body_selector = "article"

    def page_url(self, index):
        """The Kyrgyz news feed: /ky/news/page/1/ onwards, newest first."""
        return f"{self.base_url}/ky/news/page/{index + 1}/"
