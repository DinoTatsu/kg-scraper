import json
import re

from bs4 import BeautifulSoup

from scraper import NOISE_TAGS, Site, fetch

API = "https://gukyzmat.gov.kg/v1"

PAGE_SIZE = 10

FEEDS = {"news": "posts", "projects": "project"}


class GuKyzmat(Site):
    """gukyzmat.gov.kg, the "Kyzmat" state agency for digital public services.

    A Vue app that renders nothing server-side; everything it shows comes from a
    JSON backend at /v1, which answers without a key for the parts that are
    public. Each record carries both languages side by side — title.kg against
    title.ru — so the Kyrgyz text is taken straight from the .kg side and no
    language filter is needed.

    Three feeds hold prose: /v1/news, whose items are the agency's press
    releases; /v1/projects, whose descriptions run to several pages each on the
    systems the agency builds; and /v1/about-us, a single standing page. The rest
    of the API is either directories with no running text — departments, service
    centres — or behind a JWT. Links are the API urls, since that is what has to
    be fetched; extract restores the public address the record is shown at.

    Some project descriptions embed their illustrations as data: URIs, which makes
    a record weigh a megabyte or more on the wire; dropping the img tags leaves
    only the text.

    Several projects were filed with a translated title over an untranslated
    Russian body, so the language check here reads the body alone rather than the
    title and body together as the other bilingual sites do: on this API a Kyrgyz
    title says nothing about what is under it.
    """

    name = "gukyzmat.gov.kg"
    base_url = "https://gukyzmat.gov.kg"
    kyrgyz_letters = "өүңӨҮҢ"

    def feed_ids(self, feed):
        """Every id in one paged feed, walking it until its total is covered."""
        ids = []
        page = 1
        while True:
            body = fetch(f"{API}/{feed}?page={page}&limit={PAGE_SIZE}")
            try:
                answer = json.loads(body)
            except (TypeError, ValueError):
                break
            items = answer.get("content") or []
            ids.extend(item["id"] for item in items)
            if not items or len(ids) >= answer.get("total", 0):
                break
            page += 1
        print(f"{self.name}: {len(ids)} items in /{feed}")
        return [f"{API}/{feed}/{item_id}" for item_id in ids]

    def index_links(self, threads):
        """Both paged feeds plus the standing about-us page.

        The feeds are walked one page at a time rather than in parallel, since
        each answer says how many records are left to collect.
        """
        return [*self.feed_ids("news"), *self.feed_ids("projects"), f"{API}/about-us"]

    def page_count(self):
        """No page crawling: index_links already walks every feed."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("gukyzmat.gov.kg is crawled from its JSON API")

    def extract(self, url, html):
        """Kyrgyz title and body from one API record, at its public address.

        News carries its body in content.kg and projects in description.kg, so
        whichever the record has is the body. None when that body is not actually
        in Kyrgyz.
        """
        try:
            record = json.loads(html)
        except ValueError:
            return None
        title = ((record.get("title") or {}).get("kg") or "").strip()
        body_html = ((record.get("content") or record.get("description") or {})
                     .get("kg") or "")
        soup = BeautifulSoup(body_html, "lxml")
        for tag in soup(NOISE_TAGS):
            tag.decompose()
        text = re.sub(r"\n{2,}", "\n", soup.get_text("\n", strip=True))
        if not any(letter in text for letter in self.kyrgyz_letters):
            return None
        return {"url": self.public_url(url), "title": title, "text": text}

    def public_url(self, url):
        """The address the record is shown at, from the API url it was read from."""
        match = re.search(rf"{API}/(\w[\w-]*)/(\d+)$", url)
        if match and match.group(1) in FEEDS:
            return f"{self.base_url}/{FEEDS[match.group(1)]}/{match.group(2)}"
        return f"{self.base_url}/about"
