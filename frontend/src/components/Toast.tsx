import React from 'react';
import { CheckCircle2, AlertCircle, Info, X } from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';

export const Toast: React.FC = () => {
  const { toast, clearToast } = useStudioStore();

  if (!toast) return null;

  const icons = {
    success: <CheckCircle2 className="w-5 h-5 text-emerald-400" />,
    error: <AlertCircle className="w-5 h-5 text-rose-400" />,
    info: <Info className="w-5 h-5 text-indigo-400" />,
  };

  const borders = {
    success: 'border-emerald-500/30 bg-emerald-950/80',
    error: 'border-rose-500/30 bg-rose-950/80',
    info: 'border-indigo-500/30 bg-indigo-950/80',
  };

  return (
    <div className={`fixed top-5 right-5 z-50 flex items-center space-x-3 px-4 py-3 rounded-xl border backdrop-blur-md shadow-2xl transition-all ${borders[toast.type]}`}>
      {icons[toast.type]}
      <span className="text-sm font-medium text-white max-w-sm">{toast.message}</span>
      <button onClick={clearToast} className="text-slate-400 hover:text-white transition">
        <X className="w-4 h-4" />
      </button>
    </div>
  );
};
