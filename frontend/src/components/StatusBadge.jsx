import { STATUS_LABELS, statusTone } from "../utils/format";

export default function StatusBadge({ status }) {
  return <span className={`badge ${statusTone(status)}`}>{STATUS_LABELS[status] || status}</span>;
}
