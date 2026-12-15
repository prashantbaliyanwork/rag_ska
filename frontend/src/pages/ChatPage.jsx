import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import ChatComponent from '../components/ChatComponent'
import SessionSelector from '../components/SessionSelector'
import AuditLogSelector from '../components/AuditLogSelector'
import { useAPIKey } from '../context/APIKeyContext'
import { sendMessage, listSessions, getSession, listAuditLogs, getErrorMessage } from '../services/api'

export default function ChatPage() {
  const navigate = useNavigate()
  const { apiKey, logout } = useAPIKey()

  // State management
  const [messages, setMessages] = useState([])
  const [sessions, setSessions] = useState([])
  const [currentSessionId, setCurrentSessionId] = useState(() => localStorage.getItem('lastSessionId'))
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState(null)
  const [citations, setCitations] = useState([])
  const [auditLogs, setAuditLogs] = useState([])
  const [isSettingsOpen, setIsSettingsOpen] = useState(false)
  const [theme, setTheme] = useState(() => localStorage.getItem('theme') || 'light')

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    localStorage.setItem('theme', theme)
  }, [theme])

  // Redirect if not authenticated
  useEffect(() => {
    if (!apiKey) {
      navigate('/login', { replace: true })
    }
  }, [apiKey, navigate])

  const fetchAuditLogs = async () => {
    try {
      const data = await listAuditLogs(apiKey)
      setAuditLogs(data)
    } catch (err) {
      console.error('[ChatPage] Error fetching audit logs:', err)
    }
  }

  // Fetch sessions on mount and auto-load the most recent session
  useEffect(() => {
    if (apiKey) {
      fetchSessions(true)
      fetchAuditLogs()
    }
  }, [apiKey])

  /**
   * Load sessions from backend API
   * This populates the session list in the sidebar
   */
  const fetchSessions = async (autoSelectLatest = false) => {
    try {
      setError(null)
      const data = await listSessions(apiKey)
      setSessions(data)
      if (autoSelectLatest && data.length > 0) {
        const savedId = localStorage.getItem('lastSessionId')
        const target = data.find((s) => s.session_id === savedId) || data[0]
        await handleSelectSession(target.session_id)
      }
    } catch (err) {
      const errorMsg = getErrorMessage(err)
      console.error('[ChatPage] Error fetching sessions:', err)
      setError(errorMsg)
    }
  }

  /**
   * Send a message to the backend API
   * Appends user message and assistant response to chat history
   * Updates session ID if new session is created
   */
  const handleSendMessage = async (query) => {
    if (!query.trim()) return

    setError(null)
    setIsLoading(true)

    try {
      // Add user message to chat immediately
      const userMessage = {
        sender: 'User',
        text: query,
        timestamp: new Date(),
      }
      setMessages((prev) => [...prev, userMessage])

      // Send to backend API
      const response = await sendMessage(apiKey, query, currentSessionId)

      // Update session ID if new session created
      if (response.session_id && !currentSessionId) {
        setCurrentSessionId(response.session_id)
        localStorage.setItem('lastSessionId', response.session_id)
      }

      // Add assistant message with response and citations
      const assistantMessage = {
        sender: 'Assistant',
        text: response.answer || response.response || 'No response received',
        citations: Array.isArray(response.citations) ? response.citations : [],
        timestamp: new Date(),
      }
      setMessages((prev) => [...prev, assistantMessage])

      // Refresh sessions list to reflect new/updated session
      await fetchSessions()
    } catch (err) {
      const errorMsg = getErrorMessage(err)
      console.error('[ChatPage] Error sending message:', err)
      setError(errorMsg)

      // Add error message to chat
      const errorMessage = {
        sender: 'System',
        text: `Error: ${errorMsg}`,
        timestamp: new Date(),
      }
      setMessages((prev) => [...prev, errorMessage])
    } finally {
      setIsLoading(false)
    }
  }

  /**
   * Load an existing session's conversation history
   * Fetches the session from backend and populates chat messages
   */
  const handleSelectSession = async (sessionId) => {
    try {
      setError(null)
      setIsLoading(true)

      // Fetch session history from backend
      const session = await getSession(apiKey, sessionId)

      // Set current session ID
      setCurrentSessionId(sessionId)
      localStorage.setItem('lastSessionId', sessionId)

      // Load messages from session history
      const loadedMessages = []
      if (session.conversation_history && Array.isArray(session.conversation_history)) {
        session.conversation_history.forEach((turn) => {
          // Add user query
          loadedMessages.push({
            sender: 'User',
            text: turn.user_query || turn.question || turn.query,
            timestamp: turn.timestamp,
          })
          // Add agent answer
          loadedMessages.push({
            sender: 'Assistant',
            text: turn.agent_answer || turn.answer || turn.response,
            citations: Array.isArray(turn.citations) ? turn.citations : [],
            timestamp: turn.timestamp,
          })
        })
      }
      setMessages(loadedMessages)

      // Load citations from most recent turn if available
      if (session.conversation_history && session.conversation_history.length > 0) {
        const lastTurn = session.conversation_history[session.conversation_history.length - 1]
        if (lastTurn.citations && Array.isArray(lastTurn.citations)) {
          setCitations(lastTurn.citations)
        } else {
          setCitations([])
        }
      }
    } catch (err) {
      const errorMsg = getErrorMessage(err)
      console.error('[ChatPage] Error loading session:', err)
      setError(errorMsg)
    } finally {
      setIsLoading(false)
    }
  }

  /**
   * Create a new session by clearing current state
   */
  const handleCreateNewSession = () => {
    setCurrentSessionId(null)
    setMessages([])
    setCitations([])
    setError(null)
  }

  /**
   * Logout: clear API key and redirect to login
   */
  const handleLogout = () => {
    logout()
    navigate('/login', { replace: true })
  }

  // Guard: Don't render if not authenticated
  if (!apiKey) {
    return null
  }

  return (
    <div className="flex h-screen bg-gray-50 dark:bg-gray-900">
      {/* Sidebar with session management */}
      <div className="w-64 bg-white dark:bg-gray-800 border-r border-gray-200 dark:border-gray-700 p-4 flex flex-col">
        <div className="mb-4">
          <h2 className="text-lg font-bold text-gray-900 dark:text-gray-100">RAG Assistant</h2>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">Conversations</p>
        </div>

        {/* Session & Audit Log Selectors */}
        <div className="flex-1 mb-4 space-y-3">
          <SessionSelector
            sessions={sessions}
            onSelectSession={handleSelectSession}
            onCreateNew={handleCreateNewSession}
          />
          <AuditLogSelector
            logs={auditLogs}
            onRefresh={fetchAuditLogs}
          />
        </div>

        {/* Settings & Logout buttons */}
        <div className="space-y-2">
          <button
            onClick={() => setIsSettingsOpen(true)}
            className="w-full bg-gray-100 hover:bg-gray-200 dark:bg-gray-700 dark:hover:bg-gray-600 text-gray-800 dark:text-gray-100 font-medium py-2 px-4 rounded-lg transition flex items-center justify-center gap-2"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
            Settings
          </button>

          <button
            onClick={handleLogout}
            className="w-full bg-red-50 hover:bg-red-100 dark:bg-red-900/30 dark:hover:bg-red-900/50 text-red-700 dark:text-red-300 font-medium py-2 px-4 rounded-lg transition flex items-center justify-center gap-2"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
            </svg>
            Logout
          </button>
        </div>

        {/* Settings Modal */}
        {isSettingsOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
            <div className="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl shadow-xl w-full max-w-sm p-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100">Settings</h3>
                <button
                  onClick={() => setIsSettingsOpen(false)}
                  className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
                >
                  ✕
                </button>
              </div>
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                    Theme
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <button
                      onClick={() => setTheme('light')}
                      className={`py-2 px-3 rounded-lg border text-sm font-medium transition ${
                        theme === 'light'
                          ? 'border-indigo-600 bg-indigo-50 text-indigo-700'
                          : 'border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700'
                      }`}
                    >
                      ☀️ Light
                    </button>
                    <button
                      onClick={() => setTheme('dark')}
                      className={`py-2 px-3 rounded-lg border text-sm font-medium transition ${
                        theme === 'dark'
                          ? 'border-indigo-500 bg-indigo-900/40 text-indigo-200'
                          : 'border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700'
                      }`}
                    >
                      🌙 Dark
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Main content area */}
      <div className="flex-1 flex flex-col">
        {/* Chat component with messages and input */}
        <div className="flex-1 overflow-hidden">
          <ChatComponent
            messages={messages}
            onSendMessage={handleSendMessage}
            isLoading={isLoading}
            error={error}
          />
        </div>
      </div>
    </div>
  )
}
