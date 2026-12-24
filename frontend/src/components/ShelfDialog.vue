<!-- Where an item sits in one of the person's warehouses (rx_setup's shelf locations,
     through rx_ui.api.items): its main spot there, chosen from the warehouse's locations. -->
<template>
	<Dialog v-model:open="open" :title="`Shelf at ${label || ''}`" size="sm">
		<LinesSkeleton v-if="!d && !error" look="rows" :rows="4" :delay="200" />
		<template v-else-if="d">
			<div v-if="!d.locations.length" class="text-sm text-ink-gray-6">This warehouse has no shelf locations yet. Set them up in Stock → Shelves and areas.</div>
			<Choice v-else v-model="loc" :options="d.locations" placeholder="Choose the shelf" label="Shelf" :searchable="true" />
		</template>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!loc || loc === d?.current" @click="save">Save</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { ref, watch } from "vue";
import { Button, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ itemCode: String, warehouse: String, label: String });
const emit = defineEmits(["saved"]);
const d = ref(null);
const loc = ref(null);
const error = ref("");
const busy = ref(false);

watch(open, async (o) => {
	if (!o) return;
	d.value = null;
	error.value = "";
	try {
		d.value = await api("rx_ui.api.items.shelf_context", { item_code: props.itemCode, warehouse: props.warehouse });
		loc.value = d.value.current;
	} catch (e) {
		error.value = errorText(e);
	}
}, { immediate: true }); // mounted already open (the card mounts it when a warehouse is picked)

async function save() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.items.set_shelf", { item_code: props.itemCode, warehouse: props.warehouse, location: loc.value });
		toast.success(`Shelf ${r.shelf}`);
		open.value = false;
		emit("saved", r.shelf);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
