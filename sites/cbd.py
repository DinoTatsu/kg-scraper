import re

import requests
from bs4 import BeautifulSoup

from scraper import HEADERS, NOISE_TAGS, Site, in_parallel

SITEMAP_INDEX = "https://cbd.minjust.gov.kg/api/v1/SiteMap/v1-docs-main-sitemap.xml"
EDITION_HTML = "https://cbd.minjust.gov.kg/api/v1/OpenData/GetEditionHtml"


class Cbd(Site):
    """cbd.minjust.gov.kg, the centralised database of legal acts.

    A React single-page app backed by an OpenData API. Its sitemap index lists
    hundreds of numbered sub-sitemaps whose /<a>-<code>/edition/<n>/kg entries name
    every act that has a Kyrgyz edition; the middle number is the document code the
    API wants. The act text comes from GetEditionHtml?DocumentCode=<code>&Lang=Kyrgyz,
    which returns the latest edition as HTML — falling back to Russian when an act
    has no Kyrgyz text, so extract drops any reply that carries no Kyrgyz letters.

    Links are the GetEditionHtml urls themselves, since that is what has to be
    fetched. The database holds hundreds of thousands of acts, so this is a long
    crawl.
    """

    name = "cbd.minjust.gov.kg"
    base_url = "https://cbd.minjust.gov.kg"
    kyrgyz_letters = "өүңӨҮҢ"

    def index_links(self, threads):
        """Every act with a Kyrgyz edition, as its GetEditionHtml url.

        The sitemap index points at the numbered sub-sitemaps; each one's /kg
        entries yield the document codes, which are deduplicated across the whole
        set before being turned into API urls.
        """
        index = requests.get(SITEMAP_INDEX, headers=HEADERS, timeout=60).text
        sitemaps = re.findall(r"<loc>([^<]+)</loc>", index)

        def codes(sitemap_url):
            xml = requests.get(sitemap_url, headers=HEADERS, timeout=60).text
            return re.findall(r"/\d+-(\d+)/edition/\d+/kg", xml)

        found = in_parallel(codes, sitemaps, threads, f"{self.name} sitemaps")
        unique = dict.fromkeys(code for codes_list in found for code in codes_list)
        return [f"{EDITION_HTML}?DocumentCode={code}&Lang=Kyrgyz" for code in unique]

    def page_count(self):
        """No page crawling: index_links already spans every act."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("cbd.minjust.gov.kg is crawled from its sitemaps")

    def extract(self, url, html):
        """Text from one GetEditionHtml reply, dropped when it is not Kyrgyz.

        The reply is the act's HTML; the title is its first line, since legal acts
        open with their own heading. A reply with no Kyrgyz letters is the Russian
        fallback for an act that has no Kyrgyz edition, and is skipped.
        """
        soup = BeautifulSoup(html, "lxml")
        for tag in soup(NOISE_TAGS):
            tag.decompose()
        text = re.sub(r"\n{2,}", "\n", soup.get_text("\n", strip=True))
        if not any(letter in text for letter in self.kyrgyz_letters):
            return None
        title = text.split("\n", 1)[0][:200]
        return {"url": url, "title": title, "text": text}
