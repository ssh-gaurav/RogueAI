import React, { useState } from 'react';
import { Search, X, ArrowUp } from 'lucide-react';

const SUGGESTED_TOPICS = [
  'Quantum Computing breakthroughs in 2026',
  'AI-Powered Drug Discovery for Cancer Therapy',
  'Nuclear Fusion Energy commercial viability',
  'Autonomous AI Agents in Enterprise Software',
  'Next-gen Solid State Battery Technologies',
];

const RESEARCH_MODES = [
  { id: 'quick', label: 'Quick', desc: 'Fast synthesis' },
  { id: 'deep', label: 'Deep', desc: 'Adaptive planning & evaluation' },
  { id: 'advanced', label: 'Advanced', desc: 'Multi-round verification' },
];

export default function ResearchForm({ onSubmit, isLoading }) {
  const [topic, setTopic] = useState('');
  const [mode, setMode] = useState('deep');

  const handleSubmit = (e) => {
    e?.preventDefault();
    if (!topic.trim() || isLoading) return;
    onSubmit(topic.trim(), mode);
  };

  const handleChipClick = (selectedTopic) => {
    setTopic(selectedTopic);
    onSubmit(selectedTopic, mode);
  };

  return (
    <div className="w-full max-w-2xl mx-auto space-y-6">
      <form
        onSubmit={handleSubmit}
        className="rounded-2xl bg-[#141414] border border-zinc-800 focus-within:border-zinc-600 transition-colors p-3 shadow-lg"
      >
        <div className="flex items-center gap-2">
          <Search className="w-4 h-4 text-zinc-500 ml-2 shrink-0" />
          <input
            type="text"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Ask anything you want to research..."
            disabled={isLoading}
            maxLength={300}
            className="w-full py-2.5 px-1 bg-transparent text-zinc-100 placeholder:text-zinc-500 text-sm sm:text-base outline-none"
          />
          {topic && !isLoading && (
            <button
              type="button"
              onClick={() => setTopic('')}
              className="p-1.5 rounded-lg text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors"
              aria-label="Clear"
            >
              <X className="w-4 h-4" />
            </button>
          )}
          <button
            type="submit"
            disabled={!topic.trim() || isLoading}
            className="flex items-center justify-center w-9 h-9 rounded-xl bg-zinc-100 text-zinc-950 hover:bg-white disabled:opacity-30 disabled:cursor-not-allowed transition-all shrink-0"
            title="Start research"
          >
            <ArrowUp className="w-4 h-4" />
          </button>
        </div>

        <div className="mt-2.5 pt-2.5 border-t border-zinc-800/80 flex items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-1">
            {RESEARCH_MODES.map((m) => (
              <button
                key={m.id}
                type="button"
                disabled={isLoading}
                onClick={() => setMode(m.id)}
                title={m.desc}
                className={`px-2.5 py-1 rounded-lg font-medium transition-colors ${
                  mode === m.id
                    ? 'bg-zinc-800 text-zinc-100 border border-zinc-700'
                    : 'text-zinc-500 hover:text-zinc-300 border border-transparent'
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>
          <span className="font-mono text-[11px] text-zinc-600">
            {topic.length}/300
          </span>
        </div>
      </form>

      <div className="flex flex-wrap justify-center gap-2">
        {SUGGESTED_TOPICS.map((item, idx) => (
          <button
            key={idx}
            type="button"
            onClick={() => handleChipClick(item)}
            disabled={isLoading}
            className="px-3 py-1.5 rounded-full text-xs text-zinc-400 bg-zinc-900/70 border border-zinc-800/90 hover:border-zinc-700 hover:text-zinc-200 transition-colors"
          >
            {item}
          </button>
        ))}
      </div>
    </div>
  );
}
