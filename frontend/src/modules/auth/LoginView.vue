<script setup lang="ts">
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Password from 'primevue/password'
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { errorMessage } from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const form = reactive({ email: '', password: '', rememberMe: false })
const touched = reactive({ email: false, password: false })
const submitting = ref(false)
const serverError = ref<string | null>(null)
const isDev = import.meta.env.DEV

const emailError = computed(() => {
  if (!touched.email) return null
  if (!form.email.trim()) return 'Enter your email'
  return /^\S+@\S+\.\S+$/.test(form.email.trim()) ? null : 'Enter a valid email address'
})
const passwordError = computed(() =>
  touched.password && !form.password ? 'Enter your password' : null,
)

async function submit(): Promise<void> {
  touched.email = touched.password = true
  if (emailError.value || passwordError.value) return
  submitting.value = true
  serverError.value = null
  try {
    await auth.login(form.email.trim(), form.password, form.rememberMe)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/'
    const isLocalPath = redirect.startsWith('/') && !redirect.startsWith('//')
    await router.replace(isLocalPath ? redirect : '/') // never redirect to another site
  } catch (error) {
    serverError.value = errorMessage(error)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="login">
    <form class="login__card card" novalidate @submit.prevent="submit">
      <div class="login__brand">
        <span class="login__logo" aria-hidden="true">G</span>
        <span>Growth OS</span>
      </div>
      <h1 class="login__title">Sign in</h1>
      <p class="login__subtitle">Real estate CRM for your sales and marketing team.</p>

      <Message v-if="serverError" severity="error" class="login__alert">{{ serverError }}</Message>

      <div class="field">
        <label for="email">Work email</label>
        <InputText
          id="email"
          v-model="form.email"
          type="email"
          autocomplete="username"
          :invalid="!!emailError"
          autofocus
          @blur="touched.email = true"
        />
        <small v-if="emailError" class="error">{{ emailError }}</small>
      </div>

      <div class="field">
        <label for="password">Password</label>
        <Password
          v-model="form.password"
          input-id="password"
          :feedback="false"
          toggle-mask
          fluid
          autocomplete="current-password"
          :invalid="!!passwordError"
          @blur="touched.password = true"
        />
        <small v-if="passwordError" class="error">{{ passwordError }}</small>
      </div>

      <div class="login__remember">
        <Checkbox v-model="form.rememberMe" input-id="remember" binary />
        <label for="remember">Keep me signed in for 30 days</label>
      </div>

      <Button type="submit" label="Sign in" :loading="submitting" class="login__submit" />

      <p v-if="isDev" class="login__hint">
        Local demo: <span class="mono">owner@demo-builders.example.com</span> /
        <span class="mono">Growth@12345</span> (after <span class="mono">make seed</span>)
      </p>
    </form>
  </div>
</template>

<style scoped>
.login {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: var(--space-4);
  background: var(--color-bg);
}
.login__card {
  width: 100%;
  max-width: 400px;
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  padding: var(--space-8);
}
.login__brand {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-weight: 600;
}
.login__logo {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: var(--radius-sm);
  background: var(--color-brand-600);
  color: #fff;
  font-weight: 700;
}
.login__title {
  margin: var(--space-2) 0 0;
  font-size: 1.5rem;
}
.login__subtitle {
  margin: calc(-1 * var(--space-3)) 0 0;
  color: var(--color-muted);
}
.login__remember {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-size: 0.875rem;
}
.login__submit {
  width: 100%;
  margin-top: var(--space-2);
}
.login__hint {
  margin: 0;
  font-size: 0.75rem;
  color: var(--color-muted);
  line-height: 1.6;
}
</style>
