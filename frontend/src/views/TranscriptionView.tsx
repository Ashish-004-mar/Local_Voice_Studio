import React, { useState, useRef } from 'react';
import {
  Subtitles,
  Upload,
  Play,
  Download,
  FileText,
  Clock,
  Sparkles,
  CheckCircle2,
  Volume2,
  Layers,
  Edit3,
  Copy
} from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';
import { transcribeAudioFile } from '../services/api';

export const TranscriptionView: React.FC = () => {
  const { playAudio, showToast } = useStudioStore();
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [fileAudioUrl, setFileAudioUrl] = useState<string | null>(null);
  const [language, setLanguage] = useState<string>('hi');
  const [scriptType, setScriptType] = useState<string>('devanagari');
  const [isTranscribing, setIsTranscribing] = useState<boolean>(false);
  const [result, setResult] = useState<any | null>(null);
  const [editableText, setEditableText] = useState<string>('');
  const [activeTab, setActiveTab] = useState<'transcript' | 'segments' | 'srt'>('transcript');

  const audioRef = useRef<HTMLAudioElement | null>(null);

  const handleFileSelect = (file: File) => {
    setSelectedFile(file);
    if (fileAudioUrl) {
      URL.revokeObjectURL(fileAudioUrl);
    }
    const url = URL.createObjectURL(file);
    setFileAudioUrl(url);
    setResult(null);
  };

  const handleTranscribe = async () => {
    if (!selectedFile) {
      showToast('Please select an audio file to transcribe.', 'error');
      return;
    }

    setIsTranscribing(true);
    setResult(null);

    try {
      showToast('Transcribing audio locally with multilingual Whisper CPU...', 'info');
      const res = await transcribeAudioFile(selectedFile, language || undefined, scriptType);
      setResult(res);
      setEditableText(res.text);
      showToast(`Transcribed ${res.duration}s in ${res.elapsed_seconds}s!`, 'success');
    } catch (e: any) {
      showToast(e.message || 'Transcription failed', 'error');
    } finally {
      setIsTranscribing(false);
    }
  };

  const seekToTime = (seconds: number) => {
    if (audioRef.current) {
      audioRef.current.currentTime = seconds;
      audioRef.current.play();
    }
  };

  const downloadTextFile = (content: string, filename: string) => {
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    showToast('Copied to clipboard!', 'info');
  };

  return (
    <div className="p-8 max-w-6xl mx-auto space-y-6 pb-24">
      {/* Header */}
      <div>
        <div className="flex items-center space-x-2 mb-1">
          <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 font-bold border border-indigo-500/30">
            LOCAL MULTILINGUAL ASR & SUBTITLES
          </span>
          <span className="text-xs text-slate-400">• Hindi Devanagari, Hinglish & Indian English</span>
        </div>
        <h2 className="text-2xl font-bold text-white tracking-tight">Transcription & Subtitles Studio</h2>
        <p className="text-slate-400 text-sm">Transcribe audio into proper Devanagari Hindi or code-mixed Hinglish, preserve English terminology, and export YouTube SRT/VTT subtitles.</p>
      </div>

      {/* Upload & Options Card */}
      <div className="bg-studio-900 border border-studio-800 rounded-xl p-6 space-y-5 shadow-xl">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* File Picker */}
          <div>
            <label className="text-xs font-semibold text-slate-300 block mb-2">Select Audio File (WAV, MP3, M4A, FLAC)</label>
            <div className="flex items-center space-x-3">
              <label className="cursor-pointer px-4 py-2.5 rounded-xl bg-studio-850 hover:bg-studio-800 border border-studio-700 text-slate-200 text-xs font-semibold flex items-center space-x-2 transition shadow">
                <Upload className="w-4 h-4 text-indigo-400" />
                <span className="truncate max-w-[140px]">{selectedFile ? selectedFile.name : 'Choose Audio File'}</span>
                <input
                  type="file"
                  accept="audio/*"
                  onChange={(e) => {
                    if (e.target.files?.[0]) handleFileSelect(e.target.files[0]);
                  }}
                  className="hidden"
                />
              </label>
              {selectedFile && (
                <span className="text-xs text-emerald-400 font-medium">
                  {(selectedFile.size / (1024 * 1024)).toFixed(1)} MB
                </span>
              )}
            </div>
          </div>

          {/* Spoken Language Dropdown */}
          <div>
            <label className="text-xs font-semibold text-slate-300 block mb-2">Spoken Language</label>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg px-3 py-2 text-xs focus:outline-none"
            >
              <option value="hi">Hindi (हिन्दी)</option>
              <option value="en-in">English (India)</option>
              <option value="en">English (US / UK / Global)</option>
              <option value="">Auto-Detect Language</option>
              <option value="bn">Bengali (বাংলা)</option>
              <option value="mr">Marathi (मराठी)</option>
              <option value="ta">Tamil (தமிழ்)</option>
              <option value="te">Telugu (తెలుగు)</option>
              <option value="gu">Gujarati (ગુજરાતી)</option>
              <option value="pa">Punjabi (ਪੰਜਾਬੀ)</option>
              <option value="kn">Kannada (ಕನ್ನಡ)</option>
              <option value="ml">Malayalam (മലയാളം)</option>
            </select>
          </div>

          {/* Output Script Dropdown */}
          <div>
            <label className="text-xs font-semibold text-slate-300 block mb-2">Output Writing Script</label>
            <select
              value={scriptType}
              onChange={(e) => setScriptType(e.target.value)}
              className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg px-3 py-2 text-xs focus:outline-none"
            >
              <option value="devanagari">Hindi — Devanagari (देवनागरी) [Default]</option>
              <option value="mixed">Hindi + English Mixed (Code-Switched)</option>
              <option value="romanized">Hindi — Romanized</option>
              <option value="english">Standard Latin (English)</option>
            </select>
          </div>
        </div>

        {/* Audio Player if file loaded */}
        {fileAudioUrl && (
          <div className="p-3 bg-studio-850 rounded-lg border border-studio-800 flex items-center justify-between">
            <div className="flex items-center space-x-2 text-xs text-slate-300">
              <Volume2 className="w-4 h-4 text-indigo-400" />
              <span className="font-semibold text-white">{selectedFile?.name}</span>
            </div>
            <audio ref={audioRef} src={fileAudioUrl} controls className="h-8 max-w-sm" />
          </div>
        )}

        <div className="flex items-center justify-between pt-4 border-t border-studio-800">
          <span className="text-xs text-slate-400 flex items-center space-x-1.5">
            <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
            <span>Devanagari Script Normalization • Preserves English Terminology • Whisper CPU</span>
          </span>

          <button
            onClick={handleTranscribe}
            disabled={isTranscribing || !selectedFile}
            className="px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-sm flex items-center space-x-2 shadow-lg shadow-indigo-600/30 transition disabled:opacity-50"
          >
            {isTranscribing ? (
              <>
                <div className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                <span>Transcribing & Normalizing...</span>
              </>
            ) : (
              <>
                <FileText className="w-4 h-4" />
                <span>Start Local Transcription</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Transcription Results Card */}
      {result && (
        <div className="bg-studio-900 border border-studio-800 rounded-xl p-6 space-y-6 shadow-xl animate-fade-in">
          {/* Metadata bar */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-studio-800 pb-4">
            <div>
              <div className="flex items-center space-x-2">
                <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                <h3 className="font-bold text-base text-white">Transcription Completed</h3>
              </div>
              <div className="flex items-center space-x-3 text-xs text-slate-400 mt-1">
                <span>Language: <strong className="text-indigo-400 uppercase">{result.language}</strong></span>
                <span>•</span>
                <span>Script: <strong className="text-emerald-400 uppercase">{result.script_type || scriptType}</strong></span>
                <span>•</span>
                <span>Duration: <strong className="text-white">{result.duration}s</strong></span>
                <span>•</span>
                <span>Processed in: <strong className="text-white">{result.elapsed_seconds}s</strong></span>
              </div>
            </div>

            {/* Export buttons */}
            <div className="flex items-center space-x-2">
              <button
                onClick={() => copyToClipboard(editableText)}
                className="px-3 py-1.5 bg-studio-800 hover:bg-studio-750 text-slate-300 hover:text-white rounded-lg text-xs font-semibold flex items-center space-x-1.5 transition"
                title="Copy Transcript"
              >
                <Copy className="w-3.5 h-3.5" />
                <span>Copy</span>
              </button>

              <button
                onClick={() => downloadTextFile(editableText, 'transcript.txt')}
                className="px-3 py-1.5 bg-studio-800 hover:bg-studio-750 text-slate-300 hover:text-white rounded-lg text-xs font-semibold flex items-center space-x-1.5 transition"
              >
                <Download className="w-3.5 h-3.5" />
                <span>TXT</span>
              </button>

              <button
                onClick={() => downloadTextFile(result.srt, 'subtitles.srt')}
                className="px-3 py-1.5 bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-300 rounded-lg text-xs font-semibold flex items-center space-x-1.5 border border-indigo-500/30 transition"
              >
                <Download className="w-3.5 h-3.5" />
                <span>SRT</span>
              </button>

              <button
                onClick={() => downloadTextFile(result.vtt, 'subtitles.vtt')}
                className="px-3 py-1.5 bg-studio-800 hover:bg-studio-750 text-slate-300 hover:text-white rounded-lg text-xs font-semibold flex items-center space-x-1.5 transition"
              >
                <Download className="w-3.5 h-3.5" />
                <span>VTT</span>
              </button>
            </div>
          </div>

          {/* View Mode Tabs */}
          <div className="flex border-b border-studio-800 space-x-6 text-xs font-semibold">
            <button
              onClick={() => setActiveTab('transcript')}
              className={`pb-2 transition ${activeTab === 'transcript' ? 'text-indigo-400 border-b-2 border-indigo-500' : 'text-slate-400 hover:text-white'}`}
            >
              Full Script Editor
            </button>
            <button
              onClick={() => setActiveTab('segments')}
              className={`pb-2 transition ${activeTab === 'segments' ? 'text-indigo-400 border-b-2 border-indigo-500' : 'text-slate-400 hover:text-white'}`}
            >
              Interactive Timeline ({result.segments?.length || 0} Segments)
            </button>
            <button
              onClick={() => setActiveTab('srt')}
              className={`pb-2 transition ${activeTab === 'srt' ? 'text-indigo-400 border-b-2 border-indigo-500' : 'text-slate-400 hover:text-white'}`}
            >
              SRT Subtitle Preview
            </button>
          </div>

          {/* Tab 1: Full Script Editor */}
          {activeTab === 'transcript' && (
            <div className="space-y-3">
              <div className="flex items-center justify-between text-xs text-slate-400">
                <span className="flex items-center space-x-1.5">
                  <Edit3 className="w-3.5 h-3.5 text-indigo-400" />
                  <span>Editable Script (You can edit proper names, dates, or terms here)</span>
                </span>
                <span>{editableText.split(/\s+/).filter(Boolean).length} words</span>
              </div>
              <textarea
                value={editableText}
                onChange={(e) => setEditableText(e.target.value)}
                rows={8}
                className="w-full bg-studio-850 border border-studio-750 text-slate-100 rounded-xl p-4 text-sm font-sans leading-relaxed focus:outline-none focus:border-indigo-500"
              />
            </div>
          )}

          {/* Tab 2: Interactive Segments */}
          {activeTab === 'segments' && (
            <div className="space-y-2 max-h-96 overflow-y-auto pr-2 divide-y divide-studio-800">
              {result.segments?.map((seg: any) => (
                <div key={seg.id} className="py-2.5 flex items-start justify-between gap-4 group hover:bg-studio-850/40 px-2 rounded-lg transition">
                  <div className="flex items-start space-x-3">
                    <button
                      onClick={() => seekToTime(seg.start)}
                      className="p-1.5 rounded-lg bg-indigo-600/20 group-hover:bg-indigo-600/40 text-indigo-400 mt-0.5 transition"
                      title="Play from this timestamp"
                    >
                      <Play className="w-3 h-3 fill-indigo-400" />
                    </button>
                    <div>
                      <span className="text-[11px] font-mono text-slate-500 block mb-0.5">
                        {seg.start}s ➔ {seg.end}s
                      </span>
                      <p className="text-xs text-slate-200 font-sans">{seg.text}</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Tab 3: SRT Preview */}
          {activeTab === 'srt' && (
            <pre className="p-4 bg-studio-850 rounded-xl text-xs font-mono text-slate-300 max-h-96 overflow-y-auto border border-studio-800 whitespace-pre-wrap">
              {result.srt}
            </pre>
          )}
        </div>
      )}
    </div>
  );
};
