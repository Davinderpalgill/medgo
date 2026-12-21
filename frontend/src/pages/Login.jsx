import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { HOME, useAuth } from '../auth/AuthContext'

export default function Login() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [needsSetup, setNeedsSetup] = useState(false)

  if (user) return <Navigate to={HOME[user.role]} replace />

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    setNeedsSetup(false)
    try {
      const u = await login(email.trim(), password)
      navigate(location.state?.from?.pathname || HOME[u.role], { replace: true })
    } catch (err) {
      if (err.data?.code === 'password_not_set') setNeedsSetup(true)
      setError(err.status === 401 ? 'Wrong email or password.' : err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login">
      <form className="card login-card" onSubmit={submit}>
        <h1 className="brand brand-lg">MedGO</h1>
        <p className="muted">Hospital task assignment</p>
        <label className="field">
          <span>Email</span>
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username"
            autoCapitalize="none" required autoFocus />
        </label>
        <label className="field">
          <span>Password</span>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password" required />
        </label>
        {error && <div className="form-error" role="alert">{error}</div>}
        <button className="btn btn-primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
        <Link to={`/setup${needsSetup && email ? `?email=${encodeURIComponent(email.trim())}` : ''}`}
          className={needsSetup ? 'btn' : 'back-link center'}>
          {needsSetup ? 'Set my password' : 'First time here? Set your password'}
        </Link>
      </form>
    </div>
  )
}
