import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";
import type { Memory } from "../../types/memory";
import { formatDate } from "../../utils/dateUtils";
import { MemoryStatusBadge } from "../memories/MemoryStatusBadge";

export function RecentMemories({ memories }: { memories: Memory[] }) {
  return (
    <div className="surface flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-line px-4 py-3.5">
        <div>
          <h2 className="text-[14px] font-semibold text-ink">Recent memories</h2>
          <p className="mt-0.5 text-[12px] text-muted">Most recently created or updated.</p>
        </div>
        <Link
          to="/memories"
          className="inline-flex items-center gap-1 text-[12px] text-muted transition-colors hover:text-ink"
        >
          Explorer
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </div>

      <div className="flex-1 overflow-x-auto">
        <table className="w-full min-w-[420px]">
          <thead>
            <tr className="border-b border-line">
              <th scope="col" className="px-4 py-2 text-left text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
                Memory
              </th>
              <th scope="col" className="px-4 py-2 text-left text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
                Category
              </th>
              <th scope="col" className="px-4 py-2 text-left text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
                Status
              </th>
              <th scope="col" className="px-4 py-2 text-right text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
                Date
              </th>
            </tr>
          </thead>
          <tbody>
            {memories.map((memory) => (
              <tr key={memory.memory_id} className="border-b border-line last:border-b-0">
                <td className="px-4 py-2.5">
                  <p className="truncate text-[12px] font-medium text-ink">{memory.value}</p>
                  <p className="truncate text-[11px] text-faint">{memory.attribute}</p>
                </td>
                <td className="px-4 py-2.5 text-[11px] text-muted">{memory.category}</td>
                <td className="px-4 py-2.5">
                  <MemoryStatusBadge status={memory.status} />
                </td>
                <td className="whitespace-nowrap px-4 py-2.5 text-right text-[11px] text-muted">
                  {formatDate(memory.updated_at)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
