const BASE_URL = "http://localhost:5000"; // your Flask backend

interface VideoResponse {
  filename: string;
  results: {
    feedback: {
      message: string;
      score: number;
      suggestions: string[];
    };
    stroke: string;
  };
  status: "success" | "error";
}

export interface Prediction {
  stroke_efficiency: number;
  speed: number;
  consistency: number;
}

export interface Feedback {
  drills: string[];
  tips: string[];
}

export async function uploadVideo(file: File): Promise<VideoResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${BASE_URL}/api/upload`, {
    method: "POST",
    body: formData,
  });
  return res.json();
}

export async function preprocess(videoId: string) {
  const res = await fetch(`${BASE_URL}/preprocess/${videoId}`);
  return res.json();
}

export async function sensing(videoId: string) {
  const res = await fetch(`${BASE_URL}/sensing/${videoId}`);
  return res.json();
}

export async function predict(videoId: string): Promise<Prediction> {
  const res = await fetch(`${BASE_URL}/predict/${videoId}`);
  return res.json();
}

export async function feedback(videoId: string): Promise<Feedback> {
  const res = await fetch(`${BASE_URL}/feedback/${videoId}`);
  return res.json();
}
