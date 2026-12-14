import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import ChatComponent from '../components/ChatComponent'
import CitationDisplay from '../components/CitationDisplay'
import SessionSelector from '../components/SessionSelector'
import { useAPIKey } from '../context/APIKeyContext'
import { sendMessage, listSessions, getSession, getErrorMessage } from '../services/api'

export default function ChatPage() {
  const navigate = useNavigate()
  const { apiKey, logout } = useAPIKey()

  // State management
  const [messages, setMessages] = useState([])
  const [sessions, setSessions] = useState([])
  const [currentSessionId, setCurrentSessionId] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState(null)
  const [citations, setCitations] = useState([])

  // Redirect if not authenticated
  useEffect(() => {
    if (!apiKey) {
      navigate('/login', { replace: true })
    }
  }, [apiKey, navigate])

  // Fetch sessions on mount
  useEffect(() => {
    if (apiKey) {
      fetchSessions()
    }
  }, [apiKey])

  /**
   * Load sessions from backend API
   * This populates the session list in the sidebar
   */
  const fetchSessions = async () => {
    try {
      setError(null)
      const data = await listSessions(apiKey)
      setSessions(data)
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
      }

      // Add assistant message with response
      const assistantMessage = {
        sender: 'Assistant',
        text: response.answer || response.response || 'No response received',
        timestamp: new Date(),
      }
      setMessages((prev) => [...prev, assistantMessage])

      // Store citations for display
      if (response.citations && Array.isArray(response.citations)) {
        setCitations(response.citations)
      } else {
        setCitations([])
      }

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
    <div className="flex h-screen bg-gray-50">
      {/* Sidebar with session management */}
      <div className="w-64 bg-white border-r border-gray-200 p-4 flex flex-col">
        <div className="mb-4">
          <h2 className="text-lg font-bold text-gray-900">RAG Assistant</h2>
          <p className="text-xs text-gray-500 mt-1">Conversations</p>
        </div>

        {/* Session Selector: list of user's sessions */}
        <div className="flex-1 mb-4 overflow-hidden">
          <SessionSelector
            sessions={sessions}
            onSelectSession={handleSelectSession}
            onCreateNew={handleCreateNewSession}
          />
        </div>

        {/* Logout button: clears API key and redirects to login */}
        <button
          onClick={handleLogout}
          className="w-full bg-red-50 hover:bg-red-100 text-red-700 font-medium py-2 px-4 rounded-lg transition flex items-center justify-center gap-2"
        >
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
          </svg>
          Logout
        </button>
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

        {/* Citations display panel at bottom */}
        {messages.length > 0 && (
          <div className="border-t border-gray-200 bg-white p-4 max-h-48 overflow-y-auto">
            {citations.length > 0 ? (
              <CitationDisplay citations={citations} />
            ) : (
              <div className="text-sm text-gray-500">
                Citations will appear here when available
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
