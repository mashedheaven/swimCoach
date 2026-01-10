import React, { useEffect, useState } from "react";

// Drill type
export interface Drill {
  id: number;
  name: string;
  description: string;
  reps: string;
  videoUrl?: string; // optional demo video
  priority: number;
}

const Drills: React.FC = () => {
  const [drills, setDrills] = useState<Drill[]>([]);
  const [completedDrills, setCompletedDrills] = useState<number[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchDrills = async () => {
      try {
        const res = await fetch("http://127.0.0.1:5000/api/get_drills");
        if (!res.ok) throw new Error("Failed to fetch drills");

        const data = await res.json();
        const sortedDrills = (data.drills || []).sort((a: Drill, b: Drill) => a.priority - b.priority);
        setDrills(sortedDrills);
      } catch (err: any) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchDrills();
  }, []);


  const handleCompleteDrill = async (drillId: number) => {
    try {
      const res = await fetch("http://127.0.0.1:5000/api/complete_drill", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: 1, // replace with actual user id
          drill_id: drillId,
          video_id: 5 // optional
        }),
      });

      const data = await res.json();
      if (data.status === "success") {
        setCompletedDrills((prev) => [...prev, drillId]);
      }
    } catch (err) {
      console.error(err);
    }
  };

  if (loading)
    return <p className="text-center mt-10 text-gray-500 animate-pulse">Loading drills...</p>;
  if (error)
    return <p className="text-center mt-10 text-red-500 font-semibold">Error: {error}</p>;

  return (
    <div className="p-6 md:p-10 max-w-7xl mx-auto">
      <h2 className="text-3xl md:text-4xl font-bold text-blue-700 mb-8 text-center">
        Your Corrective Drills
      </h2>

      {drills.length === 0 ? (
        <p className="text-center text-gray-500">No drills available at the moment.</p>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {drills.map((d, index) => {
            const isCompleted = completedDrills.includes(d.id);
            const isTopDrill = index < 3; // top 3 recommended drills

            return (
              <div
                key={d.id}
                className={`flex flex-col justify-between bg-white rounded-2xl shadow-lg p-6 transition-transform duration-300 hover:scale-105
        ${isCompleted ? "border-l-4 border-green-500 bg-green-50" : "border border-gray-100"}
        ${isTopDrill ? "bg-yellow-50 border-yellow-400" : ""}`}
              >
                <div className="flex justify-between items-center mb-4">
                  <h3 className="text-xl font-semibold text-gray-800">{d.name}</h3>
                  {isTopDrill && <span className="text-yellow-600 font-bold">Priority {index + 1}</span>}
                </div>

                <p className="text-gray-700 mb-2">{d.description}</p>
                <p className="text-gray-600 font-medium mb-4">Sets/Reps: {d.reps}</p>

                {d.videoUrl && (
                  <video src={d.videoUrl} controls className="w-full h-40 md:h-48 rounded-xl shadow mb-4 object-cover" />
                )}

                <div className="flex justify-between items-center">
                  {!isCompleted ? (
                    <button
                      onClick={() => handleCompleteDrill(d.id)}
                      className="px-4 py-2 bg-blue-500 text-white rounded-xl hover:bg-blue-600 transition"
                    >
                      Mark as Completed
                    </button>
                  ) : (
                    <span className="text-green-600 font-bold text-2xl animate-pulse">✔️</span>
                  )}
                </div>
              </div>
            );
          })}

        </div>
      )}
    </div>
  );
};

export default Drills;
