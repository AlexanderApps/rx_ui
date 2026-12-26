<!-- One document of a simple form: new, editable draft, or read only (submitted, or too
     complex for this screen). A submitted one whose items may still change (view.can_update,
     e.g. a placed purchase order) has Change items: its lines become editable, then Save
     changes (rx_ui.api.forms.update_items) or Cancel. In a pane beside the list (wide screens) it has its own
     toolbar; as a page it has the page header and, on phones, the bottom action bar. -->
<template>
	<PageTop v-if="mode === 'page'" :title="heading" :subtitle="sub" :crumbs="[def?.parent || { label: def?.label || 'List', to: `/f/${formKey}` }]">
		<template #actions>
			<DocActions v-if="!opening" :f="f" :can-submit="canSubmit" :busy="f.s.saving" @save="save" />
			<DocMenu v-if="!opening && view && !f.s.dirty" :doctype="view.doctype" :name="view.name" :actions="view.actions" :modified="view.modified" @done="acted" />
		</template>
		<template #mobile>
			<Button variant="ghost" size="md" icon="lucide-external-link" label="Open in desk" @click="f.toDesk()" />
			<DocMenu v-if="!opening && view && !f.s.dirty" size="md" :doctype="view.doctype" :name="view.name" :actions="view.actions" :modified="view.modified" @done="acted" />
		</template>
	</PageTop>

	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<div v-if="mode === 'pane'" class="mb-3 flex items-start justify-between gap-3">
			<div class="min-w-0">
				<div class="truncate text-base font-semibold text-ink-gray-9">{{ heading }}</div>
				<div class="mt-0.5 flex min-w-0 items-center gap-2 text-xs text-ink-gray-5">
					<span class="truncate">{{ view && !opening ? `${f.s.def?.label} · ${view.name}` : sub }}</span>
					<Badge v-if="view && !opening" size="sm" :theme="statusTheme(docState)" :label="docState" />
				</div>
			</div>
			<div v-if="!opening" class="flex shrink-0 items-center gap-2">
				<DocActions :f="f" :can-submit="canSubmit" :busy="f.s.saving" @save="save" />
				<DocMenu v-if="view && !f.s.dirty" :doctype="view.doctype" :name="view.name" :actions="view.actions" :modified="view.modified" @done="acted" />
			</div>
		</div>

		<DetailSkeleton v-if="opening" :heading="false" :fields="mode === 'pane' ? 6 : 8" :lines="4" />
		<ErrorNote v-if="f.s.error" :text="f.s.error" class="mb-3" />
		<a v-if="f.s.deskFallback" :href="f.s.deskFallback" class="mb-3 block text-sm text-ink-gray-6 underline">Open an empty form in the desk</a>

		<div
			v-if="view?.note && !opening"
			class="mb-3 flex gap-2 rounded-6 border px-3 py-2.5 text-sm"
			:class="view.note.tone === 'red' ? 'border-outline-red-2 bg-surface-red-1 text-ink-red-7' : 'border-outline-amber-2 bg-surface-amber-1 text-ink-amber-7'"
		>
			<span :class="view.note.tone === 'red' ? 'lucide-circle-x' : 'lucide-clock'" class="mt-0.5 size-4 shrink-0" />
			<span>{{ view.note.text }}</span>
		</div>
		<div v-if="view?.complex && !opening" class="mb-3 flex gap-2 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-7">
			<span class="lucide-info mt-0.5 size-4 shrink-0" />
			<span>This one can't be changed here: {{ view.complex }} <a :href="view.desk_url" class="font-medium underline">Open it in the desk</a>.</span>
		</div>

		<template v-if="f.s.def && !opening">
			<section class="rounded-6 border border-outline-gray-1 bg-surface-base p-4">
				<div v-if="f.editable.value" class="grid gap-3 @xl:grid-cols-2 @5xl:grid-cols-3">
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
				<div v-else class="grid gap-3 @xl:grid-cols-2 @5xl:grid-cols-3">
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
				:editable="f.linesEditable.value"
				:currency="currency"
				:search-items="f.searchItems"
				:changing="f.s.changing"
				:discounts="f.s.discounts"
				@add="f.addItem"
				@remove="f.removeLine"
				@unit="f.setUnit"
			/>

			<!-- taxes and discounts (rx_ui.forms.money): the order discount, then the totals as saved -->
			<MoneyPanel
				v-if="f.s.def.money && (f.editable.value || (view && view.totals)) && !f.s.changing"
				class="mt-3"
				:spec="f.s.def.money"
				:totals="f.editable.value ? f.s.preview?.totals : view.totals"
				:discount="f.editable.value ? f.s.preview?.discount : null"
				:values="f.s.values"
				:editable="f.editable.value"
				:currency="currency"
				:fallback="f.total.value"
				:discounts="f.s.discounts"
				@set="(k, v) => f.set(k, v)"
				@discounts="f.setDiscounts"
			/>

			<div v-if="f.editable.value && !(isMobile && mode === 'page') && (f.s.def.lines?.rate || f.missing.value.length)" class="mt-3 flex items-center justify-between rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm">
				<span v-if="f.missing.value.length" class="text-ink-red-7">Needs: {{ f.missing.value.join(", ") }}</span>
				<span v-else class="text-ink-gray-5">{{ view && !f.s.dirty ? "Saved as draft" : "Not saved yet" }}</span>
				<span v-if="f.s.def.lines?.rate && !f.s.def.money" class="font-medium tabular-nums text-ink-gray-9">{{ money(f.total.value, currency) }} <span class="text-xs font-normal text-ink-gray-5">before tax</span></span>
			</div>

			<!-- changing a placed order's items: the new total, then save or put back -->
			<div v-if="f.s.changing" class="mt-3 flex flex-wrap items-center gap-3 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-4 py-3 text-sm">
				<span class="min-w-0 flex-1 text-ink-amber-8">Changing the items of a placed order. Lines can't go below what's received.</span>
				<span v-if="f.s.def.lines?.rate" class="font-medium tabular-nums text-ink-gray-9">{{ money(f.total.value, currency) }} <span class="text-xs font-normal text-ink-gray-5">before tax</span></span>
				<Button variant="subtle" size="sm" :disabled="f.s.saving === 'update'" @click="f.cancelChange()">Cancel</Button>
				<Button variant="solid" size="sm" icon-left="lucide-check" :loading="f.s.saving === 'update'" :disabled="!f.s.lines.some((l) => Number(l.qty) > 0)" @click="saveChange">Save changes</Button>
			</div>

			<div v-if="view && view.totals && !f.s.dirty && !f.editable.value && !f.s.changing && !f.s.def.money" class="mt-3 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm">
				<div class="flex justify-between text-ink-gray-6"><span>Before tax</span><span class="tabular-nums">{{ money(view.totals.net_total, currency) }}</span></div>
				<div v-if="view.totals.taxes" class="flex justify-between text-ink-gray-6"><span>Taxes</span><span class="tabular-nums">{{ money(view.totals.taxes, currency) }}</span></div>
				<div class="mt-1 flex justify-between font-medium text-ink-gray-9"><span>Total</span><span class="tabular-nums">{{ money(view.totals.grand_total, currency) }}</span></div>
			</div>

			<NextSteps v-if="view?.steps && !f.s.dirty" :order="view.name" :steps="view.steps" :desk-url="view.desk_url" @updated="stepped" />

			<div v-if="view && view.docstatus === 1 && !f.s.changing" class="mt-4 flex flex-wrap gap-2">
				<Button v-if="view.can_update" variant="subtle" size="md" icon-left="lucide-pencil" @click="f.startChange()">Change items</Button>
				<a :href="view.print_url" target="_blank" rel="noopener"><Button variant="subtle" size="md" icon-left="lucide-printer">Print</Button></a>
				<a :href="view.pdf_url"><Button variant="subtle" size="md" icon-left="lucide-file-down">PDF</Button></a>
				<RouterLink :to="`/f/${formKey}/new`"><Button variant="ghost" size="md" icon-left="lucide-plus">{{ f.s.def.new_label }}</Button></RouterLink>
			</div>
		</template>
	</div>

	<ActionBar v-if="mode === 'page' && f.s.def && !opening && f.editable.value">
		<div class="flex items-center gap-3">
			<div class="min-w-0 flex-1 text-sm">
				<div v-if="f.s.def.lines?.rate" class="font-medium tabular-nums text-ink-gray-9">{{ money(f.s.preview?.totals?.grand_total ?? f.total.value, currency) }}</div>
				<div v-if="f.missing.value.length" class="truncate text-xs text-ink-red-7">Needs: {{ f.missing.value.join(", ") }}</div>
			</div>
			<Button variant="subtle" size="md" icon-left="lucide-save" :loading="f.s.saving === 'draft'" :disabled="!!f.missing.value.length || !!f.s.saving" @click="save(false)">Save draft</Button>
			<Button v-if="canSubmit" variant="solid" size="md" icon-left="lucide-check" :loading="f.s.saving === 'submit'" :disabled="!!f.missing.value.length || f.s.saving === 'draft'" @click="save(true)">{{ f.s.def.submit_label }}</Button>
		</div>
	</ActionBar>
</template>

<script setup>
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, toast } from "frappe-ui";
import { statusTheme } from "@/status";
import ActionBar from "@/components/ActionBar.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import FieldInput from "@/components/form/FieldInput.vue";
import FieldView from "@/components/form/FieldView.vue";
import LinesEditor from "@/components/form/LinesEditor.vue";
import MoneyPanel from "@/components/form/MoneyPanel.vue";
import { bootNow } from "@/boot";
import { money } from "@/format";
import { isMobile } from "@/screen";
import { formState, lists } from "@/stores/forms";
import DocMenu from "@/components/DocMenu.vue";
import DocActions from "./DocActions.vue";
import NextSteps from "./NextSteps.vue";
import { shown } from "./useForm";

const props = defineProps({ formKey: String, name: String, mode: { type: String, default: "page" } });
const router = useRouter();
const route = useRoute();
// one pane per document (the page keys it by name), so its state is picked up once;
// a state kept from earlier (another frame, another pane) isn't loaded again
const docName = props.name && props.name !== "new" ? decodeURIComponent(props.name) : null;
const f = formState(props.formKey, docName);
// the form or the document asked for not here yet: a skeleton, not an empty form or the last one
const opening = computed(() => f.s.loading && (!f.s.def || (!!docName && f.s.name !== docName)));
// /f/<form>/new?item=CODE (e.g. "Ask a branch for it" from Item lookup): that item added
onMounted(async () => {
	await f.ensure(docName);
	// /f/<form>/new?<field>=value&label=…: that field filled (e.g. New order from a supplier's card)
	if (!docName && f.s.def) {
		for (const fd of f.s.def.fields) {
			const v = route.query[fd.fieldname];
			// the address wins over a default (Ask a branch: a transfer, not a purchase); a select shows its option's label
			if (typeof v === "string" && v && (!f.s.values[fd.fieldname] || f.s.values[fd.fieldname] === fd.default)) {
				const opt = fd.type === "select" ? (fd.options || []).find((o) => (o?.value ?? o) === v) : null;
				f.set(fd.fieldname, v, opt?.label || (typeof route.query.label === "string" ? route.query.label : v));
			}
		}
	}
	// /f/<form>/new?copy=NAME (Duplicate): that document's fields and lines, unsaved
	if (!docName && f.s.def && typeof route.query.copy === "string" && route.query.copy) {
		await f.copyFrom(route.query.copy);
		toast.info(`A copy of ${route.query.copy}: check it, then save`);
	}
	const want = !docName && route.query.item;
	if (want && f.s.def?.lines && !f.s.lines.some((l) => l.item_code === want)) {
		const got = await f.searchItems(want);
		const hit = got.find((i) => i.item_code === want);
		if (hit) f.addItem(hit);
	}
});

const view = computed(() => f.s.view);
const fields = computed(() => f.s.def?.fields || []);
const currency = computed(() => view.value?.totals?.currency || f.s.def?.context?.currency || bootNow()?.currency);
const canSubmit = computed(() => (view.value ? view.value.can_submit : f.s.def?.can_submit));
const heading = computed(() => (opening.value ? docName || "" : view.value ? view.value.title || view.value.name : f.s.def?.new_label || ""));
const docState = computed(() => (view.value ? (view.value.docstatus === 0 ? view.value.state || "Draft" : view.value.docstatus === 2 ? "Cancelled" : view.value.status) : ""));
const sub = computed(() => {
	if (opening.value) return f.s.def?.label || "";
	if (!f.s.def) return "";
	if (!view.value) return f.s.def.label;
	const st = view.value.docstatus === 0 ? view.value.state || "Draft" : view.value.docstatus === 2 ? "Cancelled" : view.value.status;
	return `${f.s.def.label} · ${view.value.name} · ${st}`;
});

// a step was made (delivered, invoiced…): the order as it is now, and its list again
function stepped(v) {
	f.s.view = v;
	lists.version++;
}

// cancelled, closed, deleted, amended… (DocMenu): the list again, and the document as it is
// now, or its list (deleted), or the new draft (amended)
function acted(r) {
	lists.version++;
	if (r.deleted) return router.replace(f.s.def?.parent?.to || `/f/${props.formKey}`);
	if (r.open?.to) return router.push(r.open.to);
	if (r.open?.href) return (window.location.href = r.open.href);
	f.load(f.s.name);
}

async function saveChange() {
	const v = await f.saveChange();
	if (!v) return;
	toast.success(`${v.name} updated`);
	lists.version++;
}

async function save(submit) {
	const was = f.s.name;
	const v = await f.save(submit);
	if (!v) return;
	toast.success(submit ? `${v.name} done` : `${v.name} saved`);
	if (!was) router.replace(`/f/${props.formKey}/${encodeURIComponent(v.name)}`);
}
</script>
