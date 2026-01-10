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
        const res = await fetch("http://127.0.0.1:5000/api/get_videos");
        if (!res.ok) throw new Error("Failed to fetch videos");
        const data = await res.json();

        const mapped = (data.videos || []).map((v: any) => ({
          id: v.video_id, // ✅ map API -> frontend
          filename: v.filename,
          stroke: v.stroke,
          uploadedAt: v.upload_time,
          feedback: {
            score: v.score,
            strokeEfficiency: v.metrics?.strokeEfficiency ?? 0,
            consistency: v.metrics?.consistency ?? 0,
            speed: v.metrics?.speed ?? 0,
            suggestions: v.suggestions ?? [],
          },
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
    <div className="max-w-4xl w-full bg-white p-8 rounded-xl shadow-lg">
      <h2 className="text-3xl font-bold text-blue-700 mb-4">
        Welcome, {user.name}!
      </h2>
      {/* <p className="text-gray-700 mb-6">Your email: {user.email}</p> */}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
        <Link
          to="/upload"
          className="bg-blue-200 text-blue-900 p-4 rounded-lg shadow hover:shadow-md hover:bg-green-300 transition block"
        >
          <h3 className="font-semibold mb-2">Upload Swim Data</h3>
          <p>Upload your swimming session files for analysis.</p>
        </Link>

        <Link
          to="/progress"
          className="bg-blue-200 text-green-900 p-4 rounded-lg shadow hover:shadow-md hover:bg-green-300 transition block"
        >
          <h3 className="font-semibold mb-2">Track Progress</h3>
          <p>View performance metrics and get coaching tips.</p>
        </Link>

        <Link
          to="/drills"
          className="bg-blue-200 text-yellow-900 p-4 rounded-lg shadow hover:shadow-md hover:bg-green-300 transition block"
        >
          <h3 className="font-semibold mb-2">Corrective Drills</h3>
          <p>Get personalized drills to improve your strokes.</p>
        </Link>
      </div>


      {/* <h3 className="text-2xl font-semibold mb-4">Your Uploaded Videos</h3>

      {loading && <p>Loading videos...</p>}
      {error && <p className="text-red-500">Error: {error}</p>}
      {!loading && !error && <VideoList videos={videos} />} */}
    </div>
  );
};

export default Dashboard;
