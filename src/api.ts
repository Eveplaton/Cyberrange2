import { message } from 'antd'

export interface ApiResp<T = unknown> {
  code: number
  message: string
  data: T
}

/** 统一请求封装：带 Cookie、统一错误提示。2xx 返回信封（含 code 1001 重名等业务码），非 2xx 抛错并提示。 */
export async function api<T = unknown>(path: string, options: RequestInit = {}): Promise<ApiResp<T>> {
  const res = await fetch(path, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  let body: ApiResp<T> = { code: res.status, message: res.statusText, data: null as unknown as T }
  try {
    body = (await res.json()) as ApiResp<T>
  } catch {
    /* 非 JSON 响应，保持默认 */
  }
  if (!res.ok) {
    message.error(body.message || `请求失败（${res.status}）`)
    throw new Error(body.message || String(res.status))
  }
  return body
}

export async function upload<T = unknown>(path: string, file: File): Promise<ApiResp<T>> {
  const fd = new FormData()
  fd.append('file', file)
  const res = await fetch(path, { method: 'POST', credentials: 'include', body: fd })
  let body: ApiResp<T> = { code: res.status, message: res.statusText, data: null as unknown as T }
  try {
    body = (await res.json()) as ApiResp<T>
  } catch {
    /* ignore */
  }
  if (!res.ok) {
    message.error(body.message || `请求失败（${res.status}）`)
    throw new Error(body.message || String(res.status))
  }
  return body
}
