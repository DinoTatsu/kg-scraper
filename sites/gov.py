import threading
import time

import requests
import urllib3

from scraper import HEADERS, Site

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

sessions = threading.local()


class Gov(Site):
    """gov.kg, the Cabinet of Ministers' Kyrgyz site.

    A server-rendered site whose Kyrgyz articles sit at /ky/post/s/<id>-<slug>,
    listed at /ky/post/all and paged with ?page=. The pager never shows its true
    last page, so the crawl runs open-ended and stops once a batch turns up no new
    link; the link pattern keeps the /post/c/ category and /post/all listing links
    out. The article body is div.news-inner-content, whose text is bare runs
    rather than <p> tags, which the shared block extractor falls back to reading
    whole. The headline lives only in the page <title>, so that is the title.

    The server presents a broken TLS chain, so fetch is overridden to skip
    certificate verification — nothing else here trusts the connection.
    """

    name = "gov.kg"
    base_url = "https://www.gov.kg"
    link_pattern = r"/ky/post/s/\d+-[a-z0-9-]+"
    title_selector = "title"
    body_selector = "div.news-inner-content"

    def fetch(self, url, on_dead=None, retries=3):
        """Like the shared fetcher, but without TLS verification for gov.kg."""
        if not hasattr(sessions, "value"):
            sessions.value = requests.Session()
        for attempt in range(retries):
            try:
                response = sessions.value.get(url, headers=HEADERS, timeout=30, verify=False)
                if response.status_code < 500:
                    if response.status_code >= 400:
                        if on_dead is not None:
                            on_dead(url)
                        return None
                    return response.text
            except requests.RequestException:
                pass
            if attempt == retries - 1:
                return None
            time.sleep(1 + attempt)

    def page_url(self, index):
        """The all-news feed: /ky/post/all?page=1 onwards, newest first."""
        return f"{self.base_url}/ky/post/all?page={index + 1}"
