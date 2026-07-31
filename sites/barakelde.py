import re

from bs4 import BeautifulSoup

from scraper import NOISE_TAGS, Site

LISTING_PAGES = 12
PAYWALL_BLOCK = "div.body-stretch"


class Barakelde(Site):
    """barakelde.org, AkiPress's Kyrgyz-language news desk.

    Only the last few days are readable. Everything older answers with a
    subscription offer in place of the article — a Russian price list, the same
    381 characters on every one of them — so the crawl walks LISTING_PAGES of
    /page:<n>/all instead of the 3600-odd pages the archive really has, which
    covers the free window with room to spare and leaves out the pages that
    could only yield offers. extract drops an article that came back as the
    offer rather than filing the price list as Kyrgyz text.

    That makes one run a thin harvest, a few hundred articles at most. The
    corpus is meant to be built by running it repeatedly: parse() resumes
    against results/barakelde.org.jsonl, so each run adds the days that have
    appeared since the last one, and the days that have slipped behind the
    paywall in the meantime are simply never recorded.

    Listings carry sibling AkiPress sites — turmush.kg, muras.turmush.kg,
    oipikir.turmush.kg — beside barakelde's own stories, and hang tracking
    parameters off every link, so find_links keeps only the links to this host
    and trims them back to /news:<id> so the same story is not fetched once per
    place it was linked from. The body is div.text inside div.news_in, which
    holds the article alone: the related-story block, the tags and the share
    buttons all sit outside it.
    """

    name = "barakelde.org"
    base_url = "https://barakelde.org"
    link_pattern = r"^(?:https?:)?(?://barakelde\.org)?/news:(\d+)"
    title_selector = "h1#news_title"
    body_selector = "div.news_in div.text"

    def page_url(self, index):
        """URL of list page `index`, counting from 0 at the newest."""
        return f"{self.base_url}/page:{index + 1}/all"

    def page_count(self):
        """A fixed shallow crawl: past the free window every page is an offer.

        A number rather than None, because the sidebar repeats the same handful
        of popular stories on every page, so pages beyond the archive still turn
        up links and the crawl would never decide it had reached the end.
        """
        return LISTING_PAGES

    def find_links(self, html):
        """This host's article links, stripped of their tracking parameters."""
        soup = BeautifulSoup(html, "lxml")
        links = []
        for anchor in soup.find_all("a", href=True):
            found = re.match(self.link_pattern, anchor["href"])
            if found:
                links.append(f"{self.base_url}/news:{found.group(1)}")
        return links

    def extract(self, url, html):
        """Title and body of one article, or None when it is behind the paywall.

        A paywalled page keeps the headline and the date and swaps the body for
        the offer, so the check has to look at the body: the offer arrives as a
        single PAYWALL_BLOCK div where an article has paragraphs.

        Headlines put a <b> around the name a story is about, so the title is
        joined on spaces and squeezed back to one line — taken without them the
        tag closes over the gap and runs two words together, and any line break
        inside the headline would carry through into results/<name>.txt, where a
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
            return None
        title = soup.select_one(self.title_selector)
        return {"url": url,
                "title": " ".join(title.get_text(" ").split()) if title else "",
                "text": text}
