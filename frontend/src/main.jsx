import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { AuthProvider } from './auth/AuthContext'
import { ConfirmProvider } from './components/ConfirmDialog'
import { NotificationsProvider } from './notifications/NotificationsContext'
import './styles/app.css'

// All alerts live inside MedGO. An earlier build asked browsers for system notifications; clear any
// service worker and push subscription it left behind so those browsers stop showing them.
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.getRegistrations().then((registrations) => registrations.forEach(async (r) => {
    try { await (await r.pushManager.getSubscription())?.unsubscribe() } catch { /* nothing to remove */ }
    r.unregister()
  })).catch(() => {})
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <NotificationsProvider>
          <ConfirmProvider>
            <App />
          </ConfirmProvider>
        </NotificationsProvider>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
