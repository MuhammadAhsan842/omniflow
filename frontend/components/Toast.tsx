/**
 * Toast Notification Component
 */
'use client'

import React, { useEffect } from 'react'
import { useUIStore } from '@/store'
import clsx from 'clsx'
import {
  CheckCircleIcon,
  ExclamationTriangleIcon,
  InformationCircleIcon,
  XCircleIcon,
} from '@heroicons/react/24/outline'

const TOAST_ICONS = {
  success: CheckCircleIcon,
  error: XCircleIcon,
  warning: ExclamationTriangleIcon,
  info: InformationCircleIcon,
}

const TOAST_COLORS = {
  success: 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300',
  error: 'bg-rose-500/20 border-rose-500/40 text-rose-300',
  warning: 'bg-amber-500/20 border-amber-500/40 text-amber-300',
  info: 'bg-blue-500/20 border-blue-500/40 text-blue-300',
}

export const ToastContainer: React.FC = () => {
  const { notifications, removeNotification } = useUIStore()

  return (
    <div className="fixed bottom-6 right-6 flex flex-col gap-2 pointer-events-none z-[999] max-w-[360px]">
      {notifications.map((notification) => (
        <Toast
          key={notification.id}
          notification={notification}
          onClose={() => removeNotification(notification.id)}
        />
      ))}
    </div>
  )
}

interface ToastProps {
  notification: any
  onClose: () => void
}

const Toast: React.FC<ToastProps> = ({ notification, onClose }) => {
  const Icon = TOAST_ICONS[notification.type as keyof typeof TOAST_ICONS]

  useEffect(() => {
    const timer = setTimeout(onClose, 4000)
    return () => clearTimeout(timer)
  }, [onClose])

  return (
    <div
      className={clsx(
        'flex items-start gap-3 p-4 rounded-lg border backdrop-blur-sm',
        'pointer-events-auto animate-in slide-in-from-right',
        TOAST_COLORS[notification.type as keyof typeof TOAST_COLORS]
      )}
    >
      <Icon className="w-5 h-5 flex-shrink-0 mt-0.5" />
      <div className="flex-1 min-w-0">
        <div className="font-semibold text-sm">{notification.title}</div>
        <div className="text-12px opacity-90">{notification.message}</div>
      </div>
      <button
        onClick={onClose}
        className="flex-shrink-0 opacity-50 hover:opacity-100 transition-opacity"
      >
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M18 6L6 18M6 6l12 12"/></svg>
      </button>
    </div>
  )
}
