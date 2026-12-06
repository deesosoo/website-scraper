"""Scrape the whole of learn.arm.com into folders that mirror the site's own categories.

Usage:
    python scrape_learn_arm.py OUTPUT_DIR [--only paths guides courses insights]
                               [--limit N] [--workers 4] [--overwrite] [--copy-cross-listed]

Output:
    Learning Paths/<Category>/<Subject>/<Title>.md   every chapter merged into one file
    Learning Paths/_Index.md                         all paths by category and subject
    Install Guides/<Title>.md                        sub-guides merged in (e.g. Docker Desktop / Engine)
    Courses/<Course>/NN <Module>.md                  one file per module, lessons in order
    Insights/<Area>.md                               overview + every question and answer

The site lists some learning paths under more than one category (a Cross-Platform
path also shows up under Laptops and Desktops, for example). Each path is saved once,
in the category its URL belongs to. _Index.md still lists every category's paths as
the site shows them, pointing cross-listed ones to that single copy. Use
--copy-cross-listed to put a copy in every category/subject folder instead.

--limit N  scrapes only the first N items of each section (handy for a quick test).
Files that already exist are skipped unless --overwrite is given.
"""
import argparse
import collections
import os
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

import bs4

from common import http_get, safe_filename
from scrape_learning_paths import html_to_md

BASE = "https://learn.arm.com"
CATEGORIES = [  # (folder name, URL slug), in the order the site shows them
    ("Servers and Cloud Computing", "servers-and-cloud-computing"),
    ("Laptops and Desktops", "laptops-and-desktops"),
    ("Mobile, Graphics, and Gaming", "mobile-graphics-and-gaming"),
    ("Automotive", "automotive"),
    ("Embedded and Microcontrollers", "embedded-and-microcontrollers"),
    ("Cross-Platform", "cross-platform"),
]
PATH_RE = re.compile(r"/learning-paths/[^/]+/[^/]+/")
ARGS = None


def soup(url):
    time.sleep(0.2)  # keep it polite
    return bs4.BeautifulSoup(http_get(url, timeout=40), "html.parser")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8") as f:
        f.write(text.rstrip() + "\n")


def exists(path):
    return not ARGS.overwrite and os.path.exists(path) and os.path.getsize(path) > 0


def run(jobs, label):
    """jobs: [(path, build_fn)], build_fn() -> (markdown, page_count). Runs a few in parallel."""
    jobs = jobs[:ARGS.limit] if ARGS.limit else jobs
    counts = collections.Counter()

    def one(job):
        path, build = job
        if exists(path):
            return "skip", path
        try:
            text, n = build()
            write(path, text)
            return "ok", f"{n:3d} pages  {os.path.relpath(path, ARGS.out)}"
        except Exception as e:
            return "fail", f"{path}: {e!r}"

    with ThreadPoolExecutor(ARGS.workers) as ex:
        for status, msg in ex.map(one, jobs):
            counts[status] += 1
            if status != "skip":
                print(status.upper(), msg, flush=True)
    print(f"== {label}: {counts['ok']} saved, {counts['skip']} already there, {counts['fail']} failed\n", flush=True)


def multi_page(root, title, meta="", whole_page=False):
    """The root page plus every sub-page under it, in menu order.

    Learning paths list their chapters in the left menu. Install guides link their
    sub-guides from the page body instead, so for those the whole page is searched.
    """
    s = soup(root)
    nav = s.find("div", class_="left-nav-pane")
    links = s.find_all("a") if whole_page else (nav.find_all("a") if nav else [])
    pages = []
    for a in links:
        full = urljoin(BASE, a.get("href", "")).split("#")[0].split("?")[0]
        if full.startswith(root) and full != root and full not in [p[1] for p in pages]:
            pages.append((a.get_text(" ", strip=True), full))
    parts = [f"# {title}\n\n{meta}Source: {root}\n",
             "## Introduction\n\n" + html_to_md(s.find("div", class_="lg:c-col-9"))]
    for name, url in pages:
        parts.append(f"## {name}\n\nSource: {url}\n\n" + html_to_md(soup(url).find("div", class_="lg:c-col-9")))
    return "\n\n---\n\n".join(parts), len(pages) + 1


# --------------------------------------------------------------------------- learning paths
def list_learning_paths():
    """Every card on every category page: (category, subject, title, root_url, skill)."""
    pages = {slug: soup(f"{BASE}/learning-paths/{slug}/") for _, slug in CATEGORIES}
    # Subject filter names; cards without a subject tag show the subject as a label instead.
    all_subjects = {cb["name"].upper(): cb["name"] for p in pages.values() for cb in p.select("ads-checkbox.group-subjects")}
    cards = []
    for cat, slug in CATEGORIES:
        s = pages[slug]
        subjects = {cb["data-urlized-name"]: cb["name"] for cb in s.select("ads-checkbox.group-subjects")}
        skills = {cb["data-urlized-name"]: cb["name"] for cb in s.select("ads-checkbox[class*=group-skill]")}
        seen = set()
        for c in s.select("div.path-div"):
            a = next((a for a in c.find_all("a") if PATH_RE.match(a.get("href", ""))), None)
            if not a:
                continue
            url = BASE + PATH_RE.match(a["href"]).group(0)
            if url in seen:
                continue
            seen.add(url)
            tags = [t[4:] for t in c.get("class", []) if t.startswith("tag-")]
            subj = next((subjects[t] for t in tags if t in subjects), "")
            if not subj:
                lab = c.select_one("p.card-subject")
                txt = lab.get_text(" ", strip=True) if lab else ""
                subj = all_subjects.get(txt.upper(), txt.title())
            t = c.select_one("h6.learning-path-title")
            cards.append({"category": cat, "subject": subj or "Other",
                          "title": (t or a).get_text(" ", strip=True), "url": url,
                          "skill": next((skills[t] for t in tags if t in skills), "")})
        print(f"{cat}: {len(seen)} paths", flush=True)
    return cards


def learning_paths():
    cards = list_learning_paths()
    root_dir = os.path.join(ARGS.out, "Learning Paths")
    for c in cards:
        c["path"] = os.path.join(root_dir, safe_filename(c["category"]), safe_filename(c["subject"]),
                                 safe_filename(c["title"]) + ".md")

    # Fetch each path once, in the category its URL belongs to; copy it to the others afterwards.
    home = {}
    for c in cards:
        own = c["url"].split("/")[4] == dict((n, s) for n, s in CATEGORIES)[c["category"]]
        if c["url"] not in home or own:
            home[c["url"]] = c
    jobs = []
    for c in home.values():
        meta = f"Category: {c['category']}  \nSubject: {c['subject']}  \n" + \
               (f"Skill level: {c['skill']}  \n" if c["skill"] else "")
        jobs.append((c["path"], lambda c=c, meta=meta: multi_page(c["url"], c["title"], meta)))
    print(f"{len(cards)} listings, {len(home)} unique learning paths", flush=True)
    run(jobs, "learning paths")

    if ARGS.copy_cross_listed:
        copied = 0
        for c in cards:
            src = home[c["url"]]["path"]
            if c["path"] != src and os.path.exists(src) and not exists(c["path"]):
                os.makedirs(os.path.dirname(c["path"]), exist_ok=True)
                shutil.copyfile(src, c["path"])
                copied += 1
        print(f"== copied {copied} cross-listed paths into their other categories\n", flush=True)

    # Index: every category lists what the site shows there. Without copies, cross-listed
    # entries link to the single saved file and say where it is.
    index = collections.defaultdict(lambda: collections.defaultdict(list))
    for c in cards:
        target = c if ARGS.copy_cross_listed else home[c["url"]]
        if os.path.exists(target["path"]):
            note = "" if target is c else f" _(saved under {target['category']} / {target['subject']})_"
            index[c["category"]][c["subject"]].append(
                (c["title"], os.path.relpath(target["path"], root_dir).replace("\\", "/"), note))
    lines = [f"# Learning Paths\n\nSource: {BASE}/learning-paths/\n",
             "Paths listed under more than one category appear in each of those folders, as on the site.\n"
             if ARGS.copy_cross_listed else
             "Each path is saved once, in the category its URL belongs to. Every category lists all the paths "
             "the site shows under it; those saved in another category say where to find them.\n"]
    for cat, _ in CATEGORIES:
        subs = index[cat]
        lines.append(f"## {cat} ({sum(map(len, subs.values()))})\n")
        for subj, items in sorted(subs.items(), key=lambda kv: -len(kv[1])):
            lines += [f"### {subj} ({len(items)})\n"] + [f"- [{t}](<{p}>){n}" for t, p, n in sorted(items)] + [""]
    write(os.path.join(root_dir, "_Index.md"), "\n".join(lines))


# --------------------------------------------------------------------------- install guides
def install_guides():
    s = soup(BASE + "/install-guides/")
    out_dir = os.path.join(ARGS.out, "Install Guides")
    jobs, index, seen = [], [f"# Install Guides\n\nSource: {BASE}/install-guides/\n"], set()
    for card in s.select(".tool-card"):
        a = next((a for a in card.find_all("a") if a.get("href", "").startswith("/install-guides/") and "?" not in a["href"]), None)
        if not a or a["href"] in seen:
            continue
        seen.add(a["href"])
        url = urljoin(BASE, a["href"])
        title = (card.select_one(".install-guide-title") or a).get_text(" ", strip=True)
        jobs.append((os.path.join(out_dir, safe_filename(title) + ".md"),
                     lambda url=url, title=title: multi_page(url, title, whole_page=True)))
        index.append(f"- [{title}](<{safe_filename(title)}.md>)")
    print(f"{len(jobs)} install guides", flush=True)
    write(os.path.join(out_dir, "_Index.md"), "\n".join(index))
    run(jobs, "install guides")


# --------------------------------------------------------------------------- courses
def courses():
    s = soup(BASE + "/courses/")
    slugs = []
    for el in s.select("[href], [link]"):
        m = re.fullmatch(r"/courses/([^/]+)/", el.get("href") or el.get("link") or "")
        if m and m.group(1) not in slugs:
            slugs.append(m.group(1))
    print("courses:", slugs, flush=True)
    for slug in slugs:
        home = f"{BASE}/courses/{slug}/"
        hs = soup(home)
        title = hs.title.get_text().split(" | ")[0].strip()
        cdir = os.path.join(ARGS.out, "Courses", safe_filename(title))
        # The full lesson menu is only on lesson pages: open the first module's first lesson.
        # (Find it before html_to_md below, which rewrites the links in place.)
        first = next(urljoin(BASE, a["href"]) for a in hs.find_all("a", href=True)
                     if urljoin(BASE, a["href"]).startswith(home) and urljoin(BASE, a["href"]) != home)
        if not exists(os.path.join(cdir, "00 Course overview.md")):
            write(os.path.join(cdir, "00 Course overview.md"),
                  f"# {title}\n\nSource: {home}\n\n" + html_to_md(hs.select_one("main.course-main")))
        ls = soup(first)
        jobs = []
        for i, g in enumerate(ls.select("ads-expansion-panel.course-module-group"), 1):
            num = g.select_one(".course-module-number")
            mtitle = g.select_one(".course-panel-navigation-target").get_text(" ", strip=True)
            label = f"Module {num.get_text(strip=True)} - {mtitle}" if num else mtitle
            sections = []
            for sg in g.select("ads-expansion-panel.course-subsection-group"):
                sn = sg.select_one(".course-subsection-number")
                st = sg.select_one(".course-panel-navigation-target").get_text(" ", strip=True)
                sections.append(((sn.get_text(strip=True) + " " if sn else "") + st,
                                 [(a.get_text(" ", strip=True), urljoin(BASE, a["href"])) for a in sg.select("a[href]")]))
            if not sections:
                sections = [("", [(a.get_text(" ", strip=True), urljoin(BASE, a["href"])) for a in g.select("a[href]")])]

            def build(label=label, sections=sections):
                parts, n = [f"# {label}\n\nCourse: {title}  \nSource: {sections[0][1][0][1]}\n"], 0
                for st, lessons in sections:
                    if st:
                        parts.append(f"## {st}")
                    for lt, lu in lessons:
                        body = soup(lu).select_one("div.course-body")
                        md = re.sub(r"^# .*\n+", "", html_to_md(body) if body else "")  # h1 repeats the menu title
                        md = re.sub(r"^(#{1,3}) ", lambda m: "#" * (len(m.group(1)) + 3) + " ", md, flags=re.M)
                        parts.append(f"### {lt}\n\nSource: {lu}\n\n{md}")
                        n += 1
                return "\n\n".join(parts), n
            jobs.append((os.path.join(cdir, f"{i:02d} {safe_filename(label)}.md"), build))
        run(jobs, f"course {title}")


# --------------------------------------------------------------------------- insights
def insights():
    s = soup(BASE + "/insights/")
    areas = []
    for el in s.select("[href], [link]"):
        h = el.get("href") or el.get("link") or ""
        if re.fullmatch(r"/insights/[^/]+/", h) and h not in areas:
            areas.append(h)
    print("insight areas:", areas, flush=True)
    jobs = []
    for h in areas:
        def build(h=h):
            url = urljoin(BASE, h)
            p = soup(url)
            out = [f"# {p.title.get_text().split(' | ')[0].strip()}\n\nSource: {url}\n"]
            ov = p.select_one("section.insight-overview")
            if ov:
                out.append(re.sub(r"^#+ ", "## ", html_to_md(ov), flags=re.M))
            entries = p.select("div.insight-entry")
            for el in entries:
                q = el.select_one(".insight-entry__question-text").get_text(" ", strip=True)
                a = html_to_md(el.select_one(".insight-entry__answer"))
                a = re.sub(r"^(#{1,4}) ", lambda m: "#" * (len(m.group(1)) + 1) + " ", a, flags=re.M)
                out.append(f"## {q}\n\nSource: {url}#{el.get('id', '')}\n\n{a}")
            return "\n\n".join(out), len(entries)
        name = h.strip("/").split("/")[-1]
        name = {"executorch": "ExecuTorch"}.get(name, name.upper() if len(name) <= 4 else name.title())
        jobs.append((os.path.join(ARGS.out, "Insights", safe_filename(name) + ".md"), build))
    run(jobs, "insights")


SECTIONS = {"paths": learning_paths, "guides": install_guides, "courses": courses, "insights": insights}


def main():
    global ARGS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", help="output folder")
    ap.add_argument("--only", nargs="+", choices=list(SECTIONS), default=list(SECTIONS))
    ap.add_argument("--limit", type=int, default=0, help="only the first N items per section (for testing)")
    ap.add_argument("--workers", type=int, default=4, help="pages fetched in parallel (default 4)")
    ap.add_argument("--overwrite", action="store_true", help="replace files that already exist")
    ap.add_argument("--copy-cross-listed", action="store_true",
                    help="save a copy of each learning path in every category that lists it (default: one copy)")
    ARGS = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles choke on titles like "μ"
    for name in ARGS.only:
        print(f"#### {name}", flush=True)
        SECTIONS[name]()


if __name__ == "__main__":
    main()
