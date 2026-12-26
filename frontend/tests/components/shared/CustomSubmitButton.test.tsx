// Selects jsdom so this test has browser APIs such as document and HTMLElement.
// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import innerCircleLogo from "@/assets/logo.svg";
import CustomSubmitButton from "@/components/shared/CustomSubmitButton";

// Removes the rendered component so each test starts with an empty document.
afterEach(cleanup);

test("renders the button and handles clicks", () => {
  const onClick = vi.fn();

  render(
    <CustomSubmitButton isLoading={false} onClick={onClick}>
      Submit
    </CustomSubmitButton>,
  );

  const button = screen.getByRole("button", { name: "Submit" });
  fireEvent.click(button);

  expect(onClick).toHaveBeenCalledOnce();
});

test("renders the loading state correctly", () => {
  const onClick = vi.fn();

  render(
    <CustomSubmitButton isLoading={true} onClick={onClick}>
      Submit
    </CustomSubmitButton>,
  );

  // The loading image has empty alt text, so the button has no accessible
  // "Submit" name. There is only one button in this rendered component.
  const button = screen.getByRole("button") as HTMLButtonElement;

  // Native DOM behavior: a loading submit button must be disabled.
  expect(button.disabled).toBe(true);

  // The specific loading component is the image inside the button.
  const loadingImage = button.querySelector("img");
  expect(loadingImage?.getAttribute("src")).toBe(innerCircleLogo);

  // The ordinary button label is replaced while loading.
  expect(screen.queryByText("Submit")).toBeNull();

  // A disabled button must not execute its click action.
  fireEvent.click(button);
  expect(onClick).not.toHaveBeenCalled();
});
