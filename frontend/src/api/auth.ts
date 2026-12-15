import { apiRequest } from './client'
import type {
  LoginData,
  UserOut,
} from '@/types/muse'

export const authApi = {
  login: (username: string, password: string) =>
    apiRequest<LoginData>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  loginOptions: () => apiRequest<{ passwordless: boolean }>('/api/auth/login-options'),
  passwordlessLogin: () =>
    apiRequest<LoginData>('/api/auth/passwordless-login', { method: 'POST' }),
  me: () => apiRequest<UserOut>('/api/auth/me'),
  changePassword: (oldPassword: string, newPassword: string) =>
    apiRequest<{ changed: boolean }>('/api/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
    }),
  createTicket: (purpose: 'ws' | 'download' = 'ws') =>
    apiRequest<{ ticket: string; purpose: string; expires_in_seconds: number }>('/api/auth/ticket', {
      method: 'POST',
      body: JSON.stringify({ purpose }),
    }),
}
