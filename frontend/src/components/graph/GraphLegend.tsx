import { RELATION_STYLE } from "../../utils/graphUtils";
import type { RelationType } from "../../types/relation";

const NODE_LEGEND = [
  { label: "Entity", className: "border-line-strong bg-sidebar" },
  { label: "Current", className: "border-line-strong bg-card" },
  { label: "Historical", className: "border-line bg-card opacity-60" },
  { label: "Conflict", className: "border-dashed border-[#F59E0B]/60 bg-card" },
];

const RELATIONS: RelationType[] = ["SUPERSEDES", "CONTRADICTS", "UPDATES", "DERIVED_FROM", "RELATED_TO"];

export function GraphLegend() {
  return (
    <div className="pointer-events-none absolute bottom-3 left-3 z-10 hidden max-w-[300px] rounded-md border border-line bg-card p-3 shadow-card sm:block">
      <p className="text-[10px] font-medium uppercase tracking-[0.1em] text-faint">Legend</p>

      <div className="mt-2 flex flex-wrap gap-2">
        {NODE_LEGEND.map((item) => (
          <span key={item.label} className="inline-flex items-center gap-1.5 text-[10px] text-muted">
            <span className={`h-3 w-4 rounded-sm border ${item.className}`} aria-hidden="true" />
            {item.label}
          </span>
        ))}
      </div>

      <div className="mt-2.5 space-y-1 border-t border-line pt-2">
        {RELATIONS.map((relation) => {
          const style = RELATION_STYLE[relation];
          return (
            <span key={relation} className="flex items-center gap-2 text-[10px] text-muted">
              <span
                className="h-px w-5 shrink-0"
                style={{
                  backgroundColor: style.color,
                  backgroundImage: style.dashed
                    ? `repeating-linear-gradient(90deg, ${style.color} 0 3px, transparent 3px 6px)`
                    : undefined,
                  opacity: style.dashed ? 0 : 1,
                }}
                aria-hidden="true"
              />
              {style.label}
            </span>
          );
        })}
      </div>
    </div>
  );
}
