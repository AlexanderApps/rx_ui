<!-- A report's chart (frappe-ui/charts): bars, lines or a donut from the rows rx_ui.api.reports
     sends ({label, <series>…}); amounts short on the axis. Many bars lie on their side. -->
<template>
	<div class="rx-chart rounded-6 border border-outline-gray-1 bg-surface-base p-3 sm:p-4" :style="{ height: `${height}px` }">
		<DonutChart v-if="chart.type === 'donut'" :title="chart.label" :data="chart.rows" category="label" :value="chart.series[0]" :format="full" :max-slices="6" />
		<component
			:is="chart.type === 'line' ? LineChart : BarChart"
			v-else
			:title="chart.label"
			:data="chart.rows"
			x="label"
			:y="chart.series.length === 1 ? chart.series[0] : chart.series"
			:horizontal="sideways"
			:x-axis="{ type: 'category' }"
			:y-axis="{ format: short }"
			palette="categorical"
			:series-config="chart.series.length === 1 && sideways ? { [chart.series[0]]: { showDataLabels: true } } : undefined"
		/>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { BarChart, DonutChart, LineChart } from "frappe-ui/charts";
import { money } from "@/format";

const props = defineProps({ chart: { type: Object, required: true }, currency: { type: String, default: "" } });
const sideways = computed(() => props.chart.horizontal || (props.chart.type === "bar" && props.chart.series.length === 1 && props.chart.rows.length > 8));
const height = computed(() => (sideways.value ? Math.max(220, props.chart.rows.length * 30 + 90) : 300));
const full = (v) => (props.chart.money ? money(v, props.currency) : new Intl.NumberFormat().format(v));
const short = (v) => {
	try {
		return new Intl.NumberFormat(undefined, props.chart.money ? { style: "currency", currency: props.currency || "GHS", notation: "compact", maximumFractionDigits: 1 } : { notation: "compact", maximumFractionDigits: 1 }).format(v);
	} catch {
		return String(v);
	}
};
</script>
