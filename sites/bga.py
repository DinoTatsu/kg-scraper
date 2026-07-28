from scraper import Site


class Bga(Site):
    """bga.kg, Bishkek's city planning and architecture directorate.

    A WordPress site on default query-string permalinks — posts are /?p=<id> —
    with no usable sitemap, so discovery pages through the post feed at /?paged=N
    until a batch turns up no new post. The site is bilingual with no path split
    between the languages, so extract drops anything whose title and body carry no
    Kyrgyz-only letters, keeping the Russian posts out. The headline sits only in
    the page <title>; the body is the theme's <article> block.
    """

    name = "bga.kg"
    base_url = "https://bga.kg"
    link_pattern = r"[?&]p=\d+"
    title_selector = "title"
    body_selector = "article"
    kyrgyz_letters = "өүңӨҮҢ"

    def page_url(self, index):
        """The post feed: /?paged=1 onwards, newest first."""
        return f"{self.base_url}/?paged={index + 1}"

    def extract(self, url, html):
        """Standard extraction, dropped when nothing reads as Kyrgyz.

        The site mixes Kyrgyz and Russian posts under the same /?p= space, so
        language is judged from the text itself: a post with no ө/ү/ң-style
        letters in its title or body is Russian and is skipped.
        """
        article = super().extract(url, html)
        if article is None:
            return None
        if not any(letter in article["title"] + article["text"]
                   for letter in self.kyrgyz_letters):
            return None
        return article
