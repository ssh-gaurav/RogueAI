import React, { useState, useEffect } from 'react';

export default function HealthStatus({ apiBaseUrl }) {
  const [status, setStatus] = useState('checking');
  const [details, setDetails] = useState(null);

  const checkHealth = async () => {
    try {
      const res = await fetch(`${apiBaseUrl}/api/health`);
      if (res.ok) {
        const data = await res.json();
        setStatus('healthy');
        setDetails(data);
      } else {
        setStatus('error');
      }
    } catch {
      setStatus('error');
    }
  };

  useEffect(() => {
    checkHealth();
    const interval = setInterval(checkHealth, 30000);
    return () => clearInterval(interval);
  }, [apiBaseUrl]);

  return (
    <button
      type="button"
      onClick={checkHealth}
      title={details ? `${details.service} v${details.version}` : 'Server status'}
      className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-xs text-zinc-400 hover:text-zinc-200 hover:bg-zinc-900 transition-colors"
    >
      <span
        className={`w-1.5 h-1.5 rounded-full ${
          status === 'healthy'
            ? 'bg-emerald-500'
            : status === 'checking'
            ? 'bg-zinc-500 animate-pulse'
            : 'bg-rose-500'
        }`}
      />
      <span className="hidden sm:inline">
        {status === 'healthy' ? 'Online' : status === 'checking' ? 'Connecting' : 'Offline'}
      </span>
    </button>
  );
}
