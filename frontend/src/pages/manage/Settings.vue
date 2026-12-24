<!-- /settings: opens the settings dialog (components/settings/RxSettings.vue) at the pharmacy's
     settings, over the page the person came from (Home when opened directly). ?open=<section>
     opens that section; ?tab=profile|password|preferences|pinned opens one of the person's own. -->
<template><div /></template>

<script setup>
import { useRoute, useRouter } from "vue-router";
import { bootNow } from "@/boot";
import { openSettings } from "@/settingsDialog";

const route = useRoute();
const router = useRouter();
const mayPharmacy = (bootNow()?.actions || []).some((a) => a.key === "settings");
const asked = typeof route.query.tab === "string" ? route.query.tab : "pharmacy";
const tab = asked.startsWith("pharmacy") && !mayPharmacy ? "profile" : asked;
openSettings(tab, typeof route.query.open === "string" ? route.query.open : null);
router.replace(window.history.state?.back || "/");
</script>
