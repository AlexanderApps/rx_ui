<!-- Desktop frame (768px and wider): the sidebar, a pinned page header, the page.
     Pages with panes that scroll on their own (list and document side by side)
     turn the page scroll off. -->
<template>
	<DesktopShell :scroll="!split">
		<template #sidebar><AppSidebar /></template>
		<RouterView :key="viewKey" />
	</DesktopShell>
</template>

<script setup>
import { computed } from "vue";
import { useRoute } from "vue-router";
import { DesktopShell } from "frappe-ui";
import AppSidebar from "@/components/AppSidebar.vue";
import { isWide } from "@/screen";

const route = useRoute();
const split = computed(() => !!route.meta.split && isWide.value);
// one view for a list and its documents: choosing another keeps the list as it was
const viewKey = computed(() => route.meta.view || route.params.key || route.name);
</script>
