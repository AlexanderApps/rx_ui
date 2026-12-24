<!-- /pay-in (customers who owe) and /pay-out (suppliers who are owed), each with
     /<party> to record a payment. From 1280px wide: the list and the payment side by side.
     Receive payment links Cheques (kept out of the sidebar) with what's waiting there. -->
<template>
	<template v-if="split">
		<PageTop :desk="kind === 'in' ? '/app/payment-entry?payment_type=Receive' : '/app/payment-entry?payment_type=Pay'" :title="T.title" :subtitle="T.subtitle"><template v-if="kind === 'in'" #actions><ScreenLinks :keys="['cheques']" /></template></PageTop>
		<div class="flex min-h-0 flex-1">
			<div class="w-[360px] shrink-0 overflow-y-auto border-e border-outline-gray-1 bg-surface-base">
				<PartyList :kind="kind" :active="party" :refresh="seen" compact />
			</div>
			<div class="min-w-0 flex-1 overflow-y-auto">
				<PayParty v-if="party" :key="party" :kind="kind" :party="party" @paid="seen++" />
				<div v-else class="grid h-full place-items-center px-6 text-center text-sm text-ink-gray-5">
					<div>
						<span :class="T.icon" class="mx-auto mb-2 block size-6 text-ink-gray-4" />
						{{ T.empty }}
					</div>
				</div>
			</div>
		</div>
	</template>

	<template v-else-if="party">
		<PageTop :title="party" :crumbs="[{ label: T.title, to: `/${base}` }]" />
		<PayParty :key="party" :kind="kind" :party="party" />
	</template>

	<template v-else>
		<PageTop :desk="kind === 'in' ? '/app/payment-entry?payment_type=Receive' : '/app/payment-entry?payment_type=Pay'" :title="T.title" :subtitle="T.subtitle" back="/"><template v-if="kind === 'in'" #actions><ScreenLinks :keys="['cheques']" /></template></PageTop>
		<PartyList :kind="kind" />
	</template>
</template>

<script setup>
import { computed, ref } from "vue";
import { useRoute } from "vue-router";
import PageTop from "@/components/PageTop.vue";
import ScreenLinks from "@/components/ScreenLinks.vue";
import { isMobile, isWide } from "@/screen";
import PartyList from "./PartyList.vue";
import PayParty from "./PayParty.vue";

const props = defineProps({ kind: String });
const TEXT = {
	in: { title: "Receive payment", subtitle: "A customer pays what they owe", icon: "lucide-hand-coins", empty: "Choose who's paying." },
	out: { title: "Pay a supplier", subtitle: "Supplier invoices, oldest due first", icon: "lucide-banknote", empty: "Choose the supplier to pay." },
};
const T = computed(() => TEXT[props.kind]);
const base = computed(() => (props.kind === "in" ? "pay-in" : "pay-out"));
const route = useRoute();
const party = computed(() => (route.params.party ? decodeURIComponent(route.params.party) : null));
const split = computed(() => isWide.value && !isMobile.value);
const seen = ref(0);
</script>
