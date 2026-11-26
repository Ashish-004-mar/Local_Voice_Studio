import React, { useEffect } from 'react';
import { useStudioStore } from './store/useStudioStore';
import { Sidebar } from './components/Sidebar';
import { GlobalPlayer } from './components/GlobalPlayer';
import { Toast } from './components/Toast';
import { GlobalJobIndicator } from './components/GlobalJobIndicator';

import { DashboardView } from './views/DashboardView';
import { TTSView } from './views/TTSView';
import { DocumentaryStudioView } from './views/DocumentaryStudioView';
import { VoiceLibraryView } from './views/VoiceLibraryView';
import { VoiceCreatorView } from './views/VoiceCreatorView';
import { AudioStudioView } from './views/AudioStudioView';
import { ProjectsView } from './views/ProjectsView';
import { HistoryView } from './views/HistoryView';
import { ModelManagerView } from './views/ModelManagerView';
import { TranscriptionView } from './views/TranscriptionView';
import { SettingsView } from './views/SettingsView';

export function App() {
  const { currentTab, loadHardware, loadVoices } = useStudioStore();

  useEffect(() => {
    loadHardware();
    loadVoices();
  }, [loadHardware, loadVoices]);

  const renderActiveView = () => {
    switch (currentTab) {
      case 'dashboard':
        return <DashboardView />;
      case 'tts':
        return <TTSView />;
      case 'documentary':
        return <DocumentaryStudioView />;
      case 'voices':
        return <VoiceLibraryView />;
      case 'create-voice':
        return <VoiceCreatorView />;
      case 'audio-studio':
        return <AudioStudioView />;
      case 'projects':
        return <ProjectsView />;
      case 'history':
        return <HistoryView />;
      case 'models':
        return <ModelManagerView />;
      case 'transcription':
        return <TranscriptionView />;
      case 'settings':
        return <SettingsView />;
      default:
        return <DashboardView />;
    }
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-studio-950 text-slate-100 font-sans">
      {/* Toast Notification Container */}
      <Toast />

      {/* Navigation Sidebar */}
      <Sidebar />

      {/* Main Studio Viewport */}
      <main className="flex-1 h-screen overflow-y-auto bg-studio-950">
        {renderActiveView()}
      </main>

      {/* Global Bottom Audio Player */}
      <GlobalPlayer />

      {/* Persistent Background Jobs Indicator & Recording Banner */}
      <GlobalJobIndicator />
    </div>
  );
}

export default App;
