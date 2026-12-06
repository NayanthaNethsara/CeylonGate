import { useCallback, useEffect, useRef, useState } from "react";

const PREFERRED_MIME_TYPES = [
  "audio/webm;codecs=opus",
  "audio/webm",
  "audio/mp4",
  "audio/ogg;codecs=opus",
  "audio/ogg",
];

const MAX_RECORDING_SECONDS = 30;
const BASE64_CHUNK_SIZE = 0x8000;

export type RecordedAudio = {
  audioBase64: string;
  mimeType: string;
};

function selectSupportedMimeType(): string | undefined {
  if (typeof MediaRecorder === "undefined" || typeof MediaRecorder.isTypeSupported !== "function") {
    return undefined;
  }
  return PREFERRED_MIME_TYPES.find((mime) => MediaRecorder.isTypeSupported(mime));
}

async function blobToBase64(blob: Blob): Promise<string> {
  const bytes = new Uint8Array(await blob.arrayBuffer());
  const parts: string[] = [];
  for (let offset = 0; offset < bytes.length; offset += BASE64_CHUNK_SIZE) {
    const chunk = bytes.subarray(offset, offset + BASE64_CHUNK_SIZE);
    parts.push(String.fromCharCode(...chunk));
  }
  return btoa(parts.join(""));
}

export function useVoiceRecorder(onAutoComplete?: (audio: RecordedAudio | null) => void) {
  const [isRecording, setIsRecording] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const resolveStopRef = useRef<((audio: RecordedAudio | null) => void) | null>(null);
  const autoCompleteRef = useRef(onAutoComplete);
  useEffect(() => {
    autoCompleteRef.current = onAutoComplete;
  }, [onAutoComplete]);

  const isSupported =
    typeof window !== "undefined" &&
    typeof MediaRecorder !== "undefined" &&
    Boolean(navigator.mediaDevices?.getUserMedia);

  const clearTimersAndStream = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop();
      }
      streamRef.current = null;
    }
  }, []);

  useEffect(() => clearTimersAndStream, [clearTimersAndStream]);

  const stopRecording = useCallback((): Promise<RecordedAudio | null> => {
    const recorder = recorderRef.current;
    if (!recorder || recorder.state === "inactive") {
      clearTimersAndStream();
      setIsRecording(false);
      return Promise.resolve(null);
    }
    return new Promise((resolve) => {
      resolveStopRef.current = resolve;
      recorder.stop();
    });
  }, [clearTimersAndStream]);

  const startRecording = useCallback(async (): Promise<void> => {
    if (!isSupported) {
      throw new Error("UNSUPPORTED");
    }
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const chosenMime = selectSupportedMimeType();
    const recorder = chosenMime
      ? new MediaRecorder(stream, { mimeType: chosenMime })
      : new MediaRecorder(stream);

    streamRef.current = stream;
    recorderRef.current = recorder;
    chunksRef.current = [];
    setElapsedSeconds(0);

    recorder.ondataavailable = (event: BlobEvent) => {
      if (event.data.size > 0) {
        chunksRef.current.push(event.data);
      }
    };

    recorder.onstop = () => {
      const mimeType = recorder.mimeType || chosenMime || "audio/webm";
      const chunks = chunksRef.current;
      chunksRef.current = [];
      recorderRef.current = null;
      clearTimersAndStream();
      setIsRecording(false);

      const pendingResolve = resolveStopRef.current;
      resolveStopRef.current = null;

      if (chunks.length === 0) {
        if (pendingResolve) pendingResolve(null);
        else autoCompleteRef.current?.(null);
        return;
      }

      const blob = new Blob(chunks, { type: mimeType });
      void blobToBase64(blob)
        .then((audioBase64) => {
          const result = { audioBase64, mimeType };
          if (pendingResolve) pendingResolve(result);
          else autoCompleteRef.current?.(result);
        })
        .catch(() => {
          if (pendingResolve) pendingResolve(null);
          else autoCompleteRef.current?.(null);
        });
    };

    recorder.start();
    setIsRecording(true);

    timerRef.current = window.setInterval(() => {
      setElapsedSeconds((prev) => {
        const next = prev + 1;
        if (next >= MAX_RECORDING_SECONDS && recorderRef.current?.state === "recording") {
          recorderRef.current.stop();
        }
        return next;
      });
    }, 1000);
  }, [clearTimersAndStream, isSupported]);

  return {
    isSupported,
    isRecording,
    elapsedSeconds,
    startRecording,
    stopRecording,
  };
}
