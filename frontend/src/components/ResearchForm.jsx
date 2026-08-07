import React, { useState } from 'react';
import { Search, Sparkles, X, ArrowRight, Compass, Terminal, ShieldCheck, Zap } from 'lucide-react';

const SUGGESTED_TOPICS = [
  { topic: "Quantum Computing breakthroughs in 2026", category: "Physics & Tech" },
  { topic: "AI-Powered Drug Discovery for Cancer Therapy", category: "Biotech" },
  { topic: "Nuclear Fusion Energy commercial viability", category: "Energy" },
  { topic: "Autonomous AI Agents in Enterprise Software", category: "AI & Tech" },
  { topic: "Next-gen Solid State Battery Technologies", category: "Hardware" },
];

export default function ResearchForm({ onSubmit, isLoading }) {
  const [topic, setTopic] = useState('');

  const handleSubmit = (e) => {
    e?.preventDefault();
    if (!topic.trim() || isLoading) return;
    onSubmit(topic.trim());
  };

  const handleChipClick = (selectedTopic) => {
    setTopic(selectedTopic);
    onSubmit(selectedTopic);
  };

  return (
    <div className="w-full max-w-4xl mx-auto space-y-6">
      
      {/* Search Input Card */}
      <div className="relative group">
        <div className="absolute -inset-0.5 bg-gradient-to-r from-indigo-500 via-purple-500 to-cyan-500 rounded-2xl blur opacity-30 group-hover:opacity-60 transition duration-500"></div>
        
        <form onSubmit={handleSubmit} className="relative glass-panel rounded-2xl p-3 sm:p-4 border border-slate-700/60 shadow-2xl">
          <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
            
            <div className="relative flex-1 flex items-center">
              <Search className="absolute left-4 w-5 h-5 text-indigo-400 pointer-events-none" />
              <input
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder="What complex topic do you want to research? e.g. Quantum AI algorithms"
                disabled={isLoading}
                maxLength={300}
                className="w-full pl-12 pr-10 py-3.5 bg-slate-900/90 rounded-xl text-slate-100 placeholder:text-slate-500 text-sm sm:text-base border border-slate-800 focus:border-indigo-500/80 focus:ring-2 focus:ring-indigo-500/20 outline-none transition-all"
              />
              {topic && !isLoading && (
                <button
                  type="button"
                  onClick={() => setTopic('')}
                  className="absolute right-3 p-1 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-slate-200 transition-colors"
                >
                  <X className="w-4 h-4" />
                </button>
              )}
            </div>

            <button
              type="submit"
              disabled={!topic.trim() || isLoading}
              className="flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-semibold text-sm text-white bg-gradient-to-r from-indigo-600 via-indigo-500 to-purple-600 hover:from-indigo-500 hover:to-purple-500 disabled:opacity-50 disabled:cursor-not-allowed shadow-lg shadow-indigo-600/30 hover:shadow-indigo-600/50 transition-all duration-200"
            >
              <Sparkles className="w-4 h-4 animate-spin-slow" />
              <span>Deep Research</span>
              <ArrowRight className="w-4 h-4" />
            </button>

          </div>

          <div className="mt-3 px-2 flex items-center justify-between text-xs text-slate-400">
            <span className="flex items-center gap-1.5 text-slate-400">
              <Zap className="w-3.5 h-3.5 text-indigo-400" />
              Powered by Multi-Agent Tavily & LLM Reasoning
            </span>
            <span className="font-mono text-[11px] text-slate-500">
              {topic.length}/300 chars
            </span>
          </div>
        </form>
      </div>

      {/* Quick Topic Chips */}
      <div className="space-y-2.5">
        <div className="flex items-center gap-2 text-xs font-semibold text-slate-400 uppercase tracking-wider px-1">
          <Compass className="w-3.5 h-3.5 text-purple-400" />
          <span>Suggested Research Queries</span>
        </div>

        <div className="flex flex-wrap gap-2">
          {SUGGESTED_TOPICS.map((item, idx) => (
            <button
              key={idx}
              onClick={() => handleChipClick(item.topic)}
              disabled={isLoading}
              className="group flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-medium text-slate-300 bg-slate-800/60 border border-slate-700/50 hover:bg-slate-800 hover:border-indigo-500/40 hover:text-indigo-200 transition-all duration-200 shadow-sm"
            >
              <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 group-hover:bg-indigo-500/20">
                {item.category}
              </span>
              <span>{item.topic}</span>
            </button>
          ))}
        </div>
      </div>

    </div>
  );
}
