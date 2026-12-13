<script setup>
import campusMain from '../assets/campus-main.webp'

defineProps({ embedded: Boolean })
</script>

<template>
  <section class="auth-layout" :class="{ 'auth-layout--embedded': embedded }">
    <div v-if="!embedded" class="auth-visual">
      <img class="auth-visual__photo" :src="campusMain" alt="" fetchpriority="high">
      <div class="auth-identity">
        <img src="/assets/weishi-icon.png" width="46" height="46" alt="">
        <div>
          <span>唯实云记</span>
          <p>实验记录与数据管理</p>
        </div>
      </div>
    </div>
    <div class="auth-form">
      <div class="auth-form__content">
        <div v-if="embedded" class="auth-form__brand">唯实云记</div>
        <slot />
      </div>
    </div>
  </section>
</template>

<style scoped>
.auth-layout {
  width: min(100%, 1240px);
  display: grid;
  grid-template-columns: minmax(0, 1.23fr) minmax(0, 1fr);
  min-height: clamp(490px, 72dvh, 670px);
  overflow: hidden;
  padding: 10px;
  border-radius: 34px;
  background: var(--paper);
  box-shadow: 0 26px 80px #193b6221;
}
.auth-visual {
  position: relative;
  display: flex;
  align-items: end;
  isolation: isolate;
  overflow: hidden; border-radius: 24px;
  background: #0b2037;
  color: #f3f9ff;
}
.auth-visual__photo {
  position: absolute;
  z-index: -2;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: 50% 56%;
}
.auth-visual::after {
  content: "";
  position: absolute;
  z-index: -1;
  inset: 0;
  background: linear-gradient(0deg, #081b31d9 0%, #081b3140 36%, transparent 68%);
}
.auth-identity {
  display: flex;
  align-items: center;
  gap: 15px;
  padding: clamp(22px, 4vw, 46px);
}
.auth-identity img { border-radius: 14px; border: 1px solid #9ee5ef80; }
.auth-identity span { display: block; font-size: clamp(29px, 3.3vw, 43px); font-weight: 750; letter-spacing: .065em; line-height: 1.2; }
.auth-identity p { margin-top: 4px; color: #d6e8f4; font-size: 14px; }
.auth-form {
  display: grid;
  align-items: center;
  padding: clamp(28px, 5vw, 72px);
}
.auth-form__content { width: min(100%, 420px); margin-inline: auto; }
.auth-form__brand { font-size: 20px; font-weight: 700; margin-bottom: 16px; }
.auth-form :deep(h1) { margin-bottom: 22px; }
.auth-form :deep(input), .auth-form :deep(.primary) { min-height: 50px; }
.auth-form :deep(.primary) { margin-top: 24px; border-radius: 25px; box-shadow: 0 5px 14px #095dce21; }
.auth-form :deep(input) { background: var(--canvas); border-color: var(--line); padding-left: 16px; }
.auth-form :deep(input::placeholder) { color: var(--muted); }
.auth-form :deep(input:focus) { border-color: var(--accent); }
.auth-form :deep(.password-control .quiet) {
  top: 50%; transform: translateY(-50%); right: 4px; color: var(--muted);
  display: grid; place-items: center; min-width: 44px; min-height: 44px;
}
.auth-layout--embedded { display: block; min-height: 0; max-width: 480px; margin-inline: auto; box-shadow: none; border: 0; padding: 0; }
@media (max-width: 760px) {
  .auth-layout {
    padding: 0; min-height: 100dvh;
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto 1fr;
    border: 0;
    border-radius: 0;
    box-shadow: none;
  }
  .auth-visual { border-radius: 0 0 28px 28px; min-height: clamp(205px, 37dvh, 318px); }
  .auth-identity { gap: 12px; }
  .auth-identity img { width: 40px; height: 40px; }
  .auth-form { padding: clamp(24px, 6vw, 42px); }
  .auth-layout--embedded { min-height: 0; }
}
@media (min-width: 560px) and (max-height: 550px) {
  .auth-layout:not(.auth-layout--embedded) {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    grid-template-rows: auto;
    min-height: 0;
    border-radius: 18px;
  }
  .auth-visual { border-radius: 16px 0 0 16px; min-height: 0; }
  .auth-form { padding: clamp(14px, 4dvh, 24px) clamp(20px, 4vw, 42px); }
  .auth-form :deep(h1) { margin-bottom: 12px; }
}
@media (max-width: 559px) and (max-height: 600px) {
  .auth-visual { min-height: clamp(124px, 29dvh, 168px); }
  .auth-visual__photo { object-position: 50% 48%; }
  .auth-identity { padding-block: 14px; }
  .auth-form { padding-block: 16px; }
  .auth-form :deep(h1) { margin-bottom: 12px; }
}
</style>
