import React, { useState, useEffect } from 'react';
import {
  Play,
  RotateCcw,
  Download,
  Sliders,
  FileText,
  Sparkles,
  Volume2,
  Trash2,
  Upload,
  CheckCircle2,
  Globe,
  XCircle
} from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';
import { startTTSJob, fetchJobStatus, fetchActiveJobs, cancelJob } from '../services/api';

const SAMPLE_SCRIPTS = [
  {
    name: '🇮🇳 Hindi Documentary',
    text: 'अंटार्कटिका की विशाल बर्फ की चादर के नीचे एक ऐसा प्राचीन परिदृश्य छिपा है, जिसने तीस मिलियन वर्षों से सूर्य का प्रकाश नहीं देखा। हाल ही में सैटेलाइट रडार ने एक रहस्य का खुलासा किया: अंधेरे में बहती विशाल नदियों और झीलों का एक अनोखा नेटवर्क।'
  },
  {
    name: '🇮🇳 Indian English Narration',
    text: 'In the summer of 1992, investigators working across Mumbai and Delhi uncovered a critical pattern in inter-bank transactions that changed the Indian financial ecosystem forever.'
  },
  {
    name: 'Global Documentary Intro',
    text: 'Deep beneath the Antarctic ice sheet lies a landscape that hasn’t seen sunlight in over thirty million years. But recently, satellite radar revealed something scientists never expected.'
  },
  {
    name: 'Tech Explainer',
    text: 'Quantum computing does not simply replace classical silicon chips. Instead, it exploits the principles of superposition and entanglement to solve specific optimization algorithms exponentially faster.'
  }
];

export const TTSView: React.FC = () => {
  const {
    voices,
    builtinVoices,
    loadVoices,
    selectedVoiceId,
    setSelectedVoiceId,
    playAudio,
    showToast,
    activeTtsJobId,
    setActiveTtsJobId,
    lastTtsResult,
    setLastTtsResult,
    loadActiveJobs
  } = useStudioStore();
  const [text, setText] = useState(SAMPLE_SCRIPTS[0].text);
  const [languageFilter, setLanguageFilter] = useState<string>('all');
  const [speed, setSpeed] = useState<number>(1.0);
  const [similarity, setSimilarity] = useState<number>(0.3);
  const [isGenerating, setIsGenerating] = useState(false);
  const [ttsJob, setTtsJob] = useState<any | null>(null);
  const generatedResult = lastTtsResult;

  // Text metrics
  const charCount = text.length;
  const words = text.trim() ? text.trim().split(/\s+/).length : 0;
  const paragraphs = text.trim() ? text.trim().split(/\n+/).length : 0;
  const estimatedSeconds = Math.round((words / (140 * speed)) * 60);
  const isClonedSelected = voices.some((v) => v.id === selectedVoiceId);
  const selectedClonedVoice = voices.find((v) => v.id === selectedVoiceId);

  // Refresh voices list whenever TTS workspace mounts
  useEffect(() => {
    loadVoices();
  }, [loadVoices]);

  // Filter voices by language
  const filteredBuiltin = builtinVoices.filter(v => {
    if (languageFilter === 'all') return true;
    if (languageFilter === 'hi') return v.language === 'hi' || v.name.includes('Hindi');
    if (languageFilter === 'en-in') return v.language === 'en-in' || v.name.includes('Indian');
    if (languageFilter === 'en') return v.language === 'en-us' || v.language === 'en-gb';
    if (languageFilter === 'indic') return !['en-us', 'en-gb'].includes(v.language);
    return true;
  });

  // Keep selectedVoiceId strictly synchronized with visible <select> options
  // so a filtered-out default ('af_heart') never makes the browser display the first option while sending 'af_heart'.
  useEffect(() => {
    const visibleIds = new Set<string>([
      ...voices.map((v) => v.id),
      ...filteredBuiltin.map((v) => v.id),
    ]);
    if (visibleIds.size > 0 && !visibleIds.has(selectedVoiceId)) {
      const nextId = voices[0]?.id || filteredBuiltin[0]?.id;
      if (nextId) {
        setSelectedVoiceId(nextId);
      }
    }
  }, [languageFilter, voices, filteredBuiltin, selectedVoiceId, setSelectedVoiceId]);

  // Reconnect to active background TTS job on reload / mount
  useEffect(() => {
    if (activeTtsJobId) return;
    fetchActiveJobs()
      .then((jobs) => {
        const running = jobs.find((j: any) => j.job_type === 'tts_generation');
        if (running && running.id) {
          setActiveTtsJobId(running.id);
        }
      })
      .catch(() => {});
  }, []);

  // Poll active TTS background job
  useEffect(() => {
    if (!activeTtsJobId) {
      setTtsJob(null);
      setIsGenerating(false);
      return;
    }

    let isMounted = true;
    setIsGenerating(true);

    const poll = async () => {
      try {
        const job = await fetchJobStatus(activeTtsJobId);
        if (!isMounted) return;
        setTtsJob(job);

        if (job.status === 'completed') {
          const res = job.result_json || job.result;
          setActiveTtsJobId(null);
          setIsGenerating(false);
          loadActiveJobs();
          if (res) {
            setLastTtsResult(res);
            showToast(`Generated ${res.duration}s in ${(res.generation_time_ms / 1000).toFixed(1)}s on CPU!`, 'success');
            playAudio(res.audio_url, `TTS: ${res.voice_name}`);
          }
        } else if (job.status === 'failed' || job.status === 'cancelled') {
          setActiveTtsJobId(null);
          setIsGenerating(false);
          loadActiveJobs();
          showToast(job.error_info || 'Speech generation failed or cancelled', 'error');
        }
      } catch (e) {
        console.error('Failed to poll TTS job:', e);
      }
    };

    poll();
    const interval = setInterval(poll, 1200);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [activeTtsJobId]);

  const handleGenerate = async () => {
    if (!text.trim()) {
      showToast('Please enter text to generate speech.', 'error');
      return;
    }

    setIsGenerating(true);
    setLastTtsResult(null);

    try {
      const res = await startTTSJob({
        text: text.trim(),
        voice_id: selectedVoiceId,
        speed,
        similarity
      });
      setActiveTtsJobId(res.job_id);
      loadActiveJobs();
      showToast(
        res.reconnected ? 'Reconnected to active speech generation task' : 'Speech generation started in background! Tab switching is safe.',
        'info'
      );
    } catch (e: any) {
      setIsGenerating(false);
      showToast(e.message || 'Speech generation failed', 'error');
    }
  };

  const handleCancelTTS = async () => {
    if (!activeTtsJobId) return;
    try {
      await cancelJob(activeTtsJobId);
      setActiveTtsJobId(null);
      setIsGenerating(false);
      setTtsJob(null);
      loadActiveJobs();
      showToast('Speech generation cancelled', 'info');
    } catch (e: any) {
      showToast(e.message || 'Failed to cancel generation', 'error');
    }
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = (event) => {
        setText(event.target?.result as string || '');
      };
      reader.readAsText(file);
    }
  };

  return (
    <div className="p-8 max-w-6xl mx-auto space-y-6 pb-24">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Text to Speech Workspace</h2>
          <p className="text-slate-400 text-sm">Generate studio-quality voiceovers locally in Hindi, Indian English, and Global languages on CPU.</p>
        </div>

        {/* Quick Samples */}
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs text-slate-400 mr-1">Load Script:</span>
          {SAMPLE_SCRIPTS.map((s, idx) => (
            <button
              key={idx}
              onClick={() => setText(s.text)}
              className="text-xs px-2.5 py-1.5 rounded-lg bg-studio-850 hover:bg-studio-800 text-slate-300 border border-studio-700/80 transition"
            >
              {s.name}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Editor (2 Cols) */}
        <div className="lg:col-span-2 space-y-4">
          <div className="bg-studio-900 border border-studio-800 rounded-xl overflow-hidden shadow-lg flex flex-col h-[480px]">
            {/* Editor Toolbar */}
            <div className="px-4 py-2.5 bg-studio-850 border-b border-studio-800 flex items-center justify-between text-xs text-slate-400">
              <div className="flex items-center space-x-4">
                <span><strong className="text-slate-200">{words}</strong> words</span>
                <span><strong className="text-slate-200">{charCount}</strong> characters</span>
                <span><strong className="text-slate-200">{paragraphs}</strong> paragraphs</span>
                <span className="text-emerald-400 font-medium">Est. ~{estimatedSeconds}s audio</span>
              </div>
              <div className="flex items-center space-x-2">
                <label className="cursor-pointer p-1.5 hover:bg-studio-800 rounded text-slate-400 hover:text-white transition flex items-center space-x-1" title="Import TXT file">
                  <Upload className="w-3.5 h-3.5" />
                  <span>Import TXT</span>
                  <input type="file" accept=".txt" onChange={handleFileUpload} className="hidden" />
                </label>
                <button
                  onClick={() => setText('')}
                  className="p-1.5 hover:bg-studio-800 rounded text-slate-400 hover:text-rose-400 transition"
                  title="Clear text"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>

            {/* Textarea */}
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Type or paste your narration script in Hindi (देवनागरी), Indian English, or other languages..."
              className="flex-1 w-full bg-transparent p-5 text-slate-100 placeholder-slate-600 focus:outline-none resize-none text-base leading-relaxed font-sans"
            />

            {/* Bottom Generate Bar */}
            <div className="p-4 bg-studio-850 border-t border-studio-800 flex items-center justify-between">
              <span className="text-xs text-slate-400 flex items-center space-x-1.5">
                <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
                <span>
                  {isClonedSelected
                    ? '2-Stage Cloned Voice Engine • Persistent Background Processing'
                    : 'Fast Studio Narrator Engine • Persistent Background Processing'}
                </span>
              </span>
              <div className="flex items-center space-x-2">
                {isGenerating && activeTtsJobId && (
                  <button
                    onClick={handleCancelTTS}
                    className="px-3 py-2.5 rounded-xl bg-rose-950/50 hover:bg-rose-900/60 text-rose-300 border border-rose-500/30 text-xs font-semibold flex items-center space-x-1.5 transition"
                  >
                    <XCircle className="w-4 h-4" />
                    <span>Cancel</span>
                  </button>
                )}
                <button
                  onClick={handleGenerate}
                  disabled={isGenerating || !text.trim()}
                  className="px-6 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-indigo-500 hover:from-indigo-500 hover:to-indigo-400 text-white font-semibold text-sm flex items-center space-x-2 shadow-lg shadow-indigo-600/30 transition disabled:opacity-50 active:scale-95"
                >
                  {isGenerating ? (
                    <>
                      <div className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                      <span>Generating ({ttsJob?.progress ?? 0}%)...</span>
                    </>
                  ) : (
                    <>
                      <Play className="w-4 h-4 fill-white" />
                      <span>Generate Speech</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>

          {/* Live Background Generation Progress Card */}
          {isGenerating && ttsJob && (
            <div className="p-4 bg-studio-900 border border-indigo-500/40 rounded-xl space-y-2.5 shadow-xl animate-fade-in">
              <div className="flex items-center justify-between text-xs">
                <span className="font-bold text-indigo-300">
                  {ttsJob.current_stage || 'Generating speech on CPU...'}
                </span>
                <span className="font-mono font-bold text-emerald-400">{ttsJob.progress || 0}%</span>
              </div>
              <div className="w-full h-2 bg-studio-800 rounded-full overflow-hidden border border-studio-700">
                <div
                  className="h-full bg-gradient-to-r from-indigo-500 to-emerald-400 transition-all duration-300"
                  style={{ width: `${Math.max(2, ttsJob.progress || 0)}%` }}
                />
              </div>
              <p className="text-[11px] text-slate-400">
                Runs in the background — safe to switch tabs or minimize while long scripts finish.
              </p>
            </div>
          )}

          {/* Generated Result Player Card */}
          {generatedResult && (
            <div className="p-4 bg-studio-900 border border-emerald-500/30 rounded-xl flex items-center justify-between animate-fade-in shadow-xl">
              <div className="flex items-center space-x-3">
                <button
                  onClick={() => playAudio(generatedResult.audio_url, `TTS: ${text.slice(0, 25)}`)}
                  className="w-10 h-10 rounded-full bg-emerald-500 hover:bg-emerald-400 text-white flex items-center justify-center shadow-lg transition active:scale-95"
                >
                  <Play className="w-4 h-4 fill-white translate-x-0.5" />
                </button>
                <div>
                  <h4 className="text-sm font-semibold text-white">Generation Complete</h4>
                  <span className="text-xs text-slate-400">
                    {generatedResult.duration}s duration • {(generatedResult.generation_time_ms / 1000).toFixed(1)}s generation time ({generatedResult.voice_name})
                  </span>
                </div>
              </div>
              <a
                href={`http://localhost:8000${generatedResult.audio_url}`}
                download="narration.wav"
                className="px-4 py-2 rounded-lg bg-studio-800 hover:bg-studio-700 text-slate-200 text-xs font-medium flex items-center space-x-2 transition border border-studio-700"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Download WAV</span>
              </a>
            </div>
          )}
        </div>

        {/* Configuration Panel (1 Col) */}
        <div className="bg-studio-900 border border-studio-800 rounded-xl p-6 space-y-5 h-fit shadow-lg">
          <div className="flex items-center space-x-2 text-white font-semibold text-base border-b border-studio-800 pb-3">
            <Sliders className="w-4 h-4 text-indigo-400" />
            <span>Voice & Narration Settings</span>
          </div>

          {/* Language Filter */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-300 block">Filter Voices by Language</label>
            <div className="grid grid-cols-2 gap-1.5 text-xs">
              {[
                { id: 'all', label: 'All Voices' },
                { id: 'hi', label: '🇮🇳 Hindi' },
                { id: 'en-in', label: '🇮🇳 Indian English' },
                { id: 'indic', label: '🌐 Regional Indic' },
              ].map((lf) => (
                <button
                  key={lf.id}
                  onClick={() => setLanguageFilter(lf.id)}
                  className={`py-1.5 px-2 rounded-lg border text-center transition ${
                    languageFilter === lf.id
                      ? 'bg-indigo-600/30 border-indigo-500 text-white font-semibold'
                      : 'bg-studio-850 border-studio-800 text-slate-400 hover:text-white'
                  }`}
                >
                  {lf.label}
                </button>
              ))}
            </div>
          </div>

          {/* Voice Selection */}
          <div className="space-y-2">
            <label className="text-xs font-semibold text-slate-300 block">Select Voice Profile</label>
            <select
              value={selectedVoiceId}
              onChange={(e) => setSelectedVoiceId(e.target.value)}
              className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg px-3 py-2.5 text-xs focus:outline-none focus:border-indigo-500"
            >
              {voices.length > 0 && (
                <optgroup label="🌟 My Cloned Voices">
                  {voices.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.name} (Cloned - {v.language})
                    </option>
                  ))}
                </optgroup>
              )}
              
              <optgroup label="🎙️ Studio Narrators">
                {filteredBuiltin.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name} ({v.description})
                  </option>
                ))}
              </optgroup>
            </select>

            {selectedClonedVoice ? (
              <div className="p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-[11px] text-emerald-300 space-y-0.5">
                <div className="font-semibold flex items-center justify-between">
                  <span>Cloned Voice Active: {selectedClonedVoice.name}</span>
                  <span className="font-mono text-[10px] opacity-80">{selectedClonedVoice.model_engine}</span>
                </div>
                <p className="text-emerald-400/80 text-[10px]">
                  Conditioned on your saved speaker profile ({selectedClonedVoice.id}).
                </p>
              </div>
            ) : (
              <div className="p-2 rounded-lg bg-studio-850 border border-studio-800 text-[10px] text-slate-400">
                Built-in narrator selected. Switch to a profile under <strong>My Cloned Voices</strong> above to clone your voice.
              </div>
            )}
          </div>

          {/* Speed Slider */}
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-300">Speaking Pace</span>
              <span className="text-emerald-400 font-bold">{speed.toFixed(2)}x</span>
            </div>
            <input
              type="range"
              min="0.6"
              max="1.6"
              step="0.05"
              value={speed}
              onChange={(e) => setSpeed(parseFloat(e.target.value))}
              className="w-full h-1.5 bg-studio-800 rounded-lg appearance-none cursor-pointer accent-indigo-500"
            />
            <div className="flex justify-between text-[10px] text-slate-500 font-medium">
              <span>0.6x (Slow)</span>
              <span>1.0x (Normal)</span>
              <span>1.6x (Fast)</span>
            </div>
          </div>

          {/* Voice Similarity (Only for Cloned Voices) */}
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-300">Voice Similarity (Tone Strength)</span>
              <span className="text-indigo-400 font-bold">{similarity.toFixed(2)}</span>
            </div>
            <input
              type="range"
              min="0.1"
              max="0.8"
              step="0.05"
              value={similarity}
              onChange={(e) => setSimilarity(parseFloat(e.target.value))}
              className="w-full h-1.5 bg-studio-800 rounded-lg appearance-none cursor-pointer accent-indigo-500"
            />
            <span className="text-[11px] text-slate-400 block leading-tight">Controls how strongly the reference tone color is applied to the output.</span>
          </div>
        </div>
      </div>
    </div>
  );
};
