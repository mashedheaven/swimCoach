import React from "react";
import { Video } from "../pages/Dashboard";

interface VideoListProps {
  videos: Video[];
}

const VideoList: React.FC<VideoListProps> = ({ videos }) => {
  if (!Array.isArray(videos) || videos.length === 0) {
    return <p className="text-gray-500 text-center py-4">No videos uploaded yet.</p>;
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      {videos.map((video: any) => (
        <div
          key={video.id}
          className="bg-white p-5 rounded-xl shadow border border-pool-100 hover:shadow-xl hover:-translate-y-1 transition-all duration-300 group"
        >
          <div className="flex justify-between items-start mb-3">
            <h4 className="font-bold text-pool-800 truncate pr-2 group-hover:text-pool-600 transition-colors">{video.filename}</h4>
            <span className="bg-pool-100 text-pool-700 text-xs px-2.5 py-1 rounded-full font-semibold capitalize whitespace-nowrap">
              {video.stroke || "Unknown"}
            </span>
          </div>
          
          <div className="text-sm text-pool-600/80 mb-4 flex items-center">
            <svg className="w-4 h-4 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
            {video.uploadedAt ? new Date(video.uploadedAt).toLocaleDateString(undefined, {
              year: 'numeric', month: 'short', day: 'numeric',
              hour: '2-digit', minute: '2-digit'
            }) : "Unknown date"}
          </div>

          {video.feedback ? (
            <div className="mt-4 pt-4 border-t border-pool-50">
              <div className="flex justify-between items-center">
                <span className="text-xs text-pool-500 font-medium uppercase tracking-wide">Score</span>
                <span className="text-lg font-bold text-accent-yellow-hover">{video.feedback.score}/100</span>
              </div>
            </div>
          ) : (
            <div className="mt-4 pt-4 border-t border-pool-50">
              <span className="text-xs text-pool-400 font-medium italic">Pending Analysis...</span>
            </div>
          )}
        </div>
      ))}
    </div>
  );
};

export default VideoList;
