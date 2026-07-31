from scraper import Site


class Shailoo(Site):
    """shailoo.gov.kg, the Kyrgyz site of the Central Election Commission.

    News sits at /kg/news/<id>/ and is listed at /kg/news/ sixteen items to a
    page, paged with ?page=. The pager only ever links to the next page, never to
    the last one, and past its real end — page 540 or so — it replays that final
    page forever rather than emptying out, so the crawl runs open-ended and stops
    once a whole batch turns up nothing new.

    The page carries two h1s: the commission's name in the masthead and the
    headline in the content column, which is why the title is read from inside
    #page-content. The body is div#post, whose paragraphs come out of Word with
    their formatting spans intact; the shared extractor flattens those to text.
    """

    name = "shailoo.gov.kg"
    base_url = "https://shailoo.gov.kg"
    link_pattern = r"/kg/news/\d+/"
    title_selector = "#page-content h1"
    body_selector = "div#post"

    def page_url(self, index):
        """The Kyrgyz news listing: /kg/news/?page=1 onwards, newest first."""
        return f"{self.base_url}/kg/news/?page={index + 1}"
