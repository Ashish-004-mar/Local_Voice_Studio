import React, { useEffect, useState } from 'react';
import {
  Sparkles,
  Clapperboard,
  UserPlus,
  Mic,
  Cpu,
  HardDrive,
  Clock,
  Play,
  ArrowRight,
  ShieldCheck
} from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';
import { fetchProjects, fetchTTSHistory } from '../services/api';
import { Project, GenerationRecord } from '../types';

export const DashboardView: React.FC = () => {
  const { setCurrentTab, hardware, voices, builtinVoices, playAudio, setActiveProject } = useStudioStore();
  const [projects, setProjects] = useState<Project[]>([]);
  const [recentGenerations, setRecentGenerations] = useState<GenerationRecord[]>([]);

  useEffect(() => {
    fetchProjects().then(setProjects).catch(console.error);
    fetchTTSHistory().then(setRecentGenerations).catch(console.error);
  }, []);

  return (
    <div className="p-8 space-y-8 max-w-7xl mx-auto pb-24">
      {/* Top Banner */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-indigo-900/80 via-studio-850 to-studio-900 border border-indigo-500/20 p-8 shadow-xl">
        <div className="relative z-10 max-w-2xl">
          <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-indigo-500/20 border border-indigo-400/30 text-indigo-300 text-xs font-semibold mb-4">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Self-Hosted & API-Free ElevenLabs Alternative</span>
          </div>
          <h2 className="text-3xl font-extrabold text-white tracking-tight">
            Local Voice Studio
          </h2>
          <p className="text-slate-300 text-sm mt-2 leading-relaxed">
            Record your voice, build reusable AI voice profiles with OpenVoice V2 tone color transfer, and generate documentary-grade YouTube narration entirely on your Windows CPU.
          </p>
          <div className="flex items-center space-x-4 mt-6">
            <button
              onClick={() => setCurrentTab('documentary')}
              className="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-sm flex items-center space-x-2 shadow-lg shadow-indigo-600/30 transition active:scale-95"
            >
              <Clapperboard className="w-4 h-4" />
              <span>Start Documentary Narration</span>
            </button>
            <button
              onClick={() => setCurrentTab('create-voice')}
              className="px-5 py-2.5 rounded-xl bg-studio-800 hover:bg-studio-700 text-slate-200 border border-studio-700 font-medium text-sm flex items-center space-x-2 transition"
            >
              <UserPlus className="w-4 h-4" />
              <span>Clone My Voice</span>
            </button>
          </div>
        </div>
      </div>

      {/* Hardware Overview Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-studio-900 border border-studio-800 rounded-xl p-5">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-medium">Processor</span>
            <Cpu className="w-4 h-4 text-indigo-400" />
          </div>
          <div className="text-lg font-bold text-white truncate" title={hardware?.processor}>
            {hardware ? hardware.processor.split('@')[0].trim() : 'Detecting CPU...'}
          </div>
          <span className="text-xs text-slate-500">{hardware ? `${hardware.logical_cores} Cores / ${hardware.recommended_threads} Worker Threads` : ''}</span>
        </div>

        <div className="bg-studio-900 border border-studio-800 rounded-xl p-5">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-medium">Physical Memory</span>
            <Clock className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-lg font-bold text-white">
            {hardware ? `${hardware.total_ram_gb} GB RAM` : '16 GB RAM'}
          </div>
          <span className="text-xs text-emerald-400 font-medium">{hardware ? `${hardware.available_ram_gb} GB Available` : ''}</span>
        </div>

        <div className="bg-studio-900 border border-studio-800 rounded-xl p-5">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-medium">Local Storage</span>
            <HardDrive className="w-4 h-4 text-amber-400" />
          </div>
          <div className="text-lg font-bold text-white">
            {hardware ? `${hardware.disk_free_gb} GB Free` : 'Storage Ready'}
          </div>
          <span className="text-xs text-slate-500">Storage on local drive</span>
        </div>

        <div className="bg-studio-900 border border-studio-800 rounded-xl p-5">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-medium">Voice Library</span>
            <Mic className="w-4 h-4 text-indigo-400" />
          </div>
          <div className="text-lg font-bold text-white">
            {voices.length} Cloned / {builtinVoices.length} Built-in
          </div>
          <span className="text-xs text-slate-500">54 Studio Narrators ready</span>
        </div>
      </div>

      {/* Main Content Grid: Recent Projects & Recent Generations */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Recent Projects */}
        <div className="bg-studio-900 border border-studio-800 rounded-xl p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-base text-white flex items-center space-x-2">
              <Clapperboard className="w-4 h-4 text-indigo-400" />
              <span>Documentary Projects</span>
            </h3>
            <button
              onClick={() => setCurrentTab('projects')}
              className="text-xs text-indigo-400 hover:text-indigo-300 font-medium flex items-center space-x-1"
            >
              <span>View All</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {projects.length === 0 ? (
            <div className="text-center py-8 text-slate-400 text-sm">
              <p>No projects created yet.</p>
              <button
                onClick={() => setCurrentTab('documentary')}
                className="mt-3 text-xs text-indigo-400 hover:underline"
              >
                Create your first YouTube documentary project →
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              {projects.slice(0, 4).map((p) => (
                <div
                  key={p.id}
                  onClick={() => {
                    setActiveProject(p);
                    setCurrentTab('documentary');
                  }}
                  className="p-3.5 rounded-lg bg-studio-850 hover:bg-studio-800 border border-studio-800/80 cursor-pointer flex items-center justify-between transition group"
                >
                  <div>
                    <h4 className="text-sm font-semibold text-white group-hover:text-indigo-400 transition">{p.title}</h4>
                    <span className="text-xs text-slate-400">
                      {p.total_segments || 0} segments • {p.completed_segments || 0} generated • {p.calculated_duration || 0}s duration
                    </span>
                  </div>
                  <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-indigo-400 group-hover:translate-x-1 transition" />
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Recent Generations */}
        <div className="bg-studio-900 border border-studio-800 rounded-xl p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-base text-white flex items-center space-x-2">
              <Mic className="w-4 h-4 text-emerald-400" />
              <span>Recent Speech Generations</span>
            </h3>
            <button
              onClick={() => setCurrentTab('history')}
              className="text-xs text-indigo-400 hover:text-indigo-300 font-medium flex items-center space-x-1"
            >
              <span>View History</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {recentGenerations.length === 0 ? (
            <div className="text-center py-8 text-slate-400 text-sm">
              <p>No speech generated yet.</p>
              <button
                onClick={() => setCurrentTab('tts')}
                className="mt-3 text-xs text-emerald-400 hover:underline"
              >
                Generate your first speech sample →
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              {recentGenerations.slice(0, 4).map((g) => (
                <div
                  key={g.id}
                  className="p-3 rounded-lg bg-studio-850 border border-studio-800/80 flex items-center justify-between"
                >
                  <div className="truncate mr-3">
                    <p className="text-xs text-white truncate max-w-xs">{g.text}</p>
                    <span className="text-[11px] text-slate-400">
                      {g.voice_name} • {g.duration}s • {g.generation_time_ms}ms CPU
                    </span>
                  </div>
                  {g.audio_url && (
                    <button
                      onClick={() => playAudio(g.audio_url!, g.text.slice(0, 30))}
                      className="p-2 rounded-lg bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-400 transition"
                      title="Play audio"
                    >
                      <Play className="w-3.5 h-3.5 fill-indigo-400" />
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
