// rx_ui's speed budget, checked after every build (yarn build): the files a phone downloads.
// The main bundle (loaded on every visit) and its styles stay small; each page's own chunk
// stays small, so opening a page is instant. Over budget, the build fails: split the page,
// lazy-load the heavy part, or leave the heavy view to the desk.
import { readdirSync, readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { join } from "node:path";

const DIR = new URL("../../rx_ui/public/frontend/assets/", import.meta.url).pathname;
const KB = 1024;
const BUDGET = {
	main: 200 * KB, // index-*.js: the app shell, router, frappe-ui core
	css: 60 * KB, // index-*.css
	chunk: 30 * KB, // any other chunk: a page, or a frappe-ui component it pulls in
};

const rows = readdirSync(DIR)
	.filter((f) => /\.(js|css)$/.test(f))
	.map((f) => {
		const gz = gzipSync(readFileSync(join(DIR, f))).length;
		const kind = /^index-.*\.js$/.test(f) ? "main" : /^index-.*\.css$/.test(f) ? "css" : "chunk";
		return { f, gz, kind, max: BUDGET[kind] };
	})
	.sort((a, b) => b.gz - a.gz);

const over = rows.filter((r) => r.gz > r.max);
const show = (r) => `${(r.gz / KB).toFixed(1).padStart(6)} KB / ${(r.max / KB).toFixed(0)} KB  ${r.kind.padEnd(5)}  ${r.f}`;
console.log("\nrx_ui speed budget (gzipped):");
for (const r of rows.slice(0, 6)) console.log((r.gz > r.max ? "  OVER " : "  ok   ") + show(r));
if (over.length) {
	console.error(`\n${over.length} file(s) over budget:`);
	for (const r of over) console.error("  " + show(r));
	process.exit(1);
}
console.log(`  all ${rows.length} files within budget\n`);
