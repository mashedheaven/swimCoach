import React from "react";

interface FeedbackCardProps {
  filename: string;
  stroke: string;
  feedback: {
    message: string;
    score: number;
    suggestions: string[];
  };
  metrics: {
    strokeEfficiency: number;
    speed: number;
    consistency: number;
  };
  skillLevel?: string;
  visualFeedback?: string[];
  onUploadAnother: () => void;
}

const FeedbackCard: React.FC<FeedbackCardProps> = ({
  filename,
  stroke,
  feedback,
  metrics,
  skillLevel,
  visualFeedback,
  onUploadAnother
}) => {
  return (
    <div className="max-w-md mx-auto mt-8 p-6 bg-white rounded-2xl shadow-lg">
      {/* Header */}
      <h2 className="text-2xl font-bold text-blue-700 mb-2 text-center">
        Your Feedback for {stroke.charAt(0).toUpperCase() + stroke.slice(1)}
      </h2>

      <p className="text-sm text-gray-500 text-center mb-4">{filename}</p>

      {/* Score + Skill Level */}
      <div className="flex items-center justify-center gap-3 mb-6">
        <p className="text-lg font-semibold text-gray-800">
          Score: {feedback.score * 100}%
        </p>
        {skillLevel && (
          <span className="px-3 py-1 text-sm rounded-full bg-indigo-100 text-indigo-700 font-medium">
            {skillLevel}
          </span>
        )}
      </div>

      <p><strong>Posture:</strong> {feedback.message}</p>

      <div className="mt-4">
        <p className="font-semibold">Suggestions:</p>
        <ul className="list-disc list-inside text-gray-700">
          {feedback.suggestions.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ul>
      </div>

      {/* Metrics */}
      <div className="mt-4 space-y-3">
        <div>
          <p className="font-semibold">Stroke Efficiency:</p>
          <div className="w-full bg-gray-200 rounded-full h-2">
            <div
              className="bg-green-500 h-2 rounded-full"
              style={{ width: `${metrics.strokeEfficiency}%` }}
            />
          </div>
        </div>

        <div>
          <p className="font-semibold">Consistency:</p>
          <div className="w-full bg-gray-200 rounded-full h-2">
            <div
              className="bg-blue-500 h-2 rounded-full"
              style={{ width: `${metrics.consistency}%` }}
            />
          </div>
        </div>

        <p className="font-semibold">Speed: {metrics.speed} m/s</p>
      </div>

      {/* Visual Feedback Images */}
      {visualFeedback && visualFeedback.length > 0 && (
        <div className="mt-6">
          <p className="font-semibold mb-2">Visual Feedback:</p>
          <div className="grid grid-cols-3 gap-2">
            {visualFeedback.map((src, i) => (
              <img
                key={i}
                src={src}
                alt={`Feedback ${i + 1}`}
                className="w-full h-20 object-cover rounded-lg border"
              />
            ))}
          </div>
        </div>
      )}

      <button
        onClick={onUploadAnother}
        className="mt-6 w-full py-2 px-4 rounded-lg bg-indigo-500 hover:bg-indigo-600 text-white transition"
      >
        Upload Another Video
      </button>
    </div>
  );
};

export default FeedbackCard;
