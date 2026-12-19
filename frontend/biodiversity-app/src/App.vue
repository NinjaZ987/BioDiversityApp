<script setup>
import { ref, onMounted } from 'vue';
import { api, getToken, setToken } from './services/api';
import MapView from './components/MapView.vue';
import TableView from './components/TableView.vue';
import ObservationForm from './components/ObservationForm.vue';

const loggedIn = ref(Boolean(getToken()));
const email = ref('');
const password = ref('');
const authError = ref('');

const projects = ref([]);
const selectedProjectId = ref(null);
const activeTab = ref('map'); // 'map' | 'table' | 'add'
const refreshKey = ref(0);

async function handleLogin() {
  authError.value = '';
  try {
    const res = await api.login(email.value, password.value);
    setToken(res.access_token);
    loggedIn.value = true;
    await loadProjects();
  } catch (err) {
    authError.value = err.message;
  }
}

function logout() {
  setToken(null);
  loggedIn.value = false;
  projects.value = [];
  selectedProjectId.value = null;
}

async function loadProjects() {
  projects.value = await api.listProjects();
  if (projects.value.length && !selectedProjectId.value) {
    selectedProjectId.value = projects.value[0].id;
  }
}

function onObservationSaved() {
  refreshKey.value++;
  activeTab.value = 'map';
}

onMounted(() => {
  if (loggedIn.value) loadProjects();
});
</script>

<template>
  <main class="container">
    <header class="topbar">
      <h2>Biodiversity Mapper</h2>
      <div v-if="loggedIn" class="controls">
        <select v-model="selectedProjectId">
          <option v-for="p in projects" :key="p.id" :value="p.id">{{ p.name }}</option>
        </select>
        <button @click="logout">Logout</button>
      </div>
    </header>

    <section v-if="!loggedIn" class="login-box">
      <h3>Sign In</h3>
      <p v-if="authError" class="error">{{ authError }}</p>
      <input v-model="email" type="email" placeholder="Email" />
      <input v-model="password" type="password" placeholder="Password" />
      <button @click="handleLogin">Login</button>
    </section>

    <section v-else-if="selectedProjectId">
      <nav class="tabs">
        <button :class="{ active: activeTab === 'map' }" @click="activeTab = 'map'">Map View</button>
        <button :class="{ active: activeTab === 'table' }" @click="activeTab = 'table'">Table View</button>
        <button :class="{ active: activeTab === 'add' }" @click="activeTab = 'add'">+ Add Observation</button>
      </nav>

      <MapView v-if="activeTab === 'map'" :project-id="selectedProjectId" :refresh-key="refreshKey" />
      <TableView v-if="activeTab === 'table'" :project-id="selectedProjectId" :refresh-key="refreshKey" />
      <ObservationForm v-if="activeTab === 'add'" :project-id="selectedProjectId" @saved="onObservationSaved" />
    </section>

    <p v-else>No projects found. Create one via the API or add a project modal.</p>
  </main>
</template>

<style scoped>
.container { max-width: 1100px; margin: 0 auto; padding: 16px; font-family: system-ui, sans-serif; }
.topbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.controls, .tabs { display: flex; gap: 8px; margin-bottom: 16px; }
.tabs button.active { background: #2c3e50; color: #fff; }
.login-box { display: flex; flex-direction: column; gap: 10px; max-width: 320px; }
.error { color: #c0392b; }
</style>
