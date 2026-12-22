import { createContext, useContext } from 'react'

export interface NotificationSocketContextValue {
  isConnected: boolean
}

export const NotificationSocketContext = createContext<NotificationSocketContextValue>({
  isConnected: false,
})

export function useNotificationSocket() {
  return useContext(NotificationSocketContext)
}
