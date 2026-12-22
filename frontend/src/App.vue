<template>
	<FrappeUIProvider>
		<MobileLayout v-if="isMobile" />
		<DesktopLayout v-else />
		<UpdateBanner :mobile="isMobile" />
		<CompatBanner />
	</FrappeUIProvider>
</template>

<script setup>
import { FrappeUIProvider } from "frappe-ui";
import DesktopLayout from "./layouts/DesktopLayout.vue";
import MobileLayout from "./layouts/MobileLayout.vue";
import UpdateBanner from "./components/UpdateBanner.vue";
import CompatBanner from "./components/CompatBanner.vue";
import { isMobile } from "./screen";
</script>
