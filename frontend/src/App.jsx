import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import { useAPIKey } from './context/APIKeyContext'
import LoginPage from './pages/LoginPage'
import ChatPage from './pages/ChatPage'

/**
 * ProtectedRoute: Ensures only authenticated users can access chat
 * If no API key is present, redirect to /login
 */
function ProtectedRoute({ children }) {
  const { apiKey } = useAPIKey()

  if (!apiKey) {
    return <Navigate to="/login" replace />
  }

  return children
}

/**
 * Main App component with React Router
 * Routes:
 *   /login - Login page (APIKeyContext.login stores key in memory only)
 *   /chat - Chat page (protected route, requires valid API key)
 *   / - Default route redirects to /chat (or /login if not authenticated)
 *   /* - Catch-all redirects to /chat
 */
export default function App() {
  return (
    <Router>
      <Routes>
        {/* Login page - no authentication required */}
        <Route path="/login" element={<LoginPage />} />
        
        {/* Chat page - protected, redirects to /login if not authenticated */}
        <Route
          path="/chat"
          element={
            <ProtectedRoute>
              <ChatPage />
            </ProtectedRoute>
          }
        />
        
        {/* Default route - navigate to /chat (ProtectedRoute will redirect to /login if needed) */}
        <Route path="/" element={<Navigate to="/chat" replace />} />
        
        {/* Catch-all route - navigate to /chat */}
        <Route path="*" element={<Navigate to="/chat" replace />} />
      </Routes>
    </Router>
  )
}
