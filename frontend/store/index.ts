/**
 * Zustand store for authentication and user state
 */
import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { User, AuthToken } from '@/types'

interface AuthState {
  user: User | null
  token: string | null
  isLoading: boolean
  error: string | null
  isAuthenticated: boolean

  setUser: (user: User | null) => void
  setToken: (token: string | null) => void
  setIsLoading: (loading: boolean) => void
  setError: (error: string | null) => void
  logout: () => void
  clearError: () => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null,
      token: null,
      isLoading: false,
      error: null,
      isAuthenticated: false,

      setUser: (user) =>
        set({
          user,
          isAuthenticated: !!user,
        }),

      setToken: (token) =>
        set({
          token,
        }),

      setIsLoading: (isLoading) =>
        set({
          isLoading,
        }),

      setError: (error) =>
        set({
          error,
        }),

      logout: () =>
        set({
          user: null,
          token: null,
          isAuthenticated: false,
          error: null,
        }),

      clearError: () =>
        set({
          error: null,
        }),
    }),
    {
      name: 'auth-store',
      partialize: (state) => ({
        token: state.token,
        user: state.user,
      }),
    }
  )
)

// ============================================
// UI STATE STORE
// ============================================
interface UIState {
  sidebarOpen: boolean
  currentRole: string
  currentPage: string
  notifications: Notification[]

  setSidebarOpen: (open: boolean) => void
  setCurrentRole: (role: string) => void
  setCurrentPage: (page: string) => void
  addNotification: (notification: Notification) => void
  removeNotification: (id: string) => void
}

export interface Notification {
  id: string
  title: string
  message: string
  type: 'success' | 'error' | 'info' | 'warning'
  timestamp: number
}

export const useUIStore = create<UIState>()((set) => ({
  sidebarOpen: true,
  currentRole: 'super_admin',
  currentPage: 'dashboard',
  notifications: [],

  setSidebarOpen: (open) =>
    set({
      sidebarOpen: open,
    }),

  setCurrentRole: (role) =>
    set({
      currentRole: role,
    }),

  setCurrentPage: (page) =>
    set({
      currentPage: page,
    }),

  addNotification: (notification) =>
    set((state) => {
      const next = state.notifications.filter(
        (n) => !(n.title === notification.title && n.message === notification.message && n.type === notification.type)
      )
      return {
        notifications: [...next, notification].slice(-4),
      }
    }),

  removeNotification: (id) =>
    set((state) => ({
      notifications: state.notifications.filter((n) => n.id !== id),
    })),
}))

// ============================================
// DATA STORE
// ============================================
interface DataState {
  dashboardData: any | null
  talentData: any | null
  financeData: any | null

  setDashboardData: (data: any) => void
  setTalentData: (data: any) => void
  setFinanceData: (data: any) => void
}

export const useDataStore = create<DataState>()((set) => ({
  dashboardData: null,
  talentData: null,
  financeData: null,

  setDashboardData: (data) =>
    set({
      dashboardData: data,
    }),

  setTalentData: (data) =>
    set({
      talentData: data,
    }),

  setFinanceData: (data) =>
    set({
      financeData: data,
    }),
}))
