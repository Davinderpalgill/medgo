import { useState } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { HOME, useAuth } from '../auth/AuthContext'

/** First sign-in: the person chooses their own password using the setup link they were sent. */
export default function SetPassword() {
  const { user, setup } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [email, setEmail] = useState(params.get('email') || '')
  const [code, setCode] = useState(params.get('code') || '')
  const [password, setPassword] = useState('')
  const [again, setAgain] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to={HOME[user.role]} replace />

  const submit = async (e) => {
    e.preventDefault()
    if (password !== again) { setError('The two passwords do not match.'); return }
    setBusy(true)
    setError('')
    try {
      const u = await setup(email.trim(), code.trim(), password)
      navigate(HOME[u.role], { replace: true })
    } catch (err) {
      setError(err.data?.password?.[0] || err.message)
      setBusy(false)
    }
  }

  return (
    <div className="login">
      <form className="card login-card" onSubmit={submit}>
        <h1 className="brand brand-lg">MedGO</h1>
        <p className="muted">Welcome. Choose a password to finish setting up your account.</p>
        <label className="field"><span>Email</span>
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username"
            autoCapitalize="none" required />
        </label>
        {!params.get('code') && (
          <label className="field"><span>Setup code</span>
            <input value={code} onChange={(e) => setCode(e.target.value)} autoCapitalize="none" required
              placeholder="From your setup link" />
          </label>
        )}
        <label className="field"><span>New password</span>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
            autoComplete="new-password" minLength={8} required autoFocus />
        </label>
        <label className="field"><span>Repeat password</span>
          <input type="password" value={again} onChange={(e) => setAgain(e.target.value)}
            autoComplete="new-password" required />
        </label>
        {error && <div className="form-error" role="alert">{error}</div>}
        <button className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Set password and sign in'}</button>
        <Link to="/login" className="back-link center">Back to sign in</Link>
      </form>
    </div>
  )
}
