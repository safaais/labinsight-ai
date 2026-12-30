import type { ResultStatus } from "../services/types";

const STYLES: Record<ResultStatus, string> = {
  low: "bg-status-low/10 text-status-low border-status-low/30",
  normal: "bg-status-normal/10 text-status-normal border-status-normal/30",
  high: "bg-status-high/10 text-status-high border-status-high/30",
  unknown: "bg-status-unknown/10 text-status-unknown border-status-unknown/30",
};

const LABELS: Record<ResultStatus, string> = {
  low: "Low",
  normal: "Normal",
  high: "High",
  unknown: "No range",
};

export default function StatusBadge({ status }: { status: ResultStatus }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium tracking-wide ${STYLES[status]}`}
    >
      {LABELS[status]}
    </span>
  );
}
