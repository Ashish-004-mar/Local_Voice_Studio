export interface Voice {
  id: string;
  name: string;
  description: string;
  language: string;
  tags: string[];
  model_engine: string;
  reference_audio_path?: string;
  reference_transcript?: string;
  reference_language?: string;
  script_type?: string;
  se_embedding_path?: string;
  preview_audio_path?: string;
  preview_url?: string;
  preview_audio_url?: string;
  optimal_slice_path?: string;
  optimal_slice_url?: string;
  similarity_score?: number;
  similarity_percentage?: string;
  sample_rate?: number;
  is_built_in: number | boolean;
  created_at?: string;
}

export interface Project {
  id: string;
  title: string;
  script: string;
  selected_voice_id?: string;
  selected_model?: string;
  language?: string;
  speed?: number;
  settings?: Record<string, any>;
  assembled_audio_path?: string;
  assembled_duration?: number;
  total_segments?: number;
  completed_segments?: number;
  calculated_duration?: number;
  created_at?: string;
  updated_at?: string;
}

export interface Segment {
  id: string;
  project_id: string;
  segment_order: number;
  chapter_name: string;
  text: string;
  word_count: number;
  estimated_duration: number;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  audio_path?: string;
  duration?: number;
  pause_after?: number;
  error_message?: string;
}

export interface GenerationRecord {
  id: string;
  voice_id: string;
  voice_name: string;
  project_id?: string;
  text: string;
  model_used: string;
  speed: number;
  audio_path: string;
  audio_url?: string;
  duration: number;
  generation_time_ms: number;
  created_at: string;
}

export interface HardwareInfo {
  os: string;
  processor: string;
  logical_cores: number;
  physical_cores: number;
  total_ram_gb: number;
  available_ram_gb: number;
  ram_percent_used: number;
  disk_free_gb: number;
  disk_total_gb: number;
  operating_mode: 'low_memory' | 'standard' | 'high_memory';
  mode_description: string;
  recommended_threads: number;
  concurrency_limit: number;
}

export interface ModelRegistryItem {
  id: string;
  name: string;
  display_name: string;
  version: string;
  engine_type: string;
  is_installed: number;
  disk_size_mb: number;
  license_name: string;
  code_license: string;
  weights_license: string;
  commercial_use_ok: number;
  attribution_required: number;
  description: string;
}

export interface EngineStatus {
  operating_mode: string;
  ram_percent_used: number;
  available_ram_gb: number;
  engines: Record<string, {
    name: string;
    installed: boolean;
    loaded: boolean;
    type: string;
    voices_count?: number;
    sample_rate?: number;
    model_size?: string;
  }>;
}

export interface DocumentaryPreset {
  id: string;
  name: string;
  description: string;
  speed: number;
  pause_short: number;
  pause_normal: number;
  pause_long: number;
  pause_dramatic: number;
  pause_chapter: number;
  eq_preset: string;
  normalize_lufs: number;
  is_system: number;
}

export interface PronunciationItem {
  id: string;
  word: string;
  replacement: string;
  voice_id?: string;
  enabled: number;
  notes?: string;
}

export interface AudioAnalysis {
  duration: number;
  speech_duration: number;
  sample_rate: number;
  channels: number;
  peak_level: number;
  rms_volume: number;
  is_clipped: boolean;
  clipping_samples: number;
  silence_ratio: number;
  quality_score: number;
  recommendations: string[];
  is_acceptable: boolean;
}

export interface BackgroundJob {
  id: string;
  job_type: string;
  name?: string;
  project_id?: string;
  voice_profile_id?: string;
  selected_model?: string;
  input_file_paths?: string[];
  output_file_paths?: string[];
  status: 'queued' | 'preparing' | 'loading_model' | 'processing' | 'running' | 'paused' | 'cancellation_requested' | 'cancelled' | 'completed' | 'failed' | 'interrupted' | 'resumable';
  progress: number;
  current_stage?: string;
  message?: string;
  current_segment?: number;
  total_segments?: number;
  start_timestamp: string;
  last_update_timestamp: string;
  completion_timestamp?: string;
  error_info?: string;
  error?: string;
  checkpoint_info?: Record<string, any>;
  cancellation_state?: number;
  result_json?: Record<string, any>;
  result?: any;
}

export interface VoiceCreatorDraft {
  step: number;
  voiceName: string;
  description: string;
  language: string;
  tagsInput: string;
  uploadedFilePath: string | null;
  uploadedFileName?: string;
  referenceTranscript: string;
  scriptType: string;
  detectedLanguage: string;
  testText: string;
  activeCloningJobId?: string | null;
  createdVoice?: any | null;
}
