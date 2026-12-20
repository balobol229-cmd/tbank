<script setup lang="ts">
import { ref } from 'vue'

defineProps<{
  src: string
  filename: string
  title: string
  command: string
  details: string
  accent?: boolean
}>()

const hasError = ref(false)
</script>

<template>
  <div class="bot-slot-wrap">
    <div class="bot-slot-frame t-shot-frame" :class="{ 'bot-slot-frame--accent': accent }">
      <img
        v-if="!hasError"
        :src="src"
        :alt="title"
        class="t-shot-img"
        @error="hasError = true"
      />
      <div v-else class="bot-slot-placeholder">
        <div class="bot-slot-pill">{{ command }}</div>
        <div class="bot-slot-title">{{ title }}</div>
        <div class="bot-slot-details">{{ details }}</div>
        <div class="bot-slot-file">public/assets/bot/{{ filename }}</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bot-slot-wrap {
  width: 100%;
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.bot-slot-frame {
  width: 100%;
  height: 100%;
  min-height: 0;
  background: #232428;
  border: 1.5px solid rgba(255, 255, 255, 0.24);
  border-radius: 0 !important;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}

.bot-slot-frame--accent {
  border-color: #FFDD2D;
}

.bot-slot-placeholder {
  width: 100%;
  height: 100%;
  padding: 16px 14px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 9px;
  background: linear-gradient(180deg, rgba(255, 221, 45, 0.1) 0%, rgba(255, 255, 255, 0.03) 100%);
}

.bot-slot-pill {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 999px;
  background: #FFDD2D;
  color: #111111;
  font-size: 11px;
  font-weight: 700;
}

.bot-slot-title {
  font-size: 14px;
  font-weight: 700;
  color: #FFFFFF;
  line-height: 1.22;
}

.bot-slot-details {
  font-size: 11.5px;
  color: rgba(255, 255, 255, 0.8);
  line-height: 1.38;
}

.bot-slot-file {
  margin-top: 4px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 9.5px;
  color: rgba(255, 221, 45, 0.9);
  background: rgba(0, 0, 0, 0.4);
  padding: 4px 7px;
  border: 1px dashed rgba(255, 221, 45, 0.5);
  word-break: break-all;
}
</style>
