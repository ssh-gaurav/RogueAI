import React, { useState, useEffect } from 'react';
import { Globe, FileSearch, ShieldCheck, FileText, Check, Loader2 } from 'lucide-react';

const PIPELINE_STEPS = [
  { id: 1, name: 'Plan & Search', icon: Globe },
  { id: 2, name: 'Gather Evidence', icon: FileSearch },
  { id: 3, name: 'Evaluate & Replan', icon: ShieldCheck },
  { id: 4, name: 'Synthesize', icon: FileText },
];

export default function LoadingPipeline({ topic, mode = 'deep', events = [], onCancel }) {
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const eventNames = events.map((e) => e.event);
  let currentStepIndex = 0;
  if (eventNames.includes('research.synthesis.started') || eventNames.includes('research.completed')) {
    currentStepIndex = 3;
  } else if (eventNames.includes('research.evaluation.completed') || eventNames.includes('research.plan.updated')) {
    currentStepIndex = 2;
  } else if (eventNames.includes('research.task.started') || eventNames.includes('research.source.discovered')) {
    currentStepIndex = 1;
  } else if (elapsedSeconds > 4 && events.length === 0) {
    currentStepIndex = 1;
  }

  const latestSummary = events.length > 0 ? events[events.length - 1].summary : 'Planning research tasks...';
  const progressPercentage = Math.min(
    Math.round(((currentStepIndex + 0.6) / PIPELINE_STEPS.length) * 100),
    95
  );

  return (
    <div className="w-full max-w-2xl mx-auto space-y-4">
      <div className="rounded-2xl bg-[#141414] border border-zinc-800 p-5 space-y-5">
        <div className="flex items-start justify-between gap-4">
          <div className="space-y-1 min-w-0">
            <div className="flex items-center gap-2 text-xs text-zinc-400">
              <Loader2 className="w-3.5 h-3.5 animate-spin text-zinc-300" />
              <span className="capitalize">{mode} research</span>
              <span>•</span>
              <span className="font-mono">{elapsedSeconds}s</span>
            </div>
            <h2 className="text-base font-medium text-zinc-100 truncate">
              {topic}
            </h2>
          </div>

          {onCancel && (
            <button
              type="button"
              onClick={onCancel}
              className="px-3 py-1.5 rounded-lg text-xs font-medium text-zinc-300 bg-zinc-900 border border-zinc-800 hover:bg-zinc-800 hover:text-white transition-colors shrink-0"
            >
              Cancel
            </button>
          )}
        </div>

        <div className="space-y-2">
          <div className="flex justify-between items-center text-xs text-zinc-400 gap-2">
            <span className="truncate">{latestSummary}</span>
            <span className="font-mono text-zinc-300 shrink-0">{progressPercentage}%</span>
          </div>
          <div className="w-full h-1.5 bg-zinc-900 rounded-full overflow-hidden">
            <div
              className="h-full bg-zinc-200 rounded-full transition-all duration-500 ease-out"
              style={{ width: `${progressPercentage}%` }}
            />
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-1">
          {PIPELINE_STEPS.map((step, idx) => {
            const IconComponent = step.icon;
            const isDone = idx < currentStepIndex;
            const isCurrent = idx === currentStepIndex;

            return (
              <div
                key={step.id}
                className={`p-3 rounded-xl border transition-colors ${
                  isCurrent
                    ? 'bg-zinc-900 border-zinc-700 text-zinc-100'
                    : isDone
                    ? 'bg-zinc-900/50 border-zinc-800 text-zinc-300'
                    : 'bg-transparent border-zinc-800/60 text-zinc-600'
                }`}
              >
                <div className="flex items-center justify-between mb-2">
                  <IconComponent className="w-3.5 h-3.5" />
                  {isDone && <Check className="w-3.5 h-3.5 text-zinc-300" />}
                  {isCurrent && <Loader2 className="w-3.5 h-3.5 animate-spin text-zinc-300" />}
                </div>
                <p className="text-xs font-medium">{step.name}</p>
              </div>
            );
          })}
        </div>
      </div>

      {events.length > 0 && (
        <div className="rounded-2xl bg-[#141414] border border-zinc-800/80 p-4 space-y-2">
          <div className="text-[11px] font-medium text-zinc-500">Activity</div>
          <div className="max-h-32 overflow-y-auto space-y-1.5 pr-1">
            {events.slice(-6).map((ev, i) => (
              <div key={i} className="flex items-center justify-between gap-2 text-xs text-zinc-400">
                <span className="truncate">{ev.summary}</span>
                <span className="text-[11px] font-mono text-zinc-600 shrink-0">{ev.event}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
