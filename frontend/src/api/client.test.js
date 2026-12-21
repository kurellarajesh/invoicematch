import { describe, expect, it } from "vitest";
import { errorMessage, fieldErrors, tokenStore } from "./client";

const apiError = (status, error) => ({ response: { status, data: { error } } });

describe("errorMessage", () => {
  it("uses the message from the standard error envelope", () => {
    expect(errorMessage(apiError(409, { code: "conflict", message: "Already exists.", details: {} }))).toBe("Already exists.");
  });

  it("appends field details for validation errors", () => {
    const err = apiError(400, { code: "validation_error", message: "Validation failed.", details: { email: ["Enter a valid email."] } });
    expect(errorMessage(err)).toBe("Validation failed. email: Enter a valid email.");
  });

  it("handles non-standard and network errors", () => {
    expect(errorMessage({ response: { status: 500, data: "<html>" } })).toBe("Request failed (HTTP 500).");
    expect(errorMessage(new Error("Network Error"))).toBe("Cannot reach the server. Please try again.");
  });
});

describe("fieldErrors", () => {
  it("flattens arrays to a single string per field", () => {
    const err = apiError(400, { details: { password: ["Too short.", "Too common."], first_name: ["Required."] } });
    expect(fieldErrors(err)).toEqual({ password: "Too short. Too common.", first_name: "Required." });
  });

  it("returns an empty object when there are no details", () => {
    expect(fieldErrors(new Error("x"))).toEqual({});
  });
});

describe("tokenStore", () => {
  it("stores, reads and clears tokens", () => {
    expect(tokenStore.get()).toBeNull();
    tokenStore.set({ access: "a", refresh: "r" });
    expect(tokenStore.get()).toEqual({ access: "a", refresh: "r" });
    tokenStore.clear();
    expect(tokenStore.get()).toBeNull();
  });

  it("survives corrupted storage", () => {
    localStorage.setItem("im_tokens", "{not json");
    expect(tokenStore.get()).toBeNull();
  });
});
