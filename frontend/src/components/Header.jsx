import React from 'react';
import { History, RotateCcw } from 'lucide-react';
import HealthStatus from './HealthStatus';

export default function Header({ apiBaseUrl, onOpenHistory, historyCount, onNewResearch }) {
  return (
    <header className="sticky top-0 z-30 backdrop-blur-md bg-[#0a0a0a]/85 border-b border-zinc-800/80 px-4 lg:px-8 py-3">
      <div className="max-w-5xl mx-auto flex items-center justify-between">
        <button
          type="button"
          className="flex items-center gap-2.5 text-left group"
          onClick={onNewResearch}
        >
          <span className="w-6 h-6 rounded-md bg-zinc-100 text-zinc-950 flex items-center justify-center text-xs font-bold tracking-tight">
            R
          </span>
          <span className="text-base font-semibold tracking-tight text-zinc-100 group-hover:text-white transition-colors">
            RogueAI
          </span>
        </button>

        <div className="flex items-center gap-2">
          <HealthStatus apiBaseUrl={apiBaseUrl} />

          <button
            onClick={onNewResearch}
            className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-zinc-400 hover:text-zinc-100 hover:bg-zinc-900 transition-colors"
            title="New research"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>New</span>
          </button>

          <button
            onClick={onOpenHistory}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium text-zinc-300 bg-zinc-900 border border-zinc-800 hover:bg-zinc-800 hover:text-white transition-colors"
          >
            <History className="w-3.5 h-3.5 text-zinc-400" />
            <span className="hidden sm:inline">History</span>
            {historyCount > 0 && (
              <span className="px-1.5 py-0.2 rounded text-[10px] font-medium bg-zinc-800 text-zinc-300">
                {historyCount}
              </span>
            )}
          </button>
        </div>
      </div>
    </header>
  );
}
