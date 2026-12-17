<template>
	<FrappeUIProvider>
		<RouterView :key="$route.params.key || $route.name" />
	</FrappeUIProvider>
</template>

<script setup>
import { FrappeUIProvider } from "frappe-ui";
</script>
