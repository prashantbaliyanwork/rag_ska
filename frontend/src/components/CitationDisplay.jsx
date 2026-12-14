import React, { useState } from 'react';

export default function CitationDisplay({ citations = [] }) {
  const [expandedIndex, setExpandedIndex] = useState(null);

  if (!citations || citations.length === 0) {
    return (
      <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
        <p className="text-blue-700 text-sm">No citations available</p>
      </div>
    );
  }

  const toggleExpand = (index) => {
    setExpandedIndex(expandedIndex === index ? null : index);
  };

  return (
    <div className="space-y-3">
      <h3 className="font-semibold text-gray-900 text-sm flex items-center gap-2">
        <svg className="w-4 h-4 text-indigo-600" fill="currentColor" viewBox="0 0 20 20">
          <path d="M9 2a1 1 0 000 2h2a1 1 0 100-2H9z"></path>
          <path fillRule="evenodd" d="M4 5a2 2 0 012-2 1 1 0 000-2 4 4 0 00-4 4v9a4 4 0 004 4h12a4 4 0 004-4V5a1 1 0 000-2 2 2 0 00-2 2v12H4V5z" clipRule="evenodd"></path>
        </svg>
        Source Documents ({citations.length})
      </h3>

      <div className="space-y-2">
        {citations.map((citation, index) => (
          <div key={index} className="bg-white border border-gray-200 rounded-lg overflow-hidden hover:border-indigo-300 transition">
            <button
              onClick={() => toggleExpand(index)}
              className="w-full text-left px-4 py-3 hover:bg-gray-50 transition flex items-start justify-between"
            >
              <div className="flex-1 min-w-0">
                <p className="font-medium text-gray-900 text-sm truncate">
                  {citation.document}
                </p>
                <div className="flex items-center gap-2 mt-1 flex-wrap">
                  {citation.section && (
                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-indigo-100 text-indigo-800">
                      {citation.section}
                    </span>
                  )}
                  {citation.version && (
                    <span className="text-xs text-gray-500">
                      v{citation.version}
                    </span>
                  )}
                </div>
              </div>

              {citation.preview && (
                <svg
                  className={`w-5 h-5 text-gray-400 flex-shrink-0 ml-2 transition transform ${
                    expandedIndex === index ? 'rotate-180' : ''
                  }`}
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 14l-7 7m0 0l-7-7m7 7V3" />
                </svg>
              )}
            </button>

            {/* Preview Section */}
            {citation.preview && expandedIndex === index && (
              <div className="border-t border-gray-200 bg-gray-50 px-4 py-3">
                <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-wrap break-words">
                  {citation.preview}
                </p>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
