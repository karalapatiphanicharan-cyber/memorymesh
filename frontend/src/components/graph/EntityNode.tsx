import { Handle, Position, type NodeProps } from "@xyflow/react";
import { Boxes } from "lucide-react";
import type { GraphFlowNode } from "../../types/api";
import { classNames } from "../../utils/formatters";

export function EntityNode({ data, selected }: NodeProps<GraphFlowNode>) {
  return (
    <div
      className={classNames(
        "w-[168px] rounded-card border bg-sidebar px-3 py-2.5 transition-colors",
        selected ? "border-accent" : "border-line-strong",
      )}
    >
      <div className="flex items-center gap-2">
        <span className="flex h-6 w-6 items-center justify-center rounded bg-surface text-muted">
          <Boxes className="h-3.5 w-3.5" aria-hidden="true" />
        </span>
        <div className="min-w-0">
          <p className="truncate text-[12px] font-medium text-ink">{data.label}</p>
          <p className="truncate text-[10px] text-faint">Entity</p>
        </div>
      </div>
      <p className="mt-1.5 border-t border-line pt-1.5 text-[10px] text-faint">{data.value}</p>
      <Handle type="source" position={Position.Right} className="!h-1.5 !w-1.5 !border-0 !bg-line-strong" />
    </div>
  );
}
