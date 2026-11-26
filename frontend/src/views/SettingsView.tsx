import React, { useState, useEffect } from 'react';
import {
  Settings,
  Cpu,
  BookOpen,
  Plus,
  Trash2,
  HardDrive,
  ShieldCheck,
  CheckCircle2
} from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';
import { fetchPronunciations, addPronunciation, deletePronunciation } from '../services/api';
import { PronunciationItem } from '../types';

export const SettingsView: React.FC = () => {
  const { hardware, showToast } = useStudioStore();
  const [pronunciations, setPronunciations] = useState<PronunciationItem[]>([]);
  const [newWord, setNewWord] = useState('');
  const [newReplacement, setNewReplacement] = useState('');
  const [newNotes, setNewNotes] = useState('');

  useEffect(() => {
    loadPronunciations();
  }, []);

  const loadPronunciations = async () => {
    try {
      const list = await fetchPronunciations();
      setPronunciations(list);
    } catch (e) {
      console.error(e);
    }
  };

  const handleAddPronunciation = async () => {
    if (!newWord.trim() || !newReplacement.trim()) {
      showToast('Word and phonetic replacement are required.', 'error');
      return;
    }

    try {
      await addPronunciation({
        word: newWord.trim(),
        replacement: newReplacement.trim(),
        notes: newNotes.trim()
      });
      setNewWord('');
      setNewReplacement('');
      setNewNotes('');
      showToast('Added pronunciation substitution!', 'success');
      loadPronunciations();
    } catch (e: any) {
      showToast(e.message || 'Failed to add pronunciation', 'error');
    }
  };

  const handleDeletePronunciation = async (id: string) => {
    try {
      await deletePronunciation(id);
      showToast('Removed pronunciation rule', 'info');
      loadPronunciations();
    } catch (e) {
      showToast('Failed to delete', 'error');
    }
  };

  return (
    <div className="p-8 max-w-6xl mx-auto space-y-6 pb-24">
      {/* Header */}
      <div>
        <div className="flex items-center space-x-2 mb-1">
          <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 font-bold border border-indigo-500/30">
            SYSTEM PREFERENCES & HARDWARE
          </span>
          <span className="text-xs text-slate-400">• Local Configuration</span>
        </div>
        <h2 className="text-2xl font-bold text-white tracking-tight">Studio Settings</h2>
        <p className="text-slate-400 text-sm">Configure hardware operating modes, worker threads, and customize phonetic pronunciation substitutions.</p>
      </div>

      {/* Hardware Diagnostic Details Card */}
      <div className="bg-studio-900 border border-studio-800 rounded-xl p-6 space-y-4 shadow-xl">
        <h3 className="text-base font-bold text-white flex items-center space-x-2">
          <Cpu className="w-5 h-5 text-indigo-400" />
          <span>Detected Computer Hardware & CPU Mode</span>
        </h3>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
          <div className="p-3 bg-studio-850 rounded-lg border border-studio-800">
            <span className="text-slate-400">Processor</span>
            <div className="font-bold text-white mt-1 truncate" title={hardware?.processor}>
              {hardware?.processor}
            </div>
          </div>
          <div className="p-3 bg-studio-850 rounded-lg border border-studio-800">
            <span className="text-slate-400">Cores / Threads</span>
            <div className="font-bold text-white mt-1">
              {hardware?.physical_cores} Cores ({hardware?.logical_cores} Threads)
            </div>
          </div>
          <div className="p-3 bg-studio-850 rounded-lg border border-studio-800">
            <span className="text-slate-400">Physical Memory</span>
            <div className="font-bold text-emerald-400 mt-1">
              {hardware?.total_ram_gb} GB ({hardware?.available_ram_gb} GB Free)
            </div>
          </div>
          <div className="p-3 bg-studio-850 rounded-lg border border-studio-800">
            <span className="text-slate-400">Assigned Operating Mode</span>
            <div className="font-bold text-indigo-400 mt-1 uppercase">
              {hardware?.operating_mode}
            </div>
          </div>
        </div>

        <div className="p-4 bg-studio-850 rounded-lg border border-studio-800 text-xs text-slate-300">
          <strong>Operating Target:</strong> {hardware?.mode_description}
        </div>
      </div>

      {/* Custom Pronunciation Dictionary Section */}
      <div className="bg-studio-900 border border-studio-800 rounded-xl p-6 space-y-5 shadow-xl">
        <div>
          <h3 className="text-base font-bold text-white flex items-center space-x-2">
            <BookOpen className="w-5 h-5 text-emerald-400" />
            <span>Custom Pronunciation & Phonetic Dictionary</span>
          </h3>
          <p className="text-xs text-slate-400 mt-1">
            Ensure proper names, acronyms, and technical jargon are pronounced accurately across all scripts.
          </p>
        </div>

        {/* Add Entry Form */}
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 p-4 bg-studio-850 border border-studio-800 rounded-xl items-end">
          <div>
            <label className="text-xs font-semibold text-slate-300 block mb-1">Target Word / Acronym</label>
            <input
              type="text"
              value={newWord}
              onChange={(e) => setNewWord(e.target.value)}
              placeholder="e.g. ElevenLabs"
              className="w-full bg-studio-900 border border-studio-700 text-white rounded-lg px-3 py-2 text-xs focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div>
            <label className="text-xs font-semibold text-slate-300 block mb-1">Phonetic Replacement</label>
            <input
              type="text"
              value={newReplacement}
              onChange={(e) => setNewReplacement(e.target.value)}
              placeholder="e.g. Eleven Labs"
              className="w-full bg-studio-900 border border-studio-700 text-white rounded-lg px-3 py-2 text-xs focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div>
            <label className="text-xs font-semibold text-slate-300 block mb-1">Notes (Optional)</label>
            <input
              type="text"
              value={newNotes}
              onChange={(e) => setNewNotes(e.target.value)}
              placeholder="e.g. Brand pronunciation"
              className="w-full bg-studio-900 border border-studio-700 text-white rounded-lg px-3 py-2 text-xs focus:outline-none"
            />
          </div>

          <button
            onClick={handleAddPronunciation}
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs rounded-lg flex items-center justify-center space-x-1.5 transition shadow"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Add Substitution</span>
          </button>
        </div>

        {/* Entries Table */}
        <div className="border border-studio-800 rounded-xl overflow-hidden">
          {pronunciations.length === 0 ? (
            <div className="p-8 text-center text-xs text-slate-500">
              No custom pronunciations configured. Add your first substitution above.
            </div>
          ) : (
            <div className="divide-y divide-studio-800 text-xs">
              {pronunciations.map((p) => (
                <div key={p.id} className="p-3.5 flex items-center justify-between hover:bg-studio-850/50 transition">
                  <div className="flex items-center space-x-4">
                    <span className="font-bold text-white">{p.word}</span>
                    <span className="text-slate-500">→</span>
                    <span className="font-mono text-emerald-400 bg-studio-850 px-2 py-0.5 rounded">{p.replacement}</span>
                    {p.notes && <span className="text-slate-500">({p.notes})</span>}
                  </div>
                  <button
                    onClick={() => handleDeletePronunciation(p.id)}
                    className="p-1 rounded text-slate-500 hover:text-rose-400 transition"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
