<!-- Mobile frame (under 768px): a pinned header, the page, and the tab bar on the
     top-level pages (Home, Drafts, Me). Lists and documents hide the tab bar. -->
<template>
	<MobileShell>
		<RouterView :key="viewKey" />
		<template #nav>
			<MobileNav v-if="route.meta.tab">
				<MobileNavItem label="Home" :icon="ICONS.house" :route="{ name: 'home' }" />
				<MobileNavItem v-if="canScan" label="Scan" :icon="ICONS.scan" :route="{ name: 'lookup' }" />
				<MobileNavItem :label="draftsLabel" :icon="ICONS.drafts" :route="{ name: 'drafts' }" />
				<MobileNavItem label="Me" :icon="ICONS.user" :route="{ name: 'me' }" />
			</MobileNav>
		</template>
	</MobileShell>
</template>

<script setup>
import { computed } from "vue";
import { useRoute } from "vue-router";
import { MobileNav, MobileNavItem, MobileShell } from "frappe-ui";
import { bootNow } from "@/boot";
import { ICONS } from "@/icons";

const route = useRoute();
const viewKey = computed(() => route.params.key || route.name);
const canScan = computed(() => (bootNow()?.actions || []).some((a) => a.key === "lookup"));
const draftsLabel = computed(() => (bootNow()?.drafts ? `Drafts (${bootNow().drafts})` : "Drafts"));
</script>
