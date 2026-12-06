"""Build Markdown files for Arm AI Portal "Containerized examples".

Usage:
    python build_containerized_examples.py containerized.json OUTPUT_DIR

The example pages on developer.arm.com are rendered in the browser and protected
against scripted access, so their details (overview, compatible models, Topo
command) are first captured with browser/extract_containerized_example.js, which
produces containerized.json. This script turns that JSON into Markdown and adds
the README and file listing from each example's GitHub repository.
"""
import argparse
import json
import os

from common import github_docs, safe_filename

TOPO_INSTALL = "https://developer.arm.com/dev-docs/topo/introduction/install/"
TOPO_DOCS = "https://developer.arm.com/dev-docs/topo"


def model_section(models):
    out = ["## Compatible Models\n"]
    for m in models:
        lines = m["lines"]
        name, device = lines[0], lines[1] if len(lines) > 1 else ""
        rest = lines[2:]
        desc = max(rest, key=len) if rest else ""          # badges vary; description is the long line
        meta = " · ".join(x for x in rest if x != desc)
        out.append(f"### [{name}]({m['url']})\n\n**Target:** {device}  \n**Details:** {meta}\n\n{desc}\n")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data", help="containerized.json from browser/extract_containerized_example.js")
    ap.add_argument("out", help="output folder")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    for ex in json.load(open(args.data, encoding="utf8")):
        title = ex["title"]
        intro = ex["intro"]
        if intro.startswith(title):
            intro = intro[len(title):].strip()
        cmds = "\n\n".join(f"```bash\n{c}\n```" for c in ex["commands"])
        parts = [
            f"# {title}\n\nSource: {ex['url']}\n\nGitHub: {ex['gh']}",
            "## Overview\n\n" + intro,
            model_section(ex["models"]),
            "## Use this project (Topo CLI)\n\n"
            f"1. Install the Topo CLI: {TOPO_INSTALL}\n"
            "2. Clone and configure the project (the portal's default model is shown; "
            "choose another compatible model by changing the model variable):\n\n"
            f"{cmds}\n\nTopo docs: {TOPO_DOCS}",
        ]
        try:
            body, listing = github_docs(ex["gh"])
            parts += ["## Repository Files\n\n" + listing, "## README\n\n" + body.strip()]
        except Exception as e:
            print("README FAIL", title, e)
        with open(os.path.join(args.out, safe_filename(title) + ".md"), "w", encoding="utf8") as f:
            f.write("\n\n---\n\n".join(parts) + "\n")
        print("OK", title, len(ex["models"]), "models")


if __name__ == "__main__":
    main()
