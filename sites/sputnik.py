from bs4 import BeautifulSoup

from scraper import NOISE_TAGS, Site, in_parallel, sitemap_links

SITEMAP_INDEX = "https://sputnik.kg/sitemap_article_index.xml"

TEXT_BLOCKS = {"text", "h3", "list", "quote"}


class Sputnik(Site):
    """sputnik.kg, the Kyrgyz edition of the Sputnik news agency.

    The bare host carries the Kyrgyz service — Russian lives on its own subdomain
    — so nothing here needs a language filter. Discovery is the article sitemap
    index, which splits the archive into one sitemap per month back to September
    2014; the index escapes the & in each query string, so those are unescaped
    before the monthly sitemaps are fetched.

    An article's body is a run of div.article__block, and the text sits in nested
    divs rather than <p> tags, so the shared block extractor finds nothing here.
    extract walks the blocks instead and keeps the ones whose data-type is prose:
    the "article" and "media" blocks it skips are teasers for other stories and
    photo captions embedded mid-text, which otherwise splice another headline into
    the middle of this one.
    """

    name = "sputnik.kg"
    base_url = "https://sputnik.kg"
    link_pattern = r"/\d{8}/[^\"<]+\.html"
    title_selector = "h1"
    body_selector = "div.article__body"

    def index_links(self, threads):
        """Every article, gathered from the per-month article sitemaps."""
        monthly = sitemap_links(SITEMAP_INDEX,
                                rf"{self.base_url}/sitemap_article\.xml\?[^<]+")
        monthly = [url.replace("&amp;", "&") for url in monthly]
        print(f"{self.name}: {len(monthly)} monthly sitemaps")
        pattern = rf"{self.base_url}{self.link_pattern}"
        links = set()
        for found in in_parallel(lambda url: sitemap_links(url, pattern), monthly,
                                 threads, f"{self.name} sitemaps"):
            links.update(found)
        return list(links)

    def page_count(self):
        """No page crawling: the monthly sitemaps already list the whole archive,
        and robots.txt disallows the */more.html feed the site pages with."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("sputnik.kg is crawled from its sitemaps")

    def extract(self, url, html):
        """Title from the h1, body from the article blocks that hold prose."""
        soup = BeautifulSoup(html, "lxml")
        body = soup.select_one(self.body_selector)
        if body is None:
            return None
        for tag in body(NOISE_TAGS):
            tag.decompose()
        blocks = [block.get_text(" ", strip=True)
                  for block in body.select("div.article__block")
                  if block.get("data-type") in TEXT_BLOCKS]
        text = "\n".join(block for block in blocks if block)
        if not text:
            return None
        title = soup.select_one(self.title_selector)
        return {"url": url,
                "title": title.get_text(strip=True) if title else "",
                "text": text}
