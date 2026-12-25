// A simple form's state, for any definition (rx_ui.forms): what the server says to draw,
// what the person typed, and the document once saved. The server builds and checks.
import { computed, reactive, watch } from "vue";
import { api, errorText } from "@/api";
import { refreshDrafts } from "@/boot";
import { saved } from "@/stores/forms";

const M = "rx_ui.api.forms.";
const defs = new Map(); // key -> definition (one fetch per screen per page load)
let seq = 0;

export async function definitionOf(key) {
	if (!defs.has(key)) defs.set(key, await api(M + "definition", { key }));
	return defs.get(key);
}

export function shown(field, values) {
	const s = field.show_if;
	if (!s) return true;
	const v = values[s.field];
	if (s.in) return s.in.includes(v);
	if (s.set != null) return !!v === !!s.set;
	return true;
}

const line = (l) => ({ key: ++seq, rate_locked: false, ...l });

// the Discounts switch (forms with discounts): only what this browser last chose, per form
const DISC = "rx_form_discounts";
function discountsPref(key) {
	try {
		return !!JSON.parse(localStorage.getItem(DISC) || "{}")[key];
	} catch {
		return false;
	}
}
function rememberDiscounts(key, on) {
	try {
		const all = JSON.parse(localStorage.getItem(DISC) || "{}");
		all[key] = on;
		localStorage.setItem(DISC, JSON.stringify(all));
	} catch {
		/* no storage: it's just not remembered */
	}
}

export function useForm(key) {
	const s = reactive({
		def: null,
		name: null,
		view: null, // the saved document (rx_ui.api.forms.get)
		values: {},
		labels: {}, // link field -> label of the chosen value
		lines: [],
		loading: false,
		saving: false,
		error: "",
		deskFallback: null,
		dirty: false,
		changing: false, // a submitted document's items being changed (view.can_update)
		failed: false, // the last load failed: the next ensure() loads again (its error mustn't stay)
		auto: [], // fields following the server's choice until the person picks (Field.auto: Taxes)
		preview: null, // the totals as saving would make them (rx_ui.api.forms.preview): taxes, discounts
		discounts: false, // the Discounts switch: off, the form stays simple (no discount boxes)
	});

	const editable = computed(() => !s.view || s.view.can_edit);
	// the lines take edits: a draft, or a submitted one whose items are being changed
	const linesEditable = computed(() => editable.value || s.changing);

	async function load(name) {
		s.loading = true;
		s.error = "";
		s.failed = false;
		try {
			s.def = await definitionOf(key);
			if (name) {
				show(await api(M + "get", { key, name }));
			} else {
				s.name = null;
				s.view = null;
				s.values = Object.fromEntries(s.def.fields.map((f) => [f.fieldname, f.default ?? (f.type === "check" ? 0 : null)]));
				if (s.def.money) Object.assign(s.values, { additional_discount_percentage: 0, discount_amount: 0 });
				s.labels = {};
				s.auto = s.def.fields.filter((f) => f.auto).map((f) => f.fieldname);
				s.preview = null;
				s.discounts = discountsPref(key);
				s.lines = [];
			}
			s.dirty = false;
		} catch (e) {
			s.error = errorText(e);
			s.failed = true;
		} finally {
			s.loading = false;
		}
	}

	// load only if this state isn't already the document asked for (it survives a
	// change of frame or pane, with what was typed)
	function ensure(name) {
		if (s.def && !s.failed && (name ? s.name === name : !s.name)) return Promise.resolve();
		return load(name);
	}

	function show(view) {
		s.changing = false;
		s.view = view;
		s.name = view.name;
		s.values = { ...view.values };
		s.labels = { ...(view.labels || {}) };
		s.auto = [];
		s.preview = null;
		s.lines = (view.lines || []).map(line);
		s.dirty = false;
		// a discount there is always shows; otherwise as this browser last chose
		s.discounts = hasDiscount() || discountsPref(key);
		// a draft with taxes and discounts: its totals as saved, then the preview (the discount limit)
		if (view.can_edit && s.def?.money) {
			s.preview = view.totals ? { totals: view.totals } : null;
			setTimeout(refreshPreview);
		}
	}

	// Duplicate (a document's ⋯): a new, unsaved one with its fields and lines; a date already
	// past starts at the field's default (or today), to be checked before saving
	async function copyFrom(name) {
		s.error = "";
		try {
			const v = await api(M + "get", { key, name });
			const today = new Date().toISOString().slice(0, 10);
			for (const fd of s.def.fields) {
				let val = v.values[fd.fieldname];
				if (val == null) continue;
				if (fd.type === "date" && String(val) < today) val = fd.default || today;
				s.values[fd.fieldname] = val;
			}
			// the item, quantity and price only: not what's received or billed, nor the documents it came from
			s.lines = (v.lines || []).map((l) =>
				line({ item_code: l.item_code, item_name: l.item_name, qty: l.qty, uom: l.uom, uoms: l.uoms, conversion_factor: l.conversion_factor, rate: l.rate, amount: l.amount, discount: l.discount || 0 }),
			);
			Object.assign(s.labels, v.labels || {});
			if (s.def.money) for (const k of ["taxes_and_charges", "additional_discount_percentage", "discount_amount"]) s.values[k] = v.values[k] ?? s.values[k];
			s.auto = s.auto.filter((k) => v.values[k] == null);
			if (hasDiscount()) s.discounts = true;
			s.dirty = true;
		} catch (e) {
			s.error = errorText(e);
		}
	}

	function set(fieldname, value, label) {
		s.values[fieldname] = value;
		s.auto = s.auto.filter((k) => k !== fieldname); // picked: it no longer follows the server
		if (label !== undefined) s.labels[fieldname] = label;
		s.dirty = true;
		// fields that depend on this one start again
		for (const f of s.def.fields) {
			if (f.show_if?.field === fieldname && !shown(f, s.values)) s.values[f.fieldname] = null;
		}
		const f = s.def.fields.find((x) => x.fieldname === fieldname);
		if (f?.fills_lines) fill(f, value);
		if (f?.reprices) reprice();
	}

	// the lines' prices again (a price list switched): rates the server doesn't have stay as typed
	async function reprice() {
		const codes = s.lines.map((l) => l.item_code);
		if (!codes.length) return;
		if (s.def.lines?.units) return repriceUnits(s.lines);
		try {
			const got = await api(M + "rates", { key, values: s.values, items: codes });
			for (const l of s.lines) if (!l.rate_locked && got[l.item_code] != null) l.rate = got[l.item_code];
		} catch (e) {
			s.error = errorText(e);
		}
	}

	// each line's price in its unit (lines in units: a Box at the list's Box price, else its stock price × the box)
	async function repriceUnits(which) {
		try {
			const got = await api(M + "unit_rates", { key, values: s.values, lines: which.map((l) => ({ item_code: l.item_code, uom: l.uom })) });
			which.forEach((l, i) => {
				const g = got[i];
				if (!g) return;
				l.conversion_factor = g.factor;
				if (!l.rate_locked && g.rate != null) l.rate = g.rate;
			});
		} catch (e) {
			s.error = errorText(e);
		}
	}

	// a line's unit changed: its price in that unit (the quantity stays as typed, in the new unit)
	async function setUnit(l, uom) {
		if (!uom || uom === l.uom) return;
		l.uom = uom;
		s.dirty = true;
		await repriceUnits([l]);
	}

	async function fill(field, value) {
		if (!value) return;
		try {
			const got = await api(M + "fill", { key, fieldname: field.fieldname, value, values: s.values });
			s.lines = got.map(line);
		} catch (e) {
			s.error = errorText(e);
		}
	}

	const search = (fieldname, txt) => api(M + "search", { key, fieldname, txt, values: s.values });
	const searchItems = (txt) => api(M + "items", { key, txt, values: s.values });

	function addItem(it) {
		const same = s.lines.find((l) => l.item_code === it.item_code && !l.name && !l.pr_detail && (!it.uom || l.uom === it.uom));
		if (same) same.qty = (Number(same.qty) || 0) + 1;
		else
			s.lines.push(
				line({ item_code: it.item_code, item_name: it.item_name, uom: it.uom, uoms: it.uoms, conversion_factor: it.conversion_factor, qty: 1, rate: it.rate ?? null, discount: 0 }),
			);
		s.dirty = true;
	}

	function removeLine(l) {
		s.lines.splice(s.lines.indexOf(l), 1);
		s.dirty = true;
	}

	function hasDiscount() {
		return !!(
			s.lines.some((l) => Number(l.discount) > 0) ||
			Number(s.values.additional_discount_percentage) > 0 ||
			Number(s.values.discount_amount) > 0
		);
	}

	// the Discounts switch: off clears the discounts typed, so nothing applies that isn't shown
	function setDiscounts(on) {
		s.discounts = !!on;
		rememberDiscounts(key, s.discounts);
		if (on || !hasDiscount()) return;
		for (const l of s.lines) if (!l.rate_locked) l.discount = 0;
		s.values.additional_discount_percentage = 0;
		s.values.discount_amount = 0;
		s.dirty = true;
	}

	// what the screen would refuse before asking the server
	const missing = computed(() => {
		if (!s.def) return [];
		const out = s.def.fields.filter((f) => f.required && shown(f, s.values) && (s.values[f.fieldname] == null || s.values[f.fieldname] === "")).map((f) => f.label);
		if (s.def.lines && !s.lines.some((l) => Number(l.qty) > 0)) out.push("items");
		return out;
	});

	// before tax, as typed (the preview has the real totals): a line's discount off its price
	const total = computed(() => s.lines.reduce((a, l) => a + (Number(l.qty) || 0) * (Number(l.rate) || 0) * (1 - (Number(l.discount) || 0) / 100), 0));

	// what's sent: a field still following the server goes as null (the server decides)
	const payload = () => ({
		values: s.auto.length ? { ...s.values, ...Object.fromEntries(s.auto.map((k) => [k, null])) } : s.values,
		lines: s.def.lines ? s.lines.filter((l) => Number(l.qty) > 0).map(({ key: _k, uoms: _u, ...l }) => l) : [],
		modified: s.view?.modified,
	});

	async function save(submit = false) {
		if (s.saving) return null;
		s.saving = submit ? "submit" : "draft"; // which button spins

		s.error = "";
		try {
			const was = s.name;
			const view = await api(M + "save", { key, data: payload(), name: s.name, submit: submit ? 1 : 0 });
			show(view);
			saved(key, was, view.name);
			refreshDrafts();
			return view;
		} catch (e) {
			s.error = errorText(e);
			return null;
		} finally {
			s.saving = false;
		}
	}

	// a submitted document's items (the desk's Update Items): change them, then save or put back
	function startChange() {
		if (s.view?.can_update) s.changing = true;
	}
	function cancelChange() {
		if (s.view) show(s.view);
	}
	async function saveChange() {
		if (s.saving) return null;
		s.saving = "update";
		s.error = "";
		try {
			const lines = s.lines.filter((l) => Number(l.qty) > 0).map(({ key: _k, ...l }) => l);
			const view = await api(M + "update_items", { key, name: s.name, lines, modified: s.view?.modified });
			show(view);
			refreshDrafts();
			return view;
		} catch (e) {
			s.error = errorText(e);
			return null;
		} finally {
			s.saving = false;
		}
	}

	// "Open in desk": what's typed is saved as a draft first, so nothing is lost
	async function toDesk() {
		s.error = "";
		try {
			const sendable = !s.view || s.view.can_edit;
			const r = await api(M + "to_desk", { key, name: s.name, data: sendable && (s.dirty || !s.name) ? payload() : null });
			window.location.href = r.url;
		} catch (e) {
			s.error = `${errorText(e)} Fix it here, or open an empty form in the desk.`;
			s.deskFallback = s.def?.desk_new_url;
		}
	}

	// the totals as saving would make them, while a draft is typed (forms with taxes and discounts)
	let pseq = 0;
	let ptimer = null;
	async function refreshPreview() {
		if (!s.def?.money || !(editable.value || !s.view)) return;
		const me = ++pseq;
		try {
			const got = await api(M + "preview", { key, data: payload(), name: s.name });
			if (me !== pseq) return;
			s.preview = got.totals ? got : null;
			// a field following the server shows what it chose (ERPNext's default taxes)
			for (const k of s.auto) {
				if (got.values && k in got.values) {
					s.values[k] = got.values[k];
					if (got.labels?.[k]) s.labels[k] = got.labels[k];
				}
			}
		} catch {
			if (me === pseq) s.preview = null;
		}
	}
	const previewKey = computed(() =>
		s.def?.money && editable.value
			? JSON.stringify([
					s.lines.map((l) => [l.item_code, Number(l.qty) || 0, l.rate, Number(l.discount) || 0, l.uom]),
					Object.fromEntries(Object.entries(s.values).filter(([k]) => !s.auto.includes(k))),
				])
			: null,
	);
	watch(previewKey, (v) => {
		clearTimeout(ptimer);
		if (v == null) return;
		ptimer = setTimeout(refreshPreview, 350);
	});

	return { s, setDiscounts, setUnit, editable, linesEditable, load, ensure, copyFrom, set, search, searchItems, addItem, removeLine, missing, total, save, toDesk, startChange, cancelChange, saveChange };
}
