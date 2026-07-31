import re

import requests

from scraper import HEADERS, Site


class Ombudsman(Site):
    """ombudsman.kg, the Kyrgyz site of the Ombudsman (Akyykatchy).

    A Drupal site whose Kyrgyz reports and news sit under /kg/publications/<slug>,
    listed at /kg/publications and paged with a ?page= query, counting from 0.
    The link pattern keeps the ?page= listing links out, matching only the
    article slugs. The article body is div.c-news__content.
    """

    name = "ombudsman.kg"
    base_url = "https://ombudsman.kg"
    link_pattern = r"/kg/publications/[a-z0-9-]+"
    title_selector = "h1"
    body_selector = "div.c-news__content"

    def page_url(self, index):
        """The publications listing: /kg/publications?page=0 onwards."""
        return f"{self.base_url}/kg/publications?page={index}"

    def page_count(self):
        """Highest ?page= the listing's pager links to, plus one for page zero.

        Drupal's pager is not the ?page= widget scraper.last_page_number reads, so
        the last page is counted here straight from the listing's own links.
        """
        html = requests.get(f"{self.base_url}/kg/publications",
                            headers=HEADERS, timeout=30).text
        numbers = [int(number) for number in re.findall(r"[?&]page=(\d+)", html)]
        return max(numbers) + 1 if numbers else 1
