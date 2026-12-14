import React, { createContext, useState, useCallback, useEffect } from 'react'

export const APIKeyContext = createContext()

export function APIKeyProvider({ children }) {
  const [apiKey, setApiKey] = useState(null)
  const [isAuthenticated, setIsAuthenticated] = useState(false)

  // Load API key from cookie on mount
  useEffect(() => {
    const storedKey = getCookie('apiKey')
    if (storedKey) {
      setApiKey(storedKey)
      setIsAuthenticated(true)
    }
  }, [])

  const login = useCallback((key) => {
    setApiKey(key)
    setIsAuthenticated(true)
    // Store in cookie (expires in 7 days, survives browser close)
    setCookie('apiKey', key, 7)
  }, [])

  const logout = useCallback(() => {
    setApiKey(null)
    setIsAuthenticated(false)
    // Clear cookie
    deleteCookie('apiKey')
  }, [])

  const value = {
    apiKey,
    isAuthenticated,
    login,
    logout,
  }

  return (
    <APIKeyContext.Provider value={value}>
      {children}
    </APIKeyContext.Provider>
  )
}

export function useAPIKey() {
  const context = React.useContext(APIKeyContext)
  if (!context) {
    throw new Error('useAPIKey must be used within APIKeyProvider')
  }
  return context
}

// Cookie utility functions
function setCookie(name, value, days = 7) {
  const date = new Date()
  date.setTime(date.getTime() + days * 24 * 60 * 60 * 1000)
  const expires = `expires=${date.toUTCString()}`
  
  // Use Secure flag in production, SameSite=Lax for CSRF protection
  const isProduction = window.location.protocol === 'https:'
  const secure = isProduction ? 'Secure;' : ''
  
  document.cookie = `${name}=${encodeURIComponent(value)};${expires};path=/;${secure}SameSite=Lax`
}

function getCookie(name) {
  const nameEQ = `${name}=`
  const cookies = document.cookie.split(';')
  
  for (let cookie of cookies) {
    cookie = cookie.trim()
    if (cookie.indexOf(nameEQ) === 0) {
      return decodeURIComponent(cookie.substring(nameEQ.length))
    }
  }
  
  return null
}

function deleteCookie(name) {
  setCookie(name, '', -1)
}
