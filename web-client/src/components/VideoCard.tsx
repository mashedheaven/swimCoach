import React from "react";

interface VideoCardProps {
  filename: string;
  stroke_type: string;
  upload_time: string;
}

const VideoCard: React.FC<VideoCardProps> = ({ filename, stroke_type, upload_time }) => {
  return (
    <div className="border p-4 rounded shadow-md">
      <h3 className="font-bold">{filename}</h3>
      <p>Stroke Type: {stroke_type}</p>
      <p>Uploaded: {new Date(upload_time).toLocaleString()}</p>
    </div>
  );
};

export default VideoCard;
