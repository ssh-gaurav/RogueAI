import React from 'react';
import { Cpu, History, Sparkles, RefreshCw, Zap } from 'lucide-react';
import HealthStatus from './HealthStatus';

export default function Header({ apiBaseUrl, onOpenHistory, historyCount, onNewResearch }) {
  return (
    <header className="sticky top-0 z-30 backdrop-blur-xl bg-[#0B0F19]/80 border-b border-slate-800/80 px-4 lg:px-8 py-3 transition-all">
      <div className="max-w-7xl mx-auto flex items-center justify-between">
        
        {/* Logo & Brand */}
        <div 
          className="flex items-center gap-3 cursor-pointer group"
          onClick={onNewResearch}
        >
          <div className="relative p-2.5 rounded-xl bg-gradient-to-tr from-indigo-600 via-indigo-500 to-purple-600 shadow-lg shadow-indigo-500/25 group-hover:shadow-indigo-500/40 transition-all duration-300">
            <Cpu className="w-5 h-5 text-white animate-pulse-glow" />
            <div className="absolute -top-1 -right-1">
              <span className="flex h-2.5 w-2.5">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-cyan-400 opacity-75"></span>
                <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-cyan-500"></span>
              </span>
            </div>
          </div>

          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-extrabold tracking-tight text-white font-sans group-hover:text-indigo-300 transition-colors">
                Rogue<span className="gradient-text">AI</span>
              </h1>
              <span className="px-2 py-0.5 text-[10px] uppercase tracking-wider font-semibold rounded-full bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
                Deep Research v1.0
              </span>
            </div>
            <p className="text-xs text-slate-400 hidden sm:block">
              Multi-Agent Autonomous Intelligence Engine
            </p>
          </div>
        </div>

        {/* Right Action Bar */}
        <div className="flex items-center gap-3">
          <HealthStatus apiBaseUrl={apiBaseUrl} />

          <button
            onClick={onNewResearch}
            className="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-slate-300 hover:text-white glass-panel hover:bg-slate-800/80 transition-all"
            title="Start new research"
          >
            <RefreshCw className="w-3.5 h-3.5 text-indigo-400" />
            <span>New Research</span>
          </button>

          <button
            onClick={onOpenHistory}
            className="relative flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-medium text-slate-200 bg-slate-800/90 border border-slate-700/60 hover:bg-slate-700/80 hover:border-slate-600 transition-all shadow-sm"
          >
            <History className="w-4 h-4 text-purple-400" />
            <span className="hidden sm:inline">History</span>
            {historyCount > 0 && (
              <span className="ml-0.5 px-1.5 py-0.2 rounded-full text-[10px] font-bold bg-indigo-600 text-white shadow-sm">
                {historyCount}
              </span>
            )}
          </button>
        </div>

      </div>
    </header>
  );
}
