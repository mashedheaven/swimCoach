import React from "react";
import { Video } from "../pages/Progress";

interface TrackProgressCardProps {
  video: Video;
}

const TrackProgressCard: React.FC<TrackProgressCardProps> = ({ video }) => {
  return (
    <div key={video.id} className="p-4 border rounded-xl shadow-sm">
      <p className="font-semibold">{video.filename}</p>
      <p className="text-sm text-gray-500">Stroke: {video.stroke}</p>
      <p className="text-sm text-gray-500">
        Uploaded: {new Date(video.uploadedAt).toLocaleString()}
      </p>

      {video.feedback ? (
        <div className="mt-2">
          <p>Score: {video.feedback.score}</p>
          <p>Efficiency: {video.feedback.strokeEfficiency}</p>
          <p>Consistency: {video.feedback.consistency}</p>
          <p>Speed: {video.feedback.speed}</p>
          <p className="text-sm text-gray-700">
            Suggestions:{" "}
            {video.feedback.suggestions.map((s, i) => (
              <span key={i}>{s}{i < video.feedback!.suggestions.length - 1 ? ", " : ""}</span>
            ))}
          </p>
        </div>
      ) : (
        <p className="text-sm text-gray-500">No feedback yet</p>
      )}
    </div>
  );
};

export default TrackProgressCard;
