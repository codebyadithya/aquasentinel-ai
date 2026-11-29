export function formatDate(value: string | null | undefined) {
  if (!value) return "Never connected";
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export function formatAge(seconds: number | null) {
  if (seconds === null) return "No contact recorded";
  if (seconds < 60) return `${Math.max(0, Math.round(seconds))} sec ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  return `${Math.floor(seconds / 3600)} hr ago`;
}
