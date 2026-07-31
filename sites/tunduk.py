import re
import threading
import time

import requests

from scraper import HEADERS, Site

SITEMAP = "https://portal.tunduk.kg/sitemap.xml"

KYRGYZ = 1

sessions = threading.local()


class Tunduk(Site):
    """portal.tunduk.kg, the state portal for electronic public services.

    Not a news site: what it holds in Kyrgyz is the description of each service —
    what it does, which body provides it, what is needed to apply — plus the
    portal's own articles and help pages. All of them render into
    #service-index-content, with the headline as the h1 inside it, so one pair of
    selectors covers every page shape the sitemap lists.

    Language is a property of the session, not of the url: the page is the same
    address in either language and the switch is a POST to /ajax/set_lang, which
    stores the choice against the CodeIgniter session cookie. So every thread here
    opens its own session and sets Kyrgyz on it before its first page; without
    that, the portal answers in Russian throughout.
    """

    name = "portal.tunduk.kg"
    base_url = "https://portal.tunduk.kg"
    link_pattern = r"/[a-z_]+/[a-z_]+/\d+"
    title_selector = "#service-index-content h1"
    body_selector = "#service-index-content"

    def session(self):
        """This thread's session, switched to Kyrgyz on first use."""
        if not hasattr(sessions, "value"):
            session = requests.Session()
            session.headers.update(HEADERS)
            session.get(self.base_url, timeout=30)
            session.post(f"{self.base_url}/ajax/set_lang", data={"id": KYRGYZ}, timeout=30)
            sessions.value = session
        return sessions.value

    def fetch(self, url, on_dead=None, retries=3):
        """Like the shared fetcher, but over a session already set to Kyrgyz."""
        for attempt in range(retries):
            try:
                response = self.session().get(url, timeout=30)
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

    def index_links(self, threads):
        """Every service, article and help page the sitemap lists."""
        xml = self.fetch(SITEMAP) or ""
        pattern = rf"{self.base_url}{self.link_pattern}"
        return sorted(set(re.findall(rf"<loc>({pattern})</loc>", xml)))

    def page_count(self):
        """No page crawling: the sitemap already lists every page."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("portal.tunduk.kg is crawled from its sitemap")
