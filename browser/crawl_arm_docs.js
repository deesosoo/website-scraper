// Capture a multi-page Arm documentation guide (support.arm.com / developer.arm.com/documentation).
//
// 1. Open the guide's first page, e.g. https://support.arm.com/documentation/109246/0101
// 2. Open DevTools (F12) -> Console, paste this whole file and press Enter.
// 3. The script clicks through every entry in the guide's contents, including
//    sub-chapters that only appear once their parent is opened. Each page is
//    saved in sessionStorage as soon as it is captured.
// 4. The site sometimes does a full page reload between chapters, which stops
//    the script. If that happens, just paste and run it again: it carries on
//    from where it stopped.
// 5. When every page is captured it downloads `arm_doc.json`, in contents order,
//    for use with:  python convert_arm_doc.py arm_doc.json OUT.md --title "..."
//
// To start a guide over: sessionStorage.clear()
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  for (let i = 0; i < 60 && !document.querySelector(".section-wrapper"); i++) await sleep(250);
  await sleep(1500);

  const m = location.pathname.match(/^\/documentation\/[^/]+\/[^/]+/);
  if (!m) return console.error("Open a guide page under /documentation/<id>/<version> first.");
  const prefix = location.origin + m[0];
  const norm = (h) => h.split("#")[0].split("?")[0].replace(/\/$/, "");
  const KEY = "crawl:" + prefix;
  const st = JSON.parse(sessionStorage.getItem(KEY) || '{"known":[],"done":[],"top":[],"kids":{}}');
  st.kids = st.kids || {};
  const save = () => sessionStorage.setItem(KEY, JSON.stringify(st));
  const content = () => document.querySelector(".section-wrapper");
  const rel = (u) => u.slice(prefix.length).replace(/^\//, "");
  const addKnown = () => {
    for (const a of document.querySelectorAll("a")) {
      const h = norm(a.href);
      if (!h.startsWith(prefix)) continue;
      if (!st.known.includes(h)) st.known.push(h);
      const inBody = content() && content().contains(a);
      if (!inBody && rel(h) && !rel(h).includes("/") && !st.top.includes(h)) st.top.push(h);  // contents order
    }
  };
  const depth = (u) => (rel(u) ? rel(u).split("/").length : 0);
  const record = (u) => {
    sessionStorage.setItem("page:" + u, content()?.innerHTML || "");
    if (!st.done.includes(u)) st.done.push(u);
    // While a page is open the contents tree shows its sub-pages: remember their order,
    // reading only links outside the page body (body text can link sub-pages out of order).
    const body = content();
    const kids = [];
    for (const a of document.querySelectorAll("a")) {
      if (body && body.contains(a)) continue;
      const h = norm(a.href);
      if (h.startsWith(prefix) && depth(h) === depth(u) + 1 && (depth(u) === 0 || rel(h).startsWith(rel(u) + "/")) && !kids.includes(h)) kids.push(h);
    }
    if (kids.length) st.kids[u] = kids;
  };

  addKnown();
  const here = norm(location.href);
  if (!st.done.includes(here) && content()) record(here);
  if (!st.known.includes(prefix)) st.known.unshift(prefix);
  save();

  for (;;) {
    const next = st.known.find((h) => !st.done.includes(h));
    if (!next) break;
    const link = [...document.querySelectorAll("a")].find((a) => norm(a.href) === next);
    if (!link) {                      // not in the visible contents tree: load it directly
      save();
      console.log("Loading", next, "- run the script again once the page has loaded.");
      location.href = next;
      return;
    }
    const before = content()?.innerHTML;
    link.click();
    for (let i = 0; i < 60; i++) {    // wait up to 15 s for the new page to render
      await sleep(250);
      if (content() && content().innerHTML !== before && norm(location.href) === next) break;
    }
    await sleep(400);
    record(next);
    addKnown();
    save();
    console.log(`Captured ${st.done.length}/${st.known.length}: ${rel(next) || "(front page)"}`);
  }

  // Order pages like the contents: front page, then each chapter depth-first.
  const children = (u) => {
    const all = st.known.filter((k) => k !== u && depth(k) === depth(u) + 1 && (depth(u) === 0 || rel(k).startsWith(rel(u) + "/")));
    const seen = (st.kids[u] || []).filter((k) => all.includes(k));
    return [...seen, ...all.filter((k) => !seen.includes(k))];
  };
  const order = [prefix];
  const walk = (u) => { order.push(u); children(u).forEach(walk); };
  st.top.forEach(walk);
  st.known.filter((u) => !order.includes(u)).forEach((u) => order.push(u));

  const out = { prefix, title: document.title, pages: order.map((u) => ({ url: u, html: sessionStorage.getItem("page:" + u) || "" })) };
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out)], { type: "application/json" }));
  a.download = "arm_doc.json";
  a.click();
  console.log(`Done: ${order.length} pages saved to arm_doc.json`);
})();
