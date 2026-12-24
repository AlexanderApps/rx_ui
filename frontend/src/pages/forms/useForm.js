// A simple form's state, for any definition (rx_ui.forms): what the server says to draw,
// what the person typed, and the document once saved. The server builds and checks.
import { computed, reactive } from "vue";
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
		s.lines = (view.lines || []).map(line);
		s.dirty = false;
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
			s.lines = (v.lines || []).map((l) => line({ item_code: l.item_code, item_name: l.item_name, qty: l.qty, uom: l.uom, rate: l.rate, amount: l.amount }));
			s.dirty = true;
		} catch (e) {
			s.error = errorText(e);
		}
	}

	function set(fieldname, value, label) {
		s.values[fieldname] = value;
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
		try {
			const got = await api(M + "rates", { key, values: s.values, items: codes });
			for (const l of s.lines) if (!l.rate_locked && got[l.item_code] != null) l.rate = got[l.item_code];
		} catch (e) {
			s.error = errorText(e);
		}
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
		const same = s.lines.find((l) => l.item_code === it.item_code && !l.name && !l.pr_detail);
		if (same) same.qty = (Number(same.qty) || 0) + 1;
		else s.lines.push(line({ item_code: it.item_code, item_name: it.item_name, uom: it.uom, qty: 1, rate: it.rate ?? null }));
		s.dirty = true;
	}

	function removeLine(l) {
		s.lines.splice(s.lines.indexOf(l), 1);
		s.dirty = true;
	}

	// what the screen would refuse before asking the server
	const missing = computed(() => {
		if (!s.def) return [];
		const out = s.def.fields.filter((f) => f.required && shown(f, s.values) && (s.values[f.fieldname] == null || s.values[f.fieldname] === "")).map((f) => f.label);
		if (s.def.lines && !s.lines.some((l) => Number(l.qty) > 0)) out.push("items");
		return out;
	});

	const total = computed(() => s.lines.reduce((a, l) => a + (Number(l.qty) || 0) * (Number(l.rate) || 0), 0));

	const payload = () => ({
		values: s.values,
		lines: s.def.lines ? s.lines.filter((l) => Number(l.qty) > 0).map(({ key: _k, ...l }) => l) : [],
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

	return { s, editable, linesEditable, load, ensure, copyFrom, set, search, searchItems, addItem, removeLine, missing, total, save, toDesk, startChange, cancelChange, saveChange };
}
