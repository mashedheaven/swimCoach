// src/pages/Upload.tsx
import React, { useState } from "react";
import FeedbackCard from "../components/FeedbackCard";

interface UploadResponse {
  status: string;
  filename: string;
  results: {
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
    skillLevel: string;           // ← NEW
    visualFeedback: string[];     // ← NEW (URLs of frame images)
  };
}


const MAX_FILE_SIZE_MB = 300;

const Upload: React.FC = () => {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [feedbackData, setFeedbackData] = useState<UploadResponse | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      if (file.size / (1024 * 1024) > MAX_FILE_SIZE_MB) {
        alert(`File too large. Max allowed size is ${MAX_FILE_SIZE_MB}MB`);
        return;
      }
      setSelectedFile(file);
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) return;

    setUploading(true);
    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("stroke", "freestyle");

    try {
      const response = await fetch("/api/upload", {
        method: "POST",
        body: formData,
      });

      const data: UploadResponse = await response.json();
      if (data.status === "success") {
        setFeedbackData(data);
        setSelectedFile(null);
      } else {
        alert("Upload failed: " + JSON.stringify(data));
      }
    } catch (err) {
      console.error(err);
      alert("Upload error, check console.");
    } finally {
      setUploading(false);
    }
  };

  const handleReset = () => {
    setFeedbackData(null);
    setSelectedFile(null);
  };

  if (feedbackData) {
    return (
      <FeedbackCard
        filename={feedbackData.filename}
        stroke={feedbackData.results.stroke}
        feedback={feedbackData.results.feedback}
        metrics={feedbackData.results.metrics}
        skillLevel={feedbackData.results.skillLevel}           // ← NEW
        visualFeedback={feedbackData.results.visualFeedback}   // ← NEW
        onUploadAnother={handleReset}
      />
    );
  }


  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-100 to-cyan-200 rounded-xl flex items-center justify-center p-6">
      <div className="w-full max-w-lg bg-white rounded-2xl shadow-xl p-8">
        <h1 className="text-2xl font-bold text-center text-blue-800 mb-6">
          Upload Your Swim Stroke Video
        </h1>

        <div className="mb-6">
          <input
            type="file"
            accept="video/*"
            onChange={handleFileChange}
            className="block w-full text-sm text-gray-600 
                       file:mr-4 file:py-2 file:px-4
                       file:rounded-lg file:border-0
                       file:text-sm file:font-semibold
                       file:bg-blue-50 file:text-blue-700
                       hover:file:bg-blue-100 cursor-pointer"
          />
          <p className="text-xs text-gray-500 mt-2">
            Max file size: {MAX_FILE_SIZE_MB}MB. Only video files allowed.
          </p>
        </div>

        {selectedFile && (
          <div className="mb-6">
            <video
              src={URL.createObjectURL(selectedFile)}
              controls
              className="w-full h-64 object-contain rounded-xl shadow"
            />
          </div>
        )}

        <button
          onClick={handleUpload}
          disabled={!selectedFile || uploading}
          className={`w-full py-3 px-6 rounded-xl text-white font-semibold text-lg transition 
            ${selectedFile && !uploading
              ? "bg-blue-600 hover:bg-blue-700 shadow-md hover:shadow-lg"
              : "bg-gray-300 cursor-not-allowed"
            }`}
        >
          {uploading ? "Uploading..." : "Upload Video"}
        </button>

        {uploading && (
          <div className="flex justify-center mt-4">
            <div className="w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
          </div>
        )}
      </div>
    </div>
  );
};

export default Upload;
