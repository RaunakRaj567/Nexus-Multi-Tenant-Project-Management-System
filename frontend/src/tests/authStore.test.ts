import { describe, expect, it } from 'vitest'
import { useAuthStore } from '../store/authStore'

describe('authStore', () => {
  it('stores and clears authentication state', () => {
    const user = {
      id: 'u1',
      email: 'a@b.com',
      full_name: 'Alice',
      is_active: true,
      is_verified: true,
      created_at: new Date().toISOString(),
    }
    useAuthStore.getState().setAuth('acc', 'ref', user)
    expect(useAuthStore.getState().accessToken).toBe('acc')
    expect(useAuthStore.getState().user?.email).toBe('a@b.com')

    useAuthStore.getState().logout()
    expect(useAuthStore.getState().accessToken).toBeNull()
    expect(useAuthStore.getState().user).toBeNull()
  })
})
