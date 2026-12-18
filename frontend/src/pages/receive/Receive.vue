<template>
	<PageTop :title="title" :subtitle="subtitle" back="/" :on-back="onBack">
		<template v-if="r.s.step === 'lines'" #actions><LinesFooter :r="r" compact /></template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<RxLoader v-if="!r.s.ctx && r.s.loading" />
		<ErrorNote v-if="r.s.error" :text="r.s.error" class="mb-4" />
		<template v-if="r.s.ctx">
			<StepSupplier v-if="r.s.step === 'supplier'" :r="r" />
			<StepOrder v-else-if="r.s.step === 'order'" :r="r" />
			<StepLines v-else-if="r.s.step === 'lines'" :r="r" />
			<StepDone v-else-if="r.s.step === 'done'" :r="r" />
		</template>
	</div>
	<ActionBar v-if="r.s.step === 'lines'"><LinesFooter :r="r" /></ActionBar>
</template>

<script setup>
import RxLoader from "@/components/RxLoader.vue";
import { computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import ActionBar from "@/components/ActionBar.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import { receiveState } from "@/stores/receive";
import LinesFooter from "./LinesFooter.vue";
import StepDone from "./StepDone.vue";
import StepLines from "./StepLines.vue";
import StepOrder from "./StepOrder.vue";
import StepSupplier from "./StepSupplier.vue";

const r = receiveState(); // kept outside the page: survives a change of frame
const router = useRouter();
onMounted(() => {
	if (!r.s.ctx) r.load();
});

const STEPS = { supplier: 1, order: 2, lines: 3 };
const title = computed(() => (r.s.ctx?.doctype === "Purchase Invoice" ? "Receive a delivery (invoice)" : "Receive a delivery"));
const subtitle = computed(() => {
	const n = STEPS[r.s.step];
	const bits = [n ? `Step ${n} of 3` : "Done", r.s.supplier?.supplier_name, r.s.order?.name || (r.s.direct ? "No order" : null)];
	return bits.filter(Boolean).join(" · ");
});

function onBack() {
	if (r.s.step === "supplier" || r.s.step === "done") router.push("/");
	else r.back();
}
</script>
