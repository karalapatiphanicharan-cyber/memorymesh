import { RotateCcw } from "lucide-react";
import type { MemoryFilters as MemoryFiltersValue } from "../../types/memory";
import { MEMORY_CATEGORIES, MEMORY_SOURCES, MEMORY_STATUSES } from "../../types/memory";
import { countActiveFilters } from "../../utils/searchUtils";
import { Button } from "../common/Button";
import { SearchInput } from "../common/SearchInput";
import { Select } from "../common/Select";

interface MemoryFiltersProps {
  filters: MemoryFiltersValue;
  onChange: <K extends keyof MemoryFiltersValue>(key: K, value: MemoryFiltersValue[K]) => void;
  onReset: () => void;
}

const CATEGORY_OPTIONS = [
  { value: "all", label: "All categories" },
  ...MEMORY_CATEGORIES.map((category) => ({ value: category, label: category })),
];

const STATUS_OPTIONS = [
  { value: "all", label: "All statuses" },
  ...MEMORY_STATUSES.map((status) => ({
    value: status,
    label: status.charAt(0).toUpperCase() + status.slice(1),
  })),
];

const SOURCE_OPTIONS = [
  { value: "all", label: "All sources" },
  ...MEMORY_SOURCES.map((source) => ({ value: source, label: source })),
];

const DATE_INPUT_CLASS =
  "h-9 w-full rounded-md border border-line bg-surface px-2.5 text-[12px] text-ink transition-colors hover:border-line-strong focus:border-line-strong focus:outline-none focus:ring-1 focus:ring-accent";

export function MemoryFilters({ filters, onChange, onReset }: MemoryFiltersProps) {
  const activeCount = countActiveFilters(filters);

  return (
    <div className="surface p-3">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
        <div className="flex-1">
          <SearchInput
            value={filters.query}
            onChange={(value) => onChange("query", value)}
            placeholder="Search title, subject, attribute or value…"
            label="Search memories"
          />
        </div>

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:flex lg:items-end">
          <Select
            label="Category"
            hideLabel
            size="sm"
            className="min-w-[132px]"
            value={filters.category}
            onChange={(value) => onChange("category", value as MemoryFiltersValue["category"])}
            options={CATEGORY_OPTIONS}
          />
          <Select
            label="Status"
            hideLabel
            size="sm"
            className="min-w-[124px]"
            value={filters.status}
            onChange={(value) => onChange("status", value as MemoryFiltersValue["status"])}
            options={STATUS_OPTIONS}
          />
          <Select
            label="Source"
            hideLabel
            size="sm"
            className="min-w-[136px]"
            value={filters.source}
            onChange={(value) => onChange("source", value)}
            options={SOURCE_OPTIONS}
          />
          <div className="col-span-2 flex items-center gap-2 sm:col-span-1">
            <label className="sr-only" htmlFor="filter-date-from">
              Updated after
            </label>
            <input
              id="filter-date-from"
              type="date"
              value={filters.dateFrom}
              max={filters.dateTo || undefined}
              onChange={(event) => onChange("dateFrom", event.target.value)}
              className={DATE_INPUT_CLASS}
              title="Updated after"
            />
            <span className="text-[11px] text-faint">→</span>
            <label className="sr-only" htmlFor="filter-date-to">
              Updated before
            </label>
            <input
              id="filter-date-to"
              type="date"
              value={filters.dateTo}
              min={filters.dateFrom || undefined}
              onChange={(event) => onChange("dateTo", event.target.value)}
              className={DATE_INPUT_CLASS}
              title="Updated before"
            />
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={onReset}
            disabled={activeCount === 0}
            icon={<RotateCcw className="h-3.5 w-3.5" />}
          >
            Reset{activeCount > 0 ? ` (${activeCount})` : ""}
          </Button>
        </div>
      </div>
    </div>
  );
}
