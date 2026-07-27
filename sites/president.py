import json
import random
import re
import threading
import time

import requests
from bs4 import BeautifulSoup

from scraper import HEADERS, NOISE_TAGS, Site

API = "https://president.kg/api/v1/news"

SPAN = 200
STEP = 10

sessions = threading.local()


def session():
    """One requests.Session per thread, so cookies and connections are reused."""
    if not hasattr(sessions, "value"):
        sessions.value = requests.Session()
    return sessions.value


class President(Site):
    """president.kg, the Kyrgyz feed of the presidential press service.

    A Next.js single-page app that renders nothing server-side: every article is
    fetched from a Spring backend at /api/v1/news/<id>, which answers with a JSON
    object carrying the headline in titleKg/titleRu/titleEn and the HTML body in
    content.titleKg/titleRu/titleEn — the "title" keys inside content hold the
    body, not a title. The Kyrgyz text is titleKg plus content.titleKg; a
    Russian-only record leaves both empty, which is how those are dropped.

    Live ids answer 200; a deleted id or one past the newest answers 404, and the
    two are indistinguishable, so the id space is treated as a dense range pocked
    with gaps. get-published, the real listing, needs a login, so discovery walks
    every id from 1 to the newest. Ids are not chronological — old material was
    imported at high ids — so the range cannot be trimmed by date. Links are the
    API urls themselves, since that is what has to be fetched; extract restores
    the public /kg/news/<id> address for the record.

    A WAF in front of the API blocks bursts: a flood of requests starts coming
    back 403 or 404 whether or not the id exists. Every fetch here rides that out
    — it retries a throttle with a growing backoff rather than reporting the page
    dead, so a real article is never lost to a momentary block, and on_dead is
    left unused so a throttled id is never written to the dead list. Run the parse
    at a modest --threads (6 or so) to keep the WAF quiet; the backoff copes if it
    trips anyway.
    """

    name = "president.kg"
    base_url = "https://president.kg"

    def alive(self, news_id):
        """Whether an id is live, for discovery — one paced, throttle-proof probe.

        Discovery runs single-threaded and unhurried, so the WAF stays quiet and
        a 404 can be trusted to mean the id is genuinely absent. A 403/5xx or a
        dropped connection is the WAF, and is retried with a backoff.
        """
        for attempt in range(6):
            time.sleep(random.uniform(0.2, 0.4))
            try:
                response = session().get(f"{API}/{news_id}", headers=HEADERS, timeout=30)
                if response.status_code == 200:
                    return True
                if response.status_code == 404:
                    return False
            except requests.RequestException:
                pass
            time.sleep(2 ** attempt + random.random())
        return False

    def in_range(self, start):
        """Whether the archive still reaches `start`, tolerant of deleted ids.

        A span of ids is sampled rather than a single one, so the gaps that
        deleted articles leave behind do not read as the end of the archive.
        """
        return any(self.alive(news_id)
                   for news_id in range(start, start + SPAN, STEP))

    def latest_id(self):
        """An upper bound on the newest id, doubling to overshoot then bisecting.

        Reading the current top each run beats hardcoding one that goes stale as
        the press service keeps publishing. The result sits just above the real
        newest id; the handful of 404s past the end are dropped in the parse.
        """
        high = 512
        while self.in_range(high):
            high *= 2
        low = high // 2
        while high - low > SPAN:
            middle = (low + high) // 2
            if self.in_range(middle):
                low = middle
            else:
                high = middle
        return high

    def index_links(self, threads):
        """Every id from 1 to just past the newest, as its /api/v1/news/<id> url."""
        top = self.latest_id()
        print(f"{self.name}: walking ids 1..{top}")
        return [f"{API}/{news_id}" for news_id in range(1, top + 1)]

    def page_count(self):
        """No page crawling: index_links already spans every id."""
        return 0

    def page_url(self, index):
        raise NotImplementedError("president.kg is crawled from its news API")

    def fetch(self, url, on_dead=None):
        """Download one /api/v1/news/<id> reply during the parse, waiting out the WAF.

        A 200 is returned as-is. A 404 is rechecked once after a short pause —
        gone twice is a real gap and gives None, while gone once was most likely
        the WAF. A throttle — 403, 429, 5xx or a dropped connection — is retried
        with an exponential, jittered backoff. on_dead is ignored on purpose, so a
        throttled id is never written to the dead list.
        """
        missing = 0
        for attempt in range(12):
            time.sleep(random.uniform(0.1, 0.25))
            try:
                response = session().get(url, headers=HEADERS, timeout=30)
                if response.status_code == 200:
                    return response.text
                if response.status_code == 404:
                    missing += 1
                    if missing >= 2:
                        return None
                    time.sleep(0.6)
                    continue
            except requests.RequestException:
                pass
            time.sleep(min(1.5 * 2 ** min(attempt, 5), 45) + random.random())
        return None

    def extract(self, url, html):
        """Kyrgyz title and body from one /api/v1/news/<id> JSON reply.

        None when the record carries no Kyrgyz text — an empty titleKg and an
        empty content.titleKg together mean a Russian-only or unpublished id.
        """
        try:
            data = json.loads(html)
        except ValueError:
            return None
        title = (data.get("titleKg") or "").strip()
        body_html = (data.get("content") or {}).get("titleKg") or ""
        soup = BeautifulSoup(body_html, "lxml")
        for tag in soup(NOISE_TAGS):
            tag.decompose()
        text = re.sub(r"\n{2,}", "\n", soup.get_text("\n", strip=True))
        if not title and not text:
            return None
        news_id = url.rsplit("/", 1)[-1]
        return {"url": f"{self.base_url}/kg/news/{news_id}",
                "title": title,
                "text": text}
