<!-- RxPharm's loading spinner (rx_setup's window.rx_loader, as RxPharmily uses it): three
     thin arcs, bright to dim, each turning its own way over a soft glow, "LOADING…" beneath.
       <RxLoader />                  a page or panel that is still empty
       <RxLoader cover :show="x" />  over something already shown (blurs it), after a
                                     moment so a quick answer doesn't flash; the parent
                                     must be positioned (relative) -->
<template>
	<Transition name="rxl-fade">
		<div v-if="!cover || visible" :class="cover ? 'rxl-veil' : ''">
			<div class="rxl" :class="{ 'rxl-compact': compact }" role="status" aria-live="polite">
				<svg class="rxl-mark" viewBox="0 0 48 48" aria-hidden="true">
					<circle class="rxl-outer" cx="24" cy="24" r="21" pathLength="360" />
					<circle class="rxl-middle" cx="24" cy="24" r="16.5" pathLength="360" />
					<circle class="rxl-inner" cx="24" cy="24" r="12" pathLength="360" />
				</svg>
				<div class="rxl-text">{{ text }}</div>
			</div>
		</div>
	</Transition>
</template>

<script setup>
import { onBeforeUnmount, ref, watch } from "vue";

const props = defineProps({
	text: { type: String, default: "Loading…" },
	cover: Boolean,
	show: { type: Boolean, default: true },
	compact: Boolean, // less room above and below (inside a list or a card)
	delay: { type: Number, default: 200 },
});

// cover: appears only if the wait lasts longer than `delay`
const visible = ref(false);
let timer = null;
watch(
	() => props.show,
	(on) => {
		clearTimeout(timer);
		if (on) timer = setTimeout(() => (visible.value = true), props.delay);
		else visible.value = false;
	},
	{ immediate: true },
);
onBeforeUnmount(() => clearTimeout(timer));
</script>

<style>
.rxl {
	--rxl-fg: var(--ink-gray-9);
	--rxl-muted: var(--ink-gray-5);
	display: flex;
	flex-direction: column;
	align-items: center;
	justify-content: center;
	gap: 14px;
	padding: 56px 0;
}
.rxl.rxl-compact {
	padding: 24px 0;
}
.rxl-mark {
	width: 48px;
	height: 48px;
	overflow: visible;
	fill: none;
	stroke-linecap: round;
	border-radius: 50%;
	background: radial-gradient(circle, color-mix(in srgb, var(--rxl-fg) 7%, transparent) 0 55%, transparent 72%);
}
.rxl-mark circle {
	transform-origin: 24px 24px;
}
.rxl-outer {
	stroke: var(--rxl-fg);
	stroke-width: 2.2;
	stroke-dasharray: 235 125;
	animation: rxl-spin 1.2s linear infinite;
}
.rxl-middle {
	stroke: var(--rxl-fg);
	stroke-opacity: 0.55;
	stroke-width: 1.9;
	stroke-dasharray: 200 160;
	animation: rxl-spin 1.6s linear infinite reverse;
}
.rxl-inner {
	stroke: var(--rxl-fg);
	stroke-opacity: 0.38;
	stroke-width: 1.7;
	stroke-dasharray: 105 255;
	animation: rxl-spin 0.95s linear infinite;
}
.rxl-text {
	font-size: 11px;
	font-weight: 600;
	letter-spacing: 0.14em;
	text-transform: uppercase;
	color: var(--rxl-muted);
}
@keyframes rxl-spin {
	to {
		transform: rotate(360deg);
	}
}
@media (prefers-reduced-motion: reduce) {
	.rxl-mark circle {
		animation-duration: 3s;
	}
}
.rxl-veil {
	position: absolute;
	inset: 0;
	z-index: 5;
	display: flex;
	align-items: center;
	justify-content: center;
	background: color-mix(in srgb, var(--surface-base) 55%, transparent);
	backdrop-filter: blur(3px);
	-webkit-backdrop-filter: blur(3px);
	border-radius: inherit;
}
.rxl-veil .rxl {
	padding: 0;
}
.rxl-fade-enter-active,
.rxl-fade-leave-active {
	transition: opacity 0.18s ease;
}
.rxl-fade-enter-from,
.rxl-fade-leave-to {
	opacity: 0;
}
</style>
