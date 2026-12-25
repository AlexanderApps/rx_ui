// Logistic areas on a transfer line: Auto (rx_setup takes it from the areas holding it, in
// walking order) or one chosen. row.areas: where the item is, by area ({area, label, type,
// batch_no, qty} in stock units; null when the warehouse has no areas).
import { qty } from "@/format";

export const AUTO = "auto";

const cf = (row) => Number(row.conversion_factor) || 1;
export const held = (row) => (row.areas || []).filter((a) => !row.has_batch_no || a.batch_no === row.batch_no);
export const areaOf = (row) => (row.area && row.area !== AUTO ? row.area : null);

// what Auto takes, e.g. "1AS2001 ×20 · 1BP2001 ×10"
export function plan(row) {
	let left = (Number(row.qty) || 0) * cf(row);
	const out = [];
	for (const a of held(row)) {
		if (left <= 1e-9) break;
		const take = Math.min(a.qty, left);
		out.push(`${a.label} ×${qty(take / cf(row))}`);
		left -= take;
	}
	if (left > 1e-9) out.push(`${qty(left / cf(row))} in no area`);
	return out.join(" · ");
}

export function areaOptions(row) {
	return [
		{ value: AUTO, label: `Auto: ${plan(row) || "no area holds it"}` },
		...held(row).map((a) => ({ value: a.area, label: `${a.label} · ${qty(a.qty / cf(row))} ${row.uom}`, description: a.type })),
	];
}

// more taken from the chosen area (over all lines) than it holds
export function areaProblem(row, rows) {
	if (!areaOf(row)) return "";
	const a = held(row).find((x) => x.area === row.area);
	const fromArea = rows.filter((x) => areaOf(x) === row.area && x.item_code === row.item_code && x.batch_no === row.batch_no).reduce((s, x) => s + (Number(x.qty) || 0) * cf(x), 0);
	return !a || fromArea > a.qty + 1e-9 ? `Only ${qty((a?.qty || 0) / cf(row))} ${row.uom} there` : "";
}
