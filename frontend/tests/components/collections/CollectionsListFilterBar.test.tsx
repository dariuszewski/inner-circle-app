// Selects jsdom because MUI components render browser elements.
// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import CollectionListFilterBar from "@/components/collections/CollectionListFilterBar";
import {
  type CollectionFilters,
  defaultCollectionFilters,
} from "@/types/collectionFilters";

// Defines non-default filter values used across the behavior tests.
const activeFilters: CollectionFilters = {
  sort: "last_activity",
  order: "asc",
  from: "2026-01-01",
  to: "2026-12-31",
  search: "family",
  memberIds: [3],
};

// Defines the common props while allowing each test to supply its callbacks.
function renderFilterBar({
  onChange = vi.fn(),
  onHide = vi.fn(),
}: {
  onChange?: (value: CollectionFilters) => void;
  onHide?: () => void;
} = {}) {
  render(
    <CollectionListFilterBar
      open
      value={activeFilters}
      onChange={onChange}
      onHide={onHide}
      members={[]}
      membersLoading={false}
    />,
  );

  return { onChange, onHide };
}

// Removes MUI components so one test cannot affect another.
afterEach(cleanup);

test("updates the search filter while preserving the other filters", () => {
  // Records the filter value requested by the component.
  const onChange = vi.fn();
  renderFilterBar({ onChange });

  // Finds the input through the label users see.
  const searchInput = screen.getByRole("textbox", { name: "Search" });

  // Simulates entering a new search term.
  fireEvent.change(searchInput, { target: { value: "summer trip" } });

  // Verifies that only the search field changed.
  expect(onChange).toHaveBeenCalledWith({
    ...activeFilters,
    search: "summer trip",
  });
});

test("resets all collection filters", () => {
  // Records the value passed back when Reset is clicked.
  const onChange = vi.fn();
  renderFilterBar({ onChange });

  // Simulates clicking the visible Reset action.
  fireEvent.click(screen.getByRole("button", { name: "Reset" }));

  // Verifies that the complete default filter state is returned.
  expect(onChange).toHaveBeenCalledWith(defaultCollectionFilters);
});

test("hides the filter bar", () => {
  // Records whether the parent receives the Hide action.
  const onHide = vi.fn();
  renderFilterBar({ onHide });

  // Simulates clicking the visible Hide action.
  fireEvent.click(screen.getByRole("button", { name: "Hide" }));

  // Verifies that the component delegates visibility control to its parent.
  expect(onHide).toHaveBeenCalledOnce();
});
