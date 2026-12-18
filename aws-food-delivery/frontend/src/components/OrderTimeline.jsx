const STEPS = [
  { key: "PLACED", label: "Placed" },
  { key: "CONFIRMED", label: "Confirmed" },
  { key: "PREPARING", label: "Preparing" },
  { key: "READY_FOR_PICKUP", label: "Ready" },
  { key: "PICKED_UP", label: "Picked Up" },
  { key: "OUT_FOR_DELIVERY", label: "On the Way" },
  { key: "DELIVERED", label: "Delivered" },
];

export default function OrderTimeline({ status }) {
  if (status === "CANCELLED") {
    return (
      <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
        This order was cancelled.
      </div>
    );
  }

  const activeIdx = STEPS.findIndex((step) => step.key === status);

  return (
    <div className="mt-3">
      <div className="grid grid-cols-7 gap-1">
        {STEPS.map((step, idx) => {
          const completed = activeIdx >= idx;
          return (
            <div key={step.key} className="flex flex-col items-center">
              <div
                className={`h-1.5 w-full rounded-full transition-colors ${
                  completed ? "bg-brand-500" : "bg-slate-200"
                }`}
              />
              <span
                className={`mt-1.5 text-center text-[10px] font-medium leading-tight ${
                  completed ? "text-slate-800" : "text-slate-400"
                }`}
              >
                {step.label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
