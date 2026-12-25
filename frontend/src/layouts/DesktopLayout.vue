<!-- Desktop frame (768px and wider): the sidebar, a pinned page header, the page (drawn by
     App.vue and moved in here, so swapping frames keeps it). Pages with panes that scroll on
     their own (list and document side by side) turn the page scroll off. -->
<template>
	<DesktopShell :scroll="!split">
		<template #sidebar><AppSidebar /></template>
		<div :ref="pageSlot" class="contents" />
	</DesktopShell>
	<SearchDialog v-model:open="searchOpen" />
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted } from "vue";
import { useRoute } from "vue-router";
import { DesktopShell } from "frappe-ui";
import AppSidebar from "@/components/AppSidebar.vue";
import SearchDialog from "@/components/SearchDialog.vue";
import { searchOpen } from "@/search";
import { isWide } from "@/screen";
import { useComeBack } from "@/comeBack";
import { listKeys } from "@/listKeys";
import { followRoute, workspaceKeys } from "@/workspace";
import { fresh, pageSlot } from "@/pageView";

const route = useRoute();
followRoute(route);
const split = computed(() => !!route.meta.split && isWide.value);
// Ctrl K / ⌘K anywhere opens search (and closes it again)
// Alt+1…4 (⌃1…4 on a Mac) switch workspace
// "/" the page's search, ↓ / ↑ through a list's rows (listKeys)
function key(e) {
	if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === "k") {
		e.preventDefault();
		searchOpen.value = !searchOpen.value;
		return;
	}
	if (listKeys(e)) return;
	workspaceKeys(e);
}
onMounted(() => window.addEventListener("keydown", key));
onBeforeUnmount(() => window.removeEventListener("keydown", key));

// back after a while in another tab (the till, the desk): a list drawn afresh (comeBack)
useComeBack(route, () => fresh.value++);
</script>
