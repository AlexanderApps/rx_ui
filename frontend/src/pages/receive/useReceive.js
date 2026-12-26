// Receive purchase: the screen's state and rules, kept apart from the views.
// The server (rx_ui.api.receive) builds and checks the document; this only keeps what the
// person enters and says early what the server would refuse.
import { computed, reactive } from "vue";
import { api, errorText } from "@/api";
import { refreshDrafts } from "@/boot";

const M = "rx_ui.api.receive.";
let seq = 0;

function lineFrom(src, extra = {}) {
	return {
		key: ++seq,
		po_detail: src.po_detail || null,
		item_code: src.item_code,
		item_name: src.item_name,
		uom: src.uom,
		stock_uom: src.stock_uom,
		ordered: src.ordered ?? null,
		left: src.left ?? null,
		rate: Number(src.rate) || 0,
		has_batch_no: !!src.has_batch_no,
		has_expiry_date: !!src.has_expiry_date,
		create_new_batch: !!src.create_new_batch,
		qty: src.left ?? 1,
		batches: src.batches || [], // its batches not yet expired: picked to fill in number and expiry
		batch_no: "",
		expiry_date: "",
		batch_expiry: "", // the expiry the batch is recorded with (an existing batch)
		batch_note: "", // what the server said about the batch number
		batch_error: "",
		...extra,
	};
}

export function useReceive() {
	const s = reactive({
		ctx: null,
		loading: false,
		error: "",
		step: "supplier", // supplier -> order -> lines -> done
		supplier: null,
		orders: [],
		order: null, // {name, lines...}
		direct: false,
		warehouse: null,
		reference: "",
		lines: [],
		saving: false,
		result: null,
		draft: null, // a draft opened again ({name, doctype, supplier, invoice_import}): saved in place
	});

	async function run(fn) {
		s.error = "";
		s.loading = true;
		try {
			return await fn();
		} catch (e) {
			s.error = errorText(e);
			return null;
		} finally {
			s.loading = false;
		}
	}

	const load = () =>
		run(async () => {
			s.ctx = await api(M + "context");
			s.warehouse = s.ctx.default_warehouse;
		});

	const searchSuppliers = (txt) => api(M + "suppliers", { txt });

	const pickSupplier = (sup) =>
		run(async () => {
			if (s.draft && s.draft.supplier !== sup.name) s.draft = null; // another supplier: a new delivery
			s.supplier = sup;
			s.orders = await api(M + "orders", { supplier: sup.name });
			s.step = "order";
		});

	const pickOrder = (o) =>
		run(async () => {
			const got = await api(M + "order_lines", { purchase_order: o.name });
			s.order = got;
			s.direct = false;
			s.lines = got.lines.map((l) => lineFrom(l));
			if (got.set_warehouse) s.warehouse = got.set_warehouse;
			s.step = "lines";
		});

	// a draft delivery (Save draft, an invoice import's receipt, the Drafts list): its lines
	// back on the screen, to check and receive; saving changes that draft
	const openDraft = (name) =>
		run(async () => {
			const d = await api(M + "draft", { name });
			s.draft = { name: d.name, doctype: d.doctype, supplier: d.supplier, invoice_import: d.invoice_import };
			s.supplier = { name: d.supplier, supplier_name: d.supplier_name };
			s.order = d.order;
			s.direct = !d.order;
			s.warehouse = d.warehouse || s.warehouse;
			s.reference = d.reference || "";
			s.lines = d.lines.map((l) => lineFrom(l, { qty: l.qty, batch_no: l.batch_no, expiry_date: l.expiry_date, batch_expiry: l.expiry_date }));
			s.step = "lines";
		});

	function withoutOrder() {
		s.order = null;
		s.direct = true;
		s.lines = [];
		s.step = "lines";
	}

	const searchItems = (txt) => api(M + "items", { txt });

	function addItem(it) {
		const same = s.lines.find((l) => l.item_code === it.item_code && !l.batch_no);
		if (same) {
			same.qty = (Number(same.qty) || 0) + 1;
			return same;
		}
		const line = lineFrom(it, { qty: 1 });
		s.lines.push(line);
		return line;
	}

	// a second batch for the same order line: what's still left on it
	function split(line) {
		const used = s.lines.filter((l) => l.po_detail && l.po_detail === line.po_detail).reduce((a, l) => a + (Number(l.qty) || 0), 0);
		const rest = line.left != null ? Math.max(0, line.left - used) : 1;
		const copy = lineFrom(line, { qty: rest, left: line.left, ordered: line.ordered });
		s.lines.splice(s.lines.indexOf(line) + 1, 0, copy);
		return copy;
	}

	function remove(line) {
		s.lines.splice(s.lines.indexOf(line), 1);
	}

	async function checkBatch(line) {
		line.batch_note = "";
		line.batch_error = "";
		line.batch_expiry = "";
		const no = (line.batch_no || "").trim();
		line.batch_no = no;
		if (!no || !line.has_batch_no) return;
		try {
			const b = await api(M + "batch_info", { item_code: line.item_code, batch_no: no });
			if (!b.exists) {
				line.batch_note = "New batch";
			} else if (!b.same_item) {
				line.batch_error = "This batch number belongs to another item";
			} else {
				line.batch_note = "Batch already in stock";
				line.batch_expiry = b.expiry_date || "";
				if (b.expiry_date && !line.expiry_date) line.expiry_date = b.expiry_date;
			}
		} catch (e) {
			line.batch_error = errorText(e);
		}
	}

	// one of the item's batches picked: its number and expiry (the expiry can still be changed)
	function pickBatch(line, b) {
		line.batch_no = b.batch_no;
		line.expiry_date = b.expiry_date || "";
		line.batch_expiry = b.expiry_date || "";
		line.batch_error = "";
		line.batch_note = "Batch already in stock";
	}

	const today = new Date().toISOString().slice(0, 10);

	// what's wrong with a line (shown on it), or ""
	function problem(line) {
		const q = Number(line.qty) || 0;
		if (q < 0) return "Quantity can't be negative";
		if (q === 0) return "";
		if (line.has_batch_no && !line.create_new_batch && !line.batch_no) return "Enter the batch number";
		if (line.batch_error) return line.batch_error;
		if (line.has_batch_no && line.has_expiry_date && !line.expiry_date) return "Enter the expiry date";
		if (line.expiry_date && line.expiry_date <= today) return "This expiry date has passed";
		if (line.po_detail && line.left != null) {
			const total = s.lines.filter((l) => l.po_detail === line.po_detail).reduce((a, l) => a + (Number(l.qty) || 0), 0);
			if (total > line.left + 1e-9) return `Only ${line.left} left on the order`;
		}
		return "";
	}

	const receiving = computed(() => s.lines.filter((l) => (Number(l.qty) || 0) > 0));
	const problems = computed(() => s.lines.map(problem).filter(Boolean));
	const total = computed(() => receiving.value.reduce((a, l) => a + (Number(l.qty) || 0) * (Number(l.rate) || 0), 0));
	const ready = computed(() => receiving.value.length > 0 && !problems.value.length && !!(s.warehouse || s.order));

	async function save(submit) {
		if (!ready.value || s.saving) return null;
		s.saving = submit ? "submit" : "draft"; // which button spins
		s.error = "";
		try {
			s.result = await api(M + "receive", {
				data: {
					name: s.draft?.name || null,
					supplier: s.supplier?.name,
					purchase_order: s.order?.name || null,
					warehouse: s.warehouse,
					reference: s.reference || null,
					submit: submit ? 1 : 0,
					lines: receiving.value.map((l) => ({
						po_detail: l.po_detail,
						item_code: l.item_code,
						qty: Number(l.qty),
						uom: l.uom,
						rate: s.direct || s.draft ? Number(l.rate) || 0 : undefined, // a draft keeps its prices
						batch_no: l.batch_no || null,
						expiry_date: l.expiry_date || null,
					})),
				},
			});
			s.step = "done";
			if (!submit) refreshDrafts();
			return s.result;
		} catch (e) {
			s.error = errorText(e);
			return null;
		} finally {
			s.saving = false;
		}
	}

	function back() {
		s.error = "";
		if (s.step === "lines") s.step = s.supplier ? "order" : "supplier";
		else if (s.step === "order") s.step = "supplier";
	}

	function again() {
		Object.assign(s, { step: "supplier", supplier: null, orders: [], order: null, direct: false, reference: "", lines: [], result: null, error: "", draft: null });
		s.warehouse = s.ctx?.default_warehouse || null;
	}

	return { s, load, searchSuppliers, pickSupplier, pickOrder, openDraft, withoutOrder, searchItems, addItem, split, remove, checkBatch, pickBatch, problem, receiving, problems, total, ready, save, back, again };
}
