import { Plus, SearchX, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Button } from "../components/common/Button";
import { ConfirmDialog } from "../components/common/ConfirmDialog";
import { EmptyState } from "../components/common/EmptyState";
import { LoadingState } from "../components/common/LoadingState";
import { PageHeader } from "../components/common/PageHeader";
import { Tabs } from "../components/common/Tabs";
import { useToast } from "../components/common/Toast";
import { PageContainer } from "../components/layout/PageContainer";
import { MemoryCard } from "../components/memories/MemoryCard";
import { MemoryDetailPanel } from "../components/memories/MemoryDetailPanel";
import { MemoryFilters } from "../components/memories/MemoryFilters";
import { MemoryForm } from "../components/memories/MemoryForm";
import { MemoryTable } from "../components/memories/MemoryTable";
import { RetrievedMemoryCard } from "../components/retrieval/RetrievedMemoryCard";
import { useDatabase } from "../hooks/useDatabase";
import { useMemories } from "../hooks/useMemories";
import { useSemanticSearch } from "../hooks/useSemanticSearch";
import type { Memory, MemoryInput, MemoryStatus } from "../types/memory";
import { classNames, pluralize } from "../utils/formatters";
import { relatedMemories, STATUS_META } from "../utils/memoryUtils";

type FormState = { mode: "create" } | { mode: "edit"; memory: Memory } | null;
type SearchMode = "exact" | "semantic";

const SUMMARY_STATUSES: MemoryStatus[] = ["current", "historical", "disputed", "archived"];

export function MemoriesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { db } = useDatabase();
  const { notify } = useToast();
  const {
    memories,
    allMemories,
    filters,
    updateFilter,
    resetFilters,
    statusCounts,
    sortKey,
    sortDirection,
    toggleSort,
    isLoading,
    isMutating,
    error,
    createMemory,
    updateMemory,
    deleteMemory,
  } = useMemories();

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [formState, setFormState] = useState<FormState>(null);
  const [deleteTarget, setDeleteTarget] = useState<Memory | null>(null);
  const [searchMode, setSearchMode] = useState<SearchMode>("exact");

  const queryParam = searchParams.get("q");
  const newParam = searchParams.get("new");
  const memoryParam = searchParams.get("memory");

  const semantic = useSemanticSearch({
    query: filters.query,
    category: filters.category,
    status: filters.status,
    enabled: searchMode === "semantic",
  });

  useEffect(() => {
    if (queryParam !== null) updateFilter("query", queryParam);
  }, [queryParam, updateFilter]);

  useEffect(() => {
    if (memoryParam) setSelectedId(memoryParam);
  }, [memoryParam]);

  useEffect(() => {
    if (newParam === "1") setFormState({ mode: "create" });
  }, [newParam]);

  const selectedMemory = selectedId
    ? (allMemories.find((memory) => memory.memory_id === selectedId) ?? null)
    : null;

  const related = useMemo(() => {
    if (!selectedMemory) return [];
    return relatedMemories(selectedMemory.memory_id, db.relations)
      .map((id) => allMemories.find((memory) => memory.memory_id === id))
      .filter((memory): memory is Memory => Boolean(memory));
  }, [selectedMemory, db.relations, allMemories]);

  const closeForm = () => {
    setFormState(null);
    if (newParam === "1") {
      const next = new URLSearchParams(searchParams);
      next.delete("new");
      setSearchParams(next, { replace: true });
    }
  };

  const handleSubmit = async (input: MemoryInput) => {
    if (formState?.mode === "edit") {
      await updateMemory(formState.memory.memory_id, input);
      notify({
        tone: "success",
        title: "Memory updated",
        description: `“${input.value}” was saved and a new audit entry was recorded.`,
      });
    } else {
      const created = await createMemory(input);
      setSelectedId(created.memory_id);
      notify({
        tone: "success",
        title: "Memory created",
        description: `“${input.value}” is now stored as a ${input.status} memory.`,
      });
    }
    closeForm();
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    const target = deleteTarget;
    await deleteMemory(target.memory_id);
    setDeleteTarget(null);
    if (selectedId === target.memory_id) setSelectedId(null);
    notify({
      tone: "success",
      title: "Memory archived",
      description: "The record is retained for audit and excluded from active retrieval.",
    });
  };

  return (
    <PageContainer>
      <PageHeader
        title="Memory Explorer"
        description="Browse, search and manage your stored knowledge."
        actions={
          <Button
            variant="primary"
            icon={<Plus className="h-4 w-4" />}
            onClick={() => setFormState({ mode: "create" })}
          >
            Add memory
          </Button>
        }
      />

      <div className="mt-4 space-y-3">
        <MemoryFilters filters={filters} onChange={updateFilter} onReset={resetFilters} />

        <div className="flex flex-wrap items-center justify-between gap-2">
          <Tabs
            variant="pill"
            ariaLabel="Search mode"
            value={searchMode}
            onChange={(value) => setSearchMode(value as SearchMode)}
            items={[
              { id: "exact", label: "Exact text" },
              { id: "semantic", label: "Semantic search" },
            ]}
          />
          <p className="inline-flex items-center gap-1.5 text-[10px] text-faint">
            <Sparkles className="h-3 w-3" aria-hidden="true" />
            {searchMode === "semantic"
              ? "Matches meaning, not just words, using local embeddings."
              : "Matches the literal words you type in stored fields."}
          </p>
        </div>

        {(error || semantic.error) && (
          <div className="rounded-card border border-danger/40 bg-danger-soft px-3 py-2 text-[12px] text-danger">
            {error || semantic.error}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-[12px] text-muted">
            {searchMode === "semantic" ? (
              <>
                Showing <span className="font-mono text-ink">{semantic.results.length}</span>{" "}
                semantically matched{" "}
                {pluralize(semantic.results.length, "memory", "memories")}
              </>
            ) : (
              <>
                Showing <span className="font-mono text-ink">{memories.length}</span> of{" "}
                <span className="font-mono text-ink">{allMemories.length}</span>{" "}
                {pluralize(allMemories.length, "memory", "memories")}
              </>
            )}
          </p>
          <div className="flex flex-wrap items-center gap-1.5">
            {SUMMARY_STATUSES.map((status) => {
              const active = filters.status === status;
              return (
                <button
                  key={status}
                  type="button"
                  onClick={() => updateFilter("status", active ? "all" : status)}
                  aria-pressed={active}
                  className={classNames(
                    "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] transition-colors",
                    active
                      ? "border-line-strong bg-raised text-ink"
                      : "border-line bg-card text-muted hover:text-ink",
                  )}
                >
                  <span className={classNames("h-1.5 w-1.5 rounded-full", STATUS_META[status].dot)} aria-hidden="true" />
                  {STATUS_META[status].label}
                  <span className="font-mono text-faint">{statusCounts[status]}</span>
                </button>
              );
            })}
          </div>
        </div>

        {searchMode === "semantic" ? (
          semantic.isSearching ? (
            <LoadingState variant="rows" rows={4} />
          ) : !filters.query.trim() ? (
            <EmptyState
              icon={Sparkles}
              title="Search by meaning"
              description="Type a question or a description. Semantic search finds memories with different wording that mean the same thing."
            />
          ) : semantic.results.length === 0 ? (
            <EmptyState
              icon={SearchX}
              title="No semantically related memories"
              description="Nothing passed the relevance threshold. Try different wording, widen the category or status filter, or switch to exact search."
            />
          ) : (
            <div className="grid gap-2 lg:grid-cols-2">
              {semantic.results.map((result) => (
                <RetrievedMemoryCard key={result.memory_id} result={result} />
              ))}
            </div>
          )
        ) : isLoading ? (
          <LoadingState variant="rows" rows={8} />
        ) : memories.length === 0 ? (
          <EmptyState
            icon={SearchX}
            title="No memories match these filters"
            description="Try a different search term, widen the date range or reset the filters."
            action={
              <Button variant="secondary" size="sm" onClick={resetFilters}>
                Reset filters
              </Button>
            }
          />
        ) : (
          <>
            <MemoryTable
              memories={memories}
              selectedId={selectedId}
              onSelect={(memory) => setSelectedId(memory.memory_id)}
              onEdit={(memory) => setFormState({ mode: "edit", memory })}
              onDelete={setDeleteTarget}
              sortKey={sortKey}
              sortDirection={sortDirection}
              onSort={toggleSort}
            />

            <div className="space-y-2 md:hidden">
              {memories.map((memory) => (
                <MemoryCard
                  key={memory.memory_id}
                  memory={memory}
                  onSelect={(item) => setSelectedId(item.memory_id)}
                />
              ))}
            </div>
          </>
        )}
      </div>

      {selectedMemory && (
        <MemoryDetailPanel
          memory={selectedMemory}
          related={related}
          onClose={() => setSelectedId(null)}
          onEdit={(memory) => setFormState({ mode: "edit", memory })}
          onDelete={setDeleteTarget}
          onSelectRelated={(memory) => setSelectedId(memory.memory_id)}
        />
      )}

      {formState && (
        <MemoryForm
          key={formState.mode === "edit" ? formState.memory.memory_id : "new"}
          open
          memory={formState.mode === "edit" ? formState.memory : null}
          onClose={closeForm}
          onSubmit={handleSubmit}
        />
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Archive this memory?"
        description={
          deleteTarget
            ? `“${deleteTarget.value}” will be archived and excluded from active retrieval. Its history and relationships are kept for audit, so the change is reversible in the database.`
            : ""
        }
        confirmLabel="Archive memory"
        isLoading={isMutating}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </PageContainer>
  );
}
