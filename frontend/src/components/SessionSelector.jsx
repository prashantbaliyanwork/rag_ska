import React, { useState } from 'react';

export default function SessionSelector({ sessions = [], onSelectSession, onCreateNew }) {
  const [isOpen, setIsOpen] = useState(false);

  const formatDate = (dateString) => {
    if (!dateString) return 'Unknown';
    const date = new Date(dateString);
    return date.toLocaleDateString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  };

  const handleSelectSession = (sessionId) => {
    onSelectSession(sessionId);
    setIsOpen(false);
  };

  const handleCreateNew = () => {
    onCreateNew();
    setIsOpen(false);
  };

  return (
    <div className="relative inline-block w-full">
      {/* Dropdown Button */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full bg-white border border-gray-300 rounded-lg px-4 py-2.5 text-left font-medium text-gray-900 hover:bg-gray-50 transition flex items-center justify-between"
      >
        <span className="flex items-center gap-2">
          <svg className="w-5 h-5 text-indigo-600" fill="currentColor" viewBox="0 0 20 20">
            <path d="M5 9a2 2 0 100-4 2 2 0 000 4zm0 2a4 4 0 00-4 4v2h16v-2a4 4 0 00-4-4H5zm10 0h3V7h-3v4zm-9-6h3V1H6v4z"></path>
          </svg>
          <span className="truncate">Sessions</span>
        </span>
        <svg
          className={`w-5 h-5 text-gray-400 transition transform ${isOpen ? 'rotate-180' : ''}`}
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 14l-7 7m0 0l-7-7m7 7V3" />
        </svg>
      </button>

      {/* Dropdown Menu */}
      {isOpen && (
        <div className="absolute top-full left-0 right-0 mt-2 bg-white border border-gray-300 rounded-lg shadow-lg z-10 max-h-96 overflow-y-auto">
          {/* Create New Button */}
          <button
            onClick={handleCreateNew}
            className="w-full text-left px-4 py-3 hover:bg-indigo-50 transition border-b border-gray-200 flex items-center gap-3 text-indigo-600 font-medium"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
            </svg>
            New Session
          </button>

          {/* Sessions List */}
          {sessions.length === 0 ? (
            <div className="px-4 py-8 text-center">
              <p className="text-gray-500 text-sm">No sessions yet. Create one to get started.</p>
            </div>
          ) : (
            <div className="divide-y divide-gray-200">
              {sessions.map((session) => (
                <button
                  key={session.session_id}
                  onClick={() => handleSelectSession(session.session_id)}
                  className="w-full text-left px-4 py-3 hover:bg-gray-50 transition"
                >
                  <div className="flex items-start justify-between">
                    <div className="flex-1 min-w-0">
                      <p className="font-medium text-gray-900 text-sm truncate">
                        {session.title || `Session ${session.session_id.slice(0, 8)}`}
                      </p>
                      <p className="text-xs text-gray-500 mt-0.5 truncate">
                        {session.session_id.slice(0, 8)} • {formatDate(session.created_at)}
                      </p>
                    </div>
                    {session.turn_count !== undefined && (
                      <div className="ml-2 flex-shrink-0">
                        <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-semibold bg-gray-100 text-gray-800">
                          {session.turn_count} turn{session.turn_count !== 1 ? 's' : ''}
                        </span>
                      </div>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Overlay to close dropdown */}
      {isOpen && (
        <div
          className="fixed inset-0 z-0"
          onClick={() => setIsOpen(false)}
        />
      )}
    </div>
  );
}
