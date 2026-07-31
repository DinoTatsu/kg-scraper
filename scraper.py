"""Generic crawler + text parser. Add a website by dropping a file in sites/."""

import argparse
import gzip
import importlib
import json
import os
import pkgutil
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).parent
LINKS_DIR = ROOT / "links"
RESULTS_DIR = ROOT / "results"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
NOISE_TAGS = ["script", "style", "figure", "img", "picture", "video", "iframe",
              "noscript", "form", "aside", "svg"]
PROGRESS_EVERY = 500

local = threading.local()


def fetch(url, retries=3, on_dead=None):
    """Download a page, retrying on network errors. Returns HTML or None.

    Anything below 500 gives up at once. Those are permanent, and retrying them
    only slows the crawl down when it walks off the end of a site's pagination.
    Those URLs are the ones passed to `on_dead`, so a caller can remember them
    and never ask again — a timeout or a 502 is not reported, since that page may
    well be there on the next run.
    """
    if not hasattr(local, "session"):
        local.session = requests.Session()
    for attempt in range(retries):
        try:
            response = local.session.get(url, headers=HEADERS, timeout=30)
            response.raise_for_status()
            return response.text
        except requests.HTTPError as error:
            if error.response is not None and error.response.status_code < 500:
                if on_dead is not None:
                    on_dead(url)
                return None
        except requests.RequestException:
            pass
        if attempt == retries - 1:
            return None
        time.sleep(1 + attempt)


def last_page_number(url, parameter="page"):
    """Highest page number a listing's pagination block links to.

    Reading the site's own number beats hardcoding one that goes stale as the
    archive grows.
    """
    html = requests.get(url, headers=HEADERS, timeout=30).text
    block = BeautifulSoup(html, "lxml").find(class_="pagination")
    return max(int(number) for number in re.findall(rf"{parameter}=(\d+)", str(block)))


def sitemap_links(url, pattern):
    """Article URLs listed in one sitemap, gunzipping it when it is compressed."""
    body = requests.get(url, headers=HEADERS, timeout=90).content
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    xml = body.decode("utf-8", errors="replace")
    return re.findall(rf"<loc>({pattern})</loc>", xml)


def in_parallel(function, items, threads, label="", on_result=None):
    """Map function over items, dropping None results, keeping input order.

    Reports progress every PROGRESS_EVERY completed items. `on_result` is called
    with each result as it arrives, serialised under the lock, so callers can
    write output incrementally instead of buffering it all.
    """
    total = len(items)
    done = 0
    lock = threading.Lock()

    def run_and_count(item):
        nonlocal done
        result = function(item)
        with lock:
            done += 1
            if result is not None and on_result is not None:
                on_result(result)
            if done % PROGRESS_EVERY == 0:
                print(f"  {label} {done}/{total} ({done / total:.1%})", flush=True)
        return result

    with ThreadPoolExecutor(max_workers=threads) as pool:
        return [result for result in pool.map(run_and_count, items) if result is not None]


class Site:
    """Base for every website. Subclasses set the selectors and the page list.

    `name` names links/<name>.txt and results/<name>.jsonl, `base_url` is
    prepended to relative links, `link_pattern` is a regex every article URL has
    to match, and `body_selector` is the container holding the article text.
    """

    name = ""
    base_url = ""
    link_pattern = ""
    title_selector = "h1"
    body_selector = ""

    def fetch(self, url, on_dead=None):
        """Download one article, by default through the shared fetcher.

        A site whose server rate-limits overrides this to pace itself and retry
        the throttle, so a page held back for a moment is never mistaken for one
        that is permanently gone.
        """
        return fetch(url, on_dead=on_dead)

    def page_url(self, index):
        """URL of list page `index`, counting from 0 at the newest."""
        raise NotImplementedError

    def index_links(self, threads):
        """Article links from a sitemap, if the site publishes a usable one.
        Merged with whatever the page-by-page crawl finds — the two sources
        rarely cover the same articles."""
        return []

    def page_count(self):
        """How many list pages to crawl: a number, None to crawl until pages
        stop yielding new links, or 0 when index_links already has everything.
        Return a number when the site has gaps, since a run of empty pages
        there means a quiet stretch, not the end of the archive."""
        return None

    def find_links(self, html):
        """Pull article URLs out of one list page."""
        soup = BeautifulSoup(html, "lxml")
        links = []
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            if re.search(self.link_pattern, href):
                links.append(href if href.startswith("http") else self.base_url + href)
        return links

    def extract(self, url, html):
        """Turn an article page into {url, title, text}, or None if it has no body."""
        soup = BeautifulSoup(html, "lxml")
        body = soup.select_one(self.body_selector)
        if body is None:
            return None
        for tag in body(NOISE_TAGS):
            tag.decompose()
        blocks = [block.get_text(" ", strip=True)
                  for block in body.find_all(["p", "h2", "h3", "li"])]
        text = "\n".join(block for block in blocks if block)
        if not text:
            text = body.get_text("\n", strip=True)
        title = soup.select_one(self.title_selector)
        return {"url": url,
                "title": title.get_text(strip=True) if title else "",
                "text": text}


def load_sites():
    """Discover every Site subclass under sites/ so new websites need no wiring.

    Site files do `from scraper import Site`, and under `python scraper.py` this
    file is __main__, so it is aliased first to stop Python from loading a second
    copy of it carrying a different Site.
    """
    sys.modules.setdefault("scraper", sys.modules[__name__])
    sites = {}
    for module_info in pkgutil.iter_modules([str(ROOT / "sites")]):
        module = importlib.import_module(f"sites.{module_info.name}")
        for value in vars(module).values():
            if isinstance(value, type) and issubclass(value, Site) and value is not Site:
                sites[value.name] = value()
    return sites


def crawl(site, pages, threads):
    """Collect article links from the site's list pages into links/<name>.txt.

    With `pages` unset, crawls until the archive runs out. Neither site marks its
    last page — 24.kg replays page 1 forever and kaktus.kg serves empty days — so
    the end is "a whole batch of pages produced no link we hadn't already seen".
    Links found by the pages are tracked apart from the sitemap ones so that check
    reflects what the pages themselves are still turning up, and the file is
    rewritten every batch so an interrupted crawl keeps what it found.
    """
    LINKS_DIR.mkdir(exist_ok=True)
    links_file = LINKS_DIR / f"{site.name}.txt"
    if pages is None:
        pages = site.page_count()

    from_index = site.index_links(threads)
    if from_index:
        print(f"{site.name}: {len(set(from_index))} links from the site index")

    from_pages = {}
    all_links = list(dict.fromkeys(from_index))
    batch_size = threads * 4
    index = 0
    last_report = 0

    while pages is None or index < pages:
        size = batch_size if pages is None else min(batch_size, pages - index)
        page_urls = [site.page_url(index + offset) for offset in range(size)]
        htmls = in_parallel(site.fetch, page_urls, threads)
        found_before = len(from_pages)
        for html in htmls:
            for link in site.find_links(html):
                from_pages.setdefault(link)
        index += size
        all_links = list(dict.fromkeys([*from_index, *from_pages]))
        links_file.write_text("\n".join(all_links) + "\n")
        if index - last_report >= PROGRESS_EVERY:
            last_report = index
            of_total = f"/{pages} ({index / pages:.1%})" if pages else ""
            print(f"  {site.name} crawl {index}{of_total} pages, "
                  f"{len(all_links)} links", flush=True)
        if pages is None and len(from_pages) == found_before:
            break

    links_file.write_text("\n".join(all_links) + "\n")
    print(f"{site.name}: {len(all_links)} links from {index} pages "
          f"and {len(set(from_index))} index entries")
    return all_links


def completed(jsonl_path):
    """Parsed URLs, plus where the last complete record ends and whether the
    tail is torn.

    A run killed mid-write — or a machine that goes down under one — leaves a
    truncated or NUL-padded record at the end of the file, and reading that back
    used to abort the resume instead of continuing from it. Damaged lines are
    always skipped; the offset only matters when the damage sits at the tail,
    which is the one place it can be cut off without dropping good records.
    """
    urls, good_end, position, torn_tail = [], 0, 0, False
    with jsonl_path.open("rb") as file:
        for line in file:
            position += len(line)
            try:
                urls.append(json.loads(line)["url"])
            except (ValueError, KeyError):
                torn_tail = True
                continue
            good_end, torn_tail = position, False
    return urls, good_end, torn_tail


def trim_nul_tail(path):
    """Drop the NUL padding an unclean shutdown leaves on results/<name>.txt.

    The text dump has no record structure to validate, but it is written
    alongside the .jsonl and loses its tail to the same crash. Stripping the
    zeros keeps them from ending up buried mid-file once appending resumes.
    """
    with path.open("r+b") as file:
        keep = file.seek(0, 2)
        while keep:
            start = max(0, keep - 65536)
            file.seek(start)
            block = file.read(keep - start).rstrip(b"\x00")
            if block:
                keep = start + len(block)
                break
            keep = start
        file.truncate(keep)


def pid_alive(pid):
    """Whether a process with this PID currently exists."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@contextmanager
def site_lock(name):
    """Hold results/<name>.lock for one parse, yielding whether we got it.

    parse() appends to shared files under a threading.Lock, which guards threads
    inside one process and nothing across processes: two runs of the same site
    interleave their appends and duplicate every record. A lockfile carrying the
    owner's PID closes that gap. A lock whose PID is no longer alive was left by
    a killed run, so it is cleared rather than trusted — at the cost that a
    recycled PID could keep us out, which for a hand-run scraper is harmless.
    """
    RESULTS_DIR.mkdir(exist_ok=True)
    lock = RESULTS_DIR / f"{name}.lock"
    if lock.exists():
        try:
            holder = int(lock.read_text().strip())
        except ValueError:
            holder = 0
        if holder and pid_alive(holder):
            print(f"{name}: already being parsed by pid {holder}, skipping")
            yield False
            return
        print(f"{name}: clearing stale lock from pid {holder}")
    lock.write_text(str(os.getpid()))
    try:
        yield True
    finally:
        if lock.exists() and lock.read_text().strip() == str(os.getpid()):
            lock.unlink()


def parse(site, threads, resume=True):
    """Read links/<name>.txt, extract text, write results/<name>.jsonl and .txt.

    Already-parsed URLs are read back out of the .jsonl, so an interrupted run
    continues where it stopped instead of refetching everything. URLs that came
    back permanently gone are remembered in results/<name>.dead.txt and skipped
    too: they leave no record in the .jsonl, so without that list every resume
    would spend hours re-requesting the same 404s before reaching new work.
    """
    RESULTS_DIR.mkdir(exist_ok=True)
    links_file = LINKS_DIR / f"{site.name}.txt"
    if not links_file.exists():
        print(f"{site.name}: no links file, crawl first")
        return
    with site_lock(site.name) as locked:
        if not locked:
            return
        urls = links_file.read_text().split()
        jsonl_path = RESULTS_DIR / f"{site.name}.jsonl"
        text_path = RESULTS_DIR / f"{site.name}.txt"
        dead_path = RESULTS_DIR / f"{site.name}.dead.txt"

        already_done = set()
        if resume and jsonl_path.exists():
            parsed_urls, good_end, torn_tail = completed(jsonl_path)
            already_done = set(parsed_urls)
            if torn_tail:
                dropped = jsonl_path.stat().st_size - good_end
                with jsonl_path.open("r+b") as file:
                    file.truncate(good_end)
                if text_path.exists():
                    trim_nul_tail(text_path)
                print(f"{site.name}: dropped a torn tail of {dropped} bytes from "
                      f"{jsonl_path.name}, resuming after {len(already_done)} records")
        known_dead = set()
        if resume and dead_path.exists():
            known_dead = set(dead_path.read_text().split())

        skip = already_done | known_dead
        todo = [url for url in urls if url not in skip]
        if skip:
            print(f"{site.name}: {len(already_done)} already parsed, "
                  f"{len(known_dead)} known dead, {len(todo)} to go")

        dead_lock = threading.Lock()
        mode = "a" if already_done else "w"
        with jsonl_path.open(mode) as jsonl_file, \
                text_path.open(mode) as text_file, \
                dead_path.open("a" if known_dead else "w") as dead_file:

            def note_dead(url):
                with dead_lock:
                    dead_file.write(url + "\n")
                    dead_file.flush()

            def parse_one(url):
                html = site.fetch(url, on_dead=note_dead)
                return site.extract(url, html) if html else None

            def write(article):
                jsonl_file.write(json.dumps(article, ensure_ascii=False) + "\n")
                text_file.write(f"{article['title']}\n{article['text']}\n\n")
                jsonl_file.flush()
                text_file.flush()

            articles = in_parallel(parse_one, todo, threads, f"{site.name} parse", write)
        print(f"{site.name}: parsed {len(articles)}/{len(todo)} articles")


def main():
    sites = load_sites()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["crawl", "parse", "all"])
    parser.add_argument("site", nargs="?", default="all",
                        help=f"one of: {', '.join(sites)} (default: all)")
    parser.add_argument("--pages", type=int, default=None,
                        help="list pages to crawl (default: the whole archive)")
    parser.add_argument("--threads", type=int, default=10)
    parser.add_argument("--restart", action="store_true",
                        help="re-parse everything instead of resuming")
    arguments = parser.parse_args()

    if arguments.site != "all" and arguments.site not in sites:
        parser.error(f"unknown site {arguments.site!r}; have: {', '.join(sites)}")
    chosen = sites.values() if arguments.site == "all" else [sites[arguments.site]]

    for site in chosen:
        if arguments.action in ("crawl", "all"):
            crawl(site, arguments.pages, arguments.threads)
        if arguments.action in ("parse", "all"):
            parse(site, arguments.threads, resume=not arguments.restart)


if __name__ == "__main__":
    main()
