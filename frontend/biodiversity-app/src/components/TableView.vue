<script setup>
import { ref, onMounted, watch } from 'vue';
import { api } from '../services/api';

const props = defineProps({
  projectId: { type: Number, required: true },
  refreshKey: { type: Number, default: 0 },
});

const items = ref([]);
const search = ref('');
const loading = ref(false);

async function fetchTable() {
  if (!props.projectId) return;
  loading.value = true;
  try {
    const res = await api.listObservations(props.projectId, { search: search.value });
    items.value = res.items;
  } finally {
    loading.value = false;
  }
}

onMounted(fetchTable);
watch(() => [props.projectId, props.refreshKey], fetchTable);
</script>

<template>
  <div>
    <div class="toolbar">
      <input v-model="search" placeholder="Search species, common name, notes..." @keyup.enter="fetchTable" />
      <button @click="fetchTable">Search</button>
    </div>

    <p v-if="loading">Loading...</p>
    <table v-else class="obs-table">
      <thead>
        <tr>
          <th>Photo</th>
          <th>Species</th>
          <th>Common Name</th>
          <th>Taxon</th>
          <th>Coordinates</th>
          <th>Observer</th>
          <th>Observed At</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="obs in items" :key="obs.id">
          <td>
            <img
              v-if="obs.detail?.photos?.length"
              :src="obs.detail.photos[0].thumbnail_url"
              class="thumb"
              alt="Observation"
            />
          </td>
          <td><em>{{ obs.suggested_species || '—' }}</em></td>
          <td>{{ obs.common_name || '—' }}</td>
          <td>{{ obs.taxon_group || '—' }}</td>
          <td>{{ obs.latitude.toFixed(5) }}, {{ obs.longitude.toFixed(5) }}</td>
          <td>{{ obs.observer_name }}</td>
          <td>{{ obs.observed_at || obs.created_at }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.toolbar { display: flex; gap: 8px; margin-bottom: 12px; }
.obs-table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
.obs-table th, .obs-table td { border-bottom: 1px solid #ddd; padding: 8px; text-align: left; }
.thumb { width: 48px; height: 48px; object-fit: cover; border-radius: 4px; }
</style>
