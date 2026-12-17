// The person's screens grouped by area, in the server's order (Sell, Buy, Stock, Accounts).
export function groupActions(b) {
	const order = b?.sections || [];
	const by = {};
	for (const a of b?.actions || []) (by[a.section || "Other"] ||= []).push(a);
	return Object.keys(by)
		.sort((x, y) => (order.indexOf(x) + 1 || 99) - (order.indexOf(y) + 1 || 99))
		.map((section) => ({ section, actions: by[section] }));
}
