import React, { useState } from 'react';
import { X, Search, Trash2, Clock, ChevronRight } from 'lucide-react';

export default function HistoryDrawer({ isOpen, onClose, history, onLoadItem, onDeleteItem, onClearAll }) {
  const [searchTerm, setSearchTerm] = useState('');

  if (!isOpen) return null;

  const filteredHistory = history.filter((item) =>
    item.topic.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="fixed inset-0 z-50 overflow-hidden backdrop-blur-sm bg-black/60 flex justify-end">
      <div className="w-full max-w-md bg-[#111111] border-l border-zinc-800 shadow-2xl h-full flex flex-col">
        <div className="p-5 border-b border-zinc-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-semibold text-zinc-100">History</h2>
            <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-zinc-900 text-zinc-400 border border-zinc-800">
              {history.length}
            </span>
          </div>

          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-900 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-4 border-b border-zinc-800">
          <div className="relative">
            <Search className="absolute left-3 top-2.5 w-4 h-4 text-zinc-500" />
            <input
              type="text"
              placeholder="Filter history..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-9 pr-4 py-2 bg-zinc-900 rounded-xl text-xs text-zinc-100 placeholder:text-zinc-500 border border-zinc-800 focus:border-zinc-600 outline-none"
            />
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-2.5">
          {filteredHistory.length === 0 ? (
            <div className="text-center py-12 text-zinc-500 text-xs">
              No saved research reports found.
            </div>
          ) : (
            filteredHistory.map((item) => {
              const dateStr = item.timestamp
                ? new Date(item.timestamp).toLocaleDateString(undefined, {
                    month: 'short',
                    day: 'numeric',
                    hour: '2-digit',
                    minute: '2-digit',
                  })
                : 'Recent';

              return (
                <div
                  key={item.id}
                  className="group relative p-3.5 rounded-xl bg-zinc-900/50 border border-zinc-800/80 hover:border-zinc-700 hover:bg-zinc-900 transition-colors cursor-pointer space-y-1.5"
                  onClick={() => {
                    onLoadItem(item);
                    onClose();
                  }}
                >
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-xs font-medium text-zinc-200 group-hover:text-white line-clamp-2 leading-snug">
                      {item.topic}
                    </h3>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteItem(item.id);
                      }}
                      className="p-1 text-zinc-500 hover:text-rose-400 opacity-0 group-hover:opacity-100 transition-opacity"
                      title="Delete record"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>

                  <div className="flex items-center justify-between text-[11px] text-zinc-500 font-mono">
                    <span className="flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      {dateStr}
                    </span>
                    <ChevronRight className="w-3.5 h-3.5 text-zinc-600 group-hover:text-zinc-300" />
                  </div>
                </div>
              );
            })
          )}
        </div>

        {history.length > 0 && (
          <div className="p-4 border-t border-zinc-800">
            <button
              onClick={onClearAll}
              className="w-full py-2 rounded-xl text-xs font-medium text-zinc-400 hover:text-rose-400 hover:bg-zinc-900 border border-zinc-800 transition-colors"
            >
              Clear history
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
