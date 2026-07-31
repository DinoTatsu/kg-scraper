from bs4 import BeautifulSoup

from scraper import NOISE_TAGS, Site, in_parallel, sitemap_links

SITEMAP_INDEX = "https://govori.tv/sitemap_index.xml"

STRIP = "ul.breadcrumbs, div.time, div.caption, div.share"


class Govori(Site):
    """govori.tv, Kyrgyz news.

    A WordPress site behind Cloudflare, which answers the REST API with a 403 but
    serves the pages themselves without complaint, so this reads the HTML. Yoast
    splits the archive into post-sitemap.xml, post-sitemap2.xml and so on, and
    discovery takes the post ones out of the sitemap index and ignores the tag and
    category sitemaps.

    An article's paragraphs are loose children of div.col-md-9.left, which also
    holds the breadcrumb trail, the datestamp and the share strip; the breadcrumbs
    are an <li> list, which the shared block extractor would otherwise read as
    article text, so those wrappers are removed before extraction.
    """

    name = "govori.tv"
    base_url = "https://govori.tv"
    link_pattern = r"/[^/\"]+/"
    title_selector = "h1"
    body_selector = "div.col-md-9.left"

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
        raise NotImplementedError("govori.tv is crawled from its sitemaps")

    def extract(self, url, html):
        """Standard extraction, with the page furniture removed from the body first."""
        soup = BeautifulSoup(html, "lxml")
        body = soup.select_one(self.body_selector)
        if body is None:
            return None
        for tag in body.select(STRIP):
            tag.decompose()
        for tag in body(NOISE_TAGS):
            tag.decompose()
        blocks = [block.get_text(" ", strip=True)
                  for block in body.find_all(["p", "h2", "h3", "li"])]
        text = "\n".join(block for block in blocks if block)
        if not text:
            return None
        title = soup.select_one(self.title_selector)
        return {"url": url,
                "title": title.get_text(strip=True) if title else "",
                "text": text}
