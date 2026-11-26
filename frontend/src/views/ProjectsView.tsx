import React, { useState, useEffect } from 'react';
import {
  FolderKanban,
  Plus,
  Play,
  Copy,
  Trash2,
  Clock,
  Layers,
  ArrowRight
} from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';
import { fetchProjects, createProject, duplicateProject, deleteProject } from '../services/api';
import { Project } from '../types';

export const ProjectsView: React.FC = () => {
  const { setActiveProject, setCurrentTab, showToast } = useStudioStore();
  const [projects, setProjects] = useState<Project[]>([]);
  const [newTitle, setNewTitle] = useState('');
  const [isCreating, setIsCreating] = useState(false);

  useEffect(() => {
    load();
  }, []);

  const load = async () => {
    try {
      const list = await fetchProjects();
      setProjects(list);
    } catch (e) {
      console.error(e);
    }
  };

  const handleCreate = async () => {
    if (!newTitle.trim()) return;
    try {
      const p = await createProject({ title: newTitle.trim() });
      setNewTitle('');
      setIsCreating(false);
      showToast(`Created project: ${p.title}`, 'success');
      load();
    } catch (e: any) {
      showToast('Failed to create project', 'error');
    }
  };

  const handleDuplicate = async (id: string) => {
    try {
      await duplicateProject(id);
      showToast('Duplicated project', 'success');
      load();
    } catch (e) {
      showToast('Failed to duplicate project', 'error');
    }
  };

  const handleDelete = async (id: string, title: string) => {
    if (!confirm(`Are you sure you want to delete project "${title}"?`)) return;
    try {
      await deleteProject(id);
      showToast('Deleted project', 'info');
      load();
    } catch (e) {
      showToast('Failed to delete project', 'error');
    }
  };

  const openProject = (proj: Project) => {
    setActiveProject(proj);
    setCurrentTab('documentary');
  };

  return (
    <div className="p-8 max-w-6xl mx-auto space-y-6 pb-24">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Documentary Projects</h2>
          <p className="text-slate-400 text-sm">Organize and manage your YouTube long-form documentary narrations.</p>
        </div>

        <button
          onClick={() => setIsCreating(true)}
          className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs flex items-center space-x-1.5 shadow-lg shadow-indigo-600/30 transition active:scale-95"
        >
          <Plus className="w-4 h-4" />
          <span>New Project</span>
        </button>
      </div>

      {/* New Project Dialog Inline */}
      {isCreating && (
        <div className="p-4 bg-studio-900 border border-indigo-500/40 rounded-xl flex items-center space-x-3 animate-fade-in shadow-xl">
          <input
            type="text"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="Enter documentary project title..."
            className="flex-1 bg-studio-850 border border-studio-700 text-white rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-indigo-500"
            autoFocus
          />
          <button
            onClick={handleCreate}
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold rounded-lg transition"
          >
            Create
          </button>
          <button
            onClick={() => setIsCreating(false)}
            className="px-3 py-2 bg-studio-800 hover:bg-studio-700 text-slate-300 text-xs font-semibold rounded-lg transition"
          >
            Cancel
          </button>
        </div>
      )}

      {/* Project Grid */}
      {projects.length === 0 ? (
        <div className="p-12 bg-studio-900 border border-studio-800 rounded-xl text-center space-y-3">
          <FolderKanban className="w-12 h-12 text-slate-600 mx-auto" />
          <h3 className="font-bold text-base text-white">No Projects Yet</h3>
          <p className="text-xs text-slate-400 max-w-sm mx-auto">Create a new project to start authoring and generating chapter-based YouTube narration scripts.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {projects.map((p) => (
            <div
              key={p.id}
              className="bg-studio-900 border border-studio-800 hover:border-indigo-500/40 rounded-xl p-5 space-y-4 shadow-lg transition flex flex-col justify-between group"
            >
              <div>
                <div className="flex items-start justify-between">
                  <h4 className="font-bold text-base text-white group-hover:text-indigo-400 transition line-clamp-1">
                    {p.title}
                  </h4>
                  <span className="text-[10px] px-2 py-0.5 rounded bg-studio-800 text-slate-400 font-medium">
                    {p.language || 'en-us'}
                  </span>
                </div>
                <p className="text-xs text-slate-400 mt-1 line-clamp-2">
                  {p.script ? p.script.slice(0, 100) : 'No script entered yet...'}
                </p>
              </div>

              <div className="space-y-3">
                <div className="flex items-center justify-between text-xs text-slate-400 pt-3 border-t border-studio-800">
                  <span className="flex items-center space-x-1">
                    <Layers className="w-3.5 h-3.5 text-indigo-400" />
                    <span>{p.completed_segments || 0} / {p.total_segments || 0} segs</span>
                  </span>
                  <span className="flex items-center space-x-1">
                    <Clock className="w-3.5 h-3.5 text-emerald-400" />
                    <span>{p.calculated_duration || 0}s duration</span>
                  </span>
                </div>

                <div className="flex items-center justify-between pt-2">
                  <button
                    onClick={() => openProject(p)}
                    className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-xs flex items-center space-x-1.5 transition"
                  >
                    <span>Open Studio</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>

                  <div className="flex items-center space-x-1">
                    <button
                      onClick={() => handleDuplicate(p.id)}
                      className="p-1.5 rounded-lg hover:bg-studio-800 text-slate-400 hover:text-white transition"
                      title="Duplicate project"
                    >
                      <Copy className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={() => handleDelete(p.id, p.title)}
                      className="p-1.5 rounded-lg hover:bg-studio-800 text-slate-400 hover:text-rose-400 transition"
                      title="Delete project"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
