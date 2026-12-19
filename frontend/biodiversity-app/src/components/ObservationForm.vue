<script setup>
import { ref, onMounted } from 'vue';
import { Camera, CameraResultType, CameraSource } from '@capacitor/camera';
import { Geolocation } from '@capacitor/geolocation';
import { api } from '../services/api';

const props = defineProps({
  projectId: { type: Number, required: true },
});
const emit = defineEmits(['saved']);

const form = ref({
  latitude: null,
  longitude: null,
  suggested_species: '',
  common_name: '',
  taxon_group: 'Flora',
  notes: '',
});

const gpsAccuracy = ref(null);
const gpsLoading = ref(false);
const photoPreview = ref(null);
const photoBlob = ref(null);
const submitting = ref(false);
const errorMsg = ref('');

async function captureGPS() {
  gpsLoading.value = true;
  errorMsg.value = '';
  try {
    const pos = await Geolocation.getCurrentPosition({
      enableHighAccuracy: true,
      timeout: 15000,
    });
    form.value.latitude = Number(pos.coords.latitude.toFixed(6));
    form.value.longitude = Number(pos.coords.longitude.toFixed(6));
    gpsAccuracy.value = Math.round(pos.coords.accuracy);
  } catch (err) {
    errorMsg.value = `GPS error: ${err.message}`;
  } finally {
    gpsLoading.value = false;
  }
}

async function takePhoto() {
  try {
    const image = await Camera.getPhoto({
      quality: 80,
      allowEditing: false,
      resultType: CameraResultType.Uri,
      source: CameraSource.Prompt,
    });
    photoPreview.value = image.webPath;
    const response = await fetch(image.webPath);
    photoBlob.value = await response.blob();
  } catch (err) {
    if (!err.message.includes('cancelled')) {
      errorMsg.value = `Camera error: ${err.message}`;
    }
  }
}

async function submitObservation() {
  if (form.value.latitude === null || form.value.longitude === null) {
    errorMsg.value = 'GPS coordinates are required.';
    return;
  }
  submitting.value = true;
  errorMsg.value = '';
  try {
    const created = await api.createObservation(props.projectId, {
      ...form.value,
      observed_at: new Date().toISOString().slice(0, 19),
    });

    if (photoBlob.value) {
      await api.uploadPhoto(props.projectId, created.id, photoBlob.value);
    }

    // Reset form
    form.value.suggested_species = '';
    form.value.common_name = '';
    form.value.notes = '';
    photoPreview.value = null;
    photoBlob.value = null;
    emit('saved');
  } catch (err) {
    errorMsg.value = err.message;
  } finally {
    submitting.value = false;
  }
}

onMounted(captureGPS);
</script>

<template>
  <form class="obs-form" @submit.prevent="submitObservation">
    <h3>New Observation</h3>
    <p v-if="errorMsg" class="error">{{ errorMsg }}</p>

    <div class="row">
      <button type="button" @click="captureGPS" :disabled="gpsLoading">
        {{ gpsLoading ? 'Acquiring GPS...' : 'Refresh GPS' }}
      </button>
      <span v-if="form.latitude !== null">
        {{ form.latitude }}, {{ form.longitude }} (±{{ gpsAccuracy }}m)
      </span>
    </div>

    <div class="row">
      <button type="button" @click="takePhoto">Capture / Select Photo</button>
      <img v-if="photoPreview" :src="photoPreview" class="preview" alt="Preview" />
    </div>

    <input v-model="form.suggested_species" placeholder="Suggested species (e.g., Ficus benghalensis)" />
    <input v-model="form.common_name" placeholder="Common name (e.g., Banyan)" />

    <select v-model="form.taxon_group">
      <option value="Flora">Flora</option>
      <option value="Avian">Avian</option>
      <option value="Mammal">Mammal</option>
      <option value="Reptile">Reptile</option>
      <option value="Insect">Insect</option>
      <option value="Other">Other</option>
    </select>

    <textarea v-model="form.notes" rows="3" placeholder="Habitat, weather, behavior notes..." />

    <button type="submit" :disabled="submitting">
      {{ submitting ? 'Uploading...' : 'Save Observation' }}
    </button>
  </form>
</template>

<style scoped>
.obs-form { display: flex; flex-direction: column; gap: 10px; max-width: 480px; }
.row { display: flex; align-items: center; gap: 12px; }
.preview { width: 80px; height: 80px; object-fit: cover; border-radius: 6px; }
.error { color: #c0392b; font-size: 0.9rem; }
</style>
