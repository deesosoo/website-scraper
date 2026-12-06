"""Shared helpers for the Arm AI Portal scrapers."""
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from urllib.parse import quote, urljoin

UA = {"User-Agent": "Mozilla/5.0"}
README_RE = re.compile(r"readme(\.(md|adoc|rst|txt))?$", re.I)


def http_get(url, retries=3, timeout=60):
    """GET a URL as text, retrying transient errors (404s are raised immediately)."""
    headers = dict(UA)
    if url.startswith("https://api.github.com/") and os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    last = None
    for _ in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            return urllib.request.urlopen(req, timeout=timeout).read().decode("utf8")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
            last = e
        except Exception as e:  # network hiccup
            last = e
        time.sleep(2)
    raise last


def github_api(path):
    """Call the GitHub REST API. Uses the `gh` CLI when available (authenticated,
    higher rate limit), otherwise plain HTTPS (optionally with $GITHUB_TOKEN)."""
    if shutil.which("gh") and not os.environ.get("GITHUB_TOKEN"):
        r = subprocess.run(["gh", "api", path], capture_output=True, text=True, encoding="utf8")
        if r.returncode != 0:
            if "404" in r.stderr or "Not Found" in r.stdout:
                raise urllib.error.HTTPError(path, 404, "Not Found", None, None)
            raise RuntimeError(r.stderr.strip())
        return json.loads(r.stdout)
    return json.loads(http_get("https://api.github.com/" + path))


def html_to_markdown(html, base_url, drop="script, style, button, nav"):
    """Convert an HTML fragment to Markdown.

    Makes links and images absolute, keeps code blocks intact (with their
    language when tagged `language-xxx`) and removes elements matching `drop`.
    """
    import textwrap
    import bs4
    from markdownify import markdownify

    soup = bs4.BeautifulSoup(html, "html.parser")
    for t in soup.select(drop):
        t.decompose()
    for img in soup.find_all("img"):
        src = img.get("data-src") or img.get("src")
        if src:
            img["src"] = urljoin(base_url, src)
    for a in soup.find_all("a"):
        if a.get("href"):
            a["href"] = urljoin(base_url, a["href"])

    blocks = []  # swap code blocks for placeholders so markdownify can't mangle them
    for pre in soup.find_all("pre"):
        code = pre.find("code")
        lang = next((c[9:] for c in ((code.get("class") if code else None) or []) if c.startswith("language-")), "")
        pre.replace_with(bs4.BeautifulSoup(f"<p>CODEBLOCKX{len(blocks)}X</p>", "html.parser"))
        blocks.append(("" if lang in ("undefined", "none", "text") else lang, pre.get_text()))

    md = markdownify(str(soup), heading_style="ATX", bullets="-")

    def restore(m):
        lang, body = blocks[int(m.group(1))]
        lines = [l.rstrip() for l in body.split("\n")]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        return "\n```%s\n%s\n```\n" % (lang, textwrap.dedent("\n".join(lines)))

    md = re.sub(r"CODEBLOCKX(\d+)X", restore, md)
    md = re.sub(r"[ \t]+\n", "\n", md)
    return re.sub(r"\n{3,}", "\n\n", md).strip()


def shift_headings(md, by):
    """Demote every Markdown heading by `by` levels (capped at h6)."""
    if by <= 0:
        return md
    return re.sub(r"^(#{1,6}) ", lambda m: "#" * min(6, len(m.group(1)) + by) + " ", md, flags=re.M)


def headings_start_at(md, level):
    """Shift headings so the highest-level heading in `md` becomes `level`."""
    found = [len(h) for h in re.findall(r"^(#{1,6}) ", md, flags=re.M)]
    return shift_headings(md, level - min(found)) if found and min(found) < level else md


def safe_filename(name):
    """Make a title safe to use as a Windows/macOS/Linux file name."""
    return re.sub(r'[<>:"/\\|?*]', "-", name).strip().rstrip(".")


def read_list(path):
    """Read a TSV list. Rows are `title<TAB>url` or `title<TAB>description<TAB>url`."""
    rows = []
    for line in open(path, encoding="utf8").read().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        title, url = cols[0].strip(), cols[-1].strip()
        desc = cols[1].strip() if len(cols) >= 3 else ""
        rows.append((title, desc, url))
    return rows


def fix_relative_links(text, link_base, img_base):
    """Rewrite relative Markdown/HTML links and images to absolute URLs."""
    def repl(m):
        bang, label, target = m.group(1), m.group(2), m.group(3)
        if re.match(r"^(https?:|mailto:|#)", target):
            return m.group(0)
        return f"{bang}[{label}]({urljoin(img_base if bang else link_base, target)})"

    text = re.sub(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)", repl, text)
    return re.sub(r'(<img[^>]*src=")(?!https?:)([^"]+)"',
                  lambda m: f'{m.group(1)}{urljoin(img_base, m.group(2))}"', text)


def notebook_to_md(raw):
    """Convert a Jupyter notebook (JSON text) to Markdown: text cells + fenced code cells."""
    nb = json.loads(raw)
    lang = nb.get("metadata", {}).get("language_info", {}).get("name", "python")
    out = []
    for c in nb.get("cells", []):
        src = "".join(c.get("source", []))
        if not src.strip():
            continue
        if c["cell_type"] == "markdown":
            out.append(src)
        else:
            out.append(f"```{lang if c['cell_type'] == 'code' else ''}\n{src}\n```")
    return "\n\n".join(out)


def _parse_github_url(url):
    m = re.match(r"https://github\.com/([^/]+)/([^/]+)(?:/(tree|blob)/([^/]+)/?(.*))?$", url.rstrip("/"))
    if not m:
        raise ValueError("Not a GitHub URL: " + url)
    owner, repo, kind, branch, path = m.groups()
    return owner, repo, kind, branch, path or ""


def github_docs(url):
    """Return (markdown_body, file_listing_or_None) for a GitHub repo, folder or file URL.

    - file (blob): the file itself; notebooks are converted to Markdown
    - folder (tree) or repo root: its README plus a file listing; for folders,
      the README of each immediate subfolder is appended too
    - a folder that no longer exists falls back to the repository root
    """
    owner, repo, kind, branch, path = _parse_github_url(url)
    if not branch:
        branch = github_api(f"repos/{owner}/{repo}")["default_branch"]
    raw_base = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/"
    blob_base = f"https://github.com/{owner}/{repo}/blob/{branch}/"

    if kind == "blob":
        raw = http_get(raw_base + quote(path))
        d = path.rsplit("/", 1)[0] + "/" if "/" in path else ""
        body = notebook_to_md(raw) if path.endswith(".ipynb") else raw
        return fix_relative_links(body, blob_base + d, raw_base + d), None

    try:
        items = github_api(f"repos/{owner}/{repo}/contents/{quote(path)}?ref={quote(branch)}")
    except urllib.error.HTTPError as e:
        if e.code == 404 and path:
            body, listing = github_docs(f"https://github.com/{owner}/{repo}")
            note = (f"_Note: the linked folder `{path}` no longer exists on branch `{branch}`; "
                    "showing the repository root instead._\n\n")
            return note + body, listing
        raise

    listing, readme = [], None
    for it in sorted(items, key=lambda x: (x["type"] != "dir", x["name"].lower())):
        listing.append(f"- [{it['name']}{'/' if it['type'] == 'dir' else ''}]({it['html_url']})")
        if it["type"] == "file" and README_RE.match(it["name"]):
            readme = it["name"]

    d = path + "/" if path else ""
    body = http_get(raw_base + quote(d + readme)) if readme else "_No README found in this directory._"
    body = fix_relative_links(body, blob_base + d, raw_base + d)

    if path:  # a sample folder: also pull in each subfolder's README
        for it in items:
            if it["type"] != "dir":
                continue
            sd = d + it["name"] + "/"
            try:
                sub = github_api(f"repos/{owner}/{repo}/contents/{quote(sd.rstrip('/'))}?ref={quote(branch)}")
            except Exception:
                continue
            rd = next((x["name"] for x in sub if x["type"] == "file" and README_RE.match(x["name"])), None)
            if rd:
                sb = http_get(raw_base + quote(sd + rd))
                body += f"\n\n## {it['name']}/{rd}\n\n" + fix_relative_links(sb, blob_base + sd, raw_base + sd)
    return body, "\n".join(listing)
