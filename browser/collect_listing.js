// Collect every card from the Arm AI Portal "Code" listing into a TSV file.
//
// 1. Open https://developer.arm.com/ai/code in your browser.
// 2. Tick ONE "Type" filter (e.g. "Learning paths" or "Code examples").
// 3. Open DevTools (F12) -> Console, paste this whole file and press Enter.
// It walks through every results page and downloads `listing.tsv` with
// rows: title <TAB> description <TAB> url
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const cards = () =>
    [...document.querySelectorAll("a")]
      .filter((a) => /^[A-Z][A-Z ]+\n/.test(a.innerText) && a.innerText.split("\n").filter(Boolean).length >= 2)
      .map((a) => {
        const [, title = "", desc = ""] = a.innerText.split("\n").map((s) => s.trim()).filter(Boolean);
        return { title, desc: desc.replace(/\t/g, " "), url: a.href };
      });

  const all = new Map();
  for (let page = 1; page < 50; page++) {
    const current = cards();
    current.forEach((c) => all.set(c.url, c));
    const next = [...document.querySelectorAll("button")].find(
      (b) => (b.getAttribute("aria-label") || b.innerText) === "Go to next page"
    );
    if (!next || next.disabled || next.getAttribute("aria-disabled") === "true") break;
    const first = current[0] && current[0].url;
    next.click();
    for (let i = 0; i < 50; i++) {            // wait up to ~15 s for the next page to render
      await sleep(300);
      const now = cards();
      if (now.length && now[0].url !== first) break;
    }
  }

  const tsv = [...all.values()].map((c) => `${c.title}\t${c.desc}\t${c.url}`).join("\n") + "\n";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([tsv], { type: "text/tab-separated-values" }));
  a.download = "listing.tsv";
  a.click();
  console.log(`Saved ${all.size} entries to listing.tsv`);
})();
