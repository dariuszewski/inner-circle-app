// Selects jsdom so mouse and touch events can run against rendered elements.
// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import MediaGalleryNavigation from "@/components/mediaViewer/MediaGalleryNavigation";
import type { MediaRetrieve } from "@/types/collectionResponse";

// Replaces the media viewer so this suite only tests navigation controls.
vi.mock("@/components/mediaViewer/GalleryMedia", () => ({
  default: ({ media }: { media: MediaRetrieve }) => (
    <div data-testid="gallery-media">{media.id}</div>
  ),
}));

// Defines three valid media records for first, middle, and last positions.
const media: MediaRetrieve[] = [1, 2, 3].map((id) => ({
  id,
  file_path: `media-${id}.jpg`,
  media_type: "image",
  collection_id: 1,
  uploaded_at: "2026-01-01T12:00:00Z",
  uploaded_by: null,
  media_url: `/api/media/${id}`,
  thumbnail_url: `/api/media/${id}/thumbnail`,
}));

// Removes each rendered gallery before the next test starts.
afterEach(cleanup);

test("disables previous and navigates forward from the first item", () => {
  // Records the index requested by the navigation component.
  const onNavigate = vi.fn();

  render(
    <MediaGalleryNavigation
      media={media}
      activeIndex={0}
      onNavigate={onNavigate}
    />,
  );

  // Verifies that the first item cannot navigate before the start.
  const previousButton = screen.getByRole("button", {
    name: "Previous media",
  }) as HTMLButtonElement;
  expect(previousButton.disabled).toBe(true);

  // Simulates the user requesting the next item.
  fireEvent.click(screen.getByRole("button", { name: "Next media" }));

  // Verifies that the requested position is the second item.
  expect(onNavigate).toHaveBeenCalledWith(1);
});

test("disables next at the last item and navigates backward", () => {
  const onNavigate = vi.fn();

  render(
    <MediaGalleryNavigation
      media={media}
      activeIndex={2}
      onNavigate={onNavigate}
    />,
  );

  // Verifies that the final item cannot navigate beyond the end.
  const nextButton = screen.getByRole("button", {
    name: "Next media",
  }) as HTMLButtonElement;
  expect(nextButton.disabled).toBe(true);

  // Simulates the user requesting the preceding item.
  fireEvent.click(screen.getByRole("button", { name: "Previous media" }));

  // Verifies that the requested position is the second item.
  expect(onNavigate).toHaveBeenCalledWith(1);
});

test("navigates forward after a horizontal swipe", () => {
  const onNavigate = vi.fn();

  render(
    <MediaGalleryNavigation
      media={media}
      activeIndex={1}
      onNavigate={onNavigate}
    />,
  );

  // Locates the active media wrapper that owns the touch handlers.
  const galleryArea = screen.getByTestId("gallery-media").parentElement;
  expect(galleryArea).not.toBeNull();

  // Simulates touching the screen and swiping left by more than 48 pixels.
  fireEvent.touchStart(galleryArea!, {
    touches: [{ clientX: 200, clientY: 100 }],
  });
  fireEvent.touchEnd(galleryArea!, {
    changedTouches: [{ clientX: 100, clientY: 105 }],
  });

  // Verifies that a left swipe selects the next item.
  expect(onNavigate).toHaveBeenCalledWith(2);
});
