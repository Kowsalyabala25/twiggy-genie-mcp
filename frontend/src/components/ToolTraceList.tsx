import { useState } from "react";
import { CheckCircle2, ChevronDown, ChevronRight, Loader2, XCircle } from "lucide-react";
import type { ToolTraceItem } from "../types/api";

export function ToolTraceList({ traces }: { traces: ToolTraceItem[] }) {
  const [expandedIndex, setExpandedIndex] = useState<number | null>(null);

  if (traces.length === 0) return null;

  return (
    <div className="mb-2.5 space-y-1.5 rounded-xl border border-[#EFE3D5] bg-[#FFF9F3] p-2.5">
      <div className="px-1 text-[11px] font-semibold uppercase tracking-wide text-[#8C7A6B]">
        Tool Execution Trace
      </div>
      {traces.map((trace, idx) => {
        const isOpen = expandedIndex === idx;
        return (
          <div
            key={`${trace.tool_name}-${idx}`}
            className="rounded-lg border border-[#EFE3D5] bg-white px-2.5 py-2 text-xs"
          >
            <button
              type="button"
              onClick={() => setExpandedIndex(isOpen ? null : idx)}
              className="flex w-full items-center justify-between gap-2 text-left"
            >
              <div className="flex min-w-0 items-center gap-2">
                {trace.status === "running" ? (
                  <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-[#EA580C]" />
                ) : trace.status === "completed" ? (
                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                ) : (
                  <XCircle className="h-3.5 w-3.5 shrink-0 text-red-600" />
                )}
                <span className="truncate font-medium text-[#1E1B18]">
                  {trace.status === "running" ? trace.action_label : trace.result_label}
                </span>
              </div>
              <div className="flex shrink-0 items-center gap-1.5 text-[11px] text-[#8C7A6B]">
                {trace.status !== "running" && <span>{trace.duration_ms}ms</span>}
                {isOpen ? (
                  <ChevronDown className="h-3.5 w-3.5" />
                ) : (
                  <ChevronRight className="h-3.5 w-3.5" />
                )}
              </div>
            </button>

            {isOpen && (
              <div className="mt-2 space-y-1.5 border-t border-[#F4EAE0] pt-2 font-mono text-[11px] text-[#574C43]">
                <div>
                  <span className="font-semibold text-[#1E1B18]">Args:</span>{" "}
                  {JSON.stringify(trace.arguments)}
                </div>
                {trace.error && (
                  <div className="text-red-700">
                    <span className="font-semibold">Error:</span> {trace.error}
                  </div>
                )}
                {trace.result && (
                  <div className="max-h-32 overflow-auto rounded bg-[#FDF8F3] p-1.5 text-[10px]">
                    {JSON.stringify(trace.result, null, 2)}
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
