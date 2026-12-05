import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import type { StatusSlice } from "../../types/analytics";
import { STATUS_META, STATUS_COLORS } from "../../utils/memoryUtils";
import { formatPercent } from "../../utils/formatters";

export function StatusChart({ data }: { data: StatusSlice[] }) {
  const total = data.reduce((sum, slice) => sum + slice.count, 0) || 1;

  return (
    <div className="surface flex h-full flex-col p-4">
      <div className="mb-2">
        <h2 className="text-[14px] font-semibold text-ink">Memory status</h2>
        <p className="mt-0.5 text-[12px] text-muted">Current, historical, disputed and archived.</p>
      </div>

      <div className="flex flex-1 flex-col items-center gap-2 sm:flex-row">
        <div className="h-[200px] w-full max-w-[220px]">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={data}
                dataKey="count"
                nameKey="status"
                innerRadius={54}
                outerRadius={78}
                paddingAngle={2}
                stroke="#151A21"
                strokeWidth={2}
              >
                {data.map((slice) => (
                  <Cell key={slice.status} fill={STATUS_COLORS[slice.status]} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  backgroundColor: "#1B222C",
                  border: "1px solid #333C48",
                  borderRadius: 8,
                  fontSize: 12,
                  color: "#F5F7FA",
                }}
                formatter={(value: number, name: string) => [value, STATUS_META[name as keyof typeof STATUS_META]?.label ?? name]}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <ul className="w-full flex-1 space-y-2">
          {data.map((slice) => (
            <li key={slice.status} className="flex items-center justify-between gap-3 text-[12px]">
              <span className="flex items-center gap-2 text-muted">
                <span
                  className="h-2 w-2 rounded-full"
                  style={{ backgroundColor: STATUS_COLORS[slice.status] }}
                  aria-hidden="true"
                />
                {STATUS_META[slice.status].label}
              </span>
              <span className="flex items-center gap-2">
                <span className="font-mono text-ink">{slice.count}</span>
                <span className="font-mono text-[11px] text-faint">
                  {formatPercent(slice.count / total)}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
