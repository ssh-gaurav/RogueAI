import React, { useState, useEffect } from 'react';
import { Activity, AlertCircle, CheckCircle2 } from 'lucide-react';

export default function HealthStatus({ apiBaseUrl }) {
  const [status, setStatus] = useState('checking'); // 'healthy', 'error', 'checking'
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
    <div 
      className="flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium glass-panel border border-slate-700/50 shadow-sm cursor-pointer hover:bg-slate-800/80 transition-colors"
      title={details ? `Service: ${details.service} v${details.version} (${details.environment})` : 'Backend status'}
      onClick={checkHealth}
    >
      {status === 'checking' && (
        <>
          <span className="w-2 h-2 rounded-full bg-amber-400 animate-ping" />
          <span className="text-amber-300">Checking API...</span>
        </>
      )}
      {status === 'healthy' && (
        <>
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
          </span>
          <span className="text-emerald-400 font-mono">Backend Online</span>
        </>
      )}
      {status === 'error' && (
        <>
          <span className="w-2 h-2 rounded-full bg-rose-500" />
          <span className="text-rose-400">Offline</span>
        </>
      )}
    </div>
  );
}
