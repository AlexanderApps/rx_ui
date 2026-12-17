// Each open form's state, kept outside the page: what was typed survives a change of
// frame (a tablet rotated across 768px), of pane, or a trip to another screen and back.
// Keyed "form:document" ("form:new" for a new one).
import { reactive } from "vue";
import { useForm } from "@/pages/forms/useForm";

const cache = new Map();
export const lists = reactive({ version: 0 }); // bumped on save: lists reload

const id = (key, name) => `${key}:${name || "new"}`;

export function formState(key, name) {
	const k = id(key, name);
	if (!cache.has(k)) cache.set(k, useForm(key));
	return cache.get(k);
}

export function peek(key, name) {
	return cache.get(id(key, name)) || null;
}

/** A new document got its name: its state moves to it, "new" starts empty next time. */
export function saved(key, was, name) {
	if (!was && name && cache.has(id(key, null))) {
		cache.set(id(key, name), cache.get(id(key, null)));
		cache.delete(id(key, null));
	}
	lists.version++;
}

export function forget(key, name) {
	cache.delete(id(key, name));
}

export function anyDirty() {
	return [...cache.values()].some((f) => f.s.dirty);
}
