<script setup lang="ts">
import { route, navigate } from './router'
import { toasts, dismiss } from './toast'
import HomePage from './pages/HomePage.vue'
import SettingsPage from './pages/SettingsPage.vue'
</script>

<template>
  <header class="topbar">
    <span class="brand">Downloader</span>
    <nav class="nav">
      <a href="#/" :class="{ active: route.page === 'home' }" @click.prevent="navigate('')">下载</a>
      <a href="#/settings" :class="{ active: route.page === 'settings' }" @click.prevent="navigate('settings')">设置</a>
    </nav>
  </header>

  <main class="container">
    <HomePage v-if="route.page === 'home'" />
    <SettingsPage v-else />
  </main>

  <div class="toasts">
    <div v-for="t in toasts" :key="t.id" class="toast" :data-kind="t.kind" @click="dismiss(t)">
      {{ t.text }}
    </div>
  </div>
</template>

<style scoped>
.topbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 10px 20px;
  background: var(--panel);
  border-bottom: 1px solid var(--border);
}

.brand {
  font-weight: 700;
}

.nav {
  display: flex;
  gap: 4px;
}

.nav a {
  padding: 6px 12px;
  border-radius: 8px;
  color: var(--muted);
}

.nav a.active {
  background: var(--accent-weak);
  color: var(--accent);
  font-weight: 600;
}

.container {
  max-width: 1060px;
  margin: 0 auto;
  padding: 20px;
}

.toasts {
  position: fixed;
  right: 16px;
  bottom: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  z-index: 100;
}

.toast {
  padding: 10px 14px;
  border-radius: 8px;
  max-width: 360px;
  cursor: pointer;
  background: var(--panel);
  border: 1px solid var(--border);
  box-shadow: 0 4px 16px rgb(0 0 0 / .15);
}

.toast[data-kind='success'] {
  border-color: var(--ok);
  color: var(--ok);
}

.toast[data-kind='error'] {
  border-color: var(--err);
  color: var(--err);
}
</style>
