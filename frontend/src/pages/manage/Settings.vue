<!-- /settings: opens the settings dialog (components/settings/RxSettings.vue) at the pharmacy's
     settings, over the page the person came from (Home when opened directly). ?open=<section>
     opens that section; ?tab=profile|password|preferences|pinned opens one of the person's own. -->
<template><div /></template>

<script setup>
import { useRoute, useRouter } from "vue-router";
import { openSettings } from "@/settingsDialog";

const route = useRoute();
const router = useRouter();
const tab = typeof route.query.tab === "string" ? route.query.tab : "pharmacy";
openSettings(tab, typeof route.query.open === "string" ? route.query.open : null);
router.replace(window.history.state?.back || "/");
</script>
