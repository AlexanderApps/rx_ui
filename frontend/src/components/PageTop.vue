<!-- A page's header, in whichever frame is showing: the desktop header (title, or
     breadcrumbs for a page under another; the page's actions on the right, then Chat) or
     the mobile one (back to the screen before, centred title, one small action: the page's,
     else Chat). On a phone every screen but the tab bar's (Home, To do, Drafts, Me: the
     route's meta.tab) has the back arrow; back=false leaves it out. The shells pin it above the page.
     Chat is Rx Home's: Raven, at the person's branch channel, in a new tab (boot.chat). -->
<template>
	<PageHeader v-if="!isMobile">
		<div class="min-w-0">
			<!-- a page under another: where it sits, each parent a link (no back arrow on
			     desktop: the sidebar and the browser's Back move around) -->
			<Breadcrumbs v-if="crumbs?.length" :items="[...crumbs.map((c) => ({ label: c.label, route: c.to })), { label: title || '' }]" />
			<div v-else class="truncate text-lg font-semibold text-ink-gray-9">{{ title }}</div>
			<div v-if="subtitle" class="truncate text-xs text-ink-gray-5" :class="crumbs?.length ? 'ps-0.5' : ''">{{ subtitle }}</div>
		</div>
		<div class="flex shrink-0 items-center gap-2">
			<a v-if="desk" :href="desk" :title="deskTitle"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
			<slot name="actions" />
			<Button v-if="chat" variant="ghost" size="md" icon="lucide-message-circle" label="Chat" title="Chat (opens in a new tab)" @click="openChat" />
		</div>
	</PageHeader>
	<PageHeaderMobile v-else :title="title">
		<template v-if="showBack" #prefix>
			<Button variant="ghost" size="md" icon="lucide-chevron-left" label="Back" @click="goBack" />
		</template>
		<template v-if="$slots.mobile" #suffix>
			<slot name="mobile" />
		</template>
		<!-- a page with header actions but no phone corner of its own: they go in a "More" menu
		     (with the desk), so nothing the desktop header offers is lost on a phone. A page whose
		     ActionBar already carries them passes :menu="false". -->
		<template v-else-if="hasMenu" #suffix>
			<div class="flex items-center">
				<Popover align="end">
					<template #trigger><Button variant="ghost" size="md" icon="lucide-ellipsis" label="More" /></template>
					<template #default="{ close }">
						<div class="rx-page-menu flex w-60 flex-col gap-0.5 p-1" @click="close()">
							<slot name="actions" />
							<a v-if="desk" :href="desk"><Button variant="ghost" size="md" icon-left="lucide-external-link">In the desk</Button></a>
						</div>
					</template>
				</Popover>
				<Button v-if="chat" variant="ghost" size="md" icon="lucide-message-circle" label="Chat" @click="openChat" />
			</div>
		</template>
		<!-- the corner is the page's own when it has an action; otherwise the desk, then Chat -->
		<template v-else-if="chat || desk" #suffix>
			<div class="flex items-center">
				<a v-if="desk" :href="desk"><Button variant="ghost" size="md" icon="lucide-external-link" label="In the desk" /></a>
				<Button v-if="chat" variant="ghost" size="md" icon="lucide-message-circle" label="Chat" @click="openChat" />
			</div>
		</template>
	</PageHeaderMobile>
</template>

<script setup>
import { computed, useSlots } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Breadcrumbs, Button, PageHeader, PageHeaderMobile, Popover } from "frappe-ui";
import { bootNow } from "@/boot";
import { isMobile } from "@/screen";

// crumbs: the pages this one sits under, [{label, to}] (desktop: breadcrumbs).
// back: where the phone's back goes when there's no earlier screen in rx_ui (a fresh link,
//   a reload); defaults to the last crumb, else Home.
// desk: where the same list or document is in the desk ("In the desk" beside the actions;
//   on a phone, in the corner when the page has no action of its own).
// onBack: a step back inside the page first (phone; e.g. Receive's steps). It returns
//   false when there's no step left, and the back goes on as usual.
const props = defineProps({
	title: String,
	subtitle: String,
	crumbs: Array,
	back: { type: [String, Object, Boolean], default: undefined }, // absent: shown off the tab bar; false: never
	onBack: Function,
	desk: { type: String, default: "" }, // the same thing in the desk: "In the desk" in the header
	deskTitle: { type: String, default: "Open in the desk" },
	menu: { type: Boolean, default: true }, // phone: the header actions in a "More" menu (false: the page's ActionBar has them)
});
const slots = useSlots();
const hasMenu = computed(() => props.menu && !!slots.actions);
const router = useRouter();
const route = useRoute();
// the tab bar's screens are where people start; every other one can go back
const showBack = computed(() => props.back !== false && (!!props.back || !!props.onBack || !!props.crumbs?.length || !route.meta?.tab));
const chat = computed(() => bootNow()?.chat);
const openChat = () => window.open(chat.value, "_blank", "noopener");

function goBack() {
	if (props.onBack && props.onBack() !== false) return;
	// the screen before, when it was one of ours (vue-router keeps it in history.state)
	if (window.history.state?.back) return router.back();
	const to = props.back && props.back !== true ? props.back : props.crumbs?.at(-1)?.to || "/";
	router.replace(to);
}
</script>

