import request from './request'
import type { SessionPayload, User } from '../types'

export interface SendCodePayload {
  email?: string
  phone?: string
  scene?: string
  [key: string]: unknown
}

export const sendCode = (data: SendCodePayload) => request.post('/auth/send-code', data)
export const register = (data: Record<string, unknown>) => request.post('/auth/register', data)
export const loginEmailCode = (data: Record<string, unknown>) =>
  request.post<SessionPayload>('/auth/login/email-code', data)
export const loginPhoneCode = (data: Record<string, unknown>) =>
  request.post<SessionPayload>('/auth/login/phone-code', data)
export const loginPassword = (data: Record<string, unknown>) =>
  request.post<SessionPayload>('/auth/login/password', data)
export const getMe = () => request.get<User>('/auth/me')
