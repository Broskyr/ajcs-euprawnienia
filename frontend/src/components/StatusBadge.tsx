import React from 'react';

const STATUS_STYLES: Record<string, string> = {
  // Wnioski / Pozycje
  DRAFT: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
  PENDING_APPROVAL: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300',
  RETURNED: 'bg-orange-100 text-orange-800 dark:bg-orange-900/40 dark:text-orange-300',
  REJECTED: 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300',
  APPROVED: 'bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-300',
  PARTIALLY_APPROVED: 'bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-300',
  PENDING_FULFILLMENT: 'bg-indigo-100 text-indigo-800 dark:bg-indigo-900/40 dark:text-indigo-300',
  IN_PROGRESS: 'bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-300',
  IN_FULFILLMENT: 'bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-300',
  FULFILLMENT_ISSUE: 'bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300',
  PARTIALLY_FULFILLED: 'bg-teal-100 text-teal-800 dark:bg-teal-900/40 dark:text-teal-300',
  PARTIALLY_COMPLETED: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300',
  FULFILLED: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300',
  COMPLETED: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300',
  CANCELLED: 'bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400',
  // Ewidencja
  ACTIVE: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300',
  EXPIRING: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300',
  EXPIRED_NOT_REVOKED: 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300',
  TO_VERIFY: 'bg-orange-100 text-orange-800 dark:bg-orange-900/40 dark:text-orange-300',
  PENDING_REVOCATION: 'bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300',
  REVOKED: 'bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400',
  // Audyt
  SUCCESS: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300',
  FAILURE: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300',
  DENIED: 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300',
  // Krytyczność
  LOW: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
  MEDIUM: 'bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-300',
  HIGH: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300',
  CRITICAL: 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300',
};

export const StatusBadge: React.FC<{ status: string; label?: string }> = ({ status, label }) => {
  const cls = STATUS_STYLES[status] || 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300';
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium whitespace-nowrap ${cls}`}>
      {label || status}
    </span>
  );
};
