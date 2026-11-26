import React, { useState, useEffect } from 'react';
import { History, Play, Download, Trash2, Search, AlertCircle } from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';
import { fetchTTSHistory, deleteTTSGeneration, clearTTSHistory } from '../services/api';
import { GenerationRecord } from '../types';

export const HistoryView: React.FC = () => {
  const { playAudio, showToast } = useStudioStore();
  const [history, setHistory] = useState<GenerationRecord[]>([]);
  const [search, setSearch] = useState('');
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const loadHistory = async () => {
    try {
      const data = await fetchTTSHistory();
      setHistory(data);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleDelete = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      setDeletingId(id);
      await deleteTTSGeneration(id);
      setHistory(prev => prev.filter(item => item.id !== id));
      showToast('Speech generation deleted successfully', 'info');
    } catch (err: any) {
      showToast(err.message || 'Failed to delete speech', 'error');
    } finally {
      setDeletingId(null);
    }
  };

  const handleClearAll = async () => {
    if (!window.confirm('Are you sure you want to delete all generated speech history? This will also remove the audio files.')) {
      return;
    }
    try {
      await clearTTSHistory();
      setHistory([]);
      showToast('All speech generation history cleared', 'info');
    } catch (err: any) {
      showToast(err.message || 'Failed to clear history', 'error');
    }
  };

  const filtered = history.filter(h =>
    h.text.toLowerCase().includes(search.toLowerCase()) ||
    h.voice_name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="p-8 max-w-6xl mx-auto space-y-6 pb-24">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Speech Generation History</h2>
          <p className="text-slate-400 text-sm">Review, play back, download, and delete previously generated speech clips.</p>
        </div>

        <div className="flex items-center space-x-3">
          {history.length > 0 && (
            <button
              onClick={handleClearAll}
              className="px-3 py-2 text-xs font-medium text-rose-400 hover:text-rose-300 bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 rounded-lg flex items-center space-x-1.5 transition"
              title="Clear all generation history"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Clear All</span>
            </button>
          )}

          <div className="relative">
            <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search generated text or voice..."
              className="bg-studio-900 border border-studio-700 text-xs text-white rounded-lg pl-9 pr-3 py-2 w-60 focus:outline-none focus:border-indigo-500"
            />
          </div>
        </div>
      </div>

      <div className="bg-studio-900 border border-studio-800 rounded-xl overflow-hidden shadow-xl">
        {filtered.length === 0 ? (
          <div className="p-12 text-center text-slate-500 text-sm">
            <History className="w-10 h-10 mx-auto mb-2 text-slate-600" />
            <p>No speech generation records found.</p>
          </div>
        ) : (
          <div className="divide-y divide-studio-800">
            {filtered.map((g) => (
              <div key={g.id} className="p-4 hover:bg-studio-850/60 flex items-center justify-between gap-4 transition group">
                <div className="flex-1 truncate mr-4">
                  <p className="text-sm font-medium text-slate-200 line-clamp-1">{g.text}</p>
                  <div className="flex items-center space-x-3 text-xs text-slate-500 mt-1">
                    <span className="text-indigo-400 font-medium">{g.voice_name}</span>
                    <span>•</span>
                    <span>{g.model_used}</span>
                    <span>•</span>
                    <span>{g.speed}x speed</span>
                    <span>•</span>
                    <span className="text-emerald-400 font-semibold">{g.duration}s audio</span>
                    <span>•</span>
                    <span>{(g.generation_time_ms / 1000).toFixed(2)}s CPU</span>
                  </div>
                </div>

                <div className="flex items-center space-x-2 shrink-0">
                  {g.audio_url && (
                    <button
                      onClick={() => playAudio(g.audio_url!, g.text.slice(0, 30))}
                      className="p-2 rounded-lg bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-400 transition"
                      title="Play Audio"
                    >
                      <Play className="w-4 h-4 fill-indigo-400" />
                    </button>
                  )}
                  {g.audio_url && (
                    <a
                      href={`http://localhost:8000${g.audio_url}`}
                      download
                      className="p-2 rounded-lg bg-studio-800 hover:bg-studio-700 text-slate-300 hover:text-white transition"
                      title="Download WAV"
                    >
                      <Download className="w-4 h-4" />
                    </a>
                  )}
                  <button
                    onClick={(e) => handleDelete(g.id, e)}
                    disabled={deletingId === g.id}
                    className="p-2 rounded-lg bg-studio-800 hover:bg-rose-500/20 text-slate-400 hover:text-rose-400 border border-transparent hover:border-rose-500/30 transition"
                    title="Delete Speech"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
