import React from "react";
import { Video } from "../pages/Dashboard";

interface VideoListProps {
  videos: Video[];
}

const VideoList: React.FC<VideoListProps> = ({ videos }) => {
  if (!Array.isArray(videos) || videos.length === 0) {
    return <p>No videos uploaded yet.</p>;
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {videos.map((video) => (
        <div
          key={video.id}
          className="p-4 border rounded shadow hover:shadow-md transition"
        >
          <h4 className="font-semibold">{video.filename}</h4>
          <p>Stroke Type: {video.stroke_type}</p>
          <p>Uploaded: {new Date(video.upload_time).toLocaleString()}</p>
        </div>
      ))}
    </div>
  );
};

export default VideoList;
