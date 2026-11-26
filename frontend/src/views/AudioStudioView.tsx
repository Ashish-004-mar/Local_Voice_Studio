import React, { useState, useEffect } from 'react';
import {
  Sliders,
  Play,
  Volume2,
  Scissors,
  Music,
  Plus,
  Download,
  Sparkles,
  Layers,
  ArrowRight
} from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';
import { fetchProjects, mixAudioTracks, exportAudioFile, fetchWaveformPeaks } from '../services/api';
import { Project } from '../types';

export const AudioStudioView: React.FC = () => {
  const { activeProject, playAudio, showToast } = useStudioStore();
  const [voicePath, setVoicePath] = useState<string>('');
  const [voiceVol, setVoiceVol] = useState<number>(1.0);
  const [bgmVol, setBgmVol] = useState<number>(0.2);
  const [sfxVol, setSfxVol] = useState<number>(0.5);
  const [waveformPeaks, setWaveformPeaks] = useState<number[]>([]);
  const [isMixing, setIsMixing] = useState<boolean>(false);
  const [isExporting, setIsExporting] = useState<boolean>(false);
  const [mixedAudioUrl, setMixedAudioUrl] = useState<string | null>(null);

  // Export Settings Modal / Form
  const [exportFormat, setExportFormat] = useState<string>('wav');
  const [sampleRate, setSampleRate] = useState<number>(48000);
  const [bitDepth, setBitDepth] = useState<number>(24);
  const [bitrate, setBitrate] = useState<string>('320k');
  const [normalizeLufs, setNormalizeLufs] = useState<number | null>(-14.0);
  const [exportedFile, setExportedFile] = useState<any | null>(null);

  useEffect(() => {
    if (activeProject && activeProject.assembled_audio_path) {
      setVoicePath(activeProject.assembled_audio_path);
      fetchWaveformPeaks(activeProject.assembled_audio_path).then(setWaveformPeaks).catch(console.error);
    }
  }, [activeProject]);

  const handleMix = async () => {
    if (!voicePath) {
      showToast('No voice narration track loaded. Assemble a project or load an audio file first.', 'error');
      return;
    }

    setIsMixing(true);
    try {
      showToast('Rendering multi-track audio mixdown...', 'info');
      const res = await mixAudioTracks({
        voice_path: voicePath,
        voice_vol: voiceVol,
        bgm_vol: bgmVol,
        sfx_vol: sfxVol
      });
      setMixedAudioUrl(res.audio_url);
      showToast('Multi-track mixdown ready!', 'success');
      playAudio(res.audio_url, 'Multi-Track Mixdown');
    } catch (e: any) {
      showToast(e.message || 'Mixdown failed', 'error');
    } finally {
      setIsMixing(false);
    }
  };

  const handleExport = async () => {
    const targetPath = voicePath;
    if (!targetPath) {
      showToast('No audio track selected for export.', 'error');
      return;
    }

    setIsExporting(true);
    try {
      showToast('Exporting broadcast-ready audio with FFmpeg...', 'info');
      const res = await exportAudioFile({
        audio_path: targetPath,
        format: exportFormat,
        sample_rate: sampleRate,
        bit_depth: bitDepth,
        bitrate: bitrate,
        channels: 2,
        normalize_lufs: normalizeLufs,
        custom_name: `${activeProject?.title ? activeProject.title.replace(/\s+/g, '_') : 'narration'}_master.${exportFormat}`
      });
      setExportedFile(res);
      showToast(`Exported ${res.filename} successfully!`, 'success');
    } catch (e: any) {
      showToast(e.message || 'Export failed', 'error');
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div className="p-8 max-w-6xl mx-auto space-y-6 pb-24">
      {/* Header */}
      <div>
        <div className="flex items-center space-x-2 mb-1">
          <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 font-bold border border-indigo-500/30">
            AUDIO STUDIO & MULTI-TRACK MIXER
          </span>
          <span className="text-xs text-slate-400">• FFmpeg Broadcast Standards</span>
        </div>
        <h2 className="text-2xl font-bold text-white tracking-tight">Audio Studio & Export</h2>
        <p className="text-slate-400 text-sm">Fine-tune voice narration, mix background music with ducking, and export professional audio for YouTube.</p>
      </div>

      {/* Waveform Visualization Canvas */}
      <div className="bg-studio-900 border border-studio-800 rounded-xl p-5 shadow-lg space-y-3">
        <div className="flex items-center justify-between text-xs text-slate-400">
          <span className="font-semibold text-white flex items-center space-x-2">
            <Sliders className="w-4 h-4 text-indigo-400" />
            <span>Master Timeline Waveform</span>
          </span>
          <span>{activeProject ? activeProject.title : 'No Project Loaded'}</span>
        </div>

        {/* Visual Waveform Bars */}
        <div className="h-28 bg-studio-850 rounded-lg p-3 flex items-center justify-between space-x-1 overflow-hidden border border-studio-800">
          {waveformPeaks.length === 0 ? (
            <div className="w-full text-center text-xs text-slate-500">
              Assemble narration in Documentary Studio to view interactive waveform.
            </div>
          ) : (
            waveformPeaks.map((peak, idx) => (
              <div
                key={idx}
                className="flex-1 bg-gradient-to-t from-indigo-600 to-emerald-400 rounded-full transition-all duration-150"
                style={{ height: `${Math.max(6, peak * 100)}%` }}
              />
            ))
          )}
        </div>
      </div>

      {/* Multi-Track Mixer Section */}
      <div className="bg-studio-900 border border-studio-800 rounded-xl p-6 space-y-6 shadow-xl">
        <div className="flex items-center justify-between border-b border-studio-800 pb-3">
          <h3 className="font-bold text-base text-white flex items-center space-x-2">
            <Layers className="w-4 h-4 text-emerald-400" />
            <span>Multi-Track Audio Channels</span>
          </h3>
          <button
            onClick={handleMix}
            disabled={isMixing || !voicePath}
            className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs flex items-center space-x-1.5 transition disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5 fill-white" />
            <span>{isMixing ? 'Mixing...' : 'Render Mix Preview'}</span>
          </button>
        </div>

        {/* Track 1: Voice Narration */}
        <div className="p-4 bg-studio-850 border border-studio-800 rounded-xl flex items-center justify-between gap-6">
          <div className="w-48 truncate">
            <div className="flex items-center space-x-2">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-400" />
              <h4 className="text-sm font-bold text-white">Voice Track</h4>
            </div>
            <span className="text-[11px] text-slate-400 truncate block mt-0.5">
              {voicePath ? 'Active Project Narration' : 'No track loaded'}
            </span>
          </div>

          <div className="flex-1 flex items-center space-x-4">
            <Volume2 className="w-4 h-4 text-slate-400 shrink-0" />
            <input
              type="range"
              min="0"
              max="1.5"
              step="0.05"
              value={voiceVol}
              onChange={(e) => setVoiceVol(parseFloat(e.target.value))}
              className="flex-1 h-1.5 bg-studio-800 rounded-lg appearance-none cursor-pointer accent-emerald-500"
            />
            <span className="text-xs font-mono text-emerald-400 w-12 text-right">
              {Math.round(voiceVol * 100)}%
            </span>
          </div>
        </div>

        {/* Track 2: Background Music */}
        <div className="p-4 bg-studio-850 border border-studio-800 rounded-xl flex items-center justify-between gap-6">
          <div className="w-48 truncate">
            <div className="flex items-center space-x-2">
              <span className="w-2.5 h-2.5 rounded-full bg-indigo-400" />
              <h4 className="text-sm font-bold text-white">Music (BGM)</h4>
            </div>
            <span className="text-[11px] text-slate-400 block mt-0.5">Atmospheric soundtrack</span>
          </div>

          <div className="flex-1 flex items-center space-x-4">
            <Volume2 className="w-4 h-4 text-slate-400 shrink-0" />
            <input
              type="range"
              min="0"
              max="1.0"
              step="0.05"
              value={bgmVol}
              onChange={(e) => setBgmVol(parseFloat(e.target.value))}
              className="flex-1 h-1.5 bg-studio-800 rounded-lg appearance-none cursor-pointer accent-indigo-500"
            />
            <span className="text-xs font-mono text-indigo-400 w-12 text-right">
              {Math.round(bgmVol * 100)}%
            </span>
          </div>
        </div>

        {/* Track 3: Sound Effects */}
        <div className="p-4 bg-studio-850 border border-studio-800 rounded-xl flex items-center justify-between gap-6">
          <div className="w-48 truncate">
            <div className="flex items-center space-x-2">
              <span className="w-2.5 h-2.5 rounded-full bg-amber-400" />
              <h4 className="text-sm font-bold text-white">Sound Effects (SFX)</h4>
            </div>
            <span className="text-[11px] text-slate-400 block mt-0.5">Audio accents & impacts</span>
          </div>

          <div className="flex-1 flex items-center space-x-4">
            <Volume2 className="w-4 h-4 text-slate-400 shrink-0" />
            <input
              type="range"
              min="0"
              max="1.0"
              step="0.05"
              value={sfxVol}
              onChange={(e) => setSfxVol(parseFloat(e.target.value))}
              className="flex-1 h-1.5 bg-studio-800 rounded-lg appearance-none cursor-pointer accent-amber-500"
            />
            <span className="text-xs font-mono text-amber-400 w-12 text-right">
              {Math.round(sfxVol * 100)}%
            </span>
          </div>
        </div>
      </div>

      {/* Export Settings & YouTube Broadcast Preset */}
      <div className="bg-studio-900 border border-studio-800 rounded-xl p-6 space-y-6 shadow-xl">
        <div className="flex items-center justify-between border-b border-studio-800 pb-3">
          <div>
            <h3 className="font-bold text-base text-white flex items-center space-x-2">
              <Download className="w-4 h-4 text-indigo-400" />
              <span>Professional Audio Export (FFmpeg)</span>
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">Deliver studio-grade masters compliant with YouTube audio loudness standards (-14 LUFS).</p>
          </div>

          <button
            onClick={() => {
              setExportFormat('wav');
              setSampleRate(48000);
              setBitDepth(24);
              setNormalizeLufs(-14.0);
              showToast('Loaded YouTube Broadcast Preset (WAV 48kHz, 24-bit, -14 LUFS)', 'info');
            }}
            className="px-3 py-1.5 rounded-lg bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-400 text-xs font-semibold border border-indigo-500/20 transition"
          >
            Apply YouTube Preset
          </button>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <label className="text-xs font-medium text-slate-300 block mb-1">Container Format</label>
            <select
              value={exportFormat}
              onChange={(e) => setExportFormat(e.target.value)}
              className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg p-2 text-xs focus:outline-none"
            >
              <option value="wav">WAV (Lossless PCM)</option>
              <option value="mp3">MP3 (High Bitrate)</option>
              <option value="flac">FLAC (Compressed Lossless)</option>
              <option value="ogg">OGG (Vorbis)</option>
            </select>
          </div>

          <div>
            <label className="text-xs font-medium text-slate-300 block mb-1">Sample Rate</label>
            <select
              value={sampleRate}
              onChange={(e) => setSampleRate(parseInt(e.target.value))}
              className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg p-2 text-xs focus:outline-none"
            >
              <option value="48000">48,000 Hz (Video Standard)</option>
              <option value="44100">44,100 Hz (CD Audio)</option>
              <option value="24000">24,000 Hz (Native Kokoro)</option>
            </select>
          </div>

          <div>
            <label className="text-xs font-medium text-slate-300 block mb-1">Bit Depth / Bitrate</label>
            {exportFormat === 'wav' ? (
              <select
                value={bitDepth}
                onChange={(e) => setBitDepth(parseInt(e.target.value))}
                className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg p-2 text-xs focus:outline-none"
              >
                <option value="24">24-bit (Studio Master)</option>
                <option value="16">16-bit (Standard PCM)</option>
              </select>
            ) : (
              <select
                value={bitrate}
                onChange={(e) => setBitrate(e.target.value)}
                className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg p-2 text-xs focus:outline-none"
              >
                <option value="320k">320 kbps (Maximum)</option>
                <option value="256k">256 kbps</option>
                <option value="192k">192 kbps</option>
              </select>
            )}
          </div>

          <div>
            <label className="text-xs font-medium text-slate-300 block mb-1">Loudness Target</label>
            <select
              value={normalizeLufs ?? 'none'}
              onChange={(e) => setNormalizeLufs(e.target.value === 'none' ? null : parseFloat(e.target.value))}
              className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg p-2 text-xs focus:outline-none"
            >
              <option value="-14.0">-14 LUFS (YouTube / Spotify)</option>
              <option value="-16.0">-16 LUFS (Apple Podcasts)</option>
              <option value="-23.0">-23 LUFS (Broadcast Standard)</option>
              <option value="none">No Normalization</option>
            </select>
          </div>
        </div>

        <div className="flex items-center justify-between pt-4 border-t border-studio-800">
          <span className="text-xs text-slate-400">Audio will be written to local storage directory.</span>
          <button
            onClick={handleExport}
            disabled={isExporting}
            className="px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-sm flex items-center space-x-2 shadow-lg shadow-indigo-600/30 transition disabled:opacity-50"
          >
            {isExporting ? (
              <>
                <div className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                <span>Exporting with FFmpeg...</span>
              </>
            ) : (
              <>
                <Download className="w-4 h-4" />
                <span>Export Final Master Audio</span>
              </>
            )}
          </button>
        </div>

        {/* Download Link when finished */}
        {exportedFile && (
          <div className="p-4 bg-emerald-950/40 border border-emerald-500/40 rounded-xl flex items-center justify-between animate-fade-in">
            <div>
              <span className="text-xs font-semibold text-white block">Export Complete: {exportedFile.filename}</span>
              <span className="text-[11px] text-emerald-400">Saved to {exportedFile.output_path}</span>
            </div>
            <a
              href={`http://localhost:8000${exportedFile.download_url}`}
              download
              className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center space-x-1.5 transition"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Download File</span>
            </a>
          </div>
        )}
      </div>
    </div>
  );
};
