// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import MediaGalleryHeader from "@/components/mediaViewer/MediaGalleryHeader";

afterEach(cleanup);

test("shows download without exposing permission-gated actions", () => {
  render(
    <MediaGalleryHeader
      currentIndex={0}
      total={1}
      canDelete={false}
      canSetCover={false}
      isCurrentCover={false}
      onDownload={vi.fn()}
      onDelete={vi.fn()}
      onSetCover={vi.fn()}
      onClose={vi.fn()}
    />,
  );

  fireEvent.click(screen.getByRole("button", { name: "Media actions" }));

  expect(screen.getByRole("menuitem", { name: "Download" })).toBeTruthy();
  expect(screen.queryByRole("menuitem", { name: "Delete" })).toBeNull();
  expect(
    screen.queryByRole("menuitem", { name: "Set as cover image" }),
  ).toBeNull();
});

test("keeps cover and delete actions available when permitted", () => {
  render(
    <MediaGalleryHeader
      currentIndex={0}
      total={1}
      canDelete
      canSetCover
      isCurrentCover={false}
      onDownload={vi.fn()}
      onDelete={vi.fn()}
      onSetCover={vi.fn()}
      onClose={vi.fn()}
    />,
  );

  fireEvent.click(screen.getByRole("button", { name: "Media actions" }));

  expect(screen.getByRole("menuitem", { name: "Download" })).toBeTruthy();
  expect(
    screen.getByRole("menuitem", { name: "Set as cover image" }),
  ).toBeTruthy();
  expect(screen.getByRole("menuitem", { name: "Delete" })).toBeTruthy();
});
