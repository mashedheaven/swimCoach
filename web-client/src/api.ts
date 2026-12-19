// Typed client for the SwimSensei Flask API. All calls go through the Vite proxy (/api → :5001).

const TOKEN_KEY = "swimsensei_token";
const USER_KEY = "swimsensei_user";

export interface User {
  id: number;
  name: string;
  email: string;
}

export const session = {
  get token() {
    try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
  },
  get user(): User | null {
    try { return JSON.parse(localStorage.getItem(USER_KEY) || "null"); } catch { return null; }
  },
  save(token: string, user: User) {
    try { localStorage.setItem(TOKEN_KEY, token); localStorage.setItem(USER_KEY, JSON.stringify(user)); } catch { /* private mode */ }
  },
  clear() {
    try { localStorage.removeItem(TOKEN_KEY); localStorage.removeItem(USER_KEY); } catch { /* ignore */ }
  },
};

export class ApiError extends Error {
  status: number;
  tips: string[];
  constructor(message: string, status: number, tips: string[] = []) {
    super(message);
    this.status = status;
    this.tips = tips;
  }
}

let onUnauthorized: (() => void) | null = null;
export const setUnauthorizedHandler = (fn: () => void) => { onUnauthorized = fn; };

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = session.token;
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  let res: Response;
  try {
    res = await fetch(`/api${path}`, { ...init, headers });
  } catch {
    throw new ApiError("Cannot reach the SwimSensei server. Is the backend running on port 5001?", 0);
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && token && onUnauthorized) onUnauthorized();
    const fallback = res.status >= 500
      ? "The SwimSensei server is starting up or unavailable. Please try again in a moment."
      : `Request failed (${res.status})`;
    throw new ApiError(data.error || fallback, res.status, data.tips || []);
  }
  return data as T;
}

// ---------- Types ----------
export type Stroke = "freestyle" | "breaststroke" | "butterfly";

export interface ModelVote {
  key: string;
  name: string;
  available: boolean;
  prediction?: string;
  confidence?: number;
  probabilities?: Record<string, number>;
  window_votes?: Record<string, number>;
  weight?: number;
  test_accuracy?: number;
}

export interface JointWeight { joint: string; region: string; importance?: number; influence?: number }

export interface PoseEnsemble {
  stroke: Stroke;
  confidence: number;
  probabilities: Record<string, number>;
  num_windows: number;
  window_agreement: number;
  window_timeline: string[];
  models: ModelVote[];
  explanation: { global_joint_importance: JointWeight[]; clip_joint_influence: JointWeight[] };
}

export interface ClipResult {
  stroke: Stroke;
  confidence: number;
  probabilities: Record<string, number>;
  frames_used: number;
  frames_sampled: number;
  frame_agreement: number;
  frame_timeline: (string | null)[];
  mode: string;
  probe_info: { videos?: number; photos?: number; frames?: number; user_confirmed?: number; trained_at?: string;
    leave_one_video_out?: { correct: number; total: number; accuracy: number } | null };
}

export type ClassifierSource = "video" | "clip" | "pose_ensemble";

export interface FusedStroke { stroke: Stroke; confidence: number; probabilities: Record<string, number>; watch_weight: number; note?: string }

/** What a SwimSensei watch felt while the video was filmed (backend/services/watch_motion.evidence). */
export interface WatchEvidence {
  probabilities: Record<string, number> | null;   // freestyle / breaststroke / backstroke / butterfly
  style: string;
  confidence?: number;
  swimming_fraction: number;
  stroke_rate: number | null;
  source: "apple_watch" | "wear_os" | string;
  aligned: boolean;
  fused?: FusedStroke | null;
  suggests?: Stroke;               // synced after the analysis and disagrees: offer to re-analyse
}

export interface VideoResult {
  stroke: Stroke;
  confidence: number;
  probabilities: Record<string, number>;
  heads: { kinetics_scores: Record<string, number>; motion_embedding: Record<string, number> };
  clips_used: number;
  clips_sampled: number;
  clip_agreement: number;
  clip_timeline: { t: number; stroke: string | null }[];
  probe_info: VideoProbeInfo;
}

export interface VideoProbeInfo {
  model?: string; videos?: number; clips?: number; user_confirmed?: number; trained_at?: string;
  in_sample?: { correct: number; total: number };
  leave_one_video_out?: { correct: number; total: number; accuracy: number; per_class?: Record<string, { correct: number; total: number }> } | null;
}

export interface Finding {
  feature: string;
  label: string;
  body_part: string;
  unit: string;
  user: Record<string, number>;
  reference: Record<string, number>;
  direction: "low" | "high" | "ok";
  rom_direction: "narrow" | "wide" | "ok";
  rom_ratio: number;
  deviation: number;
  score: number;
  status: "good" | "watch" | "fix";
}

export interface Cue {
  feature: string;
  label: string;
  body_part: string;
  severity: "watch" | "fix";
  deviation: number;
  message: string;
  tags: string[];
}

export interface Drill {
  id: number;
  name: string;
  description: string;
  reps: string;
  videoUrl: string | null;
  priority: number;
  tags: string;
  strokes: string;
  focus: string;
  reason?: string;
  completed?: boolean;
}

export interface FrameCard { url: string; time: number; anomaly: boolean; angles: string[]; notes: string[] }

export interface TimelinePoint {
  t: number;
  elbow: number | null;
  knee: number | null;
  hip: number | null;
  tilt: number | null;
  anomaly: number | null;
  pose: boolean;
}

export interface Analysis {
  analysis_id: string;
  video_id: number;
  filename: string;
  upload_time?: string;
  stroke: Stroke;
  stroke_source: "model" | "user";
  model_stroke: Stroke;
  stroke_hint: Stroke | null;
  feedback: { message: string; score: number | null; suggestions: string[]; cues: Cue[] };
  scores: { overall: number | null; technique: number | null; consistency: number | null; efficiency: number | null; confidence: number; anomaly_free: number | null };
  metrics: { strokeEfficiency: number | null; consistency: number | null; strokeRate: number | null; referenceStrokeRate: number | null; cyclePeriod: number | null; anomalyRate: number;
             strokeRateSource?: "watch" | "video" | null };
  skillLevel: "Beginner" | "Intermediate" | "Expert" | null;
  classification: {
    stroke: Stroke;
    confidence: number;
    probabilities: Record<string, number>;
    /** "+watch": a watch worn while filming was combined with the camera's classifier */
    source: ClassifierSource | `${ClassifierSource}+watch`;
    fused?: FusedStroke | null;
    video?: VideoResult | null;
    clip: ClipResult | null;
    v1: PoseEnsemble | null;
  };
  pose_ok: boolean;
  confirmed_stroke?: Stroke | null;
  watch?: WatchEvidence | null;
  biomechanics: Finding[];
  timeline: TimelinePoint[];
  frames: FrameCard[];
  drills: Drill[];
  quality: { good_frame_ratio: number; sharp_ratio: number; median_blur: number; median_brightness: number; median_contrast: number; enhanced_frames: number; issues: string[] };
  pose: { frames: number; detected: number; detection_rate: number; mean_visibility: number };
  video: { source_fps: number; width: number; height: number; duration_s: number; analysed_s: number; sampled_frames: number; truncated: boolean };
  warnings: string[];
  processing_time_s: number;
}

export interface HistoryRow {
  video_id: number;
  filename: string;
  stroke: Stroke;
  upload_time: string;
  score: number | null;
  skill_level: string | null;
  confidence: number | null;
  suggestions: string[];
  metrics: { technique: number | null; strokeEfficiency: number | null; consistency: number | null; strokeRate: number | null };
  thumbnail: string | null;
  confirmed_stroke: Stroke | null;
}

export interface Job {
  status: "running" | "done" | "error";
  stage: string;
  stage_progress: number;
  filename: string;
  result?: Analysis;
  error?: string;
  tips?: string[];
}

export interface ModelsInfo {
  classes: string[];
  models: { key: string; name: string; test_accuracy: number; weight: number; loaded: boolean }[];
  num_features: number;
  global_joint_importance: JointWeight[];
  clip: ({ mode: string } & ClipResult["probe_info"]) | null;
  video?: VideoProbeInfo | null;
  reference_strokes: Record<string, { frames: number; rhythm?: { stroke_rate_median: number; consistency_median: number; videos: number } }>;
}

// ---------- Endpoints ----------
type AuthResponse = { token: string; user: User; message: string };

export const api = {
  login: (email: string, password: string) =>
    request<AuthResponse>("/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  signup: (name: string, email: string, password: string) =>
    request<AuthResponse>("/signup", { method: "POST", body: JSON.stringify({ name, email, password }) }),
  forgotPassword: (email: string) =>
    request<{ message: string }>("/forgot-password", { method: "POST", body: JSON.stringify({ email }) }),
  resetPassword: (email: string, password: string) =>
    request<{ message: string }>("/reset-password", { method: "POST", body: JSON.stringify({ email, password }) }),
  me: () => request<{ user: User }>("/me"),

  startAnalysis: (file: File, stroke: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (stroke) fd.append("stroke", stroke);
    return request<{ job_id: string }>("/analyze", { method: "POST", body: fd });
  },
  job: (id: string) => request<Job>(`/jobs/${id}`),
  videos: () => request<{ videos: HistoryRow[] }>("/videos").then((d) => d.videos),
  analysis: (videoId: number | string) => request<Analysis>(`/analysis/${videoId}`),
  setStroke: (videoId: number, stroke: string) =>
    request<{ status: "confirmed" | "reanalysing"; stroke: string; job_id?: string; warning?: string }>(
      `/analysis/${videoId}/stroke`, { method: "POST", body: JSON.stringify({ stroke }) }),
  deleteVideo: (videoId: number) => request<{ status: string }>(`/videos/${videoId}`, { method: "DELETE" }),

  drills: (videoId?: number) =>
    request<{ recommended: Drill[]; drills: Drill[]; source: { video_id: number; filename: string; stroke: string; upload_time: string } | null }>(
      `/get_drills${videoId ? `?video_id=${videoId}` : ""}`),
  completeDrill: (drillId: number, completed: boolean, videoId?: number) =>
    request<{ status: string }>("/complete_drill", { method: "POST", body: JSON.stringify({ drill_id: drillId, completed, video_id: videoId }) }),
  models: () => request<ModelsInfo>("/models"),
};

export const titleCase = (s?: string | null) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : "");
