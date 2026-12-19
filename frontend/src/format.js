const lang = navigator.language || "en";

export function money(v, currency) {
	const n = Number(v) || 0;
	try {
		return new Intl.NumberFormat(lang, { style: "currency", currency: currency || "GHS", maximumFractionDigits: 2 }).format(n);
	} catch {
		return n.toFixed(2);
	}
}

export function date(d) {
	if (!d) return "";
	const t = new Date(`${d}T00:00:00`);
	return Number.isNaN(+t) ? d : t.toLocaleDateString(lang, { day: "numeric", month: "short", year: "numeric" });
}

export function qty(v) {
	return (Math.round((Number(v) || 0) * 1000) / 1000).toLocaleString(lang);
}

/** "Dec 19, 2:05 PM" (the year when it isn't this year), from a server datetime. */
export function dateTime(d) {
	if (!d) return "";
	const t = new Date(String(d).replace(" ", "T"));
	if (Number.isNaN(+t)) return d;
	const opts = { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" };
	if (t.getFullYear() !== new Date().getFullYear()) opts.year = "numeric";
	return t.toLocaleString(lang, opts);
}
