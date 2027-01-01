import api from "@/api/client";
import type { RootData, RootResponse } from "@/types/rootResponse";

const homeLoader = async (): Promise<RootData> => {
  try {
    const records = await api.get<RootResponse>("/api/health/ready");
    return { records, error: null };
  } catch (error) {
    console.error("Error fetching home data:", error);
    return {
      records: null,
      error:
        error instanceof Error ? error.message : "An unknown error occurred",
    };
  }
};

export default homeLoader;
