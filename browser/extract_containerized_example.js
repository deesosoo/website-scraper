// Capture one Arm AI Portal "Containerized example" page.
//
// 1. Open an example page, e.g. https://developer.arm.com/ai/examples/topo-llama-web-ui
// 2. Wait for it to finish loading, then open DevTools (F12) -> Console,
//    paste this whole file and press Enter.
// 3. Repeat on each containerized example page.
// Every run adds the current page to a list kept in the browser and downloads
// `containerized.json` containing ALL pages captured so far, so the last
// download is the complete file. Run `localStorage.removeItem("armContainerized")`
// to start over.
(() => {
  const main = document.querySelector("main");
  const pre = document.querySelector("pre");
  let panel = pre;
  for (let i = 0; i < 6 && panel; i++) {
    panel = panel.parentElement;
    if (/Use this project/.test(panel.innerText)) break;
  }
  const page = {
    url: location.href,
    title: main.querySelector("h1")?.innerText.trim(),
    gh: [...main.querySelectorAll("a")].find((a) => /github\.com/.test(a.href))?.href,
    intro: main.innerText.split("View on GitHub")[0].split("\n").slice(2).join("\n").trim(),
    models: [...main.querySelectorAll("a")]
      .filter((a) => /\/ai\/models\//.test(a.href))
      .map((a) => ({ lines: a.innerText.split("\n").map((s) => s.trim()).filter(Boolean), url: a.href })),
    commands: [...new Set([...document.querySelectorAll("pre")].map((c) => c.innerText.trim()))],
  };

  const KEY = "armContainerized";
  const all = JSON.parse(localStorage.getItem(KEY) || "{}");
  all[page.url] = page;
  localStorage.setItem(KEY, JSON.stringify(all));

  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(Object.values(all), null, 1)], { type: "application/json" }));
  a.download = "containerized.json";
  a.click();
  console.log(`Captured "${page.title}" (${page.models.length} models). ${Object.keys(all).length} page(s) in containerized.json`);
})();
