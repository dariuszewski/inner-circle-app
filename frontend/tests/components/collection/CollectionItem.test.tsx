// Selects jsdom so this test has browser APIs such as document and HTMLElement.
// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import CollectionItem from "@/components/collection/CollectionItem";
import { useProtectedMediaState } from "@/hooks/useProtectedMedia";

// Replaces the media hook with a mock, avoiding authentication and network work.
vi.mock("@/hooks/useProtectedMedia", () => ({
  useProtectedMediaState: vi.fn(),
  discardProtectedMedia: vi.fn(),
}));

afterEach(cleanup);

// Verifies that an available image can be opened when the user clicks it.
test("renders a loaded image and handles clicks", () => {
  // Defines the hook result used by both calls inside CollectionItem.
  vi.mocked(useProtectedMediaState).mockReturnValue({
    url: "blob:protected-image",
    isLoading: false,
    hasError: false,
  });
  // Records whether and how often the click callback is invoked.
  const onClick = vi.fn();

  // Renders the component into jsdom as a user would see it.
  render(
    <CollectionItem
      src="/api/media/1"
      alt="Collection cover"
      onClick={onClick}
    />,
  );

  // Finds the visible image using its accessible alt text.
  const image = screen.getByRole("img", { name: "Collection cover" });
  // Verifies that the hook's protected blob URL reaches the rendered image.
  expect(image.getAttribute("src")).toBe("blob:protected-image");

  // Finds the surrounding button by its accessible action label.
  const openButton = screen.getByRole("button", {
    name: "Open Collection cover",
  });
  // Simulates the same click a user would perform.
  fireEvent.click(openButton);

  // Verifies that clicking the component calls the supplied handler once.
  expect(onClick).toHaveBeenCalledOnce();
  expect(screen.getByLabelText("Image media")).toBeTruthy();
});

test("renders a PDF thumbnail when one is available", () => {
  vi.mocked(useProtectedMediaState).mockReturnValue({
    url: "blob:protected-pdf-thumbnail",
    isLoading: false,
    hasError: false,
  });

  render(
    <CollectionItem
      src="/api/media/thumbnail/1/document.pdf"
      alt="PDF preview"
      mediaType="pdf"
    />,
  );

  const thumbnail = screen.getByRole("img", { name: "PDF preview" });
  expect(thumbnail.getAttribute("src")).toBe("blob:protected-pdf-thumbnail");
  expect(screen.getByLabelText("PDF media")).toBeTruthy();
});

test("shows the PDF icon when the thumbnail cannot be decoded", () => {
  vi.mocked(useProtectedMediaState).mockReturnValue({
    url: "blob:invalid-pdf-thumbnail",
    isLoading: false,
    hasError: false,
  });

  render(
    <CollectionItem
      src="/api/media/thumbnail/1/document.pdf"
      alt="PDF preview"
      mediaType="pdf"
    />,
  );

  fireEvent.error(screen.getByRole("img", { name: "PDF preview" }));

  expect(screen.getByRole("button", { name: "Open PDF preview" })).toBeTruthy();
  expect(screen.queryByRole("img", { name: "PDF preview" })).toBeNull();
  expect(screen.queryByLabelText("PDF media")).toBeNull();
});

test("renders a video thumbnail when one is available", () => {
  vi.mocked(useProtectedMediaState).mockReturnValue({
    url: "blob:protected-video-thumbnail",
    isLoading: false,
    hasError: false,
  });

  render(
    <CollectionItem
      src="/api/media/thumbnail/1/video.mp4"
      alt="Video preview"
      mediaType="video"
    />,
  );

  const thumbnail = screen.getByRole("img", { name: "Video preview" });
  expect(thumbnail.getAttribute("src")).toBe("blob:protected-video-thumbnail");
  expect(screen.getByLabelText("Video media")).toBeTruthy();
});

test("shows the video icon when the thumbnail cannot be decoded", () => {
  vi.mocked(useProtectedMediaState).mockReturnValue({
    url: "blob:invalid-video-thumbnail",
    isLoading: false,
    hasError: false,
  });

  render(
    <CollectionItem
      src="/api/media/thumbnail/1/video.mp4"
      alt="Video preview"
      mediaType="video"
    />,
  );

  fireEvent.error(screen.getByRole("img", { name: "Video preview" }));

  expect(
    screen.getByRole("button", { name: "Open Video preview" }),
  ).toBeTruthy();
  expect(screen.queryByRole("img", { name: "Video preview" })).toBeNull();
  expect(screen.queryByLabelText("Video media")).toBeNull();
});

test("shows the video placeholder when no thumbnail exists", () => {
  vi.mocked(useProtectedMediaState).mockReturnValue({
    url: null,
    isLoading: false,
    hasError: true,
  });

  render(
    <CollectionItem
      src="/api/media/thumbnail/1/video.mp4"
      alt="Video preview"
      mediaType="video"
    />,
  );

  expect(
    screen.getByRole("button", { name: "Open Video preview" }),
  ).toBeTruthy();
  expect(screen.queryByRole("progressbar")).toBeNull();
  expect(screen.queryByLabelText("Loading media")).toBeNull();
  expect(screen.queryByLabelText("Video media")).toBeNull();
});
