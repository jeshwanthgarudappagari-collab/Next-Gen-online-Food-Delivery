const STATUS_STYLES = {
  PLACED: "bg-amber-100 text-amber-800 border-amber-200",
  CONFIRMED: "bg-sky-100 text-sky-800 border-sky-200",
  PREPARING: "bg-indigo-100 text-indigo-800 border-indigo-200",
  READY_FOR_PICKUP: "bg-violet-100 text-violet-800 border-violet-200",
  PICKED_UP: "bg-cyan-100 text-cyan-800 border-cyan-200",
  OUT_FOR_DELIVERY: "bg-orange-100 text-orange-800 border-orange-200",
  DELIVERED: "bg-emerald-100 text-emerald-800 border-emerald-200",
  CANCELLED: "bg-rose-100 text-rose-800 border-rose-200",
};

export default function StatusBadge({ status }) {
  const style =
    STATUS_STYLES[status] || "bg-slate-100 text-slate-700 border-slate-200";
  const label = (status || "UNKNOWN").replace(/_/g, " ");

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-wide ${style}`}
    >
      {label}
    </span>
  );
}
