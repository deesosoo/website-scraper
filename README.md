# Website scraper

Turns websites into clean Markdown files you can read offline. It handles multi-page tutorials, GitHub and GitLab READMEs and docs, and Jupyter notebooks. It also has browser-console helpers for sites that block automated access. Each item becomes one Markdown file, named after its title.

- Multi-page guides are merged into one file, in chapter order.
- Code blocks keep their language, and relative links and images become full URLs.
- From GitHub, it saves a repository's README, a file list and the README of each subfolder.
- Jupyter notebooks become Markdown, with text cells as prose and code cells as code blocks.
- The output is a folder of `.md` files that work in any editor, in Obsidian, or as input to an LLM.

## Supported sources

The scripts are currently set up for the [Arm AI Portal "Code" page](https://developer.arm.com/ai/code) and the sites it links to, and for the whole of [learn.arm.com](https://learn.arm.com/). The page selectors are listed under [Notes](#notes) if you want to adapt the scripts to another site.

| Content type | Script | Where the content comes from |
| --- | --- | --- |
| Learning paths (93) | `scrape_learning_paths.py` | learn.arm.com: every chapter of the path, merged into one file |
| Code examples (28) | `scrape_code_examples.py` | The linked GitHub or GitLab repository: README / doc / notebook and a file list |
| Containerized examples (4) | `build_containerized_examples.py` | The portal page (overview, compatible models, `topo clone` command) and the GitHub README |
| All of learn.arm.com | `scrape_learn_arm.py` | Learning paths filed by category and subject, as on the site, plus install guides, courses and insights |
| Documentation (4) | `convert_arm_doc.py`, `page_to_markdown.py` | Multi-page Arm guides from support.arm.com, merged into one file in contents order, plus single pages such as blog posts and product pages |

## Requirements

- Python 3.9+
- `pip install -r requirements.txt` (BeautifulSoup and markdownify)
- Recommended: the [GitHub CLI](https://cli.github.com/), logged in with `gh auth login`. The code-example scripts use the GitHub API. Without `gh`, they make unauthenticated requests, which are limited to 60 per hour. You can also set a `GITHUB_TOKEN` environment variable instead.
- A desktop browser (Chrome, Edge or Firefox) for the steps marked **browser** below.

## Why some steps run in your browser

`developer.arm.com`, `support.arm.com` and `gitlab.arm.com` use bot protection that blocks scripts. `learn.arm.com`, GitHub and raw GitHub files don't. For the protected sites, the `browser/` folder has small snippets that you paste into the DevTools console (F12 → Console) while viewing the page. Each snippet downloads a file that the Python scripts then read. The snippets only read pages you already have open; they don't try to get around the protection.

## Quick start

The URL lists in `data/` were collected in December 2026, so you can run the first two steps straight away:

```bash
pip install -r requirements.txt

# 1. Learning paths  ->  output/Learning Paths/*.md
python scrape_learning_paths.py data/learning_paths.tsv "output/Learning Paths"

# 2. Code examples  ->  output/Code Examples/*.md
python scrape_code_examples.py data/code_examples.tsv "output/Code Examples" --gitlab-docs gitlab_docs.json
```

Leave out `--gitlab-docs` to skip the 9 GitLab-hosted examples. Their docs need step 2a below.

To save the whole of learn.arm.com instead, which needs no URL list:

```bash
python scrape_learn_arm.py output/learn.arm.com
```

## Step by step

### 1. (Optional) Refresh the URL lists (browser)

1. Open <https://developer.arm.com/ai/code> and tick one **Type** filter, such as *Learning paths* or *Code examples*.
2. Paste [`browser/collect_listing.js`](browser/collect_listing.js) into the console. It goes through every results page and downloads `listing.tsv`.
3. Save it as `data/learning_paths.tsv` or `data/code_examples.tsv`.

The format is one item per line, `title<TAB>description<TAB>url`. `title<TAB>url` also works. Lines starting with `#` are ignored.

### 2. Learning paths

```bash
python scrape_learning_paths.py data/learning_paths.tsv "output/Learning Paths"
```

- Reads the introduction page and every chapter in the left-hand menu, converts them to Markdown, and joins them in order. Each section starts with its source URL.
- Code blocks keep their language. Links and images point to the full learn.arm.com URLs. The feedback and share sections are removed.
- Some listing entries link to a chapter of a path that is already in the list. Those are reported as `DUP` and skipped.
- Files that already exist are skipped. Add `--overwrite` to replace them.

### 2a. GitLab docs for code examples (browser)

1. Open any page on <https://gitlab.arm.com>, such as one of the URLs in the snippet.
2. Paste [`browser/fetch_gitlab_docs.js`](browser/fetch_gitlab_docs.js) into the console. It downloads `gitlab_docs.json`.
3. Move it into this folder.

### 3. Code examples

```bash
python scrape_code_examples.py data/code_examples.tsv "output/Code Examples" --gitlab-docs gitlab_docs.json
```

For each example, the file has the portal description, the source link, and then:

- **GitHub folder or repo:** a linked file list and the README (`.md`, `.adoc` or `.rst`). For folders, the README of each subfolder is added too.
- **GitHub file:** the file itself. Jupyter notebooks are converted to Markdown, with text cells as prose and code cells as code blocks.
- **GitLab:** the Markdown doc from `gitlab_docs.json`.
- If a linked folder no longer exists, the repository's main README is used instead, with a note saying so.

### 4. Containerized examples (browser + Python)

1. Open each example page, wait for it to load, and paste [`browser/extract_containerized_example.js`](browser/extract_containerized_example.js) into the console:
   - <https://developer.arm.com/ai/examples/composable-ai-perception-object-detection>
   - <https://developer.arm.com/ai/examples/topo-executorch-image-classifier>
   - <https://developer.arm.com/ai/examples/topo-onnx-text-generator>
   - <https://developer.arm.com/ai/examples/topo-llama-web-ui>

   Each run downloads `containerized.json` with **all** pages captured so far. Keep the last one.
2. Build the Markdown:

   ```bash
   python build_containerized_examples.py containerized.json "output/Containerized Examples"
   ```

Each file has the overview, the compatible models (target device, task, size, format and description), the `topo clone` command for the portal's default model, and the repository's file list and README.

### 5. Documentation

The documentation entries are listed in [`data/documentation.tsv`](data/documentation.tsv). They come in two kinds.

**Multi-page Arm guides (browser + Python)**, such as the RenderDoc user guide and the SME Programmer's Guide on support.arm.com:

1. Open the guide's first page, for example <https://support.arm.com/documentation/109246/0101>.
2. Paste [`browser/crawl_arm_docs.js`](browser/crawl_arm_docs.js) into the console. It clicks through every entry in the guide's contents, including sub-chapters that only appear once their parent is open. Each page is saved in the tab's session storage as soon as it is captured.
3. The site sometimes reloads the whole page between chapters, which stops the script. If that happens, wait for the page to load and paste the script again: it carries on from where it stopped. To start a guide over, run `sessionStorage.clear()` in the console first.
4. When every page has been captured, it downloads `arm_doc.json`, with the pages in contents order. Convert it:

   ```bash
   python convert_arm_doc.py arm_doc.json "output/Documentation/SME Programmer's Guide.md" --title "SME Programmer's Guide"
   ```

   Chapter headings are nested by how deep each page sits in the guide, and each page ends with its source URL. Images use their permanent links on Arm's site, and Note boxes stay as quotes.

**Single pages**, such as a blog post or a product page:

```bash
# A normal page, fetched directly
python page_to_markdown.py https://pytorch.org/blog/pt-executorch-ethos-u85/ "output/Documentation/Getting started with PyTorch, ExecuTorch, and Ethos-U85.md" --selector .content-inner

# A page that blocks scripts: save it first with browser/save_page.js, which downloads page.json
python page_to_markdown.py page.json "output/Documentation/ML SDK for Vulkan.md" --readme https://github.com/arm/ai-ml-sdk-for-vulkan --link-list
```

`page_to_markdown.py` options:

- `--selector` picks the element that holds the main content. Without it, the script tries common containers such as `article` and `main`.
- `--title` and `--description` set the heading and the one-line summary.
- `--readme` adds a GitHub repository's README.
- `--link-list` adds every link on the page. This helps when cards on the page hide their URLs.

### 6. All of learn.arm.com

```bash
python scrape_learn_arm.py output/learn.arm.com
```

This saves everything on [learn.arm.com](https://learn.arm.com/), in folders that follow the site's own categories. It reads the listings straight from the site, so it needs no URL list or browser step.

```
output/learn.arm.com/
├── Learning Paths/
│   ├── _Index.md                                  every path, by category and subject
│   ├── Servers and Cloud Computing/
│   │   ├── AI-ML/<Title>.md                      every chapter merged into one file
│   │   ├── Databases/<Title>.md
│   │   └── ...
│   ├── Laptops and Desktops/ ...
│   ├── Mobile, Graphics, and Gaming/ ...
│   ├── Automotive/ ...
│   ├── Embedded and Microcontrollers/ ...
│   └── Cross-Platform/ ...
├── Install Guides/<Title>.md                      sub-guides merged in (Docker Desktop, Docker Engine, ...)
├── Courses/<Course>/NN Module ... .md             one file per module, lessons in order
└── Insights/<Area>.md                             overview and every question and answer
```

- **Learning paths** go in `<Category>/<Subject>/`, using the subject filter shown on each category page. Each file starts with its category, subject and skill level. The site lists some paths under more than one category (a Cross-Platform path may also appear under Laptops and Desktops). Each of those is saved once, in the category its URL belongs to. `_Index.md` still lists every category's paths as the site shows them, and entries saved elsewhere say where (for example *saved under Cross-Platform / AI-ML*). Add `--copy-cross-listed` if you'd rather have a copy in every folder where the site shows the path.
- **Install guides** are one flat A–Z list on the site, so they're one flat folder here.
- **Courses**: each module is one file, with its numbered sections (1.1, 1.2, …) and every lesson.
- **Insights**: one file per area (ExecuTorch, SME, SVE), with one heading per question.
- The site has an AI section, but it's a filter over learning paths that are already in the category folders, so it doesn't get a folder of its own.

Options:

- `--only paths guides courses insights` runs just those sections.
- `--limit N` saves only the first N items of each section, which is useful for a quick test.
- `--workers N` sets how many pages are fetched at once. The default is 4.
- `--copy-cross-listed` saves a copy of each learning path in every category that lists it, instead of one copy.
- `--overwrite` replaces files that already exist. Without it, existing files are skipped, so you can stop the script and run it again to carry on.

A full run fetches about 3,000 pages, so start it and leave it running.

## Output

```
output/
├── Learning Paths/           # one .md per learning path
├── Code Examples/            # one .md per code example
├── Containerized Examples/   # one .md per containerized example
├── Documentation/            # one .md per guide or page
└── learn.arm.com/            # the whole site, by category (see step 6)
```

Characters that aren't allowed in file names, such as `:`, are replaced with `-`.

## Files

```
common.py                          shared helpers: HTTP, GitHub API, HTML and notebook to Markdown, link fixing
scrape_learning_paths.py           learning paths -> Markdown
scrape_learn_arm.py                all of learn.arm.com -> Markdown, by category and subject
scrape_code_examples.py            code examples -> Markdown
build_containerized_examples.py    containerized examples -> Markdown
convert_arm_doc.py                 captured multi-page Arm guide -> one Markdown file
page_to_markdown.py                single web page (URL or page.json) -> Markdown
browser/collect_listing.js         export a portal listing to TSV
browser/fetch_gitlab_docs.js       export GitLab docs to JSON
browser/extract_containerized_example.js   capture a containerized example page to JSON
browser/crawl_arm_docs.js          capture every page of an Arm guide to JSON (resumable)
browser/save_page.js               save the current page's main content to JSON
data/learning_paths.tsv            URL list (December 2026)
data/code_examples.tsv             URL list (December 2026)
data/documentation.tsv             URL list (December 2026)
```

## Notes

- To use the scrapers on another site, or after a site redesign, update the HTML selectors in `scrape_learning_paths.py`: `lg:c-col-9` for the page content and `left-nav-pane` for the chapter menu. The card selectors in the browser snippets may need the same. The GitHub, GitLab and notebook handling in `common.py` works for any repository.
- The scripts pause briefly between requests. Please keep them polite.
- The scraped content belongs to Arm and the respective repository owners and is covered by their licences. This repo contains only the tooling.
