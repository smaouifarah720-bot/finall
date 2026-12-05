import axios, { type AxiosRequestConfig } from 'axios'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8001/api',
  timeout: 20_000,
})

function messages(value: unknown): string[] {
  if (typeof value === 'string') return [value]
  if (Array.isArray(value)) return value.flatMap(messages)
  if (value && typeof value === 'object') return Object.values(value).flatMap(messages)
  return []
}

export function errorMessage(error: unknown, fallback: string) {
  if (axios.isAxiosError(error)) {
    return messages(error.response?.data).join(' ') || fallback
  }
  return error instanceof Error ? error.message : fallback
}

export function httpStatus(error: unknown) {
  return axios.isAxiosError(error) ? error.response?.status : undefined
}

export function saveFile(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export function attachmentFilename(header: string | undefined, fallback: string) {
  const encoded = header?.match(/filename\*=utf-8''([^;]+)/i)?.[1]
  if (encoded) {
    try { return decodeURIComponent(encoded) } catch { return fallback }
  }
  return header?.match(/filename="([^"]+)"/i)?.[1] ?? fallback
}

export type RequestOptions = AxiosRequestConfig
