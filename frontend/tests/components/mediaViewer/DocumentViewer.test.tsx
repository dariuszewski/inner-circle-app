// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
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
  const pages = [1, 2].map((pageNumber) => ({
    pageNumber,
    getViewport: ({ scale }: { scale: number }) => ({
      width: 600 * scale,
      height: 800 * scale,
    }),
    render: vi.fn(() => ({
      promise: Promise.resolve(),
      cancel: vi.fn(),
    })),
  }));
  const document = {
    numPages: 2,
    getPage: vi.fn((number: number) => Promise.resolve(pages[number - 1])),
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
  Object.defineProperty(HTMLElement.prototype, "clientHeight", {
    configurable: true,
    get: () => 832,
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
  expect(screen.getByRole("img", { name: "PDF page 2" })).toBeTruthy();
  expect(screen.getByText(/1 \/ 2/)).toBeTruthy();
  const previousButton = screen.getByRole("button", {
    name: "Previous PDF page",
  }) as HTMLButtonElement;
  expect(previousButton.disabled).toBe(true);
});

test("supports two-finger zoom inside the PDF viewer", async () => {
  render(<DocumentViewer media={media} />);
  await screen.findByRole("img", { name: "PDF page 1" });

  const documentArea = screen.getByLabelText("PDF document");
  fireEvent.touchStart(documentArea, {
    touches: [
      { clientX: 100, clientY: 100 },
      { clientX: 200, clientY: 100 },
    ],
  });
  fireEvent.touchMove(documentArea, {
    touches: [
      { clientX: 50, clientY: 100 },
      { clientX: 250, clientY: 100 },
    ],
  });
  fireEvent.touchEnd(documentArea, { touches: [] });

  expect(screen.getByText(/200%/)).toBeTruthy();
});
