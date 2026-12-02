// Read the ARITH tables of contents from dblp, in a normal browser tab.
//
// Why a browser: the cloud computer where the atlas is built cannot open
// dblp.org (network rules), so the lists are read in a browser tab on
// https://dblp.org/ and pasted back as JSON.
//
// How to use: open https://dblp.org/db/conf/arith/index.html, paste this file
// into the browser console (or a script tool), then call
//     await arithKeys()            -> list of table-of-contents keys, e.g. "arith2019"
//     await arithToc("arith2019")  -> the papers of that symposium
// Save each result as data/raw/dblp-<key>.json with
//     python3 tools/import_dblp.py <ARITH number> <key> <file with the result>
//
// The format of one paper:
//   {key, title, pages, doi, url, authors: [{name, pid}]}
// "pid" is dblp's person id. dblp gives two different people with the same
// name different pids and adds a number to the name ("Wei Wang 0001").

async function arithKeys() {
  const html = await (await fetch("/db/conf/arith/index.html")).text();
  const keys = [...html.matchAll(/db\/conf\/arith\/(arith\d{4}[a-z]?)\.html/g)].map(m => m[1]);
  return [...new Set(keys)].sort();
}

async function arithToc(key) {
  const q = `toc:db/conf/arith/${key}.bht:`;
  const url = `/search/publ/api?q=${encodeURIComponent(q)}&h=1000&format=json`;
  const j = await (await fetch(url)).json();
  const hits = (j.result.hits && j.result.hits.hit) || [];
  return hits
    .map(h => h.info)
    .filter(i => i.type !== "Editorship")
    .map(i => ({
      key: i.key,
      title: i.title,
      pages: i.pages || "",
      doi: i.doi || "",
      url: [].concat(i.ee || [])[0] || "",
      authors: [].concat((i.authors && i.authors.author) || []).map(a => ({ name: a.text, pid: a["@pid"] })),
    }));
}
