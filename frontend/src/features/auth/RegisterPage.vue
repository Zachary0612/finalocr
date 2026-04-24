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
          <div class="hero-ring"></div>
          <div class="hero-dots hero-dots--1"></div>
          <div class="hero-dots hero-dots--2"></div>
          <div class="hero-illust">
            <div class="hero-illust-page hero-illust-page--1"></div>
            <div class="hero-illust-page hero-illust-page--2"></div>
            <div class="hero-illust-page hero-illust-page--3"></div>
            <div class="hero-illust-scan"></div>
          </div>
          <div class="hero-shape hero-shape--1"></div>
          <div class="hero-shape hero-shape--2"></div>
          <div class="hero-shape hero-shape--3"></div>
          <div class="hero-shape hero-shape--4"></div>
          <div class="hero-shape hero-shape--5"></div>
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
          <!-- Registration flow steps -->
          <div class="max-w-md">
            <h2 class="auth-headline">注册流程</h2>
            <div class="mt-8 space-y-0">
              <div class="flex items-start gap-4">
                <div class="flex flex-col items-center">
                  <div class="auth-step-circle auth-step-circle--blue">1</div>
                  <div class="auth-step-line"></div>
                </div>
                <div class="pb-6">
                  <p class="text-[14px] font-semibold text-slate-700">填写基本信息</p>
                  <p class="text-[12px] text-slate-400 mt-0.5">填写真实姓名、工号并设置密码</p>
                </div>
              </div>
              <div class="flex items-start gap-4">
                <div class="flex flex-col items-center">
                  <div class="auth-step-circle auth-step-circle--amber">2</div>
                  <div class="auth-step-line"></div>
                </div>
                <div class="pb-6">
                  <p class="text-[14px] font-semibold text-slate-700">等待管理员审核</p>
                  <p class="text-[12px] text-slate-400 mt-0.5">机构管理员将审核您的注册申请</p>
                </div>
              </div>
              <div class="flex items-start gap-4">
                <div class="flex flex-col items-center">
                  <div class="auth-step-circle auth-step-circle--green">3</div>
                </div>
                <div>
                  <p class="text-[14px] font-semibold text-slate-700">审核通过，开始使用</p>
                  <p class="text-[12px] text-slate-400 mt-0.5">使用工号与密码登录系统开始工作</p>
                </div>
              </div>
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
        <div class="auth-card auth-card--register">
          <!-- Mobile logo -->
          <div class="mb-5 flex items-center gap-2 lg:hidden">
            <div class="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-blue-700 shadow-lg shadow-blue-500/25">
              <svg class="h-4.5 w-4.5 text-white" fill="none" stroke="currentColor" stroke-width="1.6" viewBox="0 0 24 24">
                <path d="M12 6.042A8.967 8.967 0 006 3.75c-1.052 0-2.062.18-3 .512v14.25A8.987 8.987 0 016 18c2.305 0 4.408.867 6 2.292m0-14.25a8.966 8.966 0 016-2.292c1.052 0 2.062.18 3 .512v14.25A8.987 8.987 0 0018 18a8.967 8.967 0 00-6 2.292m0-14.25v14.25" />
              </svg>
            </div>
            <span class="text-[15px] font-bold text-slate-800">启智平台</span>
          </div>

          <div class="mb-5">
            <h2 class="text-[22px] font-bold text-slate-800 tracking-tight">申请注册</h2>
            <p class="mt-1.5 text-[13px] text-slate-400">注册后需管理员审核，通过后即可登录</p>
          </div>

          <!-- Admin restriction notice -->
          <div class="mb-4 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2.5">
            <svg class="mt-0.5 h-4 w-4 shrink-0 text-amber-500" fill="currentColor" viewBox="0 0 20 20">
              <path fill-rule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clip-rule="evenodd"/>
            </svg>
            <p class="text-[11px] leading-relaxed text-amber-700">
              <strong>管理员账号不可自行注册。</strong>普通人员注册后需等待管理员审核通过后方可登录。
            </p>
          </div>

          <form class="space-y-4" @submit.prevent="submitRegister">
            <div>
              <label class="auth-label">真实姓名 <span class="text-red-400">*</span></label>
              <div class="auth-input-wrap">
                <svg class="auth-input-icon" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0zM4.501 20.118a7.5 7.5 0 0114.998 0A17.933 17.933 0 0112 21.75c-2.676 0-5.216-.584-7.499-1.632z"/></svg>
                <input v-model="realName" type="text" autocomplete="name" class="auth-input" placeholder="请输入真实姓名（将作为系统显示名）" maxlength="60" />
              </div>
            </div>

            <div>
              <label class="auth-label">工号 <span class="text-red-400">*</span></label>
              <div class="auth-input-wrap">
                <svg class="auth-input-icon" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M15 9h3.75M15 12h3.75M15 15h3.75M4.5 19.5h15a2.25 2.25 0 002.25-2.25V6.75A2.25 2.25 0 0019.5 4.5h-15a2.25 2.25 0 00-2.25 2.25v10.5A2.25 2.25 0 004.5 19.5zm6-10.125a1.875 1.875 0 11-3.75 0 1.875 1.875 0 013.75 0zm1.294 6.336a6.721 6.721 0 01-3.17.789 6.721 6.721 0 01-3.168-.789 3.376 3.376 0 016.338 0z"/></svg>
                <input v-model="username" type="text" autocomplete="username" class="auth-input" placeholder="请输入工号（用于登录）" maxlength="60" />
              </div>
              <p class="mt-1 text-[11px] text-slate-400">工号即系统登录账号，注册后不可更改</p>
            </div>

            <div>
              <label class="auth-label">工作岗位 <span class="text-red-400">*</span></label>
              <div class="flex gap-2.5">
                <label
                  class="auth-role-card"
                  :class="wantOperator ? 'auth-role-card--active' : ''"
                  @click.prevent="selectRole('operator')"
                >
                  <div class="auth-role-check" :class="wantOperator ? 'auth-role-check--on' : ''">
                    <svg v-if="wantOperator" class="h-3 w-3 text-white" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5"/></svg>
                  </div>
                  <div>
                    <span class="text-[12px] font-semibold">著录者</span>
                    <p class="text-[10px] opacity-50 mt-0.5">档案录入、OCR识别</p>
                  </div>
                </label>
                <label
                  class="auth-role-card"
                  :class="wantSearcher ? 'auth-role-card--active' : ''"
                  @click.prevent="selectRole('searcher')"
                >
                  <div class="auth-role-check" :class="wantSearcher ? 'auth-role-check--on' : ''">
                    <svg v-if="wantSearcher" class="h-3 w-3 text-white" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5"/></svg>
                  </div>
                  <div>
                    <span class="text-[12px] font-semibold">检索者</span>
                    <p class="text-[10px] opacity-50 mt-0.5">档案查询、全文检索</p>
                  </div>
                </label>
              </div>
              <p v-if="!wantOperator && !wantSearcher" class="mt-1 text-[11px] text-red-500">请选择一个岗位</p>
            </div>

            <div>
              <label class="auth-label">所属机构 <span class="text-red-400">*</span></label>
              <select v-model="selectedTenantId" class="auth-select">
                <option v-for="t in availableTenants" :key="t.id" :value="t.id">{{ t.name }}</option>
              </select>
            </div>

            <div class="grid grid-cols-2 gap-3">
              <div>
                <label class="auth-label">密码 <span class="text-red-400">*</span></label>
                <input v-model="password" type="password" autocomplete="new-password" class="auth-input auth-input--no-icon" placeholder="至少 6 位" />
              </div>
              <div>
                <label class="auth-label">确认密码 <span class="text-red-400">*</span></label>
                <input v-model="confirmPassword" type="password" autocomplete="new-password" class="auth-input auth-input--no-icon" placeholder="再次输入" />
              </div>
            </div>

            <p v-if="success" class="auth-success">{{ success }}</p>
            <p v-if="error" class="auth-error">{{ error }}</p>

            <button type="submit" class="auth-submit" :disabled="submitting">
              <span v-if="submitting" class="auth-spinner"></span>
              {{ submitting ? '提交中...' : '提交注册申请' }}
            </button>

            <div class="flex items-center justify-center gap-1.5 text-[13px] text-slate-400">
              <span>已有账号？</span>
              <router-link class="font-semibold text-blue-600 hover:text-blue-700 transition-colors" to="/login">返回登录</router-link>
            </div>
          </form>

          <div class="mt-6 pt-4 border-t border-slate-100">
            <p class="text-center text-[11px] text-slate-300">AI 赋能档案管理 · 让数据成为资产</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'

import { useAuthState } from '@/composables/useAuthState.js'
import { listPublicTenants } from '@/api/tenants.js'

const authState = useAuthState()

const realName = ref('')
const username = ref('')
const wantOperator = ref(true)
const wantSearcher = ref(false)
const password = ref('')
const confirmPassword = ref('')
const submitting = ref(false)
const error = ref('')
const success = ref('')

// Tenant selection
const selectedTenantId = ref('default')
const availableTenants = ref([{ id: 'default', name: '默认机构' }])

onMounted(async () => {
  try {
    const { data } = await listPublicTenants()
    if (data?.items?.length) {
      availableTenants.value = data.items
      selectedTenantId.value = data.items[0].id
    }
  } catch {
    // silently fall back to default
  }
})

function selectRole(role) {
  if (role === 'operator') {
    wantOperator.value = true
    wantSearcher.value = false
  } else {
    wantOperator.value = false
    wantSearcher.value = true
  }
}

const requestedCapabilities = computed(() => {
  if (wantOperator.value) return 'operator'
  if (wantSearcher.value) return 'searcher'
  return ''
})

async function submitRegister() {
  const trimName = realName.value.trim()
  const trimUser = username.value.trim()
  error.value = ''
  success.value = ''

  if (!trimName) { error.value = '请填写真实姓名。'; return }
  if (!trimUser) { error.value = '请填写工号。'; return }
  if (!wantOperator.value && !wantSearcher.value) { error.value = '请选择一个岗位。'; return }
  if (!password.value) { error.value = '请填写密码。'; return }
  if (password.value.length < 6) { error.value = '密码至少 6 位。'; return }
  if (password.value !== confirmPassword.value) { error.value = '两次输入的密码不一致。'; return }

  submitting.value = true
  try {
    const data = await authState.register(trimUser, password.value, trimName, requestedCapabilities.value, selectedTenantId.value)
    success.value = data?.message || '注册申请已提交，请等待管理员审核通过后登录。'
    realName.value = ''
    username.value = ''
    wantOperator.value = true
    wantSearcher.value = false
    password.value = ''
    confirmPassword.value = ''
  } catch (requestError) {
    error.value = requestError?.response?.data?.message || requestError?.response?.data?.detail || '注册失败，请稍后重试。'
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
  width: 600px; height: 600px;
  top: -15%; left: -10%;
  background: radial-gradient(circle, rgba(59,130,246,0.08), transparent 70%);
}
.auth-orb--2 {
  width: 500px; height: 500px;
  bottom: -10%; right: 20%;
  background: radial-gradient(circle, rgba(139,92,246,0.06), transparent 70%);
  animation-delay: -7s; animation-duration: 25s;
}
.auth-orb--3 {
  width: 350px; height: 350px;
  top: 40%; left: 35%;
  background: radial-gradient(circle, rgba(6,182,212,0.06), transparent 70%);
  animation-delay: -13s; animation-duration: 18s;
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
  width: 50%;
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
  width: 48px; height: 48px;
  border-radius: 14px;
  background: linear-gradient(135deg, rgba(59,130,246,0.1), rgba(139,92,246,0.08));
  border: 1px solid rgba(59,130,246,0.15);
}
.auth-headline {
  font-size: 50px;
  font-weight: 900;
  line-height: 1.25;
  font-family: 'Noto Serif SC', 'Source Han Serif CN', '思源宋体', 'SimSun', serif;
  letter-spacing: 0.02em;
  background: linear-gradient(135deg, #0f172a 0%, #334155 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}
.auth-step-circle {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px; height: 28px;
  border-radius: 50%;
  font-size: 12px;
  font-weight: 700;
  flex-shrink: 0;
}
.auth-step-circle--blue { background: rgba(59,130,246,0.12); color: #3b82f6; }
.auth-step-circle--amber { background: rgba(245,158,11,0.12); color: #d97706; }
.auth-step-circle--green { background: rgba(16,185,129,0.12); color: #059669; }
.auth-step-line {
  width: 2px;
  height: 20px;
  margin-top: 4px;
  background: #e2e8f0;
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
  width: 6px; height: 6px;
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
  overflow-y: auto;
}
@media (min-width: 1024px) {
  .auth-form-area { padding: 2rem 3rem; }
}
.auth-card {
  width: 100%;
  max-width: 420px;
  padding: 2rem 2.5rem;
  border-radius: 20px;
  background: rgba(255,255,255,0.45);
  backdrop-filter: blur(16px);
  border: 1px solid rgba(255,255,255,0.6);
  box-shadow: 0 4px 30px rgba(0,0,0,0.03);
}
.auth-card--register {
  max-width: 440px;
}

/* ── Form inputs ── */
.auth-label {
  display: block;
  margin-bottom: 5px;
  font-size: 12px;
  font-weight: 600;
  color: #475569;
}
.auth-input-wrap {
  position: relative;
}
.auth-input-icon {
  position: absolute;
  left: 14px; top: 50%;
  transform: translateY(-50%);
  width: 17px; height: 17px;
  color: #94a3b8;
  pointer-events: none;
}
.auth-input {
  display: block;
  width: 100%;
  padding: 11px 14px 11px 40px;
  border-radius: 12px;
  border: 1.5px solid rgba(226,232,240,0.8);
  background: rgba(248,250,252,0.6);
  font-size: 13px;
  color: #1e293b;
  transition: all 0.2s;
  outline: none;
}
.auth-input--no-icon {
  padding-left: 14px;
}
.auth-input:focus {
  border-color: #3b82f6;
  background: rgba(255,255,255,0.8);
  box-shadow: 0 0 0 3px rgba(59,130,246,0.1);
}
.auth-input::placeholder { color: #94a3b8; }

/* ── Select ── */
.auth-select {
  display: block;
  width: 100%;
  padding: 11px 14px;
  border-radius: 12px;
  border: 1.5px solid rgba(226,232,240,0.8);
  background: rgba(248,250,252,0.6);
  font-size: 13px;
  color: #1e293b;
  transition: all 0.2s;
  outline: none;
  cursor: pointer;
}
.auth-select:focus {
  border-color: #3b82f6;
  background: rgba(255,255,255,0.8);
  box-shadow: 0 0 0 3px rgba(59,130,246,0.1);
}

/* ── Role cards ── */
.auth-role-card {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1.5px solid rgba(226,232,240,0.8);
  background: rgba(248,250,252,0.5);
  cursor: pointer;
  transition: all 0.2s;
  color: #64748b;
}
.auth-role-card:hover {
  border-color: #cbd5e1;
}
.auth-role-card--active {
  border-color: #93c5fd;
  background: rgba(239,246,255,0.7);
  color: #1e40af;
}
.auth-role-check {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 20px; height: 20px;
  border-radius: 6px;
  border: 1.5px solid #cbd5e1;
  background: white;
  flex-shrink: 0;
  transition: all 0.2s;
}
.auth-role-check--on {
  border-color: #3b82f6;
  background: #3b82f6;
}

/* ── Submit button ── */
.auth-submit {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  padding: 12px;
  border-radius: 12px;
  border: none;
  background: linear-gradient(135deg, #3b82f6, #2563eb);
  color: white;
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 0.03em;
  cursor: pointer;
  transition: all 0.2s;
  box-shadow: 0 4px 14px -3px rgba(37,99,235,0.4);
}
.auth-submit:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 6px 20px -3px rgba(37,99,235,0.5);
}
.auth-submit:active:not(:disabled) { transform: translateY(0); }
.auth-submit:disabled { opacity: 0.6; cursor: not-allowed; }

/* ── Messages ── */
.auth-error {
  padding: 10px 14px;
  border-radius: 10px;
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #dc2626;
  font-size: 12px;
}
.auth-success {
  padding: 10px 14px;
  border-radius: 10px;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  color: #059669;
  font-size: 12px;
}

/* ── Spinner ── */
.auth-spinner {
  width: 16px; height: 16px;
  border: 2px solid rgba(255,255,255,0.3);
  border-top-color: white;
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
</style>
