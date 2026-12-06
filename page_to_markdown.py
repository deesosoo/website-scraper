"""Save a single web page (article, blog post, product page) as Markdown.

Usage:
    python page_to_markdown.py URL_OR_page.json OUT.md [options]

Input is either
  - a URL, fetched directly (works for most normal sites), or
  - page.json saved with browser/save_page.js (for sites that block scripts
    or build the page in the browser).

Options:
  --selector CSS     element holding the main content (default: auto-detect)
  --title TEXT       title for the file (default: the page title)
  --description TXT  one-line summary under the title
  --readme URL       also append a GitHub repo/folder README (e.g. the product's repo)
  --link-list        append every link on the page (useful when cards hide their URLs)

Examples:
    python page_to_markdown.py https://pytorch.org/blog/pt-executorch-ethos-u85/ out.md --selector .content-inner
    python page_to_markdown.py page.json "ML SDK for Vulkan.md" --readme https://github.com/arm/ai-ml-sdk-for-vulkan --link-list
"""
import argparse
import json
import os

import bs4

from common import github_docs, headings_start_at, html_to_markdown, http_get, shift_headings

AUTO = ["article .content-inner", ".post-content", "article", "main", "[role=main]", "#content", ".content", "body"]
DROP = "script, style, button, nav, header, footer, form, aside, .sharing, .sharedaddy, .c-advanced-sticky-nav, img[src*='.svg']"


def load(src, selector):
    if os.path.exists(src):
        page = json.load(open(src, encoding="utf8"))
        return page["url"], page.get("title", ""), page["html"], page.get("links", [])
    html = http_get(src)
    soup = bs4.BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else ""
    node = soup.select_one(selector) if selector else next((soup.select_one(s) for s in AUTO if soup.select_one(s)), soup)
    if node is None:
        raise SystemExit(f"Selector {selector!r} matched nothing on {src}")
    links = [[a.get_text(" ", strip=True), a.get("href", "")] for a in node.find_all("a")]
    return src, title, str(node), links


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", help="URL or page.json from browser/save_page.js")
    ap.add_argument("out", help="output .md file")
    ap.add_argument("--selector")
    ap.add_argument("--title")
    ap.add_argument("--description")
    ap.add_argument("--readme")
    ap.add_argument("--link-list", action="store_true")
    args = ap.parse_args()

    url, page_title, html, links = load(args.src, args.selector)
    if os.path.exists(args.src) and args.selector:
        html = str(bs4.BeautifulSoup(html, "html.parser").select_one(args.selector) or html)
    title = args.title or page_title.split(" | ")[0].split(" - ")[0] or url

    soup = bs4.BeautifulSoup(html, "html.parser")
    for a in soup.find_all("a"):          # in-page anchors (#section) add noise
        if a.get("href", "").startswith("#"):
            a.unwrap()
    body = headings_start_at(html_to_markdown(str(soup), url, DROP), 2)
    if body.startswith("## ") and body.split("\n", 1)[0][3:].strip() == title:
        body = body.split("\n", 1)[1].strip() if "\n" in body else ""  # don't repeat the title

    head = f"# {title}\n\n" + (f"{args.description}\n\n" if args.description else "") + f"Source: {url}"
    parts = [head, body]

    if args.link_list:
        seen, items = set(), []
        for text, href in links:
            text = " ".join(text.split())
            if text and href.startswith("http") and (text, href) not in seen:
                seen.add((text, href))
                items.append(f"- [{text}]({href})")
        if items:
            parts.append("## Links on this page\n\n" + "\n".join(items))

    if args.readme:
        readme, _ = github_docs(args.readme)
        parts.append(f"## Repository README\n\nSource: {args.readme}\n\n" + shift_headings(readme.strip(), 2))

    with open(args.out, "w", encoding="utf8") as f:
        f.write("\n\n---\n\n".join(parts) + "\n")
    print("OK", args.out)


if __name__ == "__main__":
    main()
