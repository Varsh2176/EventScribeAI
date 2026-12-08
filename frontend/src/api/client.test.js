import { describe, expect, it } from "vitest";
import { clearSession, getToken, safeNextPath, saveSession } from "./client";

describe("session storage", () => {
  it("keeps a remembered session in localStorage", () => {
    saveSession("token-a", { name: "Ada" }, true);
    expect(getToken()).toBe("token-a");
    expect(JSON.parse(localStorage.getItem("es_user")).name).toBe("Ada");
    expect(sessionStorage.getItem("es_token")).toBeNull();
  });

  it("keeps a session-only login out of localStorage", () => {
    saveSession("token-b", { name: "Grace" }, false);
    expect(getToken()).toBe("token-b");
    expect(localStorage.getItem("es_token")).toBeNull();
    expect(sessionStorage.getItem("es_token")).toBe("token-b");
  });

  it("prefers the session token and clears both stores", () => {
    localStorage.setItem("es_token", "old");
    sessionStorage.setItem("es_token", "current");
    expect(getToken()).toBe("current");
    clearSession();
    expect(getToken()).toBe("");
    expect(localStorage.getItem("es_user")).toBeNull();
    expect(sessionStorage.getItem("es_user")).toBeNull();
  });
});

describe("post-login navigation", () => {
  it("accepts an in-app path and rejects external or protocol-relative targets", () => {
    expect(safeNextPath("/archive")).toBe("/archive");
    expect(safeNextPath("/reports/abc")).toBe("/reports/abc");
    expect(safeNextPath("//evil.example")).toBe("/dashboard");
    expect(safeNextPath("https://evil.example")).toBe("/dashboard");
    expect(safeNextPath("/\\evil.example")).toBe("/dashboard");
    expect(safeNextPath(null)).toBe("/dashboard");
  });
});
