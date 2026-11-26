import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  Play,
  Pause,
  X,
  ChevronUp,
  ChevronDown,
  Activity,
  CheckCircle2,
  AlertCircle,
  Clock,
  Mic,
  Square,
  ArrowRight
} from 'lucide-react';
import { useStudioStore, TabId } from '../store/useStudioStore';
import { BackgroundJob } from '../types';

export const GlobalJobIndicator: React.FC = () => {
  const {
    activeJobs,
    loadActiveJobs,
    cancelBackgroundJob,
    setCurrentTab,
    recordingSession,
    stopGlobalRecording,
    cancelGlobalRecording,
    showToast
  } = useStudioStore();

  const [isOpen, setIsOpen] = useState<boolean>(false);
  const [lastCompletedIds, setLastCompletedIds] = useState<Set<string>>(new Set());

  // Periodically poll active jobs across the entire app
  useEffect(() => {
    loadActiveJobs();
    const interval = setInterval(() => {
      loadActiveJobs();
    }, 2000);

    return () => clearInterval(interval);
  }, [loadActiveJobs]);

  const handleOpenFeature = (job: BackgroundJob) => {
    if (job.job_type === 'voice_cloning') {
      setCurrentTab('create-voice');
    } else if (job.job_type === 'documentary_generate_all' || job.job_type === 'documentary_assemble') {
      setCurrentTab('documentary');
    } else if (job.job_type === 'transcription') {
      setCurrentTab('transcription');
    } else if (job.job_type === 'tts_generation') {
      setCurrentTab('tts');
    }
  };

  const handleStopRecording = async () => {
    try {
      showToast('Finishing recording...', 'info');
      const res = await stopGlobalRecording();
      showToast(`Recording saved (${res.duration}s)!`, 'success');
      // If was recording for a specific tab, switch to it
      if (recordingSession?.metadata?.sourceView) {
        setCurrentTab(recordingSession.metadata.sourceView as TabId);
      }
    } catch (e: any) {
      showToast(e.message || 'Failed to stop recording', 'error');
    }
  };

  const hasActiveJobs = activeJobs.length > 0;
  const isRecording = Boolean(recordingSession?.state === 'recording');

  return (
    <>
      {/* 1. Global Persistent Microphone Recording Banner (Sticky Top) */}
      {isRecording && recordingSession && (
        <div className="fixed top-0 left-0 right-0 z-50 bg-rose-950/95 border-b border-rose-500/50 backdrop-blur-md px-6 py-2.5 flex items-center justify-between shadow-2xl text-white animate-fade-in select-none">
          <div className="flex items-center space-x-3">
            <span className="relative flex h-3.5 w-3.5">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-rose-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-3.5 w-3.5 bg-rose-500"></span>
            </span>
            <div className="flex items-center space-x-2">
              <span className="text-xs font-bold uppercase tracking-wider text-rose-300">
                Microphone Recording Active
              </span>
              <span className="text-xs font-mono bg-rose-900/60 px-2 py-0.5 rounded border border-rose-500/40 font-bold">
                {Math.floor(recordingSession.duration / 60)}:
                {(recordingSession.duration % 60).toString().padStart(2, '0')}
              </span>
              <span className="text-[11px] text-rose-300/80 hidden md:inline">
                • Continues recording across tabs and Windows apps
              </span>
            </div>
          </div>

          <div className="flex items-center space-x-2">
            {recordingSession.metadata?.sourceView && (
              <button
                onClick={() => setCurrentTab(recordingSession.metadata.sourceView as TabId)}
                className="px-3 py-1 rounded-lg bg-rose-900/50 hover:bg-rose-900 text-xs text-rose-200 border border-rose-700/60 transition"
              >
                Go to {recordingSession.metadata.sourceView}
              </button>
            )}
            <button
              onClick={handleStopRecording}
              className="px-3 py-1 rounded-lg bg-rose-600 hover:bg-rose-500 text-xs font-bold flex items-center space-x-1.5 shadow-md shadow-rose-600/30 transition"
            >
              <Square className="w-3 h-3 fill-white" />
              <span>Stop & Save</span>
            </button>
            <button
              onClick={() => cancelGlobalRecording()}
              className="p-1 hover:bg-rose-900/60 rounded text-rose-300 transition"
              title="Discard Recording"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* 2. Global Persistent Background Jobs Drawer (Floating Bottom-Right) */}
      {hasActiveJobs && (
        <div className="fixed bottom-20 right-6 z-40 max-w-md w-full select-none">
          {/* Collapsed Pill Button */}
          {!isOpen && (
            <button
              onClick={() => setIsOpen(true)}
              className="ml-auto flex items-center space-x-2.5 px-4 py-2.5 rounded-full bg-indigo-600/95 hover:bg-indigo-500 text-white shadow-xl shadow-indigo-600/30 border border-indigo-400/30 backdrop-blur-md transition-all active:scale-95"
            >
              <div className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-ping" />
              <span className="text-xs font-bold tracking-tight">
                {activeJobs.length} Background Task{activeJobs.length > 1 ? 's' : ''} Running
              </span>
              <ChevronUp className="w-4 h-4 text-indigo-200" />
            </button>
          )}

          {/* Expanded Tasks Card */}
          {isOpen && (
            <div className="bg-studio-900/95 border border-indigo-500/40 rounded-2xl shadow-2xl backdrop-blur-xl p-4 space-y-3 animate-fade-in">
              <div className="flex items-center justify-between border-b border-studio-800 pb-2.5">
                <div className="flex items-center space-x-2">
                  <span className="text-[10px] font-extrabold uppercase px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 border border-indigo-500/30">
                    BACKGROUND TASKS
                  </span>
                  <span className="text-xs font-semibold text-slate-300">
                    {activeJobs.length} active
                  </span>
                </div>
                <div className="flex items-center space-x-1">
                  <button
                    onClick={() => setIsOpen(false)}
                    className="p-1 text-slate-400 hover:text-white rounded-lg hover:bg-studio-800 transition"
                    title="Minimize"
                  >
                    <ChevronDown className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {/* Task Items */}
              <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
                {activeJobs.map((job) => (
                  <div
                    key={job.id}
                    className="p-3 rounded-xl bg-studio-850 border border-studio-800/80 space-y-2 hover:border-indigo-500/30 transition"
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-bold text-white truncate max-w-[220px]">
                        {job.name || job.job_type}
                      </span>
                      <span className="text-xs font-mono font-bold text-indigo-400">
                        {job.progress}%
                      </span>
                    </div>

                    <p className="text-[11px] text-slate-400 line-clamp-1">
                      {job.current_stage || job.message || 'Processing on Windows CPU...'}
                    </p>

                    {/* Progress Bar */}
                    <div className="w-full h-1.5 bg-studio-800 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-gradient-to-r from-indigo-500 to-emerald-400 transition-all duration-300"
                        style={{ width: `${job.progress}%` }}
                      />
                    </div>

                    {/* Actions */}
                    <div className="flex items-center justify-between pt-1">
                      <button
                        onClick={() => handleOpenFeature(job)}
                        className="text-[11px] text-indigo-400 hover:text-indigo-300 font-semibold flex items-center space-x-1 transition"
                      >
                        <span>Open Feature</span>
                        <ArrowRight className="w-3 h-3" />
                      </button>

                      <button
                        onClick={() => cancelBackgroundJob(job.id)}
                        className="text-[11px] text-slate-400 hover:text-rose-400 transition"
                      >
                        Cancel Task
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              <div className="text-[10px] text-slate-500 text-center pt-1">
                Independent Windows background execution. Tab-switching is safe.
              </div>
            </div>
          )}
        </div>
      )}
    </>
  );
};
