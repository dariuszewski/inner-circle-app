// Selects jsdom because the page uses forms, browser storage, and portals.
// @vitest-environment jsdom

import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { getCurrentUser, login } from "@/api/auth";
import LoginPage from "@/pages/auth/LoginPage";
import { useAuth } from "@/providers/useAuth";
import type { UserResponsePrivate } from "@/types/userResponse";

// Replaces backend calls while keeping the LoginPage submission flow real.
vi.mock("@/api/auth", () => ({
  getCurrentUser: vi.fn(),
  login: vi.fn(),
}));

// Replaces the auth provider boundary so the test can observe loginUser calls.
vi.mock("@/providers/useAuth", () => ({
  useAuth: vi.fn(),
}));

// The decorative animation is unrelated to the login behavior under test.
vi.mock("@/components/shared/AnimatedLogo", () => ({
  default: () => <div>Inner Circle</div>,
}));

// Defines the backend user that a successful login should place in app state.
const currentUser: UserResponsePrivate = {
  id: 7,
  username: "test-user",
  email: "test@example.test",
  is_verified: true,
  user_role: "contributor",
  created_at: "2026-01-01T00:00:00Z",
  profile_image_url: null,
};

// Records the authentication-context action performed by the page.
const loginUser = vi.fn();

// Establishes logged-out state and clean browser storage before every case.
beforeEach(() => {
  localStorage.clear();

  vi.mocked(useAuth).mockReturnValue({
    user: null,
    accessToken: null,
    isLoading: false,
    loginUser,
    logoutUser: vi.fn(),
    updateAccessToken: vi.fn(),
    updateUser: vi.fn(),
  });
});

// Removes the rendered page and resets call history after every test.
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

// Renders the page with routing support and fills the visible form fields.
function submitLoginForm() {
  // Router links in the page require a routing context.
  render(
    <MemoryRouter>
      <LoginPage />
    </MemoryRouter>,
  );

  // Enters values using the labels a keyboard or screen-reader user sees.
  fireEvent.change(screen.getByRole("textbox", { name: "Username or Email" }), {
    target: { value: "test-user" },
  });
  fireEvent.change(screen.getByLabelText(/Password/), {
    target: { value: "secret-password" },
  });
  // Clicking the submit button invokes the page's form onSubmit handler.
  fireEvent.click(screen.getByRole("button", { name: "Login" }));
}

// Defines the complete successful login flow across form, API, and auth state.
test("logs in with the submitted credentials", async () => {
  // Configures the first API call to return two usable tokens.
  vi.mocked(login).mockResolvedValue({
    access_token: "access-token",
    refresh_token: "refresh-token",
    token_type: "bearer",
  });
  // Configures the second API call to return the authenticated user.
  vi.mocked(getCurrentUser).mockResolvedValue(currentUser);

  // Exercises the page exactly as a user submitting the form would.
  submitLoginForm();

  // Waits for both asynchronous API calls and the final auth-context update.
  await waitFor(() => {
    expect(loginUser).toHaveBeenCalledWith(currentUser, "access-token");
  });

  // Verifies the form's values were sent to the login endpoint helper.
  expect(login).toHaveBeenCalledWith({
    username: "test-user",
    password: "secret-password",
  });
  // Verifies persistence of the long-lived token.
  expect(localStorage.getItem("refresh_token")).toBe("refresh-token");
  // Verifies that user loading uses the short-lived token from login.
  expect(getCurrentUser).toHaveBeenCalledWith("access-token");
});

// Defines the page's visible recovery behavior for invalid credentials.
test("shows an error when login fails", async () => {
  // Suppresses and observes the expected error log from the page's catch block.
  const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
  // Makes the first API call reject, so later success steps must not run.
  vi.mocked(login).mockRejectedValue(new Error("Invalid credentials"));

  // Submits the form with the same valid shape, but a failing API response.
  submitLoginForm();

  // Waits for React to render the snackbar after the async rejection.
  expect(
    await screen.findByText(
      "Login failed. Please check your credentials and try again.",
    ),
  ).toBeTruthy();
  // Verifies that failed authentication stops the rest of the login sequence.
  expect(getCurrentUser).not.toHaveBeenCalled();
  expect(loginUser).not.toHaveBeenCalled();
  expect(localStorage.getItem("refresh_token")).toBeNull();

  // Restores console.error for any tests that run later in the suite.
  consoleError.mockRestore();
});
