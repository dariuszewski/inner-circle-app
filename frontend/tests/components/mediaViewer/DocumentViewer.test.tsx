// @vitest-environment jsdom

import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import DocumentViewer from "@/components/mediaViewer/DocumentViewer";
import type { MediaRetrieve } from "@/types/collectionResponse";

const mocks = vi.hoisted(() => ({
  getDocument: vi.fn(),
  useProtectedMediaState: vi.fn(),
}));

vi.mock("@/hooks/useProtectedMedia", () => ({
  useProtectedMediaState: mocks.useProtectedMediaState,
}));

vi.mock("pdfjs-dist/build/pdf.worker.min.mjs?url", () => ({
  default: "/pdf.worker.min.mjs",
}));

vi.mock("pdfjs-dist", () => ({
  getDocument: mocks.getDocument,
  GlobalWorkerOptions: { workerSrc: "" },
}));

const media: MediaRetrieve = {
  id: 8,
  file_path: "document.pdf",
  media_type: "pdf",
  collection_id: 1,
  uploaded_at: "2026-01-01T12:00:00Z",
  uploaded_by: null,
  media_url: "/api/media/8",
  thumbnail_url: "",
};

beforeEach(() => {
  const page = {
    pageNumber: 1,
    getViewport: ({ scale }: { scale: number }) => ({
      width: 600 * scale,
      height: 800 * scale,
    }),
    render: vi.fn(() => ({
      promise: Promise.resolve(),
      cancel: vi.fn(),
    })),
  };
  const document = {
    numPages: 2,
    getPage: vi.fn(() => Promise.resolve(page)),
    destroy: vi.fn(() => Promise.resolve()),
  };

  mocks.useProtectedMediaState.mockReturnValue({
    url: "blob:protected-pdf",
    isLoading: false,
    hasError: false,
  });
  mocks.getDocument.mockReturnValue({
    promise: Promise.resolve(document),
    destroy: vi.fn(() => Promise.resolve()),
  });

  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  Object.defineProperty(HTMLElement.prototype, "clientWidth", {
    configurable: true,
    get: () => 632,
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

test("renders PDFs with PDF.js instead of a native iframe", async () => {
  const { container } = render(<DocumentViewer media={media} />);

  expect(mocks.getDocument).toHaveBeenCalledWith({
    url: "blob:protected-pdf",
    useWasm: false,
  });
  expect(container.querySelector("iframe")).toBeNull();
  expect(await screen.findByRole("img", { name: "PDF page 1" })).toBeTruthy();
  expect(screen.getByText("1 / 2")).toBeTruthy();

  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Previous PDF page" })).toBe(
      screen.getByRole("button", { name: "Previous PDF page" }),
    ),
  );
});
