<template>
	<FrappeUIProvider>
		<MobileLayout v-if="isMobile" />
		<DesktopLayout v-else />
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
</script>
