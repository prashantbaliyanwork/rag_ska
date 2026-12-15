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
    <div className="space-y-2.5">
      <h3 className="font-semibold text-gray-700 text-xs flex items-center gap-1.5">
        <svg className="w-4 h-4 text-indigo-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
        </svg>
        Document Citations:
      </h3>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        {citations.map((citation, index) => (
          <div
            key={index}
            className="bg-white border border-gray-200 rounded-lg p-3 hover:border-indigo-300 transition"
          >
            <p className="font-medium text-indigo-700 text-sm truncate">
              {citation.document || citation.document_name}
            </p>
            <div className="flex items-center justify-between gap-2 mt-1 text-xs text-gray-500">
              <span className="truncate">
                {(citation.section || citation.section_title) ? `Section: ${citation.section || citation.section_title}` : ''}
              </span>
              {citation.version && (
                <span className="font-mono flex-shrink-0">
                  {citation.version.startsWith('v') ? citation.version : `v${citation.version}`}
                </span>
              )}
            </div>
            {citation.preview && (
              <div className="mt-2 bg-gray-50 border border-gray-200 rounded px-2.5 py-2">
                <p className="text-xs italic text-gray-600 line-clamp-3">
                  "{citation.preview}"
                </p>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
