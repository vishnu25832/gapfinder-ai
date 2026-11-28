
import {
    ResponsiveContainer,
    AreaChart,
    Area,
    CartesianGrid,
    XAxis,
    YAxis,
    Tooltip
  } from "recharts";
  
  function DashboardChart({ data }) {
    return (
      <div className="chart-container">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="attempt" />
            <YAxis domain={[0, 100]} />
            <Tooltip />
            <Area
              dataKey="accuracy"
              stroke="#8064e9"
              fill="#8064e930"
              strokeWidth={3}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    );
  }
  
  export default DashboardChart;
  