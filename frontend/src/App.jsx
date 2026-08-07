import React, { useState, useEffect } from 'react';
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
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [reportData, setReportData] = useState(null);
  const [history, setHistory] = useState([]);
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);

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

  // Handle research execution
  const handleResearch = async (searchTopic) => {
    if (!searchTopic) return;

    setTopic(searchTopic);
    setIsLoading(true);
    setError(null);
    setReportData(null);

    try {
      const response = await fetch(`${API_BASE_URL}/api/research`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-API-Key': API_KEY,
        },
        body: JSON.stringify({ topic: searchTopic }),
      });

      if (!response.ok) {
        if (response.status === 401 || response.status === 403) {
          throw new Error("Authentication failed. Invalid API key.");
        }
        const errorJson = await response.json().catch(() => ({}));
        throw new Error(errorJson.detail || `Server returned error (${response.status})`);
      }

      const data = await response.json();

      if (data.status === 'success' && data.report) {
        const fullData = {
          topic: data.topic || searchTopic,
          report: data.report,
          feedback: data.feedback,
          verdict: data.verdict,
          sources: data.sources || [],
        };
        setReportData(fullData);
        saveToHistory(fullData);
      } else {
        throw new Error("Unexpected payload structure received from research backend.");
      }
    } catch (err) {
      if (err.name === 'TypeError' && err.message.includes('fetch')) {
        setError("Unable to connect to the backend server. Please verify FastAPI backend is running at http://127.0.0.1:8000.");
      } else {
        setError(err.message || "An unexpected error occurred during research.");
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleReset = () => {
    setTopic('');
    setReportData(null);
    setError(null);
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
          <div className="text-center max-w-3xl mx-auto py-8 space-y-4">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 text-xs font-semibold">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Multi-Agent Deep Research Engine</span>
            </div>
            
            <h1 className="text-3xl sm:text-5xl font-extrabold text-white tracking-tight leading-tight">
              Autonomous AI Research for <span className="gradient-text">Complex Topics</span>
            </h1>

            <p className="text-sm sm:text-base text-slate-400 leading-relaxed max-w-2xl mx-auto">
              Synthesize web insights, verify claims with critical evaluators, and generate structured executive reports in seconds.
            </p>
          </div>
        )}

        {/* Research Input Form (Always visible when not loading report) */}
        {!isLoading && !reportData && (
          <ResearchForm onSubmit={handleResearch} isLoading={isLoading} />
        )}

        {/* Loading Pipeline Visualizer */}
        {isLoading && (
          <LoadingPipeline topic={topic} />
        )}

        {/* Error Display */}
        {error && (
          <div className="w-full max-w-3xl mx-auto glass-panel p-6 rounded-2xl border border-rose-500/30 bg-rose-950/20 text-slate-200 space-y-4">
            <div className="flex items-center gap-3 text-rose-400">
              <AlertTriangle className="w-6 h-6 shrink-0" />
              <h3 className="text-base font-bold">Research Request Error</h3>
            </div>
            <p className="text-xs text-slate-300 leading-relaxed font-mono">
              {error}
            </p>
            <div className="flex items-center gap-3 pt-2">
              <button
                onClick={() => handleResearch(topic)}
                className="flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold text-white bg-rose-600 hover:bg-rose-500 transition-colors shadow-md"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Retry Research</span>
              </button>
              <button
                onClick={handleReset}
                className="px-4 py-2 rounded-xl text-xs font-medium text-slate-400 hover:text-white transition-colors"
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {/* Report Output Viewer */}
        {!isLoading && reportData && (
          <div className="space-y-6">
            <div className="flex items-center justify-between max-w-4xl mx-auto px-1">
              <button
                onClick={handleReset}
                className="flex items-center gap-1.5 text-xs font-semibold text-indigo-400 hover:text-indigo-300 transition-colors"
              >
                ← Back to Research Input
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
      <footer className="border-t border-slate-800/80 py-6 text-center text-xs text-slate-500 font-mono">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between px-4 gap-2">
          <span>RogueAI Deep Researcher &copy; {new Date().getFullYear()}</span>
          <span>FastAPI + Multi-Agent LangChain Pipeline</span>
        </div>
      </footer>

    </div>
  );
}
