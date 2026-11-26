import {
  HardwareInfo,
  Voice,
  Project,
  Segment,
  GenerationRecord,
  ModelRegistryItem,
  EngineStatus,
  DocumentaryPreset,
  PronunciationItem,
  AudioAnalysis
} from '../types';

const API_BASE = 'http://localhost:8000';

export async function fetchHardware(): Promise<HardwareInfo> {
  const res = await fetch(`${API_BASE}/api/hardware`);
  return res.json();
}

export async function fetchVoices(): Promise<{ cloned_voices: Voice[]; builtin_voices: Voice[] }> {
  const res = await fetch(`${API_BASE}/api/voices`);
  return res.json();
}

export async function uploadRecording(file: File): Promise<{ recording_id: string; file_path: string; filename: string }> {
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch(`${API_BASE}/api/voices/upload-recording`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function analyzeRecording(filePath: string): Promise<AudioAnalysis> {
  const formData = new FormData();
  formData.append('file_path', filePath);
  const res = await fetch(`${API_BASE}/api/voices/analyze-recording`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function enhanceRecordingPreview(filePath: string, level: 'light' | 'balanced' | 'strong' = 'balanced'): Promise<any> {
  const formData = new FormData();
  formData.append('file_path', filePath);
  formData.append('level', level);
  const res = await fetch(`${API_BASE}/api/voices/enhance-preview`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function createVoiceProfile(data: {
  name: string;
  description: string;
  language: string;
  tags: string[];
  reference_audio_path: string;
  reference_transcript?: string;
  reference_language?: string;
  script_type?: string;
  test_text?: string;
}): Promise<Voice> {
  const res = await fetch(`${API_BASE}/api/voices/create-profile`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function testVoiceAudio(data: { voice_id: string; text: string; speed?: number }): Promise<{ audio_url: string; duration: number }> {
  const res = await fetch(`${API_BASE}/api/voices/test-voice`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function verifyVoiceClone(voiceId: string, data: { test_text: string; test_type?: string; speed?: number }): Promise<{
  audio_url: string;
  reference_slice_url: string | null;
  similarity_score: number;
  similarity_percentage: string;
  test_type: string;
  text: string;
  duration: number;
  voice_name: string;
}> {
  const res = await fetch(`${API_BASE}/api/voices/${voiceId}/verify-test`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function deleteVoiceProfile(voiceId: string): Promise<boolean> {
  const res = await fetch(`${API_BASE}/api/voices/${voiceId}`, { method: 'DELETE' });
  return res.ok;
}

export async function generateTTS(data: {
  text: string;
  voice_id: string;
  speed?: number;
  similarity?: number;
  project_id?: string;
}): Promise<{ id: string; audio_url: string; duration: number; generation_time_ms: number; model_used: string; voice_name: string }> {
  const res = await fetch(`${API_BASE}/api/tts/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function startTTSJob(data: {
  text: string;
  voice_id: string;
  speed?: number;
  similarity?: number;
  project_id?: string;
}): Promise<{ job_id: string; status: string; reconnected: boolean }> {
  const res = await fetch(`${API_BASE}/api/tts/generate-job`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchTTSHistory(): Promise<GenerationRecord[]> {
  const res = await fetch(`${API_BASE}/api/tts/history`);
  return res.json();
}

export async function deleteTTSGeneration(id: string): Promise<boolean> {
  const res = await fetch(`${API_BASE}/api/tts/history/${id}`, { method: 'DELETE' });
  return res.ok;
}

export async function clearTTSHistory(): Promise<boolean> {
  const res = await fetch(`${API_BASE}/api/tts/history`, { method: 'DELETE' });
  return res.ok;
}

export async function fetchProjects(): Promise<Project[]> {
  const res = await fetch(`${API_BASE}/api/projects`);
  return res.json();
}

export async function createProject(data: {
  title: string;
  script?: string;
  selected_voice_id?: string;
  speed?: number;
}): Promise<Project> {
  const res = await fetch(`${API_BASE}/api/projects`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getProject(projectId: string): Promise<Project> {
  const res = await fetch(`${API_BASE}/api/projects/${projectId}`);
  return res.json();
}

export async function updateProject(projectId: string, data: Partial<Project>): Promise<Project> {
  const res = await fetch(`${API_BASE}/api/projects/${projectId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  return res.json();
}

export async function duplicateProject(projectId: string): Promise<Project> {
  const res = await fetch(`${API_BASE}/api/projects/${projectId}/duplicate`, { method: 'POST' });
  return res.json();
}

export async function deleteProject(projectId: string): Promise<boolean> {
  const res = await fetch(`${API_BASE}/api/projects/${projectId}`, { method: 'DELETE' });
  return res.ok;
}

export async function segmentDocumentaryScript(projectId: string, script: string, defaultPause: number = 0.5): Promise<Segment[]> {
  const res = await fetch(`${API_BASE}/api/documentary/segment`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ project_id: projectId, script, default_pause: defaultPause }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchProjectSegments(projectId: string): Promise<Segment[]> {
  const res = await fetch(`${API_BASE}/api/documentary/${projectId}/segments`);
  return res.json();
}

export async function updateSegment(segmentId: string, data: Partial<Segment>): Promise<Segment> {
  const res = await fetch(`${API_BASE}/api/documentary/segments/${segmentId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  return res.json();
}

export async function generateSingleSegment(segmentId: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/documentary/segments/${segmentId}/generate`, { method: 'POST' });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function generateAllSegments(projectId: string): Promise<{ job_id?: string; message?: string }> {
  const res = await fetch(`${API_BASE}/api/documentary/${projectId}/generate-all`, { method: 'POST' });
  return res.json();
}

export async function assembleProjectNarration(projectId: string): Promise<{ assembled_audio_path: string; total_duration: number }> {
  const res = await fetch(`${API_BASE}/api/documentary/${projectId}/assemble`, { method: 'POST' });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchDocumentaryPresets(): Promise<DocumentaryPreset[]> {
  const res = await fetch(`${API_BASE}/api/documentary/presets`);
  return res.json();
}

export async function fetchJobStatus(jobId: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/jobs/${jobId}`);
  return res.json();
}

export async function fetchActiveJobs(): Promise<any[]> {
  const res = await fetch(`${API_BASE}/api/jobs/active`);
  if (!res.ok) return [];
  return res.json();
}

export async function fetchJobs(limit: number = 50, jobType?: string, status?: string): Promise<any[]> {
  const params = new URLSearchParams({ limit: limit.toString() });
  if (jobType) params.append('job_type', jobType);
  if (status) params.append('status', status);
  const res = await fetch(`${API_BASE}/api/jobs?${params.toString()}`);
  if (!res.ok) return [];
  return res.json();
}

export async function cancelJob(jobId: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/jobs/${jobId}/cancel`, { method: 'POST' });
  return res.json();
}

export async function pauseJob(jobId: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/jobs/${jobId}/pause`, { method: 'POST' });
  return res.json();
}

export async function resumeJob(jobId: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/jobs/${jobId}/resume`, { method: 'POST' });
  return res.json();
}

export async function startCloningJob(data: {
  name: string;
  description?: string;
  language: string;
  tags?: string[];
  reference_audio_path: string;
  reference_transcript?: string;
  reference_language?: string;
  script_type?: string;
  test_text?: string;
}): Promise<{ job_id: string; status: string; reconnected: boolean; result?: any }> {
  const res = await fetch(`${API_BASE}/api/voices/clone-job`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchActiveCloningJob(): Promise<any | null> {
  const res = await fetch(`${API_BASE}/api/voices/cloning-job/active`);
  if (!res.ok) return null;
  return res.json();
}

export async function fetchModelsRegistry(): Promise<ModelRegistryItem[]> {
  const res = await fetch(`${API_BASE}/api/models`);
  return res.json();
}

export async function fetchEngineStatus(): Promise<EngineStatus> {
  const res = await fetch(`${API_BASE}/api/models/status`);
  return res.json();
}

export async function loadEngine(name: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/models/${name}/load`, { method: 'POST' });
  return res.json();
}

export async function unloadEngine(name: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/models/${name}/unload`, { method: 'POST' });
  return res.json();
}

export async function fetchWaveformPeaks(audioPath: string): Promise<number[]> {
  const res = await fetch(`${API_BASE}/api/audio/waveform`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ audio_path: audioPath, num_peaks: 200 }),
  });
  const data = await res.json();
  return data.peaks || [];
}

export async function mixAudioTracks(data: {
  voice_path: string;
  bgm_path?: string;
  sfx_path?: string;
  voice_vol?: number;
  bgm_vol?: number;
  sfx_vol?: number;
}): Promise<{ output_path: string; audio_url: string }> {
  const res = await fetch(`${API_BASE}/api/audio/mix`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function exportAudioFile(data: {
  audio_path: string;
  format: string;
  sample_rate?: number;
  bit_depth?: number;
  bitrate?: string;
  channels?: number;
  normalize_lufs?: number | null;
  custom_name?: string;
}): Promise<{ output_path: string; filename: string; download_url: string }> {
  const res = await fetch(`${API_BASE}/api/audio/export`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function transcribeAudioFile(file: File, language?: string, scriptType?: string): Promise<any> {
  const formData = new FormData();
  formData.append('file', file);
  if (language) formData.append('language', language);
  if (scriptType) formData.append('script_type', scriptType);
  const res = await fetch(`${API_BASE}/api/transcribe`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function transcribeAudioPath(audioPath: string, language?: string, scriptType?: string): Promise<any> {
  const formData = new FormData();
  formData.append('audio_path', audioPath);
  if (language) formData.append('language', language);
  if (scriptType) formData.append('script_type', scriptType);
  const res = await fetch(`${API_BASE}/api/transcribe`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchLanguages(): Promise<any[]> {
  const res = await fetch(`${API_BASE}/api/voices/languages`);
  return res.json();
}

export async function fetchPronunciations(): Promise<PronunciationItem[]> {
  const res = await fetch(`${API_BASE}/api/pronunciations`);
  return res.json();
}

export async function addPronunciation(data: { word: string; replacement: string; notes?: string }): Promise<any> {
  const res = await fetch(`${API_BASE}/api/pronunciations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function deletePronunciation(id: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/pronunciations/${id}`, { method: 'DELETE' });
  return res.json();
}
