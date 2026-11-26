import React from 'react';
import {
  LayoutDashboard,
  Mic,
  Clapperboard,
  Users,
  UserPlus,
  Sliders,
  FolderKanban,
  History,
  Cpu,
  Subtitles,
  Settings,
  ShieldCheck,
  Zap
} from 'lucide-react';
import { useStudioStore, TabId } from '../store/useStudioStore';

interface NavItem {
  id: TabId;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
}

export const Sidebar: React.FC = () => {
  const { currentTab, setCurrentTab, hardware } = useStudioStore();

  const navItems: NavItem[] = [
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { id: 'tts', label: 'Text to Speech', icon: Mic },
    { id: 'documentary', label: 'Documentary Studio', icon: Clapperboard, badge: 'PRO' },
    { id: 'voices', label: 'Voice Library', icon: Users },
    { id: 'create-voice', label: 'Create Voice', icon: UserPlus },
    { id: 'audio-studio', label: 'Audio Studio', icon: Sliders },
    { id: 'projects', label: 'Projects', icon: FolderKanban },
    { id: 'history', label: 'Speech History', icon: History },
    { id: 'models', label: 'Model Manager', icon: Cpu },
    { id: 'transcription', label: 'Transcribe & Subs', icon: Subtitles },
    { id: 'settings', label: 'Settings', icon: Settings },
  ];

  return (
    <aside className="w-64 bg-studio-900 border-r border-studio-800 flex flex-col h-screen select-none shrink-0">
      {/* Brand Header */}
      <div className="p-5 border-b border-studio-800 flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-indigo-600 via-indigo-500 to-emerald-400 flex items-center justify-center shadow-lg shadow-indigo-500/20">
            <Zap className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="font-bold text-base tracking-tight text-white leading-tight">LOCAL VOICE</h1>
            <span className="text-[10px] tracking-widest text-emerald-400 font-semibold uppercase">STUDIO</span>
          </div>
        </div>
      </div>

      {/* Hardware Mode Badge */}
      <div className="mx-4 mt-3 p-2.5 bg-studio-850 rounded-lg border border-studio-800/80">
        <div className="flex items-center justify-between mb-1">
          <span className="text-[11px] font-medium text-slate-400">Operating Mode</span>
          <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 font-semibold border border-emerald-500/20">
            {hardware ? hardware.operating_mode.toUpperCase() : 'STANDARD'}
          </span>
        </div>
        <div className="flex items-center justify-between text-[11px] text-slate-300">
          <span>{hardware ? hardware.processor.split('@')[0].trim().slice(0, 20) : 'Intel CPU'}</span>
          <span className="text-slate-400">{hardware ? `${hardware.available_ram_gb}G Free` : '16 GB RAM'}</span>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = currentTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setCurrentTab(item.id)}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-sm font-medium transition-all ${
                isActive
                  ? 'bg-indigo-600 text-white shadow-md shadow-indigo-600/25'
                  : 'text-slate-400 hover:text-slate-100 hover:bg-studio-800/60'
              }`}
            >
              <div className="flex items-center space-x-3">
                <Icon className={`w-4 h-4 ${isActive ? 'text-white' : 'text-slate-400'}`} />
                <span>{item.label}</span>
              </div>
              {item.badge && (
                <span className={`text-[10px] font-bold px-1.5 py-0.2 rounded ${
                  isActive ? 'bg-indigo-700 text-indigo-100' : 'bg-studio-800 text-emerald-400 border border-emerald-500/30'
                }`}>
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* Privacy / Offline Status Footer */}
      <div className="p-4 border-t border-studio-800 bg-studio-950/40">
        <div className="flex items-center space-x-2 text-emerald-400 text-xs font-medium">
          <ShieldCheck className="w-4 h-4" />
          <span>100% Offline & Private</span>
        </div>
        <p className="text-[11px] text-slate-400 mt-1">Zero cloud APIs. All voices & audio are processed locally on your machine.</p>
      </div>
    </aside>
  );
};
