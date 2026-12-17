<template>
	<AppShell :title="title" :subtitle="subtitle" :back="r.s.step !== 'done'" @back="onBack">
		<div v-if="!r.s.ctx && r.s.loading" class="text-sm text-ink-gray-5">Loading…</div>
		<ErrorNote v-if="r.s.error" :text="r.s.error" class="mb-4" />
		<template v-if="r.s.ctx">
			<StepSupplier v-if="r.s.step === 'supplier'" :r="r" />
			<StepOrder v-else-if="r.s.step === 'order'" :r="r" />
			<StepLines v-else-if="r.s.step === 'lines'" :r="r" />
			<StepDone v-else-if="r.s.step === 'done'" :r="r" />
		</template>
		<template v-if="r.s.step === 'lines'" #footer>
			<LinesFooter :r="r" />
		</template>
	</AppShell>
</template>

<script setup>
import { computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import AppShell from "@/components/AppShell.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import { useReceive } from "./useReceive";
import StepSupplier from "./StepSupplier.vue";
import StepOrder from "./StepOrder.vue";
import StepLines from "./StepLines.vue";
import LinesFooter from "./LinesFooter.vue";
import StepDone from "./StepDone.vue";

const r = useReceive();
const router = useRouter();
onMounted(r.load);

const title = computed(() => (r.s.ctx?.doctype === "Purchase Invoice" ? "Receive a delivery (invoice)" : "Receive a delivery"));
const subtitle = computed(() => {
	const bits = [r.s.supplier?.supplier_name, r.s.order?.name || (r.s.direct ? "No order" : null)].filter(Boolean);
	return bits.join(" · ");
});

function onBack() {
	if (r.s.step === "supplier") router.push("/");
	else r.back();
}
</script>
