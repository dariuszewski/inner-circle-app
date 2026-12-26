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
});
