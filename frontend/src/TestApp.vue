<template>
  <div id="test-app">
    <h1>Test: {{ msg }}</h1>
    <button @click="count++">Count: {{ count }}</button>
    <p>Router installed: {{ hasRouter }}</p>
  </div>
</template>

<script setup lang="ts">
import { ref, inject } from 'vue'

const msg = ref('Hello Vue!')
const count = ref(0)
const hasRouter = ref(!!inject('router', null))
</script>
