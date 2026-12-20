<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useNav } from '@slidev/client'

const props = withDefaults(
  defineProps<{
    size?: number
    interactive?: boolean
  }>(),
  {
    size: 220,
    interactive: true,
  },
)

const { isPrintMode } = useNav()

const DIR_FILES = {
  'up-left': '/assets/mascot/directions/dir-01-up-left.png',
  'up': '/assets/mascot/directions/dir-02-up.png',
  'up-right': '/assets/mascot/directions/dir-03-up-right.png',
  'left': '/assets/mascot/directions/dir-04-left.png',
  'center': '/assets/mascot/directions/dir-05-front.png',
  'right': '/assets/mascot/directions/dir-06-right.png',
  'down-left': '/assets/mascot/directions/dir-07-down-left.png',
  'down': '/assets/mascot/directions/dir-08-down.png',
  'down-right': '/assets/mascot/directions/dir-09-down-right.png',
} as const

const REACT_FILES = {
  closed: '/assets/mascot/reactions/react-01-closed.png',
  heart: '/assets/mascot/reactions/react-02-heart.png',
  sparkles: '/assets/mascot/reactions/react-03-sparkles.png',
  surprise: '/assets/mascot/reactions/react-04-surprise.png',
  starstruck: '/assets/mascot/reactions/react-05-starstruck.png',
  blush: '/assets/mascot/reactions/react-06-blush.png',
  sleepy: '/assets/mascot/reactions/react-07-sleepy.png',
  dizzy: '/assets/mascot/reactions/react-08-dizzy.png',
  grin: '/assets/mascot/reactions/react-09-grin.png',
} as const

type Direction = keyof typeof DIR_FILES
type Reaction = keyof typeof REACT_FILES

const CLOCKWISE: Direction[] = [
  'right',
  'down-right',
  'down',
  'down-left',
  'left',
  'up-left',
  'up',
  'up-right',
]
const SECTOR = (Math.PI * 2) / CLOCKWISE.length
const HYSTERESIS = 0.12
const DEAD_ZONE = 64

const PAYOFFS: Reaction[] = ['heart', 'sparkles', 'starstruck', 'grin']
const SQUASH: Keyframe[] = [
  { transform: 'scale(1, 1)', easing: 'ease-in' },
  { transform: 'scale(1.10, 0.87)', offset: 0.18, easing: 'ease-out' },
  { transform: 'scale(0.95, 1.07)', offset: 0.45, easing: 'ease-in-out' },
  { transform: 'scale(1.03, 0.97)', offset: 0.72, easing: 'ease-in-out' },
  { transform: 'scale(1, 1)' },
]

const buttonRef = ref<HTMLButtonElement | null>(null)
const squashRef = ref<HTMLSpanElement | null>(null)
const direction = ref<Direction>('center')
const reaction = ref<Reaction | null>(null)
const boopCount = ref(0)

let sector = -1
let lastBoopAt = 0
let timers: number[] = []

function wrapAngle(angle: number) {
  return Math.atan2(Math.sin(angle), Math.cos(angle))
}

function aim(clientX: number, clientY: number) {
  const el = buttonRef.value
  if (!el) return
  const box = el.getBoundingClientRect()
  const dx = clientX - (box.left + box.width / 2)
  const dy = clientY - (box.top + box.height / 2)

  if (Math.hypot(dx, dy) < DEAD_ZONE) {
    sector = -1
    direction.value = 'center'
    return
  }

  const angle = Math.atan2(dy, dx)
  if (sector !== -1 && Math.abs(wrapAngle(angle - sector * SECTOR)) < SECTOR / 2 + HYSTERESIS) {
    return
  }

  sector = (Math.round(angle / SECTOR) + CLOCKWISE.length) % CLOCKWISE.length
  direction.value = CLOCKWISE[sector]
}

function onPointerMove(e: PointerEvent) {
  if (!props.interactive || isPrintMode.value) return
  aim(e.clientX, e.clientY)
}

function clearTimers() {
  for (const id of timers) window.clearTimeout(id)
  timers = []
}

function boop() {
  if (!props.interactive || isPrintMode.value) return
  clearTimers()

  const now = Date.now()
  boopCount.value = now - lastBoopAt < 1600 ? boopCount.value + 1 : 1
  lastBoopAt = now

  if (boopCount.value >= 4) {
    boopCount.value = 0
    reaction.value = 'dizzy'
    timers.push(window.setTimeout(() => { reaction.value = null }, 1100))
  } else {
    reaction.value = 'closed'
    const payoff = PAYOFFS[(boopCount.value - 1) % PAYOFFS.length]
    timers.push(window.setTimeout(() => { reaction.value = payoff }, 120))
    timers.push(window.setTimeout(() => { reaction.value = null }, 780))
  }

  if (typeof window !== 'undefined' && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    squashRef.value?.animate(SQUASH, { duration: 420 })
  }
}

const currentSrc = computed(() => {
  if (isPrintMode.value) return '/assets/mascot/barsik-wave.png'
  if (reaction.value) return REACT_FILES[reaction.value]
  return DIR_FILES[direction.value]
})

onMounted(() => {
  if (typeof window === 'undefined') return
  for (const url of [...Object.values(DIR_FILES), ...Object.values(REACT_FILES)]) {
    const img = new Image()
    img.src = url
  }
  window.addEventListener('pointermove', onPointerMove, { passive: true })
})

onBeforeUnmount(() => {
  clearTimers()
  if (typeof window !== 'undefined') {
    window.removeEventListener('pointermove', onPointerMove)
  }
})
</script>

<template>
  <button
    ref="buttonRef"
    type="button"
    data-barsik-mascot
    aria-label="Маскот Барсик — нажми на меня"
    class="barsik-btn"
    :style="{ width: `${size}px`, height: `${size}px` }"
    @click="boop"
  >
    <span ref="squashRef" class="barsik-squash">
      <img
        :src="currentSrc"
        alt="Барсик — маскот Дай Лапу"
        class="barsik-img"
        draggable="false"
      />
    </span>
  </button>
</template>

<style scoped>
.barsik-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: none;
  background: transparent;
  cursor: pointer;
  user-select: none;
  outline: none;
}

.barsik-squash {
  width: 100%;
  height: 100%;
  display: block;
  transform-origin: center bottom;
}

.barsik-img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  display: block;
}
</style>
