import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import { APIKeyProvider } from './context/APIKeyContext'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <APIKeyProvider>
      <App />
    </APIKeyProvider>
  </React.StrictMode>,
)
