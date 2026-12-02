export function buildReportDateParams(dateFrom, dateTo) {
  if (dateFrom && dateTo && dateFrom > dateTo) {
    throw new Error("Start date must not be after end date.");
  }
  return {
    ...(dateFrom ? { date_from: dateFrom } : {}),
    ...(dateTo ? { date_to: dateTo } : {}),
  };
}

export function getReportsViewState({ loading, error, reports }) {
  if (loading) return "loading";
  if (error && !reports) return "error";
  if (!reports) return "empty";
  return "ready";
}

export function triggerCsvDownload(blob, filename) {
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
}
