from scraper import Site, last_page_number


class Utrk(Site):
    name = "utrk.kg"
    base_url = "https://utrk.kg"
    link_pattern = r"/s/\d+"
    title_selector = "div.section-post__title"
    body_selector = "div.section-post__content_main"

    def page_url(self, index):
        """The news feed: /news?page=1 onwards."""
        return f"{self.base_url}/news?page={index + 1}"

    def page_count(self):
        return last_page_number(f"{self.base_url}/news")
