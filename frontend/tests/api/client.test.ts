import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

import api, { ApiError } from "@/api/client";

// A controllable replacement for fetch; each test decides what fetch returns.
const fetchMock = vi.fn<typeof fetch>();

// Runs before every test and supplies the browser globals used by the client.
beforeEach(() => {
  // The client resolves relative API URLs against window.location.origin.
  vi.stubGlobal("window", { location: { origin: "https://example.test" } });
  // Makes the client call fetchMock instead of making real network requests.
  vi.stubGlobal("fetch", fetchMock);
});

// Runs after every test so changes and recorded calls cannot leak into the next test.
afterEach(() => {
  // Restores the real global window and fetch values.
  vi.unstubAllGlobals();
  // Removes call history and configured responses from fetchMock.
  vi.clearAllMocks();
});

// Defines a group of tests for the shared API client.
describe("api client", () => {
  // Defines a test for URL-building behavior.
  test("builds query parameters and omits nullish values", async () => {
    // Defines the fake successful response returned by fetch.
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ items: [] }), { status: 200 }),
    );

    // Calls the client with scalar, array, undefined, and null parameters.
    await api.get("/api/items", {
      params: {
        page: 2,
        active: true,
        authors: [1, 3],
        search: undefined,
        category: null,
      },
    });

    // Reads the URL passed to fetch and turns it into a URL object for inspection.
    const requestedUrl = new URL(fetchMock.mock.calls[0][0].toString());

    // Verifies that the relative endpoint was resolved against the mocked origin.
    expect(requestedUrl.origin + requestedUrl.pathname).toBe(
      "https://example.test/api/items",
    );
    // Verifies that numeric and boolean values become query-string text.
    expect(requestedUrl.searchParams.get("page")).toBe("2");
    expect(requestedUrl.searchParams.get("active")).toBe("true");
    // Verifies that arrays become repeated query-string keys.
    expect(requestedUrl.searchParams.getAll("authors")).toEqual(["1", "3"]);
    // Verifies that undefined and null values are not added to the URL.
    expect(requestedUrl.searchParams.has("search")).toBe(false);
    expect(requestedUrl.searchParams.has("category")).toBe(false);
  });

  // Defines a test for request-body and header construction.
  test("sends JSON bodies and request headers", async () => {
    // Defines the fake response representing a newly created item.
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ id: 7 }), { status: 201 }),
    );

    // Calls POST and stores the JSON parsed by the client.
    const result = await api.post<{ id: number }>("/api/items", {
      body: { name: "Test item" },
      token: "access-token",
      headers: { "X-Request-Id": "request-1" },
    });

    // Verifies that the response JSON was parsed and returned.
    expect(result).toEqual({ id: 7 });
    // Verifies the method, serialized body, and combined headers sent to fetch.
    expect(fetchMock).toHaveBeenCalledWith(
      "https://example.test/api/items",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ name: "Test item" }),
        headers: {
          Accept: "application/json",
          Authorization: "Bearer access-token",
          "Content-Type": "application/json",
          "X-Request-Id": "request-1",
        },
      }),
    );
  });

  // Defines a test for successful responses that intentionally have no body.
  test("returns undefined for an empty response", async () => {
    // Defines a 204 No Content response.
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));

    // Verifies that DELETE resolves without trying to parse an empty body.
    await expect(api.delete<void>("/api/items/7")).resolves.toBeUndefined();
  });

  // Defines a test for FastAPI string-style error messages.
  test("throws an ApiError containing a FastAPI detail message", async () => {
    // Defines a failed response whose body contains the FastAPI detail field.
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ detail: "Item was not found" }), {
        status: 404,
        statusText: "Not Found",
      }),
    );

    // Verifies that the client rejects with the expected message and status.
    await expect(api.get("/api/items/7")).rejects.toMatchObject({
      name: "ApiError",
      status: 404,
      message: "Item was not found",
    } satisfies Partial<ApiError>);
  });

  // Defines a test for FastAPI's validation-error list format.
  test("uses the first FastAPI validation error", async () => {
    // Defines a 422 response with a list of validation error objects.
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ detail: [{ msg: "Field required" }] }), {
        status: 422,
        statusText: "Unprocessable Content",
      }),
    );

    // Verifies that the client extracts the message from the first error.
    await expect(api.post("/api/items")).rejects.toMatchObject({
      status: 422,
      message: "Field required",
    });
  });

  // Defines a test for failures where no HTTP response is received.
  test("reports network failures with their cause", async () => {
    // Defines the TypeError that the browser uses for a failed network request.
    const networkError = new TypeError("Failed to fetch");
    // Makes fetch reject instead of resolving with a Response.
    fetchMock.mockRejectedValue(networkError);

    // Verifies the user-facing message while preserving the original cause.
    await expect(api.get("/api/items")).rejects.toMatchObject({
      message: "Network error. Please check your connection.",
      cause: networkError,
    });
  });

  // Defines a test for malformed JSON in an otherwise successful response.
  test("reports successful responses with invalid JSON", async () => {
    // Defines a 200 response whose body is not valid JSON.
    const invalidJson = new Response("not-json", { status: 200 });
    // Makes fetch return that malformed response.
    fetchMock.mockResolvedValue(invalidJson);

    // Verifies that the client reports its JSON parsing error message.
    await expect(api.get("/api/items")).rejects.toThrow(
      "Failed to parse response JSON.",
    );
  });
});
