import React, { useState, useEffect, useRef } from 'react';
import Header from './components/Header';
import ResearchForm from './components/ResearchForm';
import LoadingPipeline from './components/LoadingPipeline';
import ReportViewer from './components/ReportViewer';
import HistoryDrawer from './components/HistoryDrawer';
import { AlertTriangle, Sparkles, RefreshCw, Cpu, CheckCircle2 } from 'lucide-react';

const API_KEY = "myresearchapikey123";

// Determine backend URL
const isLocalhost = 
  window.location.hostname === 'localhost' || 
  window.location.hostname === '127.0.0.1';

const API_BASE_URL = isLocalhost 
  ? 'http://127.0.0.1:8000' 
  : 'https://mulit-agent-researcher.onrender.com';

export default function App() {
  const [topic, setTopic] = useState('');
  const [researchMode, setResearchMode] = useState('deep');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [reportData, setReportData] = useState(null);
  const [streamEvents, setStreamEvents] = useState([]);
  const [activeResearchId, setActiveResearchId] = useState(null);
  const [history, setHistory] = useState([]);
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);
  const abortControllerRef = useRef(null);

  // Load history from localStorage on mount
  useEffect(() => {
    try {
      const saved = localStorage.getItem('rogueai_research_history');
      if (saved) {
        setHistory(JSON.parse(saved));
      }
    } catch (e) {
      console.error('Failed to load history:', e);
    }
  }, []);

  // Save item to history
  const saveToHistory = (data) => {
    const newItem = {
      id: Date.now().toString(),
      timestamp: new Date().toISOString(),
      topic: data.topic,
      reportData: data,
    };
    const updated = [newItem, ...history.filter(h => h.topic !== data.topic)].slice(0, 25);
    setHistory(updated);
    try {
      localStorage.setItem('rogueai_research_history', JSON.stringify(updated));
    } catch (e) {
      console.error('Failed to save history:', e);
    }
  };

  // Delete history item
  const handleDeleteHistoryItem = (id) => {
    const updated = history.filter(h => h.id !== id);
    setHistory(updated);
    localStorage.setItem('rogueai_research_history', JSON.stringify(updated));
  };

  // Clear all history
  const handleClearHistory = () => {
    setHistory([]);
    localStorage.removeItem('rogueai_research_history');
  };

  // Handle research execution with real-time SSE streaming
  const handleResearch = async (searchTopic, mode = researchMode) => {
    if (!searchTopic) return;

    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    const controller = new AbortController();
    abortControllerRef.current = controller;

    setTopic(searchTopic);
    setResearchMode(mode);
    setIsLoading(true);
    setError(null);
    setReportData(null);
    setStreamEvents([]);
    setActiveResearchId(null);

    try {
      const response = await fetch(`${API_BASE_URL}/api/research/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-API-Key': API_KEY,
        },
        body: JSON.stringify({ topic: searchTopic, mode }),
        signal: controller.signal,
      });

      if (!response.ok) {
        if (response.status === 401 || response.status === 403) {
          throw new Error("Authentication failed. Invalid API key.");
        }
        const errorJson = await response.json().catch(() => ({}));
        throw new Error(errorJson.detail || `Server returned error (${response.status})`);
      }

      if (!response.body) {
        throw new Error("Streaming response not supported by browser.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let receivedResult = false;

      const processChunk = (rawEvent) => {
        const lines = rawEvent.split('\n');
        let eventName = 'message';
        const dataLines = [];
        for (const line of lines) {
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            dataLines.push(line.slice(5).trim());
          }
        }
        if (dataLines.length === 0) return;

        let parsed;
        try {
          parsed = JSON.parse(dataLines.join('\n'));
        } catch {
          return;
        }

        if (parsed.research_id) {
          setActiveResearchId(parsed.research_id);
        }

        if (eventName === 'research.result') {
          receivedResult = true;
          const fullData = {
            topic: parsed.topic || searchTopic,
            report: parsed.report,
            feedback: parsed.feedback,
            verdict: parsed.verdict,
            sources: parsed.sources || [],
            mode: parsed.mode || mode,
            iterations: parsed.iterations,
            research_id: parsed.research_id,
          };
          setReportData(fullData);
          saveToHistory(fullData);
        } else if (eventName === 'research.error') {
          throw new Error(parsed.detail || 'Research stream failed.');
        } else {
          setStreamEvents((prev) => [...prev.slice(-24), { event: eventName, ...parsed }]);
        }
      };

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop() || '';
        for (const part of parts) {
          if (part.trim()) processChunk(part);
        }
      }
      if (buffer.trim()) {
        processChunk(buffer);
      }

      if (!receivedResult && !controller.signal.aborted) {
        throw new Error("Research stream ended before producing a final report.");
      }
    } catch (err) {
      if (err.name === 'AbortError') {
        return;
      }
      if (err.name === 'TypeError' && err.message.includes('fetch')) {
        setError("Unable to connect to the server. Please verify the backend is running.");
      } else {
        setError(err.message || "An unexpected error occurred during research.");
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleCancelResearch = async () => {
    if (activeResearchId) {
      fetch(`${API_BASE_URL}/api/research/${activeResearchId}/cancel`, {
        method: 'POST',
        headers: { 'X-API-Key': API_KEY },
      }).catch(() => {});
    }
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    setIsLoading(false);
    setError('Research cancelled.');
  };

  const handleReset = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    setTopic('');
    setReportData(null);
    setError(null);
    setStreamEvents([]);
    setActiveResearchId(null);
    setIsLoading(false);
  };

  return (
    <div className="min-h-screen flex flex-col font-sans">
      
      {/* Navbar */}
      <Header
        apiBaseUrl={API_BASE_URL}
        onOpenHistory={() => setIsHistoryOpen(true)}
        historyCount={history.length}
        onNewResearch={handleReset}
      />

      {/* Main Hero & Content Area */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
        
        {/* Hero Banner when idle */}
        {!isLoading && !reportData && (
          <div className="text-center max-w-2xl mx-auto pt-16 pb-4 space-y-2.5">
            <h1 className="text-3xl sm:text-4xl font-semibold text-zinc-100 tracking-tight">
              What would you like to research?
            </h1>

            <p className="text-sm text-zinc-400">
              Evidence-backed answers with verified sources.
            </p>
          </div>
        )}

        {/* Research Input Form (Always visible when not loading report) */}
        {!isLoading && !reportData && (
          <ResearchForm onSubmit={handleResearch} isLoading={isLoading} />
        )}

        {/* Loading Pipeline Visualizer */}
        {isLoading && (
          <LoadingPipeline
            topic={topic}
            mode={researchMode}
            events={streamEvents}
            onCancel={handleCancelResearch}
          />
        )}

        {/* Error Display */}
        {error && (
          <div className="w-full max-w-2xl mx-auto p-5 rounded-2xl border border-rose-500/30 bg-[#141414] text-zinc-200 space-y-3">
            <div className="flex items-center gap-2.5 text-rose-400">
              <AlertTriangle className="w-5 h-5 shrink-0" />
              <h3 className="text-sm font-semibold">Research Error</h3>
            </div>
            <p className="text-xs text-zinc-400 leading-relaxed font-mono">
              {error}
            </p>
            <div className="flex items-center gap-2 pt-1">
              <button
                onClick={() => handleResearch(topic)}
                className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium text-zinc-950 bg-zinc-100 hover:bg-white transition-colors"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Retry</span>
              </button>
              <button
                onClick={handleReset}
                className="px-3.5 py-1.5 rounded-lg text-xs font-medium text-zinc-400 hover:text-white transition-colors"
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {/* Report Output Viewer */}
        {!isLoading && reportData && (
          <div className="space-y-4">
            <div className="flex items-center justify-between max-w-3xl mx-auto px-1">
              <button
                onClick={handleReset}
                className="text-xs font-medium text-zinc-400 hover:text-zinc-100 transition-colors"
              >
                ← New research
              </button>
            </div>
            <ReportViewer reportData={reportData} apiBaseUrl={API_BASE_URL} />
          </div>
        )}

      </main>

      {/* History Slide Drawer */}
      <HistoryDrawer
        isOpen={isHistoryOpen}
        onClose={() => setIsHistoryOpen(false)}
        history={history}
        onLoadItem={(item) => {
          setTopic(item.topic);
          setReportData(item.reportData);
          setError(null);
        }}
        onDeleteItem={handleDeleteHistoryItem}
        onClearAll={handleClearHistory}
      />

      {/* Footer */}
      <footer className="border-t border-zinc-900 py-5 text-center text-xs text-zinc-600">
        <span>RogueAI &copy; {new Date().getFullYear()}</span>
      </footer>

    </div>
  );
}
