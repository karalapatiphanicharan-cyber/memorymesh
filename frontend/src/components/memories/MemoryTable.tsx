import { ArrowDown, ArrowUp, ChevronRight, History, Pencil, Trash2 } from "lucide-react";
import type { Memory } from "../../types/memory";
import { formatDate } from "../../utils/dateUtils";
import { classNames, formatConfidence } from "../../utils/formatters";
import { confidenceTone } from "../../utils/memoryUtils";
import type { MemorySortKey } from "../../utils/searchUtils";
import { Dropdown } from "../common/Dropdown";
import { MemoryStatusBadge } from "./MemoryStatusBadge";

interface MemoryTableProps {
  memories: Memory[];
  selectedId?: string | null;
  onSelect: (memory: Memory) => void;
  onEdit: (memory: Memory) => void;
  onDelete: (memory: Memory) => void;
  sortKey: MemorySortKey;
  sortDirection: "asc" | "desc";
  onSort: (key: MemorySortKey) => void;
}

export function MemoryTable({
  memories,
  selectedId,
  onSelect,
  onEdit,
  onDelete,
  sortKey,
  sortDirection,
  onSort,
}: MemoryTableProps) {
  const SortHeader = ({ label, sortAs, className }: { label: string; sortAs: MemorySortKey; className?: string }) => {
    const active = sortKey === sortAs;
    return (
      <th scope="col" className={classNames("px-4 py-2.5 text-left", className)}>
        <button
          type="button"
          onClick={() => onSort(sortAs)}
          className={classNames(
            "inline-flex items-center gap-1 text-[10px] font-medium uppercase tracking-[0.1em] transition-colors",
            active ? "text-ink" : "text-faint hover:text-muted",
          )}
        >
          {label}
          {active &&
            (sortDirection === "asc" ? (
              <ArrowUp className="h-3 w-3" aria-hidden="true" />
            ) : (
              <ArrowDown className="h-3 w-3" aria-hidden="true" />
            ))}
        </button>
      </th>
    );
  };

  return (
    <div className="hidden overflow-hidden rounded-card border border-line bg-card md:block">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[860px] border-collapse">
          <thead>
            <tr className="border-b border-line bg-sidebar">
              <SortHeader label="Memory" sortAs="attribute" />
              <th scope="col" className="px-4 py-2.5 text-left text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
                Category
              </th>
              <th scope="col" className="px-4 py-2.5 text-left text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
                Subject
              </th>
              <th scope="col" className="px-4 py-2.5 text-left text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
                Status
              </th>
              <SortHeader label="Confidence" sortAs="confidence" />
              <SortHeader label="Last updated" sortAs="updated_at" />
              <th scope="col" className="px-4 py-2.5 text-right text-[10px] font-medium uppercase tracking-[0.1em] text-faint">
                Actions
              </th>
            </tr>
          </thead>
          <tbody>
            {memories.map((memory) => (
              <tr
                key={memory.memory_id}
                onClick={() => onSelect(memory)}
                className={classNames(
                  "cursor-pointer border-b border-line transition-colors last:border-b-0",
                  selectedId === memory.memory_id ? "bg-raised" : "hover:bg-surface",
                )}
              >
                <td className="table-cell max-w-[320px]">
                  <div className="flex items-center gap-2">
                    <ChevronRight
                      className={classNames(
                        "h-3.5 w-3.5 shrink-0",
                        selectedId === memory.memory_id ? "text-accent" : "text-faint",
                      )}
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <p className="truncate text-[13px] font-medium text-ink">{memory.value}</p>
                      <p className="truncate text-[11px] text-faint">
                        {memory.attribute} · <span className="font-mono">{memory.memory_id}</span>
                      </p>
                    </div>
                  </div>
                </td>
                <td className="table-cell">
                  <span className="text-[12px] text-muted">{memory.category}</span>
                </td>
                <td className="table-cell">
                  <span className="text-[12px] text-muted">{memory.subject}</span>
                </td>
                <td className="table-cell">
                  <MemoryStatusBadge status={memory.status} />
                </td>
                <td className="table-cell">
                  <span className={classNames("font-mono text-[12px]", confidenceTone(memory.confidence))}>
                    {formatConfidence(memory.confidence)}
                  </span>
                </td>
                <td className="table-cell whitespace-nowrap text-[12px] text-muted">
                  {formatDate(memory.updated_at)}
                </td>
                <td className="table-cell text-right">
                  <div className="flex justify-end" onClick={(event) => event.stopPropagation()}>
                    <Dropdown
                      label={`Actions for ${memory.attribute}`}
                      items={[
                        { label: "View details", onSelect: () => onSelect(memory) },
                        { label: "Edit memory", icon: <Pencil className="h-3.5 w-3.5" />, onSelect: () => onEdit(memory) },
                        {
                          label: "View history",
                          icon: <History className="h-3.5 w-3.5" />,
                          onSelect: () => onSelect(memory),
                        },
                        {
                          label: "Archive memory",
                          icon: <Trash2 className="h-3.5 w-3.5" />,
                          danger: true,
                          onSelect: () => onDelete(memory),
                        },
                      ]}
                      trigger={({ toggle }) => (
                        <button
                          type="button"
                          onClick={toggle}
                          aria-label={`Actions for ${memory.attribute}`}
                          className="flex h-7 w-7 items-center justify-center rounded-md text-faint transition-colors hover:bg-raised hover:text-ink"
                        >
                          <span className="text-base leading-none">···</span>
                        </button>
                      )}
                    />
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
