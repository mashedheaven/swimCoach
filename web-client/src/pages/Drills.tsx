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
        const res = await fetch("http://127.0.0.1:5001/api/get_drills");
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
      const res = await fetch("http://127.0.0.1:5001/api/complete_drill", {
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
    <div className="p-6 md:p-10 max-w-7xl mx-auto space-y-10">
      <div className="text-center max-w-2xl mx-auto mb-12">
        <h2 className="text-3xl md:text-5xl font-bold text-pool-800 mb-4 tracking-tight">
          Your Corrective Drills
        </h2>
        <p className="text-pool-600 font-medium text-lg">Personalized exercises based on your AI feedback to perfect your technique.</p>
      </div>

      {drills.length === 0 ? (
        <div className="glass-panel p-12 rounded-3xl text-center border-dashed border-2 border-pool-300">
          <svg className="w-16 h-16 text-pool-300 mx-auto mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 002-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" /></svg>
          <h3 className="text-xl font-bold text-pool-800 mb-2">No Drills Assigned</h3>
          <p className="text-pool-600">Upload a video to get personalized drills based on your performance.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
          {drills.map((d, index) => {
            const isCompleted = completedDrills.includes(d.id);
            const isTopDrill = index < 3; // top 3 recommended drills

            return (
              <div
                key={d.id}
                className={`flex flex-col bg-white rounded-3xl shadow-lg overflow-hidden transition-all duration-300 hover:shadow-xl hover:-translate-y-1 group relative
        ${isCompleted ? "opacity-75" : ""}
        ${isTopDrill && !isCompleted ? "border-2 border-accent-yellow ring-4 ring-accent-yellow/10" : "border border-pool-100"}`}
              >
                {isTopDrill && !isCompleted && (
                  <div className="absolute top-0 right-0 bg-accent-yellow text-pool-900 text-xs font-bold px-3 py-1 rounded-bl-xl z-10 shadow-sm flex items-center">
                    <svg className="w-3 h-3 mr-1" fill="currentColor" viewBox="0 0 20 20"><path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" /></svg>
                    Top Priority
                  </div>
                )}
                
                {isCompleted && (
                  <div className="absolute inset-0 bg-white/40 backdrop-blur-[1px] z-20 flex items-center justify-center rounded-3xl pointer-events-none">
                    <div className="bg-green-500 text-white p-3 rounded-full shadow-lg transform rotate-12 scale-110">
                      <svg className="w-10 h-10" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" /></svg>
                    </div>
                  </div>
                )}

                {d.videoUrl ? (
                  <div className="relative pt-[56.25%] bg-pool-900 overflow-hidden">
                    <video src={d.videoUrl} className="absolute inset-0 w-full h-full object-cover opacity-80 group-hover:opacity-100 transition-opacity" />
                    <div className="absolute inset-0 flex items-center justify-center bg-black/20 group-hover:bg-transparent transition-colors">
                      <div className="w-12 h-12 bg-white/30 backdrop-blur-sm rounded-full flex items-center justify-center group-hover:scale-110 transition-transform cursor-pointer">
                        <svg className="w-6 h-6 text-white ml-1" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM9.555 7.168A1 1 0 008 8v4a1 1 0 001.555.832l3-2a1 1 0 000-1.664l-3-2z" clipRule="evenodd" /></svg>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="h-40 bg-pool-100 flex items-center justify-center text-pool-400">
                    <svg className="w-12 h-12 opacity-50" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" /></svg>
                  </div>
                )}

                <div className="p-6 flex flex-col flex-grow">
                  <h3 className="text-xl font-bold text-pool-900 mb-2">{d.name}</h3>
                  <p className="text-pool-600 mb-6 flex-grow leading-relaxed line-clamp-3">{d.description}</p>
                  
                  <div className="bg-pool-50 p-3 rounded-xl mb-6 border border-pool-100">
                    <p className="text-xs text-pool-500 uppercase tracking-wider font-bold mb-1">Target</p>
                    <p className="text-pool-800 font-semibold">{d.reps}</p>
                  </div>

                  <button
                    onClick={() => handleCompleteDrill(d.id)}
                    disabled={isCompleted}
                    className={`w-full py-3 rounded-xl font-bold transition-all duration-300 ${
                      isCompleted 
                        ? "bg-green-100 text-green-700 cursor-not-allowed" 
                        : "bg-pool-600 text-white hover:bg-pool-700 hover:shadow-md transform hover:-translate-y-0.5"
                    }`}
                  >
                    {isCompleted ? "Completed" : "Mark as Completed"}
                  </button>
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
