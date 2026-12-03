export type Status = "uploaded" | "queued" | "extracting" | "transcribing" | "transcribed" | "summarizing" | "completed" | "failed";

export interface Meeting {
  id: string; title: string; original_filename: string; recording_duration: number | null;
  meeting_date: string | null; description: string | null; language: string | null;
  processing_status: Status; progress: number; status_detail: string | null; attendees: string[];
  created_at: string; updated_at: string; has_transcript: boolean; has_summary: boolean;
}
export interface Segment {
  id: number; start: number; end: number; text: string; speaker: string | null; uncertain: boolean; confidence: number | null;
}
export interface Transcript {
  meeting_id: string; full_text: string; segments: Segment[]; speakers: Record<string, string>;
  language: string | null; diarization: "unavailable" | "applied"; model_name: string | null; edited: boolean;
}
export interface ActionItem { task: string; assignee: string; deadline: string; status: string }
export interface Summary {
  format: string; overview: string; executive_summary: string; detailed_summary: string;
  discussion_points: string[]; decisions: string[]; action_items: ActionItem[];
  open_questions: string[]; risks: string[]; next_steps: string[]; provider: string | null;
}
export interface Stats { total_meetings: number; total_duration: number; by_status: Record<string, number> }
export interface Prefs {
  summary_format: string; language: string; whisper_model: string; max_upload_mb: number;
  retention_days: number; dark_mode: boolean; email_signature: string;
}
export interface SettingsView {
  prefs: Prefs; whisper_models: string[];
  server: {
    environment: string; transcription_engine: string; whisper_device: string; summary_provider: string;
    ai_model: string; ai_configured: boolean; email_configured: boolean; sender_email: string;
    max_upload_mb_cap: number; external_ai: boolean;
  };
}
