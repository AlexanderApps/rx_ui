<!-- Put stock suggestions aside (rx_ui.api.advice.dismiss, Rx Stock's dismiss): why (its
     reasons), a note, and for how long they're not suggested again. -->
<template>
	<Dialog v-model:open="open" :title="`Dismiss ${count} ${count === 1 ? 'suggestion' : 'suggestions'}`" size="sm">
		<div class="space-y-3">
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Why</span>
				<Choice v-model="reason" :options="reasons" label="Why" placeholder="Pick a reason" />
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note{{ reason === "Other" ? " *" : "" }}</span>
				<input v-model="note" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional" />
			</label>
			<div>
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Don't suggest again for</span>
				<div class="flex flex-wrap gap-1.5">
					<button v-for="d in [7, 14, 30, 90]" :key="d" type="button" class="rounded-4 border px-2.5 py-1 text-sm" :class="days === d ? 'border-outline-gray-5 bg-surface-gray-2 text-ink-gray-9' : 'border-outline-gray-2 text-ink-gray-6'" @click="days = d">{{ d }} days</button>
				</div>
			</div>
		</div>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-bell-off" :loading="busy" :disabled="!reason || (reason === 'Other' && !note.trim())" @click="save">Dismiss</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Button, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ names: { type: Array, default: () => [] }, reasons: { type: Array, default: () => [] }, snoozeDays: { type: Number, default: 14 } });
const emit = defineEmits(["done"]);
const count = computed(() => props.names.length);
const reason = ref(null);
const note = ref("");
const days = ref(props.snoozeDays);
const error = ref("");
const busy = ref(false);

watch(open, (o) => {
	if (o) {
		reason.value = null;
		note.value = "";
		days.value = props.snoozeDays;
		error.value = "";
	}
});

async function save() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.advice.dismiss", { names: props.names, reason: reason.value, note: note.value, snooze_days: days.value });
		toast.success(`${r.dismissed} dismissed for ${days.value} days`);
		open.value = false;
		emit("done");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
