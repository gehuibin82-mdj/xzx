<template>
  <transition name="score-float">
    <div v-if="visible" class="score-popup" :style="popupStyle">
      {{ text }}
    </div>
  </transition>
</template>

<script>
export default {
  name: 'ScorePopup',
  props: {
    text: { type: String, default: '+10' },
    duration: { type: Number, default: 1500 }
  },
  data() {
    return {
      visible: false
    }
  },
  computed: {
    popupStyle() {
      return {
        '--color': this.text.includes('正确') ? '#67c23a' : '#FFD700'
      }
    }
  },
  methods: {
    show() {
      this.visible = true
      setTimeout(() => { this.visible = false }, this.duration)
    }
  }
}
</script>

<style scoped>
.score-popup {
  position: fixed;
  top: 40%;
  left: 50%;
  transform: translateX(-50%);
  font-size: 28px;
  font-weight: 700;
  color: #FFD700;
  text-shadow: 0 2px 8px rgba(255, 215, 0, 0.5);
  pointer-events: none;
  z-index: 9999;
}
.score-float-enter-active {
  animation: floatUp 1.5s ease-out forwards;
}
.score-float-leave-active {
  transition: opacity 0.3s;
}
@keyframes floatUp {
  0% { opacity: 1; transform: translateX(-50%) translateY(0) scale(1); }
  50% { opacity: 1; transform: translateX(-50%) translateY(-40px) scale(1.2); }
  100% { opacity: 0; transform: translateX(-50%) translateY(-80px) scale(0.8); }
}
</style>
