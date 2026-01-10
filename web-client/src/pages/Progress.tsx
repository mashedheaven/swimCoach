import React, { useEffect, useState } from "react";
import ProgressChart, { ChartData } from "../components/ProgressChart";

export interface Feedback {
  id: number;
  score: number;
  strokeEfficiency: number;
  consistency: number;
  speed: number;
  suggestions: string[];
}

export interface Video {
  id: number;
  filename: string;
  stroke: string;
  uploadedAt: string; // ISO string
  feedback?: Feedback;
}

const Progress: React.FC = () => {
  const [videos, setVideos] = useState<Video[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedStroke, setSelectedStroke] = useState<string>("All");
  const [selectedMonth, setSelectedMonth] = useState<string>("All");

  useEffect(() => {
    const fetchVideos = async () => {
      try {
        const res = await fetch("http://127.0.0.1:5000/api/get_videos");
        if (!res.ok) throw new Error("Failed to fetch videos");
        const data = await res.json();

        const mapped = (data.videos || []).map((v: any) => ({
          id: v.video_id,
          filename: v.filename,
          stroke: v.stroke,
          uploadedAt: v.upload_time,
          feedback: v.score
            ? {
                score: v.score,
                strokeEfficiency: v.metrics?.strokeEfficiency ?? 0,
                consistency: v.metrics?.consistency ?? 0,
                speed: v.metrics?.speed ?? 0,
                suggestions: v.suggestions ?? [],
              }
            : undefined,
        }));

        setVideos(mapped);
      } catch (err: any) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchVideos();
  }, []);

  if (loading)
    return <p className="text-center mt-10 text-gray-500 animate-pulse">Loading...</p>;
  if (error)
    return <p className="text-center mt-10 text-red-500 font-semibold">{error}</p>;
  if (!videos.length)
    return <p className="text-center mt-10 text-gray-500">No videos uploaded yet.</p>;

  // --- Extract unique strokes & months for filters ---
  const strokes = Array.from(new Set(videos.map((v) => v.stroke)));
  const months = Array.from(
    new Set(videos.map((v) =>
      new Date(v.uploadedAt).toLocaleString("default", { month: "long", year: "numeric" })
    ))
  );

  // --- Filter videos based on selection ---
  const filteredVideos = videos.filter((v) => {
    const videoMonth = new Date(v.uploadedAt).toLocaleString("default", { month: "long", year: "numeric" });

    const strokeMatch = selectedStroke === "All" || v.stroke === selectedStroke;
    const monthMatch = selectedMonth === "All" || videoMonth === selectedMonth;

    return strokeMatch && monthMatch;
  });

  const feedbacks = filteredVideos
    .map((v) => v.feedback)
    .filter((f): f is Feedback => f !== undefined);

  const avg = feedbacks.length
    ? {
        score: (feedbacks.reduce((sum, f) => sum + f.score, 0) / feedbacks.length).toFixed(2),
        efficiency: (feedbacks.reduce((sum, f) => sum + f.strokeEfficiency, 0) / feedbacks.length).toFixed(2),
        consistency: (feedbacks.reduce((sum, f) => sum + f.consistency, 0) / feedbacks.length).toFixed(2),
        speed: (feedbacks.reduce((sum, f) => sum + f.speed, 0) / feedbacks.length).toFixed(2),
      }
    : null;

  const best = feedbacks.length
    ? feedbacks.reduce((prev, curr) => (curr.score > prev.score ? curr : prev), feedbacks[0])
    : null;

  const chartData: ChartData[] = filteredVideos.map((v) => ({
    id: v.id.toString(),
    uploadedAt: new Date(v.uploadedAt).toLocaleDateString(),
    strokeEfficiency: v.feedback?.strokeEfficiency || 0,
    consistency: v.feedback?.consistency || 0,
    speed: v.feedback?.speed || 0,
  }));

  return (
    <div className="p-6 md:p-10 space-y-8 max-w-7xl mx-auto">
      <h1 className="text-3xl md:text-4xl font-bold text-gray-800 mb-6">Track Your Progress</h1>

      {/* --- Filter Card at Top --- */}
      <div className="p-6 bg-gradient-to-r from-sky-300 to-blue-400 rounded-3xl shadow-lg flex flex-col md:flex-row gap-6 items-start md:items-center sticky top-6 z-10 border border-gray-700">
        <div className="flex flex-col">
          <label className="block text-gray-700 font-medium mb-1">Filter by Stroke</label>
          <select
            value={selectedStroke}
            onChange={(e) => setSelectedStroke(e.target.value)}
            className="bg-white border border-gray-300 rounded-lg px-4 py-2 w-full md:w-48 text-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-400 hover:border-blue-300 transition"
          >
            <option value="All">All</option>
            {strokes.map((stroke) => (
              <option key={stroke} value={stroke}>{stroke}</option>
            ))}
          </select>
        </div>

        <div className="flex flex-col">
          <label className="block text-gray-700 font-medium mb-1">Filter by Month</label>
          <select
            value={selectedMonth}
            onChange={(e) => setSelectedMonth(e.target.value)}
            className="bg-white border border-gray-300 rounded-lg px-4 py-2 w-full md:w-48 text-gray-700 focus:outline-none focus:ring-2 focus:ring-purple-400 hover:border-purple-300 transition"
          >
            <option value="All">All</option>
            {months.map((month) => (
              <option key={month} value={month}>{month}</option>
            ))}
          </select>
        </div>
      </div>

      {/* --- Summary Cards --- */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="p-6 bg-gradient-to-br from-blue-50 to-blue-100 rounded-2xl shadow-lg hover:shadow-2xl transition-shadow duration-300">
          <h2 className="text-xl font-semibold text-blue-800 mb-4">Averages</h2>
          {avg ? (
            <div className="space-y-2 text-gray-700">
              <p>Score: <span className="font-medium">{avg.score}</span></p>
              <p>Efficiency: <span className="font-medium">{avg.efficiency}</span></p>
              <p>Consistency: <span className="font-medium">{avg.consistency}</span></p>
              <p>Speed: <span className="font-medium">{avg.speed}</span></p>
            </div>
          ) : (
            <p className="text-gray-500">No feedback available yet</p>
          )}
        </div>

        <div className="p-6 bg-gradient-to-br from-green-50 to-green-100 rounded-2xl shadow-lg hover:shadow-2xl transition-shadow duration-300">
          <h2 className="text-xl font-semibold text-green-800 mb-4">Best Performance</h2>
          {best ? (
            <div className="space-y-2 text-gray-700">
              <p>Score: <span className="font-medium">{best.score}</span></p>
              <p>Efficiency: <span className="font-medium">{best.strokeEfficiency}</span></p>
              <p>Consistency: <span className="font-medium">{best.consistency}</span></p>
              <p>Speed: <span className="font-medium">{best.speed}</span></p>
            </div>
          ) : (
            <p className="text-gray-500">No feedback available yet</p>
          )}
        </div>
      </div>

      {/* --- Trend Chart --- */}
      {chartData.length > 0 && (
        <div className="bg-white rounded-2xl shadow-lg p-6">
          <h2 className="text-xl font-semibold text-gray-800 mb-4">Performance Trends</h2>
          <div style={{ width: "100%", height: 300 }}>
            <ProgressChart data={chartData} />
          </div>
        </div>
      )}

      {/* --- Video History --- */}
      <div className="space-y-6">
        <h2 className="text-2xl font-semibold text-gray-800">Video History</h2>
        {filteredVideos.length ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredVideos.map((video) => (
              <div
                key={video.id}
                className="p-4 bg-white rounded-2xl shadow hover:shadow-lg transition-shadow duration-300 border border-gray-100"
              >
                <p className="font-semibold text-gray-800">{video.filename}</p>
                <p className="text-sm text-gray-500">Stroke: {video.stroke}</p>
                <p className="text-sm text-gray-400 mb-2">
                  Uploaded: {new Date(video.uploadedAt).toLocaleString()}
                </p>
                {video.feedback ? (
                  <div className="space-y-1 text-gray-700">
                    <p>Score: <span className="font-medium">{video.feedback.score}</span></p>
                    <p>Efficiency: <span className="font-medium">{video.feedback.strokeEfficiency}</span></p>
                    <p>Consistency: <span className="font-medium">{video.feedback.consistency}</span></p>
                    <p>Speed: <span className="font-medium">{video.feedback.speed}</span></p>
                    <p className="text-sm text-gray-500">
                      Suggestions: {video.feedback.suggestions.join(", ")}
                    </p>
                  </div>
                ) : (
                  <p className="text-sm text-gray-400">No feedback yet</p>
                )}
              </div>
            ))}
          </div>
        ) : (
          <p className="text-center text-gray-500">No videos match the selected filters.</p>
        )}
      </div>
    </div>
  );
};

export default Progress;
