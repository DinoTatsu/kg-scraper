import re

from bs4 import BeautifulSoup

from scraper import NOISE_TAGS, Site

CATEGORIES = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 42)
FEED_PAGES = 12
CATEGORY_PAGES = 8
PAYWALL_BLOCK = "div.body-stretch"


class Turmush(Site):
    """turmush.kg, AkiPress's regional Kyrgyz paper.

    Same house as barakelde.org and the same paywall: only the last few days are
    readable, and an older article keeps its headline and date but answers with
    a subscription offer where the body should be. The archive behind that runs
    to some 12000 listing pages and 200000 articles, none of which can be read,
    so the crawl covers the free window instead — the front feed, which carries
    every category but only holds about 170 stories, plus the first
    CATEGORY_PAGES of each category, which is where a busy category's stories go
    once the feed has pushed them off. Both are needed: the feed alone misses
    what Коом and Кылмыш publish on a heavy day, and the categories alone miss
    the evergreen features the feed keeps in its sidebar long after they would
    otherwise have been paywalled.

    So one run is a thin harvest of a few hundred articles. The corpus grows by
    re-running: parse() resumes against results/turmush.kg.jsonl, adding the days
    that have appeared since last time, and the days that have gone behind the
    paywall meanwhile are simply never recorded.

    Listings link articles without their language segment, as //www.turmush.kg
    /news:<id>, and the same story appears under several of them, so find_links
    rewrites every link to the /ky/ address that serves the Kyrgyz text and
    drops the duplicates. Regional subdomains (batken.turmush.kg and the rest)
    and the sister sites at muras. and oipikir. are left alone: they are separate
    archives, not part of this one.
    """

    name = "turmush.kg"
    base_url = "https://www.turmush.kg"
    link_pattern = r"^(?:https?:)?(?://www\.turmush\.kg)?/(?:ky/)?news:(\d+)"
    title_selector = "h1.news-title"
    body_selector = 'div[class^="article-text-"]'

    def page_url(self, index):
        """The front feed first, then each category's newest pages in turn."""
        if index < FEED_PAGES:
            return f"{self.base_url}/ky/page:{index + 1}/"
        category, page = divmod(index - FEED_PAGES, CATEGORY_PAGES)
        return f"{self.base_url}/ky/page:{page + 1}/cat:{CATEGORIES[category]}"

    def page_count(self):
        """A fixed shallow crawl: past the free window every page is an offer.

        A number rather than None, because every listing page repeats the same
        featured stories in its sidebar, so even pages past the end of a category
        turn up links and the crawl would never decide it had run out.
        """
        return FEED_PAGES + len(CATEGORIES) * CATEGORY_PAGES

    def find_links(self, html):
        """Article links, as their Kyrgyz addresses, with the duplicates gone."""
        soup = BeautifulSoup(html, "lxml")
        links = []
        for anchor in soup.find_all("a", href=True):
            found = re.match(self.link_pattern, anchor["href"])
            if found:
                links.append(f"{self.base_url}/ky/news:{found.group(1)}")
        return links

    def extract(self, url, html):
        """Title and body of one article, or None when it is behind the paywall.

        body_selector is the div holding the article proper. The div around it
        also carries the Telegram plug, the copyright line, the tag list and the
        view counter, none of which belong in the text.

        A paywalled page swaps the body for the offer, so the check has to look
        inside: the offer arrives as a PAYWALL_BLOCK div where an article has
        paragraphs.

        Headlines are wrapped over two lines and mark up the odd word, so the
        title is joined on spaces and squeezed back to one line — taken as it
        stands it carries a newline through into results/<name>.txt, where a
        record is a title line followed by its text.
        """
        soup = BeautifulSoup(html, "lxml")
        body = soup.select_one(self.body_selector)
        if body is None or body.select_one(PAYWALL_BLOCK):
            return None
        for tag in body(NOISE_TAGS):
            tag.decompose()
        blocks = [block.get_text(" ", strip=True)
                  for block in body.find_all(["p", "h2", "h3", "li"])]
        text = "\n".join(block for block in blocks if block)
        if not text:
            text = body.get_text("\n", strip=True)
        if not text:
            return None
        title = soup.select_one(self.title_selector)
        return {"url": url,
                "title": " ".join(title.get_text(" ").split()) if title else "",
                "text": text}
