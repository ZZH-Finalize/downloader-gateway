<template>
  <el-container class="app-container">
    <el-header class="app-header">
      <div class="logo">Downloader Gateway</div>
      <el-menu
        mode="horizontal"
        :default-active="activeMenu"
        router
        class="app-menu"
        background-color="transparent"
        text-color="#303133"
        active-text-color="#409eff"
      >
        <el-menu-item index="/">主页</el-menu-item>
        <el-menu-item index="/settings">设置</el-menu-item>
      </el-menu>
    </el-header>
    <el-main class="app-main">
      <router-view />
    </el-main>
  </el-container>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const activeMenu = computed(() => route.path)
</script>

<style scoped>
.app-container {
  min-height: 100vh;
}

.app-header {
  display: flex;
  align-items: center;
  background-color: #ffffff;
  border-bottom: 1px solid #e4e7ed;
  padding: 0 24px;
}

.logo {
  font-size: 18px;
  font-weight: 600;
  margin-right: 40px;
  white-space: nowrap;
}

.app-menu {
  flex: 1;
  border-bottom: none;
}

.app-main {
  padding: 24px;
  max-width: 1200px;
  width: 100%;
  margin: 0 auto;
}
</style>
