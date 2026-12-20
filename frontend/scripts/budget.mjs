// rx_ui's speed budget, checked after every build (yarn build): the files a phone downloads.
// The main bundle (loaded on every visit) and its styles stay small; each page's own chunk
// stays small, so opening a page is instant. Over budget, the build fails: split the page,
// lazy-load the heavy part, or leave the heavy view to the desk.
// Charts (frappe-ui/charts on ECharts) are the one exception: ECharts is one shared chunk
// (charts-*), loaded only by pages that draw a chart and cached across them
// (vite.config.js: manualChunks); frappe-ui's chart code stays in ordinary chunks.
import { readdirSync, readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { join } from "node:path";

const DIR = new URL("../../rx_ui/public/frontend/assets/", import.meta.url).pathname;
const KB = 1024;
const BUDGET = {
	main: 200 * KB, // index-*.js: the app shell, router, frappe-ui core
	css: 60 * KB, // index-*.css
	chunk: 30 * KB, // any other chunk: a page, or a frappe-ui component it pulls in
	charts: 260 * KB, // charts-*.js: ECharts (and zrender)
};

const rows = readdirSync(DIR)
	.filter((f) => /\.(js|css)$/.test(f))
	.map((f) => {
		const gz = gzipSync(readFileSync(join(DIR, f))).length;
		const kind = /^index-.*\.js$/.test(f) ? "main" : /^index-.*\.css$/.test(f) ? "css" : /^charts-.*\.js$/.test(f) ? "charts" : "chunk";
		return { f, gz, kind, max: BUDGET[kind] };
	})
	.sort((a, b) => b.gz - a.gz);

// chart chunks (should there be more than one) are downloaded together: their sum is held to the budget
const chartRows = rows.filter((r) => r.kind === "charts");
const chartsGz = chartRows.reduce((a, r) => a + r.gz, 0);
for (const r of chartRows) r.max = BUDGET.charts;
const over = rows.filter((r) => r.kind !== "charts" && r.gz > r.max);
if (chartsGz > BUDGET.charts) over.push({ f: chartRows.map((r) => r.f).join(" + "), gz: chartsGz, kind: "charts", max: BUDGET.charts });
const show = (r) => `${(r.gz / KB).toFixed(1).padStart(6)} KB / ${(r.max / KB).toFixed(0)} KB  ${r.kind.padEnd(5)}  ${r.f}`;
console.log("\nrx_ui speed budget (gzipped):");
for (const r of rows.filter((x) => x.kind !== "charts").slice(0, 6)) console.log((r.gz > r.max ? "  OVER " : "  ok   ") + show(r));
if (chartRows.length) console.log((chartsGz > BUDGET.charts ? "  OVER " : "  ok   ") + show({ f: chartRows.map((r) => r.f).join(" + "), gz: chartsGz, kind: "charts", max: BUDGET.charts }));
if (over.length) {
	console.error(`\n${over.length} file(s) over budget:`);
	for (const r of over) console.error("  " + show(r));
	process.exit(1);
}
console.log(`  all ${rows.length} files within budget\n`);
