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
        const res = await fetch("http://127.0.0.1:5001/api/get_videos");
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
    <div className="w-full max-w-7xl mx-auto p-4 sm:p-6 lg:p-8 space-y-10">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 mb-2">
        <h1 className="text-3xl md:text-4xl font-bold text-pool-800 tracking-tight">Track Your Progress</h1>
        <p className="text-pool-600 font-medium">Monitor your metrics over time</p>
      </div>

      {/* --- Filter Card at Top --- */}
      <div className="glass-panel p-6 rounded-3xl flex flex-col md:flex-row gap-6 items-start md:items-center sticky top-24 z-30">
        <div className="flex flex-col w-full md:w-auto">
          <label className="block text-pool-700 font-semibold mb-2 text-sm uppercase tracking-wider">Filter by Stroke</label>
          <div className="relative">
            <select
              value={selectedStroke}
              onChange={(e) => setSelectedStroke(e.target.value)}
              className="appearance-none bg-white/80 border-2 border-pool-200 rounded-xl px-5 py-2.5 w-full md:w-56 text-pool-900 font-medium focus:outline-none focus:border-pool-500 focus:ring-4 focus:ring-pool-500/20 hover:border-pool-400 transition-all cursor-pointer shadow-sm"
            >
              <option value="All">All Strokes</option>
              {strokes.map((stroke) => (
                <option key={stroke} value={stroke}>{stroke}</option>
              ))}
            </select>
            <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-4 text-pool-500">
              <svg className="fill-current h-4 w-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="M9.293 12.95l.707.707L15.657 8l-1.414-1.414L10 10.828 5.757 6.586 4.343 8z"/></svg>
            </div>
          </div>
        </div>

        <div className="flex flex-col w-full md:w-auto">
          <label className="block text-pool-700 font-semibold mb-2 text-sm uppercase tracking-wider">Filter by Month</label>
          <div className="relative">
            <select
              value={selectedMonth}
              onChange={(e) => setSelectedMonth(e.target.value)}
              className="appearance-none bg-white/80 border-2 border-pool-200 rounded-xl px-5 py-2.5 w-full md:w-56 text-pool-900 font-medium focus:outline-none focus:border-pool-500 focus:ring-4 focus:ring-pool-500/20 hover:border-pool-400 transition-all cursor-pointer shadow-sm"
            >
              <option value="All">All Months</option>
              {months.map((month) => (
                <option key={month} value={month}>{month}</option>
              ))}
            </select>
            <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-4 text-pool-500">
              <svg className="fill-current h-4 w-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="M9.293 12.95l.707.707L15.657 8l-1.414-1.414L10 10.828 5.757 6.586 4.343 8z"/></svg>
            </div>
          </div>
        </div>
      </div>

      {/* --- Summary Cards --- */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="p-8 bg-gradient-to-br from-white to-pool-50 border border-pool-100 rounded-3xl shadow-lg hover:shadow-xl transition-shadow duration-300 relative overflow-hidden group">
          <div className="absolute top-0 right-0 w-24 h-24 bg-pool-300 opacity-20 rounded-bl-[100px] group-hover:scale-110 transition-transform duration-500"></div>
          <h2 className="text-xl font-bold text-pool-800 mb-6 flex items-center">
            <svg className="w-6 h-6 mr-2 text-pool-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" /></svg>
            Averages
          </h2>
          {avg ? (
            <div className="grid grid-cols-2 gap-y-6 gap-x-4">
              <div>
                <p className="text-sm text-pool-500 font-medium uppercase tracking-wider mb-1">Score</p>
                <p className="text-3xl font-bold text-pool-900">{avg.score}</p>
              </div>
              <div>
                <p className="text-sm text-pool-500 font-medium uppercase tracking-wider mb-1">Efficiency</p>
                <p className="text-3xl font-bold text-pool-900">{avg.efficiency}</p>
              </div>
              <div>
                <p className="text-sm text-pool-500 font-medium uppercase tracking-wider mb-1">Consistency</p>
                <p className="text-3xl font-bold text-pool-900">{avg.consistency}</p>
              </div>
              <div>
                <p className="text-sm text-pool-500 font-medium uppercase tracking-wider mb-1">Speed</p>
                <p className="text-3xl font-bold text-pool-900">{avg.speed}</p>
              </div>
            </div>
          ) : (
            <div className="h-32 flex items-center justify-center border-2 border-dashed border-pool-200 rounded-xl">
              <p className="text-pool-400 font-medium">No data to display yet</p>
            </div>
          )}
        </div>

        <div className="p-8 bg-gradient-to-br from-pool-600 to-pool-800 rounded-3xl shadow-lg hover:shadow-xl transition-shadow duration-300 text-white relative overflow-hidden group">
          <div className="absolute top-0 right-0 w-32 h-32 bg-accent-yellow opacity-20 rounded-bl-[100px] group-hover:scale-110 transition-transform duration-500"></div>
          <h2 className="text-xl font-bold mb-6 flex items-center">
            <svg className="w-6 h-6 mr-2 text-accent-yellow" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 3v4M3 5h4M6 17v4m-2-2h4m5-16l2.286 6.857L21 12l-5.714 2.143L13 21l-2.286-6.857L5 12l5.714-2.143L13 3z" /></svg>
            Best Performance
          </h2>
          {best ? (
            <div className="grid grid-cols-2 gap-y-6 gap-x-4">
              <div>
                <p className="text-sm text-pool-200 font-medium uppercase tracking-wider mb-1">Score</p>
                <p className="text-3xl font-bold text-accent-yellow">{best.score}</p>
              </div>
              <div>
                <p className="text-sm text-pool-200 font-medium uppercase tracking-wider mb-1">Efficiency</p>
                <p className="text-3xl font-bold">{best.strokeEfficiency}</p>
              </div>
              <div>
                <p className="text-sm text-pool-200 font-medium uppercase tracking-wider mb-1">Consistency</p>
                <p className="text-3xl font-bold">{best.consistency}</p>
              </div>
              <div>
                <p className="text-sm text-pool-200 font-medium uppercase tracking-wider mb-1">Speed</p>
                <p className="text-3xl font-bold">{best.speed}</p>
              </div>
            </div>
          ) : (
            <div className="h-32 flex items-center justify-center border-2 border-dashed border-pool-500 rounded-xl bg-pool-700/50">
              <p className="text-pool-300 font-medium">Keep practicing!</p>
            </div>
          )}
        </div>
      </div>

      {/* --- Trend Chart --- */}
      {chartData.length > 0 && (
        <div className="bg-white rounded-3xl shadow-lg p-6 sm:p-8 border border-pool-100">
          <h2 className="text-2xl font-bold text-pool-800 mb-6">Performance Trends</h2>
          <div className="w-full h-[350px]">
            <ProgressChart data={chartData} />
          </div>
        </div>
      )}

      {/* --- Video History --- */}
      <div className="space-y-6 pt-6">
        <h2 className="text-2xl font-bold text-pool-800">Video History</h2>
        {filteredVideos.length ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredVideos.map((video) => (
              <div
                key={video.id}
                className="bg-white rounded-2xl shadow-md hover:shadow-xl transition-all duration-300 border border-pool-100 overflow-hidden group"
              >
                <div className="bg-pool-50 p-4 border-b border-pool-100 flex justify-between items-start">
                  <div>
                    <h3 className="font-bold text-pool-900 group-hover:text-pool-600 transition-colors">{video.filename}</h3>
                    <p className="text-xs font-medium text-pool-500 mt-1 uppercase tracking-wider">{video.stroke}</p>
                  </div>
                  <span className="bg-white text-xs font-bold text-pool-600 py-1 px-2.5 rounded-lg border border-pool-200 shadow-sm shadow-pool-100 whitespace-nowrap">
                    {new Date(video.uploadedAt).toLocaleDateString(undefined, {month: 'short', day: 'numeric'})}
                  </span>
                </div>
                
                <div className="p-5">
                  {video.feedback ? (
                    <div>
                      <div className="flex justify-between items-end mb-4 pb-4 border-b border-pool-50">
                        <span className="text-sm font-medium text-pool-500 uppercase tracking-wide">Overall Score</span>
                        <span className="text-3xl font-black text-pool-800">{video.feedback.score}</span>
                      </div>
                      
                      <div className="grid grid-cols-3 gap-2 mb-4 text-center">
                        <div className="bg-pool-50 rounded-lg p-2">
                          <p className="text-[10px] text-pool-500 uppercase font-bold tracking-wider mb-1">Eff</p>
                          <p className="font-bold text-pool-700">{video.feedback.strokeEfficiency}</p>
                        </div>
                        <div className="bg-pool-50 rounded-lg p-2">
                          <p className="text-[10px] text-pool-500 uppercase font-bold tracking-wider mb-1">Con</p>
                          <p className="font-bold text-pool-700">{video.feedback.consistency}</p>
                        </div>
                        <div className="bg-pool-50 rounded-lg p-2">
                          <p className="text-[10px] text-pool-500 uppercase font-bold tracking-wider mb-1">Spd</p>
                          <p className="font-bold text-pool-700">{video.feedback.speed}</p>
                        </div>
                      </div>
                      
                      {video.feedback.suggestions && video.feedback.suggestions.length > 0 && (
                        <div className="bg-accent-yellow/10 rounded-lg p-3 border border-accent-yellow/30">
                          <p className="text-xs font-bold text-yellow-800 mb-1 flex items-center">
                            <svg className="w-3 h-3 mr-1" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z" clipRule="evenodd"></path></svg>
                            Key Feedback
                          </p>
                          <p className="text-sm text-yellow-900 line-clamp-2 leading-tight">
                            {video.feedback.suggestions[0]}
                          </p>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="py-8 flex flex-col items-center justify-center text-center">
                      <svg className="w-8 h-8 text-pool-300 mb-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
                      <p className="text-pool-500 font-medium">Analysis in progress...</p>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="glass-panel p-12 rounded-3xl text-center border-dashed border-2 border-pool-300">
            <svg className="w-12 h-12 text-pool-300 mx-auto mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" /></svg>
            <h3 className="text-xl font-bold text-pool-800 mb-2">No videos match the selected filters</h3>
            <p className="text-pool-600">Try changing your filter criteria or upload a new session.</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default Progress;
