import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { CategorySlice } from "../../types/analytics";
import { CATEGORY_COLORS } from "../../utils/memoryUtils";

export function CategoryChart({ data }: { data: CategorySlice[] }) {
  return (
    <div className="surface flex h-full flex-col p-4">
      <div className="mb-4">
        <h2 className="text-[14px] font-semibold text-ink">Memory categories</h2>
        <p className="mt-0.5 text-[12px] text-muted">How your knowledge is distributed today.</p>
      </div>

      <div className="h-[248px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={data}
            layout="vertical"
            margin={{ top: 0, right: 12, bottom: 0, left: 4 }}
            barCategoryGap={8}
          >
            <CartesianGrid stroke="#1E252F" strokeDasharray="2 4" horizontal={false} />
            <XAxis
              type="number"
              tick={{ fill: "#667080", fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              allowDecimals={false}
            />
            <YAxis
              type="category"
              dataKey="category"
              tick={{ fill: "#929BA8", fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              width={82}
            />
            <Tooltip
              cursor={{ fill: "#1B222C" }}
              contentStyle={{
                backgroundColor: "#1B222C",
                border: "1px solid #333C48",
                borderRadius: 8,
                fontSize: 12,
                color: "#F5F7FA",
              }}
            />
            <Bar dataKey="count" name="Memories" radius={[0, 3, 3, 0]} barSize={12}>
              {data.map((slice) => (
                <Cell key={slice.category} fill={CATEGORY_COLORS[slice.category]} fillOpacity={0.85} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
