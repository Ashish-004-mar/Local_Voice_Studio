import React, { useState } from 'react';
import {
  Users,
  Play,
  Trash2,
  UserPlus,
  Sparkles,
  Volume2,
  Calendar,
  Layers,
  Search,
  Globe
} from 'lucide-react';
import { useStudioStore } from '../store/useStudioStore';
import { deleteVoiceProfile, testVoiceAudio } from '../services/api';

export const VoiceLibraryView: React.FC = () => {
  const { voices, builtinVoices, loadVoices, setSelectedVoiceId, setCurrentTab, playAudio, showToast } = useStudioStore();
  const [search, setSearch] = useState('');
  const [activeTab, setActiveTab] = useState<'all' | 'hindi' | 'indian_en' | 'cloned' | 'builtin' | 'indic'>('all');
  const [previewingId, setPreviewingId] = useState<string | null>(null);

  const handleDelete = async (voiceId: string, voiceName: string) => {
    if (!confirm(`Are you sure you want to delete voice profile "${voiceName}"? (Previously generated project audio will remain safe)`)) return;
    try {
      await deleteVoiceProfile(voiceId);
      showToast(`Deleted voice profile "${voiceName}"`, 'info');
      loadVoices();
    } catch (e: any) {
      showToast('Failed to delete voice profile', 'error');
    }
  };

  const handleTestBuiltinVoice = async (voiceId: string, voiceName: string, lang: string) => {
    setPreviewingId(voiceId);
    let sampleText = "Welcome to Local Voice Studio. This is an offline test of speech generation.";
    if (lang === 'hi' || voiceName.includes('Hindi')) {
      sampleText = "नमस्ते, यह स्टूडियो वॉइस लाइब्रेरी का प्राकृतिक हिंदी परीक्षण है।";
    } else if (lang === 'en-in' || voiceName.includes('Indian')) {
      sampleText = "Hello, this is a demonstration of the Indian English documentary narrator.";
    } else if (lang === 'bn') {
      sampleText = "নমস্কার, এটি ভারতীয় ভয়েস স্টুডিওর একটি পরীক্ষা।";
    } else if (lang === 'mr') {
      sampleText = "नमस्कार, हे भारतीय व्हॉईस स्टुडिओचे ऑडिओ नमुना आहे.";
    }

    try {
      showToast(`Generating preview for ${voiceName}...`, 'info');
      const res = await testVoiceAudio({ voice_id: voiceId, text: sampleText });
      playAudio(res.audio_url, `${voiceName} (Preview)`);
    } catch (e: any) {
      showToast('Could not generate voice preview', 'error');
    } finally {
      setPreviewingId(null);
    }
  };

  const filteredCloned = voices.filter(v => {
    const matchSearch = v.name.toLowerCase().includes(search.toLowerCase()) ||
      v.description.toLowerCase().includes(search.toLowerCase());
    if (!matchSearch) return false;
    if (activeTab === 'hindi') return v.language?.startsWith('hi');
    if (activeTab === 'indian_en') return v.language === 'en-in';
    return true;
  });

  const filteredBuiltin = builtinVoices.filter(v => {
    const matchSearch = v.name.toLowerCase().includes(search.toLowerCase()) ||
      v.description.toLowerCase().includes(search.toLowerCase());
    if (!matchSearch) return false;
    if (activeTab === 'hindi') return v.language === 'hi' || v.name.includes('Hindi');
    if (activeTab === 'indian_en') return v.language === 'en-in' || v.name.includes('Indian');
    if (activeTab === 'indic') return !['en-us', 'en-gb'].includes(v.language);
    return true;
  });

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-6 pb-24">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Voice Library</h2>
          <p className="text-slate-400 text-sm">Manage personal authorized cloned voices and explore Hindi, Indian English, and Global studio narrators.</p>
        </div>

        <button
          onClick={() => setCurrentTab('create-voice')}
          className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-sm flex items-center space-x-2 shadow-lg shadow-indigo-600/30 transition active:scale-95 self-start"
        >
          <UserPlus className="w-4 h-4" />
          <span>Clone New Voice</span>
        </button>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-studio-900 border border-studio-800 p-3 rounded-xl">
        <div className="flex flex-wrap items-center gap-1.5 text-xs font-medium">
          <button
            onClick={() => setActiveTab('all')}
            className={`px-3 py-1.5 rounded-lg transition ${activeTab === 'all' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'}`}
          >
            All ({voices.length + builtinVoices.length})
          </button>
          <button
            onClick={() => setActiveTab('hindi')}
            className={`px-3 py-1.5 rounded-lg transition ${activeTab === 'hindi' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'}`}
          >
            🇮🇳 Hindi Voices
          </button>
          <button
            onClick={() => setActiveTab('indian_en')}
            className={`px-3 py-1.5 rounded-lg transition ${activeTab === 'indian_en' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'}`}
          >
            🇮🇳 Indian English
          </button>
          <button
            onClick={() => setActiveTab('cloned')}
            className={`px-3 py-1.5 rounded-lg transition ${activeTab === 'cloned' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'}`}
          >
            🌟 My Clones ({voices.length})
          </button>
          <button
            onClick={() => setActiveTab('builtin')}
            className={`px-3 py-1.5 rounded-lg transition ${activeTab === 'builtin' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'}`}
          >
            🎙️ Studio Narrators ({builtinVoices.length})
          </button>
          <button
            onClick={() => setActiveTab('indic')}
            className={`px-3 py-1.5 rounded-lg transition ${activeTab === 'indic' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'}`}
          >
            🌐 Regional Indic
          </button>
        </div>

        <div className="relative">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search voice by name, accent..."
            className="bg-studio-850 border border-studio-700 text-xs text-white rounded-lg pl-9 pr-3 py-2 w-60 focus:outline-none focus:border-indigo-500"
          />
        </div>
      </div>

      {/* My Cloned Voices Section */}
      {(activeTab === 'all' || activeTab === 'cloned' || activeTab === 'hindi' || activeTab === 'indian_en') && filteredCloned.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center space-x-2 text-sm font-semibold text-white">
            <Sparkles className="w-4 h-4 text-emerald-400" />
            <span>My Authorized Cloned Voices</span>
            <span className="text-xs text-slate-500">({filteredCloned.length})</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {filteredCloned.map((v) => (
              <div
                key={v.id}
                className="bg-studio-900 border border-studio-800 hover:border-emerald-500/40 rounded-xl p-5 space-y-4 shadow-lg transition"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-bold text-base text-white">{v.name}</h4>
                    <p className="text-xs text-slate-400 mt-0.5 line-clamp-1">{v.description || 'Custom cloned profile'}</p>
                  </div>
                  <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-bold">
                    CLONED
                  </span>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  <span className="text-[10px] px-2 py-0.5 rounded bg-studio-850 text-indigo-300 border border-studio-800 uppercase font-mono">
                    {v.language}
                  </span>
                  <span className="text-[10px] px-2 py-0.5 rounded bg-studio-850 text-slate-300 border border-studio-800">
                    {v.model_engine === 'xtts_v2_multilingual' ? 'XTTS-v2 HD' : 'OpenVoice V2'}
                  </span>
                  {v.tags?.map((t, i) => (
                    <span key={i} className="text-[10px] px-2 py-0.5 rounded bg-studio-850 text-slate-400">
                      {t}
                    </span>
                  ))}
                </div>

                {v.reference_transcript && (
                  <div className="p-2.5 bg-studio-850 rounded-lg border border-studio-800 text-[11px] text-slate-300 line-clamp-2 italic font-sans">
                    "{v.reference_transcript}"
                  </div>
                )}

                <div className="flex items-center justify-between pt-2 border-t border-studio-800/80">
                  <div className="flex items-center space-x-2">
                    <button
                      onClick={() => playAudio(`/storage/voice_profiles/${v.id}/preview.wav`, `${v.name} (Preview)`)}
                      className="px-3 py-1.5 rounded-lg bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 text-xs font-semibold flex items-center space-x-1.5 transition"
                    >
                      <Play className="w-3.5 h-3.5 fill-emerald-400" />
                      <span>Preview Clone</span>
                    </button>
                    <button
                      onClick={() => {
                        setSelectedVoiceId(v.id);
                        setCurrentTab('tts');
                      }}
                      className="px-3 py-1.5 rounded-lg bg-indigo-500/15 hover:bg-indigo-500/25 text-indigo-300 text-xs font-semibold transition"
                    >
                      Use in TTS
                    </button>
                  </div>

                  <button
                    onClick={() => handleDelete(v.id, v.name)}
                    className="p-1.5 rounded-lg hover:bg-studio-800 text-slate-500 hover:text-rose-400 transition"
                    title="Delete profile"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Built-in Studio Narrators Section */}
      {(activeTab === 'all' || activeTab === 'builtin' || activeTab === 'hindi' || activeTab === 'indian_en' || activeTab === 'indic') && (
        <div className="space-y-3 pt-2">
          <div className="flex items-center space-x-2 text-sm font-semibold text-white">
            <Users className="w-4 h-4 text-indigo-400" />
            <span>Studio Narrator Voices ({filteredBuiltin.length})</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {filteredBuiltin.map((v) => (
              <div
                key={v.id}
                className="bg-studio-900 border border-studio-800 hover:border-indigo-500/40 rounded-xl p-4 space-y-3 shadow transition flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-start justify-between">
                    <div>
                      <h4 className="font-bold text-sm text-white">{v.name}</h4>
                      <p className="text-xs text-slate-400 mt-0.5">{v.description}</p>
                    </div>
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-studio-850 text-indigo-400 font-mono border border-studio-800 uppercase">
                      {v.language}
                    </span>
                  </div>

                  <div className="flex flex-wrap gap-1 mt-2.5">
                    {v.tags?.map((t: string, i: number) => (
                      <span key={i} className="text-[10px] px-2 py-0.5 rounded bg-studio-850 text-slate-400">
                        {t}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="flex items-center justify-between pt-3 border-t border-studio-800/80 text-xs">
                  <span className="text-[11px] text-emerald-400 font-medium">Commercial Ready</span>
                  <button
                    onClick={() => handleTestBuiltinVoice(v.id, v.name, v.language)}
                    disabled={previewingId === v.id}
                    className="px-3 py-1 rounded-lg bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-400 font-semibold flex items-center space-x-1.5 transition disabled:opacity-50"
                  >
                    <Play className="w-3 h-3 fill-indigo-400" />
                    <span>{previewingId === v.id ? 'Loading...' : 'Preview Voice'}</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
