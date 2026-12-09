/**
 * Shapes shared by every API module.
 * Mirrors backend app/core/pagination.py and app/core/exceptions.py.
 */

export interface Page<T> {
  items: T[]
  total: number
  page: number
  size: number
  pages: number
}

export interface PageQuery {
  page?: number
  size?: number
}

export interface ValidationIssue {
  loc: (string | number)[]
  msg: string
  type: string
}

/**
 * Every error the API returns (SRS API-ERR-001):
 *   { "error": "Account locked. Contact admin.", "code": "account_locked" }
 * 400 validation errors add `details` (one issue per field); 429 adds `retry_after` (seconds).
 */
export interface ApiErrorBody {
  error: string
  code: string
  details?: unknown
  retry_after?: number
}
