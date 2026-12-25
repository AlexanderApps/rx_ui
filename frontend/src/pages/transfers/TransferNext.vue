<!-- A transfer's Next step (rx_ui.api.transfers.next_step), like an order's: how far it is
     (Request or Draft → Picked → Sent → Out for delivery → Delivered → Received, only the steps
     that apply), the step to do (solid) and the others, and the documents made from it.
     kind: request | draft | transfer. Steps the page does itself are emitted: send, receive,
     refuse, recall, make-pick; sent (a pick list confirmed and sent: the result). -->
<template>
	<TransferSteps v-if="s" :status="{ state: s.state, theme: s.theme, steps: s.progress }" :title="s.finished ? 'Done' : 'Next step'" data-testid="transfer-next">
		<p v-if="s.note" class="mt-3 text-sm text-ink-gray-6">{{ s.note }}</p>
		<div v-if="s.actions.length" class="mt-3 flex flex-wrap gap-2">
			<Button
				v-for="(a, i) in s.actions"
				:key="a.key"
				:variant="i === 0 && !s.finished ? 'solid' : 'subtle'"
				:theme="['discard_pick', 'recall', 'refuse'].includes(a.key) ? 'red' : 'gray'"
				size="md"
				:icon-left="`lucide-${a.icon}`"
				:title="a.hint"
				:loading="busy === a.key"
				:disabled="!!busy || (disabled && LOCAL.includes(a.key))"
				@click="run(a)"
			>{{ a.label }}</Button>
		</div>
		<ul v-if="s.docs.length" class="mt-3 divide-y divide-outline-gray-1 border-t border-outline-gray-1 text-sm">
			<li v-for="d in s.docs" :key="d.name" class="flex items-center gap-3 py-2">
				<span class="w-20 shrink-0 text-ink-gray-5">{{ d.label }}</span>
				<RouterLink v-if="d.to" :to="d.to" class="min-w-0 flex-1 truncate font-medium text-ink-gray-8 hover:underline">{{ d.name }}</RouterLink>
				<a v-else :href="d.href" target="_blank" rel="noopener" class="min-w-0 flex-1 truncate font-medium text-ink-gray-8 hover:underline">{{ d.name }}</a>
				<Badge v-if="d.status" theme="gray" size="sm" :label="d.status" />
			</li>
		</ul>
	</TransferSteps>
	<div v-else-if="error" class="mb-3"><ErrorNote :text="error" /></div>

	<Dialog v-model:open="riding" title="Assign a rider" size="sm">
		<p class="mb-3 text-sm text-ink-gray-6">They take {{ name }}: it shows as out for delivery, then delivered when they hand it over.</p>
		<Choice v-model="courier" :options="couriers" label="Rider" height="9" placeholder="Choose a rider" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="subtle" size="md" @click="riding = false">Cancel</Button>
				<Button variant="solid" size="md" icon-left="lucide-bike" :disabled="!courier" :loading="busy === 'rider'" @click="assign">Assign</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Badge, Button, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";
import { refreshCounts } from "@/boot";
import { confirmAction } from "@/leave";
import TransferSteps from "./TransferSteps.vue";
import { transferNote } from "./prints.js";

const props = defineProps({
	kind: { type: String, required: true }, // request | draft | transfer
	name: { type: String, required: true },
	rider: Boolean, // the page's "a rider takes it", for a pick list confirmed and sent
	disabled: Boolean, // the page can't send now (lines to fix, saving)
	reload: { type: Number, default: 0 }, // bump to fetch again
});
const emit = defineEmits(["send", "receive", "refuse", "recall", "make-pick", "sent", "changed"]);
const router = useRouter();
const LOCAL = ["send", "make_pick"]; // steps that use the page's lines

const s = ref(null);
const error = ref("");
const busy = ref("");
async function load() {
	try {
		s.value = await api("rx_ui.api.transfers.next_step", { kind: props.kind, name: props.name });
		error.value = "";
	} catch (e) {
		error.value = errorText(e);
	}
}
watch(() => [props.kind, props.name, props.reload], load, { immediate: true });
defineExpose({ load });

const riding = ref(false);
const courier = ref(null);
const couriers = computed(() => s.value?.actions.find((a) => a.key === "rider")?.couriers || []);

async function run(a) {
	if (a.to) return router.push(a.to);
	if (a.href) return window.open(a.href, "_blank");
	if (a.key === "print_note") return window.open(transferNote(props.name), "_blank");
	if (a.key === "send") return emit("send");
	if (a.key === "make_pick") return emit("make-pick");
	if (["receive", "refuse", "recall"].includes(a.key)) return emit(a.key);
	if (a.key === "rider") {
		courier.value = couriers.value.length === 1 ? couriers.value[0].value : null;
		riding.value = true;
		return;
	}
	if (a.key === "discard_pick") {
		if (!(await confirmAction(`Discard ${a.pick_list}?`, "Nothing has moved. The lines can be changed and sent again from here.", "Discard"))) return;
		return step(a.key, async () => {
			await api("rx_ui.api.pick_lists.discard", { name: a.pick_list });
			toast.success(`${a.pick_list} discarded`);
			emit("changed");
		});
	}
	if (a.key === "send_picked") {
		if (!(await confirmAction("Confirm picked and send?", `Exactly what's recorded as picked on ${a.pick_list} is sent now, and the pick list closes.`, "Send", "gray"))) return;
		return step(
			a.key,
			async () => {
				const got = await api("rx_ui.api.transfers.send_picked", { pick_list: a.pick_list, rider: props.rider ? 1 : 0 });
				refreshCounts();
				emit("sent", got); // the page shows what was sent: no draft or request to reload
			},
			false,
		);
	}
}

async function step(key, fn, reload = true) {
	busy.value = key;
	try {
		await fn();
		if (reload) await load();
	} catch (e) {
		toast.error(errorText(e));
	} finally {
		busy.value = "";
	}
}

function assign() {
	step("rider", async () => {
		const got = await api("rx_ui.api.transfers.assign_rider", { name: props.name, courier: courier.value });
		riding.value = false;
		toast.success(got.sent ? `${got.delivery} is out for delivery` : `${got.delivery} is on a trip waiting to go out`);
		emit("changed");
	});
}
</script>
