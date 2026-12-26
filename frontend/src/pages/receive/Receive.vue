<template>
	<PageTop :menu="false" :desk="r.s.ctx?.doctype === 'Purchase Invoice' ? '/app/purchase-invoice?update_stock=1' : '/app/purchase-receipt'" :title="title" :subtitle="subtitle" back="/" :on-back="onBack">
		<template v-if="r.s.step === 'lines'" #actions><LinesFooter :r="r" compact /></template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<LinesSkeleton v-if="!r.s.ctx && r.s.loading" look="form" :rows="3" />
		<ErrorNote v-if="r.s.error" :text="r.s.error" class="mb-4" />
		<template v-if="r.s.ctx">
			<!-- desktop: a step back inside Receive, said plainly (the phone's back does this) -->
			<button v-if="!isMobile && (r.s.step === 'order' || r.s.step === 'lines')" class="mb-3 inline-flex items-center gap-1 text-sm text-ink-gray-6 hover:text-ink-gray-9" @click="r.back()">
				<span class="lucide-chevron-left size-4" />{{ r.s.step === "lines" && r.s.supplier ? "Choose another order" : "Choose another supplier" }}
			</button>
			<StepSupplier v-if="r.s.step === 'supplier'" :r="r" />
			<StepOrder v-else-if="r.s.step === 'order'" :r="r" />
			<StepLines v-else-if="r.s.step === 'lines'" :r="r" />
			<StepDone v-else-if="r.s.step === 'done'" :r="r" />
		</template>
	</div>
	<ActionBar v-if="r.s.step === 'lines'"><LinesFooter :r="r" /></ActionBar>
</template>

<script setup>
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import ActionBar from "@/components/ActionBar.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import { isMobile } from "@/screen";
import { receiveState } from "@/stores/receive";
import LinesFooter from "./LinesFooter.vue";
import StepDone from "./StepDone.vue";
import StepLines from "./StepLines.vue";
import StepOrder from "./StepOrder.vue";
import StepSupplier from "./StepSupplier.vue";

const r = receiveState(); // kept outside the page: survives a change of frame
const router = useRouter();
const route = useRoute();
// /receive?supplier=…&order=… (Purchase orders → Receive): straight to that order's lines,
// unless a delivery is already being received here (that work is kept)
onMounted(async () => {
	if (!r.s.ctx) await r.load();
	const { supplier, order, supplier_name, draft } = route.query;
	if (draft) {
		// a draft delivery (an invoice import's receipt, Drafts): its lines, to check and receive
		if (r.s.draft?.name !== draft) {
			r.again?.();
			await r.openDraft(String(draft));
		}
		router.replace({ query: {} });
	} else if (supplier && order) {
		if (r.s.step === "supplier" || r.s.step === "done" || r.s.order?.name === order) {
			if (r.s.step === "done") r.again?.();
			if (r.s.order?.name !== order) {
				await r.pickSupplier({ name: String(supplier), supplier_name: String(supplier_name || supplier) });
				await r.pickOrder({ name: String(order) });
			}
		}
		router.replace({ query: {} });
	} else if (supplier && (r.s.step === "supplier" || r.s.step === "done")) {
		// from a supplier's card: their open orders to pick from
		if (r.s.step === "done") r.again?.();
		await r.pickSupplier({ name: String(supplier), supplier_name: String(supplier_name || supplier) });
		router.replace({ query: {} });
	}
});

const STEPS = { supplier: 1, order: 2, lines: 3 };
const title = computed(() => (r.s.ctx?.doctype === "Purchase Invoice" ? "Receive purchase (invoice)" : "Receive purchase"));
const subtitle = computed(() => {
	const n = STEPS[r.s.step];
	const bits = [n ? `Step ${n} of 3` : "Done", r.s.supplier?.supplier_name, r.s.order?.name || (r.s.direct ? "No order" : null), r.s.draft ? `draft ${r.s.draft.name}` : null];
	return bits.filter(Boolean).join(" · ");
});

// the phone's back: a step back inside Receive first; at the first step (or done) it leaves
function onBack() {
	if (r.s.step === "supplier" || r.s.step === "done") return false;
	r.back();
}
</script>
