import React, { useState } from 'react';

export default function AuditLogSelector({ logs = [], onRefresh }) {
  const [isOpen, setIsOpen] = useState(false);

  const formatDate = (dateString) => {
    if (!dateString) return 'Unknown';
    const date = new Date(dateString);
    return date.toLocaleDateString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  };

  const handleToggle = () => {
    const next = !isOpen;
    setIsOpen(next);
    if (next && onRefresh) {
      onRefresh();
    }
  };

  return (
    <div className="relative inline-block w-full">
      <button
        onClick={handleToggle}
        className="w-full bg-white border border-gray-300 rounded-lg px-4 py-2.5 text-left font-medium text-gray-900 hover:bg-gray-50 transition flex items-center justify-between"
      >
        <span className="flex items-center gap-2">
          <svg className="w-5 h-5 text-indigo-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          <span className="truncate">Audit Logs</span>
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

      {isOpen && (
        <div className="absolute top-full left-0 right-0 mt-2 bg-white border border-gray-300 rounded-lg shadow-lg z-20 max-h-80 overflow-y-auto">
          {logs.length === 0 ? (
            <div className="px-4 py-6 text-center">
              <p className="text-gray-500 text-sm">No audit logs found.</p>
            </div>
          ) : (
            <div className="divide-y divide-gray-200">
              {logs.map((log, idx) => (
                <div key={log.id || idx} className="px-4 py-2.5 text-left">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-gray-900 text-xs truncate">
                      {log.operation || 'query'}
                    </span>
                    <span
                      className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold ${
                        log.decision === 'allow' || log.decision === 'success'
                          ? 'bg-green-100 text-green-800'
                          : 'bg-red-100 text-red-800'
                      }`}
                    >
                      {log.decision || 'unknown'}
                    </span>
                  </div>
                  {log.reason && (
                    <p className="text-xs text-gray-600 mt-0.5 truncate">{log.reason}</p>
                  )}
                  <p className="text-xs text-gray-400 mt-0.5">
                    {log.role} • {formatDate(log.timestamp)}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {isOpen && (
        <div
          className="fixed inset-0 z-10"
          onClick={() => setIsOpen(false)}
        />
      )}
    </div>
  );
}
