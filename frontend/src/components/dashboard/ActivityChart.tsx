import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ActivityPoint } from "../../types/analytics";
import { formatWeekday } from "../../utils/dateUtils";

export function ActivityChart({ data }: { data: ActivityPoint[] }) {
  return (
    <div className="surface flex h-full flex-col p-4">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-[14px] font-semibold text-ink">Memory activity</h2>
          <p className="mt-0.5 text-[12px] text-muted">Created and updated memories over seven days.</p>
        </div>
        <div className="flex items-center gap-3 text-[11px] text-muted">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-sm bg-accent" aria-hidden="true" />
            Created
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-sm bg-info" aria-hidden="true" />
            Updated
          </span>
        </div>
      </div>

      <div className="h-[248px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart
            data={data.map((point) => ({ ...point, day: formatWeekday(point.date) }))}
            margin={{ top: 8, right: 4, bottom: 0, left: -26 }}
          >
            <defs>
              <linearGradient id="createdFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#8B9CFB" stopOpacity={0.22} />
                <stop offset="100%" stopColor="#8B9CFB" stopOpacity={0} />
              </linearGradient>
              <linearGradient id="updatedFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#38BDF8" stopOpacity={0.18} />
                <stop offset="100%" stopColor="#38BDF8" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="#1E252F" strokeDasharray="2 4" vertical={false} />
            <XAxis
              dataKey="day"
              tick={{ fill: "#667080", fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              dy={6}
            />
            <YAxis
              tick={{ fill: "#667080", fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              allowDecimals={false}
              width={44}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: "#1B222C",
                border: "1px solid #333C48",
                borderRadius: 8,
                fontSize: 12,
                color: "#F5F7FA",
              }}
              labelStyle={{ color: "#929BA8", fontSize: 11, marginBottom: 4 }}
              cursor={{ stroke: "#333C48", strokeDasharray: "3 3" }}
            />
            <Area
              type="monotone"
              dataKey="created"
              name="Created"
              stroke="#8B9CFB"
              strokeWidth={1.6}
              fill="url(#createdFill)"
            />
            <Area
              type="monotone"
              dataKey="updated"
              name="Updated"
              stroke="#38BDF8"
              strokeWidth={1.6}
              fill="url(#updatedFill)"
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
