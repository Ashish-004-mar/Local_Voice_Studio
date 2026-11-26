import React, { useRef, useState, useEffect } from 'react';
import { Play, Pause, Square, Volume2, Download, X } from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';

export const GlobalPlayer: React.FC = () => {
  const { activeAudioUrl, activeAudioTitle, isPlaying, pauseAudio, playAudio, stopAudio } = useStudioStore();
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [volume, setVolume] = useState(1.0);

  useEffect(() => {
    if (!audioRef.current || !activeAudioUrl) return;

    // Prefer clean .wav sibling if .webm was passed
    const cleanUrl = activeAudioUrl.replace(/\.webm$/i, '.wav');
    const fullUrl = cleanUrl.startsWith('http') ? cleanUrl : `http://localhost:8000${cleanUrl}`;
    audioRef.current.src = fullUrl;
    audioRef.current.play().catch(e => console.log('Autoplay deferred:', e));
  }, [activeAudioUrl]);

  useEffect(() => {
    if (!audioRef.current) return;
    if (isPlaying) {
      audioRef.current.play().catch(() => {});
    } else {
      audioRef.current.pause();
    }
  }, [isPlaying]);

  if (!activeAudioUrl) return null;

  const togglePlay = () => {
    if (isPlaying) {
      pauseAudio();
    } else if (activeAudioUrl) {
      playAudio(activeAudioUrl, activeAudioTitle || undefined);
    }
  };

  const handleTimeUpdate = () => {
    if (audioRef.current) {
      setCurrentTime(audioRef.current.currentTime);
      if (isFinite(audioRef.current.duration) && audioRef.current.duration > 0) {
        setDuration(audioRef.current.duration);
      }
    }
  };

  const handleSeek = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = parseFloat(e.target.value);
    if (audioRef.current) {
      audioRef.current.currentTime = val;
      setCurrentTime(val);
    }
  };

  const handleVolumeChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = parseFloat(e.target.value);
    setVolume(val);
    if (audioRef.current) {
      audioRef.current.volume = val;
    }
  };

  const formatTime = (sec: number) => {
    if (isNaN(sec) || !isFinite(sec)) return '0:00';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${m}:${s < 10 ? '0' : ''}${s}`;
  };

  const downloadUrl = activeAudioUrl.startsWith('http') ? activeAudioUrl : `http://localhost:8000${activeAudioUrl}`;

  return (
    <div className="fixed bottom-0 left-64 right-0 bg-studio-900/95 backdrop-blur-md border-t border-studio-800 px-6 py-3 flex items-center justify-between z-50 shadow-2xl">
      <audio
        ref={audioRef}
        onLoadedMetadata={() => {
          if (audioRef.current && isFinite(audioRef.current.duration)) {
            setDuration(audioRef.current.duration);
          }
        }}
        onTimeUpdate={handleTimeUpdate}
        onEnded={() => pauseAudio()}
      />

      {/* Info */}
      <div className="w-64 truncate">
        <h4 className="text-sm font-semibold text-white truncate">{activeAudioTitle || 'Generated Audio'}</h4>
        <span className="text-xs text-emerald-400">Local Studio Master Output</span>
      </div>

      {/* Controls and Scrub Bar */}
      <div className="flex-1 max-w-2xl px-6 flex flex-col items-center">
        <div className="flex items-center space-x-3 mb-1">
          <button
            onClick={togglePlay}
            className="w-9 h-9 rounded-full bg-indigo-600 hover:bg-indigo-500 text-white flex items-center justify-center shadow-lg transition-transform active:scale-95"
          >
            {isPlaying ? <Pause className="w-4 h-4 fill-white" /> : <Play className="w-4 h-4 fill-white translate-x-0.5" />}
          </button>
          <button
            onClick={stopAudio}
            className="w-7 h-7 rounded-full bg-studio-800 hover:bg-studio-700 text-slate-400 flex items-center justify-center transition"
          >
            <Square className="w-3 h-3 fill-slate-400" />
          </button>
        </div>

        <div className="w-full flex items-center space-x-3 text-xs text-slate-400">
          <span>{formatTime(currentTime)}</span>
          <input
            type="range"
            min={0}
            max={duration || 100}
            step={0.1}
            value={currentTime}
            onChange={handleSeek}
            className="flex-1 h-1.5 bg-studio-800 rounded-lg appearance-none cursor-pointer accent-indigo-500"
          />
          <span>{formatTime(duration)}</span>
        </div>
      </div>

      {/* Volume and Actions */}
      <div className="w-64 flex items-center justify-end space-x-4">
        <div className="flex items-center space-x-2">
          <Volume2 className="w-4 h-4 text-slate-400" />
          <input
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={volume}
            onChange={handleVolumeChange}
            className="w-20 h-1.5 bg-studio-800 rounded-lg appearance-none cursor-pointer accent-indigo-500"
          />
        </div>
        <a
          href={downloadUrl}
          download
          className="p-1.5 rounded-lg bg-studio-800 hover:bg-studio-700 text-slate-300 hover:text-white transition"
          title="Download WAV Audio"
        >
          <Download className="w-4 h-4" />
        </a>
        <button
          onClick={stopAudio}
          className="p-1.5 rounded-lg hover:bg-studio-800 text-slate-400 hover:text-white transition"
          title="Close player"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
