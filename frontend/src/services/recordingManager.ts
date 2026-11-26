/**
 * Application-Level Global Audio Recording Service.
 * Decouples microphone capture and chunk collection from React component lifecycles.
 * Recording continues uninterrupted when navigating across tabs or switching Windows applications.
 */

export interface RecordingMetadata {
  voiceName?: string;
  language?: string;
  sourceView?: string;
  notes?: string;
  [key: string]: any;
}

export interface RecordingSession {
  id: string;
  startTime: number;
  duration: number;
  state: 'inactive' | 'recording' | 'paused';
  metadata: RecordingMetadata;
  chunksCount: number;
}

type Listener = (session: RecordingSession | null) => void;

class ApplicationRecordingManager {
  private static instance: ApplicationRecordingManager;
  private mediaRecorder: MediaRecorder | null = null;
  private mediaStream: MediaStream | null = null;
  private chunks: Blob[] = [];
  private session: RecordingSession | null = null;
  private timer: any = null;
  private listeners: Set<Listener> = new Set();

  private constructor() {
    // Attempt recovery from any aborted session
    this.restoreSessionMeta();
  }

  public static getInstance(): ApplicationRecordingManager {
    if (!ApplicationRecordingManager.instance) {
      ApplicationRecordingManager.instance = new ApplicationRecordingManager();
    }
    return ApplicationRecordingManager.instance;
  }

  public subscribe(listener: Listener): () => void {
    this.listeners.add(listener);
    listener(this.session);
    return () => this.listeners.delete(listener);
  }

  private notify() {
    for (const listener of this.listeners) {
      listener(this.session ? { ...this.session } : null);
    }
  }

  public async startRecording(sourceView: string = 'create-voice', metadata: RecordingMetadata = {}): Promise<string> {
    if (this.session && this.session.state === 'recording') {
      return this.session.id;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: false,
          noiseSuppression: false,
          autoGainControl: false,
          channelCount: 1,
          sampleRate: 48000
        }
      });
      this.mediaStream = stream;

      // Choose supported MIME type
      let mimeType = 'audio/webm';
      if (MediaRecorder.isTypeSupported('audio/webm;codecs=opus')) {
        mimeType = 'audio/webm;codecs=opus';
      } else if (MediaRecorder.isTypeSupported('audio/ogg;codecs=opus')) {
        mimeType = 'audio/ogg;codecs=opus';
      } else if (MediaRecorder.isTypeSupported('audio/wav')) {
        mimeType = 'audio/wav';
      }

      const recorder = new MediaRecorder(stream, { mimeType });
      this.mediaRecorder = recorder;
      this.chunks = [];

      const recordingId = `rec_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`;
      this.session = {
        id: recordingId,
        startTime: Date.now(),
        duration: 0,
        state: 'recording',
        metadata: { ...metadata, sourceView },
        chunksCount: 0
      };

      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) {
          this.chunks.push(e.data);
          if (this.session) {
            this.session.chunksCount = this.chunks.length;
          }
        }
      };

      // Request data chunks every 1000ms so data is preserved in memory progressively
      recorder.start(1000);

      // Start global timer
      this.timer = setInterval(() => {
        if (this.session && this.session.state === 'recording') {
          this.session.duration = Math.floor((Date.now() - this.session.startTime) / 1000);
          this.notify();
        }
      }, 1000);

      this.persistSessionMeta();
      this.notify();
      return recordingId;
    } catch (e: any) {
      console.error('Failed to start application recording:', e);
      throw new Error(`Microphone access error: ${e.message}`);
    }
  }

  public stopRecording(): Promise<{ blob: Blob; url: string; file: File; duration: number; id: string }> {
    return new Promise((resolve, reject) => {
      if (!this.mediaRecorder || !this.session) {
        return reject(new Error('No active recording session to stop'));
      }

      const sessionCopy = { ...this.session };
      const recorder = this.mediaRecorder;

      recorder.onstop = () => {
        try {
          if (this.timer) {
            clearInterval(this.timer);
            this.timer = null;
          }

          if (this.mediaStream) {
            this.mediaStream.getTracks().forEach((track) => track.stop());
            this.mediaStream = null;
          }

          const blob = new Blob(this.chunks, { type: recorder.mimeType || 'audio/wav' });
          const url = URL.createObjectURL(blob);
          const ext = recorder.mimeType?.includes('webm') ? '.webm' : '.wav';
          const file = new File([blob], `${sessionCopy.id}${ext}`, { type: blob.type });

          this.chunks = [];
          this.mediaRecorder = null;
          this.session = null;
          this.clearSessionMeta();
          this.notify();

          resolve({
            blob,
            url,
            file,
            duration: sessionCopy.duration,
            id: sessionCopy.id
          });
        } catch (err) {
          reject(err);
        }
      };

      try {
        recorder.stop();
      } catch (e) {
        reject(e);
      }
    });
  }

  public cancelRecording() {
    if (this.timer) {
      clearInterval(this.timer);
      this.timer = null;
    }
    if (this.mediaRecorder && this.mediaRecorder.state !== 'inactive') {
      try {
        this.mediaRecorder.stop();
      } catch (e) {}
    }
    if (this.mediaStream) {
      this.mediaStream.getTracks().forEach((track) => track.stop());
      this.mediaStream = null;
    }
    this.chunks = [];
    this.mediaRecorder = null;
    this.session = null;
    this.clearSessionMeta();
    this.notify();
  }

  public getSession(): RecordingSession | null {
    return this.session ? { ...this.session } : null;
  }

  public isRecording(): boolean {
    return this.session?.state === 'recording';
  }

  private persistSessionMeta() {
    if (this.session) {
      try {
        sessionStorage.setItem('lvs_recording_session', JSON.stringify(this.session));
      } catch (e) {}
    }
  }

  private restoreSessionMeta() {
    try {
      const stored = sessionStorage.getItem('lvs_recording_session');
      if (stored) {
        // Just metadata check
      }
    } catch (e) {}
  }

  private clearSessionMeta() {
    try {
      sessionStorage.removeItem('lvs_recording_session');
    } catch (e) {}
  }
}

export const recordingManager = ApplicationRecordingManager.getInstance();
