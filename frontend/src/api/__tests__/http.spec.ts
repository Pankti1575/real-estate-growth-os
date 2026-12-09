import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { afterEach, describe, expect, it } from 'vitest'

import { ApiError, http, readCookie } from '../http'

/** Run a request through the real interceptors against a fake server answer. */
async function callWith(
  url: string,
  answer: { status: number; data: unknown },
): Promise<{ error: unknown; sent: InternalAxiosRequestConfig | null }> {
  let sent: InternalAxiosRequestConfig | null = null
  try {
    await http.post(
      url,
      {},
      {
        adapter: async (config) => {
          sent = config
          throw new AxiosError('fail', 'ERR', config, null, {
            ...answer,
            statusText: '',
            headers: {},
            config: { ...config, headers: new AxiosHeaders() },
          })
        },
      },
    )
    return { error: null, sent }
  } catch (error) {
    return { error, sent }
  }
}

describe('http client', () => {
  afterEach(() => {
    document.cookie = 'csrf_token=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/'
  })

  it('turns the SRS error body into an ApiError', async () => {
    const { error } = await callWith('/projects', {
      status: 403,
      data: { error: 'Account locked. Contact admin.', code: 'account_locked' },
    })

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).message).toBe('Account locked. Contact admin.')
    expect((error as ApiError).code).toBe('account_locked')
  })

  it('maps 400 validation details to field errors', async () => {
    const { error } = await callWith('/projects', {
      status: 400,
      data: {
        error: 'Validation failed',
        code: 'validation_error',
        details: [{ loc: ['body', 'rera_number'], msg: 'Field required', type: 'missing' }],
      },
    })

    expect((error as ApiError).fieldErrors()).toEqual({ rera_number: 'Field required' })
  })

  it('explains rate limiting in plain words', async () => {
    const { error } = await callWith('/projects', {
      status: 429,
      data: { error: 'Rate limit exceeded', code: 'rate_limited', retry_after: 12 },
    })

    expect((error as ApiError).message).toBe('Too many requests. Try again in 12 seconds.')
  })

  it('sends the CSRF header only on refresh and logout', async () => {
    document.cookie = 'csrf_token=abc123; path=/'
    expect(readCookie('csrf_token')).toBe('abc123')

    const refresh = await callWith('/auth/refresh', { status: 401, data: {} })
    const other = await callWith('/projects', { status: 404, data: {} })

    expect(refresh.sent?.headers['X-CSRF-Token']).toBe('abc123')
    expect(other.sent?.headers['X-CSRF-Token']).toBeUndefined()
  })
})
