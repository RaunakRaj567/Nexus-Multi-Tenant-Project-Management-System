import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { User } from '../types'

interface AuthState {
  accessToken: string | null
  refreshToken: string | null
  user: User | null
  activeWorkspaceId: string | null
  isDemo: boolean
  setAuth: (accessToken: string, refreshToken: string, user: User, isDemo?: boolean) => void
  setTokens: (accessToken: string, refreshToken: string) => void
  setActiveWorkspaceId: (workspaceId: string | null) => void
  logout: () => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      user: null,
      activeWorkspaceId: null,
      isDemo: false,
      setAuth: (accessToken, refreshToken, user, isDemo = false) =>
        set({ accessToken, refreshToken, user, isDemo }),
      setTokens: (accessToken, refreshToken) =>
        set({ accessToken, refreshToken }),
      setActiveWorkspaceId: (activeWorkspaceId) => set({ activeWorkspaceId }),
      logout: () =>
        set({
          accessToken: null,
          refreshToken: null,
          user: null,
          activeWorkspaceId: null,
          isDemo: false,
        }),
    }),
    {
      name: 'nexus-auth-storage',
    },
  ),
)
