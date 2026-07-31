from scraper import Site, sitemap_links

POSTS_SITEMAP = "https://im.kg/sitemap-posts.xml"


class IshkerMedia(Site):
    """im.kg, Ishker Media — a Kyrgyz-language business paper.

    A Ghost site whose posts live at /<section>/<year>/<month>/<day>/<slug>/ and
    which publishes one sitemap per content type; sitemap-posts.xml holds the
    articles, while the page, tag and author sitemaps hold no article text. The
    body is Ghost's section.gh-content.
    """

    name = "im.kg"
    base_url = "https://im.kg"
    link_pattern = r"/[a-z]+/\d{4}/\d{2}/\d{2}/[^/\"]+/"
    title_selector = "h1"
    body_selector = "section.gh-content"

    def index_links(self, threads):
        """Every post the Ghost post sitemap lists."""
        return sitemap_links(POSTS_SITEMAP, rf"{self.base_url}{self.link_pattern}")

    def page_count(self):
        """No page crawling: the post sitemap already lists every post."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("im.kg is crawled from its post sitemap")
