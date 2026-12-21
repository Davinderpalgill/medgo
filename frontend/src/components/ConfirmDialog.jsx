import { createContext, useCallback, useContext, useRef, useState } from 'react'
import Modal from './Modal'

const ConfirmContext = createContext(() => Promise.resolve(false))

/** `const confirm = useConfirm(); if (await confirm({ title, message, confirmLabel })) ...` — an in-app dialog, never the browser's. */
export const useConfirm = () => useContext(ConfirmContext)

export function ConfirmProvider({ children }) {
  const [ask, setAsk] = useState(null)
  const resolver = useRef(null)

  const confirm = useCallback((options) => new Promise((resolve) => {
    resolver.current = resolve
    setAsk(typeof options === 'string' ? { message: options } : options)
  }), [])

  const answer = (value) => {
    resolver.current?.(value)
    resolver.current = null
    setAsk(null)
  }

  return (
    <ConfirmContext.Provider value={confirm}>
      {children}
      {ask && (
        <Modal title={ask.title || 'Are you sure?'} onClose={() => answer(false)}>
          <div className="form">
            <p>{ask.message}</p>
            <div className="modal-actions">
              <button className="btn" onClick={() => answer(false)}>{ask.cancelLabel || 'Cancel'}</button>
              <button className={`btn ${ask.danger === false ? 'btn-primary' : 'btn-danger'}`} autoFocus onClick={() => answer(true)}>
                {ask.confirmLabel || 'Yes, remove'}
              </button>
            </div>
          </div>
        </Modal>
      )}
    </ConfirmContext.Provider>
  )
}
