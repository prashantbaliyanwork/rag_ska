import { useNavigate } from 'react-router-dom'
import { useState } from 'react'
import LoginComponent from '../components/LoginComponent'
import ErrorHandler from '../components/ErrorHandler'
import { useAPIKey } from '../context/APIKeyContext'
import { validateAPIKeyFormat } from '../services/api'

export default function LoginPage() {
  const navigate = useNavigate()
  const { login } = useAPIKey()
  const [error, setError] = useState(null)
  const [isValidating, setIsValidating] = useState(false)

  const handleSubmit = async (apiKey) => {
    setError(null)

    // Validate format only: non-empty, starts with hr_ or finance_
    if (!validateAPIKeyFormat(apiKey)) {
      setError('Invalid API key format. Must start with hr_ or finance_ and be non-empty.')
      return
    }

    // For now, skip backend validation and just log in
    // The backend will validate when the first API call is made
    try {
      setIsValidating(true)
      // Store API key in context (memory only, never localStorage)
      login(apiKey)
      // Redirect to chat
      navigate('/chat', { replace: true })
    } catch (err) {
      setError('Failed to log in. Please try again.')
    } finally {
      setIsValidating(false)
    }
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <LoginComponent 
          onSubmit={handleSubmit} 
          error={error}
          isLoading={isValidating}
        />
      </div>
    </div>
  )
}
