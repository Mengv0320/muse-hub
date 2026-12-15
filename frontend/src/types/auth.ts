export interface UserOut {
  id: number
  username: string
  role: 'admin' | 'member'
}
export interface LoginData {
  access_token: string
  token_type: string
  user: UserOut
}
