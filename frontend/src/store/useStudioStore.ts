import { create } from 'zustand';
import { HardwareInfo, Voice, Project, BackgroundJob, VoiceCreatorDraft } from '../types';
import { fetchHardware, fetchVoices, fetchActiveJobs, cancelJob as apiCancelJob } from '../services/api';
import { recordingManager, RecordingSession } from '../services/recordingManager';

export type TabId = 
  | 'dashboard'
  | 'tts'
  | 'documentary'
  | 'voices'
  | 'create-voice'
  | 'audio-studio'
  | 'projects'
  | 'history'
  | 'models'
  | 'transcription'
  | 'settings';

const initialVoiceCreatorDraft: VoiceCreatorDraft = {
  step: 1,
  voiceName: '',
  description: 'Personal YouTube documentary voiceover profile',
  language: 'hi',
  tagsInput: 'Hindi, Documentary, YouTube',
  uploadedFilePath: null,
  uploadedFileName: undefined,
  referenceTranscript: '',
  scriptType: 'devanagari',
  detectedLanguage: 'hi',
  testText: '',
  activeCloningJobId: null,
  createdVoice: null
};

interface StudioState {
  currentTab: TabId;
  setCurrentTab: (tab: TabId) => void;

  hardware: HardwareInfo | null;
  loadHardware: () => Promise<void>;

  voices: Voice[];
  builtinVoices: Voice[];
  selectedVoiceId: string;
  setSelectedVoiceId: (id: string) => void;
  loadVoices: () => Promise<void>;

  activeProject: Project | null;
  setActiveProject: (proj: Project | null) => void;

  // Global Audio Preview Player
  activeAudioUrl: string | null;
  activeAudioTitle: string | null;
  isPlaying: boolean;
  playAudio: (url: string, title?: string) => void;
  pauseAudio: () => void;
  stopAudio: () => void;

  // Persistent Background Jobs
  activeJobs: BackgroundJob[];
  loadActiveJobs: () => Promise<void>;
  cancelBackgroundJob: (jobId: string) => Promise<void>;

  // Global Recording Service State
  recordingSession: RecordingSession | null;
  startGlobalRecording: (sourceView?: string, meta?: any) => Promise<string>;
  stopGlobalRecording: () => Promise<{ blob: Blob; url: string; file: File; duration: number; id: string }>;
  cancelGlobalRecording: () => void;

  // Persistent Voice Creator Draft & Wizard Session
  voiceCreatorDraft: VoiceCreatorDraft;
  setVoiceCreatorDraft: (draft: Partial<VoiceCreatorDraft>) => void;
  clearVoiceCreatorDraft: () => void;

  // Persistent TTS Background Job & Output
  activeTtsJobId: string | null;
  setActiveTtsJobId: (id: string | null) => void;
  lastTtsResult: any | null;
  setLastTtsResult: (res: any | null) => void;

  // Notification Toast
  toast: { message: string; type: 'success' | 'error' | 'info' } | null;
  showToast: (message: string, type?: 'success' | 'error' | 'info') => void;
  clearToast: () => void;
}

export const useStudioStore = create<StudioState>((set, get) => ({
  currentTab: 'dashboard',
  setCurrentTab: (tab) => set({ currentTab: tab }),

  hardware: null,
  loadHardware: async () => {
    try {
      const hw = await fetchHardware();
      set({ hardware: hw });
    } catch (e) {
      console.error('Failed to load hardware info:', e);
    }
  },

  voices: [],
  builtinVoices: [],
  selectedVoiceId: 'af_heart',
  setSelectedVoiceId: (id) => set({ selectedVoiceId: id }),
  loadVoices: async () => {
    try {
      const res = await fetchVoices();
      set({
        voices: res.cloned_voices || [],
        builtinVoices: res.builtin_voices || [],
        selectedVoiceId: get().selectedVoiceId || 'af_heart'
      });
    } catch (e) {
      console.error('Failed to load voices:', e);
    }
  },

  activeProject: null,
  setActiveProject: (proj) => set({ activeProject: proj }),

  activeAudioUrl: null,
  activeAudioTitle: null,
  isPlaying: false,
  playAudio: (url, title = 'Audio Preview') => set({ activeAudioUrl: url, activeAudioTitle: title, isPlaying: true }),
  pauseAudio: () => set({ isPlaying: false }),
  stopAudio: () => set({ activeAudioUrl: null, activeAudioTitle: null, isPlaying: false }),

  // Persistent Jobs Management
  activeJobs: [],
  loadActiveJobs: async () => {
    try {
      const jobs = await fetchActiveJobs();
      set({ activeJobs: jobs });
    } catch (e) {
      console.error('Failed to load active jobs:', e);
    }
  },
  cancelBackgroundJob: async (jobId: string) => {
    try {
      await apiCancelJob(jobId);
      await get().loadActiveJobs();
      get().showToast('Job cancellation requested', 'info');
    } catch (e: any) {
      get().showToast(e.message || 'Failed to cancel job', 'error');
    }
  },

  // Global Recording Service
  recordingSession: null,
  startGlobalRecording: async (sourceView = 'create-voice', meta = {}) => {
    const id = await recordingManager.startRecording(sourceView, meta);
    set({ recordingSession: recordingManager.getSession() });
    return id;
  },
  stopGlobalRecording: async () => {
    const result = await recordingManager.stopRecording();
    set({ recordingSession: null });
    return result;
  },
  cancelGlobalRecording: () => {
    recordingManager.cancelRecording();
    set({ recordingSession: null });
  },

  // Persistent Voice Creator Draft
  voiceCreatorDraft: initialVoiceCreatorDraft,
  setVoiceCreatorDraft: (draft) => {
    set({ voiceCreatorDraft: { ...get().voiceCreatorDraft, ...draft } });
  },
  clearVoiceCreatorDraft: () => {
    set({ voiceCreatorDraft: initialVoiceCreatorDraft });
  },

  activeTtsJobId: null,
  setActiveTtsJobId: (id) => set({ activeTtsJobId: id }),
  lastTtsResult: null,
  setLastTtsResult: (res) => set({ lastTtsResult: res }),

  toast: null,
  showToast: (message, type = 'info') => {
    set({ toast: { message, type } });
    setTimeout(() => {
      if (get().toast?.message === message) {
        set({ toast: null });
      }
    }, 4500);
  },
  clearToast: () => set({ toast: null }),
}));

// Connect global recording manager to Zustand
recordingManager.subscribe((session) => {
  useStudioStore.setState({ recordingSession: session });
});

