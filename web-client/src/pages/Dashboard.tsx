import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import VideoList from "../components/VideoList";

// Define Video type
export interface Video {
  id: number;
  filename: string;
  stroke_type: string;
  upload_time: string;
}

interface DashboardProps {
  user: { name: string; email: string };
}

const Dashboard: React.FC<DashboardProps> = ({ user }) => {
  const [videos, setVideos] = useState<Video[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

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
          feedback: v.score ? {
            score: v.score,
            strokeEfficiency: v.metrics?.strokeEfficiency ?? 0,
            consistency: v.metrics?.consistency ?? 0,
            speed: v.metrics?.speed ?? 0,
            suggestions: v.suggestions ?? [],
          } : undefined,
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

  return (
    <div className="max-w-5xl w-full glass-panel p-8 sm:p-10 rounded-2xl">
      <div className="mb-10 text-center sm:text-left">
        <h2 className="text-3xl sm:text-4xl font-bold text-pool-800 mb-2">
          Welcome back, <span className="text-pool-600">{user.name}</span>!
        </h2>
        <p className="text-pool-700/80 font-medium">Ready to dive into your training data?</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-12">
        <Link
          to="/upload"
          className="group relative overflow-hidden bg-gradient-to-br from-pool-500 to-pool-600 p-6 rounded-2xl shadow-md hover:shadow-xl transition-all duration-300 transform hover:-translate-y-1 block text-white"
        >
          <div className="relative z-10">
            <div className="bg-white/20 w-12 h-12 rounded-full flex items-center justify-center mb-4 group-hover:scale-110 transition-transform">
              <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" /></svg>
            </div>
            <h3 className="text-xl font-bold mb-2">Upload Swim Data</h3>
            <p className="text-pool-100 text-sm">Upload your swimming session videos for AI analysis.</p>
          </div>
          <div className="absolute top-0 right-0 -mt-4 -mr-4 w-24 h-24 bg-white opacity-10 rounded-full blur-xl group-hover:opacity-20 transition-opacity"></div>
        </Link>

        <Link
          to="/progress"
          className="group relative overflow-hidden bg-gradient-to-br from-pool-400 to-pool-500 p-6 rounded-2xl shadow-md hover:shadow-xl transition-all duration-300 transform hover:-translate-y-1 block text-white"
        >
          <div className="relative z-10">
            <div className="bg-white/20 w-12 h-12 rounded-full flex items-center justify-center mb-4 group-hover:scale-110 transition-transform">
              <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" /></svg>
            </div>
            <h3 className="text-xl font-bold mb-2">Track Progress</h3>
            <p className="text-pool-50 text-sm">View performance metrics and get coaching tips over time.</p>
          </div>
          <div className="absolute top-0 right-0 -mt-4 -mr-4 w-24 h-24 bg-white opacity-10 rounded-full blur-xl group-hover:opacity-20 transition-opacity"></div>
        </Link>

        <Link
          to="/drills"
          className="group relative overflow-hidden bg-gradient-to-br from-accent-yellow to-yellow-500 p-6 rounded-2xl shadow-md hover:shadow-xl transition-all duration-300 transform hover:-translate-y-1 block text-pool-900"
        >
          <div className="relative z-10">
            <div className="bg-white/30 w-12 h-12 rounded-full flex items-center justify-center mb-4 group-hover:scale-110 transition-transform text-pool-900">
              <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" /></svg>
            </div>
            <h3 className="text-xl font-bold mb-2">Corrective Drills</h3>
            <p className="text-pool-800 text-sm">Get personalized drills to improve your strokes based on feedback.</p>
          </div>
          <div className="absolute top-0 right-0 -mt-4 -mr-4 w-24 h-24 bg-white opacity-20 rounded-full blur-xl group-hover:opacity-30 transition-opacity"></div>
        </Link>
      </div>

      <div className="mt-8 border-t border-pool-200 pt-8">
        <h3 className="text-2xl font-bold text-pool-800 mb-6 flex items-center">
          <svg className="w-6 h-6 mr-2 text-pool-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" /></svg>
          Your Uploaded Videos
        </h3>

        {loading && (
          <div className="flex justify-center items-center py-10">
            <div className="w-8 h-8 border-4 border-pool-300 border-t-pool-600 rounded-full animate-spin"></div>
            <span className="ml-3 text-pool-600 font-medium animate-pulse">Loading videos...</span>
          </div>
        )}
        
        {error && (
          <div className="bg-red-50 border-l-4 border-red-500 p-4 rounded-md">
            <p className="text-red-700 font-medium">Error loading videos: {error}</p>
          </div>
        )}
        
        {!loading && !error && videos.length === 0 && (
          <div className="text-center py-10 bg-pool-50 rounded-xl border border-pool-100 border-dashed">
            <p className="text-pool-600 font-medium mb-4">You haven't uploaded any videos yet.</p>
            <Link to="/upload" className="text-pool-500 hover:text-pool-700 underline underline-offset-2">Upload your first video</Link>
          </div>
        )}

        {!loading && !error && videos.length > 0 && <VideoList videos={videos} />}
      </div>
    </div>
  );
};

export default Dashboard;
