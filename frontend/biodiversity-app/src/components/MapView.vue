<script setup>
import { ref, onMounted, watch } from 'vue';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { api } from '../services/api';

const props = defineProps({
  projectId: { type: Number, required: true },
  refreshKey: { type: Number, default: 0 },
});

const mapEl = ref(null);
let map = null;
let geoLayer = null;

async function loadMarkers() {
  if (!map || !props.projectId) return;
  const geojson = await api.getObservationsGeoJSON(props.projectId);

  if (geoLayer) map.removeLayer(geoLayer);

  geoLayer = L.geoJSON(geojson, {
    onEachFeature: (feature, layer) => {
      const p = feature.properties;
      const img = p.thumbnail_url
        ? `<img src="${p.thumbnail_url}" style="width:140px;border-radius:4px;margin-bottom:6px;display:block;" />`
        : '';
      layer.bindPopup(`
        <div>
          ${img}
          <strong>${p.suggested_species || 'Unidentified'}</strong><br/>
          <span>${p.common_name || ''} (${p.taxon_group || 'N/A'})</span>
        </div>
      `);
    },
  }).addTo(map);

  if (geojson.features.length > 0) {
    map.fitBounds(geoLayer.getBounds(), { padding: [30, 30] });
  }
}

onMounted(() => {
  map = L.map(mapEl.value).setView([15.4909, 73.8278], 11);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap contributors',
  }).addTo(map);
  loadMarkers();
});

watch(() => [props.projectId, props.refreshKey], loadMarkers);
</script>

<template>
  <div ref="mapEl" class="map-container"></div>
</template>

<style scoped>
.map-container { width: 100%; height: 70vh; border-radius: 8px; }
</style>
