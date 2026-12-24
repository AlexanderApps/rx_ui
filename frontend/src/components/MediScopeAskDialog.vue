<!-- Ask on MediScope (rx_pharmily.ui_api.ask_mediscope): "does anyone have this?" to the other
     facilities on RxPharmily. From the RxPharmily page, an Asked for (Rx Ping) or a Customer
     Request (one of its waiting lines): what you're looking for, a note every facility you
     ask sees (filled in with the quantity), when it closes, every facility or your region, and
     a photo. Answers come back every hour, on RxPharmily → Asked by us. -->
<template>
	<Dialog v-model:open="open" title="Ask on MediScope" size="md">
		<LinesSkeleton v-if="!ctx && !error" look="form" :rows="4" :delay="200" />
		<div v-else-if="ctx" class="space-y-3">
			<div v-if="ctx.open.length" class="rounded-6 border border-outline-blue-2 bg-surface-blue-1 px-3 py-2 text-xs text-ink-blue-8">
				Already asked:
				<template v-for="(a, i) in ctx.open" :key="a.name">
					<RouterLink to="/rxpharmily?tab=asked" class="font-medium underline" @click="open = false">{{ a.code }}</RouterLink>
					({{ a.status === "Published" ? `${a.response_count} ${a.response_count === 1 ? "answer" : "answers"}` : a.status.toLowerCase() }}){{ i < ctx.open.length - 1 ? ", " : "." }}
				</template>
			</div>
			<label v-if="ctx.lines.length > 1" class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Line</span>
				<Choice v-model="line" :options="ctx.lines.map((l, i) => ({ value: i, label: l.product, description: l.qty ? `${qty(l.qty)} waiting` : '' }))" label="Which product" />
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Looking for <span class="text-ink-red-6">*</span></span>
				<input ref="first" v-model="v.product" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Name, strength and form, as another pharmacy would search for it" />
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
				<textarea v-model="v.comment" rows="2" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-1.5 text-sm" placeholder="Quantity, pack, how soon" />
				<span class="mt-1 block text-xs text-ink-gray-5">Every facility you ask sees it.</span>
			</label>
			<div class="grid gap-3 sm:grid-cols-2">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Answers by</span>
					<input v-model="v.deadline" type="datetime-local" :min="nowLocal" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
				</label>
				<div>
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Ask</span>
					<div class="grid grid-cols-2 gap-1 rounded-6 bg-surface-gray-2 p-1" role="radiogroup" aria-label="Who to ask">
						<button v-for="o in WHO" :key="o.v" type="button" role="radio" :aria-checked="v.visibility === o.v" class="rounded-4 py-1.5 text-sm" :class="v.visibility === o.v ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="v.visibility = o.v">{{ o.l }}</button>
					</div>
				</div>
			</div>
			<div>
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Photo (optional)</span>
				<div v-if="photo" class="flex items-center gap-3">
					<img :src="photo" alt="" class="size-16 rounded-4 border border-outline-gray-1 object-cover" />
					<Button variant="ghost" size="sm" icon-left="lucide-x" @click="photo = null">Remove</Button>
				</div>
				<label v-else class="flex h-9 cursor-pointer items-center gap-2 rounded-4 border border-dashed border-outline-gray-3 px-3 text-sm text-ink-gray-6 hover:bg-surface-gray-1">
					<span class="lucide-camera size-4" />A photo of the pack or prescription
					<input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" class="sr-only" @change="pickPhoto" />
				</label>
			</div>
		</div>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-radar" :loading="busy" :disabled="!ctx || !v.product.trim()" @click="send">Ask</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { nextTick, reactive, ref, watch } from "vue";
import { Button, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { qty } from "@/format";

const WHO = [
	{ v: "All", l: "Every facility" },
	{ v: "Region", l: "My region" },
];
const PHOTO_SIDE = 1600; // px: the photo is shrunk before it's sent

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ sourceDoctype: String, sourceName: String, product: String });
const emit = defineEmits(["asked"]);
const ctx = ref(null);
const error = ref("");
const busy = ref(false);
const line = ref(0);
const photo = ref(null);
const first = ref(null);
const v = reactive({ product: "", comment: "", deadline: "", visibility: "All", item: null, branch: null });
const local = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
const nowLocal = local(new Date());

function fromLine(i) {
	const l = ctx.value?.lines[i];
	if (!l) return;
	v.product = l.product || "";
	v.item = l.item || null;
	v.comment = l.qty ? `Quantity: ${qty(l.qty)}` : "";
}

watch(
	open,
	async (o) => {
		if (!o) return;
		ctx.value = null;
		error.value = "";
		photo.value = null;
		try {
			const d = await api("rx_pharmily.ui_api.ask_defaults", { source_doctype: props.sourceDoctype || null, source_name: props.sourceName || null });
			ctx.value = d;
			Object.assign(v, { product: props.product || "", comment: "", deadline: (d.deadline || "").replace(" ", "T").slice(0, 16), visibility: "All", item: null, branch: d.branch || null });
			line.value = 0;
			if (d.lines.length) fromLine(0);
			await nextTick();
			first.value?.focus();
		} catch (e) {
			error.value = errorText(e);
		}
	},
	{ immediate: true },
);
watch(line, fromLine);

function pickPhoto(e) {
	const f = e.target.files?.[0];
	e.target.value = "";
	if (!f) return;
	const img = new Image();
	const url = URL.createObjectURL(f);
	img.onload = () => {
		const k = Math.min(1, PHOTO_SIDE / Math.max(img.width, img.height));
		const c = document.createElement("canvas");
		c.width = Math.round(img.width * k);
		c.height = Math.round(img.height * k);
		c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
		photo.value = c.toDataURL("image/jpeg", 0.85);
		URL.revokeObjectURL(url);
	};
	img.onerror = () => {
		error.value = "That file isn't a photo we can read.";
		URL.revokeObjectURL(url);
	};
	img.src = url;
}

async function send() {
	busy.value = true;
	error.value = "";
	try {
		const name = await api("rx_pharmily.ui_api.ask_mediscope", {
			product: v.product,
			comment: v.comment,
			deadline: v.deadline ? `${v.deadline.replace("T", " ")}:00` : null,
			visibility: v.visibility,
			item: v.item,
			source_doctype: props.sourceDoctype || null,
			source_name: props.sourceName || null,
			branch: v.branch,
			image: photo.value,
		});
		toast.success("Asked on MediScope: answers come back on RxPharmily");
		open.value = false;
		emit("asked", name);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
