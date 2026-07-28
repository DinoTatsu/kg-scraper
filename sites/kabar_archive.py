import re

from scraper import Site, fetch, in_parallel


class KabarArchive(Site):
    """kg.archive.kabar.kg, the frozen Kyrgyz archive of the national news agency.

    The agency's older Kyrgyz output, kept on its own host after the site moved;
    everything published since lives on the live site that sites/kabar.py handles.
    A static archive whose articles live at /news/<slug>/ and whose only listings
    are the category pages at /cat/<name>/, paginated as /cat/<name>/page2 and on.
    There is no XML sitemap and no single all-news feed, so discovery walks every
    category: the homepage names them, each category's first page reveals its last
    page number, and every /news/ link across all those pages is gathered and
    deduplicated, since an article filed under several categories shows up more
    than once. The article body is div.post-content.
    """

    name = "kg.archive.kabar.kg"
    base_url = "https://kg.archive.kabar.kg"
    link_pattern = r"/news/[\w-]+/"
    title_selector = "h1.post-title"
    body_selector = "div.post-content"

    def article_links(self, html):
        """Absolute /news/<slug>/ URLs mentioned on one listing page."""
        return {self.base_url + path for path in re.findall(self.link_pattern, html)}

    def index_links(self, threads):
        """Every article, gathered category by category.

        The homepage names the categories; each first page both yields its own
        articles and, through its pagination block, its highest page number; the
        remaining pages of every category are then fetched together.
        """
        home = fetch(self.base_url) or ""
        categories = sorted(set(re.findall(r"/cat/([\w-]+)/", home)))

        def read_first(category):
            html = fetch(f"{self.base_url}/cat/{category}/")
            if html is None:
                return None
            numbers = [int(number)
                       for number in re.findall(rf"/cat/{category}/page(\d+)", html)]
            return category, max(numbers, default=1), self.article_links(html)

        links = set()
        last_page = {}
        for category, last, found in in_parallel(read_first, categories, threads,
                                                 f"{self.name} categories"):
            last_page[category] = last
            links |= found

        deeper = [f"{self.base_url}/cat/{category}/page{number}"
                  for category, last in last_page.items()
                  for number in range(2, last + 1)]
        print(f"{self.name}: {len(categories)} categories, {len(deeper)} more list pages")
        for found in in_parallel(lambda url: self.article_links(fetch(url) or ""),
                                 deeper, threads, f"{self.name} listing"):
            links |= found
        return list(links)

    def page_count(self):
        """No page crawling: index_links already walks every category."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("the kabar archive is crawled from its category pages")
