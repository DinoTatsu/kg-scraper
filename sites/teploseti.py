import re

from scraper import Site, fetch, in_parallel


class Teploseti(Site):
    """kyr.teploseti.kg, the Kyrgyz site of Bishkek's district heating utility.

    Articles sit at /content/articles_view/<id> and standing pages at
    /content/page/<id>-<slug>; both are rendered by the same template, so one pair
    of selectors reads either — the headline is div.section-title and the text
    div.content, each taken from inside div.post-single-content so the sidebar's
    "most read" heading and the page's other content blocks are left out.

    The listings are the category pages at /content/article/<id>-<slug>, paged as
    /content/article/<id>-<slug>/2 and on. Each category answers under both a
    Kyrgyz and a Russian slug on the same id and serves the same articles either
    way, so discovery keeps one slug per id. The standing pages are not listed
    anywhere but the homepage's menu, which is where they are picked up.

    The utility publishes some notices in Russian only, on the same host, so
    extract drops anything with no Kyrgyz-only letters.
    """

    name = "kyr.teploseti.kg"
    base_url = "https://kyr.teploseti.kg"
    link_pattern = r"/content/(?:articles_view/\d+|page/\d+-[\w-]+)"
    title_selector = "div.post-single-content div.section-title"
    body_selector = "div.post-single-content div.content"
    kyrgyz_letters = "өүңӨҮҢ"

    def index_links(self, threads):
        """Every article and standing page the site links to.

        The homepage names the categories and the standing pages; each category's
        first page reveals its last page number through its pager, and every
        remaining page is then fetched to collect the rest of the articles.
        """
        home = fetch(self.base_url) or ""
        pages = {f"{self.base_url}/content/page/{path}"
                 for path in re.findall(r"/content/page/(\d+-[\w-]+)", home)}
        categories = {}
        for slug in re.findall(r"/content/article/(\d+-[\w-]+)", home):
            categories.setdefault(slug.split("-")[0], slug)

        def read_first(slug):
            html = fetch(f"{self.base_url}/content/article/{slug}")
            if html is None:
                return None
            numbers = [int(number)
                       for number in re.findall(rf"/content/article/{slug}/(\d+)", html)]
            return slug, max(numbers, default=1), self.articles(html)

        links = set(pages)
        last_page = {}
        for slug, last, found in in_parallel(read_first, sorted(categories.values()),
                                             threads, f"{self.name} categories"):
            last_page[slug] = last
            links |= found

        deeper = [f"{self.base_url}/content/article/{slug}/{number}"
                  for slug, last in last_page.items()
                  for number in range(2, last + 1)]
        print(f"{self.name}: {len(categories)} categories, {len(pages)} standing pages, "
              f"{len(deeper)} more list pages")
        for found in in_parallel(lambda url: self.articles(fetch(url) or ""),
                                 deeper, threads, f"{self.name} listing"):
            links |= found
        return list(links)

    def articles(self, html):
        """Absolute /content/articles_view/<id> URLs mentioned on one listing page."""
        return {f"{self.base_url}/content/articles_view/{article_id}"
                for article_id in re.findall(r"/content/articles_view/(\d+)", html)}

    def page_count(self):
        """No page crawling: index_links already walks every category."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("kyr.teploseti.kg is crawled from its category pages")

    def extract(self, url, html):
        """Standard extraction, dropped when nothing on the page reads as Kyrgyz."""
        article = super().extract(url, html)
        if article is None:
            return None
        if not any(letter in article["title"] + article["text"]
                   for letter in self.kyrgyz_letters):
            return None
        return article
