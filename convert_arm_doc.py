"""Convert a captured Arm documentation guide into one Markdown file.

Usage:
    python convert_arm_doc.py arm_doc.json "OUT.md" [--title "..."] [--source URL]

arm_doc.json comes from browser/crawl_arm_docs.js:
    {"prefix": "https://support.arm.com/documentation/<id>/<version>",
     "pages": [{"url": ..., "html": ...}, ...]}   # already in contents order

Each page keeps its place in the contents: chapter headings are nested by how
deep the page sits in the guide, and every page ends with its source URL.
"""
import argparse
import json
import re

from common import html_to_markdown

BASE = "https://support.arm.com"


def page_md(html, depth):
    html = html.replace("�", "®")  # ® can be lost if the capture went through a non-UTF-8 step
    md = html_to_markdown(html, BASE).replace("?lang=en", "")

    # Images are temporary blob: URLs wrapped in a link to the permanent file -> keep the permanent file.
    md = re.sub(r"\[!\[([^\]]*)\]\(blob:[^)]*\)\]\(([^)?]+)(\?token=)?\)", r"![\1](\2)", md)
    md = re.sub(r"!\[([^\]]*)\]\(blob:[^)]*\)", r"[image: \1]", md)
    md = re.sub(r"^((?:> ?)+)#{1,6} (.+)$", r"\1**\2**", md, flags=re.M)  # Note / Caution boxes

    # Page title at depth+2; headings inside the page sit below it.
    first = [True]

    def relevel(m):
        n = len(m.group(1))
        lvl = depth + 2 if first[0] else depth + 2 + max(1, n - 3)
        first[0] = False
        return "#" * min(6, lvl) + " "

    md = re.sub(r"^(#{1,6}) ", relevel, md, flags=re.M)
    return re.sub(r"\n(Feedback|Next|Previous)\s*$", "", md.strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data", help="arm_doc.json from browser/crawl_arm_docs.js")
    ap.add_argument("out", help="output .md file")
    ap.add_argument("--title", help="title for the file (default: the captured page title)")
    ap.add_argument("--source", help="URL to show as the source (default: the guide URL)")
    args = ap.parse_args()

    data = json.load(open(args.data, encoding="utf8"))
    prefix = data["prefix"]
    title = args.title or data.get("title") or prefix
    parts = [f"# {title}\n\nSource: {args.source or prefix}\n\nDocument: {prefix}"]
    for p in data["pages"]:
        rel = p["url"][len(prefix):].strip("/")
        depth = len(rel.split("/")) if rel else 0
        parts.append(f"{page_md(p['html'], depth)}\n\nSource: {p['url']}")
    with open(args.out, "w", encoding="utf8") as f:
        f.write("\n\n---\n\n".join(parts) + "\n")
    print("OK", args.out, len(data["pages"]), "pages")


if __name__ == "__main__":
    main()
