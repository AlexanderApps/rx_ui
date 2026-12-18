<!-- A page's header, in whichever frame is showing: the desktop header (title, then the
     page's actions on the right, then Chat) or the mobile one (back, centred title, one
     small action: the page's, else Chat). The shells pin it above the page.
     Chat is Rx Home's: Raven, at the person's branch channel, in a new tab (boot.chat). -->
<template>
	<PageHeader v-if="!isMobile">
		<div class="flex min-w-0 items-center gap-1">
			<Button v-if="back" variant="ghost" size="md" icon="lucide-chevron-left" label="Back" @click="goBack" />
			<div class="min-w-0">
				<div class="truncate text-lg font-semibold text-ink-gray-9">{{ title }}</div>
				<div v-if="subtitle" class="truncate text-xs text-ink-gray-5">{{ subtitle }}</div>
			</div>
		</div>
		<div class="flex shrink-0 items-center gap-2">
			<slot name="actions" />
			<Button v-if="chat" variant="ghost" size="md" icon="lucide-message-circle" label="Chat" title="Chat (opens in a new tab)" @click="openChat" />
		</div>
	</PageHeader>
	<PageHeaderMobile v-else :title="title">
		<template v-if="back" #prefix>
			<Button variant="ghost" size="md" icon="lucide-chevron-left" label="Back" @click="goBack" />
		</template>
		<template v-if="$slots.mobile" #suffix>
			<slot name="mobile" />
		</template>
		<!-- the corner is the page's own when it has an action; otherwise Chat -->
		<template v-else-if="chat" #suffix>
			<Button variant="ghost" size="md" icon="lucide-message-circle" label="Chat" @click="openChat" />
		</template>
	</PageHeaderMobile>
</template>

<script setup>
import { computed } from "vue";
import { useRouter } from "vue-router";
import { Button, PageHeader, PageHeaderMobile } from "frappe-ui";
import { bootNow } from "@/boot";
import { isMobile } from "@/screen";

// back: a route, true (history), or with onBack a step back inside the page
const props = defineProps({ title: String, subtitle: String, back: [String, Object, Boolean], onBack: Function });
const router = useRouter();
const chat = computed(() => bootNow()?.chat);
const openChat = () => window.open(chat.value, "_blank", "noopener");

function goBack() {
	if (props.onBack) props.onBack();
	else if (props.back === true) router.back();
	else router.push(props.back);
}
</script>
