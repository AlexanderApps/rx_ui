<!-- /f/<form> and /f/<form>/<document>. From 1280px wide: the list and the document side
     by side, each scrolling on its own. Narrower: the list, or the document, as a page. -->
<template>
	<template v-if="split">
		<PageTop :title="def?.label" :subtitle="def?.description" :crumbs="def?.parent ? [def.parent] : undefined">
			<template #actions>
				<RouterLink v-if="def" :to="`/f/${formKey}/new`"><Button variant="solid" size="sm" icon-left="lucide-plus">{{ def.new_label }}</Button></RouterLink>
			</template>
		</PageTop>
		<div class="flex min-h-0 flex-1">
			<div class="flex w-[360px] shrink-0 flex-col overflow-hidden border-e border-outline-gray-1 bg-surface-base">
				<ListPane :form-key="formKey" :active="name" compact />
			</div>
			<div class="min-w-0 flex-1 overflow-y-auto">
				<DetailPane v-if="name" :key="name" :form-key="formKey" :name="name" mode="pane" />
				<div v-else class="grid h-full place-items-center px-6 text-center text-sm text-ink-gray-5">
					<div>
						<span class="lucide-mouse-pointer-click mx-auto mb-2 block size-6 text-ink-gray-4" />
						Choose one on the left, or start a new one.
					</div>
				</div>
			</div>
		</div>
	</template>

	<DetailPane v-else-if="name" :key="name" :form-key="formKey" :name="name" mode="page" />

	<template v-else>
		<PageTop :title="def?.label" :subtitle="def?.description" :crumbs="def?.parent ? [def.parent] : undefined" back="/">
			<template #actions>
				<RouterLink v-if="def" :to="`/f/${formKey}/new`"><Button variant="solid" size="sm" icon-left="lucide-plus">{{ def.new_label }}</Button></RouterLink>
			</template>
			<template #mobile>
				<RouterLink v-if="def" :to="`/f/${formKey}/new`"><Button variant="ghost" size="md" icon="lucide-plus" :label="def.new_label" /></RouterLink>
			</template>
		</PageTop>
		<ListPane :form-key="formKey" />
	</template>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { Button } from "frappe-ui";
import PageTop from "@/components/PageTop.vue";
import { isMobile, isWide } from "@/screen";
import DetailPane from "./DetailPane.vue";
import ListPane from "./ListPane.vue";
import { definitionOf } from "./useForm";

const route = useRoute();
const formKey = route.params.key;
const name = computed(() => route.params.name || null);
const split = computed(() => isWide.value && !isMobile.value);
const def = ref(null);
onMounted(async () => (def.value = await definitionOf(formKey)));
</script>
