import { Handle, Position, type NodeProps } from "@xyflow/react";
import { TriangleAlert } from "lucide-react";
import type { GraphFlowNode } from "../../types/api";
import { classNames } from "../../utils/formatters";

export function ConflictNode({ data, selected }: NodeProps<GraphFlowNode>) {
  return (
    <div
      className={classNames(
        "w-[190px] rounded-card border border-dashed bg-card px-3 py-2.5",
        data.status === "pending" ? "border-[#F59E0B]/60" : "border-[#EF4444]/50",
        selected && "border-accent",
      )}
    >
      <Handle type="target" position={Position.Left} className="!h-1.5 !w-1.5 !border-0 !bg-line-strong" />

      <div className="flex items-center gap-2">
        <span className="flex h-6 w-6 items-center justify-center rounded bg-warning-soft text-warning">
          <TriangleAlert className="h-3.5 w-3.5" aria-hidden="true" />
        </span>
        <div className="min-w-0">
          <p className="truncate text-[11px] font-medium text-ink">Unresolved conflict</p>
          <p className="truncate text-[10px] capitalize text-faint">{data.status}</p>
        </div>
      </div>

      <p className="mt-1.5 border-t border-line pt-1.5 text-[10px] text-muted">
        Suggested action: <span className="font-mono text-ink">{String(data.value)}</span>
      </p>

      <Handle type="source" position={Position.Right} className="!h-1.5 !w-1.5 !border-0 !bg-line-strong" />
    </div>
  );
}
