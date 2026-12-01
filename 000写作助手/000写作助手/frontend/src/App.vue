<script setup lang="ts">
import { useThemeStore } from '@/stores/theme'

// 挂载前应用持久化主题，避免与 index.html 的 html.dark 不一致
useThemeStore().apply()
</script>

<template>
  <router-view />
</template>
