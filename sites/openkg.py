import re

import requests
from bs4 import BeautifulSoup

from scraper import HEADERS, NOISE_TAGS, Site


class Open(Site):
    """open.kg, Kyrgyz section.

    The /ky/ pages carry Kyrgyz text even though the URL slugs keep the Russian
    transliteration of the original articles, so /ky/news/ is the Kyrgyz feed.
    Its body is a Tailwind 'prose' block whose paragraphs are bare text runs
    split by <br> rather than <p> tags, which the shared block extractor would
    miss, so extract() is overridden to read the container's text whole.
    """

    name = "open.kg"
    base_url = "https://open.kg"
    link_pattern = r"/ky/news/[\w-]+/\d+-[^/]+\.html"
    title_selector = "h1"
    body_selector = "article.content"

    def page_url(self, index):
        """Listing pages: /ky/news/page/1/ onwards, newest first."""
        return f"{self.base_url}/ky/news/page/{index + 1}/"

    def page_count(self):
        """Highest /ky/news/page/N/ the listing's pager links to.

        The pager is not the ?page= widget scraper.last_page_number reads — the
        numbers sit in /page/N/ path links — so the last page is counted here.
        """
        html = requests.get(f"{self.base_url}/ky/news/", headers=HEADERS, timeout=30).text
        return max(int(number) for number in re.findall(r"/ky/news/page/(\d+)/", html))

    def extract(self, url, html):
        """Title from the <h1>, body from the prose block taken as one text run.

        The article text is bare runs separated by <br>, so it is read whole
        rather than gathered from <p>/<li> blocks; the intertitle <h2>s are left
        in because they belong to the article.
        """
        soup = BeautifulSoup(html, "lxml")
        body = soup.select_one(self.body_selector)
        if body is None:
            return None
        for tag in body(NOISE_TAGS):
            tag.decompose()
        text = re.sub(r"\n{2,}", "\n", body.get_text("\n", strip=True))
        if not text:
            return None
        title = soup.select_one(self.title_selector)
        return {"url": url,
                "title": title.get_text(strip=True) if title else "",
                "text": text}
