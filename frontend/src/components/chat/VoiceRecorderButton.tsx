import React, { useEffect, useRef, useState } from "react";
import { Loader2, Mic, Square } from "lucide-react";
import { transcribeVoiceClip } from "../../api/client";

interface VoiceRecorderButtonProps {
  disabled?: boolean;
  onTranscribed: (text: string) => void;
  onError: (message: string) => void;
}

export const VoiceRecorderButton: React.FC<VoiceRecorderButtonProps> = ({
  disabled = false,
  onTranscribed,
  onError,
}) => {
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [elapsedSec, setElapsedSec] = useState(0);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  useEffect(() => {
    if (!recording) {
      setElapsedSec(0);
      return;
    }
    const timer = window.setInterval(() => {
      setElapsedSec((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [recording]);

  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const stopRecording = () => {
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    setRecording(false);
  };

  const startRecording = async () => {
    if (disabled || transcribing) return;
    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices ||
      !navigator.mediaDevices.getUserMedia ||
      typeof MediaRecorder === "undefined"
    ) {
      onError("Trình duyệt hiện tại không hỗ trợ thu âm trực tiếp.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const mimeType = MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : "";
      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);

      chunksRef.current = [];
      recorder.ondataavailable = (evt) => {
        if (evt.data.size > 0) {
          chunksRef.current.push(evt.data);
        }
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
        const blob = new Blob(chunksRef.current, {
          type: recorder.mimeType || "audio/webm",
        });
        if (blob.size === 0) return;

        setTranscribing(true);
        try {
          const ext = (recorder.mimeType || "").includes("ogg") ? "ogg" : "webm";
          const res = await transcribeVoiceClip(blob, `voice.${ext}`, "vi");
          if (res.text.trim()) {
            onTranscribed(res.text.trim());
          } else {
            onError("Không nhận diện được lời nói trong đoạn thu âm.");
          }
        } catch (err) {
          onError(
            err instanceof Error
              ? err.message
              : "Lỗi chuyển giọng nói thành văn bản."
          );
        } finally {
          setTranscribing(false);
        }
      };

      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      onError("Không truy cập được microphone. Vui lòng cấp quyền micro trong trình duyệt.");
    }
  };

  const mm = String(Math.floor(elapsedSec / 60)).padStart(2, "0");
  const ss = String(elapsedSec % 60).padStart(2, "0");

  return (
    <button
      type="button"
      className={`mic-btn ${recording ? "recording" : ""}`}
      disabled={disabled || transcribing}
      aria-label={recording ? "Dừng thu âm" : "Thu âm giọng nói"}
      title="Nhấn để nói câu hỏi (Whisper STT)"
      onClick={() => (recording ? stopRecording() : void startRecording())}
    >
      {transcribing ? (
        <>
          <Loader2 size={14} className="spin" />
          <span>Đang chép lời...</span>
        </>
      ) : recording ? (
        <>
          <Square size={13} fill="currentColor" />
          <span>{mm}:{ss} · Dừng</span>
        </>
      ) : (
        <>
          <Mic size={14} />
          <span>Giọng nói</span>
        </>
      )}
    </button>
  );
};
