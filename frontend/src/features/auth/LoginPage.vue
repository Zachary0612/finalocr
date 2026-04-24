<template>
  <div class="auth-page">
    <!-- Full-screen background -->
    <div class="auth-bg">
      <div class="auth-bg-gradient"></div>
      <div class="auth-bg-grid"></div>
      <div class="auth-orb auth-orb--1"></div>
      <div class="auth-orb auth-orb--2"></div>
      <div class="auth-orb auth-orb--3"></div>
    </div>

    <div class="auth-layout">
      <!-- Left hero -->
      <div class="auth-hero">
        <!-- Decorative background elements -->
        <div class="hero-decor">
          <!-- Large gradient ring -->
          <div class="hero-ring"></div>
          <!-- Dot grid patterns -->
          <div class="hero-dots hero-dots--1"></div>
          <div class="hero-dots hero-dots--2"></div>
          <!-- Abstract document illustration -->
          <div class="hero-illust">
            <div class="hero-illust-page hero-illust-page--1"></div>
            <div class="hero-illust-page hero-illust-page--2"></div>
            <div class="hero-illust-page hero-illust-page--3"></div>
            <div class="hero-illust-scan"></div>
          </div>
          <!-- Floating geometric shapes -->
          <div class="hero-shape hero-shape--1"></div>
          <div class="hero-shape hero-shape--2"></div>
          <div class="hero-shape hero-shape--3"></div>
          <div class="hero-shape hero-shape--4"></div>
          <div class="hero-shape hero-shape--5"></div>
          <!-- Connection lines -->
          <div class="hero-connector hero-connector--1"></div>
          <div class="hero-connector hero-connector--2"></div>
          <div class="hero-connector hero-connector--3"></div>
        </div>

        <!-- Logo pinned top-left -->
        <div class="flex items-center gap-3.5 relative z-10">
          <div class="auth-logo-icon">
            <svg class="h-6 w-6 text-blue-600" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
              <path d="M12 6.042A8.967 8.967 0 006 3.75c-1.052 0-2.062.18-3 .512v14.25A8.987 8.987 0 016 18c2.305 0 4.408.867 6 2.292m0-14.25a8.966 8.966 0 016-2.292c1.052 0 2.062.18 3 .512v14.25A8.987 8.987 0 0018 18a8.967 8.967 0 00-6 2.292m0-14.25v14.25" />
            </svg>
          </div>
          <div>
            <h1 class="text-[26px] font-bold text-slate-800 tracking-wide">启智 · AI档案数据资产平台</h1>
            <p class="mt-1 text-[13px] tracking-[0.12em] text-slate-400 uppercase">Intelligent Archive Management</p>
          </div>
        </div>

        <div class="auth-hero-inner relative z-10">
          <!-- Headline -->
          <div class="max-w-2xl">
            <h2 class="auth-headline">以人工智能驱动<br/>档案数据全生命周期管理</h2>
            <p class="mt-5 text-[16px] leading-[1.8] text-slate-400">从纸质扫描到数字资产化，让每一份档案可识别、可检索、可追溯、可复用。</p>
          </div>

          <!-- Stats row -->
          <div class="mt-12 flex gap-10">
            <div>
              <div class="text-[34px] font-bold text-slate-800">99.2%</div>
              <div class="text-[13px] text-slate-400 mt-1">OCR 识别准确率</div>
            </div>
            <div class="w-px bg-slate-200"></div>
            <div>
              <div class="text-[34px] font-bold text-slate-800">10x</div>
              <div class="text-[13px] text-slate-400 mt-1">著录效率提升</div>
            </div>
            <div class="w-px bg-slate-200"></div>
            <div>
              <div class="text-[34px] font-bold text-slate-800">&lt;3s</div>
              <div class="text-[13px] text-slate-400 mt-1">全文检索响应</div>
            </div>
          </div>
        </div>

        <!-- Bottom feature pills -->
        <div class="auth-hero-footer relative z-10">
          <div class="flex flex-wrap gap-2">
            <span class="auth-pill"><span class="auth-pill-dot bg-emerald-400"></span>智能 OCR 识别</span>
            <span class="auth-pill"><span class="auth-pill-dot bg-sky-400"></span>全文语义检索</span>
            <span class="auth-pill"><span class="auth-pill-dot bg-amber-400"></span>自动归档分件</span>
            <span class="auth-pill"><span class="auth-pill-dot bg-violet-400"></span>数据资产化</span>
          </div>
        </div>
      </div>

      <!-- Right form -->
      <div class="auth-form-area">
        <div class="auth-card">
          <!-- Mobile logo -->
          <div class="mb-6 flex items-center gap-2 lg:hidden">
            <div class="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-blue-700 shadow-lg shadow-blue-500/25">
              <svg class="h-4.5 w-4.5 text-white" fill="none" stroke="currentColor" stroke-width="1.6" viewBox="0 0 24 24">
                <path d="M12 6.042A8.967 8.967 0 006 3.75c-1.052 0-2.062.18-3 .512v14.25A8.987 8.987 0 016 18c2.305 0 4.408.867 6 2.292m0-14.25a8.966 8.966 0 016-2.292c1.052 0 2.062.18 3 .512v14.25A8.987 8.987 0 0018 18a8.967 8.967 0 00-6 2.292m0-14.25v14.25" />
              </svg>
            </div>
            <span class="text-[15px] font-bold text-slate-800">启智平台</span>
          </div>

          <div class="mb-7">
            <h2 class="text-[22px] font-bold text-slate-800 tracking-tight">欢迎回来</h2>
            <p class="mt-1.5 text-[13px] text-slate-400">请使用工号和密码登录系统</p>
          </div>

          <form class="space-y-5" @submit.prevent="submitLogin">
            <div>
              <label class="auth-label">工号</label>
              <div class="auth-input-wrap">
                <svg class="auth-input-icon" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0zM4.501 20.118a7.5 7.5 0 0114.998 0A17.933 17.933 0 0112 21.75c-2.676 0-5.216-.584-7.499-1.632z"/></svg>
                <input v-model="username" type="text" autocomplete="username" class="auth-input" placeholder="请输入工号" />
              </div>
            </div>

            <div>
              <label class="auth-label">密码</label>
              <div class="auth-input-wrap">
                <svg class="auth-input-icon" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M16.5 10.5V6.75a4.5 4.5 0 10-9 0v3.75m-.75 11.25h10.5a2.25 2.25 0 002.25-2.25v-6.75a2.25 2.25 0 00-2.25-2.25H6.75a2.25 2.25 0 00-2.25 2.25v6.75a2.25 2.25 0 002.25 2.25z"/></svg>
                <input v-model="password" type="password" autocomplete="current-password" class="auth-input" placeholder="请输入密码" />
              </div>
            </div>

            <p v-if="error" class="auth-error">{{ error }}</p>

            <button type="submit" class="auth-submit" :disabled="submitting">
              <span v-if="submitting" class="auth-spinner"></span>
              {{ submitting ? '登录中...' : '登 录' }}
            </button>

            <div class="flex items-center justify-center gap-1.5 text-[13px] text-slate-400">
              <span>还没有账号？</span>
              <router-link class="font-semibold text-blue-600 hover:text-blue-700 transition-colors" to="/register">立即注册</router-link>
            </div>
          </form>

          <div class="mt-8 pt-5 border-t border-slate-100">
            <p class="text-center text-[11px] text-slate-300">AI 赋能档案管理 · 让数据成为资产</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useAuthState } from '@/composables/useAuthState.js'

const route = useRoute()
const router = useRouter()
const authState = useAuthState()

const username = ref('')
const password = ref('')
const submitting = ref(false)
const error = ref('')

async function submitLogin() {
  if (!username.value.trim() || !password.value) {
    error.value = '请输入工号和密码。'
    return
  }
  submitting.value = true
  error.value = ''
  try {
    await authState.login(username.value.trim(), password.value)
    await authState.refreshAuthStatus(true)
    const redirect = String(route.query.redirect || '/')
    router.replace(redirect || '/')
  } catch (requestError) {
    const d = requestError?.response?.data
    error.value = d?.detail || d?.message || (requestError?.response?.status === 401 ? '工号或密码错误，请重试。' : '登录未完成，请稍后重试。')
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
/* ── Page shell ── */
.auth-page {
  position: relative;
  min-height: 100vh;
  overflow: hidden;
}

/* ── Animated background ── */
.auth-bg {
  position: fixed;
  inset: 0;
  z-index: 0;
}
.auth-bg-gradient {
  position: absolute;
  inset: 0;
  background: linear-gradient(135deg, #f8fafc 0%, #eef2f7 40%, #f1f5f9 100%);
}
.auth-bg-grid {
  position: absolute;
  inset: 0;
  opacity: 0.4;
  background-image:
    linear-gradient(rgba(148,163,184,0.08) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148,163,184,0.08) 1px, transparent 1px);
  background-size: 60px 60px;
}
.auth-orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(100px);
  animation: orbFloat 20s ease-in-out infinite;
}
.auth-orb--1 {
  width: 600px;
  height: 600px;
  top: -15%;
  left: -10%;
  background: radial-gradient(circle, rgba(59,130,246,0.08), transparent 70%);
  animation-delay: 0s;
}
.auth-orb--2 {
  width: 500px;
  height: 500px;
  bottom: -10%;
  right: 20%;
  background: radial-gradient(circle, rgba(139,92,246,0.06), transparent 70%);
  animation-delay: -7s;
  animation-duration: 25s;
}
.auth-orb--3 {
  width: 350px;
  height: 350px;
  top: 40%;
  left: 35%;
  background: radial-gradient(circle, rgba(6,182,212,0.06), transparent 70%);
  animation-delay: -13s;
  animation-duration: 18s;
}
@keyframes orbFloat {
  0%, 100% { transform: translate(0, 0) scale(1); }
  33% { transform: translate(30px, -20px) scale(1.05); }
  66% { transform: translate(-20px, 15px) scale(0.95); }
}

/* ── Layout ── */
.auth-layout {
  position: relative;
  z-index: 1;
  display: flex;
  min-height: 100vh;
}
.auth-hero {
  display: none;
  position: relative;
  width: 55%;
  flex-direction: column;
  justify-content: space-between;
  padding: 3.5rem 4rem;
}
@media (min-width: 1024px) {
  .auth-hero { display: flex; }
}
.auth-hero-inner {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.auth-hero-footer {
  padding-top: 2rem;
}

/* ── Hero decorative elements ── */
.hero-decor {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
}

/* ── Concentric rings ── */
.hero-ring {
  position: absolute;
  width: 580px;
  height: 580px;
  top: 45%;
  left: 50%;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  border: 1.5px solid rgba(59,130,246,0.1);
  background: radial-gradient(circle, rgba(59,130,246,0.025) 0%, transparent 70%);
}
.hero-ring::before {
  content: '';
  position: absolute;
  inset: 50px;
  border-radius: 50%;
  border: 1px dashed rgba(59,130,246,0.09);
}
.hero-ring::after {
  content: '';
  position: absolute;
  inset: 120px;
  border-radius: 50%;
  border: 1.5px solid rgba(139,92,246,0.08);
}

/* ── Dot grids ── */
.hero-dots--1 {
  position: absolute;
  top: 12%;
  right: 4%;
  width: 140px;
  height: 140px;
  background-image: radial-gradient(circle, rgba(59,130,246,0.18) 1.5px, transparent 1.5px);
  background-size: 18px 18px;
}
.hero-dots--2 {
  position: absolute;
  bottom: 18%;
  right: 30%;
  width: 80px;
  height: 80px;
  background-image: radial-gradient(circle, rgba(139,92,246,0.14) 1.2px, transparent 1.2px);
  background-size: 14px 14px;
}

/* ── Abstract document illustration ── */
.hero-illust {
  position: absolute;
  top: 22%;
  right: 6%;
  width: 200px;
  height: 260px;
}
.hero-illust-page {
  position: absolute;
  border-radius: 12px;
  border: 1.5px solid rgba(59,130,246,0.12);
  background: linear-gradient(160deg, rgba(255,255,255,0.7), rgba(241,245,249,0.5));
  box-shadow: 0 4px 20px rgba(59,130,246,0.04);
}
.hero-illust-page--1 {
  width: 140px;
  height: 180px;
  top: 20px;
  right: 0;
  transform: rotate(3deg);
}
.hero-illust-page--1::before {
  content: '';
  position: absolute;
  top: 20px;
  left: 16px;
  right: 16px;
  height: 6px;
  border-radius: 3px;
  background: rgba(59,130,246,0.12);
}
.hero-illust-page--1::after {
  content: '';
  position: absolute;
  top: 36px;
  left: 16px;
  width: 60%;
  height: 5px;
  border-radius: 3px;
  background: rgba(59,130,246,0.08);
}
.hero-illust-page--2 {
  width: 130px;
  height: 170px;
  top: 35px;
  right: 30px;
  transform: rotate(-2deg);
  border-color: rgba(139,92,246,0.1);
}
.hero-illust-page--3 {
  width: 120px;
  height: 160px;
  top: 50px;
  right: 55px;
  transform: rotate(-6deg);
  border-color: rgba(6,182,212,0.1);
}
.hero-illust-scan {
  position: absolute;
  top: 40px;
  right: 10px;
  width: 120px;
  height: 2px;
  background: linear-gradient(90deg, transparent, rgba(59,130,246,0.4), transparent);
  border-radius: 2px;
  animation: scanLine 3s ease-in-out infinite;
}
@keyframes scanLine {
  0%, 100% { top: 40px; opacity: 0; }
  10% { opacity: 1; }
  90% { opacity: 1; }
  100% { top: 180px; opacity: 0; }
}

/* ── Floating shapes ── */
.hero-shape {
  position: absolute;
  animation: shapeFloat 15s ease-in-out infinite;
}
.hero-shape--1 {
  width: 56px;
  height: 56px;
  top: 15%;
  right: 38%;
  background: linear-gradient(135deg, rgba(59,130,246,0.1), rgba(59,130,246,0.03));
  border: 1.5px solid rgba(59,130,246,0.14);
  border-radius: 14px;
  transform: rotate(15deg);
  animation-delay: 0s;
}
.hero-shape--2 {
  width: 36px;
  height: 36px;
  bottom: 28%;
  right: 8%;
  background: linear-gradient(135deg, rgba(139,92,246,0.1), rgba(139,92,246,0.04));
  border: 1.5px solid rgba(139,92,246,0.14);
  border-radius: 50%;
  animation-delay: -5s;
  animation-duration: 18s;
}
.hero-shape--3 {
  width: 70px;
  height: 70px;
  bottom: 22%;
  right: 25%;
  background: linear-gradient(135deg, rgba(6,182,212,0.08), rgba(6,182,212,0.02));
  border: 1.5px solid rgba(6,182,212,0.1);
  border-radius: 18px;
  transform: rotate(30deg);
  animation-delay: -10s;
  animation-duration: 22s;
}
.hero-shape--4 {
  width: 24px;
  height: 24px;
  top: 55%;
  right: 5%;
  background: linear-gradient(135deg, rgba(245,158,11,0.12), rgba(245,158,11,0.05));
  border: 1.5px solid rgba(245,158,11,0.16);
  border-radius: 7px;
  transform: rotate(45deg);
  animation-delay: -3s;
  animation-duration: 12s;
}
.hero-shape--5 {
  width: 44px;
  height: 44px;
  top: 72%;
  right: 42%;
  background: linear-gradient(135deg, rgba(16,185,129,0.08), rgba(16,185,129,0.02));
  border: 1.5px solid rgba(16,185,129,0.12);
  border-radius: 12px;
  transform: rotate(-20deg);
  animation-delay: -8s;
  animation-duration: 20s;
}

/* ── Connection lines ── */
.hero-connector {
  position: absolute;
  height: 1px;
}
.hero-connector--1 {
  width: 180px;
  top: 35%;
  right: 15%;
  background: linear-gradient(90deg, transparent, rgba(59,130,246,0.12), transparent);
  transform: rotate(-8deg);
}
.hero-connector--2 {
  width: 120px;
  bottom: 32%;
  right: 12%;
  background: linear-gradient(90deg, transparent, rgba(139,92,246,0.1), transparent);
  transform: rotate(15deg);
}
.hero-connector--3 {
  width: 160px;
  top: 65%;
  right: 5%;
  background: linear-gradient(90deg, transparent, rgba(6,182,212,0.1), transparent);
  transform: rotate(-3deg);
}

@keyframes shapeFloat {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-14px); }
}

/* ── Hero elements ── */
.auth-logo-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  border-radius: 14px;
  background: linear-gradient(135deg, rgba(59,130,246,0.1), rgba(139,92,246,0.08));
  border: 1px solid rgba(59,130,246,0.15);
}
.auth-headline {
  font-size: 56px;
  font-weight: 900;
  line-height: 1.25;
  color: #1e293b;
  letter-spacing: 0.02em;
  font-family: 'Noto Serif SC', 'Source Han Serif CN', '思源宋体', 'SimSun', serif;
  background: linear-gradient(135deg, #0f172a 0%, #334155 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}
.auth-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 14px;
  border-radius: 100px;
  background: white;
  border: 1px solid #e2e8f0;
  font-size: 12px;
  color: #64748b;
  box-shadow: 0 1px 3px rgba(0,0,0,0.04);
}
.auth-pill-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
}

/* ── Form area ── */
.auth-form-area {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2rem 1.5rem;
}
@media (min-width: 1024px) {
  .auth-form-area {
    padding: 2rem 4rem;
  }
}
.auth-card {
  width: 100%;
  max-width: 400px;
  padding: 2.5rem;
  border-radius: 20px;
  background: rgba(255,255,255,0.45);
  backdrop-filter: blur(16px);
  border: 1px solid rgba(255,255,255,0.6);
  box-shadow: 0 4px 30px rgba(0,0,0,0.03);
}

/* ── Form inputs ── */
.auth-label {
  display: block;
  margin-bottom: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #475569;
}
.auth-input-wrap {
  position: relative;
}
.auth-input-icon {
  position: absolute;
  left: 14px;
  top: 50%;
  transform: translateY(-50%);
  width: 18px;
  height: 18px;
  color: #94a3b8;
  pointer-events: none;
}
.auth-input {
  display: block;
  width: 100%;
  padding: 12px 14px 12px 42px;
  border-radius: 12px;
  border: 1.5px solid rgba(226,232,240,0.8);
  background: rgba(248,250,252,0.6);
  font-size: 14px;
  color: #1e293b;
  transition: all 0.2s;
  outline: none;
}
.auth-input:focus {
  border-color: #3b82f6;
  background: rgba(255,255,255,0.8);
  box-shadow: 0 0 0 3px rgba(59,130,246,0.1);
}
.auth-input::placeholder {
  color: #94a3b8;
}

/* ── Submit button ── */
.auth-submit {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  padding: 13px;
  border-radius: 12px;
  border: none;
  background: linear-gradient(135deg, #3b82f6, #2563eb);
  color: white;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.05em;
  cursor: pointer;
  transition: all 0.2s;
  box-shadow: 0 4px 14px -3px rgba(37,99,235,0.4);
}
.auth-submit:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 6px 20px -3px rgba(37,99,235,0.5);
}
.auth-submit:active:not(:disabled) {
  transform: translateY(0);
}
.auth-submit:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* ── Error message ── */
.auth-error {
  padding: 10px 14px;
  border-radius: 10px;
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #dc2626;
  font-size: 12px;
}

/* ── Spinner ── */
.auth-spinner {
  width: 16px;
  height: 16px;
  border: 2px solid rgba(255,255,255,0.3);
  border-top-color: white;
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}
@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
