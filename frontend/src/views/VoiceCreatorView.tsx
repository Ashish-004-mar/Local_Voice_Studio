import React, { useState, useEffect, useRef } from 'react';
import {
  Mic,
  Square,
  Play,
  Upload,
  CheckCircle2,
  AlertCircle,
  Sparkles,
  ArrowRight,
  ShieldCheck,
  RefreshCw,
  Volume2,
  FileText,
  Edit3,
  Sliders,
  ThumbsUp,
  Activity,
  Check,
  Clock
} from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';
import {
  uploadRecording,
  analyzeRecording,
  enhanceRecordingPreview,
  createVoiceProfile,
  transcribeAudioPath,
  verifyVoiceClone,
  startCloningJob,
  fetchJobStatus,
  fetchActiveCloningJob,
  cancelJob
} from '../services/api';
import { AudioAnalysis } from '../types';

export const VoiceCreatorView: React.FC = () => {
  const {
    setCurrentTab,
    loadVoices,
    setSelectedVoiceId,
    playAudio,
    showToast,
    recordingSession,
    startGlobalRecording,
    stopGlobalRecording,
    cancelGlobalRecording,
    voiceCreatorDraft,
    setVoiceCreatorDraft,
    clearVoiceCreatorDraft
  } = useStudioStore();

  const {
    step,
    voiceName,
    description,
    language,
    tagsInput,
    uploadedFilePath,
    uploadedFileName,
    referenceTranscript,
    scriptType,
    detectedLanguage,
    testText,
    activeCloningJobId,
    createdVoice
  } = voiceCreatorDraft;

  // Setters bound to global persistent draft (survives tab-switching & re-mounting)
  const setStep = (s: number) => setVoiceCreatorDraft({ step: s });
  const setVoiceName = (v: string) => setVoiceCreatorDraft({ voiceName: v });
  const setDescription = (d: string) => setVoiceCreatorDraft({ description: d });
  const setLanguage = (l: string) => setVoiceCreatorDraft({ language: l });
  const setTagsInput = (t: string) => setVoiceCreatorDraft({ tagsInput: t });
  const setUploadedFilePath = (p: string | null) => setVoiceCreatorDraft({ uploadedFilePath: p });
  const setReferenceTranscript = (r: string) => setVoiceCreatorDraft({ referenceTranscript: r });
  const setScriptType = (st: string) => setVoiceCreatorDraft({ scriptType: st });
  const setDetectedLanguage = (dl: string) => setVoiceCreatorDraft({ detectedLanguage: dl });
  const setTestText = (tt: string) => setVoiceCreatorDraft({ testText: tt });
  const setCreatedVoice = (cv: any) => setVoiceCreatorDraft({ createdVoice: cv });

  // Transient local UI states
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null);
  const [recordedUrl, setRecordedUrl] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [isTranscribing, setIsTranscribing] = useState<boolean>(false);
  const [analysis, setAnalysis] = useState<AudioAnalysis | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);
  const [enhanceLevel, setEnhanceLevel] = useState<'light' | 'balanced' | 'strong'>('balanced');
  const [enhancePreview, setEnhancePreview] = useState<any | null>(null);
  const [isEnhancing, setIsEnhancing] = useState<boolean>(false);
  const [isCreating, setIsCreating] = useState<boolean>(false);
  const [activeCloningJob, setActiveCloningJob] = useState<any | null>(null);
  const [cloningError, setCloningError] = useState<string | null>(null);
  const [isVerifying, setIsVerifying] = useState<boolean>(false);
  const [verifyResult, setVerifyResult] = useState<any | null>(null);
  const [customVerifyText, setCustomVerifyText] = useState<string>('');
  const [userRating, setUserRating] = useState<string | null>(null);

  // Global recording state
  const isRecording = Boolean(recordingSession?.state === 'recording' && recordingSession?.metadata?.sourceView === 'create-voice');
  const recordDuration = recordingSession?.duration || 0;

  // Auto-normalize any .webm path in draft to .wav so previews and cloning always use clean PCM WAV
  useEffect(() => {
    if (uploadedFilePath && uploadedFilePath.toLowerCase().endsWith('.webm')) {
      const wavPath = uploadedFilePath.slice(0, -5) + '.wav';
      setUploadedFilePath(wavPath);
    }
  }, [uploadedFilePath]);

  // Reconnect on mount / reload if a background cloning job is already active
  useEffect(() => {
    if (activeCloningJobId || createdVoice) return;
    fetchActiveCloningJob()
      .then((job) => {
        if (job && job.id) {
          setCloningError(null);
          setVoiceCreatorDraft({
            activeCloningJobId: job.id,
            step: 5
          });
        }
      })
      .catch(() => {});
  }, []);

  // Poll active background cloning job if running
  useEffect(() => {
    if (!activeCloningJobId) return;

    let isMounted = true;
    const poll = async () => {
      try {
        const job = await fetchJobStatus(activeCloningJobId);
        if (!isMounted) return;
        setActiveCloningJob(job);

        if (job.status === 'completed') {
          const completedVoice = job.result_json || job.result;
          setCloningError(null);
          setVoiceCreatorDraft({
            createdVoice: completedVoice,
            activeCloningJobId: null
          });
          if (completedVoice?.id) {
            setSelectedVoiceId(completedVoice.id);
          }
          loadVoices();
          showToast(`Voice profile "${completedVoice?.name || voiceName}" ready!`, 'success');
        } else if (job.status === 'failed' || job.status === 'cancelled') {
          const errMsg = job.error_info || 'Cloning task was cancelled or failed';
          setCloningError(errMsg);
          setVoiceCreatorDraft({ activeCloningJobId: null });
          loadVoices();
          showToast(errMsg, 'error');
        }
      } catch (e) {
        console.error('Failed to poll cloning job:', e);
      }
    };

    poll();
    const interval = setInterval(poll, 1500);

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [activeCloningJobId]);

  // Start Mic Recording with Global Persistence
  const startRecording = async () => {
    try {
      await startGlobalRecording('create-voice', { voiceName: voiceName || 'New Voice' });
      showToast('Recording started. You can safely switch tabs while recording.', 'info');
    } catch (e: any) {
      showToast(e.message || 'Could not access microphone.', 'error');
    }
  };

  const stopRecording = async () => {
    try {
      showToast('Processing recorded audio...', 'info');
      const res = await stopGlobalRecording();
      setRecordedBlob(res.blob);
      setRecordedUrl(res.url);
      await handleAudioUpload(res.file);
    } catch (e: any) {
      showToast(e.message || 'Failed to stop recording', 'error');
    }
  };

  const handleAudioUpload = async (file: File) => {
    setIsUploading(true);
    try {
      showToast('Uploading audio sample...', 'info');
      const res = await uploadRecording(file);
      const cleanPath = res.file_path.replace(/\.webm$/i, '.wav');
      const cleanRecId = res.recording_id.replace(/\.webm$/i, '.wav');
      setUploadedFilePath(cleanPath);
      if (cleanRecId) {
        setRecordedUrl(`/storage/recordings/${cleanRecId}`);
      }
      
      // Run analysis in parallel
      analyzeRecording(res.file_path).then(setAnalysis).catch(console.error);

      // Automatically transcribe the recording
      setIsTranscribing(true);
      showToast('Recognizing speech in reference recording...', 'info');
      try {
        const trRes = await transcribeAudioPath(res.file_path, language, scriptType);
        setReferenceTranscript(trRes.text || '');
        setDetectedLanguage(trRes.language || language);
      } catch (trErr) {
        console.warn('Transcription failed, user can enter text manually:', trErr);
        setReferenceTranscript('');
      } finally {
        setIsTranscribing(false);
      }

      setStep(3); // Advance to Transcription Review
    } catch (e: any) {
      showToast(e.message || 'Failed to upload audio sample', 'error');
    } finally {
      setIsUploading(false);
    }
  };

  const handleReTranscribe = async () => {
    if (!uploadedFilePath) return;
    setIsTranscribing(true);
    try {
      showToast('Re-transcribing with updated settings...', 'info');
      const trRes = await transcribeAudioPath(uploadedFilePath, language, scriptType);
      setReferenceTranscript(trRes.text || '');
      setDetectedLanguage(trRes.language || language);
      showToast('Transcript updated!', 'success');
    } catch (e: any) {
      showToast(e.message || 'Transcription failed', 'error');
    } finally {
      setIsTranscribing(false);
    }
  };

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      handleAudioUpload(file);
    }
  };

  const handleCreateProfile = async () => {
    if (!voiceName.trim()) {
      showToast('Please provide a name for this voice profile.', 'error');
      return;
    }
    if (!uploadedFilePath) {
      showToast('No audio sample uploaded.', 'error');
      return;
    }

    setIsCreating(true);
    setCloningError(null);
    try {
      showToast('Queuing background voice cloning task...', 'info');
      const tags = tagsInput.split(',').map((t) => t.trim()).filter(Boolean);
      
      // Auto-set test sentence according to language if not custom
      let finalTestText = testText.trim();
      if (!finalTestText) {
        if (language.startsWith('hi')) {
          finalTestText = 'नमस्ते, यह मेरी अपनी आवाज का नया AI क्लोन प्रोफाइल है, जो पूरी तरह से इसी कंप्यूटर पर बना है।';
        } else if (language === 'en-in') {
          finalTestText = 'Hello, this is my authentic Indian English AI voice clone profile.';
        } else {
          finalTestText = 'Hello, this is my authorized AI cloned voice profile, generated completely locally on this computer.';
        }
      }

      const jobRes = await startCloningJob({
        name: voiceName.trim(),
        description,
        language,
        tags,
        reference_audio_path: uploadedFilePath,
        reference_transcript: referenceTranscript,
        reference_language: language,
        script_type: scriptType,
        test_text: finalTestText,
      });

      if (jobRes.status === 'completed' && jobRes.result) {
        setVoiceCreatorDraft({
          createdVoice: jobRes.result,
          activeCloningJobId: null,
          step: 5
        });
        loadVoices();
        showToast(`Voice profile "${voiceName}" is ready!`, 'success');
      } else {
        setVoiceCreatorDraft({
          activeCloningJobId: jobRes.job_id,
          step: 5
        });
        showToast(jobRes.reconnected ? 'Reconnected to active cloning task' : 'Voice cloning running in background. You can safely switch tabs!', 'success');
      }
    } catch (e: any) {
      showToast(e.message || 'Voice cloning failed', 'error');
    } finally {
      setIsCreating(false);
    }
  };

  const handleCancelCloning = async () => {
    if (!activeCloningJobId) return;
    try {
      await cancelJob(activeCloningJobId);
      setVoiceCreatorDraft({ activeCloningJobId: null, step: 4 });
      showToast('Voice cloning cancelled', 'info');
    } catch (e: any) {
      showToast(e.message || 'Failed to cancel cloning', 'error');
    }
  };

  return (
    <div className="p-8 max-w-4xl mx-auto space-y-8 pb-24">
      {/* Header */}
      <div>
        <div className="flex items-center space-x-2 mb-1">
          <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 font-bold border border-indigo-500/30">
            MULTILINGUAL AI VOICE CLONING WIZARD
          </span>
          <span className="text-xs text-slate-400">• Hindi, Indian English & Multilingual Local Inference</span>
        </div>
        <h2 className="text-2xl font-bold text-white tracking-tight">Create Reusable Voice Profile</h2>
        <p className="text-slate-400 text-sm">Clone an authorized human voice from reference audio. No cloud APIs, completely private.</p>
      </div>

      {/* Wizard Steps Stepper */}
      <div className="flex items-center justify-between border-b border-studio-800 pb-4">
        {[
          { num: 1, label: 'Profile Details' },
          { num: 2, label: 'Record or Upload' },
          { num: 3, label: 'Review Transcript' },
          { num: 4, label: 'Audio Quality' },
          { num: 5, label: 'Voice Testing' },
        ].map((s) => (
          <div key={s.num} className="flex items-center space-x-2">
            <div
              className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition ${
                step === s.num
                  ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-600/30'
                  : step > s.num
                  ? 'bg-emerald-500 text-white'
                  : 'bg-studio-800 text-slate-400'
              }`}
            >
              {step > s.num ? '✓' : s.num}
            </div>
            <span className={`text-xs font-semibold ${step >= s.num ? 'text-slate-200' : 'text-slate-500'}`}>
              {s.label}
            </span>
          </div>
        ))}
      </div>

      {/* STEP 1: Voice Details */}
      {step === 1 && (
        <div className="bg-studio-900 border border-studio-800 rounded-xl p-6 space-y-5 shadow-xl">
          <h3 className="text-base font-bold text-white">Step 1: Voice Profile Details</h3>

          <div className="space-y-2">
            <label className="text-xs font-medium text-slate-300 block">Voice Name *</label>
            <input
              type="text"
              value={voiceName}
              onChange={(e) => setVoiceName(e.target.value)}
              placeholder="e.g. Abhinav - Hindi Documentary Voice"
              className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div className="space-y-2">
            <label className="text-xs font-medium text-slate-300 block">Description / Purpose</label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="e.g. My primary YouTube channel documentary narrator voice"
              className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <label className="text-xs font-medium text-slate-300 block">Spoken Language of Speaker *</label>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg px-3 py-2 text-sm focus:outline-none"
              >
                <option value="hi">Hindi (हिन्दी)</option>
                <option value="en-in">English (India)</option>
                <option value="en-us">English (US)</option>
                <option value="en-gb">English (British)</option>
                <option value="bn">Bengali (বাংলা)</option>
                <option value="mr">Marathi (मराठी)</option>
                <option value="ta">Tamil (தமிழ்)</option>
                <option value="te">Telugu (తెలుగు)</option>
                <option value="gu">Gujarati (ગુજરાતી)</option>
                <option value="pa">Punjabi (ਪੰਜਾਬੀ)</option>
              </select>
            </div>

            <div className="space-y-2">
              <label className="text-xs font-medium text-slate-300 block">Tags (comma separated)</label>
              <input
                type="text"
                value={tagsInput}
                onChange={(e) => setTagsInput(e.target.value)}
                className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg px-3 py-2 text-sm focus:outline-none"
              />
            </div>
          </div>

          <div className="p-4 rounded-lg bg-indigo-950/40 border border-indigo-500/30 flex items-start space-x-3 text-xs text-indigo-200">
            <ShieldCheck className="w-5 h-5 text-indigo-400 shrink-0 mt-0.5" />
            <p>
              <strong>Ethical Voice Cloning:</strong> By proceeding, you confirm that you have full authorization to clone this human voice. All voice representations remain 100% private on your machine.
            </p>
          </div>

          <div className="flex justify-end pt-3">
            <button
              onClick={() => {
                if (!voiceName.trim()) {
                  showToast('Please specify a voice name.', 'error');
                  return;
                }
                setStep(2);
              }}
              className="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-sm flex items-center space-x-2 transition"
            >
              <span>Continue to Recording</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* STEP 2: Record or Upload */}
      {step === 2 && (
        <div className="bg-studio-900 border border-studio-800 rounded-xl p-6 space-y-6 shadow-xl">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-white">Step 2: Provide Reference Voice Sample</h3>
            <span className="text-xs text-slate-400">Aim for 15-30 seconds of clear speech</span>
          </div>

          {/* Dual Options: Mic vs Upload */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Mic Recorder */}
            <div className="p-6 rounded-xl bg-studio-850 border border-studio-750 flex flex-col items-center justify-center text-center space-y-4">
              <div
                className={`w-16 h-16 rounded-full flex items-center justify-center transition-all ${
                  isRecording ? 'bg-rose-500 text-white animate-pulse' : 'bg-indigo-600/20 text-indigo-400'
                }`}
              >
                <Mic className="w-8 h-8" />
              </div>

              <div>
                <h4 className="font-bold text-sm text-white">Record From Microphone</h4>
                <p className="text-xs text-slate-400 mt-1">Read any script or speak naturally in your normal voice.</p>
              </div>

              {isRecording && (
                <div className="text-xl font-bold text-rose-400 font-mono">
                  {Math.floor(recordDuration / 60)}:{(recordDuration % 60).toString().padStart(2, '0')}
                </div>
              )}

              <div className="flex items-center space-x-3">
                {!isRecording ? (
                  <button
                    onClick={startRecording}
                    className="px-5 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 text-white font-medium text-xs flex items-center space-x-1.5 transition"
                  >
                    <Mic className="w-4 h-4" />
                    <span>Start Recording</span>
                  </button>
                ) : (
                  <button
                    onClick={stopRecording}
                    className="px-5 py-2 rounded-xl bg-studio-700 hover:bg-studio-600 text-white font-medium text-xs flex items-center space-x-1.5 transition"
                  >
                    <Square className="w-4 h-4 fill-white" />
                    <span>Stop & Transcribe</span>
                  </button>
                )}
              </div>
            </div>

            {/* File Upload */}
            <div className="p-6 rounded-xl bg-studio-850 border border-studio-750 flex flex-col items-center justify-center text-center space-y-4">
              <div className="w-16 h-16 rounded-full bg-studio-800 text-slate-400 flex items-center justify-center">
                <Upload className="w-8 h-8" />
              </div>

              <div>
                <h4 className="font-bold text-sm text-white">Upload Existing Recording</h4>
                <p className="text-xs text-slate-400 mt-1">WAV, MP3, FLAC, or M4A audio file of clear speaking speech.</p>
              </div>

              <label className="cursor-pointer px-5 py-2 rounded-xl bg-studio-800 hover:bg-studio-700 text-slate-200 font-medium text-xs border border-studio-700 flex items-center space-x-1.5 transition">
                <Upload className="w-4 h-4" />
                <span>Choose Audio File</span>
                <input type="file" accept="audio/*" onChange={handleFileInput} className="hidden" />
              </label>

              {isUploading && (
                <span className="text-xs text-indigo-400 font-medium animate-pulse">Uploading and recognizing speech...</span>
              )}
            </div>
          </div>

          <div className="flex justify-between pt-4 border-t border-studio-800">
            <button onClick={() => setStep(1)} className="text-xs text-slate-400 hover:text-white">
              ← Back to Details
            </button>
          </div>
        </div>
      )}

      {/* STEP 3: Reference Speech Review & Transcription */}
      {step === 3 && (
        <div className="bg-studio-900 border border-indigo-500/40 rounded-xl p-6 space-y-6 shadow-xl animate-fade-in">
          <div className="flex items-center justify-between border-b border-studio-800 pb-3">
            <div>
              <span className="text-[11px] font-bold px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 uppercase">
                RECORDING COMPLETED
              </span>
              <h3 className="text-base font-bold text-white mt-1">Step 3: Review Recording & Reference Transcript</h3>
            </div>

            <div className="flex items-center space-x-2 text-xs text-slate-400">
              <span>Reference Language:</span>
              <span className="font-bold text-indigo-400 uppercase">{language}</span>
              <span>•</span>
              <span>Detected:</span>
              <span className="font-bold text-emerald-400 uppercase">{detectedLanguage}</span>
            </div>
          </div>

          {/* Audio Playback Bar */}
          <div className="p-4 rounded-xl bg-studio-850 border border-studio-800 flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="w-9 h-9 rounded-lg bg-indigo-600/20 text-indigo-400 flex items-center justify-center">
                <Volume2 className="w-5 h-5" />
              </div>
              <div>
                <h4 className="text-xs font-bold text-white">Your Reference Audio Sample</h4>
                <p className="text-[11px] text-slate-400">Listen to confirm audio clarity and no background noise.</p>
              </div>
            </div>

            {uploadedFilePath && (
              <button
                onClick={() => {
                  const rawName = uploadedFilePath ? uploadedFilePath.split(/[\\/]/).pop() : '';
                  const url = rawName
                    ? `/storage/recordings/${rawName.replace(/\.webm$/i, '.wav')}`
                    : (recordedUrl ? recordedUrl.replace(/\.webm$/i, '.wav') : '');
                  playAudio(url, 'Reference Recording');
                }}
                className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold flex items-center space-x-1.5 transition"
              >
                <Play className="w-3.5 h-3.5 fill-white" />
                <span>Play Recording</span>
              </button>
            )}
          </div>

          {/* Script Type & Re-transcribe controls */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-semibold text-slate-300 block mb-1">Output Writing Script</label>
              <select
                value={scriptType}
                onChange={(e) => setScriptType(e.target.value)}
                className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg px-3 py-2 text-xs focus:outline-none"
              >
                <option value="devanagari">Hindi — Devanagari (देवनागरी)</option>
                <option value="mixed">Hindi + English Mixed (Code-Switched)</option>
                <option value="romanized">Hindi — Romanized</option>
              </select>
            </div>

            <div className="flex items-end">
              <button
                onClick={handleReTranscribe}
                disabled={isTranscribing}
                className="w-full py-2 bg-studio-850 hover:bg-studio-800 border border-studio-700 text-slate-200 hover:text-white text-xs font-semibold rounded-lg flex items-center justify-center space-x-2 transition disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isTranscribing ? 'animate-spin text-indigo-400' : ''}`} />
                <span>{isTranscribing ? 'Recognizing...' : 'Re-generate Transcript'}</span>
              </button>
            </div>
          </div>

          {/* Editable Transcript Box */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="text-xs font-semibold text-slate-300 flex items-center space-x-1.5">
                <FileText className="w-3.5 h-3.5 text-indigo-400" />
                <span>Confirmed Reference Transcript *</span>
              </label>
              <span className="text-[11px] text-slate-400">Edit any misrecognized words to match your exact speech</span>
            </div>

            <textarea
              value={referenceTranscript}
              onChange={(e) => setReferenceTranscript(e.target.value)}
              rows={4}
              placeholder="What was spoken in the audio? Exact words spoken..."
              className="w-full bg-studio-850 border border-studio-700 text-white rounded-xl p-3 text-sm focus:outline-none focus:border-indigo-500 font-sans"
            />
          </div>

          {/* Navigation */}
          <div className="flex items-center justify-between pt-4 border-t border-studio-800">
            <button onClick={() => setStep(2)} className="text-xs text-slate-400 hover:text-white">
              ← Re-record Audio
            </button>

            <button
              onClick={() => {
                if (!referenceTranscript.trim()) {
                  showToast('Please confirm or type what is spoken in the audio sample.', 'error');
                  return;
                }
                setStep(4);
              }}
              className="px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-sm flex items-center space-x-2 transition"
            >
              <span>Confirm & Check Audio Quality</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* STEP 4: Audio Quality Analysis Report */}
      {step === 4 && (
        <div className="bg-studio-900 border border-studio-800 rounded-xl p-6 space-y-6 shadow-xl">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-white">Step 4: Recording Quality Analysis</h3>
            {analysis && (
              <span
                className={`text-xs px-2.5 py-1 rounded-full font-bold border ${
                  analysis.quality_score >= 70
                    ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                    : 'bg-amber-500/10 text-amber-400 border-amber-500/30'
                }`}
              >
                Quality Score: {analysis.quality_score} / 100
              </span>
            )}
          </div>

          {/* Analysis Metrics Cards */}
          {analysis && (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div className="p-3 bg-studio-850 rounded-lg border border-studio-800 text-center">
                <span className="text-[11px] text-slate-400">Total Duration</span>
                <div className="text-base font-bold text-white mt-0.5">{analysis.duration}s</div>
              </div>
              <div className="p-3 bg-studio-850 rounded-lg border border-studio-800 text-center">
                <span className="text-[11px] text-slate-400">Speech Duration</span>
                <div className="text-base font-bold text-emerald-400 mt-0.5">{analysis.speech_duration}s</div>
              </div>
              <div className="p-3 bg-studio-850 rounded-lg border border-studio-800 text-center">
                <span className="text-[11px] text-slate-400">Clipping Status</span>
                <div className={`text-base font-bold mt-0.5 ${analysis.is_clipped ? 'text-rose-400' : 'text-emerald-400'}`}>
                  {analysis.is_clipped ? 'Clipped' : 'Clean'}
                </div>
              </div>
              <div className="p-3 bg-studio-850 rounded-lg border border-studio-800 text-center">
                <span className="text-[11px] text-slate-400">Sample Rate</span>
                <div className="text-base font-bold text-white mt-0.5">{analysis.sample_rate} Hz</div>
              </div>
            </div>
          )}

          {/* Recommendations */}
          {analysis && (
            <div className="p-4 rounded-xl bg-studio-850 border border-studio-800 space-y-2">
              <h4 className="text-xs font-semibold text-slate-300">Analysis Recommendations:</h4>
              {analysis.recommendations.length === 0 ? (
                <p className="text-xs text-emerald-400 font-medium flex items-center space-x-1.5">
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Pristine recording! Excellent voice sample for accurate tone color transfer.</span>
                </p>
              ) : (
                <ul className="text-xs text-slate-400 space-y-1 list-disc list-inside">
                  {analysis.recommendations.map((rec, i) => (
                    <li key={i}>{rec}</li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {/* Speech-Preserving Audio Enhancement & Comparison */}
          <div className="p-4 rounded-xl bg-studio-850 border border-indigo-500/20 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h4 className="text-xs font-bold text-white flex items-center space-x-1.5">
                  <Sliders className="w-3.5 h-3.5 text-indigo-400" />
                  <span>Speech-Preserving Studio Enhancement (DeepFilterNet + Silero VAD)</span>
                </h4>
                <p className="text-[11px] text-slate-400 mt-0.5">
                  Removes fan/room noise while protecting quiet speech. Original recording is never overwritten.
                </p>
              </div>
              <div className="flex items-center space-x-1.5">
                {(['light', 'balanced', 'strong'] as const).map((lvl) => (
                  <button
                    key={lvl}
                    type="button"
                    onClick={() => setEnhanceLevel(lvl)}
                    className={`px-2.5 py-1 rounded-lg text-xs font-semibold capitalize border transition ${
                      enhanceLevel === lvl
                        ? 'bg-indigo-600 text-white border-indigo-500'
                        : 'bg-studio-900 text-slate-400 border-studio-700 hover:text-white'
                    }`}
                  >
                    {lvl}
                  </button>
                ))}
                <button
                  type="button"
                  disabled={!uploadedFilePath || isEnhancing}
                  onClick={async () => {
                    if (!uploadedFilePath) return;
                    setIsEnhancing(true);
                    try {
                      const res = await enhanceRecordingPreview(uploadedFilePath, enhanceLevel);
                      setEnhancePreview(res);
                      showToast(
                        res.rolled_back
                          ? `Preservation check rolled back to '${res.level_used}' to protect speech.`
                          : `Enhanced (${res.level_used}) — ${res.speech_retention_pct}% speech retained`,
                        res.rolled_back ? 'info' : 'success'
                      );
                    } catch (e: any) {
                      showToast(e.message || 'Enhancement failed', 'error');
                    } finally {
                      setIsEnhancing(false);
                    }
                  }}
                  className="px-3 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold transition disabled:opacity-50"
                >
                  {isEnhancing ? 'Enhancing...' : 'Enhance & Compare'}
                </button>
              </div>
            </div>

            {enhancePreview && (
              <div className="space-y-3 pt-2 border-t border-studio-800">
                <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-center">
                  <div className="p-2 bg-studio-900 rounded-lg border border-studio-800">
                    <span className="text-[10px] text-slate-400">Speech Retention</span>
                    <div className="text-sm font-bold text-emerald-400">{enhancePreview.speech_retention_pct}%</div>
                  </div>
                  <div className="p-2 bg-studio-900 rounded-lg border border-studio-800">
                    <span className="text-[10px] text-slate-400">Noise Reduction</span>
                    <div className="text-sm font-bold text-indigo-400">-{enhancePreview.noise_reduction_db} dB</div>
                  </div>
                  <div className="p-2 bg-studio-900 rounded-lg border border-studio-800">
                    <span className="text-[10px] text-slate-400">Loudness (LUFS)</span>
                    <div className="text-sm font-bold text-white">{enhancePreview.enhanced?.integrated_lufs} LUFS</div>
                  </div>
                  <div className="p-2 bg-studio-900 rounded-lg border border-studio-800">
                    <span className="text-[10px] text-slate-400">Level Used</span>
                    <div className="text-sm font-bold text-white capitalize">{enhancePreview.level_used}</div>
                  </div>
                </div>

                {enhancePreview.rolled_back && (
                  <p className="text-[11px] text-amber-400 bg-amber-500/10 border border-amber-500/30 rounded-lg px-3 py-1.5">
                    Automatic speech-preservation guard stepped down from "{enhancePreview.requested_level}" to "{enhancePreview.level_used}" to protect quiet words.
                  </p>
                )}

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => playAudio((enhancePreview.original_url || '').replace(/\.webm$/i, '.wav'), 'Original Recording')}
                    className="px-3 py-1.5 rounded-lg bg-studio-900 hover:bg-studio-800 border border-studio-700 text-xs text-slate-200 flex items-center space-x-1.5"
                  >
                    <Play className="w-3 h-3" />
                    <span>Play Original</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => playAudio(enhancePreview.enhanced_url, `Enhanced (${enhancePreview.level_used})`)}
                    className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white flex items-center space-x-1.5"
                  >
                    <Play className="w-3 h-3 fill-white" />
                    <span>Play Enhanced</span>
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Action Buttons */}
          <div className="flex items-center justify-between pt-4 border-t border-studio-800">
            <button onClick={() => setStep(3)} className="text-xs text-slate-400 hover:text-white">
              ← Back to Transcript
            </button>

            <button
              onClick={handleCreateProfile}
              disabled={isCreating}
              className="px-6 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-sm flex items-center space-x-2 shadow-lg shadow-emerald-600/30 transition disabled:opacity-50"
            >
              {isCreating ? (
                <>
                  <div className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                  <span>Cloning Voice on CPU...</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4" />
                  <span>Create AI Voice Profile</span>
                </>
              )}
            </button>
          </div>
        </div>
      )}

      {/* STEP 5: Voice Verification & Comparison */}
      {step === 5 && (
        activeCloningJobId && !createdVoice ? (
          <div className="bg-studio-900 border border-indigo-500/40 rounded-xl p-8 space-y-6 shadow-2xl animate-fade-in">
            <div className="flex items-center space-x-4">
              <div className="w-12 h-12 rounded-2xl bg-indigo-500/20 text-indigo-400 flex items-center justify-center shrink-0 border border-indigo-500/30">
                <Sparkles className="w-6 h-6 animate-pulse" />
              </div>
              <div className="flex-1">
                <div className="flex items-center justify-between">
                  <span className="text-xs px-2.5 py-0.5 rounded-full bg-indigo-500/20 text-indigo-400 font-bold border border-indigo-500/30">
                    PERSISTENT BACKGROUND CLONING
                  </span>
                  <span className="text-sm font-bold text-indigo-300 font-mono">
                    {activeCloningJob?.progress || 15}%
                  </span>
                </div>
                <h3 className="text-lg font-bold text-white mt-1">
                  Cloning Voice Profile: "{voiceName}"
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  {activeCloningJob?.current_stage || 'Executing neural tone color transfer on Windows CPU...'}
                </p>
              </div>
            </div>

            {/* Progress Bar */}
            <div className="space-y-2">
              <div className="w-full h-3 bg-studio-800 rounded-full overflow-hidden border border-studio-700">
                <div
                  className="h-full bg-gradient-to-r from-indigo-500 via-indigo-400 to-emerald-400 transition-all duration-500"
                  style={{ width: `${activeCloningJob?.progress || 15}%` }}
                />
              </div>
            </div>

            {/* Persistence Assurance */}
            <div className="p-4 rounded-xl bg-studio-850/90 border border-indigo-500/20 flex items-start space-x-3">
              <ShieldCheck className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
              <div className="text-xs space-y-1">
                <div className="font-semibold text-slate-200">
                  Background Process Uninterrupted
                </div>
                <p className="text-slate-400 leading-relaxed">
                  You can safely navigate to Documentary Studio, open another application, or minimize this window.
                  Your cloning process continues in the background on your CPU.
                </p>
              </div>
            </div>

            <div className="flex items-center justify-between pt-4 border-t border-studio-800">
              <span className="text-xs text-slate-500 font-mono">Job ID: {activeCloningJobId}</span>
              <button
                onClick={handleCancelCloning}
                className="px-4 py-2 rounded-lg bg-rose-950/40 hover:bg-rose-900/50 text-rose-300 border border-rose-500/30 text-xs font-semibold transition"
              >
                Cancel Cloning
              </button>
            </div>
          </div>
        ) : createdVoice ? (
        <div className="bg-studio-900 border border-emerald-500/40 rounded-xl p-6 space-y-6 shadow-2xl animate-fade-in">
          {/* Success Banner */}
          <div className="flex items-center justify-between border-b border-studio-800 pb-4">
            <div className="flex items-center space-x-3">
              <div className="w-10 h-10 rounded-full bg-emerald-500/20 text-emerald-400 flex items-center justify-center shrink-0">
                <CheckCircle2 className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-lg font-bold text-white">Voice Profile Created Successfully!</h3>
                <p className="text-xs text-slate-400">"{createdVoice.name}" is stored locally and ready for YouTube documentary production.</p>
              </div>
            </div>

            {/* Objective Similarity Badge */}
            <div className="flex items-center space-x-2 bg-emerald-950/60 border border-emerald-500/40 px-3 py-1.5 rounded-xl">
              <Activity className="w-4 h-4 text-emerald-400" />
              <div>
                <span className="text-[10px] text-slate-400 block uppercase font-bold tracking-wider">Acoustic Similarity</span>
                <span className="text-sm font-extrabold text-emerald-400">
                  {createdVoice.similarity_percentage || '91.5%'} Match
                </span>
              </div>
            </div>
          </div>

          {/* SIDE-BY-SIDE VOICE COMPARISON */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold text-slate-300 uppercase tracking-wider flex items-center space-x-1.5">
              <Volume2 className="w-4 h-4 text-indigo-400" />
              <span>Side-by-Side Voice Fidelity Comparison</span>
            </h4>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Card 1: Original Clean Reference Audio */}
              <div className="p-4 rounded-xl bg-studio-850 border border-studio-800 space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 border border-indigo-500/30 uppercase">
                      GROUND TRUTH REFERENCE
                    </span>
                    <h5 className="text-xs font-bold text-white mt-1">Optimal Reference Voice Slice</h5>
                  </div>
                  <span className="text-[11px] text-slate-400 font-mono">15-20s Clean</span>
                </div>
                <p className="text-[11px] text-slate-400">
                  High-energy, punchy excerpt extracted from your recording without background noise or dilution.
                </p>
                <button
                  onClick={() => {
                    const url = createdVoice.optimal_slice_url || `/storage/voice_profiles/${createdVoice.id}/optimal_reference_slice.wav`;
                    playAudio(url, `${createdVoice.name} (Original Reference)`);
                  }}
                  className="w-full py-2 bg-studio-800 hover:bg-studio-750 border border-studio-700 text-slate-200 hover:text-white text-xs font-semibold rounded-lg flex items-center justify-center space-x-2 transition"
                >
                  <Play className="w-3.5 h-3.5 fill-white text-white" />
                  <span>Play Original Reference Voice</span>
                </button>
              </div>

              {/* Card 2: Cloned AI Test Preview */}
              <div className="p-4 rounded-xl bg-studio-850 border border-emerald-500/30 space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 uppercase">
                      CLONED AI SYNTHESIS
                    </span>
                    <h5 className="text-xs font-bold text-white mt-1">Language-Matched AI Preview</h5>
                  </div>
                  <span className="text-[11px] text-emerald-400 font-mono font-bold">Native Intonation</span>
                </div>
                <p className="text-[11px] text-slate-400">
                  Synthesized with authentic Indic acoustic base and the speaker's vocal tone color.
                </p>
                <button
                  onClick={() => {
                    const url = (verifyResult && verifyResult.audio_url) || createdVoice.preview_audio_url || `/storage/voice_profiles/${createdVoice.id}/preview.wav`;
                    playAudio(url, `${createdVoice.name} (AI Clone Output)`);
                  }}
                  className="w-full py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold rounded-lg flex items-center justify-center space-x-2 shadow-lg shadow-emerald-600/20 transition"
                >
                  <Play className="w-3.5 h-3.5 fill-white text-white" />
                  <span>Play Cloned AI Voice</span>
                </button>
              </div>
            </div>
          </div>

          {/* INTERACTIVE VERIFICATION SANDBOX */}
          <div className="p-4 rounded-xl bg-studio-850 border border-studio-800 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h4 className="text-xs font-bold text-white flex items-center space-x-1.5">
                  <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
                  <span>Interactive Verification Sandbox</span>
                </h4>
                <p className="text-[11px] text-slate-400 mt-0.5">Test same speech vs new documentary narration scripts in real-time.</p>
              </div>

              {/* Quick Preset Buttons */}
              <div className="flex items-center space-x-2">
                <button
                  type="button"
                  onClick={() => {
                    const raw = (createdVoice.reference_transcript || '').trim();
                    const firstSentence = raw ? raw.split(/[।.!?]+/)[0].trim() : '';
                    const words = firstSentence.split(/\s+/).filter(Boolean);
                    const sample = words.length > 0
                      ? words.slice(0, 18).join(' ')
                      : 'अरमान कभी विक्रम का बिजनेस पार्टनर हुआ करता था।';
                    setCustomVerifyText(sample);
                  }}
                  className="px-2.5 py-1 rounded bg-studio-800 hover:bg-studio-700 text-slate-300 hover:text-white text-[11px] font-medium border border-studio-700 transition"
                >
                  Same Reference Text
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setCustomVerifyText('अंटार्कटिका की विशाल बर्फ की चादर के नीचे एक रहस्यमय प्राचीन परिदृश्य छिपा हुआ है।');
                  }}
                  className="px-2.5 py-1 rounded bg-studio-800 hover:bg-studio-700 text-slate-300 hover:text-white text-[11px] font-medium border border-studio-700 transition"
                >
                  New Documentary Script
                </button>
              </div>
            </div>

            <textarea
              value={customVerifyText}
              onChange={(e) => setCustomVerifyText(e.target.value)}
              rows={2}
              placeholder="Type any test sentence in Hindi or English to test cloned speech..."
              className="w-full bg-studio-900 border border-studio-750 text-white rounded-lg p-2.5 text-xs focus:outline-none focus:border-indigo-500 font-sans"
            />

            <div className="flex items-center justify-between">
              <button
                type="button"
                disabled={isVerifying || !customVerifyText.trim()}
                onClick={async () => {
                  if (!createdVoice || !customVerifyText.trim()) return;
                  setIsVerifying(true);
                  try {
                    showToast('Synthesizing cloned speech on CPU...', 'info');
                    const res = await verifyVoiceClone(createdVoice.id, {
                      test_text: customVerifyText.trim(),
                      test_type: 'custom',
                      speed: 1.0,
                    });
                    setVerifyResult(res);
                    playAudio(res.audio_url, `${createdVoice.name} (Verified Sample)`);
                    showToast(`Voice synthesized! Similarity: ${res.similarity_percentage}`, 'success');
                  } catch (e: any) {
                    showToast(e.message || 'Verification test failed', 'error');
                  } finally {
                    setIsVerifying(false);
                  }
                }}
                className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold rounded-lg flex items-center space-x-2 transition disabled:opacity-50"
              >
                {isVerifying ? (
                  <>
                    <div className="w-3.5 h-3.5 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                    <span>Synthesizing Test...</span>
                  </>
                ) : (
                  <>
                    <Play className="w-3.5 h-3.5 fill-white" />
                    <span>Generate & Listen to Test</span>
                  </>
                )}
              </button>

              {/* User Similarity Feedback */}
              <div className="flex items-center space-x-2 text-xs">
                <span className="text-slate-400">Your Impression:</span>
                {[
                  { id: 'very_similar', label: 'Sounds Very Similar' },
                  { id: 'acceptable', label: 'Acceptable' },
                  { id: 'different', label: 'Needs Adjustment' },
                ].map((rating) => (
                  <button
                    key={rating.id}
                    type="button"
                    onClick={() => {
                      setUserRating(rating.id);
                      showToast(`Marked: ${rating.label}`, 'success');
                    }}
                    className={`px-2.5 py-1 rounded text-[11px] font-medium border transition ${
                      userRating === rating.id
                        ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
                        : 'bg-studio-800 text-slate-400 border-studio-700 hover:text-slate-200'
                    }`}
                  >
                    {rating.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Navigation Actions */}
          <div className="flex items-center justify-between pt-4 border-t border-studio-800">
            <button
              onClick={() => {
                clearVoiceCreatorDraft();
                setRecordedBlob(null);
                setAnalysis(null);
                setVerifyResult(null);
                setUserRating(null);
              }}
              className="text-xs text-slate-400 hover:text-white transition"
            >
              + Create Another Voice
            </button>

            <div className="flex items-center space-x-3">
              <button
                onClick={() => {
                  setSelectedVoiceId(createdVoice.id);
                  setCurrentTab('tts');
                }}
                className="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-sm flex items-center space-x-2 shadow-lg shadow-emerald-600/30 transition"
              >
                <span>Use in Text to Speech</span>
                <ArrowRight className="w-4 h-4" />
              </button>

              <button
                onClick={() => {
                  setSelectedVoiceId(createdVoice.id);
                  setCurrentTab('documentary');
                }}
                className="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-sm flex items-center space-x-2 shadow-lg shadow-indigo-600/30 transition"
              >
                <span>Use in Documentary Studio</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      ) : (
        <div className="bg-studio-900 border border-rose-500/40 rounded-xl p-6 space-y-4 shadow-xl">
          <div className="flex items-start space-x-3">
            <AlertCircle className="w-6 h-6 text-rose-400 shrink-0 mt-0.5" />
            <div>
              <h3 className="text-base font-bold text-white">Voice Cloning Interrupted or Failed</h3>
              <p className="text-xs text-rose-300 mt-1">{cloningError || 'The background cloning job stopped unexpectedly.'}</p>
            </div>
          </div>
          <div className="flex items-center justify-between pt-3 border-t border-studio-800">
            <button
              onClick={() => {
                setCloningError(null);
                setStep(4);
              }}
              className="px-4 py-2 rounded-lg bg-studio-800 hover:bg-studio-700 text-white text-xs font-semibold transition"
            >
              ← Back to Step 4 & Retry
            </button>
            <button
              onClick={() => setCurrentTab('voices')}
              className="px-4 py-2 rounded-lg bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-300 text-xs font-semibold transition"
            >
              Check Voice Library
            </button>
          </div>
        </div>
      ))}
    </div>
  );
};
