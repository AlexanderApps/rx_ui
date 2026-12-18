<!-- Desktop frame (768px and wider): the sidebar, a pinned page header, the page.
     Pages with panes that scroll on their own (list and document side by side)
     turn the page scroll off. -->
<template>
	<DesktopShell :scroll="!split">
		<template #sidebar><AppSidebar /></template>
		<RouterView :key="viewKey" />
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

const route = useRoute();
const split = computed(() => !!route.meta.split && isWide.value);
// Ctrl K / ⌘K anywhere opens search (and closes it again)
function key(e) {
	if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === "k") {
		e.preventDefault();
		searchOpen.value = !searchOpen.value;
	}
}
onMounted(() => window.addEventListener("keydown", key));
onBeforeUnmount(() => window.removeEventListener("keydown", key));

// one view for a list and its documents: choosing another keeps the list as it was
const viewKey = computed(() => route.meta.view || route.params.key || route.name);
</script>
