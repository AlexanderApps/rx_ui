<template>
	<AppShell :title="heading" :subtitle="sub" back @back="router.push(`/f/${key}`)">
		<template #actions>
			<button
				v-if="f.s.def"
				class="flex items-center gap-1 rounded-4 px-2 py-1 text-sm text-ink-gray-6 hover:bg-surface-gray-2 hover:text-ink-gray-9"
				title="More options in the desk: taxes, discounts, attachments… (what's typed is saved as a draft first)"
				@click="f.toDesk()"
			>
				<span class="lucide-external-link size-4" />
				<span class="hidden sm:inline">Open in desk</span>
			</button>
		</template>

		<div v-if="f.s.loading && !f.s.def" class="text-sm text-ink-gray-5">Loading…</div>
		<ErrorNote v-if="f.s.error" :text="f.s.error" class="mb-3" />
		<a v-if="f.s.deskFallback" :href="f.s.deskFallback" class="mb-3 block text-sm text-ink-gray-6 underline">Open an empty form in the desk</a>

		<div v-if="view?.complex" class="mb-3 flex gap-2 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-7">
			<span class="lucide-info mt-0.5 size-4 shrink-0" />
			<span>This one can't be changed here: {{ view.complex }} <a :href="view.desk_url" class="font-medium underline">Open it in the desk</a>.</span>
		</div>

		<template v-if="f.s.def">
			<section class="rounded-6 border border-outline-gray-2 bg-surface-base p-4">
				<div v-if="f.editable.value" class="grid gap-3 sm:grid-cols-2">
					<template v-for="fld in fields" :key="fld.fieldname">
						<FieldInput
							v-if="shown(fld, f.s.values)"
							:field="fld"
							:model-value="f.s.values[fld.fieldname]"
							:display="f.s.labels[fld.fieldname]"
							:search="f.search"
							@update:model-value="(v, l) => f.set(fld.fieldname, v, l)"
						/>
					</template>
				</div>
				<div v-else class="grid gap-3 sm:grid-cols-2">
					<template v-for="fld in fields" :key="fld.fieldname">
						<FieldView :field="fld" :value="f.s.values[fld.fieldname]" :display="f.s.labels[fld.fieldname]" :currency="currency" />
					</template>
				</div>
			</section>

			<LinesEditor
				v-if="f.s.def.lines"
				class="mt-3"
				:lines="f.s.lines"
				:spec="f.s.def.lines"
				:editable="f.editable.value"
				:currency="currency"
				:search-items="f.searchItems"
				@add="f.addItem"
				@remove="f.removeLine"
			/>

			<div v-if="view && view.totals && !f.s.dirty" class="mt-3 rounded-6 border border-outline-gray-2 bg-surface-base px-4 py-3 text-sm">
				<div class="flex justify-between text-ink-gray-6"><span>Before tax</span><span class="tabular-nums">{{ money(view.totals.net_total, currency) }}</span></div>
				<div v-if="view.totals.taxes" class="flex justify-between text-ink-gray-6"><span>Taxes</span><span class="tabular-nums">{{ money(view.totals.taxes, currency) }}</span></div>
				<div class="mt-1 flex justify-between font-medium text-ink-gray-9"><span>Total</span><span class="tabular-nums">{{ money(view.totals.grand_total, currency) }}</span></div>
			</div>

			<div v-if="view && view.docstatus === 1" class="mt-4 flex flex-wrap gap-2">
				<a :href="view.print_url" target="_blank" rel="noopener"><Button variant="subtle" size="md" icon-left="lucide-printer">Print</Button></a>
				<a :href="view.pdf_url"><Button variant="subtle" size="md" icon-left="lucide-file-down">PDF</Button></a>
				<Button variant="ghost" size="md" @click="router.push(`/f/${key}/new`)">{{ f.s.def.new_label }}</Button>
			</div>
		</template>

		<template v-if="f.s.def && f.editable.value" #footer>
			<div class="flex items-center gap-3">
				<div class="min-w-0 flex-1 text-sm">
					<div v-if="f.s.def.lines?.rate" class="font-medium tabular-nums text-ink-gray-9">{{ money(f.total.value, currency) }} <span class="text-xs font-normal text-ink-gray-5">before tax</span></div>
					<div v-if="f.missing.value.length" class="truncate text-xs text-ink-red-7">Needs: {{ f.missing.value.join(", ") }}</div>
					<div v-else-if="view && !f.s.dirty" class="text-xs text-ink-gray-5">Saved as draft</div>
				</div>
				<Button variant="subtle" size="md" :disabled="!!f.missing.value.length || f.s.saving" @click="save(false)">Save draft</Button>
				<Button
					v-if="canSubmit"
					variant="solid"
					size="md"
					:loading="f.s.saving"
					:disabled="!!f.missing.value.length"
					@click="save(true)"
				>{{ f.s.def.submit_label }}</Button>
			</div>
		</template>
	</AppShell>
</template>

<script setup>
import { computed, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, toast } from "frappe-ui";
import AppShell from "@/components/AppShell.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import FieldInput from "@/components/form/FieldInput.vue";
import FieldView from "@/components/form/FieldView.vue";
import LinesEditor from "@/components/form/LinesEditor.vue";
import { bootNow } from "@/boot";
import { money } from "@/format";
import { shown, useForm } from "./useForm";

const route = useRoute();
const router = useRouter();
const key = route.params.key;
const f = useForm(key);
const view = computed(() => f.s.view);
const fields = computed(() => f.s.def?.fields || []);
const currency = computed(() => view.value?.totals?.currency || f.s.def?.context?.currency || bootNow()?.currency);
const canSubmit = computed(() => (view.value ? view.value.can_submit : f.s.def?.can_submit));
const heading = computed(() => (view.value ? view.value.title || view.value.name : f.s.def?.new_label || ""));
const sub = computed(() => {
	if (!f.s.def) return "";
	if (!view.value) return f.s.def.label;
	const st = view.value.docstatus === 0 ? "Draft" : view.value.docstatus === 2 ? "Cancelled" : view.value.status;
	return `${f.s.def.label} · ${view.value.name} · ${st}`;
});

watch(
	() => route.params.name,
	(name) => {
		if (route.params.key !== key) return;
		if (name === "new" || !name) f.load(null);
		else if (name !== f.s.name) f.load(decodeURIComponent(name));
	},
	{ immediate: true },
);

async function save(submit) {
	const was = f.s.name;
	const v = await f.save(submit);
	if (!v) return;
	toast.success(submit ? `${v.name} done` : `${v.name} saved`);
	if (!was) router.replace(`/f/${key}/${encodeURIComponent(v.name)}`);
}
</script>
