import re

from bs4 import BeautifulSoup

from scraper import NOISE_TAGS, Site, fetch, in_parallel


SIMPLE_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "", "f": ""}


def unescape_nuxt(blob):
    """Turn a Nuxt hydration payload's escaped HTML back into real markup.

    The article body ships inside window.__NUXT__ as a string with < / and "
    written as \\u003C, \\u002F, \\" and \\n; the Cyrillic is already literal
    UTF-8, so a single pass undoes the escapes and leaves the text untouched.
    """
    def replace(match):
        token = match.group(0)
        if token[1] == "u":
            return chr(int(token[2:], 16))
        return SIMPLE_ESCAPES.get(token[1], token[1])

    return re.sub(r"\\u[0-9a-fA-F]{4}|\\.", replace, blob)


class Sot(Site):
    """sot.kg, the Supreme Court of the Kyrgyz Republic.

    A Nuxt single-page app that ships the article only inside its window.__NUXT__
    hydration payload rather than the server-rendered DOM, so extract reads the
    body out of that blob: it unescapes the payload and pulls div.post-content-area,
    the container the article HTML sits in. The headline is in the page <title>.
    Articles live at /post/<slug>; there is no sitemap and the only listings are
    the /category/<name> pages, so discovery walks every category the homepage
    names and gathers their /post/ links. The court publishes each post in one
    language, Kyrgyz or Russian, so extract drops any post with no Kyrgyz letters.
    """

    name = "sot.kg"
    base_url = "https://sot.kg"
    link_pattern = r"/post/[a-z0-9-]{6,}"
    title_selector = "title"
    body_selector = "div.post-content-area"
    kyrgyz_letters = "өүңӨҮҢ"

    def index_links(self, threads):
        """Every article, gathered from each category the homepage lists."""
        home = fetch(self.base_url) or ""
        categories = sorted(set(re.findall(r"/category/([a-z0-9-]+)", home)))

        def posts(category):
            html = fetch(f"{self.base_url}/category/{category}") or ""
            return [self.base_url + path
                    for path in re.findall(self.link_pattern, html)]

        links = set()
        for found in in_parallel(posts, categories, threads, f"{self.name} categories"):
            links.update(found)
        return list(links)

    def page_count(self):
        """No page crawling: index_links already walks every category."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("sot.kg is crawled from its category pages")

    def extract(self, url, html):
        """Title from the page <title>, body from the Nuxt payload's content area.

        None when the post carries no Kyrgyz letters — that is a Russian post.
        """
        head = BeautifulSoup(html, "lxml").select_one(self.title_selector)
        title = head.get_text(strip=True) if head else ""
        match = re.search(r"window\.__NUXT__=(.*)", html, re.S)
        if not match:
            return None
        soup = BeautifulSoup(unescape_nuxt(match.group(1)), "lxml")
        body = soup.select_one(self.body_selector)
        if body is None:
            return None
        for tag in body(NOISE_TAGS):
            tag.decompose()
        text = re.sub(r"\n{2,}", "\n", body.get_text("\n", strip=True))
        if not any(letter in title + text for letter in self.kyrgyz_letters):
            return None
        return {"url": url, "title": title, "text": text}
