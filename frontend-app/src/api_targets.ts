// /api/targets — list all topics with trial counts
// Also provides a search endpoint that returns landscape + summary for a target

export async function fetchTargets(): Promise<{ topic: string; trial_count: number }[]> {
  const r = await fetch('/api/targets')
  return r.json()
}
