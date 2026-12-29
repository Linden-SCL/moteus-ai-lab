<script setup lang="ts">
const paths = {
  lab: 'M3 4h18v13H3z M8 21h8 M12 17v4 M6 11h3l2-4 3 7 2-4h2',
  history: 'M3 10a9 9 0 1 1 2 8 M3 4v6h6 M12 7v5l4 2',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 4 2.8q-1 .4-1 2.2 M12 17v.2',
  export: 'M12 3v12 M7 10l5 5 5-5 M4 15v5h16v-5',
  tune: 'M10 4l1.6 5.4L17 11l-5.4 1.6L10 18l-1.6-5.4L3 11l5.4-1.6z M19 2v5 M16.5 4.5h5 M18 15v6 M15 18h6',
  play: 'M6 4l13 8-13 8z',
  settings: 'M4 7h6m4 0h6M4 17h10m4 0h2 M14 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M18 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  reset: 'M3 4v6h6M3.5 10A9 9 0 1 1 5 18',
  expand: 'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5',
  close: 'M5 5l14 14M19 5L5 19',
  scope: 'M2 12h5l3-8 5 16 3-8h4',
  peak: 'M2 18c4 0 5-14 9-14s4 11 11 8M2 12h3m4 0h3',
  rise: 'M3 20h18M4 17Q10 17 12 9T21 3M15 3h6v6',
  clock: 'M21 13a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9 2h6M12 13l4-4',
  target: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M12 12h.1',
  compare: 'M3 7h17l-4-4M21 17H4l4 4',
  arrow: 'M4 12h16m-6-6 6 6-6 6',
  plus: 'M5 12h14M12 5v14',
  check: 'M4 12l5 5L20 6',
}
defineProps<{name: keyof typeof paths}>()
</script>
<template>
  <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor"
    stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path :d="paths[name]" /></svg>
</template>
