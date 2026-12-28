<script setup lang="ts">
import { computed, ref, watch } from 'vue';

const props = defineProps<{ value: number | null; at: number; label: string }>();
const samples = ref<{ time: number; value: number }[]>([]);
watch(() => props.at, time => {
  const { value } = props;
  if (!time || value == null || !Number.isFinite(value)) {
    samples.value = [];
    return;
  }
  const previous = samples.value[samples.value.length - 1];
  // Do not connect readings across a suspended or hidden page.
  if (previous && (time <= previous.time || time - previous.time > 45000)) samples.value = [];
  samples.value = samples.value.filter(s => s.time > time - 1800000).slice(-360);
  samples.value.push({ time, value });
}, { immediate: true });

const graph = computed(() => {
  const data = samples.value;
  if (data.length < 3) return;
  const values = data.map(s => s.value);
  const low = Math.min(...values), high = Math.max(...values);
  const start = data[0].time, duration = data[data.length - 1].time - start;
  const middle = (low + high) / 2;
  return {
    range: low === high ? low + ' °C' : low + '–' + high + ' °C',
    points: data.map(s => {
      const x = 1 + ((s.time - start) / duration) * 98;
      const y = 14 - ((s.value - middle) / Math.max(high - low, 4)) * 24;
      return x.toFixed(1) + ',' + y.toFixed(1);
    }).join(' ')
  };
});
</script>

<template>
  <svg v-if="graph" class="trend" viewBox="0 0 100 28" role="img" :aria-label="label + ' · ' + graph.range">
    <title>{{ label }} · {{ graph.range }}</title>
    <polyline :points="graph.points" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" />
  </svg>
</template>

<style scoped>
.trend { width: clamp(48px, 12vw, 100px); max-height: 28px; align-self: center; flex-shrink: 1; }
</style>
