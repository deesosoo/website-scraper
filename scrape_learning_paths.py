"""Scrape Arm Learning Paths (learn.arm.com) into one Markdown file per path.

Usage:
    python scrape_learning_paths.py data/learning_paths.tsv OUTPUT_DIR [--overwrite]

Each learning path's introduction page and every chapter listed in its left-hand
navigation are converted to Markdown and joined into "<Title>.md".
"""
import argparse
import os
import re
import textwrap
import time
from urllib.parse import urljoin

import bs4
from markdownify import markdownify

from common import http_get, read_list, safe_filename

BASE = "https://learn.arm.com"
DROP = (".content-head-container-mobile, #filters-container, .content-individual-mobile, "
        ".md\\:u-hide, script, style, button")


def html_to_md(node):
    for t in node.select(DROP):
        t.decompose()
    for img in node.find_all("img"):
        if img.get("src"):
            img["src"] = urljoin(BASE, img["src"])
    for a in node.find_all("a"):
        if a.get("href"):
            a["href"] = urljoin(BASE, a["href"])

    # Swap code blocks for placeholders so markdownify doesn't mangle them.
    blocks = []
    for pre in node.find_all("pre"):
        code = pre.find("code")
        lang = next((c[9:] for c in (code.get("class") or []) if c.startswith("language-")), "") if code else ""
        pre.replace_with(bs4.BeautifulSoup(f"<p>CODEBLOCKX{len(blocks)}X</p>", "html.parser"))
        blocks.append((lang, pre.get_text()))

    text = markdownify(str(node), heading_style="ATX", bullets="-")

    def restore(m):
        lang, body = blocks[int(m.group(1))]
        lines = [l.rstrip() for l in body.split("\n")]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        return "\n```%s\n%s\n```\n" % (lang, textwrap.dedent("\n".join(lines)))

    text = re.sub(r"CODEBLOCKX(\d+)X", restore, text)
    text = text.split("\n## Give feedback")[0]                    # drop feedback widget
    text = re.sub(r"\n(Next|Previous|Back)\s*$", "", text.strip())  # drop pager button
    text = re.sub(r"\]\((http[^)]*)\)(?=\w)", r"](\1) ", text)      # space after links
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def fetch_page(url):
    soup = bs4.BeautifulSoup(http_get(url, timeout=40), "html.parser")
    return soup, html_to_md(soup.find("div", class_="lg:c-col-9"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("list", help="TSV of learning paths (title<TAB>url or title<TAB>description<TAB>url)")
    ap.add_argument("out", help="output folder")
    ap.add_argument("--overwrite", action="store_true", help="replace files that already exist")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    seen = {}
    for title, _desc, url in read_list(args.list):
        m = re.match(r"(https://learn\.arm\.com/learning-paths/[^/]+/[^/]+/)", url.rstrip("/") + "/")
        if not m:
            print("SKIP not a learning path URL:", url)
            continue
        root = m.group(1)
        if root in seen:  # listing sometimes links a chapter of a path already scraped
            print("DUP", title, "->", seen[root])
            continue
        seen[root] = title

        path = os.path.join(args.out, safe_filename(title) + ".md")
        if not args.overwrite and os.path.exists(path) and os.path.getsize(path) > 0:
            print("SKIP exists", title)
            continue
        try:
            soup, intro = fetch_page(root)
            chapters = []
            for a in soup.find("div", class_="left-nav-pane").find_all("a"):
                href = a.get("href", "")
                full = urljoin(BASE, href)
                if href.startswith("/learning-paths/") and full != root and full not in [c[1] for c in chapters]:
                    chapters.append((a.get_text(" ", strip=True), full))

            parts = [f"# {title}\n\nSource: {root}\n", "## Introduction\n\n" + intro]
            for name, curl in chapters:
                _, body = fetch_page(curl)
                parts.append(f"## {name}\n\nSource: {curl}\n\n{body}")
                time.sleep(0.3)
            with open(path, "w", encoding="utf8") as f:
                f.write("\n\n---\n\n".join(parts) + "\n")
            print("OK", len(chapters) + 1, "pages", title)
        except Exception as e:
            print("FAIL", title, url, e)


if __name__ == "__main__":
    main()
