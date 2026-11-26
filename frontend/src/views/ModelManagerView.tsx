import React, { useState, useEffect } from 'react';
import {
  Cpu,
  CheckCircle2,
  HardDrive,
  ShieldCheck,
  Power,
  RotateCcw,
  Sparkles,
  AlertTriangle
} from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';
import { fetchModelsRegistry, fetchEngineStatus, loadEngine, unloadEngine } from '../services/api';
import { ModelRegistryItem, EngineStatus } from '../types';

export const ModelManagerView: React.FC = () => {
  const { hardware, showToast } = useStudioStore();
  const [models, setModels] = useState<ModelRegistryItem[]>([]);
  const [engineStatus, setEngineStatus] = useState<EngineStatus | null>(null);
  const [isProcessing, setIsProcessing] = useState<string | null>(null);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const [m, s] = await Promise.all([fetchModelsRegistry(), fetchEngineStatus()]);
      setModels(m);
      setEngineStatus(s);
    } catch (e) {
      console.error(e);
    }
  };

  const handleToggleLoad = async (engineKey: string, currentlyLoaded: boolean) => {
    setIsProcessing(engineKey);
    try {
      if (currentlyLoaded) {
        await unloadEngine(engineKey);
        showToast(`Unloaded ${engineKey} from RAM`, 'info');
      } else {
        await loadEngine(engineKey);
        showToast(`Loaded ${engineKey} into RAM`, 'success');
      }
      loadData();
    } catch (e: any) {
      showToast(e.message || 'Engine operation failed', 'error');
    } finally {
      setIsProcessing(null);
    }
  };

  return (
    <div className="p-8 max-w-6xl mx-auto space-y-6 pb-24">
      {/* Header */}
      <div>
        <div className="flex items-center space-x-2 mb-1">
          <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 font-bold border border-indigo-500/30">
            LOCAL AI ENGINE REGISTRY
          </span>
          <span className="text-xs text-slate-400">• License & CPU Memory Manifest</span>
        </div>
        <h2 className="text-2xl font-bold text-white tracking-tight">AI Model Manager</h2>
        <p className="text-slate-400 text-sm">Monitor installed model weights, inspect commercial monetization licenses, and control CPU memory allocation.</p>
      </div>

      {/* Memory Status Card */}
      <div className="bg-studio-900 border border-studio-800 rounded-xl p-5 shadow-lg flex items-center justify-between">
        <div className="flex items-center space-x-4">
          <div className="w-10 h-10 rounded-xl bg-indigo-600/20 border border-indigo-500/30 text-indigo-400 flex items-center justify-center">
            <Cpu className="w-5 h-5" />
          </div>
          <div>
            <h4 className="text-sm font-bold text-white">CPU Operating Mode: {hardware?.operating_mode.toUpperCase()}</h4>
            <p className="text-xs text-slate-400">{hardware?.mode_description}</p>
          </div>
        </div>

        <div className="text-right">
          <span className="text-xs text-slate-400 font-medium">System RAM Usage</span>
          <div className="text-lg font-bold text-white">{engineStatus?.ram_percent_used || 0}%</div>
          <span className="text-xs text-emerald-400">{engineStatus?.available_ram_gb || 0} GB Free</span>
        </div>
      </div>

      {/* Models Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {models.map((m) => {
          const engineKey =
            m.id === 'piper_hindi'
              ? 'piper'
              : m.id === 'indicf5'
                ? 'indicf5'
                : m.id === 'whisper_small' || m.id === 'whisper_large_v3_turbo' || m.id === 'indicconformer_hi'
                  ? m.id
                  : m.engine_type === 'tts'
                    ? 'kokoro'
                    : m.engine_type === 'voice_cloning'
                      ? 'openvoice'
                      : 'whisper';
          const isLoaded = engineStatus?.engines[engineKey]?.loaded || false;

          return (
            <div
              key={m.id}
              className={`bg-studio-900 border rounded-xl p-5 space-y-4 shadow-xl flex flex-col justify-between transition ${
                isLoaded ? 'border-emerald-500/40 bg-studio-850/60' : 'border-studio-800'
              }`}
            >
              <div className="space-y-3">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="font-bold text-base text-white">{m.display_name}</h3>
                    <span className="text-xs text-slate-400">Version {m.version} • {m.engine_type.toUpperCase()}</span>
                  </div>
                  <span
                    className={`text-[10px] px-2 py-0.5 rounded font-bold border ${
                      isLoaded
                        ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                        : 'bg-studio-800 text-slate-400 border-studio-700'
                    }`}
                  >
                    {isLoaded ? 'LOADED IN RAM' : 'STANDBY'}
                  </span>
                </div>

                <p className="text-xs text-slate-300 leading-relaxed">{m.description}</p>

                {/* Licensing Section */}
                <div className="p-3 rounded-lg bg-studio-850 border border-studio-800 space-y-1.5 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-400">Weights License:</span>
                    <span className="font-semibold text-slate-200">{m.weights_license}</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-400">Code License:</span>
                    <span className="font-semibold text-slate-200">{m.code_license}</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-400">YouTube Monetization:</span>
                    <span className={`font-bold ${m.commercial_use_ok ? 'text-emerald-400' : 'text-rose-400'}`}>
                      {m.commercial_use_ok ? 'Approved' : 'Non-Commercial'}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-400">Attribution Required:</span>
                    <span className="text-slate-300">{m.attribution_required ? 'Yes (CC-BY)' : 'No'}</span>
                  </div>
                </div>
              </div>

              {/* Action Controls */}
              <div className="pt-3 border-t border-studio-800 flex items-center justify-between">
                <div className="flex items-center space-x-1.5 text-xs text-slate-400">
                  <HardDrive className="w-3.5 h-3.5 text-slate-500" />
                  <span>~{m.disk_size_mb} MB on disk</span>
                </div>

                <button
                  onClick={() => handleToggleLoad(engineKey, isLoaded)}
                  disabled={isProcessing === engineKey}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center space-x-1.5 transition ${
                    isLoaded
                      ? 'bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/30'
                      : 'bg-indigo-600 hover:bg-indigo-500 text-white shadow-md'
                  }`}
                >
                  <Power className="w-3 h-3" />
                  <span>{isProcessing === engineKey ? 'Updating...' : isLoaded ? 'Unload RAM' : 'Preload Model'}</span>
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
