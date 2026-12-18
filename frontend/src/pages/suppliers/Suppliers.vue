<!-- /suppliers and /suppliers/<supplier>. From 1280px wide: the search list and the
     supplier's card side by side. Narrower: the list, or the card, as a page. -->
<template>
	<template v-if="split">
		<PageTop title="Suppliers" subtitle="What we owe, orders, deliveries and prices" />
		<div class="flex min-h-0 flex-1">
			<div class="w-[360px] shrink-0 overflow-y-auto border-e border-outline-gray-1 bg-surface-base">
				<SupplierList :active="name" compact />
			</div>
			<div class="min-w-0 flex-1 overflow-y-auto">
				<SupplierCard v-if="name" :key="name" :name="name" />
				<div v-else class="grid h-full place-items-center px-6 text-center text-sm text-ink-gray-5">
					<div>
						<span class="lucide-factory mx-auto mb-2 block size-6 text-ink-gray-4" />
						Find a supplier by name.
					</div>
				</div>
			</div>
		</div>
	</template>

	<template v-else-if="name">
		<PageTop :title="title" :crumbs="[{ label: 'Suppliers', to: '/suppliers' }]" />
		<SupplierCard :key="name" :name="name" @loaded="(c) => (title = c.supplier_name)" />
	</template>

	<template v-else>
		<PageTop title="Suppliers" subtitle="What we owe, orders, deliveries and prices" back="/" />
		<SupplierList />
	</template>
</template>

<script setup>
import { computed, ref } from "vue";
import { useRoute } from "vue-router";
import PageTop from "@/components/PageTop.vue";
import { isMobile, isWide } from "@/screen";
import SupplierCard from "./SupplierCard.vue";
import SupplierList from "./SupplierList.vue";

const route = useRoute();
const name = computed(() => (route.params.name ? decodeURIComponent(route.params.name) : null));
const split = computed(() => isWide.value && !isMobile.value);
const title = ref("Supplier");
</script>
