// Export Markdown docs from gitlab.arm.com, which blocks scripted downloads.
//
// 1. Open any page on https://gitlab.arm.com in your browser (e.g. one of the
//    URLs below) so the site's browser check passes.
// 2. Open DevTools (F12) -> Console, paste this whole file and press Enter.
// It downloads `gitlab_docs.json` ({"file.md": "<markdown>", ...}) for use with:
//    python scrape_code_examples.py data/code_examples.tsv OUT --gitlab-docs gitlab_docs.json
//
// Edit URLS if the portal adds or changes GitLab-hosted code examples.
const URLS = [
  "https://gitlab.arm.com/artificial-intelligence/ethos-u/ml-embedded-evaluation-kit/-/blob/main/docs/use_cases/ad.md",
  "https://gitlab.arm.com/artificial-intelligence/ethos-u/ml-embedded-evaluation-kit/-/blob/main/docs/use_cases/asr.md",
  "https://gitlab.arm.com/artificial-intelligence/ethos-u/ml-embedded-evaluation-kit/-/blob/main/docs/use_cases/inference_runner.md",
  "https://gitlab.arm.com/artificial-intelligence/ethos-u/ml-embedded-evaluation-kit/-/blob/main/docs/use_cases/img_class.md",
  "https://gitlab.arm.com/artificial-intelligence/ethos-u/ml-embedded-evaluation-kit/-/blob/main/docs/use_cases/kws.md",
  "https://gitlab.arm.com/artificial-intelligence/ethos-u/ml-embedded-evaluation-kit/-/blob/main/docs/use_cases/kws_asr.md",
  "https://gitlab.arm.com/artificial-intelligence/ethos-u/ml-embedded-evaluation-kit/-/blob/main/docs/use_cases/noise_reduction.md",
  "https://gitlab.arm.com/artificial-intelligence/ethos-u/ml-embedded-evaluation-kit/-/blob/main/docs/use_cases/object_detection.md",
  "https://gitlab.arm.com/artificial-intelligence/ethos-u/ml-embedded-evaluation-kit/-/blob/main/docs/use_cases/visual_wake_word.md",
];

(async () => {
  const docs = {};
  for (const url of URLS) {
    const res = await fetch(url.replace("/-/blob/", "/-/raw/"));
    if (!res.ok) { console.warn("Failed", res.status, url); continue; }
    docs[url.split("/").pop()] = await res.text();
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(docs, null, 1)], { type: "application/json" }));
  a.download = "gitlab_docs.json";
  a.click();
  console.log(`Saved ${Object.keys(docs).length} docs to gitlab_docs.json`);
})();
