// A phone: holding an icon-only button (a header's Send, Print, In the desk…) says what it
// does, in a small note, and the tap that ends the hold doesn't press it.
import { onBeforeUnmount, onMounted } from "vue";
import { toast } from "frappe-ui";

const HOLD = 450; // ms

export function useLongPressLabels() {
	let timer = null;
	let shown = false;
	let startX = 0;
	let startY = 0;

	const iconOnly = (b) => b && b.getAttribute("aria-label") && b.offsetWidth <= 48 && b.querySelector('[class*="lucide-"], svg');
	function start(e) {
		const b = e.target.closest?.("button[aria-label], a[aria-label]");
		shown = false;
		clearTimeout(timer);
		if (!iconOnly(b)) return;
		startX = e.touches[0].clientX;
		startY = e.touches[0].clientY;
		timer = setTimeout(() => {
			shown = true;
			toast(b.getAttribute("aria-label"), { duration: 1500 });
			navigator.vibrate?.(10);
		}, HOLD);
	}
	function move(e) {
		if (Math.abs(e.touches[0].clientX - startX) > 10 || Math.abs(e.touches[0].clientY - startY) > 10) clearTimeout(timer);
	}
	const end = () => clearTimeout(timer);
	function click(e) {
		if (!shown) return;
		shown = false;
		e.preventDefault();
		e.stopPropagation();
	}
	const menu = (e) => shown && e.preventDefault(); // no "copy link" sheet over the note
	onMounted(() => {
		document.addEventListener("touchstart", start, { passive: true });
		document.addEventListener("touchmove", move, { passive: true });
		document.addEventListener("touchend", end, { passive: true });
		document.addEventListener("click", click, true);
		document.addEventListener("contextmenu", menu, true);
	});
	onBeforeUnmount(() => {
		document.removeEventListener("touchstart", start);
		document.removeEventListener("touchmove", move);
		document.removeEventListener("touchend", end);
		document.removeEventListener("click", click, true);
		document.removeEventListener("contextmenu", menu, true);
	});
}
