<!-- Scan or type: a hardware scanner types the code and presses Enter (→ "scan"); typing
     searches as you go (→ "search"); on phones whose browser reads barcodes
     (BarcodeDetector), the camera button scans with the camera. -->
<template>
	<div>
		<div class="flex h-11 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
			<span class="lucide-scan-barcode size-5 text-ink-gray-5" />
			<input
				ref="box"
				v-model="txt"
				class="min-w-0 flex-1 border-0 bg-transparent p-0 text-base shadow-none focus:outline-none focus:ring-0"
				:placeholder="placeholder"
				autocomplete="off"
				autocapitalize="off"
				enterkeyhint="search"
				:aria-label="placeholder"
				@keydown.enter.prevent="scan(txt)"
				@input="typed"
			/>
			<button v-if="txt" class="text-ink-gray-4 hover:text-ink-gray-7" aria-label="Clear" @click="clear">
				<span class="lucide-x size-4" />
			</button>
			<button v-if="camera" class="-mr-1 size-9 grid place-items-center rounded-4 text-ink-gray-6 hover:bg-surface-gray-2" aria-label="Scan with the camera" @click="openCamera">
				<span class="lucide-camera size-5" />
			</button>
		</div>
		<div v-if="watching" class="relative mt-2 overflow-hidden rounded-6" style="background: #000">
			<video ref="video" class="aspect-[4/3] w-full object-cover" playsinline muted />
			<div class="pointer-events-none absolute inset-x-8 top-1/2 h-0.5 -translate-y-1/2" style="background: rgba(239, 68, 68, 0.85)" />
			<button class="absolute right-2 top-2 rounded-full p-1.5" style="background: rgba(0, 0, 0, 0.6); color: #fff" aria-label="Stop the camera" @click="stopCamera">
				<span class="lucide-x size-4" />
			</button>
			<div v-if="camError" class="absolute inset-x-0 bottom-0 px-3 py-2 text-xs" style="background: rgba(0, 0, 0, 0.7); color: #fff">{{ camError }}</div>
		</div>
	</div>
</template>

<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from "vue";

const props = defineProps({ placeholder: { type: String, default: "Scan a barcode or type to search" }, autofocus: Boolean, delay: { type: Number, default: 300 } });
const emit = defineEmits(["scan", "search"]);
const txt = ref("");
const box = ref(null);
const video = ref(null);
const watching = ref(false);
const camError = ref("");
const camera = typeof window !== "undefined" && "BarcodeDetector" in window && !!navigator.mediaDevices?.getUserMedia;
let timer = null;
let stream = null;
let looping = false;

function typed() {
	clearTimeout(timer);
	timer = setTimeout(() => emit("search", txt.value.trim()), props.delay);
}

function scan(code) {
	clearTimeout(timer);
	const c = (code || "").trim();
	if (c) emit("scan", c);
}

function clear() {
	txt.value = "";
	emit("search", "");
	box.value?.focus();
}

/** After a scan has been dealt with: empty, ready for the next. */
function reset() {
	txt.value = "";
	box.value?.focus();
}
defineExpose({ reset, focus: () => box.value?.focus() });

async function openCamera() {
	camError.value = "";
	watching.value = true;
	await nextTick();
	try {
		stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
		video.value.srcObject = stream;
		await video.value.play();
		const detector = new window.BarcodeDetector();
		looping = true;
		const tick = async () => {
			if (!looping) return;
			try {
				const found = await detector.detect(video.value);
				if (found.length) {
					const code = found[0].rawValue;
					stopCamera();
					txt.value = code;
					return scan(code);
				}
			} catch {
				/* a frame that couldn't be read */
			}
			setTimeout(tick, 250);
		};
		tick();
	} catch (e) {
		camError.value = e?.name === "NotAllowedError" ? "The camera isn't allowed for this site." : "The camera couldn't start.";
	}
}

function stopCamera() {
	looping = false;
	stream?.getTracks().forEach((t) => t.stop());
	stream = null;
	watching.value = false;
}

onMounted(() => props.autofocus && box.value?.focus());
onBeforeUnmount(stopCamera);
</script>
