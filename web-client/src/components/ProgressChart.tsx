// src/components/ProgressChart.tsx
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, Legend, CartesianGrid } from "recharts";

export interface ChartData {
  id: string;
  uploadedAt: string;
  strokeEfficiency: number;
  consistency: number;
  speed: number;
}

interface Props {
  data: ChartData[];
}

const ProgressChart: React.FC<Props> = ({ data }) => {
  return (
    <div style={{ width: "100%", height: 400 }}>
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="uploadedAt" />
          <YAxis />
          <Tooltip />
          <Legend />
          <Line type="monotone" dataKey="strokeEfficiency" stroke="#8884d8" />
          <Line type="monotone" dataKey="consistency" stroke="#82ca9d" />
          <Line type="monotone" dataKey="speed" stroke="#ffc658" />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
};

export default ProgressChart;
