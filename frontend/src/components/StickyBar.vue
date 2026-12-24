<!-- What stays in view while a page scrolls: its tabs, search and filters, pinned under the header
     (top of the scroll area: the shell's, or a list pane's own). Bars in one scroll area stack:
     each pins under the ones before it (a page's tabs, then that tab's search). A hairline under
     the lowest pinned bar shows once rows pass under it. off: an ordinary block (tabs inside a bar
     that's pinned already). -->
<template>
	<div
		ref="el"
		:class="off ? '' : ['sticky z-20 border-b bg-surface-base transition-colors', line ? 'border-outline-gray-2' : 'border-transparent']"
		:style="off ? null : { top: `${top}px` }"
	>
		<slot />
	</div>
</template>

<script>
// scroll area -> its bars ({ el, top, stuck, line } refs)
const areas = new WeakMap();

function scrollParent(node) {
	for (let n = node?.parentElement; n; n = n.parentElement) {
		const y = getComputedStyle(n).overflowY;
		if (y === "auto" || y === "scroll") return n;
	}
	return null;
}

// each bar pins under the ones before it in the page; the lowest pinned one draws the line
function layout(scroller) {
	const bars = (areas.get(scroller) || []).filter((b) => b.el.value?.isConnected);
	bars.sort((a, b) => (a.el.value.compareDocumentPosition(b.el.value) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1));
	const edge = scroller.getBoundingClientRect().top;
	let top = 0;
	for (const b of bars) {
		b.top.value = top;
		b.stuck.value = scroller.scrollTop > 0 && b.el.value.getBoundingClientRect().top - edge - top < 1;
		top += b.el.value.offsetHeight;
	}
	const last = bars.findLast((b) => b.stuck.value);
	for (const b of bars) b.line.value = b === last;
}
</script>

<script setup>
import { onBeforeUnmount, onMounted, ref } from "vue";

const props = defineProps({ off: Boolean });
const el = ref(null);
const top = ref(0);
const stuck = ref(false);
const line = ref(false);
const me = { el, top, stuck, line };
let scroller = null;
let sizes = null;
const relayout = () => scroller && layout(scroller);

onMounted(() => {
	if (props.off) return;
	scroller = scrollParent(el.value);
	if (!scroller) return;
	if (!areas.has(scroller)) areas.set(scroller, []);
	areas.get(scroller).push(me);
	scroller.addEventListener("scroll", relayout, { passive: true });
	sizes = new ResizeObserver(relayout);
	sizes.observe(el.value);
	relayout();
});
onBeforeUnmount(() => {
	sizes?.disconnect();
	if (!scroller) return;
	scroller.removeEventListener("scroll", relayout);
	const list = areas.get(scroller) || [];
	if (list.includes(me)) list.splice(list.indexOf(me), 1);
	layout(scroller);
});
</script>
