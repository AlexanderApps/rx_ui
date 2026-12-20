<!-- Ask why before an action that someone else will read about (decline a request, recall or
     refuse a transfer): calls method with {...args, reason} and emits done with the answer. -->
<template>
	<Dialog v-model:open="open" :title="title" size="sm">
		<p v-if="text" class="mb-3 text-sm text-ink-gray-6">{{ text }}</p>
		<label class="block">
			<span class="mb-1 block text-xs font-medium text-ink-gray-6">Why{{ required ? "" : " (optional)" }}</span>
			<textarea v-model="reason" rows="3" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm placeholder:text-ink-gray-4" :placeholder="placeholder" />
		</label>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" :theme="theme" :icon-left="icon" :loading="busy" :disabled="required && !reason.trim()" @click="go">{{ action }}</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { ref, watch } from "vue";
import { Button, Dialog } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({
	title: { type: String, required: true },
	text: { type: String, default: "" },
	action: { type: String, default: "Confirm" },
	icon: { type: String, default: undefined },
	theme: { type: String, default: "red" },
	placeholder: { type: String, default: "The other branch will see this" },
	required: { type: Boolean, default: true },
	method: { type: String, required: true },
	args: { type: Object, default: () => ({}) },
});
const emit = defineEmits(["done"]);
const reason = ref("");
const error = ref("");
const busy = ref(false);

watch(open, (o) => {
	if (o) {
		reason.value = "";
		error.value = "";
	}
});

async function go() {
	busy.value = true;
	error.value = "";
	try {
		const res = await api(props.method, { ...props.args, reason: reason.value.trim() });
		open.value = false;
		emit("done", res);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
