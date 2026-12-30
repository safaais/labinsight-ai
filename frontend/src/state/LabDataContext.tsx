import React, { createContext, useCallback, useContext, useState } from "react";
import { api } from "../services/api";
import type {
  DashboardSummary,
  LabResultRecord,
  UploadResponse,
} from "../services/types";

interface LabDataContextValue {
  records: LabResultRecord[];
  summary: DashboardSummary | null;
  loading: boolean;
  error: string | null;
  selectedTest: string | null;
  setSelectedTest: (test: string | null) => void;
  refresh: () => Promise<void>;

  /**
   * Upload a lab report file (CSV / Excel / PDF).
   * patientId and reportDate are optional - the backend uses them when the
   * file itself doesn't contain that information, which is common for PDFs.
   */
  uploadFile: (
    file: File,
    patientId?: string,
    reportDate?: string
  ) => Promise<UploadResponse>;

  /**
   * Fetch a lab report from a public URL. The backend auto-detects the
   * content type and refuses private/internal hosts.
   */
  uploadFromUrl: (url: string, patientId?: string) => Promise<UploadResponse>;

  clearAll: () => Promise<void>;
}

const LabDataContext = createContext<LabDataContextValue | undefined>(undefined);

export function LabDataProvider({ children }: { children: React.ReactNode }) {
  const [records, setRecords] = useState<LabResultRecord[]>([]);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedTest, setSelectedTest] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [recs, sum] = await Promise.all([api.listResults(), api.dashboardSummary()]);
      setRecords(recs);
      setSummary(sum);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Failed to load lab results. Is the backend running?"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  const uploadFile = useCallback(
    async (file: File, patientId: string = "ME", reportDate?: string) => {
      setLoading(true);
      setError(null);
      try {
        const result = await api.uploadFile(file, patientId, reportDate);
        await refresh();
        return result;
      } catch (e) {
        const msg = e instanceof Error ? e.message : "Upload failed.";
        setError(msg);
        throw e;
      } finally {
        setLoading(false);
      }
    },
    [refresh]
  );

  const uploadFromUrl = useCallback(
    async (url: string, patientId: string = "ME") => {
      setLoading(true);
      setError(null);
      try {
        const result = await api.uploadFromUrl(url, patientId);
        await refresh();
        return result;
      } catch (e) {
        const msg = e instanceof Error ? e.message : "Failed to fetch URL.";
        setError(msg);
        throw e;
      } finally {
        setLoading(false);
      }
    },
    [refresh]
  );

  const clearAll = useCallback(async () => {
    await api.clearResults();
    await refresh();
  }, [refresh]);

  return (
    <LabDataContext.Provider
      value={{
        records,
        summary,
        loading,
        error,
        selectedTest,
        setSelectedTest,
        refresh,
        uploadFile,
        uploadFromUrl,
        clearAll,
      }}
    >
      {children}
    </LabDataContext.Provider>
  );
}

export function useLabData(): LabDataContextValue {
  const ctx = useContext(LabDataContext);
  if (!ctx) throw new Error("useLabData must be used within a LabDataProvider");
  return ctx;
}