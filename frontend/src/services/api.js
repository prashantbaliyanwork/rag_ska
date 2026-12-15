import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8003'

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  withCredentials: true,
})

/**
 * Request interceptor: Add Authorization header to all requests
 */
api.interceptors.request.use(
  (config) => {
    console.debug(`[API Request] ${config.method.toUpperCase()} ${config.url}`)
    return config
  },
  (error) => {
    console.error('[API Request Error]', error.message)
    return Promise.reject(error)
  }
)

/**
 * Response interceptor: Handle errors with structured format
 */
api.interceptors.response.use(
  (response) => {
    console.debug(`[API Response] ${response.status} ${response.config.url}`)
    return response
  },
  (error) => {
    let structuredError

    if (error.response) {
      const status = error.response.status
      const data = error.response.data

      if (status === 401) {
        structuredError = {
          status: 401,
          message: 'Invalid API key',
          type: 'auth',
        }
      } else if (status === 403) {
        structuredError = {
          status: 403,
          message: 'Access denied',
          type: 'auth',
        }
      } else if (status === 500) {
        structuredError = {
          status: 500,
          message: 'Server error',
          type: 'server',
        }
      } else if (status >= 400 && status < 500) {
        structuredError = {
          status: status,
          message: data?.message || data?.detail || 'Client error',
          type: 'server',
        }
      } else {
        structuredError = {
          status: status,
          message: data?.message || data?.detail || 'Server error',
          type: 'server',
        }
      }

      console.error(`[API Error] ${status} ${error.config.url}`, data)
    } else if (error.request) {
      structuredError = {
        status: 0,
        message: 'Connection error. Check that the backend is running.',
        type: 'network',
      }
      console.error('[API Network Error] No response from server', error.message)
    } else {
      structuredError = {
        status: 0,
        message: 'Network error: ' + (error.message || 'Unknown error'),
        type: 'network',
      }
      console.error('[API Setup Error]', error.message)
    }

    return Promise.reject(structuredError)
  }
)

/**
 * Chat service: Handle chat operations
 */
export const chatService = {
  async sendMessage(apiKey, sessionId, question) {
    try {
      const payload = {
        question,
        session_id: sessionId,
      }

      const response = await api.post('/api/v1/chat/', payload, {
        headers: {
          'Authorization': `Bearer ${apiKey}`,
        },
      })

      return response.data
    } catch (error) {
      throw error
    }
  },
}

/**
 * Session service: Handle session operations
 */
export const sessionService = {
  async listSessions(apiKey) {
    try {
      const response = await api.get('/api/v1/sessions', {
        headers: {
          'Authorization': `Bearer ${apiKey}`,
        },
      })

      return response.data || []
    } catch (error) {
      throw error
    }
  },

  async getSession(apiKey, sessionId) {
    try {
      const response = await api.get(`/api/v1/sessions/${sessionId}`, {
        headers: {
          'Authorization': `Bearer ${apiKey}`,
        },
      })

      return response.data
    } catch (error) {
      throw error
    }
  },

  async deleteSession(apiKey, sessionId) {
    try {
      const response = await api.delete(`/api/v1/sessions/${sessionId}`, {
        headers: {
          'Authorization': `Bearer ${apiKey}`,
        },
      })

      return response.data
    } catch (error) {
      throw error
    }
  },
}

/**
 * Legacy function-style exports for backward compatibility
 */

export const sendMessage = async (apiKey, question, sessionId = null) => {
  return chatService.sendMessage(apiKey, sessionId, question)
}

export const getSession = async (apiKey, sessionId) => {
  return sessionService.getSession(apiKey, sessionId)
}

export const deleteSession = async (apiKey, sessionId) => {
  return sessionService.deleteSession(apiKey, sessionId)
}

export const listSessions = async (apiKey) => {
  return sessionService.listSessions(apiKey)
}

export const listAuditLogs = async (apiKey, limit = 50) => {
  const response = await api.get(`/api/v1/sessions/audit-logs?limit=${limit}`, {
    headers: {
      'Authorization': `Bearer ${apiKey}`,
    },
  })
  return response.data || []
}

/**
 * Validates API key format
 */
export const validateAPIKeyFormat = (apiKey) => {
  if (!apiKey || typeof apiKey !== 'string') {
    return false
  }
  const trimmed = apiKey.trim()
  return trimmed.length > 0 && (trimmed.startsWith('hr_') || trimmed.startsWith('finance_'))
}

/**
 * Validates API key by making a test call to backend
 */
export const validateAPIKey = async (apiKey) => {
  try {
    await sessionService.listSessions(apiKey)
    return true
  } catch (error) {
    if (error.status === 401) {
      return false
    }
    throw error
  }
}

/**
 * Error handler utility
 */
export const getErrorMessage = (error) => {
  if (error.status === 401) {
    return 'Invalid credentials. Please try again.'
  }
  if (error.status === 403) {
    return 'Access denied. You do not have permission to access this resource.'
  }
  if (error.status === 404) {
    return 'Resource not found.'
  }
  if (error.status >= 500) {
    return 'Server error. Try again later.'
  }
  if (error.type === 'network') {
    return 'Connection error. Check that the backend is running.'
  }
  return error.message || 'An unknown error occurred.'
}

export default api
