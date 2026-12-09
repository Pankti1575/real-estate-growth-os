/**
 * The one HTTP client the app uses. Every module's api.ts imports `http` from here.
 *
 * - Adds `Authorization: Bearer <access token>` to every request.
 * - Adds `X-CSRF-Token` (copied from the `csrf_token` cookie) to the calls that act on the
 *   refresh cookie, /auth/refresh and /auth/logout (SRS SEC-APP-003).
 * - On a 401, refreshes the session once (the refresh token is an httpOnly cookie the browser
 *   sends by itself) and retries the original request.
 * - Turns every failure into an `ApiError` carrying the backend's own message.
 */
import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'

import type { ApiErrorBody, ValidationIssue } from './types'

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
    public readonly details: unknown = null,
  ) {
    super(message)
    this.name = 'ApiError'
  }

  /** Field -> message map from a 400 validation error, for showing errors under inputs. */
  fieldErrors(): Record<string, string> {
    if (this.code !== 'validation_error' || !Array.isArray(this.details)) return {}
    const result: Record<string, string> = {}
    for (const issue of this.details as ValidationIssue[]) {
      const field = issue.loc[issue.loc.length - 1]
      if (typeof field === 'string' && !(field in result)) result[field] = issue.msg
    }
    return result
  }
}

export const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? '/api/v1',
  withCredentials: true,
  timeout: 20_000,
})

let accessToken: string | null = null

export function setAccessToken(token: string | null): void {
  accessToken = token
}

// The auth store registers its refresh function here (avoids a circular import).
type Refresher = () => Promise<string | null>
let refresher: Refresher | null = null
let refreshInFlight: Promise<string | null> | null = null

export function registerRefresher(fn: Refresher): void {
  refresher = fn
}

const NO_RETRY_PATHS = ['/auth/login', '/auth/token', '/auth/refresh', '/auth/logout']
const CSRF_PATHS = ['/auth/refresh', '/auth/logout']

export function readCookie(name: string): string | null {
  const prefix = `${name}=`
  const found = document.cookie.split('; ').find((part) => part.startsWith(prefix))
  return found ? decodeURIComponent(found.slice(prefix.length)) : null
}

http.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`
  if (CSRF_PATHS.some((path) => config.url?.startsWith(path))) {
    const csrf = readCookie('csrf_token')
    if (csrf) config.headers['X-CSRF-Token'] = csrf
  }
  return config
})

http.interceptors.response.use(
  (response) => response,
  async (error: AxiosError<ApiErrorBody>) => {
    const original = error.config as
      (InternalAxiosRequestConfig & { _retried?: boolean }) | undefined
    const canRetry =
      error.response?.status === 401 &&
      original !== undefined &&
      !original._retried &&
      !NO_RETRY_PATHS.some((path) => original.url?.startsWith(path)) &&
      refresher !== null

    if (canRetry && original && refresher) {
      original._retried = true
      // Many requests can fail at once when the token expires; refresh only once for all of them.
      refreshInFlight ??= refresher().finally(() => {
        refreshInFlight = null
      })
      const token = await refreshInFlight
      if (token) {
        original.headers.Authorization = `Bearer ${token}`
        return http(original)
      }
    }
    throw toApiError(error)
  },
)

function toApiError(error: AxiosError<ApiErrorBody>): ApiError {
  if (!error.response) {
    return new ApiError(0, 'network_error', 'Cannot reach the server. Check your connection.')
  }
  const { status, data } = error.response
  if (status === 429) {
    const wait = data?.retry_after ?? 60
    return new ApiError(status, 'rate_limited', `Too many requests. Try again in ${wait} seconds.`)
  }
  return new ApiError(
    status,
    data?.code ?? 'unknown_error',
    typeof data?.error === 'string'
      ? data.error
      : `The server answered with an error (HTTP ${status}).`,
    data?.details ?? null,
  )
}

/** Turn anything thrown into a message fit for the screen. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error) return error.message
  return 'Unexpected error'
}
