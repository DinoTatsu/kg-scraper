from scraper import Site


class Nazar(Site):
    """nazarnews.org.

    Kyrgyz news lives at /posts/<slug>. The site also runs a Russian mirror under
    /ru/posts/ and category listings at /posts/category/N, and the link pattern
    keeps both out so only Kyrgyz articles are collected. Articles carry no <h1>
    — the headline is only in the page <title> — so that is what the title
    selector reads.
    """

    name = "nazarnews.org"
    base_url = "https://nazarnews.org"
    link_pattern = r"^(?:https?://nazarnews\.org)?/posts/(?!category/)"
    title_selector = "title"
    body_selector = "div#post_desc"

    def page_url(self, index):
        """The feed: /?&page=1 onwards.

        Past the last real page the feed keeps returning already-seen articles
        instead of 404ing, so an unbounded crawl ends on the first batch that
        turns up no link it had not already recorded.
        """
        return f"{self.base_url}/?&page={index + 1}"
