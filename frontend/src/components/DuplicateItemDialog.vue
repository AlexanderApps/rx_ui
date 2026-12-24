<!-- Item lookup → Duplicate: a copy of the item as the desk's Duplicate makes it (its units,
     defaults, taxes, reorder levels, alternatives… not its barcodes), under a new code
     (rx_setup's item codes; a site that types codes gives one, CODE-2 offered), with the name
     and group given here (rx_ui.api.items.duplicate). Emits made with the new item's code. -->
<template>
	<Dialog v-model:open="open" :title="`Duplicate ${itemCode}`" size="md">
		<LinesSkeleton v-if="!ctx && !error" look="form" :rows="3" />
		<div v-else-if="ctx" class="space-y-3">
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name of the copy <span class="text-ink-red-6">*</span></span>
				<input ref="nameBox" v-model="name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" @keydown.enter.prevent="save" />
			</label>
			<div>
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Group</span>
				<Choice v-model="group" :options="ctx.groups.map((g) => ({ value: g, label: g }))" label="Group" :searchable="true" />
			</div>
			<label v-if="typed" class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Code <span class="text-ink-red-6">*</span></span>
				<input v-model="code" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm uppercase" />
			</label>
			<p v-else class="text-xs text-ink-gray-5">Its code: {{ next?.code ? `${next.code} (given when it's made)` : "the next free one" }}</p>
			<p class="text-xs text-ink-gray-5">Everything else is copied from {{ itemCode }} (units, defaults, taxes, alternatives…); its barcodes and prices aren't.</p>
		</div>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Not now</Button>
				<Button variant="solid" icon-left="lucide-copy" :loading="busy" :disabled="!ctx || !name.trim() || (typed && !code.trim())" @click="save">Duplicate</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, nextTick, ref, watch } from "vue";
import { Button, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";

const props = defineProps({ itemCode: String });
const open = defineModel("open", { type: Boolean, default: false });
const emit = defineEmits(["made"]);

const ctx = ref(null);
const name = ref("");
const group = ref(null);
const code = ref("");
const next = ref(null);
const busy = ref(false);
const error = ref("");
const nameBox = ref(null);
const typed = computed(() => next.value?.mode === "Typed");

watch(open, async (o) => {
	if (!o) return;
	ctx.value = null;
	error.value = "";
	try {
		const c = await api("rx_ui.api.items.duplicate_context", { item_code: props.itemCode });
		ctx.value = c;
		name.value = c.item_name;
		group.value = c.item_group;
		next.value = c.code;
		code.value = c.code?.mode === "Typed" ? c.code.code || "" : "";
		await nextTick();
		nameBox.value?.select();
	} catch (e) {
		error.value = errorText(e);
	}
});
// another group: the code it would get there
watch(group, async (g, was) => {
	if (!ctx.value || !was || g === was || typed.value) return;
	next.value = await api("rx_ui.api.items.next_code", { item_group: g }).catch(() => next.value);
});

async function save() {
	if (!ctx.value || !name.value.trim()) return;
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.items.duplicate", { item_code: props.itemCode, item_name: name.value, item_group: group.value, code: typed.value ? code.value : null });
		open.value = false;
		toast.success(`${r.item_code} made from ${props.itemCode}`);
		emit("made", r.item_code);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
