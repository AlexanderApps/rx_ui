<template>
	<FrappeUIProvider>
		<MobileLayout v-if="isMobile" />
		<DesktopLayout v-else />
		<!-- the page: one, moved into the frame showing (a frame swap keeps it, and what's typed) -->
		<Teleport v-if="pageTarget" :to="pageTarget">
			<RouterView :key="`${viewKey}:${fresh}`" />
		</Teleport>
		<UpdateBanner :mobile="isMobile" />
		<CompatBanner />
		<RxSettings v-if="settings.loaded" />
	</FrappeUIProvider>
</template>

<script setup>
import { FrappeUIProvider } from "frappe-ui";
import DesktopLayout from "./layouts/DesktopLayout.vue";
import MobileLayout from "./layouts/MobileLayout.vue";
import UpdateBanner from "./components/UpdateBanner.vue";
import CompatBanner from "./components/CompatBanner.vue";
import { defineAsyncComponent } from "vue";
import { settings } from "./settingsDialog";

// loaded the first time it opens: the main bundle stays small
const RxSettings = defineAsyncComponent(() => import("./components/settings/RxSettings.vue"));
import { isMobile } from "./screen";
import { computed } from "vue";
import { useRoute } from "vue-router";
import { fresh, pageTarget } from "./pageView";

const route = useRoute();
// one view for a list and its documents (route.meta.view): choosing another keeps the list as it was
const viewKey = computed(() => route.meta.view || route.params.key || route.name);
</script>
