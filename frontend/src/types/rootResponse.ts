export type RootResponse = {
  detail: string;
  checks: Record<string, "ok" | "unavailable">;
};

export type RootData = {
  records: RootResponse | null;
  error: string | null;
};
