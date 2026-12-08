import React from "react";

export default function Wordmark({ light = false }) {
  return (
    <span className={`wordmark${light ? " wordmark-light" : ""}`}>
      <svg className="wordmark-mark" viewBox="0 0 32 32" aria-hidden="true">
        <rect x="5" y="3.5" width="15.5" height="23" rx="1.4" fill="none" stroke="currentColor" strokeWidth="1.6" />
        <path d="M15.5 3.5H22l5 5v16.6c0 .8-.6 1.4-1.4 1.4H15.5" fill="none" stroke="currentColor" strokeWidth="1.6" />
        <path d="M22 3.5V8.5h5" fill="none" stroke="currentColor" strokeWidth="1.6" />
        <path d="M9 13h8.2M9 17h8.2M9 21h5.2" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
      </svg>
      <span>EventScribe AI</span>
    </span>
  );
}
