import React, { useState, useEffect } from 'react';
import {
  Clapperboard,
  Sparkles,
  Play,
  RotateCcw,
  CheckCircle2,
  Layers,
  Plus,
  Download,
  AlertCircle
} from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';
import {
  createProject,
  fetchProjects,
  segmentDocumentaryScript,
  fetchProjectSegments,
  generateSingleSegment,
  generateAllSegments,
  assembleProjectNarration,
  fetchDocumentaryPresets,
  fetchJobStatus,
  fetchActiveJobs
} from '../services/api';
import { Project, Segment, DocumentaryPreset } from '../types';

const SAMPLE_DOCUMENTARY = `# The Lost City of the Sands

In the blistering heart of the Rub' al Khali desert, Bedouin legends have long spoken of a magnificent trade city that was swallowed whole by shifting dunes. Known as Ubar, the Atlantis of the Sands, this oasis was said to be richer than Rome.

# The Rediscovery

For decades, modern historians dismissed the story as pure mythology. But in 1992, researchers using high-resolution ground-penetrating radar from NASA's Landsat satellite noticed faint ancient caravan tracks crisscrossing beneath feet of desert sand.

Following these tracks to an isolated water well, excavation teams unearthed massive limestone fortress towers that had collapsed into a colossal underground sinkhole.

# The Legacy

Today, archaeological evidence confirms that Ubar was real. It prospered as the frankincense capital of the ancient world until geological shifts undermined its subterranean water reservoirs, causing the entire fortress to collapse into the earth in a single catastrophic night.`;

export const DocumentaryStudioView: React.FC = () => {
  const { activeProject, setActiveProject, selectedVoiceId, setSelectedVoiceId, voices, builtinVoices, playAudio, showToast } = useStudioStore();
  const [projectsList, setProjectsList] = useState<Project[]>([]);
  const [segments, setSegments] = useState<Segment[]>([]);
  const [presets, setPresets] = useState<DocumentaryPreset[]>([]);
  const [selectedPresetId, setSelectedPresetId] = useState<string>('preset_cinematic');
  const [scriptText, setScriptText] = useState<string>(SAMPLE_DOCUMENTARY);
  const [projectTitle, setProjectTitle] = useState<string>('The Lost City of the Sands');
  const [speed, setSpeed] = useState<number>(0.95);
  const [isSegmenting, setIsSegmenting] = useState<boolean>(false);
  const [isAssembling, setIsAssembling] = useState<boolean>(false);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [jobProgress, setJobProgress] = useState<number>(0);
  const [jobMessage, setJobMessage] = useState<string>('');
  const [assembledOutput, setAssembledOutput] = useState<{ assembled_audio_path: string; total_duration: number } | null>(null);

  useEffect(() => {
    loadProjects();
    fetchDocumentaryPresets().then(setPresets).catch(console.error);
  }, []);

  const loadProjects = async () => {
    try {
      const p = await fetchProjects();
      setProjectsList(p);
      if (!activeProject && p.length > 0) {
        setActiveProject(p[0]);
        loadProjectDetails(p[0]);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const loadProjectDetails = async (proj: Project) => {
    setProjectTitle(proj.title);
    setScriptText(proj.script || '');
    if (proj.selected_voice_id) setSelectedVoiceId(proj.selected_voice_id);
    if (proj.speed) setSpeed(proj.speed);

    try {
      const segs = await fetchProjectSegments(proj.id);
      setSegments(segs);
      if (proj.assembled_audio_path) {
        setAssembledOutput({
          assembled_audio_path: proj.assembled_audio_path,
          total_duration: proj.assembled_duration || 0
        });
      }

      // Reconnect to active background job if running
      const activeJobsList = await fetchActiveJobs();
      const runningJob = activeJobsList.find(
        (j: any) => j.project_id === proj.id && ['running', 'processing', 'queued', 'loading_model'].includes(j.status)
      );
      if (runningJob) {
        setActiveJobId(runningJob.id);
        setJobProgress(runningJob.progress || 0);
        setJobMessage(runningJob.current_stage || runningJob.message || 'Processing background queue...');
        pollJob(runningJob.id);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleCreateNewProject = async () => {
    try {
      const proj = await createProject({
        title: projectTitle || 'Untitled Documentary',
        script: scriptText,
        selected_voice_id: selectedVoiceId,
        speed: speed
      });
      setActiveProject(proj);
      showToast(`Created new project: ${proj.title}`, 'success');
      // Automatically auto-segment initial script
      const segs = await segmentDocumentaryScript(proj.id, scriptText, 0.5);
      setSegments(segs);
      loadProjects();
    } catch (e: any) {
      showToast(e.message || 'Failed to create project', 'error');
    }
  };

  const handleAutoSegment = async () => {
    if (!activeProject) {
      handleCreateNewProject();
      return;
    }

    setIsSegmenting(true);
    try {
      const segs = await segmentDocumentaryScript(activeProject.id, scriptText, 0.5);
      setSegments(segs);
      showToast(`Split script into ${segs.length} documentary chapters and paragraphs!`, 'success');
    } catch (e: any) {
      showToast(e.message || 'Auto-segmentation failed', 'error');
    } finally {
      setIsSegmenting(false);
    }
  };

  const handleGenerateSegment = async (segmentId: string) => {
    try {
      showToast('Generating segment on CPU...', 'info');
      const res = await generateSingleSegment(segmentId);
      // Refresh segments
      if (activeProject) {
        const segs = await fetchProjectSegments(activeProject.id);
        setSegments(segs);
      }
      showToast(`Generated segment (${res.duration}s)!`, 'success');
    } catch (e: any) {
      showToast(e.message || 'Segment generation failed', 'error');
    }
  };

  const handleGenerateAll = async () => {
    if (!activeProject) return;

    try {
      const res = await generateAllSegments(activeProject.id);
      if (res.job_id) {
        setActiveJobId(res.job_id);
        showToast('Background segment generation queue started!', 'info');
        pollJob(res.job_id);
      } else {
        showToast(res.message || 'All segments completed', 'info');
      }
    } catch (e: any) {
      showToast(e.message || 'Failed to start queue', 'error');
    }
  };

  const pollJob = (jobId: string) => {
    const interval = setInterval(async () => {
      try {
        const job = await fetchJobStatus(jobId);
        setJobProgress(job.progress);
        setJobMessage(job.message);

        // Refresh segments live
        if (activeProject) {
          const segs = await fetchProjectSegments(activeProject.id);
          setSegments(segs);
        }

        if (job.status === 'completed' || job.status === 'cancelled' || job.status === 'failed') {
          clearInterval(interval);
          setActiveJobId(null);
          showToast(job.message || 'Queue finished', job.status === 'completed' ? 'success' : 'info');
        }
      } catch (e) {
        clearInterval(interval);
        setActiveJobId(null);
      }
    }, 1500);
  };

  const handleAssembleNarration = async () => {
    if (!activeProject) return;

    setIsAssembling(true);
    try {
      const res = await assembleProjectNarration(activeProject.id);
      setAssembledOutput(res);
      showToast(`Successfully assembled master narration (${res.total_duration}s)!`, 'success');
      playAudio(`/storage/projects/${activeProject.id}/master_narration.wav`, `${activeProject.title} (Master Narration)`);
    } catch (e: any) {
      showToast(e.message || 'Failed to assemble narration', 'error');
    } finally {
      setIsAssembling(false);
    }
  };

  // Metrics
  const totalWords = segments.reduce((acc, s) => acc + s.word_count, 0);
  const completedSegments = segments.filter(s => s.status === 'completed').length;
  const totalGeneratedDuration = segments.filter(s => s.status === 'completed').reduce((acc, s) => acc + (s.duration || 0), 0);

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-6 pb-28">
      {/* Studio Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-studio-800 pb-5">
        <div>
          <div className="flex items-center space-x-2">
            <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 font-bold border border-indigo-500/30">
              DOCUMENTARY PRODUCTION WORKSPACE
            </span>
            <span className="text-xs text-slate-400">• YouTube Long-Form Narration</span>
          </div>
          <h2 className="text-2xl font-bold text-white tracking-tight mt-1">
            {activeProject ? activeProject.title : 'New Documentary Project'}
          </h2>
        </div>

        {/* Project Switcher & New Button */}
        <div className="flex items-center space-x-3">
          <select
            value={activeProject?.id || ''}
            onChange={(e) => {
              const p = projectsList.find(proj => proj.id === e.target.value);
              if (p) {
                setActiveProject(p);
                loadProjectDetails(p);
              }
            }}
            className="bg-studio-850 border border-studio-700 text-white rounded-lg px-3 py-2 text-xs focus:outline-none"
          >
            {projectsList.map(p => (
              <option key={p.id} value={p.id}>
                {p.title} ({p.completed_segments || 0}/{p.total_segments || 0})
              </option>
            ))}
          </select>

          <button
            onClick={() => {
              setActiveProject(null);
              setProjectTitle('Untitled Documentary');
              setScriptText(SAMPLE_DOCUMENTARY);
              setSegments([]);
            }}
            className="px-3 py-2 rounded-lg bg-studio-800 hover:bg-studio-700 text-slate-200 text-xs font-medium flex items-center space-x-1.5 border border-studio-700 transition"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>New Project</span>
          </button>
        </div>
      </div>

      {/* Progress & Queue Banner */}
      {activeJobId && (
        <div className="p-4 bg-indigo-950/60 border border-indigo-500/30 rounded-xl space-y-2 animate-pulse">
          <div className="flex items-center justify-between text-xs text-indigo-200 font-semibold">
            <span>{jobMessage || 'Processing queue...'}</span>
            <span>{jobProgress}%</span>
          </div>
          <div className="w-full h-2 bg-studio-800 rounded-full overflow-hidden">
            <div className="h-full bg-gradient-to-r from-indigo-500 to-emerald-400 transition-all duration-300" style={{ width: `${jobProgress}%` }} />
          </div>
        </div>
      )}

      {/* Stats Summary Card */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-studio-900 border border-studio-800 rounded-xl p-4">
          <span className="text-xs text-slate-400 font-medium">Total Segments</span>
          <div className="text-xl font-bold text-white mt-1">{segments.length}</div>
          <span className="text-[11px] text-slate-500">{totalWords} total script words</span>
        </div>

        <div className="bg-studio-900 border border-studio-800 rounded-xl p-4">
          <span className="text-xs text-slate-400 font-medium">Generation Progress</span>
          <div className="text-xl font-bold text-emerald-400 mt-1">
            {completedSegments} / {segments.length}
          </div>
          <span className="text-[11px] text-slate-500">{segments.length > 0 ? Math.round((completedSegments / segments.length) * 100) : 0}% completed</span>
        </div>

        <div className="bg-studio-900 border border-studio-800 rounded-xl p-4">
          <span className="text-xs text-slate-400 font-medium">Recorded Duration</span>
          <div className="text-xl font-bold text-indigo-400 mt-1">
            {Math.floor(totalGeneratedDuration / 60)}m {Math.round(totalGeneratedDuration % 60)}s
          </div>
          <span className="text-[11px] text-slate-500">{totalGeneratedDuration.toFixed(1)}s total audio</span>
        </div>

        <div className="bg-studio-900 border border-studio-800 rounded-xl p-4">
          <span className="text-xs text-slate-400 font-medium">Active Narrator</span>
          <div className="text-base font-bold text-white mt-1 truncate" title={selectedVoiceId}>
            {voices.find(v => v.id === selectedVoiceId)?.name || builtinVoices.find(v => v.id === selectedVoiceId)?.name || 'Studio Voice'}
          </div>
          <span className="text-[11px] text-emerald-400 font-medium">{speed.toFixed(2)}x narration pace</span>
        </div>
      </div>

      {/* Split Script & Segments Editor */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: Script Input & Controls (5 Cols) */}
        <div className="lg:col-span-5 space-y-4">
          <div className="bg-studio-900 border border-studio-800 rounded-xl p-5 space-y-4 shadow-lg">
            <div className="flex items-center justify-between border-b border-studio-800 pb-3">
              <span className="font-semibold text-white text-sm">Full Documentary Script</span>
              <button
                onClick={handleAutoSegment}
                disabled={isSegmenting}
                className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-xs flex items-center space-x-1.5 shadow-md shadow-indigo-600/25 transition disabled:opacity-50"
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>{isSegmenting ? 'Parsing...' : 'Auto-Segment Script'}</span>
              </button>
            </div>

            <div className="space-y-2">
              <label className="text-xs font-medium text-slate-400">Project Title</label>
              <input
                type="text"
                value={projectTitle}
                onChange={(e) => setProjectTitle(e.target.value)}
                className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-indigo-500 font-semibold"
              />
            </div>

            <div className="space-y-2">
              <label className="text-xs font-medium text-slate-400">Script Editor</label>
              <textarea
                value={scriptText}
                onChange={(e) => setScriptText(e.target.value)}
                rows={14}
                className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg p-3 text-sm focus:outline-none focus:border-indigo-500 resize-none font-sans leading-relaxed"
                placeholder="# Chapter 1&#10;&#10;Write or paste your documentary script here..."
              />
              <span className="text-[11px] text-slate-500">Tip: Use <code># Chapter Name</code> to separate video chapters.</span>
            </div>

            {/* Presets and Voice Select */}
            <div className="grid grid-cols-2 gap-3 pt-2">
              <div>
                <label className="text-xs font-medium text-slate-400 block mb-1">Production Preset</label>
                <select
                  value={selectedPresetId}
                  onChange={(e) => {
                    setSelectedPresetId(e.target.value);
                    const pr = presets.find(p => p.id === e.target.value);
                    if (pr) setSpeed(pr.speed);
                  }}
                  className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg px-2.5 py-1.5 text-xs focus:outline-none"
                >
                  {presets.map(p => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-xs font-medium text-slate-400 block mb-1">Narration Voice</label>
                <select
                  value={selectedVoiceId}
                  onChange={(e) => setSelectedVoiceId(e.target.value)}
                  className="w-full bg-studio-850 border border-studio-700 text-white rounded-lg px-2.5 py-1.5 text-xs focus:outline-none"
                >
                  {voices.length > 0 && (
                    <optgroup label="🌟 My Cloned Voices">
                      {voices.map(v => (
                        <option key={v.id} value={v.id}>{v.name}</option>
                      ))}
                    </optgroup>
                  )}
                  <optgroup label="🎙️ Studio Narrators">
                    {builtinVoices.map(v => (
                      <option key={v.id} value={v.id}>{v.name}</option>
                    ))}
                  </optgroup>
                </select>
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: Ordered Segments & Batch Actions (7 Cols) */}
        <div className="lg:col-span-7 space-y-4">
          <div className="bg-studio-900 border border-studio-800 rounded-xl p-5 shadow-lg flex flex-col h-full">
            {/* Action Bar */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-studio-800 pb-4 mb-4">
              <div className="flex items-center space-x-2">
                <Layers className="w-4 h-4 text-indigo-400" />
                <span className="font-semibold text-white text-sm">Ordered Narration Segments</span>
                <span className="text-xs px-2 py-0.5 rounded-full bg-studio-800 text-slate-300">
                  {segments.length}
                </span>
              </div>

              <div className="flex items-center space-x-2">
                <button
                  onClick={handleGenerateAll}
                  disabled={segments.length === 0 || activeJobId !== null}
                  className="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-medium text-xs flex items-center space-x-1.5 shadow-md shadow-emerald-600/25 transition disabled:opacity-50"
                >
                  <Play className="w-3.5 h-3.5 fill-white" />
                  <span>Generate All</span>
                </button>

                <button
                  onClick={handleAssembleNarration}
                  disabled={completedSegments === 0 || isAssembling}
                  className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-xs flex items-center space-x-1.5 shadow-md shadow-indigo-600/25 transition disabled:opacity-50"
                >
                  <Clapperboard className="w-3.5 h-3.5" />
                  <span>{isAssembling ? 'Assembling...' : 'Assemble Master'}</span>
                </button>
              </div>
            </div>

            {/* Assembled Narration Player Banner */}
            {assembledOutput && (
              <div className="mb-4 p-3.5 bg-emerald-950/40 border border-emerald-500/40 rounded-xl flex items-center justify-between">
                <div className="flex items-center space-x-3">
                  <button
                    onClick={() => playAudio(`/storage/projects/${activeProject?.id}/master_narration.wav`, 'Full Master Narration')}
                    className="w-9 h-9 rounded-full bg-emerald-500 hover:bg-emerald-400 text-white flex items-center justify-center shadow-lg transition active:scale-95"
                  >
                    <Play className="w-4 h-4 fill-white translate-x-0.5" />
                  </button>
                  <div>
                    <h4 className="text-sm font-semibold text-white">Full Master Narration Ready</h4>
                    <span className="text-xs text-emerald-400 font-medium">
                      {Math.floor(assembledOutput.total_duration / 60)}m {Math.round(assembledOutput.total_duration % 60)}s total narration duration
                    </span>
                  </div>
                </div>

                <a
                  href={`http://localhost:8000/storage/projects/${activeProject?.id}/master_narration.wav`}
                  download={`${activeProject?.title || 'narration'}_master.wav`}
                  className="px-3 py-1.5 rounded-lg bg-studio-800 hover:bg-studio-700 text-slate-200 text-xs font-medium flex items-center space-x-1.5 transition border border-studio-700"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Download Master WAV</span>
                </a>
              </div>
            )}

            {/* Segments List */}
            {segments.length === 0 ? (
              <div className="flex-1 flex flex-col items-center justify-center p-12 text-center text-slate-500 text-sm">
                <Clapperboard className="w-10 h-10 mb-3 text-slate-600" />
                <p className="font-medium text-slate-400">No segments in this project yet.</p>
                <p className="text-xs text-slate-500 mt-1 max-w-sm">Click "Auto-Segment Script" to parse your chapters into manageable narration blocks.</p>
              </div>
            ) : (
              <div className="space-y-3 max-h-[560px] overflow-y-auto pr-1">
                {segments.map((seg) => (
                  <div
                    key={seg.id}
                    className={`p-4 rounded-xl border transition-all ${
                      seg.status === 'completed'
                        ? 'bg-studio-850/90 border-studio-800 hover:border-emerald-500/30'
                        : seg.status === 'processing'
                        ? 'bg-indigo-950/30 border-indigo-500/50 animate-pulse'
                        : seg.status === 'failed'
                        ? 'bg-rose-950/20 border-rose-500/40'
                        : 'bg-studio-900 border-studio-800/80'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center space-x-2">
                        <span className="text-xs font-bold text-slate-400 bg-studio-800 px-2 py-0.5 rounded">
                          #{seg.segment_order}
                        </span>
                        <span className="text-xs font-semibold text-indigo-400">
                          {seg.chapter_name}
                        </span>
                      </div>

                      <div className="flex items-center space-x-3 text-xs text-slate-400">
                        <span>{seg.word_count} words</span>
                        <span>•</span>
                        <span>Est. ~{seg.estimated_duration}s</span>
                        {seg.duration && seg.duration > 0 && (
                          <span className="text-emerald-400 font-semibold">• Actual: {seg.duration}s</span>
                        )}
                        <span className="text-slate-500">• Pause: {seg.pause_after}s</span>
                      </div>
                    </div>

                    <p className="text-sm text-slate-200 leading-relaxed font-sans">{seg.text}</p>

                    {/* Segment Action Buttons */}
                    <div className="flex items-center justify-between mt-3 pt-2.5 border-t border-studio-800/60">
                      <div className="flex items-center space-x-2">
                        {seg.status === 'completed' ? (
                          <span className="inline-flex items-center space-x-1 text-[11px] text-emerald-400 font-semibold">
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>Ready</span>
                          </span>
                        ) : seg.status === 'processing' ? (
                          <span className="inline-flex items-center space-x-1 text-[11px] text-indigo-400 font-semibold">
                            <div className="w-3 h-3 border border-indigo-400 border-t-transparent rounded-full animate-spin" />
                            <span>Processing...</span>
                          </span>
                        ) : seg.status === 'failed' ? (
                          <span className="inline-flex items-center space-x-1 text-[11px] text-rose-400 font-semibold">
                            <AlertCircle className="w-3.5 h-3.5" />
                            <span>Failed: {seg.error_message?.slice(0, 30)}</span>
                          </span>
                        ) : (
                          <span className="text-[11px] text-slate-500 font-medium">
                            Pending
                          </span>
                        )}
                      </div>

                      <div className="flex items-center space-x-2">
                        {/* Audio Playback */}
                        {seg.audio_path && seg.status === 'completed' && (
                          <button
                            onClick={() => {
                              const audioUrl = seg.audio_path?.startsWith('http')
                                ? seg.audio_path
                                : seg.audio_path?.startsWith('/')
                                ? seg.audio_path
                                : `/${seg.audio_path}`;
                              playAudio(audioUrl, `Segment #${seg.segment_order}`);
                            }}
                            className="p-1.5 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-400 transition"
                            title="Play audio cut"
                          >
                            <Play className="w-3.5 h-3.5 fill-emerald-400" />
                          </button>
                        )}

                        <button
                          onClick={() => handleGenerateSegment(seg.id)}
                          className="px-2.5 py-1 rounded-lg bg-studio-800 hover:bg-studio-700 text-slate-200 text-xs font-medium flex items-center space-x-1 transition border border-studio-700/80"
                          title={seg.status === 'completed' ? 'Regenerate paragraph' : 'Generate paragraph'}
                        >
                          <RotateCcw className="w-3 h-3" />
                          <span>{seg.status === 'completed' ? 'Regenerate' : 'Generate'}</span>
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
