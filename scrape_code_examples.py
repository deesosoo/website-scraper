"""Scrape Arm AI Portal "Code examples" into one Markdown file per example.

Usage:
    python scrape_code_examples.py data/code_examples.tsv OUTPUT_DIR [--gitlab-docs gitlab_docs.json]

Code examples link to GitHub or GitLab. For each one this saves the portal
description, the source link, a file listing (GitHub) and the documentation:
README / linked Markdown file / notebook converted to Markdown.

gitlab.arm.com sits behind a bot-protection check that blocks scripts, so GitLab
docs are read from a JSON file you export from your browser with
browser/fetch_gitlab_docs.js (see README). Without it, GitLab entries are skipped.
"""
import argparse
import json
import os
import time

from common import fix_relative_links, github_docs, read_list, safe_filename


def gitlab_docs(url, docs):
    name = url.rsplit("/", 1)[1]
    if name not in docs:
        raise KeyError(f"{name} not in --gitlab-docs file (export it with browser/fetch_gitlab_docs.js)")
    d = url.rsplit("/", 1)[0] + "/"
    return fix_relative_links(docs[name], d, d.replace("/-/blob/", "/-/raw/")), None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("list", help="TSV: title<TAB>description<TAB>url")
    ap.add_argument("out", help="output folder")
    ap.add_argument("--gitlab-docs", help="JSON {\"file.md\": \"contents\"} exported from the browser")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    docs = json.load(open(args.gitlab_docs, encoding="utf8")) if args.gitlab_docs else {}

    for title, desc, url in read_list(args.list):
        try:
            if "github.com" in url:
                body, listing = github_docs(url)
            elif "gitlab" in url:
                body, listing = gitlab_docs(url, docs)
            else:
                raise ValueError("unsupported host")
            parts = [f"# {title}\n\n{desc}\n\nSource: {url}".replace("\n\n\n", "\n\n")]
            if listing:
                parts.append("## Files\n\n" + listing)
            parts.append("## Documentation\n\n" + body.strip())
            with open(os.path.join(args.out, safe_filename(title) + ".md"), "w", encoding="utf8") as f:
                f.write("\n\n---\n\n".join(parts) + "\n")
            print("OK", title)
        except Exception as e:
            print("FAIL", title, url, e)
        time.sleep(0.3)


if __name__ == "__main__":
    main()
