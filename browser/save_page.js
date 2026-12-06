// Save the main content of the current page for page_to_markdown.py.
//
// Use this for single pages that block scripts or are built in the browser,
// e.g. https://developer.arm.com/mobile-graphics-and-gaming/ml-sdk-vulkan
//
// 1. Open the page and wait for it to finish loading.
// 2. Open DevTools (F12) -> Console, paste this whole file and press Enter.
// It downloads `page.json` ({url, title, html, links}), then run:
//    python page_to_markdown.py page.json OUT.md --title "..."
(() => {
  const main = document.querySelector("main") || document.body;
  const page = {
    url: location.href,
    title: document.title,
    html: main.innerHTML,
    links: [...main.querySelectorAll("a")].map((a) => [a.innerText.trim(), a.href]),
  };
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(page)], { type: "application/json" }));
  a.download = "page.json";
  a.click();
  console.log("Saved page.json");
})();
