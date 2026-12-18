// Split a quantity over batches, earliest expiry first (the batches come sorted).
export function fefo(qty, batches, used = {}) {
	const out = [];
	let left = Number(qty) || 0;
	for (const b of batches) {
		if (left <= 0) break;
		const free = (Number(b.qty) || 0) - (used[b.batch_no] || 0);
		if (free <= 0) continue;
		const take = Math.min(free, left);
		out.push({ batch_no: b.batch_no, qty: take });
		left -= take;
	}
	return { parts: out, short: left };
}
