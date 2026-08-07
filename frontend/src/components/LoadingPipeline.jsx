import React, { useState, useEffect } from 'react';
import { Globe, FileSearch, ShieldCheck, Brain, CheckCircle2, Loader2, Sparkles, AlertCircle } from 'lucide-react';

const PIPELINE_STEPS = [
  {
    id: 1,
    name: 'Web Intelligence Search',
    agent: 'Search Agent',
    icon: Globe,
    color: 'text-cyan-400',
    bgColor: 'bg-cyan-500/10',
    borderColor: 'border-cyan-500/30',
    description: 'Scanning live internet databases and Tavily search index...',
  },
  {
    id: 2,
    name: 'Content Extraction',
    agent: 'Scraper Agent',
    icon: FileSearch,
    color: 'text-indigo-400',
    bgColor: 'bg-indigo-500/10',
    borderColor: 'border-indigo-500/30',
    description: 'Scraping target articles, raw text, and empirical datasets...',
  },
  {
    id: 3,
    name: 'Critical Analysis',
    agent: 'Critic Agent',
    icon: ShieldCheck,
    color: 'text-purple-400',
    bgColor: 'bg-purple-500/10',
    borderColor: 'border-purple-500/30',
    description: 'Fact-checking claims, evaluating source reliability & bias...',
  },
  {
    id: 4,
    name: 'Synthesis & Generation',
    agent: 'Synthesis Agent',
    icon: Brain,
    color: 'text-emerald-400',
    bgColor: 'bg-emerald-500/10',
    borderColor: 'border-emerald-500/30',
    description: 'Compiling structured report with citations and executive takeaways...',
  },
];

export default function LoadingPipeline({ topic }) {
  const [currentStepIndex, setCurrentStepIndex] = useState(0);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  // Timer tick
  useEffect(() => {
    const timer = setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  // Step progression animation based on elapsed time
  useEffect(() => {
    if (elapsedSeconds > 4 && currentStepIndex === 0) setCurrentStepIndex(1);
    if (elapsedSeconds > 12 && currentStepIndex === 1) setCurrentStepIndex(2);
    if (elapsedSeconds > 24 && currentStepIndex === 2) setCurrentStepIndex(3);
  }, [elapsedSeconds, currentStepIndex]);

  const progressPercentage = Math.min(
    Math.round(((currentStepIndex + 0.6) / PIPELINE_STEPS.length) * 100),
    95
  );

  return (
    <div className="w-full max-w-4xl mx-auto space-y-6">
      
      {/* Top Banner Card */}
      <div className="glass-panel rounded-2xl p-6 border border-slate-700/60 shadow-2xl relative overflow-hidden">
        
        {/* Animated Background Pulse */}
        <div className="absolute top-0 right-0 w-96 h-96 bg-indigo-500/10 rounded-full blur-3xl -z-10 pointer-events-none animate-pulse"></div>

        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-6 border-b border-slate-800">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="flex h-2 w-2 relative">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-indigo-400 opacity-75"></span>
                <span className="relative inline-flex rounded-full h-2 w-2 bg-indigo-500"></span>
              </span>
              <span className="text-xs font-semibold text-indigo-400 uppercase tracking-widest">
                Autonomous Research In Progress
              </span>
            </div>
            <h2 className="text-xl font-bold text-slate-100 line-clamp-1">
              "{topic}"
            </h2>
          </div>

          {/* Time Counter Badge */}
          <div className="flex items-center gap-3">
            <div className="px-3.5 py-1.5 rounded-xl bg-slate-900/80 border border-slate-800 flex items-center gap-2">
              <Loader2 className="w-4 h-4 text-indigo-400 animate-spin" />
              <span className="text-xs font-mono text-slate-300">
                Elapsed: <strong className="text-white">{elapsedSeconds}s</strong>
              </span>
            </div>
          </div>
        </div>

        {/* Progress Bar */}
        <div className="pt-6 space-y-2">
          <div className="flex justify-between items-center text-xs">
            <span className="text-slate-400 font-medium">Pipeline Completion</span>
            <span className="font-mono text-indigo-400 font-bold">{progressPercentage}%</span>
          </div>
          <div className="w-full h-2 bg-slate-900 rounded-full overflow-hidden p-0.5 border border-slate-800">
            <div
              className="h-full bg-gradient-to-r from-cyan-500 via-indigo-500 to-purple-500 rounded-full transition-all duration-700 ease-out"
              style={{ width: `${progressPercentage}%` }}
            ></div>
          </div>
        </div>

      </div>

      {/* Agents Flow Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {PIPELINE_STEPS.map((step, idx) => {
          const IconComponent = step.icon;
          const isDone = idx < currentStepIndex;
          const isCurrent = idx === currentStepIndex;
          const isPending = idx > currentStepIndex;

          return (
            <div
              key={step.id}
              className={`p-4 rounded-xl border transition-all duration-300 ${
                isCurrent
                  ? `${step.bgColor} ${step.borderColor} shadow-lg ring-1 ring-indigo-500/50 scale-[1.02]`
                  : isDone
                  ? 'bg-slate-900/40 border-emerald-500/20 opacity-90'
                  : 'bg-slate-900/20 border-slate-800/60 opacity-40'
              }`}
            >
              <div className="flex items-center justify-between mb-3">
                <div className={`p-2 rounded-lg ${step.bgColor} ${step.color}`}>
                  <IconComponent className="w-4 h-4" />
                </div>
                {isDone && <CheckCircle2 className="w-4 h-4 text-emerald-400" />}
                {isCurrent && <Loader2 className="w-4 h-4 text-indigo-400 animate-spin" />}
              </div>

              <div className="space-y-1">
                <span className="text-[10px] uppercase font-bold text-slate-500 tracking-wider">
                  Step 0{step.id} • {step.agent}
                </span>
                <h3 className={`text-xs font-bold ${isCurrent ? 'text-white' : 'text-slate-300'}`}>
                  {step.name}
                </h3>
                <p className="text-[11px] text-slate-400 line-clamp-2 leading-relaxed pt-1">
                  {step.description}
                </p>
              </div>
            </div>
          );
        })}
      </div>

    </div>
  );
}
