// A computer's keyboard on a list page: "/" jumps to the page's search box; ↓ / ↑ move from
// row to row (each row's link), Enter opens it, Esc leaves the search for the rows. Not while
// typing in a field or with a dialog open; the sidebar's own links aren't rows.
const ROWS = 'main ul > li > a[href], main ul > li > button[data-row]';

const visible = (el) => !!el && el.offsetParent !== null && el.getClientRects().length > 0;
const typing = (el) => !!el?.closest?.('input, textarea, select, [contenteditable="true"]');
const dialogOpen = () => !!document.querySelector('[role="dialog"][data-state="open"], [role="alertdialog"][data-state="open"]');

export function listKeys(e) {
	if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || dialogOpen()) return false;
	const active = document.activeElement;
	if (e.key === "/" && !typing(active)) {
		const box = [...document.querySelectorAll('main input[type="search"]')].find(visible);
		if (!box) return false;
		e.preventDefault();
		box.focus();
		box.select();
		return true;
	}
	if (e.key === "Escape" && active?.matches?.('main input[type="search"]')) {
		active.blur();
		return false; // Esc may still close something else
	}
	const down = e.key === "ArrowDown";
	if (!down && e.key !== "ArrowUp") return false;
	const inSearch = active?.matches?.('main input[type="search"]');
	if (typing(active) && !inSearch) return false;
	const rows = [...document.querySelectorAll(ROWS)].filter(visible);
	if (!rows.length) return false;
	const i = rows.indexOf(active);
	if (i < 0 && !inSearch && !down) return false; // ↑ outside the list scrolls as usual
	const next = i < 0 ? rows[0] : rows[Math.max(0, Math.min(rows.length - 1, i + (down ? 1 : -1)))];
	e.preventDefault();
	next.focus();
	next.scrollIntoView({ block: "nearest" });
	return true;
}
