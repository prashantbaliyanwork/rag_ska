import React from 'react';

export default function ErrorHandler({ error = null, type = 'server' }) {
  if (!error) return null;

  const getErrorIcon = () => {
    switch (type) {
      case 'auth':
        return (
          <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
            <path fillRule="evenodd" d="M5 9V7a5 5 0 0110 0v2a2 2 0 012 2v5a2 2 0 01-2 2H5a2 2 0 01-2-2v-5a2 2 0 012-2zm8-2v2H7V7a3 3 0 016 0z" clipRule="evenodd" />
          </svg>
        );
      case 'network':
        return (
          <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
            <path fillRule="evenodd" d="M17.778 8.222c-4.296-4.296-11.26-4.296-15.556 0A1 1 0 01.808 6.808c5.076-5.077 13.308-5.077 18.384 0a1 1 0 01-1.414 1.414zM14.95 11.05a7 7 0 00-9.9 0 1 1 0 01-1.414-1.414 9 9 0 0112.728 0 1 1 0 01-1.414 1.414zM12.12 13.88a3 3 0 00-4.242 0 1 1 0 01-1.415-1.415 5 5 0 017.072 0 1 1 0 01-1.415 1.415zM9 16a1 1 0 110-2 1 1 0 010 2z" clipRule="evenodd" />
          </svg>
        );
      default:
        return (
          <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
            <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z" clipRule="evenodd" />
          </svg>
        );
    }
  };

  const getErrorColors = () => {
    switch (type) {
      case 'auth':
        return {
          container: 'bg-red-50 border-red-200',
          text: 'text-red-800',
          icon: 'text-red-600',
        };
      case 'network':
        return {
          container: 'bg-orange-50 border-orange-200',
          text: 'text-orange-800',
          icon: 'text-orange-600',
        };
      default:
        return {
          container: 'bg-red-50 border-red-200',
          text: 'text-red-800',
          icon: 'text-red-600',
        };
    }
  };

  const colors = getErrorColors();
  const errorMessage = typeof error === 'string' ? error : error?.message || 'An error occurred';

  return (
    <div className={`border rounded-lg p-4 ${colors.container}`}>
      <div className="flex items-start gap-3">
        <div className={`flex-shrink-0 mt-0.5 ${colors.icon}`}>
          {getErrorIcon()}
        </div>
        <div className="flex-1 min-w-0">
          <h3 className={`font-semibold text-sm ${colors.text}`}>
            {type === 'auth' && 'Authentication Error'}
            {type === 'network' && 'Connection Error'}
            {type === 'server' && 'Server Error'}
          </h3>
          <p className={`text-sm mt-1 ${colors.text}`}>
            {errorMessage}
          </p>
          {type === 'auth' && (
            <p className={`text-xs mt-2 opacity-75 ${colors.text}`}>
              Invalid credentials. Please try again with a valid API key.
            </p>
          )}
          {type === 'network' && (
            <p className={`text-xs mt-2 opacity-75 ${colors.text}`}>
              Check your internet connection and try again.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
