import { Handle, Position, type NodeProps } from "@xyflow/react";
import type { GraphFlowNode } from "../../types/api";
import type { MemoryStatus } from "../../types/memory";
import { classNames, formatConfidence } from "../../utils/formatters";
import { STATUS_META } from "../../utils/memoryUtils";

const BORDER: Record<MemoryStatus, string> = {
  current: "border-line-strong",
  historical: "border-line",
  disputed: "border-[#F59E0B]/50",
  archived: "border-line",
};

export function MemoryNode({ data, selected }: NodeProps<GraphFlowNode>) {
  const status = (data.status as MemoryStatus) ?? "current";
  const meta = STATUS_META[status];
  const isInactive = status === "historical" || status === "archived";

  return (
    <div
      className={classNames(
        "w-[246px] rounded-card border bg-card px-3 py-2.5 transition-colors",
        BORDER[status],
        selected && "border-accent",
        isInactive && "opacity-70",
      )}
    >
      <Handle type="target" position={Position.Left} className="!h-1.5 !w-1.5 !border-0 !bg-line-strong" />

      <div className="flex items-center justify-between gap-2">
        <p className="truncate text-[10px] uppercase tracking-[0.06em] text-faint">
          {data.category}
        </p>
        <span className={classNames("flex items-center gap-1 text-[10px]", meta.text)}>
          <span className={classNames("h-1.5 w-1.5 rounded-full", meta.dot)} aria-hidden="true" />
          {meta.label}
        </span>
      </div>

      <p
        className={classNames(
          "mt-1 truncate text-[12px] font-medium text-ink",
          status === "historical" && "text-muted line-through decoration-faint",
          status === "archived" && "text-faint",
        )}
      >
        {data.value}
      </p>
      <p className="truncate text-[10px] text-muted">{data.attribute}</p>

      <div className="mt-2 flex items-center gap-2">
        <div className="h-1 flex-1 overflow-hidden rounded-full bg-surface">
          <div
            className="h-full rounded-full bg-accent"
            style={{ width: `${Math.round((data.confidence ?? 0) * 100)}%` }}
          />
        </div>
        <span className="font-mono text-[10px] text-faint">{formatConfidence(data.confidence ?? 0)}</span>
      </div>

      <Handle type="source" position={Position.Right} className="!h-1.5 !w-1.5 !border-0 !bg-line-strong" />
    </div>
  );
}
