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
    <div className="w-full max-w-2xl mx-auto py-8">
      <div className="glass-panel rounded-2xl shadow-xl p-8 sm:p-10 relative overflow-hidden">
        <div className="absolute top-0 right-0 -mr-16 -mt-16 w-32 h-32 bg-pool-400 rounded-full opacity-20 blur-2xl pointer-events-none"></div>
        <div className="absolute bottom-0 left-0 -ml-16 -mb-16 w-32 h-32 bg-accent-yellow rounded-full opacity-20 blur-2xl pointer-events-none"></div>

        <div className="relative z-10">
          <h1 className="text-3xl font-bold text-center text-pool-800 mb-2">
            Analyze Your Stroke
          </h1>
          <p className="text-center text-pool-600 mb-8 font-medium">Upload a video of your swimming session to get AI-powered feedback.</p>

          <div className="mb-8">
            <div className="border-2 border-dashed border-pool-300 bg-white/50 rounded-2xl p-8 text-center hover:bg-pool-50/50 transition-colors">
              <input
                type="file"
                accept="video/*"
                onChange={handleFileChange}
                className="hidden"
                id="video-upload"
              />
              <label htmlFor="video-upload" className="cursor-pointer flex flex-col items-center">
                <div className="w-16 h-16 bg-pool-100 text-pool-600 rounded-full flex items-center justify-center mb-4 shadow-sm group-hover:scale-110 transition-transform">
                  <svg className="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" /></svg>
                </div>
                <span className="text-pool-700 font-semibold mb-1">Click to browse or drag and drop</span>
                <span className="text-pool-500 text-sm">MP4, MOV up to {MAX_FILE_SIZE_MB}MB</span>
              </label>
            </div>
            
            {selectedFile && (
              <div className="mt-4 flex items-center justify-between bg-pool-50 border border-pool-200 rounded-xl p-4">
                <div className="flex items-center overflow-hidden">
                  <svg className="w-6 h-6 text-pool-500 flex-shrink-0 mr-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" /></svg>
                  <span className="text-pool-700 font-medium truncate">{selectedFile.name}</span>
                </div>
                <span className="text-pool-500 text-sm ml-4 flex-shrink-0">{(selectedFile.size / (1024 * 1024)).toFixed(1)} MB</span>
              </div>
            )}
          </div>

          {selectedFile && (
            <div className="mb-8 rounded-xl overflow-hidden shadow-lg border border-pool-100 bg-black/5">
              <video
                src={URL.createObjectURL(selectedFile)}
                controls
                className="w-full h-auto max-h-[400px] object-contain"
              />
            </div>
          )}

          <button
            onClick={handleUpload}
            disabled={!selectedFile || uploading}
            className={`w-full py-4 px-6 rounded-xl font-bold text-lg transition-all duration-300 flex justify-center items-center 
              ${selectedFile && !uploading
                ? "bg-pool-600 text-white shadow-md hover:bg-pool-700 hover:shadow-lg transform hover:-translate-y-0.5"
                : "bg-pool-100 text-pool-400 cursor-not-allowed border border-pool-200"
              }`}
          >
            {uploading ? (
              <>
                <svg className="animate-spin -ml-1 mr-3 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>
                Uploading & Analyzing...
              </>
            ) : "Start Analysis"}
          </button>
        </div>
      </div>
    </div>
  );
};

export default Upload;
