from datetime import date, timedelta

from scraper import Site


ARCHIVE_START = date(2020, 12, 1)
"""Earliest day with Kyrgyz articles."""


class Kaktus(Site):
    name = "kaktus.kg"
    base_url = "https://kaktus.kg"
    link_pattern = r"/doc/\d+_"
    body_selector = "div.Article--text"

    def page_url(self, index):
        """Archived by day: ?lable=8&date=2026-07-21, counting back from today."""
        return f"{self.base_url}/?lable=8&date={date.today() - timedelta(days=index)}"

    def page_count(self):
        """One page per day back to ARCHIVE_START.

        Fixed rather than crawl-until-empty because the Kyrgyz section went
        dormant between mid-2023 and spring 2026: those empty days sit in the
        middle of the archive, not at its end.
        """
        return (date.today() - ARCHIVE_START).days + 1
